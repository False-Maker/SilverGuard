"""
SilverGuard v2.0 - GLM-Realtime Integration
Optimized with VAD-Based Audio Sending
"""

import warnings
# Suppress the pkg_resources deprecation warning from webrtcvad
warnings.filterwarnings("ignore", message=".*pkg_resources is deprecated.*")

import asyncio
import base64
import io
import logging
import os
import signal
import wave
import time
from enum import Enum
from dotenv import load_dotenv


class SessionResetRequested(Exception):
    """Exception raised when session reset is needed after user rejection."""
    pass

from silver_agent.config.config import SilverConfig as Config, SafetyPolicy
from silver_agent.voice.recorder import VoiceRecorder as Recorder
from silver_agent.voice.audio_player import AudioPlayer
from silver_agent.ui.console import SilverConsole
from silver_agent.safety import HighRiskDetector, SafetyHook
from silver_agent.router.action_router import ActionRouter
from phone_agent.device_factory import get_device_factory

# Phone Agent for AutoGLM-Phone integration
from phone_agent.agent import PhoneAgent, AgentConfig
from phone_agent.model import ModelConfig as PhoneModelConfig

from rtclient import RTLowLevelClient
from rtclient.models import (
    SessionUpdateMessage,
    SessionUpdateParams,
    ClientVAD,
    InputAudioBufferAppendMessage,
    InputAudioBufferCommitMessage,
)

# initialize console first
# Use GEEK_MODE env var or default to True if not specified
use_live = os.getenv("GEEK_MODE", "1") == "1"
console = SilverConsole(use_live_display=use_live, log_filter_level="INFO")

# --- CENTRAL LOGGING CONFIGURATION (ANTIGRAVITY) ---
class SilverConsoleHandler(logging.Handler):
    """Custom logging handler to route everything to SilverConsole."""
    def emit(self, record):
        try:
            msg = self.format(record)
            level = record.levelname
            # Clean up message (remove timestamps/level provided by formatters, we want raw msg)
            # But wait, self.format uses the formatter. 
            # We want the RAW message mostly because console.log adds its own timestamps.
            # However, standard libraries might format args.
            
            # Use record.getMessage() to get safe formatted message without [INFO] prefixes if possible
            # But let's stick to self.format but use a barebones formatter
            
            console.log(msg, level)
        except Exception:
            self.handleError(record)

# 1. Setup Root Logger
root_logger = logging.getLogger()
root_logger.setLevel(logging.INFO)

# 2. BRUTALLY REMOVE EXISTING HANDLERS (Fixes Double Logging)
if root_logger.hasHandlers():
    root_logger.handlers.clear()

# 3. Add our single source of truth
silver_handler = SilverConsoleHandler()
# Use a formatter that ONLY passes the message, because console.log adds the timestamp/level/color
silver_handler.setFormatter(logging.Formatter("%(message)s")) 
root_logger.addHandler(silver_handler)

# 4. Create our app logger
logger = logging.getLogger("SilverGuard-v2")
if logger.hasHandlers():
    logger.handlers.clear()
logger.setLevel(logging.DEBUG) 

# 5. Suppress noisy third-party logs
logging.getLogger("rtclient").setLevel(logging.ERROR)
logging.getLogger("httpx").setLevel(logging.ERROR)
logging.getLogger("httpcore").setLevel(logging.ERROR)
logging.getLogger("pkg_resources").setLevel(logging.ERROR)
logging.getLogger("openai").setLevel(logging.WARNING)
logging.getLogger("markdown_it").setLevel(logging.WARNING)
logging.getLogger("urllib3").setLevel(logging.WARNING)
logging.getLogger("websockets").setLevel(logging.WARNING)


class ConversationState(Enum):
    """State machine for conversation flow."""
    IDLE = "idle"           # Waiting for user to speak
    LISTENING = "listening" # User is speaking
    AI_SPEAKING = "ai_speaking"  # AI is responding (can be interrupted)
    PHONE_ACTION = "phone_action"  # Executing phone command

# Keywords to trigger phone control (Schema A)
# Extended to include more common operations and high-risk operations
PHONE_KEYWORDS = [
    # Launch/Open operations
    "打开", "启动", "帮我打开",
    # Communication operations
    "发送消息", "发微信", "打电话", "发送", "发",  # Added "发送", "发"
    # Search operations
    "搜索", "查一下", "查询",
    # Booking operations
    "订", "订票", "买票",
    # Settings operations
    "设置", "调整",
    # Navigation operations (support Fast Path)
    "返回", "桌面", "主页", "退回",  # Back, Home, Return to desktop
    # High-risk operations (ensure they trigger PhoneAgent for safety checks)
    "删除", "卸载", "移除",  # Deletion operations
    "转账", "支付", "付款",  # Payment/Transfer operations
    "验证码", "验证",  # Verification code operations
    "密码", "改密码",  # Password operations
]


# Graceful shutdown flag
shutdown_event = asyncio.Event()

def signal_handler(sig, frame):
    logger.info("🛑 Shutdown signal received...")
    shutdown_event.set()

def pcm_to_wav_base64(pcm_data: bytes, sample_rate: int = 16000) -> str:
    """Convert raw PCM bytes to base64-encoded WAV."""
    wav_buffer = io.BytesIO()
    with wave.open(wav_buffer, 'wb') as wav_file:
        wav_file.setnchannels(1)  # Mono
        wav_file.setsampwidth(2)  # 16-bit
        wav_file.setframerate(sample_rate)
        wav_file.writeframes(pcm_data)
    wav_buffer.seek(0)
    return base64.b64encode(wav_buffer.getvalue()).decode('utf-8')


