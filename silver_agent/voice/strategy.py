"""ASR 策略选择器和置信度监控"""

import logging
import time
from collections import deque
from typing import Dict, Optional

from .models import ASRStrategy, VoiceConfig

logger = logging.getLogger(__name__)


class ASRStrategySelector:
    """
    ASR 策略选择器。
    
    根据方言类型和配置选择最佳的 ASR 策略。
    """

    def __init__(self, config: VoiceConfig):
        """
        初始化策略选择器。
        
        Args:
            config: 语音配置对象。
        """
        self.config = config
        
        # 方言到策略的映射
        # 方言优先使用云端（因为云端对方言支持更好）
        # 普通话/英语优先使用本地（性能更好）
        self.dialect_strategy_map: Dict[str, ASRStrategy] = {
            "mandarin": ASRStrategy.LOCAL_FIRST,  # 普通话本地优先
            "english": ASRStrategy.LOCAL_FIRST,   # 英语本地优先
            # 其他方言云端优先
            "cantonese": ASRStrategy.CLOUD_FIRST,
            "sichuanese": ASRStrategy.CLOUD_FIRST,
            "shanghainese": ASRStrategy.CLOUD_FIRST,
            "northeastern": ASRStrategy.CLOUD_FIRST,
            "taiwanese": ASRStrategy.CLOUD_FIRST,
            "hokkien": ASRStrategy.CLOUD_FIRST,
            "hunanese": ASRStrategy.CLOUD_FIRST,
            "jiangxi": ASRStrategy.CLOUD_FIRST,
            "henanese": ASRStrategy.CLOUD_FIRST,
            "shandongese": ASRStrategy.CLOUD_FIRST,
            "tianjinese": ASRStrategy.CLOUD_FIRST,
        }

    def select_strategy(self, dialect: str) -> ASRStrategy:
        """
        根据方言选择 ASR 策略。
        
        Args:
            dialect: 检测到的方言（"auto" 表示自动检测）。
            
        Returns:
            选择的 ASR 策略。
        """
        # 如果禁用了本地 ASR，强制使用云端
        if not self.config.enable_whisper and not self.config.enable_funasr:
            return ASRStrategy.CLOUD_ONLY
        
        # 如果方言是 "auto"，默认使用本地优先（性能更好）
        if dialect == "auto" or dialect not in self.dialect_strategy_map:
            return ASRStrategy.LOCAL_FIRST
        
        # 根据方言映射选择策略
        strategy = self.dialect_strategy_map.get(dialect, ASRStrategy.LOCAL_FIRST)
        
        logger.debug(f"为方言 {dialect} 选择策略: {strategy.value}")
        return strategy


class ConfidenceMonitor:
    """
    置信度监控器。
    
    跟踪 ASR 识别的置信度历史，用于决策和优化。
    """

    def __init__(self, window_size: int = 100):
        """
        初始化置信度监控器。
        
        Args:
            window_size: 历史记录窗口大小。
        """
        self.window_size = window_size
        self.confidence_history: deque = deque(maxlen=window_size)
        self.provider_history: deque = deque(maxlen=window_size)
        self.processing_time_history: deque = deque(maxlen=window_size)

    def record(self, confidence: float, provider: str, processing_time: float) -> None:
        """
        记录一次识别结果。
        
        Args:
            confidence: 置信度（0.0-1.0）。
            provider: ASR 提供商。
            processing_time: 处理时间（秒）。
        """
        self.confidence_history.append(confidence)
        self.provider_history.append(provider)
        self.processing_time_history.append(processing_time)

    def get_average_confidence(self, provider: Optional[str] = None) -> float:
        """
        获取平均置信度。
        
        Args:
            provider: 可选的提供商过滤。
            
        Returns:
            平均置信度，如果没有历史记录则返回 0.0。
        """
        if not self.confidence_history:
            return 0.0
        
        if provider:
            # 只统计特定提供商的置信度
            confidences = [
                conf for conf, prov in zip(self.confidence_history, self.provider_history)
                if prov == provider
            ]
            if not confidences:
                return 0.0
            return sum(confidences) / len(confidences)
        
        return sum(self.confidence_history) / len(self.confidence_history)

    def get_average_processing_time(self, provider: Optional[str] = None) -> float:
        """
        获取平均处理时间。
        
        Args:
            provider: 可选的提供商过滤。
            
        Returns:
            平均处理时间（秒），如果没有历史记录则返回 0.0。
        """
        if not self.processing_time_history:
            return 0.0
        
        if provider:
            # 只统计特定提供商的处理时间
            times = [
                t for t, prov in zip(self.processing_time_history, self.provider_history)
                if prov == provider
            ]
            if not times:
                return 0.0
            return sum(times) / len(times)
        
        return sum(self.processing_time_history) / len(self.processing_time_history)

    def get_success_rate(self, provider: Optional[str] = None, threshold: float = 0.7) -> float:
        """
        获取成功率（置信度超过阈值的比例）。
        
        Args:
            provider: 可选的提供商过滤。
            threshold: 置信度阈值。
            
        Returns:
            成功率（0.0-1.0）。
        """
        if not self.confidence_history:
            return 0.0
        
        if provider:
            confidences = [
                conf for conf, prov in zip(self.confidence_history, self.provider_history)
                if prov == provider
            ]
            if not confidences:
                return 0.0
            successful = sum(1 for conf in confidences if conf >= threshold)
            return successful / len(confidences)
        
        successful = sum(1 for conf in self.confidence_history if conf >= threshold)
        return successful / len(self.confidence_history)

    def reset(self) -> None:
        """重置所有历史记录。"""
        self.confidence_history.clear()
        self.provider_history.clear()
        self.processing_time_history.clear()

