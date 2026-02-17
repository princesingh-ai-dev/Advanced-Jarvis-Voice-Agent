"""
Visual Intelligence Module for JARVIS
Real-time object detection, face analysis, and OCR using camera.

Features:
- Object Detection: YOLO v8 (80 object classes)
- Face Analysis: DeepFace (age, gender, emotion)
- OCR: EasyOCR (text recognition)

Author: Prince Singh
"""
import os
import json
import time
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, asdict

# OpenCV for camera access
try:
    import cv2
    import numpy as np
    CV2_AVAILABLE = True
except ImportError:
    CV2_AVAILABLE = False
    print("[WARN] OpenCV not installed. Vision disabled.")

# YOLO for object detection
YOLO_AVAILABLE = False
yolo_model = None
try:
    from ultralytics import YOLO
    YOLO_AVAILABLE = True
except ImportError:
    print("[INFO] YOLO not available. Object detection disabled.")
    print("[INFO] Install with: pip install ultralytics")

# DeepFace for face analysis (lazy import due to TensorFlow issues)
DEEPFACE_AVAILABLE = False
DeepFace = None
try:
    from deepface import DeepFace as DF
    DeepFace = DF
    DEEPFACE_AVAILABLE = True
except ImportError:
    print("[INFO] DeepFace not available. Face analysis limited.")
    print("[INFO] Install with: pip install deepface")
except Exception as e:
    print(f"[INFO] DeepFace loading error: {type(e).__name__}")
    print("[INFO] Face analysis will use OpenCV fallback.")

# EasyOCR for text recognition
EASYOCR_AVAILABLE = False
ocr_reader = None
try:
    import easyocr
    EASYOCR_AVAILABLE = True
except ImportError:
    print("[INFO] EasyOCR not available. OCR disabled.")
    print("[INFO] Install with: pip install easyocr")


@dataclass
class DetectedObject:
    name: str
    confidence: float


@dataclass
class FaceAttributes:
    age: int
    gender: str
    expression: str


@dataclass
class DetectedFace:
    attributes: FaceAttributes
    confidence: float


@dataclass
class DetectedText:
    text: str
    confidence: float


@dataclass
class VisionResult:
    status: str
    detected_objects: List[Dict]
    faces: List[Dict]
    content: List[Dict]
    error_code: Optional[str] = None
    error_message: Optional[str] = None
    
    def to_dict(self) -> Dict:
        return {
            "status": self.status,
            "detected_objects": self.detected_objects,
            "faces": self.faces,
            "content": self.content,
            "error_code": self.error_code,
            "error_message": self.error_message
        }
    
    def to_json(self) -> str:
        return json.dumps(self.to_dict(), indent=2)


