"""
Voice Authentication Module - Speaker recognition and verification.
Identifies users by their unique voice patterns.
"""
import os
import json
import wave
import struct
import numpy as np
from pathlib import Path
from typing import Optional, Dict, List, Tuple
from dataclasses import dataclass, asdict
from datetime import datetime
from core.command_parser import CommandResult

# Audio recording
try:
    import pyaudio
    PYAUDIO_AVAILABLE = True
except ImportError:
    PYAUDIO_AVAILABLE = False
    print("[INFO] pyaudio not available for voice auth recording")


@dataclass
class VoiceProfile:
    """A user's voice profile with feature embeddings."""
    user_id: str
    name: str
    created_at: str
    embeddings: List[List[float]]  # Multiple voice samples
    sample_count: int = 0
    
    def to_dict(self) -> Dict:
        return asdict(self)
    
    @classmethod
    def from_dict(cls, data: Dict) -> "VoiceProfile":
        return cls(**data)


class VoiceAuthenticator:
    """
    Voice-based user authentication using audio feature analysis.
    
    Uses MFCC (Mel-frequency cepstral coefficients) for voice fingerprinting.
    """
    
    # Recording settings
    SAMPLE_RATE = 16000
    CHUNK_SIZE = 1024
    RECORD_SECONDS = 3  # Seconds per sample
    MIN_SAMPLES = 3  # Minimum samples for enrollment
    SIMILARITY_THRESHOLD = 0.75  # Match threshold
    
    def __init__(self, storage_path: str = None):
        """
        Initialize voice authenticator.
        
        Args:
            storage_path: Directory to store voice profiles
        """
        if storage_path is None:
            project_root = Path(__file__).parent.parent
            storage_path = project_root / "memory_data" / "voice_profiles"
        
        self.storage_path = Path(storage_path)
        self.storage_path.mkdir(parents=True, exist_ok=True)
        
        self.profiles: Dict[str, VoiceProfile] = {}
        self.current_user: Optional[str] = None
        self.is_enrolling = False
        self.enrollment_samples: List[np.ndarray] = []
        self.enrollment_name = ""
        
        self._load_profiles()
        
        if self.profiles:
            print(f"[OK] Voice Auth: Loaded {len(self.profiles)} voice profile(s)")
        else:
            print("[INFO] Voice Auth: No profiles found. Use 'enroll my voice' to add.")
    
    def _load_profiles(self):
        """Load voice profiles from storage."""
        profile_file = self.storage_path / "profiles.json"
        if profile_file.exists():
            try:
                with open(profile_file, "r") as f:
                    data = json.load(f)
                    for user_id, profile_data in data.items():
                        self.profiles[user_id] = VoiceProfile.from_dict(profile_data)
            except Exception as e:
                print(f"[WARN] Could not load voice profiles: {e}")
    
    def _save_profiles(self):
        """Save voice profiles to storage."""
        profile_file = self.storage_path / "profiles.json"
        try:
            data = {uid: p.to_dict() for uid, p in self.profiles.items()}
            with open(profile_file, "w") as f:
                json.dump(data, f, indent=2)
        except Exception as e:
            print(f"[WARN] Could not save voice profiles: {e}")
    
    def _extract_features(self, audio_data: np.ndarray) -> np.ndarray:
        """
        Extract MFCC features from audio data.
        Uses a simplified implementation without librosa dependency.
        
        Args:
            audio_data: Audio samples as numpy array
            
        Returns:
            Feature vector
        """
        # Normalize audio
        if audio_data.max() > 1:
            audio_data = audio_data / 32768.0
        
        # Simple feature extraction using FFT-based approach
        # Frame the audio into overlapping windows
        frame_size = 512
        hop_size = 256
        num_frames = (len(audio_data) - frame_size) // hop_size + 1
        
        if num_frames < 1:
            return np.zeros(40)
        
        features = []
        
        for i in range(min(num_frames, 100)):  # Limit frames
            start = i * hop_size
            frame = audio_data[start:start + frame_size]
            
            # Apply Hamming window
            window = np.hamming(len(frame))
            frame = frame * window
            
            # FFT and power spectrum
            spectrum = np.abs(np.fft.rfft(frame, n=512))
            power = spectrum ** 2
            
            # Simple mel-scale approximation (20 bands)
            mel_bands = np.linspace(0, len(power) - 1, 21).astype(int)
            mel_features = []
            for j in range(len(mel_bands) - 1):
                band_power = np.mean(power[mel_bands[j]:mel_bands[j+1]+1])
                mel_features.append(np.log(band_power + 1e-10))
            
            features.append(mel_features)
        
        # Average over time
        features = np.array(features)
        mean_features = np.mean(features, axis=0)
        std_features = np.std(features, axis=0)
        
        # Combine mean and std for robust representation
        combined = np.concatenate([mean_features, std_features])
        
        # Normalize
        norm = np.linalg.norm(combined)
        if norm > 0:
            combined = combined / norm
        
        return combined
    
    def _compute_similarity(self, features1: np.ndarray, features2: np.ndarray) -> float:
        """Compute cosine similarity between two feature vectors."""
        dot_product = np.dot(features1, features2)
        norm1 = np.linalg.norm(features1)
        norm2 = np.linalg.norm(features2)
        
        if norm1 == 0 or norm2 == 0:
            return 0.0
        
        return dot_product / (norm1 * norm2)
    
    def record_audio(self, seconds: float = None) -> Optional[np.ndarray]:
        """
        Record audio from microphone.
        
        Args:
            seconds: Recording duration (default: RECORD_SECONDS)
            
        Returns:
            Audio data as numpy array or None if failed
        """
        if not PYAUDIO_AVAILABLE:
            print("[ERROR] PyAudio not available for recording")
            return None
        
        if seconds is None:
            seconds = self.RECORD_SECONDS
        
        try:
            p = pyaudio.PyAudio()
            stream = p.open(
                format=pyaudio.paInt16,
                channels=1,
                rate=self.SAMPLE_RATE,
                input=True,
                frames_per_buffer=self.CHUNK_SIZE
            )
            
            print(f"[*] Recording for {seconds} seconds...")
            
            frames = []
            for _ in range(int(self.SAMPLE_RATE / self.CHUNK_SIZE * seconds)):
                data = stream.read(self.CHUNK_SIZE, exception_on_overflow=False)
                frames.append(data)
            
            stream.stop_stream()
            stream.close()
            p.terminate()
            
            # Convert to numpy array
            audio_data = b''.join(frames)
            samples = struct.unpack(f'{len(audio_data)//2}h', audio_data)
            
            print("[*] Recording complete")
            return np.array(samples, dtype=np.float32)
            
        except Exception as e:
            print(f"[ERROR] Recording failed: {e}")
            return None
    
    def verify_from_audio(self, audio_data: np.ndarray) -> Tuple[Optional[str], float]:
        """
        Verify speaker from audio data.
        
        Args:
            audio_data: Audio samples
            
        Returns:
            Tuple of (user_id, confidence) or (None, 0) if not matched
        """
        if not self.profiles:
            return None, 0.0
        
        features = self._extract_features(audio_data)
        
        best_match = None
        best_score = 0.0
        
        for user_id, profile in self.profiles.items():
            # Compare against all enrolled embeddings
            scores = []
            for embedding in profile.embeddings:
                embedding_arr = np.array(embedding)
                score = self._compute_similarity(features, embedding_arr)
                scores.append(score)
            
            # Use average of top scores
            if scores:
                top_scores = sorted(scores, reverse=True)[:3]
                avg_score = np.mean(top_scores)
                
                if avg_score > best_score:
                    best_score = avg_score
                    best_match = user_id
        
        if best_score >= self.SIMILARITY_THRESHOLD:
            self.current_user = best_match
            return best_match, best_score
        
        return None, best_score
    
    def verify_speaker(self) -> Tuple[Optional[str], float]:
        """
        Record audio and verify speaker.
        
        Returns:
            Tuple of (user_id, confidence) or (None, 0) if not matched
        """
        audio = self.record_audio()
        if audio is None:
            return None, 0.0
        
        return self.verify_from_audio(audio)
    
    def start_enrollment(self, name: str):
        """Start voice enrollment for a new user."""
        self.is_enrolling = True
        self.enrollment_name = name.strip()
        self.enrollment_samples = []
        print(f"[*] Starting enrollment for '{self.enrollment_name}'")
    
    def add_enrollment_sample(self, audio_data: np.ndarray) -> int:
        """
        Add a voice sample during enrollment.
        
        Args:
            audio_data: Audio sample
            
        Returns:
            Number of samples collected
        """
        if not self.is_enrolling:
            return 0
        
        features = self._extract_features(audio_data)
        self.enrollment_samples.append(features)
        return len(self.enrollment_samples)
    
    def finish_enrollment(self) -> Optional[VoiceProfile]:
        """
        Complete enrollment and create voice profile.
        
        Returns:
            Created VoiceProfile or None if insufficient samples
        """
        if not self.is_enrolling:
            return None
        
        if len(self.enrollment_samples) < self.MIN_SAMPLES:
            print(f"[WARN] Need at least {self.MIN_SAMPLES} samples, got {len(self.enrollment_samples)}")
            self.is_enrolling = False
            return None
        
        # Create user ID
        user_id = self.enrollment_name.lower().replace(" ", "_")
        if user_id in self.profiles:
            user_id = f"{user_id}_{len(self.profiles) + 1}"
        
        # Create profile
        profile = VoiceProfile(
            user_id=user_id,
            name=self.enrollment_name,
            created_at=datetime.now().isoformat(),
            embeddings=[e.tolist() for e in self.enrollment_samples],
            sample_count=len(self.enrollment_samples)
        )
        
        self.profiles[user_id] = profile
        self._save_profiles()
        
        self.is_enrolling = False
        self.enrollment_samples = []
        self.enrollment_name = ""
        
        print(f"[OK] Voice profile created for '{profile.name}'")
        return profile
    
    def cancel_enrollment(self):
        """Cancel ongoing enrollment."""
        self.is_enrolling = False
        self.enrollment_samples = []
        self.enrollment_name = ""
    
    def get_user_name(self, user_id: str) -> Optional[str]:
        """Get user name from ID."""
        if user_id in self.profiles:
            return self.profiles[user_id].name
        return None
    
    # === Command Handlers ===
    
    def handle_enroll_voice(self, params: str, full_text: str) -> CommandResult:
        """Handle 'enroll my voice' command."""
        # Extract name from params or use default
        name = params.strip() if params.strip() else "User"
        
        # Start enrollment
        self.start_enrollment(name)
        
        return CommandResult(
            success=True,
            response=f"Starting voice enrollment for {name}. Please say a few sentences when prompted. "
                     f"I'll need {self.MIN_SAMPLES} voice samples.",
            data={"action": "enrollment_started", "name": name}
        )
    
    def handle_add_voice_sample(self, params: str = "", full_text: str = "") -> CommandResult:
        """Handle adding a voice sample during enrollment."""
        if not self.is_enrolling:
            return CommandResult(
                success=False,
                response="No enrollment in progress. Say 'enroll my voice' to start."
            )
        
        # Record a sample
        audio = self.record_audio()
        if audio is None:
            return CommandResult(
                success=False,
                response="Could not record audio. Please try again."
            )
        
        count = self.add_enrollment_sample(audio)
        remaining = self.MIN_SAMPLES - count
        
        if remaining > 0:
            return CommandResult(
                success=True,
                response=f"Sample {count} recorded. {remaining} more needed. Please say another sentence.",
                data={"samples": count, "remaining": remaining}
            )
        else:
            # Finish enrollment
            profile = self.finish_enrollment()
            if profile:
                return CommandResult(
                    success=True,
                    response=f"Voice enrollment complete! Hello {profile.name}, I'll recognize your voice now.",
                    data={"action": "enrollment_complete", "user": profile.name}
                )
            return CommandResult(
                success=False,
                response="Enrollment failed. Please try again."
            )
    
    def handle_verify_voice(self, params: str, full_text: str) -> CommandResult:
        """Handle 'verify my voice' command."""
        if not self.profiles:
            return CommandResult(
                success=False,
                response="No voice profiles registered. Say 'enroll my voice' first."
            )
        
        user_id, confidence = self.verify_speaker()
        
        if user_id:
            name = self.get_user_name(user_id)
            return CommandResult(
                success=True,
                response=f"Voice verified! Hello {name}. Confidence: {confidence:.0%}",
                data={"user_id": user_id, "name": name, "confidence": confidence}
            )
        else:
            return CommandResult(
                success=False,
                response=f"Voice not recognized. Confidence was only {confidence:.0%}. "
                         "Say 'enroll my voice' to register.",
                data={"confidence": confidence}
            )
    
    def handle_who_am_i(self, params: str, full_text: str) -> CommandResult:
        """Handle 'who am I' command - identify speaker."""
        if self.current_user:
            name = self.get_user_name(self.current_user)
            return CommandResult(
                success=True,
                response=f"You are {name}.",
                data={"user_id": self.current_user, "name": name}
            )
        
        # Try to identify
        return self.handle_verify_voice(params, full_text)


# Quick test
if __name__ == "__main__":
    auth = VoiceAuthenticator()
    
    print("=== Voice Auth Test ===")
    print(f"Profiles loaded: {len(auth.profiles)}")
    
    if PYAUDIO_AVAILABLE:
        print("\n1. Testing voice verification...")
        user_id, confidence = auth.verify_speaker()
        if user_id:
            print(f"   Matched: {user_id} ({confidence:.0%})")
        else:
            print(f"   No match (best: {confidence:.0%})")
    else:
        print("\nPyAudio not available - skipping recording test")
    
    print("\nSUCCESS!")
