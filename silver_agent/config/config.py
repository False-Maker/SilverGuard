"""Configuration management for Silver Agent."""

from dataclasses import dataclass, field
from typing import Any

from phone_agent.agent import AgentConfig
from phone_agent.model.client import ModelConfig


@dataclass
class ASRConfig:
    """Configuration for Automatic Speech Recognition (ASR) service."""

    provider: str = "aliyun"  # Options: "aliyun", "tingwu", "baidu", "xunfei", "openai"
    # 阿里云智能语音交互（NLS）配置
    access_key_id: str = ""  # 阿里云AccessKeyId (从环境变量获取)
    access_key_secret: str = ""  # 阿里云AccessKeySecret (从环境变量获取)
    app_key: str = ""  # NLS项目AppKey (从环境变量获取)
    endpoint: str = "cn-shanghai"  # 阿里云服务端点，如 cn-shanghai, cn-beijing
    region: str = ""  # 阿里云区域（自动从endpoint获取，如果未设置）
    nls_endpoint: str = "nls-meta.cn-shanghai.aliyuncs.com"  # NLS元数据服务端点
    
    # 音频参数
    sample_rate: int = 16000
    format: str = "pcm"  # Options: "pcm", "wav", "mp3", "aac"
    channels: int = 1  # 音频声道数
    chunk_size: int = 1024  # 音频块大小
    
    # ASR服务参数
    enable_punctuation: bool = True  # 启用标点符号预测
    enable_inverse_text_normalization: bool = True  # 启用逆文本正则化
    enable_voice_detection: bool = True  # 启用语音活动检测
    enable_word_time: bool = False  # 启用词级时间戳
    max_sentence_silence: int = 1500  # 句间停顿时间(ms) - Increased to 1500ms
    
    # 老年用户优化参数
    senior_max_silence: int = 2000  # 老年用户最大停顿时间(ms) - Increased to 2000ms
    senior_noise_threshold: float = -20.0  # 噪音阈值(dB)
    senior_speech_rate_min: float = 0.5  # 最低语速要求
    enable_emotion_detection: bool = True  # 启用情感检测
    
    # 方言支持
    enable_dialect_detection: bool = True  # 启用方言检测
    supported_dialects: list[str] = field(
        default_factory=lambda: ["mandarin", "cantonese", "sichuanese", "shanghainese"]
    )  # 支持的方言列表
    vocabulary_id: str = ""  # 自定义词汇表ID
    current_dialect: str = "auto"  # 当前使用的方言（用于方言优化）
    
    # VAD (Voice Activity Detection) Tuning - Geek Mode
    vad_sensitivity: int = 2  # Increased sensitivity (Default 1 -> 2)
    silence_threshold: int = 150  # Aggressively lowered to 150 to catch ALL speech starts
    
    # 离线 ASR 配置 (Sherpa-ncnn / Vosk)
    offline_model_path: str = ""  # 离线模型路径，例如 "./models/sherpa-ncnn-streaming-zipformer-zh-14M"
    offline_provider: str = "sherpa"  # 离线引擎类型: "sherpa", "vosk"
    
    # 连接参数
    connection_timeout: int = 30  # 连接超时时间（秒）
    read_timeout: int = 60  # 读取超时时间（秒）
    max_retries: int = 3  # 最大重试次数
    retry_backoff: float = 2.0  # 重试退避系数
    
    # 通用配置（其他服务商）
    api_key: str = ""  # 其他服务商的API Key
    api_secret: str = ""  # 其他服务商的API Secret
    app_id: str = ""  # 其他服务商的App ID
    language: str = "zh-CN"  # 语言代码，听悟支持: zh-CN, en-US, yue-CN等
    timeout: int = 30  # 请求超时时间（秒）
    
    def __post_init__(self):
        """初始化配置，设置默认值"""
        import os
        
        # 如果region未设置，使用endpoint的值
        if not self.region:
            self.region = self.endpoint
        
        # 从环境变量读取阿里云配置（如果配置为空）
        # 支持多种命名方式：ALIYUN_*, ALIBABA_*, SILVER_ASR_*
        if not self.access_key_id:
            self.access_key_id = (
                os.getenv("ALIYUN_ACCESS_KEY_ID", "") or
                os.getenv("ALIBABA_ACCESS_KEY_ID", "") or
                os.getenv("SILVER_ASR_ACCESS_KEY_ID", "")
            )
        if not self.access_key_secret:
            self.access_key_secret = (
                os.getenv("ALIYUN_ACCESS_KEY_SECRET", "") or
                os.getenv("ALIBABA_ACCESS_KEY_SECRET", "") or
                os.getenv("SILVER_ASR_ACCESS_KEY_SECRET", "")
            )
        if not self.app_key:
            self.app_key = (
                os.getenv("ALIYUN_APP_KEY", "") or
                os.getenv("ALIBABA_ASR_APP_KEY", "") or
                os.getenv("ALIBABA_APP_KEY", "") or
                os.getenv("SILVER_ASR_APP_KEY", "")
            )
        if not self.endpoint or self.endpoint == "cn-shanghai":
            env_endpoint = (
                os.getenv("ALIYUN_ENDPOINT", "") or
                os.getenv("ALIBABA_ASR_ENDPOINT", "") or
                os.getenv("ALIBABA_ENDPOINT", "") or
                os.getenv("SILVER_ASR_ENDPOINT", "")
            )
            if env_endpoint:
                # 如果 endpoint 是完整域名，提取区域名称
                if "aliyuncs.com" in env_endpoint:
                    # 从 "nls-meta.cn-shanghai.aliyuncs.com" 提取 "cn-shanghai"
                    parts = env_endpoint.split(".")
                    for part in parts:
                        if part.startswith("cn-") or part.startswith("us-") or part.startswith("ap-"):
                            self.endpoint = part
                            break
                    else:
                        # 如果没找到区域，默认使用 cn-shanghai
                        self.endpoint = "cn-shanghai"
                else:
                    self.endpoint = env_endpoint
        
        # 加载高级 ASR 参数
        if os.getenv("MAX_SENTENCE_SILENCE"):
            try:
                val = int(os.getenv("MAX_SENTENCE_SILENCE"))
                self.max_sentence_silence = val
                self.senior_max_silence = val  # 同步更新本地录音超时
            except ValueError:
                pass
        
        # 加载 SENIOR_MAX_SILENCE 环境变量（优先级更高）
        if os.getenv("SENIOR_MAX_SILENCE"):
            try:
                val = int(os.getenv("SENIOR_MAX_SILENCE"))
                self.senior_max_silence = val
                print(f"✅ Loaded SENIOR_MAX_SILENCE from .env: {val}ms")
            except ValueError:
                pass
        
        # 加载 VAD_SENSITIVITY 环境变量
        if os.getenv("VAD_SENSITIVITY"):
            try:
                val = int(os.getenv("VAD_SENSITIVITY"))
                self.vad_sensitivity = val
                print(f"✅ Loaded VAD_SENSITIVITY from .env: {val}")
            except ValueError:
                pass
        
        # 加载 SILENCE_THRESHOLD 环境变量
        if os.getenv("SILENCE_THRESHOLD"):
            try:
                val = int(os.getenv("SILENCE_THRESHOLD"))
                self.silence_threshold = val
                print(f"✅ Loaded SILENCE_THRESHOLD from .env: {val}")
            except ValueError:
                pass
    
    def get_websocket_url(self) -> str:
        """获取WebSocket连接URL"""
        region_map = {
            "cn-shanghai": "wss://nls-gateway.cn-shanghai.aliyuncs.com/ws/v1",
            "cn-beijing": "wss://nls-gateway.cn-beijing.aliyuncs.com/ws/v1",
            "cn-shenzhen": "wss://nls-gateway.cn-shenzhen.aliyuncs.com/ws/v1",
            "cn-hangzhou": "wss://nls-gateway.cn-hangzhou.aliyuncs.com/ws/v1",
        }
        endpoint = self.endpoint or self.region
        return region_map.get(endpoint, f"wss://nls-gateway.{endpoint}.aliyuncs.com/ws/v1")


