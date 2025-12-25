"""Text-to-Speech (TTS) Engine Interface and Implementation."""

import logging
from abc import ABC, abstractmethod
from typing import Any, Optional

logger = logging.getLogger(__name__)

# 尝试导入 TTS 库
try:
    import pyttsx3
    PYTTSX3_AVAILABLE = True
except ImportError:
    PYTTSX3_AVAILABLE = False
    logger.warning("pyttsx3 未安装，TTS 功能将不可用")


class TTSInterface(ABC):
    """
    TTS 引擎抽象接口。
    
    定义统一的文本转语音接口，支持多种 TTS 实现。
    """

    @abstractmethod
    def speak(self, text: str, wait: bool = True) -> None:
        """
        将文本转换为语音并播放。
        
        Args:
            text: 要转换为语音的文本。
            wait: 是否等待播放完成（默认 True）。
            
        Raises:
            RuntimeError: 当 TTS 引擎不可用时。
        """
        pass

    @abstractmethod
    def is_available(self) -> bool:
        """
        检查 TTS 引擎是否可用。
        
        Returns:
            True 如果引擎可用，False 否则。
        """
        pass

    @abstractmethod
    def stop(self) -> None:
        """
        停止当前播放。
        """
        pass


class Pyttsx3TTS(TTSInterface):
    """
    使用 pyttsx3 实现的本地 TTS 引擎。
    
    适合离线使用，无需网络连接。
    """

    def __init__(self, config: Any | None = None):
        """
        初始化 pyttsx3 TTS 引擎。
        
        Args:
            config: TTS 配置对象（可选）。
        """
        self.config = config
        self._engine: Optional[Any] = None
        
        if not PYTTSX3_AVAILABLE:
            logger.warning("pyttsx3 未安装，TTS 功能将不可用")
            return
        
        try:
            self._engine = pyttsx3.init()
            
            # 配置语音参数（针对老年人优化）
            # 设置语速（默认 200，范围 0-500）
            rate = getattr(config, "tts_rate", 150) if config else 150
            self._engine.setProperty("rate", rate)
            
            # 设置音量（范围 0.0-1.0）
            volume = getattr(config, "tts_volume", 0.9) if config else 0.9
            self._engine.setProperty("volume", volume)
            
            # 尝试设置中文语音（如果可用）
            try:
                voices = self._engine.getProperty("voices")
                # 查找中文语音
                chinese_voice = None
                for voice in voices:
                    if "chinese" in voice.name.lower() or "zh" in voice.id.lower():
                        chinese_voice = voice
                        break
                
                if chinese_voice:
                    self._engine.setProperty("voice", chinese_voice.id)
                    logger.info(f"使用中文语音: {chinese_voice.name}")
                else:
                    logger.warning("未找到中文语音，将使用默认语音")
            except Exception as e:
                logger.warning(f"设置语音失败: {e}，将使用默认语音")
            
            logger.info("pyttsx3 TTS 引擎初始化成功")
        except Exception as e:
            logger.error(f"pyttsx3 TTS 引擎初始化失败: {e}")
            self._engine = None

    def speak(self, text: str, wait: bool = True) -> None:
        """
        将文本转换为语音并播放。
        
        Args:
            text: 要转换为语音的文本。
            wait: 是否等待播放完成（默认 True）。
            
        Raises:
            RuntimeError: 当 TTS 引擎不可用时。
        """
        if not self._engine:
            raise RuntimeError("TTS 引擎未初始化，请检查 pyttsx3 是否已安装")
        
        if not text or not text.strip():
            logger.warning("TTS: 文本为空，跳过播放")
            return
        
        try:
            logger.debug(f"TTS 播放: {text[:50]}...")
            self._engine.say(text)
            
            if wait:
                self._engine.runAndWait()
            else:
                self._engine.startLoop(False)
        except Exception as e:
            logger.error(f"TTS 播放失败: {e}")
            raise RuntimeError(f"TTS 播放失败: {e}") from e

    def is_available(self) -> bool:
        """
        检查 TTS 引擎是否可用。
        
        Returns:
            True 如果引擎可用，False 否则。
        """
        return self._engine is not None

    def stop(self) -> None:
        """
        停止当前播放。
        """
        if self._engine:
            try:
                self._engine.stop()
            except Exception as e:
                logger.debug(f"停止 TTS 播放时出错: {e}")


def get_tts_engine(config: Any | None = None) -> TTSInterface:
    """
    TTS 引擎工厂方法。
    
    根据配置自动初始化对应的 TTS 引擎。
    目前只支持 pyttsx3，未来可以扩展支持其他 TTS 服务。
    
    Args:
        config: TTS 配置对象（可选）。
        
    Returns:
        初始化好的 TTSInterface 实例。
        
    Raises:
        RuntimeError: 当没有可用的 TTS 引擎时。
    """
    # 目前只支持 pyttsx3
    # 未来可以添加其他 TTS 提供商（如阿里云、百度、讯飞等）
    
    if PYTTSX3_AVAILABLE:
        try:
            engine = Pyttsx3TTS(config)
            if engine.is_available():
                return engine
        except Exception as e:
            logger.error(f"创建 pyttsx3 TTS 引擎失败: {e}")
    
    # 如果没有可用的引擎，返回一个空实现（避免程序崩溃）
    class NoOpTTS(TTSInterface):
        def speak(self, text: str, wait: bool = True) -> None:
            logger.warning(f"TTS 不可用，跳过播放: {text[:50]}...")
        
        def is_available(self) -> bool:
            return False
        
        def stop(self) -> None:
            pass
    
    logger.warning("没有可用的 TTS 引擎，将使用空实现")
    return NoOpTTS()