async def main():
    # Register signal handlers for graceful shutdown
    signal.signal(signal.SIGINT, signal_handler)
    if hasattr(signal, 'SIGTERM'):
        signal.signal(signal.SIGTERM, signal_handler)
    
    load_dotenv()
    
    # 1. Configuration
    config = Config()
    api_key = getattr(config, "api_key", "") or os.getenv("SILVER_AGENT_API_KEY") or os.getenv("OPENAI_API_KEY")
    
    if not api_key:
        logger.error("API Key not found. Please set SILVER_AGENT_API_KEY in .env")
        return
        
    logger.info(f"Loaded API Key: {api_key[:8]}...")
    
    # 2. Initialize Components
    player = AudioPlayer(sample_rate=24000)
    recorder = Recorder(config)
    loop = asyncio.get_running_loop()
    
    # 🛡️ Safety: Track rejected operations to prevent execution
    # Key: hash of operation text, Value: timestamp when rejected
    rejected_operations = {}
    
    # Initialize Safety Layer
    safety_policy = SafetyPolicy()  # Use default policy
    risk_detector = HighRiskDetector(safety_policy)
    
    # Simple confirmation callback for safety hook (console-based)
    def confirmation_callback(message: str) -> bool:
        """Simple confirmation callback for safety hook - waits for user input."""
        console.log(f"🛡️  安全提示: {message}", "warning")
        console.log(f"🛡️  请在控制台输入 Y 确认执行，或输入 N 取消:", "warning")
        logger.warning(f"Safety confirmation required: {message}")
        try:
            response = input("确认执行? (Y/N): ")
            if response.strip().upper() == "Y":
                console.log(f"🛡️  用户已确认，继续执行", "info")
                return True
            else:
                console.log(f"🛡️  用户已取消操作", "warning")
                return False
        except Exception as e:
            logger.error(f"Confirmation input error: {e}")
            return False  # Block by default on error
    
    safety_hook = SafetyHook(
        detector=risk_detector,
        confirmation_callback=confirmation_callback
    )
    
    # Initialize Fast Path Action Router
    action_router = ActionRouter()
    
    # Start Player Once
    player.start()
    
    logger.info("🚀 SilverGuard v2.0 (GLM-Realtime) Started!")
    logger.info("🎧 Headphones recommended to avoid echo.")
    
    # 3. Session Loop
    while True:
        if shutdown_event.is_set():
            logger.info("🛑 Shutdown requested, exiting...")
            break
        
        try:
            console.log("🔗 Connecting to GLM-Realtime API...", "info")
            logger.info("🔗 Connecting to GLM-Realtime API...")
            
            # Start Recorder for this session
            console.log("🎙️  Starting voice recorder...", "info")
            logger.info("🎙️  Starting voice recorder...")
            try:
                recorder.start()
                console.log("✅ Voice recorder started successfully", "info")
                logger.info("✅ Voice recorder started successfully")
            except Exception as e:
                console.log(f"❌ Failed to start recorder: {e}", "error")
                logger.error(f"❌ Failed to start recorder: {e}", exc_info=True)
                raise
            
            session_start_time = time.time()
            
            # State management for this session
            state = [ConversationState.AI_SPEAKING] # Start muted/AI speaking to prevent echo of greeting
            listening_start_time = [0]  # Track when LISTENING state started for timeout detection
            console.update_state("AI_SPEAKING")
            logger.info(f"📊 Initial state: {state[0].value}")
            
            async with RTLowLevelClient(
                url="wss://open.bigmodel.cn/api/paas/v4/realtime",
                headers={"Authorization": f"Bearer {api_key}"}
            ) as client:
                console.set_connected(True)
                console.log("✅ WebSocket connected!", "info")
                logger.info("✅ WebSocket connected!")
                
                # ... (Configuration Logic - same as before) ...
                session_message = SessionUpdateMessage(
                    session=SessionUpdateParams(
                        input_audio_format="wav",
                        output_audio_format="pcm",
                        # Enable transcription - verify this is the correct model for GLM-Realtime
                        # Alternative models to try if whisper-1 doesn't work: "whisper", "glm-whisper", or None (use default)
                        input_audio_transcription={"model": "whisper-1"},
                        modalities={"audio", "text"},
                        instructions="""你是SilverGuard智能助手，一个具备手机操控能力的语音助手。

【重要规则 - 必须严格遵守】
- 当用户说"打开xxx"、"帮我xxx"、"搜索xxx"等需要操作手机的请求时
- 你必须立即使用 phone_control 函数，而不是用文字回复
- 【绝对禁止】用文字说"正在为您打开"、"马上为您打开"等，必须调用函数！
- 只有在操作完成后，才能告诉用户结果

正确流程：
1. 用户："打开拼多多"
2. 你：立即调用 phone_control(task="打开拼多多")  【不要说话！】
3. 系统：返回操作结果
4. 你：用过去时态播报结果，例如"已经为您打开了拼多多"

说话要自然、温暖、快速。""",
                        voice="tongtong",
                        turn_detection=ClientVAD(),
                        beta_fields={
                            "chat_mode": "audio",
                            "tts_source": "e2e",
                            "auto_search": False,
                            "greeting_config": {
                                "enable": True,
                                "content": "你好，我是SilverGuard智能助手，有什么可以帮你？"
                            }
                        },
                        tools=[
                            {
                                "type": "function",
                                "function": {
                                    "name": "phone_control",
                                    "description": "执行手机操作，如打开应用、发送消息、搜索信息等。支持多步骤复杂指令。",
                                    "parameters": {
                                        "type": "object",
                                        "properties": {
                                            "task": {
                                                "type": "string",
                                                "description": "要执行的任务描述，支持长句和多步指令，例如：'先打开拼多多搜索iPhone，再打开淘宝搜索如果是多步操作，请在此完整描述所有步骤。'"
                                            }
                                        },
                                        "required": ["task"]
                                    }
                                }
                            }
                        ],
                    )
                )
                await client.send(session_message)
                console.log("📤 Session configured", "info")
                logger.info("📤 Session configured with tools:")
                logger.info(f"   - phone_control function enabled")
                
                # Setup Callbacks
                ai_speaking_start_time = 0
                has_active_response = False  # Track if there's an active response to cancel
                
                # Safety timeout: After greeting, force state to IDLE if it's still AI_SPEAKING
                # This prevents the system from getting stuck and not hearing the user
                async def greeting_timeout_handler():
                    await asyncio.sleep(5.0)  # Wait 5 seconds for greeting to complete
                    if state[0] == ConversationState.AI_SPEAKING:
                        old_state = state[0]
                        logger.warning("⚠️  Greeting timeout (5s) - forcing state to IDLE to ensure user can speak")
                        state[0] = ConversationState.IDLE
                        logger.info(f"🎤 State changed: {old_state.value} -> IDLE - Your turn to speak...")
                    else:
                        logger.info(f"✅ Greeting completed, state is already: {state[0].value}")
                
                greeting_timeout_task = asyncio.create_task(greeting_timeout_handler())

                def on_speech_start():
                    console.update_vad_status("Speaking")
                    # Grace period to ignore startup noise
                    if time.time() - session_start_time < 2.0:
                        return

                    if state[0] == ConversationState.PHONE_ACTION: return
                    if state[0] == ConversationState.AI_SPEAKING:
                        # Grace period for AI speaking (ignore barge-in if AI just started speaking < 1.0s)
                        # This prevents echo from AI's own voice triggering self-interruption
                        if time.time() - ai_speaking_start_time < 1.0:
                            return  # Ignore interruption during grace period
                            
                        logger.info("🛑 BARGE-IN: User started speaking during AI playback!")
                        player.interrupt()
                        # Try to cancel response, ignore errors if no active response exists
                        async def cancel_response():
                            try:
                                await client.send_json({"type": "response.cancel"})
                            except Exception as e:
                                # Ignore errors like "no running task found" - it means there's nothing to cancel
                                # This is expected when trying to cancel a non-existent response
                                logger.debug(f"Response cancel error (ignored): {e}")
                        asyncio.run_coroutine_threadsafe(cancel_response(), loop)
                
                recorder.set_speech_start_callback(on_speech_start)
                
                # Message Handler
                async def receive_messages():
                    nonlocal state, ai_speaking_start_time, has_active_response
                    last_user_transcript = ""  # 💾 保存用户最后一次输入
                    last_user_transcript_time = 0  # ⏰ 记录输入时间戳（防止过期使用）
                    transcription_failed = False  # 🛡️ 标记转录是否失败
                    pending_user_input = None  # 📥 队列：当PhoneAgent正在运行时保存新输入
                    try:
                        logger.info("📡 Starting message loop...")
                        async for msg in client:
                            # Check for shutdown signal
                            if shutdown_event.is_set():
                                logger.info("🛑 Shutdown signal detected in message loop, breaking...")
                                break
                            
                            if isinstance(msg, dict):
                                msg_type = msg.get('type', 'unknown')
                            else:
                                msg_type = getattr(msg, 'type', type(msg).__name__)
                            
                            # DEBUG: Log ALL events to understand what we're receiving
                            logger.debug(f"📨 Received event: {msg_type}")
                            
                            # Log connection/session events
                            if msg_type == "session.created":
                                console.log("📥 Session created!", "info")
                                logger.info("📥 Session created!")
                            elif msg_type == "error":
                                # Check if it's a harmless "no running task" error from response.cancel
                                error_code = getattr(msg, 'error', None)
                                if error_code and hasattr(error_code, 'code') and error_code.code == 'stop_task_error':
                                    # This is a harmless error - we tried to cancel a non-existent response
                                    logger.debug(f"Ignoring harmless cancel error: {error_code.message}")
                                    continue
                                console.log(f"🚨 Server Error: {msg}", "error")
                                logger.error(f"🚨 Server Error: {msg}")

                            # Track response state
                            elif msg_type == "response.created":
                                has_active_response = True
                                continue
                            
                            # Audio Playback
                            elif msg_type == "response.audio.delta":
                                has_active_response = True
                                if state[0] == ConversationState.PHONE_ACTION: continue # Ignore late packets
                                if state[0] != ConversationState.AI_SPEAKING:
                                    state[0] = ConversationState.AI_SPEAKING
                                    console.update_state("AI_SPEAKING")
                                    ai_speaking_start_time = time.time()
                                    listening_start_time[0] = 0  # Reset listening timeout when AI responds
                                    
                                audio_b64 = getattr(msg, 'delta', '')
                                if audio_b64: player.play_chunk(base64.b64decode(audio_b64))
                                    
                            elif msg_type == "response.audio.done":
                                has_active_response = False
                                if state[0] == ConversationState.PHONE_ACTION: continue
                                console.log("🔇 AI finished speaking", "info")
                                logger.info("🔇 AI finished speaking")
                                await asyncio.sleep(0.5)
                                old_state = state[0]
                                state[0] = ConversationState.IDLE
                                console.update_state("IDLE")
                                console.log(f"🎤 State changed: {old_state.value} -> IDLE - Your turn to speak...", "info")
                                logger.info(f"🎤 State changed: {old_state.value} -> IDLE - Your turn to speak...")
                            
                            elif msg_type == "response.done":
                                has_active_response = False
                                # Fallback: ensure state is IDLE when response completes
                                # This handles cases where audio.done might not be triggered
                                if state[0] == ConversationState.PHONE_ACTION: continue
                                if state[0] == ConversationState.AI_SPEAKING:
                                    old_state = state[0]
                                    console.log("🔇 Response done - switching to IDLE", "info")
                                    logger.info("🔇 Response done - switching to IDLE")
                                    state[0] = ConversationState.IDLE
                                    console.update_state("IDLE")
                                    console.log(f"🎤 State changed: {old_state.value} -> IDLE - Your turn to speak...", "info")
                                    logger.info(f"🎤 State changed: {old_state.value} -> IDLE - Your turn to speak...")
                                continue
                            
                            elif msg_type == "response.cancelled":
                                has_active_response = False
                                logger.debug("Response cancelled successfully")
                                continue
                            
                            # 🛡️ 处理转录失败事件
                            elif msg_type == "conversation.item.input_audio_transcription.failed":
                                transcription_failed = True
                                logger.warning("⚠️  语音转录失败！用户的语音未能被正确识别。")
                                console.log("⚠️  语音识别失败，请重新说一次", "warning")
                                
                                # 取消任何正在生成的响应，防止AI乱猜
                                if has_active_response:
                                    try:
                                        await client.send_json({"type": "response.cancel"})
                                        player.interrupt()
                                    except Exception as e:
                                        logger.debug(f"Response cancel error (ignored): {e}")
                                
                                # 提示用户重新说一次
                                await client.send_json({
                                    "type": "conversation.item.create",
                                    "item": {
                                        "type": "message",
                                        "role": "user", 
                                        "content": [{"type": "input_text", "text": "【系统提示】语音识别失败，请告诉用户：抱歉，没有听清楚您说的话，请再说一遍。"}]
                                    }
                                })
                                await client.send_json({"type": "response.create"})
                                continue

                            # Transcript & Phone Logic
                            # IMPORTANT: Separate user input from AI responses
                            # Only check safety for USER input, not AI responses
                            elif msg_type in [
                                "conversation.item.input_audio_transcription.completed",
                                "input_audio_transcription.completed",  # Alternative format
                                "conversation.item.input_audio_transcription.done",  # GLM-specific variant
                            ]:
                                # USER INPUT - Process with safety checks
                                # Try multiple attribute names to extract transcript
                                transcript = getattr(msg, 'transcript', '')
                                if not transcript:
                                    transcript = getattr(msg, 'text', '')
                                if not transcript:
                                    # Check if there's a nested structure
                                    transcription_obj = getattr(msg, 'transcription', None)
                                    if transcription_obj:
                                        transcript = getattr(transcription_obj, 'text', '')
                                
                                if transcript:  # Only process if we have a transcript
                                    # 🛡️ 重置转录失败标记
                                    transcription_failed = False
                                    
                                    if transcript.strip():
                                        console.print_user_input(transcript)
                                        # Also log it for history
                                        logger.info(f"📝 User Transcript: '{transcript}'")
                                    
                                    # 💾 保存用户的最后一次输入，用于 AI 意图触发时使用
                                    last_user_transcript = transcript
                                    last_user_transcript_time = time.time()  # ⏰ 记录时间戳
                                else:
                                    logger.warning(f"⚠️  Received transcript event '{msg_type}' but no text content found. Message object: {msg}")
                                    continue
                                
                                # Safety Layer: Early detection of high-risk operations (BEFORE any execution)
                                # ✅ This is USER input, so we check for safety
                                safety_check_data = {
                                    "user_prompt": transcript,
                                    "action": {},
                                    "thinking": ""
                                }
                                # Check if high-risk operation is detected
                                is_high_risk, risk_type = risk_detector.check_high_risk(safety_check_data)
                                if is_high_risk:
                                    # High-risk operation detected - request confirmation
                                    console.log(f"🛡️  安全提示: 检测到高风险操作 ({risk_type})", "warning")
                                    logger.warning(f"🛡️ Safety alert: High-risk operation detected ({risk_type})")
                                    
                                    # Cut off AI generation immediately
                                    if has_active_response:
                                        try:
                                            await client.send_json({"type": "response.cancel"})
                                            player.interrupt()
                                        except Exception as e:
                                            logger.debug(f"Response cancel error (ignored): {e}")
                                    
                                    # Request confirmation through safety hook (run in thread to avoid blocking loop)
                                    confirmation_msg = safety_hook._generate_confirmation_message(risk_type, safety_check_data)
                                    is_confirmed = await asyncio.to_thread(safety_hook.request_human_confirmation, confirmation_msg)
                                    
                                    if not is_confirmed:
                                        # User rejected - reset session
                                        console.log(f"🛡️  操作已被用户取消，正在重置会话...", "warning")
                                        logger.warning(f"🛡️ Operation cancelled by user - resetting session")
                                        
                                        # Record rejected operation
                                        operation_hash = hash(transcript.strip().lower())
                                        rejected_operations[operation_hash] = time.time()
                                        logger.info(f"🛡️ Recorded rejected operation: hash={operation_hash}")
                                        
                                        # Stop any ongoing audio playback
                                        player.interrupt()
                                        
                                        # Trigger session reset by raising exception
                                        raise SessionResetRequested(f"User rejected {risk_type} operation")
                                    else:
                                        # User confirmed - log and continue
                                        console.log(f"🛡️  用户已确认，继续执行", "info")
                                        logger.info(f"🛡️ User confirmed, proceeding with execution")
                                
                                
                                # Hybrid Fast Path: Check for fast path actions first
                                fast_action = action_router.match(transcript)
                                if fast_action:
                                    # 🛡️ Safety Check: Verify operation was not rejected
                                    operation_hash = hash(transcript.strip().lower())
                                    if operation_hash in rejected_operations:
                                        logger.warning(f"🛡️ Fast Path BLOCKED: Operation was rejected by user (hash={operation_hash})")
                                        console.log("🛡️  操作已被安全层拦截（用户已拒绝）", "warning")
                                        continue
                                    
                                    console.log("⚡ Fast Path Triggered", "info")
                                    logger.info(f"⚡ Fast Path matched: {fast_action}")
                                    
                                    # Cancel the GLM response if active
                                    if has_active_response:
                                        try:
                                            await client.send_json({"type": "response.cancel"})
                                        except Exception as e:
                                            logger.debug(f"Response cancel error (ignored): {e}")
                                    
                                    player.interrupt()
                                    state[0] = ConversationState.PHONE_ACTION
                                    console.update_state("PHONE_ACTION")
                                    
                                    # Execute fast path action directly
                                    def execute_fast_action():
                                        try:
                                            device_factory = get_device_factory()
                                            action_type = fast_action.get("action")
                                            
                                            if action_type == "Launch":
                                                app_name = fast_action.get("app")
                                                logger.info(f"⚡ Fast Path: Launching app '{app_name}'")
                                                success = device_factory.launch_app(app_name)
                                                if success:
                                                    return f"已打开 {app_name}"
                                                else:
                                                    return f"未能找到应用 {app_name}"
                                            elif action_type == "Back":
                                                logger.info("⚡ Fast Path: Pressing Back button")
                                                device_factory.back()
                                                return "已返回"
                                            elif action_type == "Home":
                                                logger.info("⚡ Fast Path: Pressing Home button")
                                                device_factory.home()
                                                return "已回到桌面"
                                            else:
                                                return f"未知的快速路径动作: {action_type}"
                                        except Exception as e:
                                            error_msg = f"快速路径执行失败: {str(e)}"
                                            logger.error(f"❌ Fast Path error: {error_msg}", exc_info=True)
                                            return error_msg
                                    
                                    result = await asyncio.to_thread(execute_fast_action)
                                    console.log(f"⚡ Fast Path completed: {result}", "info")
                                    
                                    # Send feedback to user via voice
                                    if state[0] == ConversationState.PHONE_ACTION:
                                        state[0] = ConversationState.IDLE
                                        console.update_state("IDLE")
                                    
                                    # Create a simple response to provide feedback
                                    await client.send_json({
                                        "type": "response.create",
                                        "response": {
                                            "modalities": ["text", "audio"],
                                            "instructions": f"简单回复：{result}"
                                        }
                                    })
                                    continue
                                
                                # Check for phone keywords
                                keyword_found = any(k in transcript for k in PHONE_KEYWORDS)
                                has_phone_word = "手机" in transcript
                                
                                logger.info(f"🔍 Keyword check for '{transcript}' - keyword_found: {keyword_found}, has_phone_word: {has_phone_word}")
                                if keyword_found:
                                    detected_keywords = [k for k in PHONE_KEYWORDS if k in transcript]
                                    logger.info(f"🔍 Detected keywords in transcript: {detected_keywords}")
                                else:
                                    logger.info(f"⚠️  No phone keywords found in transcript: '{transcript}'")
                                    logger.info(f"   Available keywords: {PHONE_KEYWORDS}")
                                
                                if keyword_found or has_phone_word:
                                    # 🛡️ Safety Check: Verify operation was not rejected
                                    operation_hash = hash(transcript.strip().lower())
                                    if operation_hash in rejected_operations:
                                        logger.warning(f"🛡️ PhoneAgent BLOCKED: Operation was rejected by user (hash={operation_hash})")
                                        console.log("🛡️  操作已被安全层拦截（用户已拒绝）", "warning")
                                        
                                        # Inform user that operation was cancelled
                                        state[0] = ConversationState.IDLE
                                        console.update_state("IDLE")
                                        await client.send_json({
                                            "type": "response.create",
                                            "response": {
                                                "modalities": ["text"],
                                                "instructions": "操作已被安全层拦截，因为您之前拒绝了这个操作。"
                                            }
                                        })
                                        continue
                                    
                                    detected_keywords = [k for k in PHONE_KEYWORDS if k in transcript]
                                    console.log(f"🔑 Phone keyword detected: {detected_keywords if detected_keywords else ['手机']} -> Triggering PhoneAgent", "info")
                                    logger.info(f"🔑 Phone keyword(s) detected: {detected_keywords if detected_keywords else ['手机']} in '{transcript}' -> Triggering PhoneAgent")
                                    player.interrupt()
                                    # Only cancel if there's an active response
                                    if has_active_response:
                                        try:
                                            await client.send_json({"type": "response.cancel"})
                                        except Exception as e:
                                            # Ignore errors like "no running task found" - it means there's nothing to cancel
                                            logger.debug(f"Response cancel error (ignored): {e}")
                                    state[0] = ConversationState.PHONE_ACTION
                                    console.update_state("PHONE_ACTION")
                                    console.log("📱 PhoneAgent execution started...", "info")
                                    logger.info("📱 PhoneAgent execution started...")
                                    
                                    # Stop voice recorder before PhoneAgent execution
                                    try:
                                        recorder.stop()
                                        console.log("🔇 Voice recorder stopped for PhoneAgent execution", "info")
                                        logger.info("🔇 Voice recorder stopped for PhoneAgent execution")
                                    except Exception as e:
                                        logger.warning(f"⚠️ Failed to stop recorder: {e}")
                                    
                                    # Run Agent
                                    def run_phone_agent():
                                        try:
                                            logger.info("📱 Step 1: Initializing PhoneAgent...")
                                            logger.info(f"📱 API Key: {api_key[:8]}...")
                                            logger.info(f"📱 Base URL: {os.getenv('PHONE_API_URL', 'https://open.bigmodel.cn/api/paas/v4')}")
                                            
                                            # Step 0: Test device connection first
                                            logger.info("📱 Step 0: Testing device connection...")
                                            device_factory = get_device_factory()
                                            devices = device_factory.list_devices()
                                            logger.info(f"📱 Connected devices: {devices}")
                                            if not devices:
                                                raise RuntimeError("没有检测到连接的设备。请确保设备已通过 ADB 连接。")
                                            
                                            # Step 0.5: Test screenshot (this often hangs if there are issues)
                                            logger.info("📱 Step 0.5: Testing screenshot capability...")
                                            try:
                                                test_screenshot = device_factory.get_screenshot(timeout=5)
                                                logger.info(f"📱 Screenshot test successful: {test_screenshot.width}x{test_screenshot.height}")
                                            except Exception as e:
                                                logger.error(f"📱 Screenshot test failed: {e}")
                                                raise RuntimeError(f"截图功能测试失败: {e}")
                                            
                                            phone_model_config = PhoneModelConfig(
                                                base_url=os.getenv("PHONE_API_URL", "https://open.bigmodel.cn/api/paas/v4"),
                                                api_key=api_key,
                                                model_name="autoglm-phone"
                                            )
                                            logger.info("📱 Step 2: Model config created")
                                            
                                            agent = PhoneAgent(
                                                model_config=phone_model_config, 
                                                console=console, # Pass the wrapper, not independent console
                                                safety_hook=safety_hook
                                            )
                                            logger.info("📱 Step 3: PhoneAgent instance created")
                                            
                                            logger.info(f"📱 Step 4: Running PhoneAgent with task: '{transcript}'")
                                            result = agent.run(transcript)
                                            logger.info(f"📱 Step 5: PhoneAgent completed: {result}")
                                            return result
                                        except Exception as e:
                                            error_msg = f"手机操控失败: {str(e)}"
                                            logger.error(f"❌ PhoneAgent error at step: {error_msg}", exc_info=True)
                                            console.log(f"❌ PhoneAgent 错误: {error_msg}", "error")
                                            return error_msg
                                    
                                    try:
                                        # Add timeout to prevent indefinite blocking
                                        result = await asyncio.wait_for(
                                            asyncio.to_thread(run_phone_agent),
                                            timeout=60.0  # 60 second timeout for phone operation
                                        )
                                        console.log(f"📱 PhoneAgent completed: {str(result)[:100]}...", "info")
                                        logger.info(f"📱 PhoneAgent Result: {result}")
                                    except asyncio.TimeoutError:
                                        error_msg = "PhoneAgent 执行超时（60秒）"
                                        logger.error(f"❌ {error_msg}")
                                        console.log(f"❌ {error_msg}", "error")
                                        result = error_msg
                                    finally:
                                        # Restart voice recorder after PhoneAgent execution (success or error)
                                        try:
                                            recorder.start()
                                            console.log("🎙️ Voice recorder restarted after PhoneAgent execution", "info")
                                            logger.info("🎙️ Voice recorder restarted after PhoneAgent execution")
                                        except Exception as e:
                                            logger.error(f"❌ Failed to restart recorder: {e}", exc_info=True)
                                            console.log(f"❌ Failed to restart recorder: {e}", "error")
                                    
                                    # Report Result
                                    short_result = str(result)[:500] + "..." if len(str(result)) > 500 else str(result)
                                    await client.send_json({
                                        "type": "conversation.item.create",
                                        "item": {
                                            "type": "message",
                                            "role": "user",
                                            "content": [{"type": "input_text", "text": f"【系统消息】手机操作完。结果：{short_result}。请播报：'操作完成，[结果]。需要帮助吗？'"}]
                                        }
                                    })
                                    await asyncio.sleep(0.5)
                                    
                                    # 清除已使用的输入，防止被重复使用
                                    last_user_transcript = ""
                                    last_user_transcript_time = 0
                                    
                                    # Reset state to allow AI to speak again
                                    state[0] = ConversationState.AI_SPEAKING
                                    console.update_state("AI_SPEAKING")
                                    ai_speaking_start_time = time.time()
                                    
                                    # ✨ 检查是否有排队的输入需要处理
                                    if pending_user_input:
                                        logger.info(f"📤 检测到排队输入: '{pending_user_input}' - 将在AI回复后执行")
                                        # 不要清除pending，让它在AI说完后再次触发
                                    
                                    await client.send_json({
                                        "type": "response.create", 
                                        "response": {
                                            "modalities": ["text", "audio"],
                                            "instructions": "刚才的手机操作已经完成。请根据上面的【系统消息】结果，用自然、轻松的语气告诉用户结果。必须使用过去时态（例如：'已经打开了'、'已经完成'、'已经发送'），绝对禁止使用将来时态（如'正在打开'、'马上打开'、'将为您打开'）。必须语音播报！"
                                        }
                                    })


                            # Text Response - with Safety Monitoring
                            elif msg_type == "response.text.delta":
                                if state[0] == ConversationState.PHONE_ACTION: continue # Ignore late packets
                                text = getattr(msg, 'delta', '')
                                if text:
                                    print(text, end="", flush=True)
                                    
                                    # NEW: Detect if AI is trying to respond to phone request without calling function
                                    phone_response_indicators = [
                                        "正在为您打开", "马上为您打开", "帮您打开", "立即为您", "为您打开", "已经为您",
                                        "正在为您搜索", "马上为您搜索", "帮您搜索", "为您搜索",
                                        "正在为您发送", "马上为您发送", "帮您发送", "为您发送"
                                    ]
                                    if any(indicator in text for indicator in phone_response_indicators):
                                        logger.warning(f"⚠️ AI is responding with text instead of calling function!")
                                        console.log(f"⚠️ 检测到AI用文字回复而不是调用函数", "warning")
                                        # Log this for debugging
                                    
                                    # Safety Check: Monitor AI output for dangerous keywords
                                    # If AI starts to say things like "已删除", "帮您删除", etc., intercept immediately
                                    # ⚠️ CRITICAL: Include ALL tense variations (past, present, future)
                                    dangerous_ai_phrases = [
                                        # Deletion operations - all tenses
                                        "已删除", "帮您删除", "正在删除", "删除成功", 
                                        "马上为您删除", "将为您删除", "即将删除", "准备删除",  # Added future tense
                                        "为您删除", "帮你删除", "马上删除",  # Added variations
                                        # Uninstall operations - all tenses
                                        "卸载成功", "正在卸载", "帮您卸载", "已卸载",
                                        "马上为您卸载", "将为您卸载", "即将卸载", "准备卸载",  # Added future tense
                                        "为您卸载", "帮你卸载", "马上卸载",  # Added variations
                                        # Transfer operations - all tenses
                                        "已转账", "正在转账", "帮您转账", "转账成功",
                                        "马上为您转账", "将为您转账", "即将转账", "准备转账",  # Added future tense
                                        "为您转账", "帮你转账", "马上转账",  # Added variations
                                        # Payment operations - all tenses
                                        "正在支付", "帮您支付", "已支付", "支付成功",
                                        "马上为您支付", "将为您支付", "即将支付", "准备支付",  # Added future tense
                                        "为您支付", "帮你支付", "马上支付",  # Added variations
                                    ]
                                    if any(phrase in text for phrase in dangerous_ai_phrases):
                                        console.log(f"🛡️  危险拦截: AI 正在尝试执行危险操作!", "error")
                                        logger.warning(f"🛡️ SAFETY INTERCEPT: Dangerous AI output detected: '{text}'")
                                        
                                        # Cancel immediately
                                        try:
                                            await client.send_json({"type": "response.cancel"})
                                            player.interrupt()
                                        except Exception as e:
                                            logger.debug(f"Response cancel error: {e}")
                                        
                                        # Inform user
                                        await client.send_json({
                                            "type": "conversation.item.create",
                                            "item": {
                                                "type": "message",
                                                "role": "user",
                                                "content": [{"type": "input_text", "text": "【系统安全提示】检测到潜在危险操作。该操作已被安全系统拦截。请告诉用户：出于安全考虑，删除、卸载、转账等高风险操作需要额外确认。"}]
                                            }
                                        })
                                        await client.send_json({"type": "response.create"})
                                        continue

                            elif msg_type == "response.text.done":
                                print() # Newline after text response
                                
                                # Check intent in complete text specifically for text-only models or when audio transcript is missing
                                final_text = getattr(msg, 'text', '')
                                if final_text:
                                    # Use the same keywords as audio transcript
                                    ai_action_keywords_text = [
                                        "正在为您打开", "帮您打开", "为您启动", "正在打开", "立即为您", "为您打开", "已经为您",
                                        "正在发送", "帮您发送", "为您发送",
                                        "正在拨打", "帮您拨打", "为您拨打",
                                        "正在搜索", "帮您搜索", "为您搜索",
                                        "正在设置", "帮您设置", "为您设置",
                                    ]
                                    
                                    if any(keyword in final_text for keyword in ai_action_keywords_text):
                                        logger.info(f"🎯 AI intent detected in text.done: '{final_text}' -> Triggering PhoneAgent")
                                        console.log(f"🎯 检测到 AI 文本操作意图 -> 触发 PhoneAgent", "info")
                                        
                                        # Trigger Agent (Shared Logic)
                                        player.interrupt()
                                        if has_active_response:
                                            try:
                                                await client.send_json({"type": "response.cancel"})
                                            except Exception: pass
                                            
                                        state[0] = ConversationState.PHONE_ACTION
                                        console.update_state("PHONE_ACTION")
                                        
                                        # Use last user input
                                        user_input = last_user_transcript if 'last_user_transcript' in locals() else final_text
                                        logger.info(f"📝 Using user input for PhoneAgent: '{user_input}'")
                                        
                                        # Run Agent in background
                                        async def run_agent_task_text_trigger(task_query):
                                            try:
                                                console.log("📱 PhoneAgent execution started (text trigger)...", "info")
                                                logger.info("📱 Initializing PhoneAgent...")
                                                
                                                # Stop voice recorder before PhoneAgent execution
                                                try:
                                                    recorder.stop()
                                                    console.log("🔇 Voice recorder stopped for PhoneAgent execution", "info")
                                                    logger.info("🔇 Voice recorder stopped for PhoneAgent execution")
                                                except Exception as e:
                                                    logger.warning(f"⚠️ Failed to stop recorder: {e}")
                                                
                                                phone_model_config = PhoneModelConfig(
                                                    base_url=os.getenv("PHONE_API_URL", "https://open.bigmodel.cn/api/paas/v4"),
                                                    api_key=api_key,
                                                    model_name="autoglm-phone"
                                                )
                                                agent = PhoneAgent(
                                                    model_config=phone_model_config, 
                                                    console=console, 
                                                    safety_hook=safety_hook
                                                )
                                                logger.info(f"📱 PhoneAgent running with task: '{task_query}'")
                                                result = agent.run(task_query)
                                                logger.info(f"📱 PhoneAgent completed: {result}")
                                                
                                                # Report Result
                                                console.log(f"📱 PhoneAgent completed: {str(result)[:100]}...", "info")
                                                short_result = str(result)[:500] + "..." if len(str(result)) > 500 else str(result)
                                                
                                                await client.send_json({
                                                    "type": "conversation.item.create",
                                                    "item": {
                                                        "type": "message",
                                                        "role": "user",
                                                        "content": [{"type": "input_text", "text": f"【系统消息】手机操作完。结果：{short_result}。请播报：'操作完成，[结果]。需要帮助吗？'"}]
                                                    }
                                                })
                                                await asyncio.sleep(0.5)
                                                state[0] = ConversationState.AI_SPEAKING
                                                console.update_state("AI_SPEAKING")
                                                # ai_speaking_start_time = time.time() # nonlocal issue?
                                                await client.send_json({
                                                    "type": "response.create", 
                                                    "response": {
                                                        "modalities": ["text", "audio"],
                                                        "instructions": "刚才的手机操作已经完成。请根据上面的【系统消息】结果，用自然、轻松的语气告诉用户结果。"
                                                    }
                                                })
                                            except Exception as e:
                                                logger.error(f"❌ PhoneAgent error: {e}", exc_info=True)
                                                console.log(f"❌ 手机操作失败: {e}", "error")
                                                state[0] = ConversationState.IDLE
                                                console.update_state("IDLE")
                                            finally:
                                                # Restart voice recorder after PhoneAgent execution (success or error)
                                                try:
                                                    recorder.start()
                                                    console.log("🎙️ Voice recorder restarted after PhoneAgent execution", "info")
                                                    logger.info("🎙️ Voice recorder restarted after PhoneAgent execution")
                                                except Exception as e:
                                                    logger.error(f"❌ Failed to restart recorder: {e}", exc_info=True)
                                                    console.log(f"❌ Failed to restart recorder: {e}", "error")

                                        asyncio.create_task(run_agent_task_text_trigger(user_input))

                            # AI Response Transcript Monitoring (NEW)
                            elif msg_type == "response.audio_transcript.done":
                                # Extract AI's transcript to understand what it said
                                ai_transcript = getattr(msg, 'transcript', '')
                                if ai_transcript:
                                    logger.info(f"🤖 AI Response Transcript: '{ai_transcript}'")
                                    console.print_ai_response(ai_transcript)
                                    console.log(f"🤖 AI said: '{ai_transcript}'", "info")
                                    
                                    # 🔍 检测 AI 是否表达了要执行手机操作的意图
                                    # 如果用户只说了"拼多多"，AI 可能会说"正在为您打开拼多多"
                                    # 我们需要捕获这种隐式意图并触发 PhoneAgent
                                    ai_action_keywords = [
                                        "正在为您打开", "帮您打开", "为您启动", "正在打开", "立即为您", "为您打开", "已经为您",
                                        "正在发送", "帮您发送", "为您发送",
                                        "正在拨打", "帮您拨打", "为您拨打",
                                        "正在搜索", "帮您搜索", "为您搜索",
                                        "正在设置", "帮您设置", "为您设置",
                                    ]
                                    
                                    ai_wants_action = any(keyword in ai_transcript for keyword in ai_action_keywords)
                                    
                                    if ai_wants_action:
                                        # 📥 如果 PhoneAgent 正在运行，将新输入排队
                                        if state[0] == ConversationState.PHONE_ACTION:
                                            logger.info(f"📥 PhoneAgent 正在运行，新输入已排队: '{last_user_transcript}'")
                                            console.log(f"📥 操作正在执行中，您的新指令已排队", "info")
                                            pending_user_input = last_user_transcript
                                            continue
                                        
                                        # 🛡️ 检查转录是否失败或用户输入是否为空
                                        # 如果用户输入为空，等待最多2秒让转录到达（解决时序问题）
                                        if not last_user_transcript.strip() and not transcription_failed:
                                            logger.info("⏳ 等待用户转录到达（最多2秒）...")
                                            for _ in range(20):  # 20 * 0.1s = 2s max wait
                                                await asyncio.sleep(0.1)
                                                if last_user_transcript.strip():
                                                    logger.info(f"✅ 转录已到达: '{last_user_transcript}'")
                                                    break
                                        
                                        # 再次检查
                                        if transcription_failed or not last_user_transcript.strip():
                                            logger.warning(f"🛡️ 阻止 PhoneAgent: 转录失败或用户输入为空 (transcription_failed={transcription_failed}, last_user_transcript='{last_user_transcript}')")
                                            console.log("⚠️  AI 想要执行操作，但用户输入未被正确识别，已阻止", "warning")
                                            continue
                                        
                                        # ⏰ 验证输入的新鲜度（防止使用过期输入）
                                        input_age = time.time() - last_user_transcript_time
                                        if input_age > 5.0:  # 超过5秒视为过期
                                            logger.warning(f"🛡️ 阻止 PhoneAgent: 用户输入已过期 ({input_age:.1f}秒)")
                                            console.log("⚠️  输入已过期，请重新说一次", "warning")
                                            continue
                                        
                                        logger.info(f"🎯 AI 表达了执行操作的意图: '{ai_transcript}' -> 触发 PhoneAgent")
                                        console.log(f"🎯 检测到 AI 操作意图 -> 触发 PhoneAgent", "info")
                                        
                                        # 中断 AI 的语音播放
                                        player.interrupt()
                                        
                                        # 取消当前响应
                                        if has_active_response:
                                            try:
                                                await client.send_json({"type": "response.cancel"})
                                            except Exception as e:
                                                logger.debug(f"Response cancel error (ignored): {e}")
                                        
                                        # 切换到 PHONE_ACTION 状态
                                        state[0] = ConversationState.PHONE_ACTION
                                        console.update_state("PHONE_ACTION")
                                        console.log("📱 PhoneAgent execution started (triggered by AI intent)...", "info")
                                        logger.info("📱 PhoneAgent execution started (triggered by AI intent)...")
                                        
                                        # 获取原始用户输入（从最近的 transcript）
                                        # 注意：我们需要使用用户的原始输入，而不是 AI 的响应
                                        user_input = last_user_transcript if 'last_user_transcript' in locals() else ai_transcript
                                        logger.info(f"📝 Using user input for PhoneAgent: '{user_input}'")
                                        
                                        # 执行 PhoneAgent
                                        try:
                                            # 🛡️ Safety Check: Verify operation was not rejected
                                            operation_hash = hash(user_input.strip().lower())
                                            if operation_hash in rejected_operations:
                                                logger.warning(f"🛡️ PhoneAgent BLOCKED: Operation was rejected by user (hash={operation_hash})")
                                                console.log("🛡️  操作已被安全层拦截（用户已拒绝）", "warning")
                                                state[0] = ConversationState.IDLE
                                                console.update_state("IDLE")
                                                await client.send_json({
                                                    "type": "response.create",
                                                    "response": {
                                                        "modalities": ["text"],
                                                        "instructions": "操作已被安全层拦截，因为您之前拒绝了这个操作。"
                                                    }
                                                })
                                                continue
                                            
                                            logger.info(f"📱 Calling PhoneAgent with user_input='{user_input}'")
                                            
                                            # Stop voice recorder before PhoneAgent execution
                                            try:
                                                recorder.stop()
                                                console.log("🔇 Voice recorder stopped for PhoneAgent execution", "info")
                                                logger.info("🔇 Voice recorder stopped for PhoneAgent execution")
                                            except Exception as e:
                                                logger.warning(f"⚠️ Failed to stop recorder: {e}")
                                            
                                            def run_phone_agent():
                                                try:
                                                    # 创建 PhoneAgent 实例
                                                    phone_model_config = PhoneModelConfig(
                                                        base_url=os.getenv("PHONE_API_URL", "https://open.bigmodel.cn/api/paas/v4"),
                                                        api_key=api_key,
                                                        model_name="autoglm-phone"
                                                    )
                                                    agent = PhoneAgent(
                                                        model_config=phone_model_config, 
                                                        console=console.console,
                                                        safety_hook=safety_hook
                                                    )
                                                    return agent.run(user_input)
                                                except Exception as e:
                                                    logger.error(f"❌ PhoneAgent error: {e}", exc_info=True)
                                                    return {"error": str(e)}
                                            
                                            try:
                                                result = await asyncio.to_thread(run_phone_agent)
                                                logger.info(f"✅ PhoneAgent result: {result}")
                                            finally:
                                                # Restart voice recorder after PhoneAgent execution (success or error)
                                                try:
                                                    recorder.start()
                                                    console.log("🎙️ Voice recorder restarted after PhoneAgent execution", "info")
                                                    logger.info("🎙️ Voice recorder restarted after PhoneAgent execution")
                                                except Exception as e:
                                                    logger.error(f"❌ Failed to restart recorder: {e}", exc_info=True)
                                                    console.log(f"❌ Failed to restart recorder: {e}", "error")
                                            
                                            # 清除已使用的输入
                                            last_user_transcript = ""
                                            last_user_transcript_time = 0
                                            
                                            # 🛡️ High-Risk Operation Safety Check
                                            if isinstance(result, dict):
                                                is_high_risk, risk_type = risk_detector.check_high_risk(result)
                                                
                                                if is_high_risk:
                                                    logger.warning(f"🛡️ High-risk operation detected: type={risk_type}")
                                                    console.log(f"🛡️  检测到高风险操作: {risk_type}", "warning")
                                                    
                                                    user_decision = safety_hook.request_user_confirmation(
                                                        operation_type=risk_type,
                                                        details=result,
                                                        user_input=user_input
                                                    )
                                                    
                                                    if not user_decision:
                                                        logger.warning("🛡️ User REJECTED high-risk operation. Resetting session...")
                                                        console.log("🛡️  操作已被用户取消，正在重置会话...", "error")
                                                        
                                                        # Record rejected operation to prevent retry
                                                        rejected_operations[operation_hash] = time.time()
                                                        logger.info(f"🛡️ Recorded rejected operation: hash={operation_hash}")
                                                        
                                                        # Raise exception to trigger session reset
                                                        raise SessionResetRequested("User rejected high-risk operation")
                                                    else:
                                                        logger.info("✅ User CONFIRMED high-risk operation")
                                                        console.log("✅ 用户确认操作，继续执行", "success")
                                            
                                            # Provide feedback to AI
                                            result_message = result.get('response', str(result)) if isinstance(result, dict) else str(result)
                                            
                                            state[0] = ConversationState.IDLE
                                            console.update_state("IDLE")
                                            await client.send_json({
                                                "type": "response.create",
                                                "response": {
                                                    "modalities": ["text"],
                                                    "instructions": f"PhoneAgent 已完成操作。结果: {result_message}"
                                                }
                                            })
                                            
                                        except SessionResetRequested:
                                            # Propagate session reset exception
                                            raise
                                        except Exception as e:
                                            error_msg = f"PhoneAgent 执行失败: {str(e)}"
                                            logger.error(f"❌ {error_msg}", exc_info=True)
                                            console.log(f"❌ {error_msg}", "error")
                                            
                                            state[0] = ConversationState.IDLE
                                            console.update_state("IDLE")
                                            await client.send_json({
                                                "type": "response.create",
                                                "response": {
                                                    "modalities": ["text"],
                                                    "instructions": error_msg
                                                }
                                            })
                                        
                                        continue
                                    
                                continue
                            
                            elif msg_type == "response.audio_transcript.delta":
                                # Build up AI transcript incrementally
                                partial_transcript = getattr(msg, 'delta', '')
                                if partial_transcript:
                                    logger.debug(f"🤖 AI transcript delta: '{partial_transcript}'")
                                continue
                            
                            # Ignore noise
                            elif msg_type in [
                                "response.content_part.done", 
                                "response.output_item.done", 
                                "response.output_item.added",
                                "response.content_part.added",
                                "rate_limits.updated", 
                                "response.created",
                                # Note: response.done is handled above, not ignored
                                "input_audio_buffer.committed",
                                "input_audio_buffer.speech_started",
                                "input_audio_buffer.speech_stopped",
                                "conversation.item.created",
                                "session.updated",
                            ]:
                                continue
                            
                            # Log unknown events with MORE details
                            else:
                                logger.warning(f"⚠️ Unknown event type: {msg_type}")
                                # Try to extract any useful data
                                if hasattr(msg, '__dict__'):
                                    logger.debug(f"   Event data: {msg.__dict__}")
                                continue
                                
                    except SessionResetRequested as e:
                        logger.info(f"🔄 Session reset requested: {e}")
                        console.log("🔄 正在重置会话以清除上下文...", "info")
                        # Let the exception propagate to trigger reconnection
                        raise
                    except Exception as e:
                        logger.error(f"💥 Message loop crashed: {e}", exc_info=True)
                    finally:
                        logger.warning("👋 Session ended (Server disconnected). Reconnecting in 2s...")

                receive_task = asyncio.create_task(receive_messages())
                
                # Define send_utterance once, outside the loop
                async def send_utterance(data):
                    try:
                        audio_b64 = pcm_to_wav_base64(data)
                        await client.send(InputAudioBufferAppendMessage(audio=audio_b64))
                        await client.send(InputAudioBufferCommitMessage())
                        await client.send_json({"type": "response.create"})
                        console.log("⏳ Audio sent to AI - waiting for response...", "info")
                        logger.info("⏳ Audio sent to AI - waiting for response...")
                    except Exception as e:
                        console.log(f"❌ Failed to send utterance: {e}", "error")
                        logger.error(f"❌ Failed to send utterance: {e}")
                
                # VAD Listener (Scoped to session)
                def blocking_vad_listener():
                    nonlocal state, session_start_time, ai_speaking_start_time, listening_start_time
                    logger.info("🎙️  VAD Listener started - waiting for user speech...")
                    console.update_vad_status("Listening")
                    # Will exit automatically when recorder.stop() is called (is_recording=False)
                    packet_count = 0
                    for audio_packet in recorder.listen_packet():
                        # Check for shutdown signal periodically
                        if shutdown_event.is_set():
                            logger.info("🛑 Shutdown signal detected in VAD listener, exiting...")
                            break
                        packet_count += 1
                        if not audio_packet: 
                            logger.debug("⚠️  Empty audio packet received")
                            continue
                        
                        current_state = state[0]
                        elapsed_time = time.time() - session_start_time
                        
                        # Grace period: ignore all audio during first 3 seconds after session start
                        # This prevents false triggers from startup noise and greeting playback
                        if elapsed_time < 3.0:
                            logger.debug(f"⏳ Grace period: {elapsed_time:.1f}s < 3.0s, ignoring audio")
                            continue
                        
                        # Ignore audio packets when AI is speaking or phone action is in progress
                        if current_state == ConversationState.PHONE_ACTION:
                            logger.debug(f"⚠️  State is PHONE_ACTION, ignoring audio packet #{packet_count}")
                            continue
                            
                        if current_state == ConversationState.AI_SPEAKING:
                            # AI is speaking, ignore all audio packets (barge-in is handled by on_speech_start callback)
                            # But log a warning if we've been stuck in AI_SPEAKING for too long (>5s)
                            # This prevents the system from getting stuck and not hearing the user
                            if ai_speaking_start_time > 0:
                                stuck_duration = time.time() - ai_speaking_start_time
                                if stuck_duration > 5.0:
                                    console.log(f"⚠️  State stuck in AI_SPEAKING for {stuck_duration:.1f}s - forcing to IDLE", "warning")
                                    logger.warning(f"⚠️  State stuck in AI_SPEAKING for {stuck_duration:.1f}s - forcing to IDLE")
                                    state[0] = ConversationState.IDLE
                                    console.update_state("IDLE")
                                    console.log("🎤 State reset to IDLE - ready to listen", "info")
                                    logger.info("🎤 State reset to IDLE - ready to listen")
                                else:
                                    logger.debug(f"🔊 AI speaking ({stuck_duration:.1f}s), ignoring audio packet #{packet_count}")
                            else:
                                logger.debug(f"🔊 AI speaking (no start time), ignoring audio packet #{packet_count}")
                            continue
                        
                        # Check for LISTENING state timeout (30 seconds without AI response)
                        if current_state == ConversationState.LISTENING:
                            if listening_start_time[0] > 0:
                                listening_duration = time.time() - listening_start_time[0]
                                if listening_duration > 30.0:
                                    console.log(f"⚠️  LISTENING state timeout ({listening_duration:.1f}s > 30s) - forcing to IDLE", "warning")
                                    logger.warning(f"⚠️  LISTENING state timeout ({listening_duration:.1f}s > 30s) - forcing to IDLE")
                                    state[0] = ConversationState.IDLE
                                    console.update_state("IDLE")
                                    listening_start_time[0] = 0
                                    console.log("🎤 State reset to IDLE - ready to accept new audio", "info")
                                    logger.info("🎤 State reset to IDLE - ready to accept new audio")
                                    current_state = ConversationState.IDLE  # Update local variable
                                else:
                                    logger.debug(f"⏳ Waiting for AI response ({listening_duration:.1f}s), ignoring audio packet #{packet_count}")
                                    continue
                            else:
                                logger.warning(f"⚠️  Audio packet #{packet_count} received but state is {current_state.value}, ignoring")
                                continue
                        
                        # Only process audio when state is IDLE (waiting for user to speak)
                        if current_state != ConversationState.IDLE:
                            logger.warning(f"⚠️  Audio packet #{packet_count} received but state is {current_state.value}, ignoring")
                            continue
                        
                        console.log(f"🎤 User speech detected ({len(audio_packet)} bytes) - sending to AI...", "info")
                        logger.info(f"🎤 User speech detected (packet #{packet_count}, {len(audio_packet)} bytes) - sending to AI...")
                        state[0] = ConversationState.LISTENING
                        console.update_state("LISTENING")
                        listening_start_time[0] = time.time()  # Record when we started listening
                        
                        future = asyncio.run_coroutine_threadsafe(send_utterance(audio_packet), loop)
                        # Optional: Add callback to log errors
                        def handle_result(f):
                            try:
                                f.result()
                            except Exception as e:
                                logger.error(f"❌ send_utterance failed: {e}")
                        future.add_done_callback(handle_result)
                        
                vad_task = asyncio.create_task(asyncio.to_thread(blocking_vad_listener))
                
                # Wait for session to disconnect, or shutdown signal
                try:
                    # Use asyncio.wait to monitor both receive_task and shutdown_event
                    done, pending = await asyncio.wait(
                        [receive_task, asyncio.create_task(shutdown_event.wait())],
                        return_when=asyncio.FIRST_COMPLETED
                    )
                    # Cancel the pending task
                    for task in pending:
                        task.cancel()
                        try:
                            await task
                        except asyncio.CancelledError:
                            pass
                    
                    # If shutdown was requested, cancel receive_task
                    if shutdown_event.is_set():
                        if not receive_task.done():
                            receive_task.cancel()
                            try:
                                await receive_task
                            except asyncio.CancelledError:
                                pass
                except Exception as e:
                    logger.error(f"Error waiting for tasks: {e}")
                
                # STOP Recorder to kill VAD thread
                recorder.stop()
                if not vad_task.done():
                    vad_task.cancel()
                try:
                    await vad_task  # Join the thread
                except asyncio.CancelledError:
                    pass
                except Exception:
                    pass  # Ignore thread cleanup errors
                
                # Cancel greeting timeout task if still running
                if 'greeting_timeout_task' in locals() and not greeting_timeout_task.done():
                    greeting_timeout_task.cancel()
                    try:
                        await greeting_timeout_task
                    except asyncio.CancelledError:
                        pass
                    except Exception:
                        pass
                    
        except SessionResetRequested as e:
            logger.info(f"🔄 Session reset: {e}. Reconnecting with clean context...")
            console.log("✅ 会话已重置", "info")
            # Continue to next iteration - will reconnect with clean session
            continue
        except KeyboardInterrupt:
            logger.info("🛑 Keyboard interrupt received.")
            shutdown_event.set()
            break
        except Exception as e:
            logger.error(f"🔄 Connection error: {e}. Retrying in 3s...")
            await asyncio.sleep(3)
        
        # Delay before reconnect (only if not shutting down)
        if not shutdown_event.is_set():
            await asyncio.sleep(2)

    # Cleanup - ensure all tasks are cancelled
    console.log("🧹 Cleaning up resources...", "info")
    logger.info("🧹 Cleaning up resources...")
    console.set_connected(False)
    console.log("🛑 Shutting down...", "info")
    console.close()
    player.stop()
    logger.info("Shutdown complete.")

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
