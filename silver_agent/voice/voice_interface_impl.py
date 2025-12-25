"""VoiceInterface 的具体实现类"""

import logging
import os
from typing import List, Optional

from .interface_v2 import VoiceInterface
from .models import RecognitionResult, VoiceConfig
from .router import ASRRouter

# 类型提示
from typing import TYPE_CHECKING, Any
if TYPE_CHECKING:
    from config import ASRConfig
else:
    ASRConfig = Any

logger = logging.getLogger(__name__)


class SilverVoiceInterfaceV2(VoiceInterface):
    """
    Silver Agent 语音接口实现（符合 design.md 规范）。
    
    集成 ASRRouter 实现智能路由和混合架构策略。
    """

    def __init__(self, asr_config: ASRConfig, voice_config: Optional[VoiceConfig] = None):
        """
        初始化语音接口。
        
        Args:
            asr_config: ASR 配置对象。
            voice_config: 语音配置对象（可选，如果不提供则使用默认配置）。
        """
        self.asr_config = asr_config
        
        # 创建语音配置（如果未提供）
        if voice_config is None:
            voice_config = VoiceConfig()
            # 从 asr_config 中读取一些配置
            if hasattr(asr_config, "senior_max_silence"):
                voice_config.vad_config.elderly_silence_tolerance = asr_config.senior_max_silence
        
        self.voice_config = voice_config
        
        # 初始化路由器
        self.router = ASRRouter(voice_config, asr_config)
        
        # 当前方言设置
        self._current_dialect = voice_config.current_dialect

    async def recognize_stream(self, audio_data: bytes) -> RecognitionResult:
        """
        流式语音识别。
        
        Args:
            audio_data: 音频数据。
            
        Returns:
            RecognitionResult: 识别结果。
        """
        if not audio_data or len(audio_data) == 0:
            return RecognitionResult(
                text="",
                confidence=0.0,
                provider=None,
                processing_time=0.0
            )
        
        try:
            # 使用路由器进行智能识别
            result = await self.router.route_recognition(
                audio_data, self._current_dialect
            )
            return result
        except Exception as e:
            logger.error(f"语音识别失败: {e}")
            return RecognitionResult(
                text="抱歉，语音识别遇到问题，请重试",
                confidence=0.0,
                provider=None,
                processing_time=0.0,
                is_fallback=True
            )

    async def recognize_file(self, file_path: str) -> RecognitionResult:
        """
        文件语音识别。
        
        Args:
            file_path: 音频文件路径。
            
        Returns:
            RecognitionResult: 识别结果。
        """
        if not os.path.exists(file_path):
            return RecognitionResult(
                text="",
                confidence=0.0,
                provider=None,
                processing_time=0.0
            )
        
        try:
            # 读取音频文件
            with open(file_path, "rb") as f:
                audio_data = f.read()
            
            # 使用流式识别
            return await self.recognize_stream(audio_data)
        except Exception as e:
            logger.error(f"文件识别失败: {e}")
            return RecognitionResult(
                text="抱歉，文件识别遇到问题",
                confidence=0.0,
                provider=None,
                processing_time=0.0,
                is_fallback=True
            )

    def set_dialect(self, dialect: str) -> bool:
        """
        设置识别方言。
        
        Args:
            dialect: 方言代码。
            
        Returns:
            True 如果设置成功，False 否则。
        """
        # 检查方言是否支持
        if dialect not in self.voice_config.supported_dialects and dialect != "auto":
            logger.warning(f"不支持的方言: {dialect}")
            return False
        
        self._current_dialect = dialect
        self.voice_config.current_dialect = dialect
        logger.info(f"方言已设置为: {dialect}")
        return True

    def get_supported_dialects(self) -> List[str]:
        """
        获取支持的方言列表。
        
        Returns:
            支持的方言代码列表。
        """
        return self.voice_config.supported_dialects.copy()

    async def health_check(self) -> bool:
        """
        健康检查。
        
        Returns:
            True 如果服务可用，False 否则。
        """
        try:
            # 检查本地和云端管理器是否可用
            local_available = (
                self.router.local_manager.whisper_engine is not None
                or self.router.local_manager.funasr_engine is not None
            )
            cloud_available = self.router.cloud_manager.aliyun_engine is not None
            
            # 至少有一个可用即可
            is_healthy = local_available or cloud_available
            
            if not is_healthy:
                logger.warning("健康检查失败：没有可用的 ASR 引擎")
            
            return is_healthy
        except Exception as e:
            logger.error(f"健康检查失败: {e}")
            return False

