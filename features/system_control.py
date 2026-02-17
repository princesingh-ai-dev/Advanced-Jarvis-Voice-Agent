"""
System Control - Volume and Brightness control via voice
"""
import subprocess
from typing import Optional
from core.command_parser import CommandResult
from utils.helpers import extract_number


class SystemController:
    """Control system volume and brightness on Windows."""
    
    def __init__(self):
        """Initialize the system controller."""
        self._volume_interface = None
        self._init_volume()
    
    def _init_volume(self):
        """Initialize Windows volume control."""
        try:
            from pycaw.pycaw import AudioUtilities
            
            # Get the default audio device (speakers)
            devices = AudioUtilities.GetSpeakers()
            
            # Use the EndpointVolume property from the AudioDevice
            self._volume_interface = devices.EndpointVolume
            print("[OK] Volume control initialized successfully")
        except Exception as e:
            print(f"[WARN] Volume control initialization failed: {e}")
            self._volume_interface = None
    
    # ========== VOLUME CONTROL ==========
    
    def get_volume(self) -> int:
        """Get current volume level (0-100)."""
        if self._volume_interface:
            try:
                return int(self._volume_interface.GetMasterVolumeLevelScalar() * 100)
            except:
                pass
        return 50  # Default fallback
    
    def set_volume(self, level: int) -> bool:
        """
        Set volume to specific level.
        
        Args:
            level: Volume level (0-100)
            
        Returns:
            True if successful
        """
        level = max(0, min(100, level))  # Clamp to 0-100
        
        if self._volume_interface:
            try:
                self._volume_interface.SetMasterVolumeLevelScalar(level / 100, None)
                return True
            except Exception as e:
                print(f"[ERROR] Volume set error: {e}")
        return False
    
    def volume_up(self, params: str, full_text: str) -> CommandResult:
        """Increase volume by 10%."""
        current = self.get_volume()
        new_level = min(100, current + 10)
        
        if self.set_volume(new_level):
            return CommandResult(
                success=True,
                response=f"Volume increased to {new_level}%"
            )
        return CommandResult(
            success=False,
            response="Could not increase volume"
        )
    
    def volume_down(self, params: str, full_text: str) -> CommandResult:
        """Decrease volume by 10%."""
        current = self.get_volume()
        new_level = max(0, current - 10)
        
        if self.set_volume(new_level):
            return CommandResult(
                success=True,
                response=f"Volume decreased to {new_level}%"
            )
        return CommandResult(
            success=False,
            response="Could not decrease volume"
        )
    
    def set_volume_to(self, params: str, full_text: str) -> CommandResult:
        """Set volume to specific level."""
        level = extract_number(full_text)
        
        if level is None:
            return CommandResult(
                success=False,
                response="Please specify a volume level, like 'set volume to 50'"
            )
        
        if self.set_volume(level):
            return CommandResult(
                success=True,
                response=f"Volume set to {level}%"
            )
        return CommandResult(
            success=False,
            response="Could not set volume"
        )
    
    def mute(self, params: str, full_text: str) -> CommandResult:
        """Mute system audio."""
        if self._volume_interface:
            try:
                self._volume_interface.SetMute(1, None)
                return CommandResult(
                    success=True,
                    response="Audio muted"
                )
            except:
                pass
        return CommandResult(
            success=False,
            response="Could not mute audio"
        )
    
    def unmute(self, params: str, full_text: str) -> CommandResult:
        """Unmute system audio."""
        if self._volume_interface:
            try:
                self._volume_interface.SetMute(0, None)
                return CommandResult(
                    success=True,
                    response="Audio unmuted"
                )
            except:
                pass
        return CommandResult(
            success=False,
            response="Could not unmute audio"
        )
    
    # ========== BRIGHTNESS CONTROL ==========
    
    def get_brightness(self) -> int:
        """Get current screen brightness (0-100)."""
        try:
            import screen_brightness_control as sbc
            brightness = sbc.get_brightness()
            if isinstance(brightness, list):
                return brightness[0]
            return brightness
        except Exception:
            return 50  # Default fallback
    
    def set_brightness(self, level: int) -> bool:
        """
        Set screen brightness.
        
        Args:
            level: Brightness level (0-100)
            
        Returns:
            True if successful
        """
        level = max(0, min(100, level))
        
        try:
            import screen_brightness_control as sbc
            sbc.set_brightness(level)
            return True
        except Exception as e:
            print(f"[ERROR] Brightness set error: {e}")
            return False
    
    def brightness_up(self, params: str, full_text: str) -> CommandResult:
        """Increase brightness by 10%."""
        current = self.get_brightness()
        new_level = min(100, current + 10)
        
        if self.set_brightness(new_level):
            return CommandResult(
                success=True,
                response=f"Brightness increased to {new_level}%"
            )
        return CommandResult(
            success=False,
            response="Could not increase brightness"
        )
    
    def brightness_down(self, params: str, full_text: str) -> CommandResult:
        """Decrease brightness by 10%."""
        current = self.get_brightness()
        new_level = max(0, current - 10)
        
        if self.set_brightness(new_level):
            return CommandResult(
                success=True,
                response=f"Brightness decreased to {new_level}%"
            )
        return CommandResult(
            success=False,
            response="Could not decrease brightness"
        )
    
    def set_brightness_to(self, params: str, full_text: str) -> CommandResult:
        """Set brightness to specific level."""
        level = extract_number(full_text)
        
        if level is None:
            return CommandResult(
                success=False,
                response="Please specify a brightness level, like 'set brightness to 50'"
            )
        
        if self.set_brightness(level):
            return CommandResult(
                success=True,
                response=f"Brightness set to {level}%"
            )
        return CommandResult(
            success=False,
            response="Could not set brightness"
        )


# Quick test
if __name__ == "__main__":
    controller = SystemController()
    
    print(f"Current volume: {controller.get_volume()}%")
    print(f"Current brightness: {controller.get_brightness()}%")
