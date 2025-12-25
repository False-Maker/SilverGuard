"""Data models for voice interaction system."""

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional, Dict, List


class ASRProvider(Enum):
    """ASR 提供商枚举"""
    ALIBABA_CLOUD = "alibaba_cloud"
    FUNASR = "funasr"
    FASTER_WHISPER = "faster_whisper"
    BAIDU = "baidu"
    XUNFEI = "xunfei"
    TINGWU = "tingwu"


class ASRStrategy(Enum):
    """ASR 策略枚举"""
    LOCAL_FIRST = "local_first"  # 本地优先
    CLOUD_FIRST = "cloud_first"  # 云端优先
    CLOUD_ONLY = "cloud_only"    # 仅云端


@dataclass
class RecognitionResult:
    """语音识别结果"""
    text: str
    confidence: float
    provider: ASRProvider
    processing_time: float
    dialect_detected: Optional[str] = None
    is_fallback: bool = False


@dataclass
class VADConfig:
    """VAD 配置"""
    enable_webrtc_vad: bool = True
    enable_silero_vad: bool = False  # 默认关闭，需要 torch
    webrtc_aggressiveness: int = 2  # 0-3, 3最激进
    silero_threshold: float = 0.5
    frame_duration_ms: int = 30  # 10, 20, 30ms
    padding_duration_ms: int = 300  # 前后填充时长
    
    # 老年人优化参数
    elderly_mode: bool = True
    elderly_silence_tolerance: int = 1200  # 1.2秒停顿容忍
    elderly_speech_threshold: float = 0.3  # 更低的语音阈值


@dataclass
class FunASRConfig:
    """FunASR 配置"""
    model_name: str = "paraformer-zh"  # 默认中文模型
    model_revision: str = "v1.0.4"
    device: str = "cpu"  # cpu/cuda
    batch_size: int = 1
    
    # 方言模型映射
    dialect_models: Dict[str, str] = field(default_factory=lambda: {
        "mandarin": "paraformer-zh",
        "cantonese": "paraformer-cantonese", 
        "sichuanese": "paraformer-sichuanese",
        "english": "paraformer-en"
    })


@dataclass
class WhisperConfig:
    """Whisper 配置"""
    model_size: str = "base"  # tiny, base, small, medium, large
    device: str = "cpu"
    compute_type: str = "int8"  # int8, float16, float32
    language: str = "zh"
    
    # 性能优化
    beam_size: int = 5
    best_of: int = 5
    temperature: float = 0.0


@dataclass
class VoiceConfig:
    """语音配置总类"""
    # VAD 配置
    vad_config: VADConfig = field(default_factory=VADConfig)
    
    # 本地 ASR 配置
    enable_funasr: bool = False  # 默认关闭，需要额外安装
    enable_whisper: bool = True
    funasr_config: FunASRConfig = field(default_factory=FunASRConfig)
    whisper_config: WhisperConfig = field(default_factory=WhisperConfig)
    
    # 云端 ASR 配置（使用现有的 ASRConfig）
    # 通过 asr_config 传入
    
    # 策略配置
    confidence_threshold: float = 0.8  # 置信度阈值
    max_fallback_attempts: int = 2
    recognition_timeout: int = 30  # 识别超时时间
    
    # 方言配置
    current_dialect: str = "auto"
    dialect_detection_enabled: bool = True
    
    # 支持的方言列表（阿里云支持）
    supported_dialects: List[str] = field(default_factory=lambda: [
        "mandarin",      # 普通话
        "cantonese",     # 粤语
        "sichuanese",    # 四川话
        "shanghainese",  # 上海话
        "northeastern", # 东北话
        "taiwanese",     # 台湾话
        "hokkien",       # 闽南语
        "hunanese",      # 湖南话
        "jiangxi",       # 江西话
        "henanese",      # 河南话
        "shandongese",   # 山东话
        "tianjinese",    # 天津话
    ])

