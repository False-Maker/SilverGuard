"""Intelligent Voice Recorder with VAD Integration."""

import logging
import queue
import time
from typing import Any, Generator, Optional

logger = logging.getLogger(__name__)

# 尝试导入依赖库
try:
    import sounddevice as sd
    SOUNDDEVICE_AVAILABLE = True
except ImportError:
    SOUNDDEVICE_AVAILABLE = False
    logger.warning("sounddevice 未安装，录音功能将不可用")

try:
    import webrtcvad
    WEBRTCVAD_AVAILABLE = True
except ImportError:
    WEBRTCVAD_AVAILABLE = False
    logger.warning("webrtcvad 未安装，VAD 功能将不可用")

try:
    import numpy as np
    NUMPY_AVAILABLE = True
except ImportError:
    NUMPY_AVAILABLE = False
    logger.warning("numpy 未安装，某些音频处理功能将不可用")


class VoiceRecorder:
    """
    智能录音机，集成 VAD（语音活动检测）。
    
    使用 sounddevice 进行流式录音，使用 webrtcvad 检测语音活动。
    当检测到人声开始时开始缓冲，当检测到静默超过阈值时认为一句话结束。
    """

    def __init__(self, config: Any):
        """
        初始化录音机。
        
        Args:
            config: ASRConfig 配置对象，包含录音相关参数：
                - sample_rate: 采样率（默认 16000）
                - channels: 声道数（默认 1）
                - chunk_size: 音频块大小（默认 1024）
                - senior_max_silence: 最大静默时间（毫秒，默认 1200）
        """
        self.config = config
        
        # Smart config reading: support both ASRConfig and SilverConfig
        # If SilverConfig is passed, use asr_config; otherwise use config directly
        asr_cfg = getattr(config, 'asr_config', config)
        
        self.sample_rate = getattr(asr_cfg, "sample_rate", 16000)
        self.channels = getattr(asr_cfg, "channels", 1)
        self.chunk_size = getattr(asr_cfg, "chunk_size", 1024)
        self.max_silence_ms = getattr(asr_cfg, "senior_max_silence", 1200)
        
        # Log the actual value being used for debugging
        logger.info(f"🎙️  Silence timeout: {self.max_silence_ms}ms")
        
        # 音频流
        self._stream: Optional[sd.InputStream] = None
        self._is_recording = False
        
        # 音频缓冲区
        self._audio_buffer: list[bytes] = []
        self._audio_queue: queue.Queue = queue.Queue(maxsize=100)
        
        # VAD 检测器
        vad_sensitivity = getattr(asr_cfg, "vad_sensitivity", 3)  # Max sensitivity (3) for best detection
        if WEBRTCVAD_AVAILABLE:
            # 使用配置的敏感度 (0-3, default 1)
            self._vad = webrtcvad.Vad(vad_sensitivity)
            logger.info(f"VAD initialized with sensitivity={vad_sensitivity}")
        else:
            self._vad = None
            logger.warning("VAD 不可用，将使用简单的音量检测")
        
        # Geek Mode: configurable volume threshold
        self._silence_threshold = getattr(asr_cfg, "silence_threshold", 200)  # Lowered to 200 for better sensitivity
        logger.info(f"Volume threshold set to {self._silence_threshold}")
        
        # 状态跟踪
        self._is_speaking = False
        self._silence_start_time: Optional[float] = None
        self._last_speech_time: Optional[float] = None
        
        # Real-time Stream Callback (for v2.0 WebSocket)
        self._stream_callback: Optional[Callable[[bytes], None]] = None
        
        # Speech Start Callback (for barge-in detection)
        self._speech_start_callback: Optional[Callable[[], None]] = None

    def set_stream_callback(self, callback: Callable[[bytes], None]):
        """Set a callback to receive raw audio chunks in real-time."""
        self._stream_callback = callback
    
    def set_speech_start_callback(self, callback: Callable[[], None]):
        """Set a callback that fires when speech starts (for barge-in detection)."""
        self._speech_start_callback = callback

    def start(self) -> None:
        """
        开始录音。
        
        Raises:
            RuntimeError: 如果录音已在进行中。
            ImportError: 如果 sounddevice 未安装。
        """
        if not SOUNDDEVICE_AVAILABLE:
            raise ImportError(
                "sounddevice 未安装。请运行: pip install sounddevice"
            )
        
        if self._is_recording:
            logger.warning("录音已在进行中")
            return
        
        try:
            # 1. 创建 sounddevice 输入流
            self._stream = sd.InputStream(
                samplerate=self.sample_rate,
                channels=self.channels,
                blocksize=self.chunk_size,
                dtype='int16',
                callback=self._audio_callback,
                latency='low'
            )
            
            # 2. 启动流
            self._stream.start()
            
            # 3. 重置状态变量
            self._is_recording = True
            self._audio_buffer.clear()
            self._is_speaking = False
            self._silence_start_time = None
            self._last_speech_time = None
            
            logger.info(f"开始录音 - 采样率: {self.sample_rate}Hz, 声道: {self.channels}, 块大小: {self.chunk_size}")
        except Exception as e:
            logger.error(f"启动录音失败: {e}")
            self._is_recording = False
            raise RuntimeError(f"无法启动录音: {e}") from e

    def stop(self) -> None:
        """
        停止录音。
        
        清理资源并停止音频流。
        """
        if not self._is_recording:
            return
        
        try:
            # 1. 停止音频流
            if self._stream:
                self._stream.stop()
                self._stream.close()
                self._stream = None
            
            # 2. 清理缓冲区
            self._audio_buffer.clear()
            while not self._audio_queue.empty():
                try:
                    self._audio_queue.get_nowait()
                except queue.Empty:
                    break
            
            # 3. 重置状态
            self._is_recording = False
            self._is_speaking = False
            self._silence_start_time = None
            self._last_speech_time = None
            
            logger.info("停止录音")
        except Exception as e:
            logger.error(f"停止录音时出错: {e}")
            self._is_recording = False

    def listen_packet(self) -> Generator[bytes, None, None]:
        """
        监听并生成完整的音频包（一句话）。
        
        这是一个生成器函数，持续监听麦克风：
        - 当检测到人声开始时，开始缓冲音频
        - 当检测到静默超过 max_silence_ms 时，认为一句话结束
        - yield 出完整的音频块
        
        Yields:
            bytes: 完整的音频数据块（一句话）。
            
        Raises:
            queue.Full: 当音频队列满时（需要处理以避免崩溃）。
            Exception: 其他录音错误。
        """
        if not self._is_recording:
            logger.warning("录音未启动，无法监听音频包")
            return
        
        logger.info(f"开始监听音频包，最大静默时间: {self.max_silence_ms}ms")
        
        current_buffer: list[bytes] = []
        max_silence_seconds = self.max_silence_ms / 1000.0
        
        from collections import deque
        # Pre-trigger buffer to capture 4.0s before speech detection (Extreme safeguard)
        # 16000Hz, 1024 samples/chunk => ~16 chunks per second => ~64 chunks for 4.0s
        pre_trigger_maxlen = int(4.0 * self.sample_rate / self.chunk_size) + 2
        pre_trigger_buffer = deque(maxlen=pre_trigger_maxlen)
        
        while self._is_recording:
            try:
                # 1. 从音频队列读取数据块（非阻塞）
                try:
                    audio_chunk = self._audio_queue.get(timeout=0.1)
                    # Always keep latest chunks in ring buffer
                    pre_trigger_buffer.append(audio_chunk)
                except queue.Empty:
                    # 队列为空，检查是否需要 yield 当前缓冲区
                    if current_buffer and self._last_speech_time:
                        silence_duration = time.time() - self._last_speech_time
                        if silence_duration >= max_silence_seconds:
                            # 静默时间超过阈值，yield 完整音频
                            complete_audio = b"".join(current_buffer)
                            if len(complete_audio) > 0:
                                logger.info(f"检测到句子结束，音频长度: {len(complete_audio)} 字节")
                                yield complete_audio
                            current_buffer.clear()
                            self._last_speech_time = None
                    continue
                
                # 2. 对每个数据块进行 VAD 检测
                is_speech = self._is_speech(audio_chunk)
                current_time = time.time()
                
                # 3. 如果检测到语音
                if is_speech:
                    if not self._is_speaking:
                        # 之前是静默状态，开始新的句子
                        logger.debug("检测到语音开始")
                        current_buffer.clear()
                        # Prepend the pre-trigger buffer to capture the start of speech
                        current_buffer.extend(pre_trigger_buffer)
                        self._is_speaking = True
                        
                        # Fire speech_start_callback (for barge-in detection)
                        if self._speech_start_callback:
                            try:
                                self._speech_start_callback()
                            except Exception as ex:
                                logger.error(f"Speech start callback error: {ex}")
                    
                    # 将音频块添加到缓冲区
                    current_buffer.append(audio_chunk)
                    self._last_speech_time = current_time
                    self._silence_start_time = None
                else:
                    # 4. 如果检测到静默
                    if self._is_speaking:
                        # 之前正在说话，现在进入静默
                        if self._silence_start_time is None:
                            self._silence_start_time = current_time
                        
                        # 检查静默持续时间
                        silence_duration = current_time - self._silence_start_time
                        
                        if silence_duration >= max_silence_seconds:
                            # 静默时间超过阈值，yield 完整音频
                            complete_audio = b"".join(current_buffer)
                            if len(complete_audio) > 0:
                                logger.info(f"检测到句子结束（静默 {silence_duration:.2f}s），音频长度: {len(complete_audio)} 字节")
                                yield complete_audio
                            current_buffer.clear()
                            self._is_speaking = False
                            self._silence_start_time = None
                            self._last_speech_time = None
                        else:
                            # 静默时间未超过阈值，继续缓冲（可能是句子中的停顿）
                            current_buffer.append(audio_chunk)
                    else:
                        # 一直处于静默状态，忽略数据
                        pass
                
            except queue.Full:
                # 5. 处理 queue.Full 异常
                logger.warning("音频队列已满，跳过当前数据块")
                continue
            except Exception as e:
                # 6. 处理其他异常
                logger.error(f"录音错误: {e}", exc_info=True)
                # 继续监听，不中断循环
                time.sleep(0.1)
                continue
        
        # 录音结束时，如果还有未发送的音频，yield 出来
        if current_buffer:
            complete_audio = b"".join(current_buffer)
            if len(complete_audio) > 0:
                logger.info("录音结束，发送剩余音频")
                yield complete_audio

    def _audio_callback(self, in_data, frame_count: int, time_info: dict, status) -> None:
        """
        音频流回调函数。
        
        Args:
            in_data: 输入的音频数据（numpy 数组）。
            frame_count: 帧数。
            time_info: 时间信息。
            status: 状态码。
        """
        # 1. 检查状态码
        if status:
            logger.warning(f"音频流状态: {status}")
        
        # 2. 将 numpy 数组转换为 bytes
        if not NUMPY_AVAILABLE:
            logger.error("numpy 未安装，无法处理音频数据")
            return
        
        try:
            import numpy as np
            
            # 确保数据是 int16 格式
            if in_data.dtype != np.int16:
                # 转换为 int16（假设输入是 float32，范围 -1.0 到 1.0）
                in_data = (in_data * 32767).astype(np.int16)
            
            audio_bytes = in_data.tobytes()
            
            # 2.5 Real-time Stream Callback (v2.0)
            if self._stream_callback:
                try:
                    self._stream_callback(audio_bytes)
                except Exception as ex:
                    logger.error(f"Stream callback failed: {ex}")

            # 3. 将数据放入队列（处理 queue.Full）
            try:
                self._audio_queue.put_nowait(audio_bytes)
            except queue.Full:
                # 队列已满，丢弃最旧的数据
                try:
                    self._audio_queue.get_nowait()  # 移除最旧的数据
                    self._audio_queue.put_nowait(audio_bytes)  # 添加新数据
                except queue.Empty:
                    pass  # 如果队列突然变空，忽略
        except Exception as e:
            logger.error(f"音频回调处理错误: {e}", exc_info=True)

    def _is_speech(self, audio_data: bytes) -> bool:
        """
        检测音频数据是否包含语音。
        
        Args:
            audio_data: 音频数据块（int16 PCM 格式）。
            
        Returns:
            True 如果检测到语音，False 否则。
        """
        if not audio_data or len(audio_data) == 0:
            return False
        
        # 1. 如果 VAD 可用，使用 webrtcvad 检测
        if self._vad and WEBRTCVAD_AVAILABLE:
            # webrtcvad 需要特定长度的帧：
            # - 10ms: 160 字节 (16kHz, 16-bit, 单声道)
            # - 20ms: 320 字节
            # - 30ms: 480 字节
            # 我们使用 30ms 帧（480 字节）
            frame_duration_ms = 30
            frame_size = int(self.sample_rate * frame_duration_ms / 1000 * 2)  # 2 bytes per sample
            
            # 如果数据块太小，填充零；如果太大，只处理第一个完整帧
            if len(audio_data) < frame_size:
                # 填充零到完整帧大小
                audio_data = audio_data + b'\x00' * (frame_size - len(audio_data))
            elif len(audio_data) > frame_size:
                # 只处理第一个完整帧
                audio_data = audio_data[:frame_size]
            
            try:
                # webrtcvad 需要 16kHz, 16-bit, 单声道，30ms 帧
                # WebRTC VAD considers 'speech-like' features, not just volume.
                is_speech = self._vad.is_speech(audio_data, self.sample_rate)
                return is_speech
                
            except Exception as e:
                logger.debug(f"VAD 检测失败，回退到音量检测: {e}")
                # 回退到音量检测
                return self._is_speech_by_volume(audio_data)
        
        # 2. 如果 VAD 不可用，使用简单的音量阈值检测
        return self._is_speech_by_volume(audio_data)
    
    def _is_speech_by_volume(self, audio_data: bytes) -> bool:
        """
        使用音量阈值检测语音（简单方法）。
        
        Args:
            audio_data: 音频数据块。
            
        Returns:
            True 如果音量超过阈值，False 否则。
        """
        if not NUMPY_AVAILABLE:
            # 如果没有 numpy，使用简单的字节阈值
            # 计算平均绝对值
            audio_array = bytearray(audio_data)
            if len(audio_array) == 0:
                return False
            
            # 转换为有符号整数（假设是小端序）
            samples = []
            for i in range(0, len(audio_array) - 1, 2):
                sample = int.from_bytes(audio_array[i:i+2], byteorder='little', signed=True)
                samples.append(abs(sample))
            
            if not samples:
                return False
            
            avg_amplitude = sum(samples) / len(samples)
            # Use configurable threshold (Geek Mode)
            return avg_amplitude > self._silence_threshold
        
        try:
            # 使用 numpy 计算 RMS（均方根）
            import numpy as np
            audio_array = np.frombuffer(audio_data, dtype=np.int16)
            
            # 计算 RMS
            rms = np.sqrt(np.mean(audio_array.astype(np.float32) ** 2))
            
            # Use configurable threshold (Geek Mode)
            return rms > self._silence_threshold
        except Exception as e:
            logger.debug(f"音量检测失败: {e}")
            # 如果检测失败，保守地返回 True（避免丢失语音）
            return True

    def __enter__(self):
        """上下文管理器入口。"""
        self.start()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """上下文管理器出口。"""
        self.stop()

