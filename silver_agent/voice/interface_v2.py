"""VoiceInterface 抽象基类（符合 design.md 规范）"""

import logging
from abc import ABC, abstractmethod
from typing import List, Optional

from .models import RecognitionResult

logger = logging.getLogger(__name__)


class VoiceInterface(ABC):
    """
    语音接口抽象基类。
    
    定义统一的语音识别接口，支持多种 ASR 后端和方言识别。
    """

    @abstractmethod
    async def recognize_stream(self, audio_data: bytes) -> RecognitionResult:
        """
        流式语音识别。
        
        Args:
            audio_data: 音频数据（PCM 格式，16kHz，单声道）。
            
        Returns:
            RecognitionResult: 识别结果，包含文本、置信度、提供商等信息。
        """
        pass

    @abstractmethod
    async def recognize_file(self, file_path: str) -> RecognitionResult:
        """
        文件语音识别。
        
        Args:
            file_path: 音频文件路径。
            
        Returns:
            RecognitionResult: 识别结果。
        """
        pass

    @abstractmethod
    def set_dialect(self, dialect: str) -> bool:
        """
        设置识别方言。
        
        Args:
            dialect: 方言代码（如 "mandarin", "cantonese"）。
            
        Returns:
            True 如果设置成功，False 否则。
        """
        pass

    @abstractmethod
    def get_supported_dialects(self) -> List[str]:
        """
        获取支持的方言列表。
        
        Returns:
            支持的方言代码列表。
        """
        pass

    @abstractmethod
    async def health_check(self) -> bool:
        """
        健康检查。
        
        Returns:
            True 如果服务可用，False 否则。
        """
        pass

