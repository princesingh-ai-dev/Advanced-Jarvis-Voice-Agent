"""
Text-to-Speech module using Edge-TTS
Natural-sounding voices, completely free, async for speed
"""
import asyncio
import tempfile
import os
import sys
from typing import Optional

# Try to use sounddevice for playback, fallback to playsound
try:
    import sounddevice as sd
    from scipy.io import wavfile
    USE_SOUNDDEVICE = True
except ImportError:
    USE_SOUNDDEVICE = False


class TextToSpeech:
    """Text-to-Speech using Microsoft Edge TTS (free, natural voices)."""
    
    # Available Indian English voices
    VOICES = {
        "neerja": "en-IN-NeerjaNeural",      # Female, Indian
        "prabhat": "en-IN-PrabhatNeural",    # Male, Indian
        "jenny": "en-US-JennyNeural",        # Female, US
        "guy": "en-US-GuyNeural",            # Male, US
        "aria": "en-US-AriaNeural",          # Female, US (expressive)
    }
    
    def __init__(
        self,
        voice: str = "en-IN-PrabhatNeural",
        rate: str = "+10%",
        volume: str = "+0%",
    ):
        """
        Initialize the TTS engine.
        
        Args:
            voice: Voice identifier (full name or short name)
            rate: Speech rate adjustment (e.g., "+10%", "-5%")
            volume: Volume adjustment
        """
        # Allow short names
        if voice.lower() in self.VOICES:
            voice = self.VOICES[voice.lower()]
        
        self.voice = voice
        self.rate = rate
        self.volume = volume
        self._loop = None
        
    def _get_loop(self):
        """Get or create event loop."""
        try:
            self._loop = asyncio.get_event_loop()
        except RuntimeError:
            self._loop = asyncio.new_event_loop()
            asyncio.set_event_loop(self._loop)
        return self._loop
    
    async def _synthesize(self, text: str) -> Optional[str]:
        """
        Synthesize speech and save to temporary file.
        
        Args:
            text: Text to convert to speech
            
        Returns:
            Path to temporary audio file
        """
        try:
            import edge_tts
            
            communicate = edge_tts.Communicate(
                text,
                self.voice,
                rate=self.rate,
                volume=self.volume
            )
            
            # Create temp file
            temp_file = tempfile.NamedTemporaryFile(
                suffix=".mp3",
                delete=False
            )
            temp_path = temp_file.name
            temp_file.close()
            
            await communicate.save(temp_path)
            return temp_path
            
        except Exception as e:
            print(f"[ERROR] TTS synthesis error: {e}")
            return None
    
    def _play_audio(self, audio_path: str):
        """Play audio file using available method."""
        try:
            if sys.platform == "win32":
                # Use Windows Media Player COM object for MP3
                import subprocess
                # Use powershell to play audio
                subprocess.run(
                    [
                        "powershell",
                        "-Command",
                        f'(New-Object Media.SoundPlayer "{audio_path}").PlaySync()'
                    ],
                    capture_output=True,
                    timeout=30
                )
            else:
                # Try playsound as fallback
                from playsound import playsound
                playsound(audio_path)
        except subprocess.TimeoutExpired:
            pass
        except Exception:
            # Fallback: try pygame
            try:
                import pygame
                pygame.mixer.init()
                pygame.mixer.music.load(audio_path)
                pygame.mixer.music.play()
                while pygame.mixer.music.get_busy():
                    pygame.time.Clock().tick(10)
            except Exception as e:
                print(f"[ERROR] Audio playback error: {e}")
    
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
        
        print(f"[SPEAK] Speaking: {text[:50]}..." if len(text) > 50 else f"[SPEAK] Speaking: {text}")
        
        temp_path = None
        try:
            # Synthesize speech
            loop = self._get_loop()
            temp_path = loop.run_until_complete(self._synthesize(text))
            
            if not temp_path or not os.path.exists(temp_path):
                print("[ERROR] Failed to generate speech")
                return False
            
            # Play audio
            self._play_audio_pygame(temp_path)
            return True
            
        except Exception as e:
            print(f"[ERROR] TTS error: {e}")
            return False
        finally:
            # Cleanup
            if temp_path and os.path.exists(temp_path):
                try:
                    os.unlink(temp_path)
                except:
                    pass
    
    def _play_audio_pygame(self, audio_path: str):
        """Play audio using pygame (most reliable for MP3)."""
        try:
            import pygame
            
            if not pygame.mixer.get_init():
                pygame.mixer.init()
            
            pygame.mixer.music.load(audio_path)
            pygame.mixer.music.play()
            
            # Wait for playback to finish
            while pygame.mixer.music.get_busy():
                pygame.time.wait(100)
                
        except ImportError:
            # Fallback to system player
            self._play_audio(audio_path)
        except Exception as e:
            print(f"[ERROR] Pygame playback error: {e}")
            self._play_audio(audio_path)
    
    @classmethod
    def list_voices(cls):
        """List available voices."""
        print("\n[*] Available Voices:")
        for short_name, full_name in cls.VOICES.items():
            print(f"  - {short_name}: {full_name}")


# Quick test
if __name__ == "__main__":
    tts = TextToSpeech(voice="neerja")
    TextToSpeech.list_voices()
    tts.speak("Hello! Sir. How can I help you today?")
