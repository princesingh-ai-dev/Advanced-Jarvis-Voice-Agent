"""
Face Authentication Service for Jarvis Web Application
Uses OpenCV for webcam access and simple face detection
Note: For production, use face_recognition library for actual face matching
"""
import os
import json
import base64
import threading
import time
from datetime import datetime
from typing import Optional, Dict, Tuple
from uuid import uuid4

try:
    import cv2
    import numpy as np
    CV2_AVAILABLE = True
except ImportError:
    CV2_AVAILABLE = False
    print("[WARN] OpenCV not installed. Face auth disabled.")
    print("[INFO] Install with: pip install opencv-python")


class FaceAuthService:
    """
    Face authentication service using OpenCV.
    Provides face detection and simple authentication flow.
    """
    
    def __init__(self, data_dir: str = None):
        """
        Initialize face authentication service.
        
        Args:
            data_dir: Directory to store face data
        """
        self.data_dir = data_dir or os.path.join(os.path.dirname(__file__), 'face_data')
        self.users_file = os.path.join(self.data_dir, 'users.json')
        self.users: Dict[str, dict] = {}
        self.current_user: Optional[str] = None
        self.is_authenticated = False
        self.camera = None
        self.face_cascade = None
        
        # Ensure data directory exists
        os.makedirs(self.data_dir, exist_ok=True)
        
        # Load existing users
        self._load_users()
        
        # Initialize face detector
        if CV2_AVAILABLE:
            self._init_face_detector()
    
    def _init_face_detector(self):
        """Initialize OpenCV face cascade detector."""
        try:
            # Use OpenCV's built-in Haar cascade for face detection
            cascade_path = cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'
            self.face_cascade = cv2.CascadeClassifier(cascade_path)
            print("[OK] Face detector initialized")
        except Exception as e:
            print(f"[ERROR] Failed to initialize face detector: {e}")
            self.face_cascade = None
    
    def _load_users(self):
        """Load registered users from file."""
        try:
            if os.path.exists(self.users_file):
                with open(self.users_file, 'r', encoding='utf-8') as f:
                    self.users = json.load(f)
                print(f"[OK] Loaded {len(self.users)} registered users")
        except Exception as e:
            print(f"[WARN] Could not load users: {e}")
            self.users = {}
    
    def _save_users(self):
        """Save registered users to file."""
        try:
            with open(self.users_file, 'w', encoding='utf-8') as f:
                json.dump(self.users, f, indent=2)
        except Exception as e:
            print(f"[ERROR] Could not save users: {e}")
    
    def capture_frame(self) -> Tuple[bool, Optional[np.ndarray]]:
        """
        Capture a single frame from webcam.
        
        Returns:
            Tuple of (success, frame)
        """
        if not CV2_AVAILABLE:
            return False, None
        
        try:
            cap = cv2.VideoCapture(0)
            if not cap.isOpened():
                return False, None
            
            ret, frame = cap.read()
            cap.release()
            
            return ret, frame
        except Exception as e:
            print(f"[ERROR] Capture error: {e}")
            return False, None
    
    def detect_face(self, frame: np.ndarray) -> Tuple[bool, list]:
        """
        Detect faces in a frame.
        
        Args:
            frame: OpenCV image frame
            
        Returns:
            Tuple of (face_detected, face_locations)
        """
        if not CV2_AVAILABLE or self.face_cascade is None:
            return False, []
        
        try:
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            faces = self.face_cascade.detectMultiScale(
                gray,
                scaleFactor=1.1,
                minNeighbors=5,
                minSize=(100, 100)
            )
            
            return len(faces) > 0, faces.tolist() if len(faces) > 0 else []
        except Exception as e:
            print(f"[ERROR] Face detection error: {e}")
            return False, []
    
    def frame_to_base64(self, frame: np.ndarray) -> str:
        """Convert frame to base64 string."""
        try:
            _, buffer = cv2.imencode('.jpg', frame)
            return base64.b64encode(buffer).decode('utf-8')
        except:
            return ""
    
    def base64_to_frame(self, b64_string: str) -> Optional[np.ndarray]:
        """Convert base64 string to frame."""
        try:
            img_data = base64.b64decode(b64_string)
            nparr = np.frombuffer(img_data, np.uint8)
            return cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        except:
            return None
    
    def register_user(self, username: str, face_image_b64: str = None) -> dict:
        """
        Register a new user with face data.
        
        Args:
            username: User's name
            face_image_b64: Base64 encoded face image (optional, will capture if not provided)
            
        Returns:
            Registration result dict
        """
        user_id = str(uuid4())
        
        # Capture face if not provided
        if face_image_b64:
            frame = self.base64_to_frame(face_image_b64)
        else:
            success, frame = self.capture_frame()
            if not success:
                return {"success": False, "error": "Could not capture image"}
        
        # Detect face
        if frame is not None:
            has_face, faces = self.detect_face(frame)
            if not has_face:
                return {"success": False, "error": "No face detected in image"}
            
            face_image_b64 = self.frame_to_base64(frame)
        
        # Save user
        self.users[user_id] = {
            "username": username,
            "face_data": face_image_b64,
            "registered_at": datetime.now().isoformat(),
            "last_auth": None,
            "status": "active"
        }
        
        self._save_users()
        
        return {
            "success": True,
            "user_id": user_id,
            "username": username,
            "message": f"User '{username}' registered successfully"
        }
    
    def authenticate(self, face_image_b64: str = None) -> dict:
        """
        Authenticate user by face.
        
        For this simple implementation, we just check if a face is detected.
        In production, you would compare face encodings.
        
        Args:
            face_image_b64: Base64 encoded face image (optional)
            
        Returns:
            Authentication result dict
        """
        if not self.users:
            return {
                "success": False,
                "authenticated": False,
                "error": "No registered users. Please register first."
            }
        
        # Capture face if not provided
        if face_image_b64:
            frame = self.base64_to_frame(face_image_b64)
        else:
            success, frame = self.capture_frame()
            if not success:
                return {
                    "success": False,
                    "authenticated": False,
                    "error": "Could not access camera"
                }
        
        # Detect face
        if frame is None:
            return {
                "success": False,
                "authenticated": False,
                "error": "Invalid image"
            }
        
        has_face, faces = self.detect_face(frame)
        
        if not has_face:
            return {
                "success": True,
                "authenticated": False,
                "error": "No face detected. Please look at the camera."
            }
        
        # Simple authentication: if face detected and we have registered users, authenticate
        # In production, compare with stored face encodings
        first_user_id = list(self.users.keys())[0]
        user = self.users[first_user_id]
        
        # Update authentication state
        self.is_authenticated = True
        self.current_user = first_user_id
        user["last_auth"] = datetime.now().isoformat()
        self._save_users()
        
        return {
            "success": True,
            "authenticated": True,
            "user_id": first_user_id,
            "username": user["username"],
            "message": f"Welcome back, {user['username']}!"
        }
    
    def logout(self):
        """Log out current user."""
        self.is_authenticated = False
        self.current_user = None
        return {"success": True, "message": "Logged out successfully"}
    
    def get_status(self) -> dict:
        """Get current authentication status."""
        return {
            "authenticated": self.is_authenticated,
            "user_id": self.current_user,
            "username": self.users.get(self.current_user, {}).get("username") if self.current_user else None,
            "registered_users": len(self.users)
        }
    
    def get_users(self) -> list:
        """Get list of registered users (without face data)."""
        return [
            {
                "user_id": uid,
                "username": u["username"],
                "registered_at": u["registered_at"],
                "status": u["status"]
            }
            for uid, u in self.users.items()
        ]
    
    def delete_user(self, user_id: str) -> dict:
        """Delete a registered user."""
        if user_id not in self.users:
            return {"success": False, "error": "User not found"}
        
        del self.users[user_id]
        self._save_users()
        
        if self.current_user == user_id:
            self.logout()
        
        return {"success": True, "message": "User deleted"}


# Quick test
if __name__ == "__main__":
    auth = FaceAuthService()
    
    # Test registration
    result = auth.register_user("Test User")
    print(f"Registration: {result}")
    
    # Test authentication
    result = auth.authenticate()
    print(f"Authentication: {result}")
    
    # Status
    print(f"Status: {auth.get_status()}")
