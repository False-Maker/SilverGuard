"""ASR 管理器：本地和云端 ASR 管理"""

import logging
import time
from typing import Optional, TYPE_CHECKING, Any

from .asr_engine import ASREngine, get_asr_engine
from .models import (
    ASRProvider,
    RecognitionResult,
    VoiceConfig,
)

if TYPE_CHECKING:
    from config import ASRConfig
else:
    ASRConfig = Any

logger = logging.getLogger(__name__)


class LocalASRManager:
    """
    本地 ASR 管理器。
    
    管理本地 ASR 引擎（FunASR、Whisper），根据方言选择最佳引擎。
    """

    def __init__(self, config: VoiceConfig, asr_config: ASRConfig):
        """
        初始化本地 ASR 管理器。
        
        Args:
            config: 语音配置对象。
            asr_config: ASR 配置对象（用于初始化引擎）。
        """
        self.config = config
        self.asr_config = asr_config
        self.whisper_engine: Optional[ASREngine] = None
        self.funasr_engine: Optional[ASREngine] = None
        
        self._init_engines()

    def _init_engines(self) -> None:
        """初始化本地 ASR 引擎。"""
        # 初始化 Whisper（如果启用）
        if self.config.enable_whisper:
            try:
                # 临时修改配置以使用 Whisper
                original_provider = getattr(self.asr_config, "provider", "aliyun")
                self.asr_config.provider = "whisper"
                
                self.whisper_engine = get_asr_engine(self.asr_config)
                if self.whisper_engine.is_available():
                    logger.info("Whisper ASR 引擎初始化成功")
                else:
                    logger.warning("Whisper ASR 引擎不可用")
                    self.whisper_engine = None
                
                # 恢复原始配置
                self.asr_config.provider = original_provider
            except Exception as e:
                logger.error(f"Whisper ASR 引擎初始化失败: {e}")
                self.whisper_engine = None
        
        # FunASR 初始化（需要额外安装，暂时跳过）
        # if self.config.enable_funasr:
        #     try:
        #         self.funasr_engine = FunASREngine(self.config.funasr_config)
        #         logger.info("FunASR 引擎初始化成功")
        #     except Exception as e:
        #         logger.error(f"FunASR 引擎初始化失败: {e}")
        #         self.funasr_engine = None

    async def recognize(self, audio_data: bytes, dialect: str = "auto") -> RecognitionResult:
        """
        本地语音识别。
        
        Args:
            audio_data: 音频数据。
            dialect: 方言代码。
            
        Returns:
            RecognitionResult: 识别结果。
            
        Raises:
            RuntimeError: 当没有可用的本地 ASR 引擎时。
        """
        # 根据方言选择最佳引擎
        engine = self._select_engine(dialect)
        
        if not engine:
            raise RuntimeError("没有可用的本地 ASR 引擎")
        
        start_time = time.time()
        
        try:
            # 调用引擎进行识别
            text = engine.transcribe(audio_data)
            processing_time = time.time() - start_time
            
            # 估算置信度（本地引擎通常不提供置信度，使用固定值）
            # 可以根据文本长度、处理时间等因素估算
            confidence = self._estimate_confidence(text, processing_time)
            
            # 确定提供商
            provider = ASRProvider.FASTER_WHISPER if engine.__class__.__name__ == "LocalWhisperASR" else ASRProvider.FUNASR
            
            return RecognitionResult(
                text=text,
                confidence=confidence,
                provider=provider,
                processing_time=processing_time,
                dialect_detected=dialect if dialect != "auto" else None
            )
            
        except Exception as e:
            logger.error(f"本地识别失败: {e}")
            raise RuntimeError(f"本地 ASR 识别失败: {e}") from e

    def _select_engine(self, dialect: str) -> Optional[ASREngine]:
        """
        根据方言选择最佳引擎。
        
        Args:
            dialect: 方言代码。
            
        Returns:
            选中的 ASR 引擎，如果没有可用引擎则返回 None。
        """
        # FunASR 对中文方言支持更好
        if dialect in ["mandarin", "cantonese", "sichuanese"] and self.funasr_engine:
            return self.funasr_engine
        
        # Whisper 对英语和普通话支持较好
        if dialect in ["mandarin", "english", "auto"] and self.whisper_engine:
            return self.whisper_engine
        
        # 默认选择可用的引擎
        return self.whisper_engine or self.funasr_engine

    def _estimate_confidence(self, text: str, processing_time: float) -> float:
        """
        估算识别置信度。
        
        Args:
            text: 识别出的文本。
            processing_time: 处理时间。
            
        Returns:
            估算的置信度（0.0-1.0）。
        """
        if not text or len(text.strip()) == 0:
            return 0.0
        
        # 基础置信度
        confidence = 0.7
        
        # 根据文本长度调整（文本越长，置信度可能越高）
        if len(text) > 10:
            confidence += 0.1
        
        # 根据处理时间调整（处理时间适中，置信度可能更高）
        if 0.5 < processing_time < 3.0:
            confidence += 0.1
        
        # 限制在合理范围内
        return min(confidence, 0.95)


