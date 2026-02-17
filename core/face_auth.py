"""
Face Authentication Module for JARVIS Voice Assistant
Real-time face recognition with webcam display and access control.

Features:
- Real-time camera display with face detection overlay
- Face registration with encoding storage
- Face recognition/matching for authentication
- Visual feedback (Access Granted/Denied)

Author: Prince Singh
"""
import os
import json
import time
import threading
from datetime import datetime
from typing import Optional, Dict, List, Tuple
from uuid import uuid4

try:
    import cv2
    import numpy as np
    CV2_AVAILABLE = True
except ImportError:
    CV2_AVAILABLE = False
    print("[WARN] OpenCV not installed. Face auth disabled.")

# Try to import face_recognition for actual face matching
try:
    import face_recognition
    FACE_RECOGNITION_AVAILABLE = True
except ImportError:
    FACE_RECOGNITION_AVAILABLE = False
    print("[INFO] face_recognition not available. Using OpenCV detection only.")


class FaceAuthenticator:
    """
    Standalone face authentication for desktop JARVIS.
    Provides real-time camera display with face detection and recognition.
    """
    
    def __init__(self, data_dir: str = None):
        """
        Initialize face authenticator.
        
        Args:
            data_dir: Directory to store face data and encodings
        """
        if not CV2_AVAILABLE:
            raise RuntimeError("OpenCV is required for face authentication")
        
        # Set data directory
        if data_dir is None:
            data_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'face_data')
        self.data_dir = data_dir
        self.users_file = os.path.join(self.data_dir, 'registered_faces.json')
        
        # Ensure data directory exists
        os.makedirs(self.data_dir, exist_ok=True)
        
        # User data storage
        self.users: Dict[str, dict] = {}
        self.face_encodings: Dict[str, np.ndarray] = {}
        
        # Load existing users
        self._load_users()
        
        # Initialize face detector (Haar Cascade - always available)
        cascade_path = cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'
        self.face_cascade = cv2.CascadeClassifier(cascade_path)
        
        # Window settings
        self.window_name = "JARVIS Face Authentication"
        self.camera = None
        
        # Colors (BGR format)
        self.COLOR_CYAN = (255, 255, 0)      # Cyan accent
        self.COLOR_GREEN = (0, 255, 0)       # Access granted
        self.COLOR_RED = (0, 0, 255)         # Access denied
        self.COLOR_WHITE = (255, 255, 255)   # Text
        self.COLOR_DARK = (30, 30, 30)       # Background overlay
        
        print(f"[OK] Face Authenticator initialized")
        print(f"[INFO] Registered users: {len(self.users)}")
        print(f"[INFO] Face recognition: {'Enabled' if FACE_RECOGNITION_AVAILABLE else 'Detection only'}")
    
    def _load_users(self):
        """Load registered users and their face encodings."""
        try:
            if os.path.exists(self.users_file):
                with open(self.users_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self.users = data.get('users', {})
                    
                    # Load face encodings
                    encodings = data.get('encodings', {})
                    for user_id, enc_list in encodings.items():
                        if enc_list:
                            self.face_encodings[user_id] = np.array(enc_list)
                
                print(f"[OK] Loaded {len(self.users)} registered faces")
        except Exception as e:
            print(f"[WARN] Could not load users: {e}")
            self.users = {}
            self.face_encodings = {}
    
    def _save_users(self):
        """Save registered users and their face encodings."""
        try:
            # Convert numpy arrays to lists for JSON serialization
            encodings = {}
            for user_id, encoding in self.face_encodings.items():
                if isinstance(encoding, np.ndarray):
                    encodings[user_id] = encoding.tolist()
                else:
                    encodings[user_id] = encoding
            
            data = {
                'users': self.users,
                'encodings': encodings
            }
            
            with open(self.users_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2)
        except Exception as e:
            print(f"[ERROR] Could not save users: {e}")
    
    def _detect_faces_opencv(self, frame: np.ndarray) -> List[Tuple[int, int, int, int]]:
        """Detect faces using OpenCV Haar Cascade."""
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        faces = self.face_cascade.detectMultiScale(
            gray,
            scaleFactor=1.1,
            minNeighbors=5,
            minSize=(100, 100)
        )
        return [(x, y, x+w, y+h) for (x, y, w, h) in faces]
    
    def _get_face_encoding(self, frame: np.ndarray) -> Optional[np.ndarray]:
        """Get face encoding using face_recognition library."""
        if not FACE_RECOGNITION_AVAILABLE:
            return None
        
        try:
            # Convert BGR to RGB
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            
            # Get face encodings
            encodings = face_recognition.face_encodings(rgb_frame)
            
            if encodings:
                return encodings[0]
        except Exception as e:
            print(f"[WARN] Face encoding error: {e}")
        
        return None
    
    def _match_face(self, encoding: np.ndarray, threshold: float = 0.6) -> Optional[str]:
        """
        Match a face encoding against registered faces.
        
        Args:
            encoding: Face encoding to match
            threshold: Distance threshold (lower = stricter)
            
        Returns:
            User ID if matched, None otherwise
        """
        if not FACE_RECOGNITION_AVAILABLE or not self.face_encodings:
            return None
        
        try:
            for user_id, known_encoding in self.face_encodings.items():
                # Compare faces
                distance = face_recognition.face_distance([known_encoding], encoding)[0]
                if distance < threshold:
                    return user_id
        except Exception as e:
            print(f"[WARN] Face matching error: {e}")
        
        return None
    
    def _draw_overlay(self, frame: np.ndarray, message: str, color: tuple, 
                      face_box: tuple = None, progress: float = None):
        """Draw stylish overlay on frame."""
        h, w = frame.shape[:2]
        
        # Semi-transparent overlay at top
        overlay = frame.copy()
        cv2.rectangle(overlay, (0, 0), (w, 80), self.COLOR_DARK, -1)
        cv2.addWeighted(overlay, 0.7, frame, 0.3, 0, frame)
        
        # Title
        cv2.putText(frame, "JARVIS SECURITY", (20, 35),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, self.COLOR_CYAN, 2)
        
        # Status message
        cv2.putText(frame, message, (20, 65),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)
        
        # Draw face box if detected
        if face_box:
            x1, y1, x2, y2 = face_box
            # Corner style box
            corner_len = 20
            thickness = 3
            
            # Top-left corner
            cv2.line(frame, (x1, y1), (x1 + corner_len, y1), color, thickness)
            cv2.line(frame, (x1, y1), (x1, y1 + corner_len), color, thickness)
            
            # Top-right corner
            cv2.line(frame, (x2, y1), (x2 - corner_len, y1), color, thickness)
            cv2.line(frame, (x2, y1), (x2, y1 + corner_len), color, thickness)
            
            # Bottom-left corner
            cv2.line(frame, (x1, y2), (x1 + corner_len, y2), color, thickness)
            cv2.line(frame, (x1, y2), (x1, y2 - corner_len), color, thickness)
            
            # Bottom-right corner
            cv2.line(frame, (x2, y2), (x2 - corner_len, y2), color, thickness)
            cv2.line(frame, (x2, y2), (x2, y2 - corner_len), color, thickness)
        
        # Progress bar at bottom
        if progress is not None:
            bar_h = 5
            bar_y = h - bar_h - 10
            cv2.rectangle(frame, (20, bar_y), (w - 20, bar_y + bar_h), (50, 50, 50), -1)
            progress_w = int((w - 40) * progress)
            cv2.rectangle(frame, (20, bar_y), (20 + progress_w, bar_y + bar_h), color, -1)
        
        # Instructions at bottom
        cv2.putText(frame, "Press 'Q' to cancel | 'R' to register new face",
                    (20, h - 25), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (150, 150, 150), 1)
        
        return frame
    
    def register_face(self, username: str = None) -> dict:
        """
        Register a new user's face.
        
        Opens camera window for face capture and registration.
        
        Args:
            username: User's name (will prompt if not provided)
            
        Returns:
            Registration result dict
        """
        if username is None:
            username = input("Enter your name for registration: ").strip()
            if not username:
                return {"success": False, "error": "Username is required"}
        
        print(f"\n[*] Registering face for: {username}")
        print("[*] Look at the camera and press SPACE to capture, Q to cancel\n")
        
        # Open camera
        cap = cv2.VideoCapture(0)
        if not cap.isOpened():
            return {"success": False, "error": "Could not access camera"}
        
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        
        cv2.namedWindow(self.window_name, cv2.WINDOW_NORMAL)
        cv2.resizeWindow(self.window_name, 640, 480)
        
        captured_frame = None
        face_detected = False
        
        try:
            while True:
                ret, frame = cap.read()
                if not ret:
                    break
                
                # Flip for mirror effect
                frame = cv2.flip(frame, 1)
                
                # Detect faces
                faces = self._detect_faces_opencv(frame)
                face_box = faces[0] if faces else None
                face_detected = len(faces) > 0
                
                # Draw overlay
                if face_detected:
                    message = "Face detected! Press SPACE to register"
                    color = self.COLOR_GREEN
                else:
                    message = "No face detected - Please look at camera"
                    color = self.COLOR_RED
                
                frame = self._draw_overlay(frame, message, color, face_box)
                
                cv2.imshow(self.window_name, frame)
                
                key = cv2.waitKey(1) & 0xFF
                
                if key == ord('q') or key == 27:  # Q or ESC
                    cap.release()
                    cv2.destroyAllWindows()
                    return {"success": False, "error": "Registration cancelled"}
                
                elif key == ord(' ') and face_detected:  # SPACE
                    captured_frame = frame.copy()
                    break
            
            if captured_frame is None:
                cap.release()
                cv2.destroyAllWindows()
                return {"success": False, "error": "No frame captured"}
            
            # Get face encoding
            encoding = self._get_face_encoding(captured_frame)
            
            # Generate user ID
            user_id = str(uuid4())
            
            # Save user
            self.users[user_id] = {
                "username": username,
                "registered_at": datetime.now().isoformat(),
                "has_encoding": encoding is not None
            }
            
            if encoding is not None:
                self.face_encodings[user_id] = encoding
            
            # Save face image
            face_image_path = os.path.join(self.data_dir, f"{user_id}.jpg")
            cv2.imwrite(face_image_path, captured_frame)
            
            self._save_users()
            
            # Show success message
            frame = self._draw_overlay(captured_frame, 
                                       f"SUCCESS! {username} registered", 
                                       self.COLOR_GREEN)
            cv2.imshow(self.window_name, frame)
            cv2.waitKey(2000)
            
        finally:
            cap.release()
            cv2.destroyAllWindows()
        
        return {
            "success": True,
            "user_id": user_id,
            "username": username,
            "has_encoding": encoding is not None,
            "message": f"Face registered successfully for {username}!"
        }
    
    def authenticate(self, timeout: int = 30) -> dict:
        """
        Authenticate user by face recognition.
        
        Opens camera window and continuously scans for registered faces.
        
        Args:
            timeout: Maximum seconds to wait for authentication
            
        Returns:
            Authentication result dict
        """
        if not self.users:
            print("\n[!] No registered faces found.")
            response = input("Would you like to register now? (y/n): ").strip().lower()
            if response == 'y':
                return self.register_face()
            return {
                "success": False,
                "authenticated": False,
                "error": "No registered faces. Please register first."
            }
        
        print(f"\n[*] Starting face authentication...")
        print(f"[*] Timeout: {timeout} seconds")
        print(f"[*] Registered users: {len(self.users)}\n")
        
        # Open camera
        cap = cv2.VideoCapture(0)
        if not cap.isOpened():
            return {
                "success": False,
                "authenticated": False,
                "error": "Could not access camera"
            }
        
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        
        cv2.namedWindow(self.window_name, cv2.WINDOW_NORMAL)
        cv2.resizeWindow(self.window_name, 640, 480)
        
        start_time = time.time()
        authenticated = False
        matched_user_id = None
        frame_count = 0
        
        try:
            while True:
                ret, frame = cap.read()
                if not ret:
                    break
                
                # Flip for mirror effect
                frame = cv2.flip(frame, 1)
                
                elapsed = time.time() - start_time
                remaining = timeout - elapsed
                progress = elapsed / timeout
                
                if remaining <= 0:
                    break
                
                # Detect faces
                faces = self._detect_faces_opencv(frame)
                face_box = faces[0] if faces else None
                
                # Try to match face (every 5 frames for performance)
                frame_count += 1
                if face_box and frame_count % 5 == 0:
                    if FACE_RECOGNITION_AVAILABLE:
                        encoding = self._get_face_encoding(frame)
                        if encoding is not None:
                            matched_user_id = self._match_face(encoding)
                            if matched_user_id:
                                authenticated = True
                    else:
                        # Fallback: If face detected and we have users, authenticate
                        # (Simple mode without actual face matching)
                        if self.users:
                            matched_user_id = list(self.users.keys())[0]
                            authenticated = True
                
                # Draw overlay
                if authenticated:
                    username = self.users[matched_user_id]["username"]
                    message = f"ACCESS GRANTED - Welcome, {username}!"
                    color = self.COLOR_GREEN
                elif face_box:
                    message = f"Scanning... ({int(remaining)}s remaining)"
                    color = self.COLOR_CYAN
                else:
                    message = f"No face detected ({int(remaining)}s remaining)"
                    color = self.COLOR_RED
                
                frame = self._draw_overlay(frame, message, color, face_box, progress)
                
                cv2.imshow(self.window_name, frame)
                
                key = cv2.waitKey(1) & 0xFF
                
                if key == ord('q') or key == 27:  # Q or ESC
                    break
                
                if key == ord('r'):  # R for register
                    cap.release()
                    cv2.destroyAllWindows()
                    return self.register_face()
                
                if authenticated:
                    # Show success for a moment
                    time.sleep(1.5)
                    break
        
        finally:
            cap.release()
            cv2.destroyAllWindows()
        
        if authenticated and matched_user_id:
            username = self.users[matched_user_id]["username"]
            return {
                "success": True,
                "authenticated": True,
                "user_id": matched_user_id,
                "username": username,
                "message": f"Welcome back, {username}!"
            }
        else:
            return {
                "success": True,
                "authenticated": False,
                "error": "Face not recognized. Access denied."
            }
    
    def get_status(self) -> dict:
        """Get authentication system status."""
        return {
            "available": CV2_AVAILABLE,
            "face_recognition_enabled": FACE_RECOGNITION_AVAILABLE,
            "registered_users": len(self.users),
            "users": [
                {"id": uid, "username": u["username"], "registered_at": u["registered_at"]}
                for uid, u in self.users.items()
            ]
        }
    
    def list_users(self) -> List[dict]:
        """List all registered users."""
        return [
            {"id": uid, "username": u["username"], "registered_at": u["registered_at"]}
            for uid, u in self.users.items()
        ]
    
    def delete_user(self, user_id: str) -> dict:
        """Delete a registered user."""
        if user_id not in self.users:
            return {"success": False, "error": "User not found"}
        
        username = self.users[user_id]["username"]
        del self.users[user_id]
        
        if user_id in self.face_encodings:
            del self.face_encodings[user_id]
        
        # Delete face image if exists
        face_image = os.path.join(self.data_dir, f"{user_id}.jpg")
        if os.path.exists(face_image):
            os.remove(face_image)
        
        self._save_users()
        
        return {"success": True, "message": f"User '{username}' deleted"}


# Convenience function for quick auth check
def require_face_auth(timeout: int = 30, data_dir: str = None) -> bool:
    """
    Quick function to require face authentication.
    
    Args:
        timeout: Authentication timeout in seconds
        data_dir: Optional data directory path
        
    Returns:
        True if authenticated, False otherwise
    """
    try:
        auth = FaceAuthenticator(data_dir=data_dir)
        result = auth.authenticate(timeout=timeout)
        return result.get("authenticated", False)
    except Exception as e:
        print(f"[ERROR] Face auth error: {e}")
        return False


# CLI interface for testing
if __name__ == "__main__":
    import sys
    
    auth = FaceAuthenticator()
    
    if "--register" in sys.argv or "-r" in sys.argv:
        # Registration mode
        name = None
        for i, arg in enumerate(sys.argv):
            if arg in ("--register", "-r") and i + 1 < len(sys.argv):
                name = sys.argv[i + 1]
                break
        result = auth.register_face(name)
        print(f"\nResult: {result}")
    
    elif "--list" in sys.argv or "-l" in sys.argv:
        # List users
        users = auth.list_users()
        print("\nRegistered Users:")
        for u in users:
            print(f"  - {u['username']} (ID: {u['id'][:8]}...)")
    
    elif "--status" in sys.argv or "-s" in sys.argv:
        # Show status
        status = auth.get_status()
        print(f"\nFace Auth Status:")
        print(f"  Available: {status['available']}")
        print(f"  Face Recognition: {status['face_recognition_enabled']}")
        print(f"  Registered Users: {status['registered_users']}")
    
    else:
        # Default: authenticate
        result = auth.authenticate()
        print(f"\nResult: {result}")
