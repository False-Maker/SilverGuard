"""ASR 智能路由器"""

import logging
from typing import Optional

from .dialect_detector import DialectDetector
from .managers import CloudASRManager, LocalASRManager
from .models import ASRStrategy, RecognitionResult, VoiceConfig
from .strategy import ASRStrategySelector, ConfidenceMonitor

# 类型提示
from typing import TYPE_CHECKING, Any
if TYPE_CHECKING:
    from config import ASRConfig
else:
    ASRConfig = Any

logger = logging.getLogger(__name__)


class ASRRouter:
    """
    ASR 智能路由器，负责选择最佳的 ASR 后端。
    
    实现混合架构策略：本地优先，云端兜底。
    """

    def __init__(self, config: VoiceConfig, asr_config: ASRConfig):
        """
        初始化 ASR 路由器。
        
        Args:
            config: 语音配置对象。
            asr_config: ASR 配置对象。
        """
        self.config = config
        self.asr_config = asr_config
        
        # 初始化管理器
        self.local_manager = LocalASRManager(config, asr_config)
        self.cloud_manager = CloudASRManager(config, asr_config)
        
        # 初始化策略选择器和监控器
        self.strategy_selector = ASRStrategySelector(config)
        self.confidence_monitor = ConfidenceMonitor()
        
        # 初始化方言检测器
        self.dialect_detector = DialectDetector(config)

    async def route_recognition(
        self, audio_data: bytes, dialect: str = "auto"
    ) -> RecognitionResult:
        """
        智能路由语音识别请求。
        
        Args:
            audio_data: 音频数据。
            dialect: 方言提示（"auto" 表示自动检测）。
            
        Returns:
            RecognitionResult: 识别结果。
        """
        # 1. 方言检测和策略选择
        detected_dialect = await self.dialect_detector.detect(audio_data, dialect)
        strategy = self.strategy_selector.select_strategy(detected_dialect)
        
        logger.debug(f"方言检测: {detected_dialect}, 策略: {strategy.value}")
        
        # 2. 根据策略执行识别
        if strategy == ASRStrategy.LOCAL_FIRST:
            return await self._try_local_first(audio_data, detected_dialect)
        elif strategy == ASRStrategy.CLOUD_FIRST:
            return await self._try_cloud_first(audio_data, detected_dialect)
        else:  # CLOUD_ONLY
            return await self.cloud_manager.recognize(audio_data, detected_dialect)

    async def _try_local_first(
        self, audio_data: bytes, dialect: str
    ) -> RecognitionResult:
        """
        本地优先策略。
        
        先尝试本地识别，如果置信度不足或失败，回退到云端。
        
        Args:
            audio_data: 音频数据。
            dialect: 方言代码。
            
        Returns:
            RecognitionResult: 识别结果。
        """
        try:
            # 尝试本地识别
            result = await self.local_manager.recognize(audio_data, dialect)
            
            # 记录到监控器
            self.confidence_monitor.record(
                result.confidence,
                result.provider.value,
                result.processing_time
            )
            
            # 置信度检查
            if result.confidence >= self.config.confidence_threshold:
                logger.info(
                    f"本地识别成功，置信度: {result.confidence:.2f}, "
                    f"提供商: {result.provider.value}"
                )
                return result
            
            # 置信度不足，回退到云端
            logger.info(
                f"本地识别置信度不足({result.confidence:.2f})，"
                f"回退到云端（阈值: {self.config.confidence_threshold}）"
            )
            cloud_result = await self.cloud_manager.recognize(audio_data, dialect)
            cloud_result.is_fallback = True
            
            # 记录回退结果
            self.confidence_monitor.record(
                cloud_result.confidence,
                cloud_result.provider.value,
                cloud_result.processing_time
            )
            
            return cloud_result
            
        except Exception as e:
            logger.warning(f"本地识别失败: {e}，回退到云端")
            try:
                cloud_result = await self.cloud_manager.recognize(audio_data, dialect)
                cloud_result.is_fallback = True
                
                # 记录回退结果
                self.confidence_monitor.record(
                    cloud_result.confidence,
                    cloud_result.provider.value,
                    cloud_result.processing_time
                )
                
                return cloud_result
            except Exception as cloud_error:
                logger.error(f"云端识别也失败: {cloud_error}")
                # 返回错误结果
                from .models import ASRProvider
                return RecognitionResult(
                    text="抱歉，语音识别暂时不可用，请使用文字输入",
                    confidence=0.0,
                    provider=ASRProvider.ALIBABA_CLOUD,  # 默认提供商
                    processing_time=0.0,
                    is_fallback=True
                )

    async def _try_cloud_first(
        self, audio_data: bytes, dialect: str
    ) -> RecognitionResult:
        """
        云端优先策略。
        
        先尝试云端识别（方言支持更好），如果失败，回退到本地。
        
        Args:
            audio_data: 音频数据。
            dialect: 方言代码。
            
        Returns:
            RecognitionResult: 识别结果。
        """
        try:
            # 尝试云端识别
            result = await self.cloud_manager.recognize(audio_data, dialect)
            
            # 记录到监控器
            self.confidence_monitor.record(
                result.confidence,
                result.provider.value,
                result.processing_time
            )
            
            logger.info(
                f"云端识别成功，置信度: {result.confidence:.2f}, "
                f"提供商: {result.provider.value}"
            )
            return result
            
        except Exception as e:
            logger.warning(f"云端识别失败: {e}，尝试本地识别")
            try:
                local_result = await self.local_manager.recognize(audio_data, dialect)
                local_result.is_fallback = True
                
                # 记录回退结果
                self.confidence_monitor.record(
                    local_result.confidence,
                    local_result.provider.value,
                    local_result.processing_time
                )
                
                return local_result
            except Exception as local_error:
                logger.error(f"本地识别也失败: {local_error}")
                # 返回错误结果
                return RecognitionResult(
                    text="抱歉，语音识别暂时不可用，请使用文字输入",
                    confidence=0.0,
                    provider=None,
                    processing_time=0.0,
                    is_fallback=True
                )