class CloudASRManager:
    """
    云端 ASR 管理器。
    
    管理云端 ASR 服务（阿里云、百度、讯飞等）。
    """

    def __init__(self, config: VoiceConfig, asr_config: ASRConfig):
        """
        初始化云端 ASR 管理器。
        
        Args:
            config: 语音配置对象。
            asr_config: ASR 配置对象（用于初始化引擎）。
        """
        self.config = config
        self.asr_config = asr_config
        self.aliyun_engine: Optional[ASREngine] = None
        
        self._init_engines()

    def _init_engines(self) -> None:
        """初始化云端 ASR 引擎。"""
        # 初始化阿里云 ASR（默认）
        try:
            # 确保使用阿里云
            original_provider = getattr(self.asr_config, "provider", "aliyun")
            self.asr_config.provider = "aliyun"
            
            self.aliyun_engine = get_asr_engine(self.asr_config)
            if self.aliyun_engine.is_available():
                logger.info("阿里云 ASR 引擎初始化成功")
            else:
                logger.warning("阿里云 ASR 引擎不可用")
                self.aliyun_engine = None
            
            # 恢复原始配置
            self.asr_config.provider = original_provider
        except Exception as e:
            logger.error(f"阿里云 ASR 引擎初始化失败: {e}")
            self.aliyun_engine = None
        
        # 其他云端 ASR（百度、讯飞等）可以在这里添加

    async def recognize(self, audio_data: bytes, dialect: str = "auto") -> RecognitionResult:
        """
        云端语音识别。
        
        Args:
            audio_data: 音频数据。
            dialect: 方言代码。
            
        Returns:
            RecognitionResult: 识别结果。
            
        Raises:
            RuntimeError: 当没有可用的云端 ASR 引擎时。
        """
        if not self.aliyun_engine:
            raise RuntimeError("没有可用的云端 ASR 引擎")
        
        start_time = time.time()
        
        try:
            # 设置方言（如果支持）
            if dialect != "auto" and hasattr(self.aliyun_engine, "set_dialect"):
                self.aliyun_engine.set_dialect(dialect)
            
            # 调用引擎进行识别
            text = self.aliyun_engine.transcribe(audio_data)
            processing_time = time.time() - start_time
            
            # 云端 ASR 通常不提供置信度，使用固定值
            # 实际应用中可以从 API 响应中获取
            confidence = 0.85  # 云端 ASR 通常置信度较高
            
            return RecognitionResult(
                text=text,
                confidence=confidence,
                provider=ASRProvider.ALIBABA_CLOUD,
                processing_time=processing_time,
                dialect_detected=dialect if dialect != "auto" else None
            )
            
        except Exception as e:
            logger.error(f"云端识别失败: {e}")
            raise RuntimeError(f"云端 ASR 识别失败: {e}") from e

