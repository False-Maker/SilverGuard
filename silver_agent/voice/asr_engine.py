"""ASR Engine Strategy Pattern Implementation."""

import logging
import os
from abc import ABC, abstractmethod
from typing import Any

logger = logging.getLogger(__name__)


class ASREngine(ABC):
    """
    抽象 ASR 引擎基类。
    
    定义统一的语音识别接口，支持多种 ASR 服务提供商。
    """

    @abstractmethod
    def transcribe(self, audio_data: bytes) -> str:
        """
        将音频数据转换为文本。
        
        Args:
            audio_data: 原始音频数据（PCM格式，16kHz，单声道）。
            
        Returns:
            识别出的文本字符串。
            
        Raises:
            ValueError: 当音频数据为空或格式不正确时。
            Exception: 当识别失败时。
        """
        pass

    @abstractmethod
    def is_available(self) -> bool:
        """
        检查 ASR 引擎是否可用（配置完整且可连接）。
        
        Returns:
            True 如果引擎可用，False 否则。
        """
        pass


class AliyunASR(ASREngine):
    """
    阿里云 ASR 引擎实现。
    
    使用阿里云智能语音交互（NLS）服务进行语音识别。
    从环境变量或配置中读取凭证信息。
    """

    def __init__(self, config: Any | None = None):
        """
        初始化阿里云 ASR 引擎。
        
        Args:
            config: ASRConfig 配置对象。如果为 None，则从环境变量读取。
        """
        self.config = config
        
        # 从配置或环境变量读取凭证
        if config:
            self.access_key_id = config.access_key_id or os.getenv("ALIYUN_ACCESS_KEY_ID", "")
            self.access_key_secret = config.access_key_secret or os.getenv("ALIYUN_ACCESS_KEY_SECRET", "")
            self.app_key = config.app_key or os.getenv("ALIYUN_APP_KEY", "")
            self.endpoint = config.endpoint or os.getenv("ALIYUN_ENDPOINT", "cn-shanghai")
        else:
            self.access_key_id = os.getenv("ALIYUN_ACCESS_KEY_ID", "")
            self.access_key_secret = os.getenv("ALIYUN_ACCESS_KEY_SECRET", "")
            self.app_key = os.getenv("ALIYUN_APP_KEY", "")
            self.endpoint = os.getenv("ALIYUN_ENDPOINT", "cn-shanghai")
        
        # 初始化 ASR 客户端（优先使用官方 Python SDK 封装）
        self._client = None
        self._initialized = False
        
        # 检查配置是否完整
        if self.access_key_id and self.access_key_secret and self.app_key:
            try:
                # 使用基于官方 SDK 的客户端实现，避免直接手写 WebSocket 协议
                from silver_agent.voice.alibaba_asr_client import AliyunNlsSDKClient
                
                # 确保 config 有 region 属性
                if config and hasattr(config, "__post_init__"):
                    try:
                        config.__post_init__()
                    except Exception:
                        pass
                
                if config and (not hasattr(config, "region") or not config.region):
                    config.region = getattr(config, "endpoint", "cn-shanghai")
                
                self._client = AliyunNlsSDKClient(config or self)
                self._initialized = True
                logger.info("AliyunASR 引擎初始化成功（使用官方 Python SDK 客户端）")
            except ImportError as e:
                logger.warning(
                    "无法导入 Aliyun NLS SDK 客户端: "
                    f"{e}。请按照官方文档安装 SDK 并在 SDK 根目录执行 `python -m pip install .`，"
                    "文档参考: https://help.aliyun.com/zh/isi/developer-reference/sdk-for-python-2"
                )
                self._initialized = False
            except Exception as e:
                logger.warning(f"Aliyun NLS SDK 客户端初始化失败: {e}")
                self._initialized = False
        else:
            logger.debug("阿里云 ASR 配置不完整：缺少 AccessKey / Secret 或 AppKey")
            self._initialized = False

    def transcribe(self, audio_data: bytes) -> str:
        """
        使用阿里云 ASR 服务进行语音识别。
        
        Args:
            audio_data: 原始音频数据。
            
        Returns:
            识别出的文本字符串。
            
        Raises:
            ValueError: 当音频数据为空时。
            RuntimeError: 当客户端未初始化或未实现时。
            Exception: 当识别失败时。
        """
        if not audio_data:
            raise ValueError("音频数据为空")
        
        if not self._initialized or not self._client:
            raise RuntimeError(
                "阿里云 ASR 客户端未初始化。"
                "请确认已按照官方文档安装并配置 Python SDK："
                "https://help.aliyun.com/zh/isi/developer-reference/sdk-for-python-2"
            )
        
        try:
            # 官方 SDK 客户端是同步实现，直接调用即可
            return self._client.recognize_stream(audio_data)
        except Exception as e:
            logger.error(f"阿里云ASR识别失败: {e}")
            raise RuntimeError(f"语音识别失败: {e}") from e

    def is_available(self) -> bool:
        """
        检查阿里云 ASR 是否可用。
        
        Returns:
            True 如果配置完整且客户端已初始化。
        """
        # 检查必要的配置项和客户端状态
        if not self.access_key_id or not self.access_key_secret:
            return False
        
        # 检查客户端是否已成功初始化
        return self._initialized and self._client is not None


