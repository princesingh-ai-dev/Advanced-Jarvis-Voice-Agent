"""
Wake Word Service for Jarvis Web Application
Integrates with existing wake word detector for web context
"""
import threading
import time
from typing import Callable, Optional

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

try:
    from core.wake_word import WakeWordDetector, SimpleWakeWordDetector
    WAKE_WORD_AVAILABLE = True
except ImportError:
    WAKE_WORD_AVAILABLE = False
    print("[WARN] Wake word module not available")


class WebWakeWordService:
    """
    Wake word detection service for web application.
    Runs in background and triggers callbacks when wake word detected.
    """
    
    def __init__(
        self,
        wake_word: str = "jarvis",
        on_wake: Optional[Callable] = None,
        use_simple: bool = True
    ):
        """
        Initialize wake word service.
        
        Args:
            wake_word: Wake word to listen for
            on_wake: Callback function when wake word detected
            use_simple: Use simple energy-based detection (faster) vs Whisper
        """
        self.wake_word = wake_word.lower()
        self.on_wake = on_wake
        self.is_running = False
        self.is_enabled = False
        self._thread = None
        self._detector = None
        
        if WAKE_WORD_AVAILABLE:
            try:
                if use_simple:
                    self._detector = SimpleWakeWordDetector(
                        wake_words=[self.wake_word],
                        on_wake_word=self._handle_wake
                    )
                else:
                    self._detector = WakeWordDetector(
                        wake_words=[self.wake_word],
                        on_wake_word=self._handle_wake
                    )
                print(f"[OK] Wake word detector initialized for '{self.wake_word}'")
            except Exception as e:
                print(f"[WARN] Could not initialize wake word detector: {e}")
                self._detector = None
    
    def _handle_wake(self, word: str):
        """Handle wake word detection."""
        print(f"[*] Wake word detected: {word}")
        if self.on_wake:
            self.on_wake(word)
    
    def start(self):
        """Start listening for wake word in background."""
        if not WAKE_WORD_AVAILABLE or self._detector is None:
            print("[WARN] Wake word detection not available")
            return False
        
        if self.is_running:
            return True
        
        self.is_running = True
        self.is_enabled = True
        
        def run_detector():
            try:
                print("[*] Wake word listening started...")
                self._detector.start()
                
                while self.is_running:
                    time.sleep(0.1)
                
                self._detector.stop()
                print("[*] Wake word listening stopped")
            except Exception as e:
                print(f"[ERROR] Wake word error: {e}")
                self.is_running = False
        
        self._thread = threading.Thread(target=run_detector, daemon=True)
        self._thread.start()
        
        return True
    
    def stop(self):
        """Stop listening for wake word."""
        self.is_running = False
        self.is_enabled = False
        
        if self._detector:
            try:
                self._detector.stop()
            except:
                pass
    
    def set_enabled(self, enabled: bool):
        """Enable or disable wake word detection."""
        if enabled and not self.is_running:
            self.start()
        elif not enabled and self.is_running:
            self.stop()
        self.is_enabled = enabled
    
    def get_status(self) -> dict:
        """Get wake word service status."""
        return {
            "available": WAKE_WORD_AVAILABLE and self._detector is not None,
            "enabled": self.is_enabled,
            "running": self.is_running,
            "wake_word": self.wake_word
        }


# Quick test
if __name__ == "__main__":
    def on_wake(word):
        print(f"WAKE WORD DETECTED: {word}")
    
    service = WebWakeWordService(on_wake=on_wake)
    print(f"Status: {service.get_status()}")
    
    if service.get_status()["available"]:
        service.start()
        print("Listening... say 'Jarvis'")
        try:
            time.sleep(30)
        except KeyboardInterrupt:
            pass
        service.stop()
