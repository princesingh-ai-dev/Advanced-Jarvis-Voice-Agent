"""
Enhanced Text-to-Speech module with Speak-to-Interrupt capability
Allows users to interrupt the assistant while it's speaking
"""
import asyncio
import tempfile
import os
import sys
import threading
import time
import numpy as np
from typing import Optional, Callable

try:
    import sounddevice as sd
    SOUNDDEVICE_AVAILABLE = True
except ImportError:
    SOUNDDEVICE_AVAILABLE = False


class InterruptibleTTS:
    """
    Text-to-Speech with speak-to-interrupt capability.
    Monitors microphone while speaking and stops if user starts talking.
    """
    
    # Extended voice options
    VOICES = {
        # Indian English
        "neerja": "en-IN-NeerjaNeural",      # Female, Indian
        "prabhat": "en-IN-PrabhatNeural",    # Male, Indian
        # US English
        "jenny": "en-US-JennyNeural",        # Female, US
        "guy": "en-US-GuyNeural",            # Male, US
        "aria": "en-US-AriaNeural",          # Female, US (expressive)
        "davis": "en-US-DavisNeural",        # Male, US
        "jane": "en-US-JaneNeural",          # Female, US
        # UK English
        "sonia": "en-GB-SoniaNeural",        # Female, UK
        "ryan": "en-GB-RyanNeural",          # Male, UK
        # Australian English
        "natasha": "en-AU-NatashaNeural",    # Female, AU
        "william": "en-AU-WilliamNeural",    # Male, AU
    }
    
    def __init__(
        self,
        voice: str = "en-IN-NeerjaNeural",
        rate: str = "+10%",
        volume: str = "+0%",
        interrupt_threshold: float = 0.03,
        on_interrupted: Optional[Callable] = None,
        on_speech_start: Optional[Callable] = None,
        on_speech_end: Optional[Callable] = None
    ):
        """
        Initialize the interruptible TTS engine.
        
        Args:
            voice: Voice identifier
            rate: Speech rate adjustment
            volume: Volume adjustment
            interrupt_threshold: Audio level to trigger interrupt
            on_interrupted: Callback when user interrupts
            on_speech_start: Callback when speech starts
            on_speech_end: Callback when speech ends
        """
        # Resolve short names
        if voice.lower() in self.VOICES:
            voice = self.VOICES[voice.lower()]
        
        self.voice = voice
        self.rate = rate
        self.volume = volume
        self.interrupt_threshold = interrupt_threshold
        self.on_interrupted = on_interrupted
        self.on_speech_start = on_speech_start
        self.on_speech_start = on_speech_start
        self.on_speech_end = on_speech_end
        
        # Callback for audio levels (for visualizer)
        self.on_audio_level: Optional[Callable[[float], None]] = None
        
        self._loop = None
        self._is_speaking = False
        self._interrupted = False
        self._interrupt_monitor_thread = None
        
        # Pygame for audio playback
        self._pygame_initialized = False
    
    def _init_pygame(self):
        """Initialize pygame mixer."""
        if not self._pygame_initialized:
            try:
                import pygame
                pygame.mixer.init()
                self._pygame_initialized = True
            except Exception as e:
                print(f"[ERROR] Pygame init error: {e}")
    
    def _get_loop(self):
        """Get or create event loop."""
        try:
            self._loop = asyncio.get_event_loop()
        except RuntimeError:
            self._loop = asyncio.new_event_loop()
            asyncio.set_event_loop(self._loop)
        return self._loop
    
    async def _synthesize(self, text: str) -> Optional[str]:
        """Synthesize speech and save to file."""
        try:
            import edge_tts
            
            communicate = edge_tts.Communicate(
                text,
                self.voice,
                rate=self.rate,
                volume=self.volume
            )
            
            temp_file = tempfile.NamedTemporaryFile(suffix=".mp3", delete=False)
            temp_path = temp_file.name
            temp_file.close()
            
            await communicate.save(temp_path)
            return temp_path
            
        except Exception as e:
            print(f"[ERROR] TTS synthesis error: {e}")
            return None
    
    def _monitor_for_interrupt(self, sample_rate: int = 16000):
        """
        Monitor microphone for user speech to interrupt.
        Uses adaptive threshold and requires sustained loud audio to trigger.
        """
        if not SOUNDDEVICE_AVAILABLE:
            return
        
        # Shorter wait before monitoring for faster interrupt response
        time.sleep(0.5)
        
        if not self._is_speaking:
            return
        
        # Adaptive noise estimation
        noise_samples = []
        noise_floor = 0.012  # Optimized: better baseline estimate (lowered for better sensitivity)
        consecutive_loud = 0
        required_loud = 3  # Optimized: ~150ms detection
        
        # Use configured threshold or fallback to optimized default
        base_threshold = self.interrupt_threshold if self.interrupt_threshold > 0 else 0.05
        
        def audio_callback(indata, frames, time_info, status):
            nonlocal consecutive_loud, noise_floor, noise_samples
            
            if not self._is_speaking or self._interrupted:
                return
            
            rms = np.sqrt(np.mean(indata ** 2))
            
            # Update noise floor estimate with quiet samples
            if rms < base_threshold * 0.4:
                noise_samples.append(rms)
                if len(noise_samples) > 15:
                    noise_samples.pop(0)
                if len(noise_samples) >= 3:
                    noise_floor = np.mean(noise_samples) * 1.3
            
            # Adaptive threshold: base threshold or 2.5x noise floor, whichever is higher
            adaptive_threshold = max(base_threshold, noise_floor * 2.5)
            
            # Check if this is actual speech (well above threshold)
            if rms > adaptive_threshold:
                consecutive_loud += 1
                if consecutive_loud >= required_loud:
                    self._interrupted = True
                    print(f"[*] User interrupted! (RMS: {rms:.4f}, Threshold: {adaptive_threshold:.4f})")
                    if self.on_interrupted:
                        self.on_interrupted()
            else:
                # Reset counter if below threshold (faster reset)
                consecutive_loud = 0
        
        try:
            with sd.InputStream(
                samplerate=sample_rate,
                channels=1,
                dtype='float32',
                blocksize=int(sample_rate * 0.05),  # 50ms blocks for faster response
                callback=audio_callback
            ):
                while self._is_speaking and not self._interrupted:
                    sd.sleep(50)  # Check more frequently
        except Exception as e:
            print(f"[ERROR] Interrupt monitor error: {e}")
    
    def speak(self, text: str, allow_interrupt: bool = True) -> bool:
        """
        Speak text with optional interrupt capability.
        
        Args:
            text: Text to speak
            allow_interrupt: Whether to allow user interruption
            
        Returns:
            True if completed, False if interrupted or error
        """
        if not text or not text.strip():
            return False
        
        display_text = f"{text[:50]}..." if len(text) > 50 else text
        print(f"[SPEAK] Speaking: {display_text}")
        
        self._interrupted = False
        self._is_speaking = True
        
        if self.on_speech_start:
            self.on_speech_start()
        
        temp_path = None
        try:
            # Synthesize speech
            loop = self._get_loop()
            temp_path = loop.run_until_complete(self._synthesize(text))
            
            if not temp_path or not os.path.exists(temp_path):
                print("[ERROR] Failed to generate speech")
                return False
            
            # Start interrupt monitor if enabled
            if allow_interrupt and SOUNDDEVICE_AVAILABLE:
                print("[*] Speak-to-interrupt enabled - You can interrupt me anytime!")
                self._interrupt_monitor_thread = threading.Thread(
                    target=self._monitor_for_interrupt,
                    daemon=True
                )
                self._interrupt_monitor_thread.start()
            elif allow_interrupt and not SOUNDDEVICE_AVAILABLE:
                print("[WARN] sounddevice not available - interrupt feature disabled")
            
            # Play audio
            self._play_audio_interruptible(temp_path)
            
            return not self._interrupted
            
        except Exception as e:
            print(f"[ERROR] TTS error: {e}")
            return False
        finally:
            self._is_speaking = False
            
            if self.on_speech_end:
                self.on_speech_end()
            
            # Cleanup
            if temp_path and os.path.exists(temp_path):
                try:
                    time.sleep(0.1)  # Brief delay for file release
                    os.unlink(temp_path)
                except:
                    pass
    
    def _play_audio_interruptible(self, audio_path: str):
        """Play audio with interrupt checking."""
        try:
            import pygame
            
            self._init_pygame()
            
            pygame.mixer.music.load(audio_path)
            pygame.mixer.music.play()
            
            # Monitor playback with interrupt checking and visualizer updates
            import random
            while pygame.mixer.music.get_busy():
                if self._interrupted:
                    pygame.mixer.music.stop()
                    break
                
                # Update visualizer with simulated levels (since we can't get real-time levels easily from pygame)
                if self.on_audio_level:
                    # Generate a Perlin-like noise or random fluctuation
                    # Base level 0.4, plus random variation
                    level = 0.3 + random.random() * 0.4
                    self.on_audio_level(level)
                
                pygame.time.wait(50)
                
        except ImportError:
            self._play_audio_fallback(audio_path)
        except Exception as e:
            print(f"[ERROR] Pygame playback error: {e}")
            self._play_audio_fallback(audio_path)
    
    def _play_audio_fallback(self, audio_path: str):
        """Fallback audio playback without interrupt support."""
        try:
            if sys.platform == "win32":
                import subprocess
                subprocess.run(
                    ["powershell", "-Command",
                     f'(New-Object Media.SoundPlayer "{audio_path}").PlaySync()'],
                    capture_output=True,
                    timeout=30
                )
        except Exception as e:
            print(f"[ERROR] Fallback playback error: {e}")
    
    def stop(self):
        """Force stop speaking."""
        self._interrupted = True
        self._is_speaking = False
        try:
            import pygame
            if pygame.mixer.get_init():
                pygame.mixer.music.stop()
        except:
            pass
    
    def set_voice(self, voice: str):
        """Change the voice."""
        if voice.lower() in self.VOICES:
            self.voice = self.VOICES[voice.lower()]
        else:
            self.voice = voice
        print(f"[*] Voice changed to: {self.voice}")
    
    def set_rate(self, rate: str):
        """Change speech rate."""
        self.rate = rate
    
    def set_volume(self, volume: str):
        """Change volume."""
        self.volume = volume
    
    @property
    def is_speaking(self) -> bool:
        """Check if currently speaking."""
        return self._is_speaking
    
    @classmethod
    def list_voices(cls):
        """List all available voices."""
        print("\n[*] Available Voices:")
        print("  Indian English:")
        print("    - neerja: Female (en-IN-NeerjaNeural)")
        print("    - prabhat: Male (en-IN-PrabhatNeural)")
        print("  US English:")
        print("    - jenny: Female (en-US-JennyNeural)")
        print("    - guy: Male (en-US-GuyNeural)")
        print("    - aria: Female Expressive (en-US-AriaNeural)")
        print("    - davis: Male (en-US-DavisNeural)")
        print("  UK English:")
        print("    - sonia: Female (en-GB-SoniaNeural)")
        print("    - ryan: Male (en-GB-RyanNeural)")
        print("  Australian English:")
        print("    - natasha: Female (en-AU-NatashaNeural)")
        print("    - william: Male (en-AU-WilliamNeural)")


# Alias for backward compatibility
TextToSpeech = InterruptibleTTS


# Quick test
if __name__ == "__main__":
    def on_interrupt():
        print("Speech was interrupted by user!")
    
    tts = InterruptibleTTS(
        voice="neerja",
        on_interrupted=on_interrupt
    )
    
    InterruptibleTTS.list_voices()
    
    print("\nTesting speak-to-interrupt (speak while I'm talking to interrupt)...")
    tts.speak("Hello! I am Jarvis, your personal voice assistant. I can help you with many tasks including opening applications, searching the web, and answering your questions.", allow_interrupt=True)
