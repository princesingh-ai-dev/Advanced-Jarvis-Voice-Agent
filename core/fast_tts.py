"""
Ultra-Fast Text-to-Speech Module
Priority: Kokoro (fastest, ~0.1s) -> Piper (fast, ~0.3s) -> Edge-TTS (fallback, ~2.5s)
"""
import os
import sys
import wave
import tempfile
import time
from typing import Optional
import numpy as np

# Get the project root directory
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODELS_DIR = os.path.join(PROJECT_ROOT, "models", "piper_models")


class KokoroTTS:
    """Ultra-fast Text-to-Speech using Kokoro-82M (~0.1s synthesis)."""
    
    # Available voices:
    # American Male: am_adam (default), am_michael, am_echo, am_eric, am_fenrir, am_liam, am_onyx
    # American Female: af_heart, af_bella, af_nicole, af_sarah, af_sky
    # British Male: bm_george, bm_lewis, bm_daniel
    # British Female: bf_emma, bf_isabella
    
    def __init__(self, voice: str = "am_adam"):
        """
        Initialize Kokoro TTS.
        
        Args:
            voice: Voice ID to use (am_adam for Jarvis-like male voice)
        """
        self.voice_id = voice
        self.pipeline = None
        self._initialized = False
        self.sample_rate = 24000  # Kokoro uses 24kHz
        
        self._load_model()
    
    def _load_model(self):
        """Load the Kokoro model."""
        try:
            from kokoro import KPipeline
            import torch
            
            print(f"[*] Loading Kokoro TTS (voice: {self.voice_id})...")
            start = time.time()
            
            # Check if CUDA is available
            device = "cuda" if torch.cuda.is_available() else "cpu"
            
            # Initialize Kokoro pipeline with American English
            # Pass repo_id explicitly to suppress warning
            self.pipeline = KPipeline(lang_code="a", repo_id="hexgrad/Kokoro-82M")
            
            # Move model to GPU if available
            if device == "cuda" and hasattr(self.pipeline, 'model'):
                self.pipeline.model = self.pipeline.model.to(device)
                print(f"[OK] Kokoro TTS loaded on GPU in {time.time()-start:.2f}s")
            else:
                print(f"[OK] Kokoro TTS loaded on {device.upper()} in {time.time()-start:.2f}s")
            
            self._initialized = True
            
        except ImportError:
            print("[WARN] Kokoro not installed. Install with: pip install kokoro>=0.9.4")
        except Exception as e:
            print(f"[WARN] Kokoro TTS unavailable: {e}")
    
    def synthesize(self, text: str) -> Optional[str]:
        """
        Synthesize speech and return path to audio file.
        
        Args:
            text: Text to convert to speech
            
        Returns:
            Path to temporary WAV file or None if failed
        """
        if not self._initialized or not self.pipeline:
            return None
        
        try:
            # Create temp file
            temp_file = tempfile.NamedTemporaryFile(
                suffix=".wav",
                delete=False
            )
            temp_path = temp_file.name
            temp_file.close()
            
            # Generate audio using Kokoro pipeline
            audio_segments = []
            for _, _, audio in self.pipeline(text, voice=self.voice_id):
                audio_segments.append(audio)
            
            # Combine all segments
            if audio_segments:
                full_audio = np.concatenate(audio_segments)
                
                # Convert to int16 for WAV
                audio_int16 = (full_audio * 32767).astype(np.int16)
                
                # Write WAV file
                import soundfile as sf
                sf.write(temp_path, audio_int16, self.sample_rate)
                
                return temp_path
            
            return None
            
        except Exception as e:
            print(f"[ERROR] Kokoro synthesis error: {e}")
            return None
    
    def speak(self, text: str) -> bool:
        """
        Convert text to speech and play it.
        
        Args:
            text: Text to speak
            
        Returns:
            True if successful, False otherwise
        """
        if not text or not text.strip():
            return False
        
        print(f"[SPEAK] {text[:60]}..." if len(text) > 60 else f"[SPEAK] {text}")
        
        start_time = time.time()
        temp_path = None
        
        try:
            # Synthesize speech
            temp_path = self.synthesize(text)
            
            if not temp_path or not os.path.exists(temp_path):
                return False
            
            synthesis_time = time.time() - start_time
            print(f"[TTS] Kokoro synthesized in {synthesis_time:.3f}s")
            
            # Play audio
            self._play_audio(temp_path)
            return True
            
        except Exception as e:
            print(f"[ERROR] Kokoro TTS error: {e}")
            return False
        finally:
            # Cleanup
            if temp_path and os.path.exists(temp_path):
                try:
                    os.unlink(temp_path)
                except:
                    pass
    
    def _play_audio(self, audio_path: str):
        """Play audio using pygame."""
        try:
            import pygame
            
            if not pygame.mixer.get_init():
                pygame.mixer.init()
            
            pygame.mixer.music.load(audio_path)
            pygame.mixer.music.play()
            
            # Wait for playback to finish
            while pygame.mixer.music.get_busy():
                pygame.time.wait(50)
                
        except ImportError:
            # Fallback to sounddevice
            try:
                import sounddevice as sd
                import soundfile as sf
                
                data, samplerate = sf.read(audio_path)
                sd.play(data, samplerate)
                sd.wait()
            except Exception as e:
                print(f"[ERROR] Playback error: {e}")
        except Exception as e:
            print(f"[ERROR] Pygame playback error: {e}")