@dataclass
class SafetyPolicy:
    """Safety policy configuration for high-risk operations."""

    enable_payment_interception: bool = True
    enable_transfer_interception: bool = True
    enable_deletion_interception: bool = True
    require_confirmation_for_payment: bool = True
    require_confirmation_for_transfer: bool = True
    require_confirmation_for_deletion: bool = True
    log_all_safety_events: bool = True
    confirmation_timeout: int = 30  # seconds


@dataclass
class DialectConfig:
    """Configuration for dialect detection and normalization."""

    enable_dialect_detection: bool = True
    supported_dialects: list[str] = field(
        default_factory=lambda: ["普通话", "粤语", "四川话", "上海话", "东北话"]
    )
    dialect_mapping: dict[str, dict[str, str]] = field(
        default_factory=lambda: {
            "粤语": {
                "我": "我",
                "你": "你",
                "他": "佢",
                "的": "嘅",
                "了": "咗",
                "在": "喺",
            },
            "四川话": {
                "我": "我",
                "你": "你",
                "他": "他",
                "的": "的",
                "了": "了",
                "在": "在",
            },
        }
    )
    auto_normalize: bool = True


@dataclass
class SeniorDialogConfig:
    """Configuration for senior-friendly dialog management."""

    enable_intent_clarification: bool = True
    enable_confusion_detection: bool = True
    max_clarification_rounds: int = 3
    friendly_response_style: str = "patient"  # Options: "patient", "simple", "detailed"
    enable_guidance: bool = True
    enable_help_suggestions: bool = True


