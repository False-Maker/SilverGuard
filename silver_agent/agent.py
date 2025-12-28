"""Main SilverAgent class for senior-friendly phone automation."""

import json
import logging
import traceback
import time
from dataclasses import dataclass
from typing import Any, Callable
from concurrent.futures import ThreadPoolExecutor

from phone_agent.actions import ActionHandler

logger = logging.getLogger(__name__)
from phone_agent.actions.handler import do, finish, parse_action
from phone_agent.adb import get_current_app, get_screenshot
from phone_agent.adb.contact_reader import get_contacts, correct_asr_with_contacts
from phone_agent.config import get_messages, get_system_prompt
from phone_agent.model import ModelClient, ModelConfig
from phone_agent.model.client import MessageBuilder

from .config import SilverConfig
from .dialog import SeniorDialogManager
from .safety import HighRiskDetector, SafetyHook
from .voice import (
    SilverVoiceInterface, 
    get_asr_engine, 
    VoiceRecorder, 
    get_tts_engine,
    AudioPreprocessor,
    RetryStrategy,
    ASRErrorHandler,
    FallbackManager,
)
from .intent_adapter import IntentAdapter
import asyncio
import time


@dataclass
class StepResult:
    """Result of a single agent step."""

    success: bool
    finished: bool
    action: dict[str, Any] | None
    thinking: str
    message: str | None = None


