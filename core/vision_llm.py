"""
Vision LLM Module - Llama 3.2 Vision Integration
Provides image understanding via camera, screenshot, and file analysis.

Uses Groq's Llama 3.2 Vision model for natural language image descriptions.

Author: Prince Singh
"""
import os
import io
import base64
import requests
from typing import Optional, List
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

# OpenCV for camera
try:
    import cv2
    import numpy as np
    CV2_AVAILABLE = True
except ImportError:
    CV2_AVAILABLE = False

# PIL for image handling
try:
    from PIL import Image, ImageGrab
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False
    print("[INFO] PIL not available. Screenshot disabled.")


class VisionLLM:
    """
    Vision-enabled LLM using free vision models.
    Supports camera, screenshot, and image file analysis.
    
    Uses OpenRouter free tier with Llama 3.2 Vision or Qwen Vision.
    """
    
    # OpenRouter API (offers free vision models)
    OPENROUTER_API_URL = "https://openrouter.ai/api/v1/chat/completions"
    
    # Free vision models on OpenRouter (in order of preference)
    VISION_MODELS = [
        "meta-llama/llama-3.2-11b-vision-instruct:free",
        "qwen/qwen2.5-vl-72b-instruct:free",
        "google/gemma-3-12b-it:free",
    ]
    
    def __init__(self, api_key: Optional[str] = None):
        """
        Initialize Vision LLM.
        
        Args:
            api_key: OpenRouter API key (or uses OPENROUTER_API_KEY env variable)
        """
        self.api_key = api_key or os.getenv("OPENROUTER_API_KEY", "")
        self.enabled = bool(self.api_key)
        self.camera = None
        self.current_model = self.VISION_MODELS[0]
        
        if not self.enabled:
            print("[WARN] No OPENROUTER_API_KEY found. Vision LLM disabled.")
            print("[INFO] Get a free API key at: https://openrouter.ai/keys")
        else:
            print(f"[OK] Vision LLM initialized (model: {self.current_model})")
    
    def _encode_image_to_base64(self, image: Image.Image) -> str:
        """Convert PIL Image to base64 string."""
        buffer = io.BytesIO()
        # Convert to RGB if necessary
        if image.mode in ('RGBA', 'LA', 'P'):
            image = image.convert('RGB')
        image.save(buffer, format='JPEG', quality=85)
        return base64.b64encode(buffer.getvalue()).decode('utf-8')
    
    def _encode_cv2_to_base64(self, frame: np.ndarray) -> str:
        """Convert OpenCV frame to base64 string."""
        _, buffer = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
        return base64.b64encode(buffer).decode('utf-8')
    
    def capture_camera(self, camera_id: int = 0) -> Optional[str]:
        """
        Capture image from camera.
        
        Returns:
            Base64 encoded image or None
        """
        if not CV2_AVAILABLE:
            return None
        
        try:
            cap = cv2.VideoCapture(camera_id)
            if not cap.isOpened():
                print("[ERROR] Could not open camera")
                return None
            
            # Warm up camera
            for _ in range(5):
                cap.read()
            
            ret, frame = cap.read()
            cap.release()
            
            if not ret:
                return None
            
            return self._encode_cv2_to_base64(frame)
            
        except Exception as e:
            print(f"[ERROR] Camera capture failed: {e}")
            return None
    
    def capture_screen(self) -> Optional[str]:
        """
        Capture screenshot of current screen.
        
        Returns:
            Base64 encoded image or None
        """
        if not PIL_AVAILABLE:
            return None
        
        try:
            screenshot = ImageGrab.grab()
            # Resize for API (max 1280px width)
            if screenshot.width > 1280:
                ratio = 1280 / screenshot.width
                new_size = (1280, int(screenshot.height * ratio))
                screenshot = screenshot.resize(new_size, Image.LANCZOS)
            
            return self._encode_image_to_base64(screenshot)
            
        except Exception as e:
            print(f"[ERROR] Screenshot failed: {e}")
            return None
    
    def load_image(self, path: str) -> Optional[str]:
        """
        Load image from file.
        
        Args:
            path: Path to image file
            
        Returns:
            Base64 encoded image or None
        """
        if not PIL_AVAILABLE:
            return None
        
        try:
            if not os.path.exists(path):
                print(f"[ERROR] Image not found: {path}")
                return None
            
            image = Image.open(path)
            
            # Resize if too large
            max_size = 1280
            if max(image.size) > max_size:
                ratio = max_size / max(image.size)
                new_size = (int(image.width * ratio), int(image.height * ratio))
                image = image.resize(new_size, Image.LANCZOS)
            
            return self._encode_image_to_base64(image)
            
        except Exception as e:
            print(f"[ERROR] Image load failed: {e}")
            return None
    
    def ask_with_image(self, image_base64: str, prompt: str = "Describe what you see in this image.") -> str:
        """
        Send image to Vision model for analysis.
        
        Args:
            image_base64: Base64 encoded image
            prompt: Question or instruction about the image
            
        Returns:
            AI response describing the image
        """
        if not self.enabled:
            return "Vision LLM is not available. Please set OPENROUTER_API_KEY."
        
        if not image_base64:
            return "No image provided."
        
        # Try each model until one works
        for model in self.VISION_MODELS:
            try:
                headers = {
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                    "HTTP-Referer": "https://jarvis-assistant.local",
                    "X-Title": "JARVIS Assistant"
                }
                
                payload = {
                    "model": model,
                    "messages": [{
                        "role": "user",
                        "content": [
                            {"type": "text", "text": prompt},
                            {
                                "type": "image_url",
                                "image_url": {
                                    "url": f"data:image/jpeg;base64,{image_base64}"
                                }
                            }
                        ]
                    }],
                    "max_tokens": 500,
                    "temperature": 0.5
                }
                
                response = requests.post(
                    self.OPENROUTER_API_URL,
                    headers=headers,
                    json=payload,
                    timeout=60
                )
                
                if response.status_code == 200:
                    data = response.json()
                    self.current_model = model  # Remember working model
                    return data["choices"][0]["message"]["content"].strip()
                else:
                    error = response.json().get("error", {}).get("message", "Unknown error")
                    print(f"[WARN] Model {model} failed: {error}")
                    continue  # Try next model
                    
            except requests.exceptions.Timeout:
                print(f"[WARN] Model {model} timed out")
                continue
            except Exception as e:
                print(f"[WARN] Model {model} error: {e}")
                continue
        
        return "Vision analysis failed. All models unavailable."
    
    def describe_camera(self, prompt: str = "What do you see? Describe in detail.") -> str:
        """Capture camera and describe what's visible."""
        print("[*] Capturing camera...")
        image = self.capture_camera()
        if not image:
            return "Could not access camera."
        
        print("[*] Analyzing image with AI...")
        return self.ask_with_image(image, prompt)
    
    def describe_screen(self, prompt: str = "What's on this screen? Describe the content.") -> str:
        """Capture screenshot and describe what's visible."""
        print("[*] Capturing screenshot...")
        image = self.capture_screen()
        if not image:
            return "Could not capture screenshot."
        
        print("[*] Analyzing screen with AI...")
        return self.ask_with_image(image, prompt)
    
    def describe_image(self, path: str, prompt: str = "Describe this image in detail.") -> str:
        """Load image file and describe it."""
        print(f"[*] Loading image: {path}")
        image = self.load_image(path)
        if not image:
            return f"Could not load image: {path}"
        
        print("[*] Analyzing image with AI...")
        return self.ask_with_image(image, prompt)
    
    def extract_text_from_image(self, image_base64: str) -> str:
        """Use vision model to extract text from image (OCR alternative)."""
        prompt = "Read and extract ALL text visible in this image. Only output the text, nothing else."
        return self.ask_with_image(image_base64, prompt)
    
    # === Enhanced Screen Vision Methods ===
    
    def analyze_error(self) -> str:
        """
        Capture screen and analyze any visible error messages.
        Particularly useful for debugging and troubleshooting.
        """
        print("[*] Capturing screen for error analysis...")
        image = self.capture_screen()
        if not image:
            return "Could not capture screenshot."
        
        prompt = """Analyze this screen for any error messages, warnings, or problems.
        
If you find an error:
1. Read the exact error message
2. Explain what it means in simple terms
3. Suggest how to fix it

If there's no error visible, say so.
Be concise but helpful."""
        
        print("[*] Analyzing for errors...")
        return self.ask_with_image(image, prompt)
    
    def help_with_ui(self) -> str:
        """
        Capture screen and provide guidance for the current UI.
        Helps users navigate forms, dialogs, and settings.
        """
        print("[*] Capturing screen for UI help...")
        image = self.capture_screen()
        if not image:
            return "Could not capture screenshot."
        
        prompt = """Look at this screen and help the user navigate it.

1. What type of interface is this? (form, dialog, settings, etc.)
2. What are the main options or fields visible?
3. What should the user do next?

Be concise and helpful. Guide them step by step if there's an action to take."""
        
        print("[*] Analyzing UI...")
        return self.ask_with_image(image, prompt)
    
    def identify_app(self) -> str:
        """
        Capture screen and identify what application is running.
        """
        print("[*] Capturing screen to identify app...")
        image = self.capture_screen()
        if not image:
            return "Could not capture screenshot."
        
        prompt = """What application or program is shown on this screen?

1. Name the application (if recognizable)
2. What is it used for?
3. What is the user currently doing in it?

Be brief and direct."""
        
        print("[*] Identifying application...")
        return self.ask_with_image(image, prompt)
    
    def find_element(self, element_name: str = "button") -> str:
        """
        Capture screen and locate a specific UI element.
        
        Args:
            element_name: What to look for (button, field, menu, etc.)
        """
        print(f"[*] Capturing screen to find '{element_name}'...")
        image = self.capture_screen()
        if not image:
            return "Could not capture screenshot."
        
        prompt = f"""Find the {element_name} on this screen.

1. Is there a {element_name} visible?
2. If yes, describe where it is (top-left, bottom-right, etc.)
3. What does it say or look like?

If you can't find it, suggest where to look or what to do."""
        
        print(f"[*] Looking for {element_name}...")
        return self.ask_with_image(image, prompt)
    
    def read_all_text(self) -> str:
        """
        Capture screen and extract all visible text.
        Like OCR but uses vision AI for better accuracy.
        """
        print("[*] Capturing screen to read text...")
        image = self.capture_screen()
        if not image:
            return "Could not capture screenshot."
        
        prompt = """Read ALL the text visible on this screen.
        
Extract and list the text content, organized by:
1. Title/headers
2. Main content
3. Buttons/labels

Be thorough but organized."""
        
        print("[*] Extracting text...")
        return self.ask_with_image(image, prompt)


# Global instance
_vision_llm: Optional[VisionLLM] = None


def get_vision_llm() -> VisionLLM:
    """Get or create the global VisionLLM instance."""
    global _vision_llm
    if _vision_llm is None:
        _vision_llm = VisionLLM()
    return _vision_llm


# CLI for testing
if __name__ == "__main__":
    import sys
    
    vlm = get_vision_llm()
    
    if "--camera" in sys.argv:
        print(vlm.describe_camera())
    
    elif "--screen" in sys.argv:
        print(vlm.describe_screen())
    
    elif "--image" in sys.argv:
        idx = sys.argv.index("--image")
        if idx + 1 < len(sys.argv):
            print(vlm.describe_image(sys.argv[idx + 1]))
        else:
            print("Usage: --image <path>")
    
    else:
        print("Usage: python vision_llm.py [--camera|--screen|--image <path>]")
