"""
Wake Word Detection Module
Listens for "Jarvis" wake word using energy-based detection and pattern matching
"""
import numpy as np
import sounddevice as sd
import threading
import time
from typing import Callable, Optional
from collections import deque


class WakeWordDetector:
    """
    Wake word detector that listens for 'Jarvis' activation phrase.
    Uses energy-based voice activity detection combined with the Whisper
    model for accurate keyword spotting.
    """
    
    def __init__(
        self,
        wake_word: str = "jarvis",
        sample_rate: int = 16000,
        energy_threshold: float = 0.01,
        detection_callback: Optional[Callable] = None,
        whisper_model = None
    ):
        """
        Initialize the wake word detector.
        
        Args:
            wake_word: The activation phrase to listen for
            sample_rate: Audio sample rate
            energy_threshold: Minimum energy level to trigger detection
            detection_callback: Function to call when wake word is detected
            whisper_model: Optional pre-loaded Whisper model for transcription
        """
        self.wake_word = wake_word.lower()
        self.sample_rate = sample_rate
        self.energy_threshold = energy_threshold
        self.detection_callback = detection_callback
        self.whisper_model = whisper_model
        
        self.running = False
        self.listening_thread = None
        self.audio_buffer = deque(maxlen=int(sample_rate * 2))  # 2 seconds buffer
        
        # Detection state
        self.last_detection_time = 0
        self.cooldown_seconds = 2.0  # Prevent rapid re-triggers
        
        # Wake word variations for fuzzy matching
        self.wake_word_variants = [
            "jarvis", "jarves", "jarvi", "jarvice", "jarvus",
            "hey jarvis", "okay jarvis", "hi jarvis"
        ]
    
    def _check_wake_word(self, text: str) -> bool:
        """Check if the transcribed text contains the wake word."""
        text_lower = text.lower().strip()
        
        for variant in self.wake_word_variants:
            if variant in text_lower:
                return True
        
        return False
    
    def _transcribe_buffer(self, audio_data: np.ndarray) -> str:
        """Transcribe audio buffer using Whisper."""
        if self.whisper_model is None:
            return ""
        
        try:
            import tempfile
            from scipy.io import wavfile
            
            # Save to temp file
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
                temp_path = f.name
                audio_int16 = (audio_data * 32767).astype(np.int16)
                wavfile.write(temp_path, self.sample_rate, audio_int16)
            
            # Transcribe
            segments, _ = self.whisper_model.transcribe(
                temp_path,
                language="en",
                vad_filter=True
            )
            
            text = " ".join(segment.text for segment in segments)
            
            # Cleanup
            import os
            os.unlink(temp_path)
            
            return text.strip()
            
        except Exception as e:
            print(f"[ERROR] Wake word transcription error: {e}")
            return ""
    
    def _audio_callback(self, indata, frames, time_info, status):
        """Process incoming audio for wake word detection."""
        if status:
            pass  # Ignore status messages
        
        audio_chunk = indata[:, 0].copy()
        self.audio_buffer.extend(audio_chunk)
        
        # Calculate energy
        rms = np.sqrt(np.mean(audio_chunk ** 2))
        
        # Check if speech is detected
        if rms > self.energy_threshold:
            current_time = time.time()
            
            # Check cooldown
            if current_time - self.last_detection_time > self.cooldown_seconds:
                # Get buffered audio
                if len(self.audio_buffer) > self.sample_rate * 0.5:  # At least 0.5s
                    audio_data = np.array(list(self.audio_buffer))
                    
                    # Transcribe in background
                    threading.Thread(
                        target=self._process_detection,
                        args=(audio_data.copy(),),
                        daemon=True
                    ).start()
    
    def _process_detection(self, audio_data: np.ndarray):
        """Process audio for wake word detection."""
        text = self._transcribe_buffer(audio_data)
        
        if text and self._check_wake_word(text):
            self.last_detection_time = time.time()
            print(f"[WAKE] Wake word detected: '{text}'")
            
            if self.detection_callback:
                self.detection_callback()
    
    def start(self):
        """Start listening for wake word."""
        if self.running:
            return
        
        self.running = True
        print(f"[*] Listening for wake word: '{self.wake_word}'...")
        
        def listen_loop():
            try:
                with sd.InputStream(
                    samplerate=self.sample_rate,
                    channels=1,
                    dtype='float32',
                    blocksize=int(self.sample_rate * 0.1),
                    callback=self._audio_callback
                ):
                    while self.running:
                        sd.sleep(100)
            except Exception as e:
                print(f"[ERROR] Wake word listener error: {e}")
        
        self.listening_thread = threading.Thread(target=listen_loop, daemon=True)
        self.listening_thread.start()
    
    def stop(self):
        """Stop listening for wake word."""
        self.running = False
        if self.listening_thread:
            self.listening_thread.join(timeout=1.0)
        print("[*] Wake word listener stopped.")
    
    def set_callback(self, callback: Callable):
        """Set the detection callback function."""
        self.detection_callback = callback


class SimpleWakeWordDetector:
    """
    Simplified wake word detector using only energy detection.
    For use when Whisper model is not available or for faster response.
    """
    
    def __init__(
        self,
        energy_threshold: float = 0.02,
        sample_rate: int = 16000,
        on_voice_detected: Optional[Callable] = None
    ):
        self.energy_threshold = energy_threshold
        self.sample_rate = sample_rate
        self.on_voice_detected = on_voice_detected
        self.running = False
        self.thread = None
        
        # State tracking
        self.energy_history = deque(maxlen=10)
        self.silence_count = 0
        self.voice_detected = False
    
    def _audio_callback(self, indata, frames, time_info, status):
        """Process audio for voice activity."""
        audio_chunk = indata[:, 0]
        rms = np.sqrt(np.mean(audio_chunk ** 2))
        self.energy_history.append(rms)
        
        # Adaptive threshold based on recent energy levels
        if len(self.energy_history) >= 5:
            avg_energy = np.mean(list(self.energy_history)[-5:])
            
            if rms > max(self.energy_threshold, avg_energy * 1.5):
                if not self.voice_detected:
                    self.voice_detected = True
                    self.silence_count = 0
                    if self.on_voice_detected:
                        threading.Thread(
                            target=self.on_voice_detected,
                            daemon=True
                        ).start()
            else:
                self.silence_count += 1
                if self.silence_count > 10:  # ~1 second of silence
                    self.voice_detected = False
    
    def start(self):
        """Start listening."""
        if self.running:
            return
        
        self.running = True
        
        def listen():
            try:
                with sd.InputStream(
                    samplerate=self.sample_rate,
                    channels=1,
                    dtype='float32',
                    blocksize=int(self.sample_rate * 0.1),
                    callback=self._audio_callback
                ):
                    while self.running:
                        sd.sleep(100)
            except Exception as e:
                print(f"[ERROR] Voice detector error: {e}")
        
        self.thread = threading.Thread(target=listen, daemon=True)
        self.thread.start()
    
    def stop(self):
        """Stop listening."""
        self.running = False
        if self.thread:
            self.thread.join(timeout=1.0)


# Quick test
if __name__ == "__main__":
    def on_wake():
        print("Wake word detected! Ready for command...")
    
    detector = SimpleWakeWordDetector(on_voice_detected=on_wake)
    detector.start()
    
    print("Listening... Press Ctrl+C to stop")
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        detector.stop()
        print("Stopped.")
