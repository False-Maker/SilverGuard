import sounddevice as sd
import queue
import logging
import threading
import numpy as np

logger = logging.getLogger(__name__)

class AudioPlayer:
    """
    Streaming audio player using sounddevice.
    Supports real-time PCM chunk queuing and immediate interruption.
    """
    
    def __init__(self, sample_rate: int = 24000, channels: int = 1, dtype='int16'):
        self.sample_rate = sample_rate
        self.channels = channels
        self.dtype = dtype
        self._queue = queue.Queue()
        self._stream = None
        self._is_playing = False
        self._stop_event = threading.Event()
        
    def start(self):
        """Start the output stream."""
        if self._stream:
            return
            
        logger.info(f"Starting AudioPlayer (SR={self.sample_rate}, Ch={self.channels})")
        self._stop_event.clear()
        
        # Define callback for sounddevice
        def callback(outdata, frames, time, status):
            if status:
                logger.warning(f"Audio Output Status: {status}")
            
            if self._stop_event.is_set():
                # Fill with silence if stopped
                outdata.fill(0)
                return

            try:
                # Get chunk from queue
                # We need exactly 'frames' number of samples
                # This is a simplified block-based approach. 
                # For smoother streaming, we might need a persistent buffer.
                # Here we fetch chunks. If chunk size != frames, we might need handling.
                # Simplified: assumes queue delivers bytes that we can just write.
                # Actually, sounddevice callback asks for specific number of frames.
                # Writing logic is complex in callback. 
                # Better approach for simple streaming: use blocking stream in a thread or RawOutputStream.
                pass
            except queue.Empty:
                outdata.fill(0)

        # Utilizing RawOutputStream with a separate thread to feed it might be easier 
        # than callback for variable chunk sizes from network.
        # Let's use written approach: Queue -> Worker Thread -> Stream.write
        
        self._stream = sd.RawOutputStream(
            samplerate=self.sample_rate,
            channels=self.channels,
            dtype=self.dtype,
            blocksize=1024
        )
        self._stream.start()
        self._is_playing = True
        
        # Start worker thread
        self._worker_thread = threading.Thread(target=self._play_loop, daemon=True)
        self._worker_thread.start()

    def _play_loop(self):
        """Worker loop to feed data to stream."""
        while self._is_playing and not self._stop_event.is_set():
            try:
                data = self._queue.get(timeout=0.1)
                if data:
                    self._stream.write(data)
            except queue.Empty:
                continue
            except Exception as e:
                logger.error(f"Playback error: {e}")
                
    def play_chunk(self, chunk: bytes):
        """Queue a PCM chunk for playback."""
        if self._is_playing:
            self._queue.put(chunk)

    def stop(self):
        """Stop playback and clear queue."""
        self._stop_event.set()
        self._is_playing = False
        
        # Clear queue
        with self._queue.mutex:
            self._queue.queue.clear()
            
        if self._stream:
            try:
                self._stream.stop()
                self._stream.close()
            except Exception:
                pass
            self._stream = None
        
        logger.info("AudioPlayer stopped and buffer cleared.")
    
    def interrupt(self):
        """
        Immediate interruption with full stream re-initialization.
        This prevents "Unanticipated host error" and audio leakage from cancelled responses.
        """
        logger.info("Interrupting playback - full stream reset!")
        
        # 1. Clear queue immediately
        with self._queue.mutex:
            self._queue.queue.clear()
        
        # 2. Fully close the stream (not just abort)
        if self._stream:
            try:
                self._stream.stop()
                self._stream.close()
            except Exception as e:
                logger.warning(f"Error closing stream: {e}")
            finally:
                self._stream = None

        # 3. Re-initialize stream and worker
        self._stop_event.clear()
        try:
            self._stream = sd.RawOutputStream(
                samplerate=self.sample_rate,
                channels=self.channels,
                dtype=self.dtype,
                blocksize=1024
            )
            self._stream.start()
            
            # Restart worker if it died (optional, but safe)
            if not self._worker_thread.is_alive():
                self._worker_thread = threading.Thread(target=self._play_loop, daemon=True)
                self._worker_thread.start()
                
            logger.info("Audio stream restarted successfully.")
        except Exception as e:
            logger.error(f"Failed to restart audio stream: {e}")