@dataclass
class SilverConfig:
    """
    Extended configuration for Silver Agent.

    Combines AgentConfig and ModelConfig to provide
    all configuration options for the Silver Agent system.
    """

    # Agent Configuration (from AgentConfig)
    max_steps: int = 100
    device_id: str | None = None
    lang: str = "cn"
    system_prompt: str | None = None
    verbose: bool = True

    # Model Configuration (from ModelConfig)
    base_url: str = "https://open.bigmodel.cn/api/paas/v4"
    api_key: str = "c5fb111a32354f50bacde7f5f5fa1cad.tGtZcvMLcMHl1g2G"
    model_name: str = "autoglm-phone"
    max_tokens: int = 3000
    temperature: float = 0.0
    top_p: float = 0.85
    frequency_penalty: float = 0.2
    extra_body: dict[str, Any] = field(default_factory=dict)

    # ASR Configuration
    asr_config: ASRConfig = field(default_factory=ASRConfig)

    # Safety Policy Configuration
    safety_policy: SafetyPolicy = field(default_factory=SafetyPolicy)

    # Dialect Configuration (attached to asr_config for easier access)
    # Note: This is also accessible via asr_config.dialect_config
    dialect_config: DialectConfig = field(default_factory=DialectConfig)

    # Senior Dialog Configuration
    dialog_config: SeniorDialogConfig = field(default_factory=SeniorDialogConfig)

    # Voice Input Configuration
    enable_voice_input: bool = True
    voice_input_timeout: int = 10  # seconds
    max_voice_retries: int = 3

    # Error Handling Configuration
    enable_friendly_errors: bool = True
    error_retry_count: int = 2
    
    # Geek Mode: VAD Tuning
    vad_sensitivity: int = 1  # 0-3, passed to ASRConfig
    silence_threshold: int = 500  # Passed to ASRConfig

    def __post_init__(self):
        """Initialize configuration after creation."""
        # Initialize system prompt if not provided
        if self.system_prompt is None:
            from phone_agent.config import get_system_prompt

            self.system_prompt = get_system_prompt(self.lang)

        # Attach dialect_config to asr_config for backward compatibility
        if not hasattr(self.asr_config, 'dialect_config'):
            self.asr_config.dialect_config = self.dialect_config
        
        # Geek Mode: Pass VAD parameters to ASRConfig
        self.asr_config.vad_sensitivity = self.vad_sensitivity
        self.asr_config.silence_threshold = self.silence_threshold

    def to_agent_config(self) -> AgentConfig:
        """Convert to AgentConfig for compatibility."""
        return AgentConfig(
            max_steps=self.max_steps,
            device_id=self.device_id,
            lang=self.lang,
            system_prompt=self.system_prompt,
            verbose=self.verbose,
        )

    def to_model_config(self) -> ModelConfig:
        """Convert to ModelConfig for compatibility."""
        return ModelConfig(
            base_url=self.base_url,
            api_key=self.api_key,
            model_name=self.model_name,
            max_tokens=self.max_tokens,
            temperature=self.temperature,
            top_p=self.top_p,
            frequency_penalty=self.frequency_penalty,
            extra_body=self.extra_body,
        )

    def update_safety_policy(self, **kwargs: Any) -> None:
        """
        Update safety policy configuration.

        Args:
            **kwargs: Safety policy parameters to update.
        """
        for key, value in kwargs.items():
            if hasattr(self.safety_policy, key):
                setattr(self.safety_policy, key, value)
            else:
                raise ValueError(f"Unknown safety policy parameter: {key}")

    def update_asr_config(self, **kwargs: Any) -> None:
        """
        Update ASR configuration.

        Args:
            **kwargs: ASR configuration parameters to update.
        """
        for key, value in kwargs.items():
            if hasattr(self.asr_config, key):
                setattr(self.asr_config, key, value)
            else:
                raise ValueError(f"Unknown ASR configuration parameter: {key}")

    def update_dialect_config(self, **kwargs: Any) -> None:
        """
        Update dialect configuration.

        Args:
            **kwargs: Dialect configuration parameters to update.
        """
        for key, value in kwargs.items():
            if hasattr(self.dialect_config, key):
                setattr(self.dialect_config, key, value)
            else:
                raise ValueError(f"Unknown dialect configuration parameter: {key}")

    def update_dialog_config(self, **kwargs: Any) -> None:
        """
        Update dialog configuration.

        Args:
            **kwargs: Dialog configuration parameters to update.
        """
        for key, value in kwargs.items():
            if hasattr(self.dialog_config, key):
                setattr(self.dialog_config, key, value)
            else:
                raise ValueError(f"Unknown dialog configuration parameter: {key}")