class FastTTS:
    """Fast Text-to-Speech using Piper (local, offline, ~0.3s)."""
    
    def __init__(self, model_name: str = "en_US-lessac-medium"):
        """
        Initialize Fast TTS with Piper.
        
        Args:
            model_name: Name of the Piper model to use
        """
        self.model_name = model_name
        self.model_path = os.path.join(MODELS_DIR, f"{model_name}.onnx")
        self.config_path = os.path.join(MODELS_DIR, f"{model_name}.onnx.json")
        self.voice = None
        self._initialized = False
        
        self._load_model()
    
    def _load_model(self):
        """Load the Piper voice model."""
        try:
            from piper import PiperVoice
            
            if not os.path.exists(self.model_path):
                print(f"[ERROR] Piper model not found: {self.model_path}")
                return
            
            if not os.path.exists(self.config_path):
                print(f"[ERROR] Piper config not found: {self.config_path}")
                return
            
            print(f"[*] Loading Piper TTS model: {self.model_name}...")
            start = time.time()
            
            self.voice = PiperVoice.load(self.model_path, config_path=self.config_path)
            self._initialized = True
            
            print(f"[OK] Piper TTS loaded in {time.time()-start:.2f}s")
            
        except ImportError:
            print("[WARN] Piper TTS not installed.")
        except Exception as e:
            print(f"[WARN] Piper TTS unavailable: {e}")
    
    def synthesize(self, text: str) -> Optional[str]:
        """Synthesize speech and return path to audio file."""
        if not self._initialized or not self.voice:
            return None
        
        try:
            temp_file = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
            temp_path = temp_file.name
            temp_file.close()
            
            # Synthesize and collect all audio chunks
            audio_chunks = []
            for chunk in self.voice.synthesize(text):
                audio_chunks.append(chunk.audio_int16_bytes)
            
            # Combine all chunks
            all_audio = b"".join(audio_chunks)
            
            # Get sample rate from config
            sample_rate = self.voice.config.sample_rate
            
            # Write WAV file with proper header
            with wave.open(temp_path, "wb") as wav_file:
                wav_file.setnchannels(1)
                wav_file.setsampwidth(2)
                wav_file.setframerate(sample_rate)
                wav_file.writeframes(all_audio)
            
            return temp_path
            
        except Exception as e:
            print(f"[ERROR] Piper synthesis error: {e}")
            return None
    
    def speak(self, text: str) -> bool:
        """Convert text to speech and play it."""
        if not text or not text.strip():
            return False
        
        print(f"[SPEAK] {text[:60]}..." if len(text) > 60 else f"[SPEAK] {text}")
        
        start_time = time.time()
        temp_path = None
        
        try:
            temp_path = self.synthesize(text)
            
            if not temp_path or not os.path.exists(temp_path):
                return False
            
            synthesis_time = time.time() - start_time
            print(f"[TTS] Piper synthesized in {synthesis_time:.3f}s")
            
            self._play_audio(temp_path)
            return True
            
        except Exception as e:
            print(f"[ERROR] Piper TTS error: {e}")
            return False
        finally:
            if temp_path and os.path.exists(temp_path):
                try:
                    os.unlink(temp_path)
                except:
                    pass
    
    def _play_audio(self, audio_path: str):
        """Play audio using pygame."""
        try:
            import pygame
            
            if not pygame.mixer.get_init():
                pygame.mixer.init()
            
            pygame.mixer.music.load(audio_path)
            pygame.mixer.music.play()
            
            while pygame.mixer.music.get_busy():
                pygame.time.wait(50)
                
        except ImportError:
            try:
                import sounddevice as sd
                from scipy.io import wavfile
                
                sample_rate, audio_data = wavfile.read(audio_path)
                sd.play(audio_data, sample_rate)
                sd.wait()
            except Exception as e:
                print(f"[ERROR] Playback error: {e}")
        except Exception as e:
            print(f"[ERROR] Pygame playback error: {e}")


