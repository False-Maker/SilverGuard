"""Voice interface for Silver Agent."""

import asyncio
import base64
import hashlib
import hmac
import json
import logging
import re
import time
from datetime import datetime
from typing import Any, Callable, Optional
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

logger = logging.getLogger(__name__)


class SilverVoiceInterface:
    """
    Voice input interface for Silver Agent.

    Handles voice input listening, ASR service integration,
    and audio data processing.
    """

    def __init__(self, asr_config: Any):
        """
        Initialize voice interface.

        Args:
            asr_config: ASR configuration object.
        """
        self.asr_config = asr_config
        self._is_listening = False
        self._current_session = None
        
        # 根据提供商初始化不同的ASR客户端
        self.alibaba_client = None
        self.audio_recorder = None
        self.preprocessor = None
        self.senior_optimizer = None
        
        if asr_config.provider.lower() in ["aliyun", "alibaba"]:
            try:
                # 尝试使用现有的ASR引擎系统（推荐方式）
                from silver_agent.voice.asr_engine import get_asr_engine
                try:
                    asr_engine = get_asr_engine(asr_config)
                    if asr_engine and asr_engine.is_available():
                        logger.info("使用ASR引擎系统初始化阿里云ASR组件成功")
                        self.alibaba_client = asr_engine  # 使用ASR引擎作为客户端
                    else:
                        # 只在debug级别记录，避免在没有配置时产生过多警告
                        logger.debug("ASR引擎不可用，阿里云ASR组件未初始化（如不使用语音功能可忽略）")
                except Exception as e:
                    logger.error(f"ASR引擎初始化失败: {e}")
                    logger.error("请确保已安装阿里云官方 NLS Python SDK")
                    logger.error("安装方法：下载 SDK 并在 SDK 根目录执行: python -m pip install .")
                    logger.error("文档: https://help.aliyun.com/zh/isi/developer-reference/sdk-for-python-2")
                        
            except ImportError as e:
                logger.warning(f"无法初始化阿里云ASR组件: {e}")
            except Exception as e:
                logger.warning(f"阿里云ASR组件初始化失败: {e}，将使用文本模式")

    async def start_listening(self) -> None:
        """Start listening for voice input."""
        if self._is_listening:
            logger.warning("已经在监听中")
            return
        
        try:
            # 连接ASR服务
            if self.alibaba_client:
                if not await self.alibaba_client.connect():
                    raise Exception("无法连接到阿里云ASR服务")
            
            # 开始录制
            if self.audio_recorder:
                self.audio_recorder.start_recording(
                    callback=self._on_audio_chunk
                )
            
            self._is_listening = True
            logger.info("开始语音监听...")
            
            # 启动音频处理任务
            self._audio_task = asyncio.create_task(self._process_audio_stream())
            
        except Exception as e:
            error_msg = self.handle_recognition_error(e)
            logger.error(f"启动监听失败: {error_msg}")
            raise

    async def stop_listening(self) -> None:
        """Stop listening for voice input."""
        if not self._is_listening:
            return
        
        self._is_listening = False
        
        # 停止录制
        if self.audio_recorder:
            self.audio_recorder.stop_recording()
        
        # 取消音频处理任务
        if hasattr(self, '_audio_task'):
            self._audio_task.cancel()
            try:
                await self._audio_task
            except asyncio.CancelledError:
                pass
        
        # 断开ASR连接
        if self.alibaba_client:
            await self.alibaba_client.disconnect()
        
        logger.info("停止语音监听")
    
    def _on_audio_chunk(self, audio_data: bytes) -> None:
        """
        音频块回调函数。
        
        Args:
            audio_data: 音频数据块
        """
        # 将音频数据放入队列供异步处理
        if hasattr(self, '_audio_queue'):
            try:
                self._audio_queue.put_nowait(audio_data)
            except asyncio.QueueFull:
                logger.warning("音频队列已满，丢弃音频数据")
    
    async def _process_audio_stream(self) -> None:
        """处理音频流"""
        if not hasattr(self, '_audio_queue'):
            self._audio_queue = asyncio.Queue()
        
        while self._is_listening:
            try:
                # 获取音频数据
                audio_chunk = await asyncio.wait_for(
                    self._audio_queue.get(),
                    timeout=0.1
                )
                
                if audio_chunk and self.alibaba_client:
                    # 预处理音频
                    if self.preprocessor:
                        audio_chunk = self.preprocessor.preprocess(audio_chunk)
                    
                    # 发送到ASR服务
                    try:
                        await self.alibaba_client.send_audio(audio_chunk)
                    except Exception as e:
                        logger.error(f"发送音频失败: {e}")
                
            except asyncio.TimeoutError:
                continue
            except Exception as e:
                logger.error(f"音频处理错误: {e}")
                await asyncio.sleep(0.1)

    def recognize_speech(self, audio_data: bytes) -> str:
        """
        Recognize speech from audio data using ASR service.

        Args:
            audio_data: Raw audio data bytes.

        Returns:
            Recognized text string.

        Raises:
            Exception: If recognition fails.
        """
        if not audio_data:
            raise ValueError("Audio data is empty")

        provider = self.asr_config.provider.lower()

        if provider == "tingwu":
            return self._recognize_with_tingwu(audio_data)
        elif provider == "aliyun":
            return self._recognize_with_aliyun(audio_data)
        elif provider == "baidu":
            # TODO: Implement Baidu ASR
            raise NotImplementedError("Baidu ASR not yet implemented")
        elif provider == "xunfei":
            # TODO: Implement Xunfei ASR
            raise NotImplementedError("Xunfei ASR not yet implemented")
        elif provider == "openai":
            # TODO: Implement OpenAI Whisper
            raise NotImplementedError("OpenAI ASR not yet implemented")
        else:
            raise ValueError(f"Unsupported ASR provider: {provider}")

    def _recognize_with_tingwu(self, audio_data: bytes) -> str:
        """
        Recognize speech using Aliyun Tingwu (通义听悟) API.

        使用阿里听悟服务进行语音识别。
        文档: https://help.aliyun.com/product/264055.html

        Args:
            audio_data: Raw audio data bytes.

        Returns:
            Recognized text string.

        Raises:
            Exception: If API call fails.
        """
        # 使用专门的TingwuASRClient类处理
        from voice.tingwu_asr import TingwuASRClient
        
        try:
            client = TingwuASRClient(self.asr_config)
            return client.recognize(audio_data)
        except ImportError as e:
            raise ImportError(
                "Please install requests library: pip install requests"
            ) from e
        except Exception as e:
            # 包装异常以便友好处理
            error_msg = str(e)
            raise Exception(f"Tingwu ASR recognition error: {error_msg}") from e

    def _recognize_with_aliyun(self, audio_data: bytes) -> str:
        """
        Recognize speech using Aliyun ASR API.

        使用阿里云智能语音交互（NLS）服务进行语音识别。
        文档: https://help.aliyun.com/document_detail/84428.html

        Args:
            audio_data: Raw audio data bytes.

        Returns:
            Recognized text string.

        Raises:
            Exception: If API call fails.
        """
        # 使用 ASR 引擎（通过 get_asr_engine 获取，已使用官方 SDK）
        if self.alibaba_client:
            try:
                # ASR 引擎的 transcribe 方法是同步的，直接调用
                return self.alibaba_client.transcribe(audio_data)
            except Exception as e:
                logger.error(f"阿里云ASR识别失败: {e}")
                raise Exception(f"阿里云ASR识别失败: {e}")
        
        # 如果没有客户端，抛出异常
        raise Exception("阿里云ASR客户端未初始化")
    
    async def recognize_speech_async(self, audio_data: bytes) -> str:
        """
        异步识别语音数据。
        
        Args:
            audio_data: 音频数据
            
        Returns:
            识别的文本
        """
        if not audio_data:
            raise ValueError("Audio data is empty")
        
        provider = self.asr_config.provider.lower()
        
        if provider == "aliyun" and self.alibaba_client:
            try:
                # 使用实时流式识别
                result = await self.alibaba_client.recognize_stream(audio_data)
                
                # 阿里云ASR已经处理了方言识别，直接返回结果
                logger.info(f"语音识别结果: {result}")
                return result
            except Exception as e:
                return self.handle_recognition_error(e)
        else:
            # 同步方式（兼容旧代码）
            return self.recognize_speech(audio_data)

    def set_dialect(self, dialect: str) -> bool:
        """
        设置ASR识别方言
        
        Args:
            dialect: 方言代码 (如 'cantonese', 'sichuanese', 'auto' 等)
            
        Returns:
            设置是否成功
        """
        if self.alibaba_client:
            return self.alibaba_client.set_dialect(dialect)
        return False
    
    def get_supported_dialects(self) -> list[str]:
        """
        获取支持的方言列表
        
        Returns:
            支持的方言代码列表
        """
        if self.alibaba_client:
            return self.alibaba_client.get_supported_dialects()
        
        # 回退到配置中的方言列表
        dialect_config = getattr(self.asr_config, 'dialect_config', None)
        if dialect_config:
            return dialect_config.supported_dialects
        
        return ["mandarin"]  # 默认只支持普通话
    
    def get_current_dialect(self) -> str:
        """
        获取当前设置的方言
        
        Returns:
            当前方言代码
        """
        dialect_config = getattr(self.asr_config, 'dialect_config', None)
        if dialect_config:
            return dialect_config.current_dialect
        return "auto"

    def handle_recognition_error(self, error: Exception) -> str:
        """
        Handle recognition errors with friendly messages.

        Args:
            error: The error that occurred.

        Returns:
            Friendly error message for the user.
        """
        error_type = type(error).__name__
        error_message = str(error)

        # Generate friendly error messages
        friendly_messages = {
            "ConnectionError": "抱歉，网络连接出现问题，请检查网络后重试。",
            "TimeoutError": "抱歉，识别超时，请重新说话。",
            "ValueError": "抱歉，没有识别到语音内容，请重新说话。",
            "Exception": "抱歉，语音识别遇到问题，请稍后再试。",
        }

        # Check for specific error patterns
        if "网络" in error_message or "network" in error_message.lower():
            return friendly_messages["ConnectionError"]
        if "超时" in error_message or "timeout" in error_message.lower():
            return friendly_messages["TimeoutError"]
        if "空" in error_message or "empty" in error_message.lower():
            return friendly_messages["ValueError"]

        return friendly_messages.get(error_type, friendly_messages["Exception"])

