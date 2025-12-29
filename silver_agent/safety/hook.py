"""Safety hook for intercepting high-risk operations."""

import logging
import time
from typing import Any, Callable, Optional

from .detector import HighRiskDetector


class SafetyHook:
    """
    Safety hook for intercepting and confirming high-risk operations.

    Provides interface for checking operations, requesting confirmation,
    and logging safety events.
    """

    def __init__(
        self,
        detector: HighRiskDetector,
        confirmation_callback: Callable[[str], bool] | None = None,
        tts_engine: Any | None = None,
        asr_engine: Any | None = None,
        recorder: Any | None = None,
    ):
        """
        Initialize safety hook.

        Args:
            detector: High-risk detector instance.
            confirmation_callback: Callback for requesting user confirmation.
            tts_engine: TTS engine for voice confirmation (optional).
            asr_engine: ASR engine for voice input (optional).
            recorder: Audio recorder for voice input (optional).
        """
        self.detector = detector
        self.confirmation_callback = confirmation_callback or self._default_confirmation
        self.tts_engine = tts_engine
        self.asr_engine = asr_engine
        self.recorder = recorder
        self.logger = logging.getLogger(__name__)
        
        # 检查是否支持语音确认
        self.voice_confirmation_enabled = (
            self.tts_engine is not None
            and self.asr_engine is not None
            and self.recorder is not None
            and hasattr(self.tts_engine, 'is_available')
            and hasattr(self.asr_engine, 'transcribe')
            and hasattr(self.recorder, 'listen_packet')
        )
        
        if self.voice_confirmation_enabled:
            self.voice_confirmation_enabled = (
                self.tts_engine.is_available()
                and self.asr_engine.is_available()
            )
        
        if self.voice_confirmation_enabled:
            self.logger.info("语音确认功能已启用")
        else:
            self.logger.info("语音确认功能未启用，将使用传统确认方式")

    def check_high_risk_operation(
        self, action: dict[str, Any]
    ) -> tuple[bool, bool]:
        """
        Check if operation is high-risk and request confirmation if needed.

        Args:
            action: Action dictionary or safety check data to check.

        Returns:
            Tuple of (is_high_risk, is_confirmed).
        """
        is_high_risk, risk_type = self.detector.check_high_risk(action)

        if not is_high_risk:
            return (False, True)

        # Log safety event
        self.logger.warning(f"🛡️ High-risk operation detected: {risk_type}")
        self._log_safety_event(action, risk_type, "intercepted")

        # Request confirmation
        message = self._generate_confirmation_message(risk_type, action)
        is_confirmed = self.request_human_confirmation(message)

        if is_confirmed:
            self.logger.info(f"✅ User confirmed {risk_type} operation")
            self._log_safety_event(action, risk_type, "confirmed")
        else:
            self.logger.warning(f"❌ User rejected {risk_type} operation")
            self._log_safety_event(action, risk_type, "rejected")

        return (True, is_confirmed)

    def request_human_confirmation(self, message: str) -> bool:
        """
        Request human confirmation for high-risk operation.
        
        支持语音+视觉双重确认：
        1. TTS 播报确认消息
        2. 显示视觉确认（通过 callback）
        3. 如果启用语音确认，监听用户语音回答

        Args:
            message: Confirmation message to display.

        Returns:
            True if confirmed, False if rejected.
        """
        # 如果启用语音确认，使用语音+视觉双重确认
        if self.voice_confirmation_enabled:
            return self._request_voice_confirmation(message)
        else:
            # 传统方式：只使用视觉确认
            return self.confirmation_callback(message)
    
    def _request_voice_confirmation(self, message: str) -> bool:
        """
        使用语音+视觉双重确认。
        
        流程：
        1. TTS 播报确认消息
        2. 显示视觉确认（通过 callback）
        3. 监听用户语音回答 "确认" 或 "取消"
        4. 返回确认结果

        Args:
            message: Confirmation message.

        Returns:
            True if confirmed, False if rejected.
        """
        try:
            # 1. TTS 播报确认消息
            tts_message = f"正在进行高风险操作：{message}，请确认"
            self.logger.info(f"TTS 播报: {tts_message}")
            
            if self.tts_engine:
                try:
                    self.tts_engine.speak(tts_message, wait=True)
                except Exception as e:
                    self.logger.warning(f"TTS 播报失败: {e}，继续使用视觉确认")
            
            # 2. 显示视觉确认（非阻塞）
            visual_confirmed = False
            if self.confirmation_callback:
                try:
                    # 在后台线程中显示视觉确认（这里简化处理，直接调用）
                    visual_confirmed = self.confirmation_callback(message)
                except Exception as e:
                    self.logger.warning(f"视觉确认失败: {e}")
            
            # 3. 监听用户语音回答
            voice_confirmed = self._listen_voice_confirmation()
            
            # 4. 综合判断：语音确认优先，如果没有语音输入则使用视觉确认
            if voice_confirmed is not None:
                return voice_confirmed
            else:
                return visual_confirmed
                
        except Exception as e:
            self.logger.error(f"语音确认过程出错: {e}，回退到视觉确认")
            return self.confirmation_callback(message)
    
    def _listen_voice_confirmation(self, timeout: float = 10.0) -> Optional[bool]:
        """
        监听用户语音确认回答。
        
        Args:
            timeout: 超时时间（秒），默认 10 秒。

        Returns:
            True 如果用户说"确认"，False 如果用户说"取消"，None 如果超时或未识别。
        """
        if not self.voice_confirmation_enabled:
            return None
        
        try:
            # 启动录音
            if self.recorder and not self.recorder._is_recording:
                self.recorder.start()
            
            # 确认关键词
            confirm_keywords = ["确认", "是的", "同意", "继续", "好的", "ok", "yes", "confirm"]
            cancel_keywords = ["取消", "不同意", "停止", "不要", "no", "cancel", "stop"]
            
            start_time = time.time()
            
            # 监听语音输入（最多等待 timeout 秒）
            # 使用生成器迭代
            packet_generator = self.recorder.listen_packet()
            
            while time.time() - start_time < timeout:
                try:
                    # 从录音机获取音频包（非阻塞，设置超时）
                    # 注意：listen_packet() 是生成器，需要迭代
                    try:
                        audio_packet = next(packet_generator)
                    except StopIteration:
                        # 生成器结束，重新创建
                        packet_generator = self.recorder.listen_packet()
                        time.sleep(0.1)  # 短暂等待
                        continue
                    
                    if not audio_packet or len(audio_packet) == 0:
                        continue
                    
                    # 转写为文本
                    text = self.asr_engine.transcribe(audio_packet)
                    
                    if not text:
                        continue
                    
                    text_lower = text.strip().lower()
                    self.logger.info(f"语音确认识别结果: {text}")
                    
                    # 检查确认关键词
                    if any(keyword in text_lower for keyword in confirm_keywords):
                        return True
                    elif any(keyword in text_lower for keyword in cancel_keywords):
                        return False
                    
                except Exception as e:
                    self.logger.debug(f"语音确认监听错误: {e}")
                    # 继续监听
                    time.sleep(0.1)
                    continue
            
            # 超时
            self.logger.info("语音确认超时，未收到有效回答")
            return None
            
        except Exception as e:
            self.logger.error(f"监听语音确认失败: {e}")
            return None
        finally:
            # 停止录音
            if self.recorder and self.recorder._is_recording:
                try:
                    self.recorder.stop()
                except Exception:
                    pass

    def _log_safety_event(
        self, action: dict[str, Any], risk_type: str, event_type: str
    ) -> None:
        """
        Log safety event.

        Args:
            action: Action that triggered the event.
            risk_type: Type of risk detected.
            event_type: Type of event (intercepted, confirmed, rejected).
        """
        if self.detector.safety_policy.log_all_safety_events:
            self.logger.info(
                f"Safety event: {event_type} - {risk_type} - {action}",
                extra={"action": action, "risk_type": risk_type, "event_type": event_type},
            )

    def _generate_confirmation_message(
        self, risk_type: str, action: dict[str, Any]
    ) -> str:
        """
        Generate friendly confirmation message.

        Args:
            risk_type: Type of risk detected.
            action: Action dictionary.

        Returns:
            Confirmation message string.
        """
        messages = {
            "payment": "检测到支付操作，请确认是否继续？",
            "transfer": "检测到转账操作，请确认是否继续？",
            "deletion": "检测到删除操作，请确认是否继续？",
            "account": "检测到账户相关操作（注销/删除账户），请确认是否继续？",
            "password": "检测到密码相关操作，请确认是否继续？",
            "verification": "检测到验证码相关操作，请确认是否继续？",
            "location": "检测到位置/定位相关操作，请确认是否继续？",
        }
        return messages.get(risk_type, "检测到高风险操作，请确认是否继续？")

    @staticmethod
    def _default_confirmation(message: str) -> bool:
        """Default confirmation callback using console input."""
        response = input(f"{message}\n确认? (Y/N): ")
        return response.upper() == "Y"

