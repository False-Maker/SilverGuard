"""Sherpa-ncnn offline ASR engine implementation."""

import logging
import os
from typing import Any

from .asr_engine import ASREngine

logger = logging.getLogger(__name__)


class SherpaASR(ASREngine):
    """
    Sherpa-ncnn 离线 ASR 引擎实现。

    使用 sherpa-ncnn 进行本地语音识别，无需网络连接。
    适合隐私敏感场景或网络不稳定环境。

    模型下载地址: https://github.com/k2-fsa/sherpa-ncnn/releases
    推荐模型: sherpa-ncnn-streaming-zipformer-zh-14M-2023-02-23
    """

    def __init__(self, config: Any | None = None):
        """
        初始化 Sherpa-ncnn ASR 引擎。

        Args:
            config: ASRConfig 配置对象。如果为 None，则使用默认配置。
        """
        self.config = config

        # 从配置或环境变量读取模型路径
        self.model_path = os.getenv("SHERPA_MODEL_PATH", "")
        if config:
            self.model_path = getattr(config, "offline_model_path", self.model_path) or self.model_path

        self.sample_rate = getattr(config, "sample_rate", 16000) if config else 16000

        # 初始化 Sherpa 识别器
        self._recognizer = None
        self._stream = None

        if self.model_path and os.path.isdir(self.model_path):
            try:
                self._init_recognizer()
                logger.info(f"SherpaASR 引擎初始化成功，模型路径: {self.model_path}")
            except ImportError as e:
                logger.warning(
                    f"sherpa-ncnn 未安装: {e}。"
                    "请运行: pip install sherpa-ncnn"
                )
            except Exception as e:
                logger.error(f"Sherpa 模型加载失败: {e}")
        else:
            logger.debug(
                f"Sherpa 模型路径未配置或不存在: {self.model_path}。"
                "请设置 SHERPA_MODEL_PATH 环境变量或 offline_model_path 配置项。"
            )

    def _init_recognizer(self) -> None:
        """初始化 Sherpa-ncnn 识别器。"""
        import sherpa_ncnn

        # 自动检测模型文件
        tokens = os.path.join(self.model_path, "tokens.txt")
        encoder_param = self._find_file(self.model_path, "encoder", ".param")
        encoder_bin = self._find_file(self.model_path, "encoder", ".bin")
        decoder_param = self._find_file(self.model_path, "decoder", ".param")
        decoder_bin = self._find_file(self.model_path, "decoder", ".bin")
        joiner_param = self._find_file(self.model_path, "joiner", ".param")
        joiner_bin = self._find_file(self.model_path, "joiner", ".bin")

        # 检查必要文件
        required_files = [tokens, encoder_param, encoder_bin, decoder_param, decoder_bin, joiner_param, joiner_bin]
        missing = [f for f in required_files if not f or not os.path.exists(f)]
        if missing:
            raise FileNotFoundError(f"缺少模型文件: {missing}")

        # 创建识别器 (直接传入参数，适配 sherpa-ncnn 2.x API)
        self._recognizer = sherpa_ncnn.Recognizer(
            tokens=tokens,
            encoder_param=encoder_param,
            encoder_bin=encoder_bin,
            decoder_param=decoder_param,
            decoder_bin=decoder_bin,
            joiner_param=joiner_param,
            joiner_bin=joiner_bin,
            num_threads=2,
        )

        self._stream = self._recognizer.create_stream()

    def _find_file(self, directory: str, keyword: str, extension: str) -> str | None:
        """在目录中查找包含关键词和扩展名的文件。"""
        for filename in os.listdir(directory):
            if keyword in filename.lower() and filename.endswith(extension):
                return os.path.join(directory, filename)
        return None

    def transcribe(self, audio_data: bytes) -> str:
        """
        使用 Sherpa-ncnn 进行本地语音识别。

        Args:
            audio_data: 原始音频数据（PCM 格式，16kHz，单声道，16-bit）。

        Returns:
            识别出的文本字符串。

        Raises:
            ValueError: 当音频数据为空时。
            RuntimeError: 当识别器未初始化时。
        """
        if not audio_data:
            raise ValueError("音频数据为空")

        if not self._recognizer:
            raise RuntimeError(
                "Sherpa-ncnn 识别器未初始化。"
                "请检查模型路径配置和 sherpa-ncnn 安装。"
            )

        try:
            import numpy as np

            # 将音频数据转换为 numpy 数组 (16-bit PCM -> float32)
            audio_array = np.frombuffer(audio_data, dtype=np.int16).astype(np.float32) / 32768.0

            # 创建新的流进行识别
            stream = self._recognizer.create_stream()
            stream.accept_waveform(self.sample_rate, audio_array)

            # 标记输入结束
            tail_paddings = np.zeros(int(self.sample_rate * 0.5), dtype=np.float32)
            stream.accept_waveform(self.sample_rate, tail_paddings)
            stream.input_finished()

            # 解码
            while self._recognizer.is_ready(stream):
                self._recognizer.decode(stream)

            text = self._recognizer.get_result(stream).text.strip()
            logger.debug(f"Sherpa 识别结果: {text}")
            return text

        except ImportError:
            raise RuntimeError("numpy 未安装，无法处理音频数据")
        except Exception as e:
            logger.error(f"Sherpa 识别失败: {e}")
            raise

    def is_available(self) -> bool:
        """
        检查 Sherpa-ncnn 是否可用。

        Returns:
            True 如果识别器已初始化且可用。
        """
        return self._recognizer is not None