class LocalWhisperASR(ASREngine):
    """
    本地 Whisper ASR 引擎实现。
    
    使用 faster_whisper 或 openai-whisper 进行离线语音识别。
    适合隐私敏感场景或网络不稳定环境。
    """

    def __init__(self, config: Any | None = None):
        """
        初始化本地 Whisper ASR 引擎。
        
        Args:
            config: ASRConfig 配置对象。如果为 None，则使用默认配置。
        """
        self.config = config
        
        # 从配置或环境变量读取参数
        self.model_size = os.getenv("WHISPER_MODEL_SIZE", "base")
        self.device = os.getenv("WHISPER_DEVICE", "cpu")  # cpu 或 cuda
        self.language = getattr(config, "language", "zh") if config else "zh"
        
        if config:
            self.model_size = getattr(config, "whisper_model_size", self.model_size)
            self.device = getattr(config, "whisper_device", self.device)
        
        # 初始化 Whisper 模型
        self._model = None
        self._whisper_type = None  # "faster_whisper" 或 "openai_whisper"
        
        try:
            # 优先尝试 faster_whisper（性能更好）
            try:
                from faster_whisper import WhisperModel
                self._model = WhisperModel(
                    self.model_size,
                    device=self.device,
                    compute_type="int8" if self.device == "cpu" else "float16"
                )
                self._whisper_type = "faster_whisper"
                logger.info(f"使用 faster_whisper，模型: {self.model_size}, 设备: {self.device}")
            except ImportError:
                # 回退到 openai-whisper
                try:
                    import whisper
                    self._model = whisper.load_model(self.model_size)
                    self._whisper_type = "openai_whisper"
                    logger.info(f"使用 openai-whisper，模型: {self.model_size}")
                except ImportError:
                    logger.warning("未安装 faster-whisper 或 openai-whisper，本地 ASR 将不可用")
                    self._model = None
        except Exception as e:
            logger.error(f"Whisper 模型加载失败: {e}")
            self._model = None

    def transcribe(self, audio_data: bytes) -> str:
        """
        使用本地 Whisper 模型进行语音识别。
        
        Args:
            audio_data: 原始音频数据（PCM 格式，16kHz，单声道）。
            
        Returns:
            识别出的文本字符串。
            
        Raises:
            ValueError: 当音频数据为空时。
            RuntimeError: 当模型未加载时。
            Exception: 当识别失败时。
        """
        if not audio_data:
            raise ValueError("音频数据为空")
        
        if not self._model:
            raise RuntimeError("Whisper 模型未加载，请检查依赖安装")
        
        try:
            import numpy as np
            import io
            
            # 将音频数据转换为 numpy 数组
            # 假设输入是 16-bit PCM，单声道，16kHz
            audio_array = np.frombuffer(audio_data, dtype=np.int16).astype(np.float32) / 32768.0
            
            if self._whisper_type == "faster_whisper":
                # faster_whisper API
                segments, info = self._model.transcribe(
                    audio_array,
                    language=self.language,
                    beam_size=5
                )
                # 合并所有片段
                text_parts = [segment.text for segment in segments]
                text = " ".join(text_parts).strip()
            else:
                # openai-whisper API
                result = self._model.transcribe(
                    io.BytesIO(audio_data),
                    language=self.language
                )
                text = result["text"].strip()
            
            logger.debug(f"Whisper 识别结果: {text}")
            return text
        except ImportError:
            raise RuntimeError("numpy 未安装，无法处理音频数据")
        except Exception as e:
            logger.error(f"Whisper 识别失败: {e}")
            raise

    def is_available(self) -> bool:
        """
        检查本地 Whisper 是否可用。
        
        Returns:
            True 如果模型已加载且可用。
        """
        return self._model is not None