class VisionIntelligence:
    """
    Visual intelligence system for JARVIS.
    Provides object detection, face analysis, and OCR capabilities.
    """
    
    def __init__(self, camera_id: int = 0):
        """
        Initialize vision system.
        
        Args:
            camera_id: Camera device ID (default 0 for main camera)
        """
        self.camera_id = camera_id
        self.camera = None
        self.yolo_model = None
        self.ocr_reader = None
        
        # Window settings
        self.window_name = "JARVIS Vision"
        
        # Initialize models lazily (on first use)
        self._models_loaded = False
        
        print("[*] Vision Intelligence initialized")
        print(f"    - Object Detection: {'Available' if YOLO_AVAILABLE else 'Disabled'}")
        print(f"    - Face Analysis: {'Available' if DEEPFACE_AVAILABLE else 'Limited'}")
        print(f"    - OCR: {'Available' if EASYOCR_AVAILABLE else 'Disabled'}")
    
    def _load_models(self):
        """Load ML models (lazy loading to speed up startup)."""
        if self._models_loaded:
            return
        
        print("[*] Loading vision models (first time may download ~200MB)...")
        
        # Load YOLO
        if YOLO_AVAILABLE and self.yolo_model is None:
            try:
                self.yolo_model = YOLO('yolov8n.pt')  # Nano model for speed
                print("[OK] YOLO model loaded")
            except Exception as e:
                print(f"[WARN] Could not load YOLO: {e}")
        
        # Load EasyOCR
        if EASYOCR_AVAILABLE and self.ocr_reader is None:
            try:
                self.ocr_reader = easyocr.Reader(['en'], gpu=False, verbose=False)
                print("[OK] OCR reader loaded")
            except Exception as e:
                print(f"[WARN] Could not load OCR: {e}")
        
        self._models_loaded = True
    
    def _open_camera(self) -> bool:
        """Open camera and request permission."""
        if not CV2_AVAILABLE:
            return False
        
        try:
            self.camera = cv2.VideoCapture(self.camera_id)
            if not self.camera.isOpened():
                return False
            
            # Set resolution
            self.camera.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
            self.camera.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
            return True
        except Exception as e:
            print(f"[ERROR] Camera access error: {e}")
            return False
    
    def _close_camera(self):
        """Release camera resources."""
        if self.camera:
            self.camera.release()
            self.camera = None
        cv2.destroyAllWindows()
    
    def _capture_frame(self) -> Optional[np.ndarray]:
        """Capture a single frame from camera."""
        if not self.camera:
            if not self._open_camera():
                return None
        
        ret, frame = self.camera.read()
        if not ret:
            return None
        
        return frame
    
    def detect_objects(self, frame: np.ndarray) -> List[Dict]:
        """
        Detect objects in frame using YOLO.
        
        Args:
            frame: OpenCV image frame
            
        Returns:
            List of detected objects with name and confidence
        """
        if not YOLO_AVAILABLE or self.yolo_model is None:
            return []
        
        try:
            # Run YOLO detection
            results = self.yolo_model(frame, verbose=False)
            
            detected = []
            for result in results:
                boxes = result.boxes
                if boxes is not None:
                    for box in boxes:
                        cls_id = int(box.cls[0])
                        conf = float(box.conf[0])
                        name = self.yolo_model.names[cls_id]
                        
                        detected.append({
                            "name": name,
                            "confidence": round(conf, 2)
                        })
            
            # Remove duplicates, keep highest confidence
            unique = {}
            for obj in detected:
                name = obj["name"]
                if name not in unique or obj["confidence"] > unique[name]["confidence"]:
                    unique[name] = obj
            
            return list(unique.values())
            
        except Exception as e:
            print(f"[WARN] Object detection error: {e}")
            return []
    
    def analyze_faces(self, frame: np.ndarray) -> List[Dict]:
        """
        Analyze faces in frame for age, gender, emotion.
        
        Args:
            frame: OpenCV image frame
            
        Returns:
            List of face analyses with attributes and confidence
        """
        faces_result = []
        
        # Use DeepFace if available
        if DEEPFACE_AVAILABLE:
            try:
                # DeepFace analyze
                analyses = DeepFace.analyze(
                    frame,
                    actions=['age', 'gender', 'emotion'],
                    enforce_detection=False,
                    silent=True
                )
                
                # Handle single or multiple faces
                if not isinstance(analyses, list):
                    analyses = [analyses]
                
                for analysis in analyses:
                    # Get dominant emotion
                    emotions = analysis.get('emotion', {})
                    dominant_emotion = max(emotions.items(), key=lambda x: x[1])[0] if emotions else "neutral"
                    emotion_conf = emotions.get(dominant_emotion, 0) / 100
                    
                    # Get gender
                    gender_data = analysis.get('gender', {})
                    if isinstance(gender_data, dict):
                        gender = max(gender_data.items(), key=lambda x: x[1])[0]
                        gender_conf = gender_data.get(gender, 0) / 100
                    else:
                        gender = str(gender_data)
                        gender_conf = 0.8
                    
                    faces_result.append({
                        "attributes": {
                            "age": int(analysis.get('age', 0)),
                            "gender": gender,
                            "expression": dominant_emotion
                        },
                        "confidence": round((emotion_conf + gender_conf) / 2, 2)
                    })
                    
            except Exception as e:
                print(f"[WARN] DeepFace analysis error: {e}")
        
        # Fallback to OpenCV face detection
        if not faces_result and CV2_AVAILABLE:
            try:
                cascade_path = cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'
                face_cascade = cv2.CascadeClassifier(cascade_path)
                
                gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                detected_faces = face_cascade.detectMultiScale(
                    gray, scaleFactor=1.1, minNeighbors=5, minSize=(100, 100)
                )
                
                for (x, y, w, h) in detected_faces:
                    faces_result.append({
                        "attributes": {
                            "age": 0,  # Unknown without DeepFace
                            "gender": "unknown",
                            "expression": "detected"
                        },
                        "confidence": 0.7
                    })
                    
            except Exception as e:
                print(f"[WARN] Face detection error: {e}")
        
        return faces_result
    
    def extract_text(self, frame: np.ndarray) -> List[Dict]:
        """
        Extract text from frame using OCR.
        
        Args:
            frame: OpenCV image frame
            
        Returns:
            List of detected text with confidence
        """
        if not EASYOCR_AVAILABLE or self.ocr_reader is None:
            return []
        
        try:
            # Run OCR
            results = self.ocr_reader.readtext(frame)
            
            text_results = []
            for (bbox, text, conf) in results:
                if text.strip() and conf > 0.3:  # Filter low confidence
                    text_results.append({
                        "text": text.strip(),
                        "confidence": round(conf, 2)
                    })
            
            return text_results
            
        except Exception as e:
            print(f"[WARN] OCR error: {e}")
            return []
    
    def analyze(self, 
                detect_objects: bool = True,
                analyze_faces: bool = True,
                extract_text: bool = True,
                show_preview: bool = True,
                preview_duration: float = 2.0) -> VisionResult:
        """
        Perform complete vision analysis.
        
        Args:
            detect_objects: Whether to detect objects
            analyze_faces: Whether to analyze faces
            extract_text: Whether to extract text (OCR)
            show_preview: Whether to show camera preview window
            preview_duration: How long to show preview (seconds)
            
        Returns:
            VisionResult with all analysis data
        """
        # Check camera availability
        if not CV2_AVAILABLE:
            return VisionResult(
                status="error",
                detected_objects=[],
                faces=[],
                content=[],
                error_code="CAMERA_UNAVAILABLE",
                error_message="OpenCV not installed"
            )
        
        # Load models if needed
        self._load_models()
        
        # Open camera
        if not self._open_camera():
            return VisionResult(
                status="error",
                detected_objects=[],
                faces=[],
                content=[],
                error_code="CAMERA_ACCESS_DENIED",
                error_message="Could not access camera. Please check permissions."
            )
        
        try:
            # Capture frame
            frame = self._capture_frame()
            
            if frame is None:
                return VisionResult(
                    status="error",
                    detected_objects=[],
                    faces=[],
                    content=[],
                    error_code="CAPTURE_FAILED",
                    error_message="Failed to capture frame from camera"
                )
            
            # Run analyses
            objects = []
            faces = []
            content = []
            
            if detect_objects:
                objects = self.detect_objects(frame)
            
            if analyze_faces:
                faces = self.analyze_faces(frame)
            
            if extract_text:
                content = self.extract_text(frame)
            
            # Show preview window with annotations
            if show_preview:
                self._show_preview(frame, objects, faces, content, preview_duration)
            
            return VisionResult(
                status="success",
                detected_objects=objects,
                faces=faces,
                content=content
            )
            
        except Exception as e:
            return VisionResult(
                status="error",
                detected_objects=[],
                faces=[],
                content=[],
                error_code="ANALYSIS_ERROR",
                error_message=str(e)
            )
        finally:
            self._close_camera()
    
    def _show_preview(self, frame: np.ndarray, objects: List, faces: List, 
                      content: List, duration: float):
        """Show annotated preview window."""
        try:
            # Draw overlay
            overlay = frame.copy()
            h, w = frame.shape[:2]
            
            # Header
            cv2.rectangle(overlay, (0, 0), (w, 60), (30, 30, 30), -1)
            cv2.addWeighted(overlay, 0.7, frame, 0.3, 0, frame)
            cv2.putText(frame, "JARVIS VISION ANALYSIS", (10, 25),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)
            
            # Results summary
            summary = f"Objects: {len(objects)} | Faces: {len(faces)} | Text: {len(content)}"
            cv2.putText(frame, summary, (10, 50),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, (200, 200, 200), 1)
            
            # Show detected items list
            y_offset = 80
            for obj in objects[:5]:  # Show top 5
                text = f"[OBJ] {obj['name']} ({obj['confidence']*100:.0f}%)"
                cv2.putText(frame, text, (10, y_offset),
                           cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 1)
                y_offset += 20
            
            for face in faces[:3]:  # Show top 3
                attrs = face['attributes']
                text = f"[FACE] {attrs['gender']}, ~{attrs['age']}y, {attrs['expression']}"
                cv2.putText(frame, text, (10, y_offset),
                           cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 200, 0), 1)
                y_offset += 20
            
            for txt in content[:3]:  # Show top 3
                text = f"[TEXT] \"{txt['text'][:30]}...\"" if len(txt['text']) > 30 else f"[TEXT] \"{txt['text']}\""
                cv2.putText(frame, text, (10, y_offset),
                           cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 100, 255), 1)
                y_offset += 20
            
            # Show window
            cv2.imshow(self.window_name, frame)
            cv2.waitKey(int(duration * 1000))
            cv2.destroyAllWindows()
            
        except Exception as e:
            print(f"[WARN] Preview error: {e}")
    
    def get_description(self) -> str:
        """Get a natural language description of what's visible."""
        result = self.analyze(show_preview=False)
        
        if result.status == "error":
            return f"I couldn't see anything. {result.error_message}"
        
        parts = []
        
        # Objects
        if result.detected_objects:
            obj_names = [o["name"] for o in result.detected_objects[:5]]
            if len(obj_names) == 1:
                parts.append(f"I can see a {obj_names[0]}")
            else:
                parts.append(f"I can see: {', '.join(obj_names)}")
        
        # Faces
        if result.faces:
            for face in result.faces[:2]:
                attrs = face["attributes"]
                if attrs["age"] > 0:
                    parts.append(f"There's a person, approximately {attrs['age']} years old, looking {attrs['expression']}")
                else:
                    parts.append(f"I detect a human face")
        
        # Text
        if result.content:
            texts = [t["text"] for t in result.content[:3]]
            parts.append(f"I can read the text: {', '.join(texts)}")
        
        if not parts:
            return "I don't see anything notable in the frame."
        
        return ". ".join(parts) + "."


# Global instance for easy access
_vision_instance: Optional[VisionIntelligence] = None


def get_vision() -> VisionIntelligence:
    """Get or create the global vision instance."""
    global _vision_instance
    if _vision_instance is None:
        _vision_instance = VisionIntelligence()
    return _vision_instance


# CLI for testing
if __name__ == "__main__":
    import sys
    
    vision = get_vision()
    
    if "--objects" in sys.argv:
        result = vision.analyze(analyze_faces=False, extract_text=False)
        print(result.to_json())
    
    elif "--faces" in sys.argv:
        result = vision.analyze(detect_objects=False, extract_text=False)
        print(result.to_json())
    
    elif "--ocr" in sys.argv:
        result = vision.analyze(detect_objects=False, analyze_faces=False)
        print(result.to_json())
    
    elif "--describe" in sys.argv:
        print(vision.get_description())
    
    else:
        # Full analysis
        result = vision.analyze()
        print("\n" + "=" * 50)
        print("VISION ANALYSIS RESULT")
        print("=" * 50)
        print(result.to_json())
