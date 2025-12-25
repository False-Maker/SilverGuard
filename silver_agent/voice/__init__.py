"""Voice processing module for phone agent."""

from .asr_engine import ASREngine, get_asr_engine
from .recorder import VoiceRecorder
from .tts_engine import TTSInterface, get_tts_engine
from .interface import SilverVoiceInterface
from .sherpa_asr import SherpaASR

# 新集成的功能
from .audio_preprocessor import AudioPreprocessor
from .error_handler import RetryStrategy, ASRErrorHandler, FallbackManager
from .senior_optimized_asr import SeniorOptimizedASR
from .tingwu_asr import TingwuASRClient
from .aliyun_asr_http import AliyunASRHTTPClient

# 新的设计文档规范接口
from .interface_v2 import VoiceInterface
from .voice_interface_impl import SilverVoiceInterfaceV2
from .models import (
    ASRProvider,
    ASRStrategy,
    RecognitionResult,
    VADConfig,
    FunASRConfig,
    WhisperConfig,
    VoiceConfig,
)
from .router import ASRRouter
from .strategy import ASRStrategySelector, ConfidenceMonitor

__all__ = [
    # 原有接口
    "ASREngine",
    "get_asr_engine",
    "VoiceRecorder",
    "TTSInterface",
    "get_tts_engine",
    "SilverVoiceInterface",
    "SherpaASR",
    # 新集成的功能
    "AudioPreprocessor",
    "RetryStrategy",
    "ASRErrorHandler",
    "FallbackManager",
    "SeniorOptimizedASR",
    "TingwuASRClient",
    "AliyunASRHTTPClient",
    # 新接口（符合 design.md）
    "VoiceInterface",
    "SilverVoiceInterfaceV2",
    "ASRProvider",
    "ASRStrategy",
    "RecognitionResult",
    "VADConfig",
    "FunASRConfig",
    "WhisperConfig",
    "VoiceConfig",
    "ASRRouter",
    "ASRStrategySelector",
    "ConfidenceMonitor",
]