def get_asr_engine(config: Any | None = None) -> ASREngine:
    """
    ASR 引擎工厂方法。
    
    根据配置或环境变量中的 ASR_PROVIDER 自动初始化对应的引擎。
    
    Args:
        config: ASRConfig 配置对象。如果为 None，则从环境变量读取。
        
    Returns:
        初始化好的 ASREngine 实例。
        
    Raises:
        ValueError: 当指定的提供商不支持或配置无效时。
        ImportError: 当必要的依赖库未安装时。
        RuntimeError: 当引擎初始化失败时。
    """
    # 1. 从 config 或环境变量读取 ASR_PROVIDER
    provider = os.getenv("ASR_PROVIDER", "").lower()
    
    if config:
        provider = getattr(config, "provider", provider).lower() or "aliyun"
    
    # 如果都没有设置，默认使用 aliyun
    if not provider:
        provider = "aliyun"
    
    logger.info(f"初始化 ASR 引擎，提供商: {provider}")
    
    # 2. 根据 provider 值选择对应的引擎类
    if provider in ["aliyun", "alibaba"]:
        try:
            engine = AliyunASR(config)
            if not engine.is_available():
                # 只在debug级别记录，避免在没有配置时产生过多警告
                logger.debug("阿里云 ASR 引擎配置不完整（如不使用语音功能可忽略此信息）")
            return engine
        except ImportError as e:
            raise ImportError(
                "阿里云 ASR 依赖未安装。请运行: pip install requests"
            ) from e
        except Exception as e:
            raise RuntimeError(f"阿里云 ASR 引擎初始化失败: {e}") from e
    elif provider in ["whisper", "local", "faster_whisper", "openai_whisper"]:
        try:
            engine = LocalWhisperASR(config)
            if not engine.is_available():
                raise RuntimeError(
                    "Whisper 模型未加载。请安装依赖: pip install faster-whisper 或 pip install openai-whisper"
                )
            return engine
        except ImportError as e:
            raise ImportError(
                "Whisper 依赖未安装。请运行: pip install faster-whisper 或 pip install openai-whisper"
            ) from e
        except Exception as e:
            raise RuntimeError(f"Whisper ASR 引擎初始化失败: {e}") from e
    elif provider in ["sherpa", "sherpa-ncnn", "offline"]:
        try:
            from silver_agent.voice.sherpa_asr import SherpaASR
            engine = SherpaASR(config)
            if not engine.is_available():
                raise RuntimeError(
                    "Sherpa-ncnn 模型未加载。请设置 SHERPA_MODEL_PATH 环境变量或 offline_model_path 配置项。"
                    "模型下载: https://github.com/k2-fsa/sherpa-ncnn/releases"
                )
            return engine
        except ImportError as e:
            raise ImportError(
                "sherpa-ncnn 未安装。请运行: pip install sherpa-ncnn"
            ) from e
        except Exception as e:
            raise RuntimeError(f"Sherpa ASR 引擎初始化失败: {e}") from e
    else:
        raise ValueError(
            f"不支持的 ASR 提供商: {provider}。"
            f"支持的选项: aliyun, whisper, local, sherpa, offline"
        )