class SilverAgent:
    """
    AI-powered agent for automating Android phone interactions with senior-friendly features.

    Extends PhoneAgent with:
    - Voice input support
    - Safety interception for high-risk operations
    - Senior-friendly dialog management
    - Dialect detection and normalization

    Args:
        config: SilverAgent configuration.
        confirmation_callback: Optional callback for sensitive action confirmation.
        takeover_callback: Optional callback for takeover requests.

    Example:
        >>> from agent import SilverAgent
        >>> from config import SilverConfig
        >>>
        >>> config = SilverConfig()
        >>> agent = SilverAgent(config)
        >>> agent.run_with_voice_input("帮我打开微信")
    """

    def __init__(
        self,
        config: SilverConfig | None = None,
        confirmation_callback: Callable[[str], bool] | None = None,
        takeover_callback: Callable[[str], None] | None = None,
    ):
        self.config = config or SilverConfig()
        self.agent_config = self.config.to_agent_config()
        self.model_config = self.config.to_model_config()

        # Initialize core components
        self.model_client = ModelClient(self.model_config)
        self.action_handler = ActionHandler(
            device_id=self.agent_config.device_id,
            confirmation_callback=confirmation_callback,
            takeover_callback=takeover_callback,
        )

        # Initialize Silver Agent specific components
        self.voice_interface = SilverVoiceInterface(self.config.asr_config)
        self.risk_detector = HighRiskDetector(self.config.safety_policy)
        
        # Initialize audio preprocessing and error handling
        self.audio_preprocessor = None
        try:
            self.audio_preprocessor = AudioPreprocessor(self.config.asr_config)
            if self.agent_config.verbose:
                print("✅ 音频预处理器已初始化（支持降噪、音量标准化、质量评估）")
        except Exception as e:
            if self.agent_config.verbose:
                print(f"⚠️  音频预处理器初始化失败: {e}，将跳过预处理")
            self.audio_preprocessor = None
        
        # Initialize retry strategy and error handler
        self.retry_strategy = RetryStrategy(self.config.asr_config)
        self.asr_error_handler = ASRErrorHandler(self.config.asr_config)
        self.fallback_manager = FallbackManager(self.voice_interface, self.config.asr_config)
        
        # Initialize TTS engine for voice confirmation and error messages
        self.tts_engine = None
        try:
            self.tts_engine = get_tts_engine(self.config.asr_config)
            if not self.tts_engine.is_available():
                self.tts_engine = None
                if self.agent_config.verbose:
                    print("⚠️  TTS 引擎不可用，将使用文本提示")
        except Exception as e:
            if self.agent_config.verbose:
                print(f"⚠️  TTS 引擎初始化失败: {e}")
            self.tts_engine = None
        
        # Initialize ASR engine and recorder for voice confirmation (lazy initialization)
        self._asr_engine = None
        self._recorder = None
        
        # Initialize safety hook with TTS support
        self.safety_hook = SafetyHook(
            self.risk_detector,
            confirmation_callback=confirmation_callback,
            tts_engine=self.tts_engine,
            # ASR 和 recorder 将在需要时初始化
            asr_engine=None,
            recorder=None,
        )
        self.dialog_manager = SeniorDialogManager(self.config.dialog_config)

        # Initialize Intent Adapter for analyzing voice input
        intent_model_config = self._create_intent_model_config()
        self.intent_adapter = IntentAdapter(model_config=intent_model_config)

        self._context: list[dict[str, Any]] = []
        self._step_count = 0
        
        # Initialize thread pool for parallel tasks (e.g., screenshot pre-fetching)
        self.executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="silver-parallel")
        
        # Geek Mode: Initialize Rich TUI Dashboard
        self.geek_console = None
        import os
        if self.agent_config.verbose and os.getenv("GEEK_MODE") == "1":
            try:
                from .geek_console import GeekConsole
                self.geek_console = GeekConsole()
                self.geek_console.start()
            except ImportError as e:
                print(f"⚠️  无法加载 Geek Console: {e} (请安装 rich: pip install rich)")
            except Exception as e:
                print(f"⚠️  Geek Console 初始化失败: {e}")

    def run(self, task: str, screenshot_future=None) -> str:
        """
        Run the agent to complete a task (text input).

        Args:
            task: Natural language description of the task.
            screenshot_future: Optional Future object containing pre-fetched screenshot.

        Returns:
            Final message from the agent.
        """
        self._context = []
        self._step_count = 0

        # First step with user prompt
        result = self._execute_step_with_safety_check(task, is_first=True, screenshot_future=screenshot_future)

        if result.finished:
            return result.message or "任务完成"

        # Continue until finished or max steps reached
        while self._step_count < self.agent_config.max_steps:
            result = self._execute_step_with_safety_check(is_first=False)

            if result.finished:
                return result.message or "任务完成"

        return "达到最大步数限制"

    def run_with_voice_input(self, task: str | None = None) -> str:
        """
        Run the agent with voice input support.

        实现持续语音交互循环：
        - 持续监听麦克风
        - 检测到语音后转写为文本
        - 调用 Agent 执行任务
        - 在 Agent 执行期间暂停录音，避免误录 Agent 的语音播报
        - 支持退出指令（"退出"、"停止"等）

        Args:
            task: Optional initial task (if None, will listen for voice input).

        Returns:
            Final message from the agent.
        """
        if not self.config.enable_voice_input:
            return self.run(task or "")

        # If task is provided, use it directly
        if task:
            return self.run(task)

        # 初始化 ASR 引擎和录音机
        asr_engine = None
        recorder = None
        try:
            asr_engine = get_asr_engine(self.config.asr_config)
            recorder = VoiceRecorder(self.config.asr_config)
        except Exception as e:
            error_msg = self._handle_error(e)
            error_type = self.asr_error_handler.classify_error(e)
            
            # 设备连接错误处理
            if "device" in str(e).lower() or "连接" in str(e) or error_type == "connection":
                if self.agent_config.verbose:
                    print(f"❌ 设备连接失败: {error_msg}")
                    print("💡 请检查：")
                    print("   1. 手机是否已连接（ADB/HDC/iOS）")
                    print("   2. USB调试是否已启用")
                    print("   3. 设备驱动是否已安装")
                    if self.tts_engine and self.tts_engine.is_available():
                        try:
                            self.tts_engine.speak("设备连接失败，请检查手机连接", wait=False)
                        except Exception:
                            pass
                return f"设备连接失败: {error_msg}"
            
            if self.agent_config.verbose:
                print(f"❌ 语音功能初始化失败: {error_msg}")
            
            # 尝试降级提示
            if self.fallback_manager.should_attempt_fallback():
                fallback_msg = asyncio.run(
                    self.fallback_manager.fallback_to_text_input(f"初始化失败: {error_type}")
                )
                if self.agent_config.verbose:
                    print(f"💡 {fallback_msg}")
            
            return f"语音功能不可用: {error_msg}"

        # 退出指令列表
        exit_commands = ["退出", "停止", "结束", "退出语音", "停止语音", "exit", "stop", "quit"]

        if self.agent_config.verbose:
            # 使用 TUI 日志替换普通 print
            if not self.geek_console:
                msgs = get_messages(self.agent_config.lang)
                print("\n" + "=" * 50)
                print("🎤 语音交互模式已启动")
                print("💡 说出您的指令，或说'退出'来结束语音交互")
                print("=" * 50 + "\n")
            else:
                self._log("语音交互模式已启动", "INFO")
                self._log("说出您的指令，或说'退出'来结束语音交互", "INFO")

        # 启动录音
        try:
            recorder.start()
            self._update_status("IDLE")  # 初始状态
        except Exception as e:
            error_msg = self._handle_error(e)
            self._log(f"启动录音失败: {error_msg}", "ERROR")
            return f"无法启动录音: {error_msg}"

        try:
            # 主循环：持续监听语音输入
            while True:
                try:
                    # 更新状态为聆听中
                    self._update_status("LISTENING")
                    
                    # 从录音机获取完整的音频包（一句话）
                    audio_packet = next(recorder.listen_packet())
                    
                    if not audio_packet or len(audio_packet) == 0:
                        continue
                    
                    self._log("检测到语音，正在识别...", "INFO")
                    self._update_status("THINKING")  # 开始处理（ASR + NLU）
                    
                    # 暂停录音，避免将后续处理过程中的声音误录
                    recorder.stop()
                    
                    # 1. 音频预处理（降噪、音量标准化、质量评估）
                    processed_audio = audio_packet
                    audio_quality = None
                    if self.audio_preprocessor:
                        try:
                            # 预处理音频
                            processed_audio = self.audio_preprocessor.preprocess(audio_packet)
                            
                            # 评估音频质量
                            audio_quality = self.audio_preprocessor.assess_audio_quality(processed_audio)
                            if audio_quality.get("quality") != "good":
                                if self.agent_config.verbose:
                                    self._log(f"音频质量: {audio_quality.get('quality', 'unknown')}", "WARNING")
                                    if audio_quality.get("suggestions"):
                                        for suggestion in audio_quality["suggestions"]:
                                            self._log(f"建议: {suggestion}", "WARNING")
                                            
                                # If quality is poor/bad, skip ASR to avoid timeout/blocking
                                if audio_quality.get("quality") in ["poor", "bad"]:
                                    self._log("⚠️ 音质过差，跳过识别，重新监听...", "WARNING")
                                    recorder.start()
                                    self._update_status("LISTENING")
                                    continue
                        except Exception as e:
                            if self.agent_config.verbose:
                                self._log(f"音频预处理失败: {e}，使用原始音频", "WARNING")
                            processed_audio = audio_packet
                    
                    try:
                        # 2. 使用智能重试机制调用 ASR
                        text = None
                        last_error = None
                        
                        # 定义异步 ASR 调用函数（用于重试策略）
                        async def transcribe_with_retry():
                            """带重试的 ASR 转写函数"""
                            return asr_engine.transcribe(processed_audio)
                        
                        # 使用同步方式调用（因为当前流程是同步的）
                        # 如果失败，使用重试策略
                        max_retries = getattr(self.config.asr_config, 'max_retries', 3) or 3
                        for attempt in range(max_retries):
                            try:
                                text = asr_engine.transcribe(processed_audio)
                                if text and text.strip():
                                    break  # 成功识别，退出重试循环
                            except Exception as e:
                                last_error = e
                                # 判断是否应该重试
                                if attempt < max_retries - 1 and self.retry_strategy.should_retry(e, attempt):
                                    # 分类错误类型以计算退避延迟
                                    error_type = self.asr_error_handler._classify_error_type(e)
                                    delay = self.retry_strategy.calculate_backoff_delay(attempt, error_type)
                                    if self.agent_config.verbose:
                                        self._log(f"ASR 识别失败（尝试 {attempt + 1}/{max_retries}）: {str(e)[:100]}", "WARNING")
                                        self._log(f"{delay:.1f} 秒后重试...", "WARNING")
                                    time.sleep(delay)
                                    continue
                                else:
                                    # 不应该重试或达到最大重试次数
                                    raise
                        
                        if not text or len(text.strip()) == 0:
                            self._log("未识别到有效文本，继续监听...", "WARNING")
                            # 恢复录音
                            recorder.start()
                            self._update_status("LISTENING")
                            continue
                        
                        # 无论 verbose 设置如何，都打印识别结果
                        self._log(f"识别到的语音: {text}", "INFO")
                        
                        # Clear stale thought from previous turn
                        self._update_thought("正在识别语音并分析意图...")
                        
                        # 识别成功，重置降级计数器
                        self.fallback_manager.reset_fallback_count()
                        
                        # === GEEK MODE OPTIMIZATION: 并行截图 ===
                        # 立即启动后台截图任务（while intent analysis is running）
                        screenshot_future = self.executor.submit(
                            get_screenshot, 
                            self.agent_config.device_id
                        )
                        if self.agent_config.verbose:
                            print("⚡ 后台截图任务已启动（并行执行）")
                        
                        # 检查是否为退出指令
                        text_lower = text.strip().lower()
                        if any(cmd in text_lower for cmd in exit_commands):
                            if self.agent_config.verbose:
                                print(f"👋 收到退出指令: {text}")
                                print("语音交互已结束\n")
                            # 取消后台任务
                            screenshot_future.cancel()
                            return "语音交互已结束"
                        
                        if self.agent_config.verbose:
                            print(f"📝 识别结果: {text}\n")
                        
                        # 1. 获取当前上下文（Intent Adapter 2.0）
                        current_app = get_current_app(self.agent_config.device_id)
                        
                        # 2. 调用意图分析（Intent Adapter 2.0）
                        self._log(f"正在分析意图: {text}", "INFO")
                        
                        # Contact-aware ASR correction (before intent analysis)
                        try:
                            contacts = get_contacts(self.agent_config.device_id)
                            corrected_text = correct_asr_with_contacts(text, contacts)
                            if corrected_text != text:
                                self._log(f"ASR 纠错: {text} → {corrected_text}", "INFO")
                                text = corrected_text
                        except Exception as e:
                            pass  # Silently continue if correction fails
                        
                        # Hybrid Fast Path Logic
                        sensitive_keywords = ["转账", "验证码", "密码", "支付", "钱", "银行", "安全", "账号", "付款"]
                        action_keywords = ["打开", "点击", "搜索", "查", "算", "设置", "给", "帮", "启动", "发"]
                        
                        is_sensitive = any(k in text for k in sensitive_keywords)
                        is_clear_action = any(k in text for k in action_keywords)
                        
                        if is_clear_action and not is_sensitive:
                            # Fast Path: Bypass Intent Analysis for speed -> 0ms latency
                            self._log(f"⚡ 快速通道: 明确指令且无敏感词，跳过意图分析", "INFO")
                            intent_type = "action"
                            refined_content = text
                            thought = "Fast path execution (clear action, safe)"
                        else:
                            # Safety Path: Full Intent Analysis -> 2-3s latency
                            if is_sensitive:
                                self._log(f"🛡️ 安全检查: 检测到敏感词，强制意图分析", "WARNING")
                            else:
                                self._log(f"🤔 意图模糊，进行智能分析", "INFO")
                                
                            intent_result = self.intent_adapter.analyze(text, current_app)
                            intent_type = intent_result.get("type", "action")
                            refined_content = intent_result.get("content", text)
                            thought = intent_result.get("thought", "")
                            
                            # Safety Enforcer: If sensitive and analysis failed/timed out, BLOCK it.
                            if is_sensitive and intent_type == "action":
                                # Check for fallback indicators in thought
                                if "timeout" in thought.lower() or "fallback" in thought.lower() or "failed" in thought.lower():
                                    self._log(f"🚨 安全故障: 敏感指令分析失败/超时，执行熔断拦截", "ERROR")
                                    intent_type = "block"
                                    refined_content = f"安全系统连接超时，已拦截敏感操作：{text}。请检查网络后重试。"
                            
                            self._update_thought(f"Intent Type: {intent_type}\nThought: {thought}\nContent: {refined_content}")
                        if intent_type == "action":
                            self._update_status("ACTING")
                        
                        if self.agent_config.verbose and not self.geek_console:
                            print(f"💡 思考: {thought}")
                            print(f"👉 类型: {intent_type} | 内容: {refined_content}\n")
                        
                        # 3. 分支处理（Intent Adapter 2.0）
                        try:
                            if intent_type == "block":
                                # 安全拦截：直接语音播报拒绝理由
                                # 取消后台截图任务（不需要了）
                                screenshot_future.cancel()
                                if self.tts_engine and self.tts_engine.is_available():
                                    try:
                                        self.tts_engine.speak(refined_content, wait=False)
                                    except Exception as e:
                                        if self.agent_config.verbose:
                                            print(f"⚠️  TTS 播报失败: {e}")
                                else:
                                    if self.agent_config.verbose:
                                        print(f"🚫 已拦截: {refined_content}")
                                result = refined_content
                                # 跳过本次循环，不执行 run()
                                
                            elif intent_type == "chat":
                                # 纯闲聊：直接语音回复
                                # 取消后台截图任务（不需要了）
                                screenshot_future.cancel()
                                if self.tts_engine and self.tts_engine.is_available():
                                    try:
                                        self.tts_engine.speak(refined_content, wait=False)
                                    except Exception as e:
                                        if self.agent_config.verbose:
                                            print(f"⚠️  TTS 播报失败: {e}")
                                result = refined_content
                                # 跳过本次循环，不执行 run()
                                
                            else:  # type == "action"
                                # 执行操作：使用优化后的指令 + 预加载截图
                                # 可以在这里加一个 TTS 反馈，告诉老人机器听懂了什么
                                # if self.tts_engine and self.tts_engine.is_available():
                                #     self.tts_engine.speak(f"好的，正在{refined_content}", wait=False)
                                result = self.run(refined_content, screenshot_future=screenshot_future)  # 传入优化后的指令 + 预加载截图
                            
                            if self.agent_config.verbose:
                                self._log("任务执行完成，继续监听...", "INFO")
                                self._update_status("IDLE")  # 恢复空闲状态
                            
                        except Exception as e:
                            error_msg = self._handle_error(e)
                            if self.agent_config.verbose:
                                print(f"❌ 任务执行失败: {error_msg}\n")
                    
                    except Exception as e:
                        # ASR 识别失败 - 使用错误处理器和降级策略
                        error_type = self.asr_error_handler.classify_error(e)
                        error_msg = asyncio.run(
                            self.asr_error_handler.handle_error(e, {"audio_quality": audio_quality})
                        )
                        
                        if self.agent_config.verbose:
                            print(f"❌ 语音识别失败: {error_msg}")
                        
                        # 根据错误类型决定是否降级
                        should_fallback = False
                        fallback_reason = ""
                        fallback_mode = None
                        offline_success = False
                        
                        # 判断是否需要降级
                        if error_type in ["connection", "timeout", "network_error"]:
                            # 网络错误：优先尝试离线模式
                            should_fallback = True
                            fallback_reason = f"网络错误: {error_type}"
                            fallback_mode = "offline"  # 优先尝试离线模式
                        elif error_type in ["asr_service", "asr_timeout", "asr_rate_limit"]:
                            # ASR服务错误：尝试备用提供商或文本输入
                            should_fallback = True
                            fallback_reason = f"ASR服务错误: {error_type}"
                            fallback_mode = "alternative_provider"  # 优先尝试备用提供商
                        elif error_type == "authentication":
                            # 认证错误，不能降级，需要修复配置
                            if self.agent_config.verbose:
                                self._log("认证错误，请检查 ASR 配置", "ERROR")
                            should_fallback = False
                        else:
                            # 其他错误，尝试文本输入降级
                            should_fallback = True
                            fallback_reason = f"识别错误: {error_type}"
                            fallback_mode = "text_input"
                        
                        # 执行降级策略
                        if should_fallback:
                            try:
                                if fallback_mode == "offline" and hasattr(self.fallback_manager, 'offline_engine') and self.fallback_manager.offline_engine:
                                    # 尝试离线模式识别
                                    if self.agent_config.verbose:
                                        print("💡 尝试使用离线模式识别...")
                                    try:
                                        offline_text = asyncio.run(
                                            self.fallback_manager.recognize_with_offline_mode(processed_audio)
                                        )
                                        if offline_text and offline_text.strip():
                                            # 离线模式识别成功
                                            text = offline_text  # 使用离线识别结果
                                            offline_success = True
                                            fallback_msg = asyncio.run(
                                                self.fallback_manager.fallback_to_offline_mode(fallback_reason)
                                            )
                                            if self.agent_config.verbose:
                                                self._log(fallback_msg, "INFO")
                                            # 继续处理识别的文本（跳过后续错误处理）
                                    except Exception as offline_error:
                                        if self.agent_config.verbose:
                                            self._log(f"离线模式识别失败: {offline_error}", "WARNING")
                                
                                # 如果离线模式失败，尝试备用提供商
                                if not offline_success and fallback_mode == "alternative_provider":
                                    current_provider = getattr(self.config.asr_config, 'provider', 'aliyun')
                                    fallback_msg = asyncio.run(
                                        self.fallback_manager.fallback_to_alternative_provider(current_provider)
                                    )
                                    if "已切换" in fallback_msg and self.agent_config.verbose:
                                        self._log(fallback_msg, "INFO")
                                        # 注意：切换提供商后需要重新初始化引擎，这里简化处理
                                
                                # 如果离线模式和备用提供商都失败，降级到文本输入
                                if not offline_success and self.agent_config.verbose:
                                    fallback_msg = asyncio.run(
                                        self.fallback_manager.fallback_to_text_input(fallback_reason)
                                    )
                                    self._log(fallback_msg, "INFO")
                            except Exception as fallback_error:
                                logger.error(f"降级处理失败: {fallback_error}")
                                if self.agent_config.verbose:
                                    print("⚠️  降级处理失败，继续监听...")
                        
                        # 如果离线模式识别成功，继续处理文本
                        if offline_success and text:
                            # 跳过错误处理，继续执行
                            pass
                        else:
                            # 使用 TTS 播报错误（如果可用）
                            if self.tts_engine and self.tts_engine.is_available():
                                try:
                                    tts_msg = f"语音识别遇到问题，{error_msg}"
                                    self.tts_engine.speak(tts_msg, wait=False)
                                except Exception:
                                    pass
                            
                            if self.agent_config.verbose:
                                self._log("继续监听...", "INFO")
                            # 跳过后续文本处理
                            continue
                    
                    finally:
                        # 恢复录音，继续监听下一句话
                        should_exit = False
                        try:
                            # Wait a bit for TTS/Action to visually settle
                            import time
                            time.sleep(0.5)
                            
                            recorder.start()
                            self._log("任务执行完成，继续监听...", "INFO")
                            self._update_status("LISTENING")
                        except Exception as e:
                            if self.agent_config.verbose:
                                self._log(f"恢复录音失败: {e}", "WARNING")
                            # 如果恢复失败，标记需要退出
                            should_exit = True
                    
                    # finally 块中不能使用 break，需要在 finally 块之后检查
                    if should_exit:
                        break
                
                except StopIteration:
                    # 录音机停止（正常退出）
                    if self.agent_config.verbose:
                        self._log("录音已停止", "INFO")
                    break
                
                except KeyboardInterrupt:
                    # 用户中断（Ctrl+C）
                    if self.agent_config.verbose:
                        self._log("用户中断，退出语音交互", "WARNING")
                    break
                
                except Exception as e:
                    # 其他异常
                    error_msg = self._handle_error(e)
                    if self.agent_config.verbose:
                        self._log(f"发生错误: {error_msg}", "ERROR")
                        self._log("继续监听...", "INFO")
                    
                    # 尝试恢复录音
                    try:
                        if not recorder._is_recording:
                            recorder.start()
                    except Exception:
                        # 如果无法恢复，退出循环
                        break
        
        finally:
            # 确保停止录音
            try:
                recorder.stop()
            except Exception:
                pass
        
        return "语音交互已结束"

    def step(self, task: str | None = None) -> StepResult:
        """
        Execute a single step of the agent.

        Useful for manual control or debugging.

        Args:
            task: Task description (only needed for first step).

        Returns:
            StepResult with step details.
        """
        is_first = len(self._context) == 0

        if is_first and not task:
            raise ValueError("Task is required for the first step")

        return self._execute_step_with_safety_check(task, is_first)

    def reset(self) -> None:
        """Reset the agent state for a new task."""
        self._context = []
        self._step_count = 0
        self.dialog_manager._clarification_rounds = 0
        self.dialog_manager._conversation_history = []

    def _execute_step_with_safety_check(
        self, user_prompt: str | None = None, is_first: bool = False, screenshot_future=None
    ) -> StepResult:
        """Execute a single step with safety checks and senior-friendly error handling."""
        self._step_count += 1

        # Capture current screen state (use pre-fetched screenshot if available)
        if screenshot_future and is_first:
            try:
                if self.agent_config.verbose:
                    self._log("🚀 使用预加载截图...", "INFO")
                screenshot = screenshot_future.result(timeout=5)
            except Exception as e:
                if self.agent_config.verbose:
                    self._log(f"预加载截图失败: {e}，重新获取截图...", "WARNING")
                screenshot = get_screenshot(self.agent_config.device_id)
        else:
            screenshot = get_screenshot(self.agent_config.device_id)
        current_app = get_current_app(self.agent_config.device_id)

        # Build messages
        if is_first:
            self._context.append(
                MessageBuilder.create_system_message(self.agent_config.system_prompt)
            )

            screen_info = MessageBuilder.build_screen_info(current_app)
            text_content = f"{user_prompt}\n\n{screen_info}"

            self._context.append(
                MessageBuilder.create_user_message(
                    text=text_content, image_base64=screenshot.base64_data
                )
            )
        else:
            screen_info = MessageBuilder.build_screen_info(current_app)
            text_content = f"** Screen Info **\n\n{screen_info}"

            self._context.append(
                MessageBuilder.create_user_message(
                    text=text_content, image_base64=screenshot.base64_data
                )
            )

        # Get model response
        try:
            msgs = get_messages(self.agent_config.lang)
            if self.agent_config.verbose:
                if not self.geek_console:
                    print("\n" + "=" * 50)
                    print(f"💭 {msgs['thinking']}:")
                    print("-" * 50)
                else:
                    self._update_status("THINKING")
            
            response = self.model_client.request(self._context)
            
            # Update thought panel with the model's thinking process
            self._update_thought(response.thinking)
            
            # Geek Mode: Report token usage to console
            if self.geek_console:
                # Report token usage
                if hasattr(response, 'usage'):
                    usage = response.usage
                    if usage:
                        prompt_tokens = getattr(usage, 'prompt_tokens', 0)
                        completion_tokens = getattr(usage, 'completion_tokens', 0)
                        if prompt_tokens > 0 or completion_tokens > 0:
                            self.geek_console.update_token_usage(prompt_tokens, completion_tokens)
                
                # Report timing metrics
                if hasattr(response, 'total_time') and response.total_time:
                    self._log(f"模型推理耗时: {response.total_time:.2f}s", "INFO")
                if hasattr(response, 'time_to_first_token') and response.time_to_first_token:
                    self._log(f"首字延迟: {response.time_to_first_token:.2f}s", "INFO")
            
        except Exception as e:
            if self.agent_config.verbose:
                if not self.geek_console:
                    traceback.print_exc()
                else:
                    self._log(f"模型请求失败: {e}", "ERROR")
            error_message = self._handle_error(e)
            return StepResult(
                success=False,
                finished=True,
                action=None,
                thinking="",
                message=error_message,
            )

        # Parse action from response
        try:
            action = parse_action(response.action)
        except ValueError:
            if self.agent_config.verbose:
                traceback.print_exc()
            action = finish(message=response.action)

        # Safety check before execution
        if action.get("_metadata") == "do":
            is_high_risk, is_confirmed = self.safety_hook.check_high_risk_operation(
                action
            )
            if is_high_risk and not is_confirmed:
                # User rejected the operation
                friendly_message = self.dialog_manager.generate_friendly_response(
                    "操作已取消，请放心。"
                )
                return StepResult(
                    success=False,
                    finished=True,
                    action=action,
                    thinking=response.thinking,
                    message=friendly_message,
                )

        if self.agent_config.verbose:
            # Print thinking process or log action
            if not self.geek_console:
                print("-" * 50)
                print(f"🎯 {msgs['action']}:")
                print(json.dumps(action, ensure_ascii=False, indent=2))
                print("=" * 50 + "\n")
            else:
                self._update_status("ACTING")
                self._log(f"执行动作: {json.dumps(action, ensure_ascii=False)}", "INFO")

        # Remove image from context to save space
        self._context[-1] = MessageBuilder.remove_images_from_message(
            self._context[-1]
        )

        # Execute action
        try:
            result = self.action_handler.execute(
                action, screenshot.width, screenshot.height
            )
        except Exception as e:
            if self.agent_config.verbose:
                traceback.print_exc()
            error_message = self._handle_error(e)
            result = self.action_handler.execute(
                finish(message=error_message), screenshot.width, screenshot.height
            )

        # Add assistant response to context
        self._context.append(
            MessageBuilder.create_assistant_message(
                f"<think>{response.thinking}</think><answer>{response.action}</answer>"
            )
        )

        # Check if finished
        finished = action.get("_metadata") == "finish" or result.should_finish

        if finished and self.agent_config.verbose:
            msgs = get_messages(self.agent_config.lang)
            friendly_message = self.dialog_manager.generate_friendly_response(
                result.message or action.get("message", msgs["done"])
            )
            
            if not self.geek_console:
                print("\n" + "🎉 " + "=" * 48)
                print(f"✅ {msgs['task_completed']}: {friendly_message}")
                print("=" * 50 + "\n")
            else:
                self._log(f"任务完成: {friendly_message}", "INFO")
                self._update_status("IDLE")

        return StepResult(
            success=result.success,
            finished=finished,
            action=action,
            thinking=response.thinking,
            message=result.message or action.get("message"),
        )

    def _create_intent_model_config(self) -> ModelConfig:
        """
        创建意图模型的配置。

        优先从环境变量读取，如果没有则使用默认值或主模型配置。

        Returns:
            ModelConfig 实例。
        """
        import os

        # 从环境变量读取配置，如果没有则使用默认值或主模型配置
        base_url = os.getenv(
            "INTENT_MODEL_BASE_URL",
            self.model_config.base_url,
        )
        api_key = os.getenv(
            "INTENT_MODEL_API_KEY",
            self.model_config.api_key,
        )
        # 支持 INTENT_MODEL 环境变量（简化配置）
        model_name = os.getenv("INTENT_MODEL", os.getenv("INTENT_MODEL_NAME", "glm-4-flash"))

        return ModelConfig(
            base_url=base_url,
            api_key=api_key,
            model_name=model_name,
            max_tokens=300,  # 意图分析不需要太多 tokens
            temperature=0.1,  # 低温度保证输出稳定
            top_p=0.9,
            frequency_penalty=0.0,
        )

    def _log(self, message: str, level: str = "INFO"):
        """Log message to Geek Console if available, otherwise print."""
        if self.geek_console:
            self.geek_console.log(message, level)
        elif self.agent_config.verbose:
            if level == "ERROR":
                print(f"❌ {message}")
            else:
                print(message)

    def _update_status(self, status: str):
        """Update agent status in Geek Console."""
        if self.geek_console:
            self.geek_console.update_status(status)

    def _update_thought(self, thought: str):
        """Update thought process in Geek Console."""
        if self.geek_console:
            self.geek_console.update_thought(thought)

    def _handle_error(self, error: Exception) -> str:
        """
        Handle errors with senior-friendly messages and TTS voice comfort.

        Args:
            error: The error that occurred.

        Returns:
            Friendly error message.
        """
        error_str = str(error)
        error_lower = error_str.lower()
        
        # 生成友好的错误消息
        if self.config.enable_friendly_errors:
            friendly_message = self.dialog_manager.generate_friendly_response(
                f"抱歉，遇到了一些问题：{error_str}。请稍后再试。"
            )
        else:
            friendly_message = error_str
        
        # 根据错误类型生成 TTS 语音安抚消息
        if self.tts_engine and self.tts_engine.is_available():
            try:
                tts_message = None
                
                # 网络相关错误
                if any(keyword in error_lower for keyword in ["network", "网络", "connection", "连接", "timeout", "超时", "request", "请求"]):
                    tts_message = "网络好像有点问题，我正在重试，请稍等。"
                # 识别相关错误
                elif any(keyword in error_lower for keyword in ["recognize", "识别", "asr", "speech"]):
                    tts_message = "语音识别遇到问题，请再说一遍。"
                # 设备相关错误
                elif any(keyword in error_lower for keyword in ["device", "设备", "adb", "连接"]):
                    tts_message = "设备连接有问题，请检查手机连接。"
                # 通用错误
                else:
                    tts_message = "遇到了一些问题，我正在处理，请稍等。"
                
                if tts_message:
                    # 异步播放，不阻塞主流程
                    try:
                        self.tts_engine.speak(tts_message, wait=False)
                    except Exception as e:
                        if self.agent_config.verbose:
                            self._log(f"TTS 播报失败: {e}", "WARNING")
            except Exception as e:
                if self.agent_config.verbose:
                    self._log(f"生成 TTS 消息失败: {e}", "WARNING")
        
        return friendly_message

    @property
    def context(self) -> list[dict[str, Any]]:
        """Get the current conversation context."""
        return self._context.copy()

    @property
    def step_count(self) -> int:
        """Get the current step count."""
        return self._step_count

