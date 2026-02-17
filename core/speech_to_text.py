"""
Speech-to-Text module using Faster Whisper
Optimized for maximum accuracy with advanced audio preprocessing
"""
import numpy as np
import sounddevice as sd
from scipy.io import wavfile
from scipy import signal as scipy_signal
import tempfile
import os
import sys
from typing import Optional, Tuple
from collections import deque

# Suppress warnings
import warnings
warnings.filterwarnings("ignore")


class SpeechToText:
    """Real-time speech recognition using Faster Whisper with enhanced accuracy."""
    
    def __init__(
        self,
        model_size: str = "base",
        device: str = "cpu",
        compute_type: str = "int8",
        sample_rate: int = 16000,
        silence_threshold: float = 0.01,
        silence_duration: float = 1.5,
        max_duration: float = 15.0,
        min_speech_duration: float = 0.3,
    ):
        """
        Initialize the Speech-to-Text engine with enhanced accuracy settings.
        
        Args:
            model_size: Whisper model size (tiny, base, small, medium, large)
            device: Device to run on (cpu or cuda)
            compute_type: Compute type for faster inference
            sample_rate: Audio sample rate
            silence_threshold: Base amplitude threshold for silence detection
            silence_duration: Seconds of silence to stop recording
            max_duration: Maximum recording duration
            min_speech_duration: Minimum speech duration to process
        """
        self.sample_rate = sample_rate
        self.silence_threshold = silence_threshold
        self.silence_duration = silence_duration
        self.max_duration = max_duration
        self.min_speech_duration = min_speech_duration
        self.model = None
        self.model_size = model_size
        self.device = device
        self.compute_type = compute_type
        
        # Adaptive threshold settings
        self.noise_floor = 0.005
        self.noise_samples = deque(maxlen=50)  # Rolling window for noise estimation
        self.adaptive_multiplier = 2.5  # Threshold = noise_floor * multiplier
        
        # Callback for audio levels (for visualizer)
        self.on_audio_level: Optional[Callable[[float], None]] = None
        
    def load_model(self):
        """Load the Whisper model with robust fallback mechanism for GPU/CPU."""
        if self.model is None:
            print(f"[*] Loading Whisper {self.model_size} model on {self.device}...")
            try:
                from faster_whisper import WhisperModel
                
                # First attempt with configured settings
                try:
                    self.model = WhisperModel(
                        self.model_size,
                        device=self.device,
                        compute_type=self.compute_type
                    )
                except Exception as e:
                    error_msg = str(e).lower()
                    # Fix for missing DLLs on Windows with CUDA
                    if any(x in error_msg for x in ["dll", "cudnn", "ops64", "cublas", "library", "cuda", "symbol"]):
                        print(f"[WARN] CUDA/cuDNN Library Error: {e}")
                        print("[*] GPU libraries unavailable. Falling back to CPU mode...")
                        self.device = "cpu"
                        self.compute_type = "int8"
                        self.model = WhisperModel(
                            self.model_size,
                            device="cpu",
                            compute_type="int8"
                        )
                    # Fix for RTX 2050 sometimes failing with float16
                    elif "float16" in self.compute_type:
                        print(f"[WARN] float16 failed ({e}), trying int8_float16...")
                        try:
                            self.compute_type = "int8_float16"
                            self.model = WhisperModel(
                                self.model_size,
                                device=self.device,
                                compute_type="int8_float16"
                            )
                        except Exception as e2:
                            print(f"[WARN] GPU failed completely ({e2}). Fallback to CPU.")
                            self.device = "cpu"
                            self.compute_type = "int8"
                            self.model = WhisperModel(
                                self.model_size,
                                device="cpu",
                                compute_type="int8"
                            )
                    else:
                        # Any other error - try CPU fallback
                        print(f"[WARN] Model loading failed ({e}). Trying CPU fallback...")
                        self.device = "cpu"
                        self.compute_type = "int8"
                        self.model = WhisperModel(
                            self.model_size,
                            device="cpu",
                            compute_type="int8"
                        )

                print(f"[OK] Whisper model loaded successfully on {self.device} ({self.compute_type})!")
            except Exception as e:
                print(f"[ERROR] Critical error loading Whisper model: {e}")
                # Final fallback
                self.device = "cpu"
                self.compute_type = "int8"
                print(f"[*] Trying final CPU fallback...")
                try:
                    from faster_whisper import WhisperModel
                    self.model = WhisperModel(self.model_size, device="cpu", compute_type="int8")
                    print("[OK] CPU Fallback successful.")
                except Exception as final_e:
                    print(f"[FATAL] Could not load Whisper model even on CPU: {final_e}")
                    self.model = None
    
    def _high_pass_filter(self, audio: np.ndarray, cutoff: float = 80.0) -> np.ndarray:
        """
        Apply a high-pass filter to remove low-frequency noise.
        
        Args:
            audio: Input audio array
            cutoff: Cutoff frequency in Hz
            
        Returns:
            Filtered audio array
        """
        try:
            nyquist = self.sample_rate / 2
            normalized_cutoff = cutoff / nyquist
            if normalized_cutoff >= 1.0:
                return audio
            b, a = scipy_signal.butter(4, normalized_cutoff, btype='high')
            filtered = scipy_signal.filtfilt(b, a, audio)
            return filtered.astype(np.float32)
        except Exception:
            return audio
    
    def _normalize_audio(self, audio: np.ndarray) -> np.ndarray:
        """
        Normalize audio to maximize dynamic range.
        
        Args:
            audio: Input audio array
            
        Returns:
            Normalized audio array
        """
        max_val = np.max(np.abs(audio))
        if max_val > 0.001:
            # Normalize to 0.95 to avoid clipping
            audio = audio / max_val * 0.95
        return audio.astype(np.float32)
    
    def _reduce_noise(self, audio: np.ndarray) -> np.ndarray:
        """
        Simple noise reduction using spectral gating.
        
        Args:
            audio: Input audio array
            
        Returns:
            Noise-reduced audio array
        """
        try:
            # Use first 0.1 seconds as noise profile (or less if audio is short)
            noise_samples = min(int(self.sample_rate * 0.1), len(audio) // 4)
            if noise_samples < 100:
                return audio
            
            # Estimate noise floor from beginning
            noise_profile = audio[:noise_samples]
            noise_rms = np.sqrt(np.mean(noise_profile ** 2))
            
            # Apply soft spectral gating
            # Simple approach: reduce amplitude of quiet sections
            frame_length = int(self.sample_rate * 0.02)  # 20ms frames
            hop_length = frame_length // 2
            
            result = audio.copy()
            for i in range(0, len(audio) - frame_length, hop_length):
                frame = audio[i:i + frame_length]
                frame_rms = np.sqrt(np.mean(frame ** 2))
                
                # If frame is below noise threshold, reduce it
                if frame_rms < noise_rms * 1.5:
                    # Soft attenuation
                    attenuation = max(0.1, frame_rms / (noise_rms * 1.5))
                    result[i:i + frame_length] *= attenuation
            
            return result.astype(np.float32)
        except Exception:
            return audio
    
    def _preprocess_audio(self, audio: np.ndarray) -> np.ndarray:
        """
        Apply all preprocessing steps to maximize audio quality for transcription.
        
        Args:
            audio: Raw audio array
            
        Returns:
            Preprocessed audio array optimized for Whisper
        """
        # 1. Apply high-pass filter to remove low-frequency noise (room rumble, AC, etc.)
        audio = self._high_pass_filter(audio, cutoff=100.0)  # Higher cutoff for cleaner speech
        
        # 2. Apply noise reduction
        audio = self._reduce_noise(audio)
        
        # 3. Apply pre-emphasis filter to boost high frequencies (clearer consonants)
        audio = self._pre_emphasis(audio)
        
        # 4. Normalize audio to maximize dynamic range
        audio = self._normalize_audio(audio)
        
        # 5. Trim silence from ends for better transcription
        audio = self._trim_silence(audio)
        
        return audio
    
    def _pre_emphasis(self, audio: np.ndarray, coeff: float = 0.97) -> np.ndarray:
        """
        Apply pre-emphasis filter to boost high frequencies.
        This makes speech consonants clearer and improves transcription accuracy.
        """
        try:
            emphasized = np.append(audio[0], audio[1:] - coeff * audio[:-1])
            return emphasized.astype(np.float32)
        except Exception:
            return audio
    
    def _trim_silence(self, audio: np.ndarray, threshold: float = 0.01) -> np.ndarray:
        """
        Trim leading and trailing silence from audio.
        """
        try:
            # Find first sample above threshold
            start_idx = 0
            frame_size = int(self.sample_rate * 0.02)  # 20ms frames
            
            for i in range(0, len(audio) - frame_size, frame_size):
                frame_rms = np.sqrt(np.mean(audio[i:i+frame_size] ** 2))
                if frame_rms > threshold:
                    start_idx = max(0, i - frame_size)  # Keep a bit of margin
                    break
            
            # Find last sample above threshold
            end_idx = len(audio)
            for i in range(len(audio) - frame_size, 0, -frame_size):
                frame_rms = np.sqrt(np.mean(audio[i:i+frame_size] ** 2))
                if frame_rms > threshold:
                    end_idx = min(len(audio), i + frame_size * 2)
                    break
            
            # Ensure we have at least some audio
            if end_idx - start_idx < self.sample_rate * 0.3:  # At least 300ms
                return audio
            
            return audio[start_idx:end_idx]
        except Exception:
            return audio
    
    def _calculate_adaptive_threshold(self, rms: float) -> float:
        """
        Calculate adaptive silence threshold based on ambient noise.
        
        Args:
            rms: Current RMS value
            
        Returns:
            Adaptive threshold value
        """
        self.noise_samples.append(rms)
        
        if len(self.noise_samples) >= 10:
            # Use 25th percentile of recent samples as noise floor estimate
            sorted_samples = sorted(self.noise_samples)
            percentile_idx = len(sorted_samples) // 4
            self.noise_floor = max(0.005, sorted_samples[percentile_idx])
        
        # Adaptive threshold is noise floor times multiplier
        adaptive_threshold = max(self.silence_threshold, self.noise_floor * self.adaptive_multiplier)
        return adaptive_threshold
    
    def record_audio(self) -> Optional[np.ndarray]:
        """
        Record audio from microphone with enhanced voice activity detection.
        Stops when silence is detected or max duration is reached.
        
        Returns:
            numpy array of audio data or None if no speech detected
        """
        print("[MIC] Listening...")
        
        recording = []
        silence_samples = 0
        samples_per_check = int(self.sample_rate * 0.05)  # Check every 50ms for faster response
        max_samples = int(self.sample_rate * self.max_duration)
        silence_samples_needed = int(self.sample_rate * self.silence_duration)
        min_speech_samples = int(self.sample_rate * self.min_speech_duration)
        
        speech_started = False
        total_samples = 0
        speech_samples = 0
        pre_speech_buffer = deque(maxlen=int(self.sample_rate * 0.5))  # 500ms pre-buffer
        
        # Reset noise estimation for new recording
        self.noise_samples.clear()
        
        def audio_callback(indata, frames, time, status):
            nonlocal silence_samples, speech_started, total_samples, speech_samples
            
            if status:
                pass  # Ignore status messages
            
            audio_chunk = indata[:, 0].copy()
            total_samples += len(audio_chunk)
            
            # Calculate RMS amplitude
            rms = np.sqrt(np.mean(audio_chunk ** 2))
            
            # Report audio level to callback (for visualizer)
            if self.on_audio_level:
                try:
                    # Normalize RMS roughly to 0.0-1.0 range for visualizer
                    # RMS is usually very small, e.g., 0.01 to 0.2
                    normalized_level = min(1.0, rms * 5.0)
                    self.on_audio_level(normalized_level)
                except Exception:
                    pass
            
            # Get adaptive threshold
            adaptive_threshold = self._calculate_adaptive_threshold(rms)
            
            # Store in pre-speech buffer if not started
            if not speech_started:
                pre_speech_buffer.extend(audio_chunk)
            
            if rms > adaptive_threshold:
                if not speech_started:
                    # Include pre-speech buffer when speech starts
                    speech_started = True
                    if pre_speech_buffer:
                        recording.append(np.array(list(pre_speech_buffer)))
                
                recording.append(audio_chunk)
                speech_samples += len(audio_chunk)
                silence_samples = 0
            elif speech_started:
                recording.append(audio_chunk)  # Include silence during speech
                silence_samples += len(audio_chunk)
        
        try:
            with sd.InputStream(
                samplerate=self.sample_rate,
                channels=1,
                dtype='float32',
                blocksize=samples_per_check,
                callback=audio_callback,
                latency='low'  # Use low latency for better responsiveness
            ):
                while True:
                    sd.sleep(50)  # Check every 50ms
                    
                    # Stop conditions
                    if speech_started and silence_samples >= silence_samples_needed:
                        print("[*] Silence detected, processing...")
                        break
                    if total_samples >= max_samples:
                        print("[*] Max duration reached, processing...")
                        break
                        
        except Exception as e:
            print(f"[ERROR] Recording error: {e}")
            return None
        
        if not recording or not speech_started:
            print("[*] Speech too short, please speak longer")
            return None
        
        # Concatenate all recorded chunks
        audio_data = np.concatenate(recording)
        
        # Apply preprocessing
        audio_data = self._preprocess_audio(audio_data)
        
        return audio_data
    
    def transcribe(self, audio_data: np.ndarray) -> str:
        """
        Transcribe audio data to text with maximum accuracy settings.
        
        Args:
            audio_data: numpy array of audio samples
            
        Returns:
            Transcribed text string
        """
        self.load_model()
        
        # Safety check - if model failed to load, return empty
        if self.model is None:
            print("[ERROR] Whisper model not available. Cannot transcribe.")
            return ""
        
        # Save to temporary WAV file (Whisper needs file input)
        temp_path = None
        try:
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
                temp_path = f.name
                # Convert to 16-bit PCM
                audio_int16 = (audio_data * 32767).astype(np.int16)
                wavfile.write(temp_path, self.sample_rate, audio_int16)
            
            # Transcribe with maximum accuracy parameters
            segments, info = self.model.transcribe(
                temp_path,
                language="en",  # Set to English for better accuracy
                task="transcribe",
                beam_size=5,  # Beam search for better accuracy
                best_of=5,  # Consider multiple hypotheses
                patience=2.0,  # More patience for better results
                length_penalty=1.0,
                repetition_penalty=1.3,  # Reduce repetition
                no_repeat_ngram_size=3,
                temperature=0.0,  # Greedy for consistency
                compression_ratio_threshold=2.4,
                log_prob_threshold=-0.5,  # Stricter - reject low confidence
                no_speech_threshold=0.5,  # Reject non-speech
                condition_on_previous_text=False,  # Prevent hallucinations
                initial_prompt="Transcribe this voice command clearly. Common phrases: open, close, search, play, what, help, volume, brightness, weather, time, date.",
                word_timestamps=True,  # Get word-level timestamps for better accuracy
                vad_filter=True,
                vad_parameters=dict(
                    threshold=0.5,  # Speech probability threshold
                    min_speech_duration_ms=250,  # Minimum speech duration
                    max_speech_duration_s=float('inf'),
                    min_silence_duration_ms=500,  # Silence needed to split
                    speech_pad_ms=300,  # Padding around speech
                )
            )
            
            # Combine all segments with confidence filtering
            texts = []
            for segment in segments:
                # Skip very low confidence segments
                if hasattr(segment, 'avg_logprob') and segment.avg_logprob < -1.0:
                    continue
                    
                text = segment.text.strip()
                if text:
                    # Skip segments that are likely hallucinations
                    if len(text) < 2:
                        continue
                    texts.append(text)
            
            result = " ".join(texts).strip()
            
            # Clean up common transcription artifacts
            result = self._clean_transcription(result)
            
            return result
            
        except Exception as e:
            print(f"[ERROR] Transcription error: {e}")
            return ""
        finally:
            # Clean up temp file
            if temp_path and os.path.exists(temp_path):
                try:
                    os.unlink(temp_path)
                except:
                    pass
    
    def _clean_transcription(self, text: str) -> str:
        """
        Clean up common transcription artifacts and normalize text.
        
        Args:
            text: Raw transcription text
            
        Returns:
            Cleaned and normalized text
        """
        if not text:
            return ""
        
        # Remove common Whisper artifacts
        artifacts = [
            "[BLANK_AUDIO]", "[MUSIC]", "[SOUND]", "[NOISE]",
            "(inaudible)", "[inaudible]", "(music)", "[music]",
            "(silence)", "[silence]", "(background noise)",
            "(sighs)", "(coughs)", "(clears throat)",
            "*", "...", "♪", "♫",
            # Common hallucinations
            "Thank you for watching.", "Thanks for watching.",
            "Subscribe to my channel.", "Please subscribe.",
            "Like and subscribe.", "Don't forget to subscribe.",
            "See you in the next video.", "Bye bye.",
            "Thank you.", "Thanks.",  # Only if alone
        ]
        
        text_lower = text.lower().strip()
        
        # Check if entire text is just an artifact
        for artifact in artifacts:
            if text_lower == artifact.lower():
                return ""
        
        # Remove artifacts from within text
        for artifact in artifacts[:15]:  # Only remove bracketed/special artifacts
            text = text.replace(artifact, "")
            text = text.replace(artifact.lower(), "")
        
        # Fix common misheard words for voice commands
        corrections = {
            "jarvis": "Jarvis",
            "jerome is": "Jarvis",
            "jar vis": "Jarvis",
            "jar of his": "Jarvis", 
            "janice": "Jarvis",
            "jarvice": "Jarvis",
            "google": "Google",
            "chrome": "Chrome",
            "youtube": "YouTube",
            "spotify": "Spotify",
            "notepad": "Notepad",
            "whether": "weather",  # Common mishear
            "weather in": "weather in",
        }
        
        for wrong, correct in corrections.items():
            # Case-insensitive replacement
            import re
            text = re.sub(re.escape(wrong), correct, text, flags=re.IGNORECASE)
        
        # Remove excessive whitespace
        text = " ".join(text.split())
        
        # Remove leading/trailing punctuation that might be artifacts
        text = text.strip(".,;:!?-_ ")
        
        # Capitalize first letter
        if text:
            text = text[0].upper() + text[1:] if len(text) > 1 else text.upper()
        
        return text
    
    def listen(self) -> str:
        """
        Complete listen operation: record, preprocess, and transcribe.
        
        Returns:
            Transcribed text from spoken input
        """
        audio_data = self.record_audio()
        
        if audio_data is None:
            return ""
        
        text = self.transcribe(audio_data)
        
        if text:
            print(f"[TEXT] You said: {text}")
        
        return text


# Quick test
if __name__ == "__main__":
    stt = SpeechToText(model_size="small")  # Use small model for better accuracy
    print("Say something...")
    result = stt.listen()
    print(f"Result: {result}")
