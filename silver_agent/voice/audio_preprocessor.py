"""音频预处理器实现。"""

import logging
from typing import Any, Dict, Optional

try:
    import numpy as np
    NUMPY_AVAILABLE = True
except ImportError:
    NUMPY_AVAILABLE = False

try:
    import webrtcvad
    WEBRTCVAD_AVAILABLE = True
except ImportError:
    WEBRTCVAD_AVAILABLE = False

try:
    from scipy import signal
    SCIPY_AVAILABLE = True
except ImportError:
    SCIPY_AVAILABLE = False

logger = logging.getLogger(__name__)


class AudioPreprocessor:
    """
    音频预处理器。
    
    提供音频降噪、音量标准化、质量评估等功能。
    支持多种降噪算法：低通滤波、谱减法、维纳滤波。
    支持自适应音量调整和回声消除。
    """
    
    def __init__(self, config: Any):
        """
        初始化音频预处理器。
        
        Args:
            config: ASRConfig配置对象
        """
        self.config = config
        self.sample_rate = getattr(config, 'sample_rate', 16000)
        
        # 降噪算法选择：'lowpass', 'spectral_subtraction', 'wiener', 'adaptive'
        self.noise_reduction_method = getattr(config, 'noise_reduction_method', 'adaptive')
        
        # 自适应音量调整
        self.enable_adaptive_volume = getattr(config, 'enable_adaptive_volume', True)
        self.volume_history = []  # 用于自适应音量调整的历史记录
        self.target_volume = 0.7  # 目标音量比例
        
        # 回声消除
        self.enable_echo_cancellation = getattr(config, 'enable_echo_cancellation', False)
        self.echo_reference = None  # 回声参考信号
        
        # VAD语音活动检测
        if WEBRTCVAD_AVAILABLE:
            self.vad = webrtcvad.Vad(2)  # 中等敏感度
        else:
            self.vad = None
            logger.warning("webrtcvad未安装，将禁用VAD检测")
        
        if not NUMPY_AVAILABLE:
            logger.warning("numpy未安装，音频预处理功能将受限")
    
    def preprocess(self, audio_data: bytes) -> bytes:
        """
        音频预处理主函数。
        
        Args:
            audio_data: 原始音频数据
            
        Returns:
            处理后的音频数据
        """
        if not NUMPY_AVAILABLE:
            logger.debug("numpy未安装，跳过音频预处理")
            return audio_data
        
        try:
            # 转换为numpy数组
            audio_np = np.frombuffer(audio_data, dtype=np.int16)
            
            # 回声消除（如果启用）
            if self.enable_echo_cancellation:
                audio_np = self.echo_cancellation(audio_np)
            
            # 降噪处理
            audio_np = self.noise_reduction(audio_np)
            
            # 音量标准化（自适应或固定）
            if self.enable_adaptive_volume:
                audio_np = self.adaptive_normalize_volume(audio_np)
            else:
                audio_np = self.normalize_volume(audio_np)
            
            # 转回bytes
            return audio_np.astype(np.int16).tobytes()
        except Exception as e:
            logger.error(f"音频预处理错误: {e}")
            return audio_data
    
    def noise_reduction(self, audio_np: np.ndarray) -> np.ndarray:
        """
        降噪处理，支持多种算法。
        
        Args:
            audio_np: 音频numpy数组
            
        Returns:
            降噪后的音频数组
        """
        if not SCIPY_AVAILABLE or not NUMPY_AVAILABLE:
            return audio_np
        
        try:
            method = self.noise_reduction_method.lower()
            
            if method == 'lowpass':
                return self._lowpass_filter(audio_np)
            elif method == 'spectral_subtraction':
                return self._spectral_subtraction(audio_np)
            elif method == 'wiener':
                return self._wiener_filter(audio_np)
            elif method == 'adaptive':
                # 自适应选择：根据音频质量选择算法
                quality = self._quick_quality_check(audio_np)
                if quality < 0.3:
                    return self._spectral_subtraction(audio_np)
                elif quality < 0.6:
                    return self._wiener_filter(audio_np)
                else:
                    return self._lowpass_filter(audio_np)
            else:
                # 默认使用低通滤波
                return self._lowpass_filter(audio_np)
        except Exception as e:
            logger.debug(f"降噪处理错误: {e}，使用原始音频")
            return audio_np
    
    def _lowpass_filter(self, audio_np: np.ndarray) -> np.ndarray:
        """低通滤波器降噪"""
        nyquist = self.sample_rate / 2
        cutoff = 8000  # 8kHz截止频率
        normal_cutoff = cutoff / nyquist
        b, a = signal.butter(4, normal_cutoff, btype='low', analog=False)
        audio_float = signal.filtfilt(b, a, audio_np.astype(np.float32))
        return audio_float.astype(np.int16)
    
    def _spectral_subtraction(self, audio_np: np.ndarray) -> np.ndarray:
        """
        谱减法降噪。
        估计噪声谱，从信号谱中减去噪声谱。
        """
        try:
            # 简化的谱减法实现
            # 将音频分成帧进行频域处理
            frame_length = int(self.sample_rate * 0.025)  # 25ms帧
            hop_length = int(self.sample_rate * 0.010)  # 10ms跳跃
            
            audio_float = audio_np.astype(np.float32) / 32768.0
            
            # 估计噪声谱（使用前几帧）
            noise_frames = min(10, len(audio_float) // frame_length)
            noise_power = 0.0
            
            for i in range(min(noise_frames, len(audio_float) // frame_length)):
                start = i * frame_length
                end = min(start + frame_length, len(audio_float))
                frame = audio_float[start:end]
                noise_power += np.mean(frame ** 2)
            
            if noise_frames > 0:
                noise_power /= noise_frames
            
            # 应用谱减法
            alpha = 2.0  # 过减因子
            beta = 0.01  # 谱下限因子
            
            processed = np.zeros_like(audio_float)
            for i in range(0, len(audio_float) - frame_length, hop_length):
                frame = audio_float[i:i + frame_length]
                frame_power = np.mean(frame ** 2)
                
                if frame_power > alpha * noise_power:
                    # 保留信号
                    gain = max(beta, 1.0 - alpha * noise_power / (frame_power + 1e-10))
                    processed[i:i + frame_length] = frame * gain
                else:
                    # 噪声帧，衰减
                    processed[i:i + frame_length] = frame * beta
            
            return (processed * 32768.0).astype(np.int16)
        except Exception as e:
            logger.debug(f"谱减法降噪错误: {e}，使用低通滤波")
            return self._lowpass_filter(audio_np)
    
    def _wiener_filter(self, audio_np: np.ndarray) -> np.ndarray:
        """
        维纳滤波降噪。
        基于最小均方误差的降噪方法。
        """
        try:
            audio_float = audio_np.astype(np.float32)
            
            # 估计噪声功率（使用信号的前10%）
            noise_length = len(audio_float) // 10
            noise_power = np.var(audio_float[:noise_length])
            
            # 信号功率
            signal_power = np.var(audio_float)
            
            # 维纳滤波增益
            if signal_power > noise_power:
                snr = signal_power / (noise_power + 1e-10)
                gain = snr / (snr + 1.0)
            else:
                gain = 0.1  # 低信噪比时大幅衰减
            
            # 应用增益
            filtered = audio_float * gain
            
            # 额外的低通滤波平滑
            nyquist = self.sample_rate / 2
            cutoff = 7000
            normal_cutoff = cutoff / nyquist
            b, a = signal.butter(3, normal_cutoff, btype='low', analog=False)
            filtered = signal.filtfilt(b, a, filtered)
            
            return filtered.astype(np.int16)
        except Exception as e:
            logger.debug(f"维纳滤波降噪错误: {e}，使用低通滤波")
            return self._lowpass_filter(audio_np)
    
    def _quick_quality_check(self, audio_np: np.ndarray) -> float:
        """快速质量检查，返回0-1之间的质量分数"""
        if len(audio_np) == 0:
            return 0.0
        
        try:
            # 基于信号功率和方差估算质量
            signal_power = np.mean(audio_np ** 2)
            noise_estimate = np.var(audio_np)
            
            if noise_estimate > 1e-10:
                snr_linear = signal_power / noise_estimate
                snr_db = 10 * np.log10(snr_linear) if snr_linear > 0 else 0
                # 将SNR映射到0-1质量分数（20dB以上为1.0）
                quality = min(1.0, max(0.0, (snr_db + 10) / 30))
            else:
                quality = 1.0
            
            return float(quality)
        except Exception:
            return 0.5
    
    def normalize_volume(self, audio_np: np.ndarray) -> np.ndarray:
        """
        音量标准化（固定模式）。
        
        Args:
            audio_np: 音频numpy数组
            
        Returns:
            标准化后的音频数组
        """
        if not NUMPY_AVAILABLE:
            return audio_np
        
        try:
            if len(audio_np) == 0:
                return audio_np
            
            max_val = np.max(np.abs(audio_np))
            if max_val > 0:
                # 标准化到80%音量，避免削波
                audio_np = (audio_np / max_val * 32767 * 0.8).astype(np.int16)
            return audio_np
        except Exception as e:
            logger.debug(f"音量标准化错误: {e}")
            return audio_np
    
    def adaptive_normalize_volume(self, audio_np: np.ndarray) -> np.ndarray:
        """
        自适应音量标准化。
        根据历史音量自动调整目标音量，避免音量突变。
        
        Args:
            audio_np: 音频numpy数组
            
        Returns:
            标准化后的音频数组
        """
        if not NUMPY_AVAILABLE:
            return audio_np
        
        try:
            if len(audio_np) == 0:
                return audio_np
            
            max_val = np.max(np.abs(audio_np))
            
            # 计算当前音量水平（归一化到0-1）
            current_volume_level = max_val / 32767.0 if max_val > 0 else 0.0
            
            # 更新音量历史（保留最近10次记录）
            self.volume_history.append(current_volume_level)
            if len(self.volume_history) > 10:
                self.volume_history.pop(0)
            
            # 计算平均音量水平
            if len(self.volume_history) > 0:
                avg_volume = np.mean(self.volume_history)
            else:
                avg_volume = current_volume_level
            
            # 自适应调整目标音量
            # 如果平均音量偏低，提高目标音量；如果偏高，降低目标音量
            if avg_volume < 0.3:
                target_volume = min(0.9, self.target_volume * 1.1)
            elif avg_volume > 0.8:
                target_volume = max(0.5, self.target_volume * 0.9)
            else:
                target_volume = self.target_volume
            
            # 平滑调整（避免突变）
            self.target_volume = 0.9 * self.target_volume + 0.1 * target_volume
            
            # 应用标准化
            if max_val > 0:
                audio_np = (audio_np / max_val * 32767 * self.target_volume).astype(np.int16)
            
            return audio_np
        except Exception as e:
            logger.debug(f"自适应音量标准化错误: {e}，使用固定模式")
            return self.normalize_volume(audio_np)
    
    def echo_cancellation(self, audio_np: np.ndarray) -> np.ndarray:
        """
        回声消除（简化实现）。
        
        Args:
            audio_np: 音频numpy数组
            
        Returns:
            消除回声后的音频数组
        """
        if not NUMPY_AVAILABLE:
            return audio_np
        
        try:
            # 简化的回声消除：使用自适应滤波器
            # 实际应用中需要回声参考信号
            
            if self.echo_reference is not None and len(self.echo_reference) == len(audio_np):
                # 如果有回声参考信号，进行回声抵消
                echo_estimate = self.echo_reference * 0.1  # 简化的回声估计
                audio_np = audio_np - echo_estimate.astype(np.int16)
            else:
                # 简单的回声抑制：使用高通滤波器去除低频回声
                nyquist = self.sample_rate / 2
                cutoff = 300  # 300Hz高通
                normal_cutoff = cutoff / nyquist
                b, a = signal.butter(2, normal_cutoff, btype='high', analog=False)
                audio_float = signal.filtfilt(b, a, audio_np.astype(np.float32))
                audio_np = audio_float.astype(np.int16)
            
            return audio_np
        except Exception as e:
            logger.debug(f"回声消除错误: {e}，使用原始音频")
            return audio_np
    
    def set_echo_reference(self, reference_audio: np.ndarray) -> None:
        """
        设置回声参考信号。
        
        Args:
            reference_audio: 回声参考音频数组（通常是播放的音频）
        """
        self.echo_reference = reference_audio
    
    def detect_voice_activity(self, audio_data: bytes) -> bool:
        """
        语音活动检测。
        
        Args:
            audio_data: 音频数据
            
        Returns:
            是否检测到语音
        """
        if not self.vad:
            return True
        
        try:
            frame_duration_ms = len(audio_data) * 1000 // (self.sample_rate * 2)
            if frame_duration_ms in [10, 20, 30]:
                return self.vad.is_speech(audio_data, self.sample_rate)
            return True
        except Exception as e:
            logger.debug(f"VAD检测错误: {e}")
            return True
    
    def assess_audio_quality(self, audio_data: bytes) -> Dict[str, Any]:
        """
        评估音频质量。
        
        Args:
            audio_data: 音频数据
            
        Returns:
            质量评估结果字典
        """
        if not NUMPY_AVAILABLE:
            return {
                "snr": 0.0,
                "volume": 0.0,
                "quality": "unknown",
                "suggestions": []
            }
        
        try:
            if len(audio_data) == 0:
                return {
                    "snr": 0.0,
                    "volume": 0.0,
                    "quality": "unknown",
                    "suggestions": ["音频数据为空"]
                }
            
            audio_np = np.frombuffer(audio_data, dtype=np.int16)
            
            if len(audio_np) == 0:
                return {
                    "snr": 0.0,
                    "volume": 0.0,
                    "quality": "unknown",
                    "suggestions": ["音频数据为空"]
                }
            
            # 计算信噪比（简化版本）
            signal_power = np.mean(audio_np ** 2)
            noise_power = np.var(audio_np)
            if noise_power > 1e-10:  # 避免除零或log(0)
                ratio = signal_power / noise_power
                snr = 10 * np.log10(ratio) if ratio > 0 else 0.0
            else:
                snr = float('inf')  # 噪声太小，认为是理想信号
            
            # 检测音量
            volume = np.max(np.abs(audio_np)) if len(audio_np) > 0 else 0.0
            
            # 评估质量
            quality = "good"
            suggestions = []
            
            if snr < 5:
                # quality = "poor"
                # suggestions.append("环境噪音较大，请到安静的地方")
                # 暂时降低警告级别，避免误报
                pass
            elif snr < 10:
                quality = "fair"
                suggestions.append("环境有些噪音，建议到更安静的地方")
            
            if volume < 1000:
                quality = "poor"
                suggestions.append("声音太小，请靠近麦克风")
            elif volume < 5000:
                if quality == "good":
                    quality = "fair"
                suggestions.append("声音较小，请靠近麦克风")
            
            return {
                "snr": float(snr),
                "volume": float(volume),
                "quality": quality,
                "suggestions": suggestions
            }
        except Exception as e:
            logger.error(f"音频质量评估错误: {e}")
            return {
                "snr": 0.0,
                "volume": 0.0,
                "quality": "unknown",
                "suggestions": ["无法评估音频质量"]
            }

