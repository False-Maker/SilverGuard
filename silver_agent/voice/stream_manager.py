import asyncio
import base64
import json
import logging
import time
import uuid
import io
import wave
import websockets
from typing import Optional, Callable, Dict

logger = logging.getLogger(__name__)

class VoiceStreamManager:
    """
    Manages the WebSocket connection to Zhipu GLM-Realtime API.
    Based on official MetaGLM/glm-realtime-sdk Python example.
    """
    
    URL = "wss://open.bigmodel.cn/api/paas/v4/realtime"
    
    def __init__(self, api_key: str, model: str = "glm-realtime", sample_rate: int = 16000):
        self.api_key = api_key
        self.model = model
        self.sample_rate = sample_rate
        self.ws: Optional[websockets.WebSocketClientProtocol] = None
        self._is_connected = False
        self._on_message_callback: Optional[Callable[[Dict], None]] = None
        self._on_audio_callback: Optional[Callable[[bytes], None]] = None
        
        # Audio buffer for accumulating PCM before sending
        self._audio_buffer = bytearray()
        self._buffer_lock = asyncio.Lock()

    async def connect(self):
        """Establish WebSocket connection with authentication."""
        headers = {
            "Authorization": f"Bearer {self.api_key}"
        }
        
        logger.info(f"Connecting to {self.URL}...")
        try:
            self.ws = await websockets.connect(self.URL, additional_headers=headers)
            self._is_connected = True
            logger.info("WebSocket connected.")
            
            # Start receive loop in background
            asyncio.create_task(self._receive_loop())
            
            # Configure session
            await self._create_session()
            
        except Exception as e:
            logger.error(f"Connection failed: {e}")
            self._is_connected = False
            raise

    async def _create_session(self):
        """Send session configuration to initialize the voice model."""
        if not self.ws:
            return
        
        # Session configuration based on official SDK example
        session_config = {
            "event_id": str(uuid.uuid4()),
            "client_timestamp": int(time.time() * 1000),
            "type": "session.update",
            "session": {
                "model": self.model,
                "modalities": ["audio", "text"],
                "instructions": "你是SilverGuard智能助手，一个友好的语音对话机器人。请用自然、温暖、热情的语气回答问题。说话要快一些。",
                "voice": "tongtong",
                "input_audio_format": "wav",
                "output_audio_format": "pcm",
                "input_audio_noise_reduction": {"type": "far_field"},
                "temperature": 0.7,
                "max_response_output_tokens": "inf",
                # Use Client VAD (client-side voice activity detection)
                "turn_detection": {"type": "client_vad"},
                "beta_fields": {
                    "chat_mode": "audio",
                    "tts_source": "e2e",
                    "auto_search": False,
                    "greeting_config": {
                        "enable": True,
                        "content": "你好，我是SilverGuard智能助手，有什么可以帮助你的吗？"
                    }
                },
                "tools": []
            }
        }
        
        try:
            await self.ws.send(json.dumps(session_config))
            logger.info(f"Session configured with model: {self.model}")
        except Exception as e:
            logger.error(f"Failed to configure session: {e}")

    async def disconnect(self):
        """Close WebSocket connection."""
        if self.ws:
            await self.ws.close()
            self._is_connected = False
            logger.info("WebSocket disconnected.")

    def set_callbacks(self, on_message=None, on_audio=None):
        """Set callbacks for incoming messages and audio."""
        self._on_message_callback = on_message
        self._on_audio_callback = on_audio

    def _pcm_to_wav_base64(self, pcm_data: bytes) -> str:
        """Convert raw PCM bytes to base64-encoded WAV."""
        wav_buffer = io.BytesIO()
        with wave.open(wav_buffer, 'wb') as wav_file:
            wav_file.setnchannels(1)  # Mono
            wav_file.setsampwidth(2)  # 16-bit
            wav_file.setframerate(self.sample_rate)
            wav_file.writeframes(pcm_data)
        wav_buffer.seek(0)
        return base64.b64encode(wav_buffer.getvalue()).decode('utf-8')

    async def send_audio_chunk(self, pcm_data: bytes):
        """
        Accumulate audio chunks and send when buffer is large enough.
        Audio is sent as base64-encoded WAV in JSON messages.
        """
        if not self._is_connected or not self.ws:
            return
        
        async with self._buffer_lock:
            self._audio_buffer.extend(pcm_data)
            
            # Send when we have ~100ms of audio (1600 samples at 16kHz = 3200 bytes)
            if len(self._audio_buffer) >= 3200:
                await self._send_buffered_audio()

    async def _send_buffered_audio(self):
        """Send accumulated audio buffer as input_audio_buffer.append message."""
        if not self._audio_buffer:
            return
            
        try:
            audio_base64 = self._pcm_to_wav_base64(bytes(self._audio_buffer))
            self._audio_buffer.clear()
            
            message = {
                "event_id": str(uuid.uuid4()),
                "type": "input_audio_buffer.append",
                "audio": audio_base64,
                "client_timestamp": int(time.time() * 1000)
            }
            await self.ws.send(json.dumps(message))
            logger.debug(f"Sent audio chunk: {len(audio_base64)} chars base64")
        except Exception as e:
            logger.error(f"Failed to send audio: {e}")

    async def commit_audio_buffer(self):
        """
        Commit the audio buffer to signal end of speech.
        Must be called when VAD detects speech ended.
        """
        if not self._is_connected or not self.ws:
            return
        
        # First flush any remaining audio
        async with self._buffer_lock:
            if self._audio_buffer:
                await self._send_buffered_audio()
        
        try:
            message = {
                "event_id": str(uuid.uuid4()),
                "type": "input_audio_buffer.commit",
                "client_timestamp": int(time.time() * 1000)
            }
            await self.ws.send(json.dumps(message))
            logger.info("📤 Committed audio buffer (speech ended)")
        except Exception as e:
            logger.error(f"Failed to commit audio buffer: {e}")

    async def request_response(self):
        """
        Trigger model to generate a response.
        Call after commit_audio_buffer().
        """
        if not self._is_connected or not self.ws:
            return
        
        try:
            message = {
                "event_id": str(uuid.uuid4()),
                "type": "response.create"
            }
            await self.ws.send(json.dumps(message))
            logger.info("📤 Requested response from model")
        except Exception as e:
            logger.error(f"Failed to request response: {e}")

    async def send_text(self, text: str):
        """Send text message to model."""
        if not self._is_connected or not self.ws:
            return
            
        # Text input uses conversation.item.create
        message = {
            "event_id": str(uuid.uuid4()),
            "type": "conversation.item.create",
            "item": {
                "type": "message",
                "role": "user",
                "content": [{"type": "input_text", "text": text}]
            }
        }
        await self.ws.send(json.dumps(message))
        
        # Also request response
        await self.request_response()

    async def _receive_loop(self):
        """Listen for incoming messages from server."""
        try:
            async for message in self.ws:
                if isinstance(message, bytes):
                    # Binary audio data (PCM output)
                    logger.debug(f"Received audio: {len(message)} bytes")
                    if self._on_audio_callback:
                        self._on_audio_callback(message)
                else:
                    # JSON text message
                    try:
                        data = json.loads(message)
                        msg_type = data.get("type", "unknown")
                        
                        # Log ALL messages for debugging
                        logger.info(f"📥 [{msg_type}] {message[:300]}")
                        
                        # Handle audio responses
                        if msg_type == "response.audio.delta":
                            # Extract and forward audio
                            audio_b64 = data.get("delta", "")
                            if audio_b64 and self._on_audio_callback:
                                audio_bytes = base64.b64decode(audio_b64)
                                self._on_audio_callback(audio_bytes)
                        elif msg_type == "response.audio.done":
                            logger.info("📥 Model finished speaking")
                        elif msg_type == "error":
                            logger.error(f"🚨 Server error: {data}")
                        
                        if self._on_message_callback:
                            self._on_message_callback(data)
                            
                    except json.JSONDecodeError:
                        logger.warning(f"Non-JSON message: {message[:100]}")
                        
        except websockets.exceptions.ConnectionClosed as e:
            logger.warning(f"WebSocket closed: code={e.code}, reason={e.reason}")
            self._is_connected = False
        except Exception as e:
            logger.error(f"Receive loop error: {e}")