class HybridTTS:
    """
    Hybrid TTS that tries engines in order of speed:
    1. Kokoro (fastest, ~0.1s) - Requires Python <3.13
    2. Piper (fast, ~0.3s) - Works with any Python
    3. Edge-TTS (fallback, ~2.5s) - Requires internet
    """
    
    def __init__(self):
        self.kokoro_tts = None
        self.piper_tts = None
        self.edge_tts = None
        self.active_engine = None
        
        # Get voice from config if available
        try:
            import config
            kokoro_voice = getattr(config, 'KOKORO_VOICE', 'am_adam')
        except ImportError:
            kokoro_voice = 'am_adam'
        
        # Try Kokoro first (fastest)
        try:
            self.kokoro_tts = KokoroTTS(voice=kokoro_voice)
            if self.kokoro_tts._initialized:
                self.active_engine = "kokoro"
                print("[OK] Using Kokoro TTS - Ultra-fast synthesis!")
                return
        except Exception as e:
            print(f"[INFO] Kokoro not available: {e}")
        
        # Try Piper second (fast offline)
        try:
            self.piper_tts = FastTTS()
            if self.piper_tts._initialized:
                self.active_engine = "piper"
                print("[OK] Using Piper TTS - Fast local synthesis (~0.3s)")
                return
        except Exception as e:
            print(f"[INFO] Piper not available: {e}")
        
        # Fall back to Edge-TTS (slow but reliable)
        try:
            from core.text_to_speech import TextToSpeech
            self.edge_tts = TextToSpeech()
            self.active_engine = "edge"
            print("[OK] Using Edge TTS (fallback, requires internet)")
        except Exception as e:
            print(f"[ERROR] No TTS engine available: {e}")
    
    def speak(self, text: str) -> bool:
        """Speak text using the best available TTS engine."""
        if self.active_engine == "kokoro" and self.kokoro_tts:
            return self.kokoro_tts.speak(text)
        elif self.active_engine == "piper" and self.piper_tts:
            return self.piper_tts.speak(text)
        elif self.active_engine == "edge" and self.edge_tts:
            return self.edge_tts.speak(text)
        else:
            print(f"[NO TTS] Would say: {text}")
            return False


# Quick test
if __name__ == "__main__":
    print("=" * 50)
    print("Testing Ultra-Fast TTS")
    print("=" * 50)
    
    # Test Kokoro
    print("\n[1] Testing Kokoro TTS...")
    print("-" * 40)
    kokoro = KokoroTTS()
    if kokoro._initialized:
        start = time.time()
        kokoro.speak("Hello! I am Jarvis, your ultra-fast voice assistant.")
        print(f"Total time: {time.time()-start:.2f}s")
    
    # Test Piper
    print("\n[2] Testing Piper TTS...")
    print("-" * 40)
    piper = FastTTS()
    if piper._initialized:
        start = time.time()
        piper.speak("Hello! I am Jarvis, your fast voice assistant.")
        print(f"Total time: {time.time()-start:.2f}s")
    
    # Test Hybrid
    print("\n[3] Testing Hybrid TTS...")
    print("-" * 40)
    hybrid = HybridTTS()
    start = time.time()
    hybrid.speak("This is the hybrid TTS using the fastest available engine.")
    print(f"Total time: {time.time()-start:.2f}s")
