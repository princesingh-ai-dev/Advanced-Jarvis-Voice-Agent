"""
UI Automation Module - Control your computer with voice commands.
Click buttons, type text, press keys, and control the mouse.
"""
import time
import re
from typing import Optional, Tuple, List
from core.command_parser import CommandResult

# PyAutoGUI for mouse/keyboard control
try:
    import pyautogui
    pyautogui.FAILSAFE = True  # Move mouse to corner to abort
    pyautogui.PAUSE = 0.1  # Small pause between actions
    PYAUTOGUI_AVAILABLE = True
except ImportError:
    PYAUTOGUI_AVAILABLE = False
    print("[WARN] pyautogui not available. Install with: pip install pyautogui")


class UIAutomation:
    """
    Voice-controlled UI automation.
    
    Features:
    - Mouse: click, move, scroll
    - Keyboard: type, press keys, shortcuts
    - Screen: find elements, get position
    """
    
    # Common keyboard keys
    KEY_NAMES = {
        "enter": "enter",
        "return": "enter",
        "tab": "tab",
        "escape": "escape",
        "esc": "escape",
        "space": "space",
        "spacebar": "space",
        "backspace": "backspace",
        "delete": "delete",
        "up": "up",
        "down": "down",
        "left": "left",
        "right": "right",
        "home": "home",
        "end": "end",
        "page up": "pageup",
        "page down": "pagedown",
        "f1": "f1", "f2": "f2", "f3": "f3", "f4": "f4",
        "f5": "f5", "f6": "f6", "f7": "f7", "f8": "f8",
        "f9": "f9", "f10": "f10", "f11": "f11", "f12": "f12",
        "windows": "win",
        "win": "win",
        "alt": "alt",
        "control": "ctrl",
        "ctrl": "ctrl",
        "shift": "shift",
    }
    
    def __init__(self):
        """Initialize UI automation."""
        self.enabled = PYAUTOGUI_AVAILABLE
        
        if not self.enabled:
            print("[WARN] UI Automation disabled - pyautogui not available")
        else:
            # Get screen size
            self.screen_width, self.screen_height = pyautogui.size()
            print(f"[OK] UI Automation ready (screen: {self.screen_width}x{self.screen_height})")
    
    # === Mouse Functions ===
    
    def click(self, x: int = None, y: int = None, button: str = "left", clicks: int = 1):
        """
        Click at position or current location.
        
        Args:
            x, y: Screen coordinates (None = current position)
            button: 'left', 'right', or 'middle'
            clicks: Number of clicks (2 for double-click)
        """
        if not self.enabled:
            return False
        
        try:
            if x is not None and y is not None:
                pyautogui.click(x, y, clicks=clicks, button=button)
            else:
                pyautogui.click(clicks=clicks, button=button)
            return True
        except Exception as e:
            print(f"[ERROR] Click failed: {e}")
            return False
    
    def double_click(self, x: int = None, y: int = None):
        """Double click at position."""
        return self.click(x, y, clicks=2)
    
    def right_click(self, x: int = None, y: int = None):
        """Right click at position."""
        return self.click(x, y, button="right")
    
    def move_mouse(self, x: int, y: int, duration: float = 0.3):
        """Move mouse to position."""
        if not self.enabled:
            return False
        
        try:
            pyautogui.moveTo(x, y, duration=duration)
            return True
        except Exception as e:
            print(f"[ERROR] Move failed: {e}")
            return False
    
    def move_mouse_relative(self, dx: int, dy: int):
        """Move mouse by relative amount."""
        if not self.enabled:
            return False
        
        try:
            pyautogui.moveRel(dx, dy)
            return True
        except Exception as e:
            print(f"[ERROR] Relative move failed: {e}")
            return False
    
    def scroll(self, amount: int = -3, x: int = None, y: int = None):
        """
        Scroll at current or specified position.
        Positive = up, Negative = down
        """
        if not self.enabled:
            return False
        
        try:
            if x is not None and y is not None:
                pyautogui.scroll(amount, x, y)
            else:
                pyautogui.scroll(amount)
            return True
        except Exception as e:
            print(f"[ERROR] Scroll failed: {e}")
            return False
    
    def get_mouse_position(self) -> Tuple[int, int]:
        """Get current mouse position."""
        if not self.enabled:
            return (0, 0)
        return pyautogui.position()
    
    # === Keyboard Functions ===
    
    def type_text(self, text: str, interval: float = 0.02):
        """
        Type text at current cursor position.
        
        Args:
            text: Text to type
            interval: Time between keystrokes
        """
        if not self.enabled:
            return False
        
        try:
            pyautogui.typewrite(text, interval=interval)
            return True
        except Exception as e:
            # Try write for unicode
            try:
                pyautogui.write(text)
                return True
            except:
                print(f"[ERROR] Type failed: {e}")
                return False
    
    def press_key(self, key: str):
        """Press a single key."""
        if not self.enabled:
            return False
        
        key_lower = key.lower().strip()
        actual_key = self.KEY_NAMES.get(key_lower, key_lower)
        
        try:
            pyautogui.press(actual_key)
            return True
        except Exception as e:
            print(f"[ERROR] Key press failed: {e}")
            return False
    
    def hotkey(self, *keys):
        """
        Press key combination (e.g., Ctrl+C).
        
        Args:
            keys: Keys to press together
        """
        if not self.enabled:
            return False
        
        try:
            # Convert key names
            actual_keys = [self.KEY_NAMES.get(k.lower(), k.lower()) for k in keys]
            pyautogui.hotkey(*actual_keys)
            return True
        except Exception as e:
            print(f"[ERROR] Hotkey failed: {e}")
            return False
    
    def hold_key(self, key: str, duration: float = 0.5):
        """Hold a key for a duration."""
        if not self.enabled:
            return False
        
        key_lower = key.lower().strip()
        actual_key = self.KEY_NAMES.get(key_lower, key_lower)
        
        try:
            pyautogui.keyDown(actual_key)
            time.sleep(duration)
            pyautogui.keyUp(actual_key)
            return True
        except Exception as e:
            print(f"[ERROR] Hold key failed: {e}")
            return False
    
    # === Screen Functions ===
    
    def find_on_screen(self, image_path: str, confidence: float = 0.8) -> Optional[Tuple[int, int]]:
        """
        Find an image on screen (requires opencv).
        
        Returns:
            Center coordinates of found image or None
        """
        if not self.enabled:
            return None
        
        try:
            location = pyautogui.locateCenterOnScreen(image_path, confidence=confidence)
            return location
        except Exception as e:
            print(f"[WARN] Image not found: {e}")
            return None
    
    def click_image(self, image_path: str, confidence: float = 0.8) -> bool:
        """Find and click an image on screen."""
        location = self.find_on_screen(image_path, confidence)
        if location:
            return self.click(location[0], location[1])
        return False
    
    def get_screen_size(self) -> Tuple[int, int]:
        """Get screen dimensions."""
        if not self.enabled:
            return (1920, 1080)
        return pyautogui.size()
    
    def click_center(self):
        """Click center of screen."""
        w, h = self.get_screen_size()
        return self.click(w // 2, h // 2)
    
    # === Window Functions ===
    
    def minimize_all(self):
        """Minimize all windows (Win+D)."""
        return self.hotkey("win", "d")
    
    def alt_tab(self):
        """Switch windows (Alt+Tab)."""
        return self.hotkey("alt", "tab")
    
    def close_window(self):
        """Close current window (Alt+F4)."""
        return self.hotkey("alt", "f4")
    
    def maximize_window(self):
        """Maximize current window (Win+Up)."""
        return self.hotkey("win", "up")
    
    def minimize_window(self):
        """Minimize current window (Win+Down)."""
        return self.hotkey("win", "down")
    
    # === Utility Functions ===
    
    def wait(self, seconds: float):
        """Wait for specified time."""
        time.sleep(seconds)
    
    def alert(self, message: str, title: str = "JARVIS"):
        """Show alert dialog."""
        if not self.enabled:
            print(f"[ALERT] {title}: {message}")
            return
        
        try:
            pyautogui.alert(message, title)
        except:
            print(f"[ALERT] {title}: {message}")
    
    # === Command Handlers ===
    
    def handle_click(self, params: str, full_text: str) -> CommandResult:
        """Handle 'click [target]' command."""
        if not self.enabled:
            return CommandResult(
                success=False,
                response="UI automation not available. Install pyautogui."
            )
        
        params_lower = params.lower().strip()
        
        # Special locations
        if "center" in params_lower:
            self.click_center()
            return CommandResult(success=True, response="Clicked center of screen.")
        
        # Coordinates (e.g., "click 500 300")
        coord_match = re.search(r"(\d+)\s*[,\s]\s*(\d+)", params)
        if coord_match:
            x, y = int(coord_match.group(1)), int(coord_match.group(2))
            self.click(x, y)
            return CommandResult(success=True, response=f"Clicked at {x}, {y}.")
        
        # Button name - use OCR/vision to find (simplified: just click)
        if params_lower:
            # For now, just click current position
            # In a full implementation, would use screen vision to find text
            self.click()
            return CommandResult(
                success=True,
                response=f"Clicked. Note: Button-by-name requires screen vision integration.",
                data={"target": params}
            )
        
        # Default click
        self.click()
        return CommandResult(success=True, response="Clicked at current position.")
    
    def handle_type(self, params: str, full_text: str) -> CommandResult:
        """Handle 'type [text]' command."""
        if not self.enabled:
            return CommandResult(
                success=False,
                response="UI automation not available."
            )
        
        if not params:
            return CommandResult(
                success=False,
                response="What should I type? Say 'type' followed by the text."
            )
        
        if self.type_text(params):
            return CommandResult(
                success=True,
                response=f"Typed: {params[:50]}{'...' if len(params) > 50 else ''}"
            )
        
        return CommandResult(success=False, response="Could not type text.")
    
    def handle_press_key(self, params: str, full_text: str) -> CommandResult:
        """Handle 'press [key]' command."""
        if not self.enabled:
            return CommandResult(
                success=False,
                response="UI automation not available."
            )
        
        if not params:
            return CommandResult(
                success=False,
                response="Which key? Say 'press enter', 'press escape', etc."
            )
        
        key = params.lower().strip()
        
        # Check for key combinations
        if "+" in key or " and " in key:
            keys = re.split(r'\s*\+\s*|\s+and\s+', key)
            if self.hotkey(*keys):
                return CommandResult(
                    success=True,
                    response=f"Pressed {' + '.join(keys)}"
                )
        else:
            if self.press_key(key):
                return CommandResult(
                    success=True,
                    response=f"Pressed {key}"
                )
        
        return CommandResult(success=False, response=f"Could not press {key}")
    
    def handle_scroll(self, params: str, full_text: str) -> CommandResult:
        """Handle 'scroll [direction]' command."""
        if not self.enabled:
            return CommandResult(
                success=False,
                response="UI automation not available."
            )
        
        params_lower = params.lower().strip()
        
        # Determine scroll amount
        amount = -3  # Default scroll down
        
        if "up" in params_lower:
            amount = 3
        elif "down" in params_lower:
            amount = -3
        
        # Check for specific amount
        num_match = re.search(r"(\d+)", params_lower)
        if num_match:
            num = int(num_match.group(1))
            amount = num if amount > 0 else -num
        
        if self.scroll(amount):
            direction = "up" if amount > 0 else "down"
            return CommandResult(
                success=True,
                response=f"Scrolled {direction}"
            )
        
        return CommandResult(success=False, response="Could not scroll")
    
    def handle_move_mouse(self, params: str, full_text: str) -> CommandResult:
        """Handle 'move mouse to [position]' command."""
        if not self.enabled:
            return CommandResult(
                success=False,
                response="UI automation not available."
            )
        
        params_lower = params.lower().strip()
        
        # Named positions
        w, h = self.get_screen_size()
        
        if "center" in params_lower:
            self.move_mouse(w // 2, h // 2)
            return CommandResult(success=True, response="Moved mouse to center.")
        
        if "top left" in params_lower or "corner" in params_lower:
            self.move_mouse(100, 100)
            return CommandResult(success=True, response="Moved mouse to top left.")
        
        if "top right" in params_lower:
            self.move_mouse(w - 100, 100)
            return CommandResult(success=True, response="Moved mouse to top right.")
        
        if "bottom" in params_lower:
            self.move_mouse(w // 2, h - 100)
            return CommandResult(success=True, response="Moved mouse to bottom.")
        
        # Coordinates
        coord_match = re.search(r"(\d+)\s*[,\s]\s*(\d+)", params)
        if coord_match:
            x, y = int(coord_match.group(1)), int(coord_match.group(2))
            self.move_mouse(x, y)
            return CommandResult(success=True, response=f"Moved mouse to {x}, {y}.")
        
        return CommandResult(
            success=False,
            response="Where? Say 'move mouse to center' or 'move mouse to 500, 300'."
        )
    
    def handle_hotkey(self, params: str, full_text: str) -> CommandResult:
        """Handle 'hotkey [keys]' or keyboard shortcuts."""
        if not self.enabled:
            return CommandResult(
                success=False,
                response="UI automation not available."
            )
        
        params_lower = params.lower().strip()
        
        # Common shortcuts
        shortcuts = {
            "copy": ("ctrl", "c"),
            "paste": ("ctrl", "v"),
            "cut": ("ctrl", "x"),
            "undo": ("ctrl", "z"),
            "redo": ("ctrl", "y"),
            "save": ("ctrl", "s"),
            "select all": ("ctrl", "a"),
            "find": ("ctrl", "f"),
            "close tab": ("ctrl", "w"),
            "new tab": ("ctrl", "t"),
            "switch window": ("alt", "tab"),
            "task manager": ("ctrl", "shift", "escape"),
            "desktop": ("win", "d"),
            "minimize": ("win", "down"),
            "maximize": ("win", "up"),
        }
        
        # Check for named shortcuts
        for name, keys in shortcuts.items():
            if name in params_lower:
                if self.hotkey(*keys):
                    return CommandResult(success=True, response=f"Executed {name}")
        
        # Parse custom combo
        keys = re.split(r'\s*\+\s*|\s+and\s+', params_lower)
        if len(keys) > 1:
            if self.hotkey(*keys):
                return CommandResult(success=True, response=f"Pressed {' + '.join(keys)}")
        
        return CommandResult(
            success=False,
            response="Try 'copy', 'paste', 'save', or 'ctrl + c'"
        )


# Quick test
if __name__ == "__main__":
    ui = UIAutomation()
    
    print("=== UI Automation Test ===")
    print(f"Enabled: {ui.enabled}")
    print(f"Screen size: {ui.get_screen_size()}")
    print(f"Mouse position: {ui.get_mouse_position()}")
    
    print("\nSUCCESS!")
