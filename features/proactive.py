"""
Proactive Monitor - Background monitoring for battery, weather, and reminders.
Provides automatic spoken alerts without user prompting.
"""
import threading
import time
import psutil
from datetime import datetime, timedelta
from typing import Callable, Optional, Dict, List, Set
from dataclasses import dataclass
import config


@dataclass
class AlertState:
    """Track which alerts have been announced to avoid repeating."""
    battery_alerts_fired: Set[int]  # Battery percentage thresholds already announced
    last_weather_alert: Optional[datetime]  # Last time weather was announced
    last_battery_check: Optional[datetime]
    last_weather_check: Optional[datetime]
    
    def __init__(self):
        self.battery_alerts_fired = set()
        self.last_weather_alert = None
        self.last_battery_check = None
        self.last_weather_check = None


class ProactiveMonitor:
    """
    Background monitor that provides proactive alerts and notifications.
    
    Features:
    - Battery level warnings (20%, 10%, 5%)
    - Extreme weather alerts
    - Reminder notifications
    - Runs as a daemon thread
    """
    
    def __init__(
        self,
        speak_callback: Callable[[str], None],
        reminder_service=None,
        weather_service=None,
        check_interval: int = None
    ):
        """
        Initialize proactive monitor.
        
        Args:
            speak_callback: Function to call to speak alerts (e.g., jarvis.speak)
            reminder_service: ReminderService instance for reminders
            weather_service: WeatherService instance for weather alerts
            check_interval: Seconds between checks (default from config)
        """
        self.speak = speak_callback
        self.reminder_service = reminder_service
        self.weather_service = weather_service
        
        # Configuration
        self.check_interval = check_interval or getattr(config, 'PROACTIVE_CHECK_INTERVAL', 60)
        self.battery_thresholds = getattr(config, 'BATTERY_ALERT_THRESHOLDS', [20, 10, 5])
        self.battery_enabled = getattr(config, 'BATTERY_ALERT_ENABLED', True)
        self.weather_enabled = getattr(config, 'WEATHER_ALERT_ENABLED', True)
        self.temp_high = getattr(config, 'WEATHER_ALERT_TEMP_HIGH', 40)
        self.temp_low = getattr(config, 'WEATHER_ALERT_TEMP_LOW', 5)
        
        # State tracking
        self.state = AlertState()
        self.running = False
        self._thread: Optional[threading.Thread] = None
        self._lock = threading.Lock()
        
        # Track last charging state to announce when plugged in
        self._last_plugged_state: Optional[bool] = None
        
        print("[PROACTIVE] Monitor initialized")
    
    def start(self):
        """Start the background monitoring thread."""
        if self.running:
            return
        
        self.running = True
        self._thread = threading.Thread(target=self._monitor_loop, daemon=True)
        self._thread.start()
        print("[PROACTIVE] Background monitor started")
    
    def stop(self):
        """Stop the background monitoring thread."""
        self.running = False
        if self._thread:
            self._thread.join(timeout=2)
            self._thread = None
        print("[PROACTIVE] Background monitor stopped")
    
    def _monitor_loop(self):
        """Main monitoring loop - runs in background thread."""
        # Initial delay to let system stabilize
        time.sleep(5)
        
        while self.running:
            try:
                # Check reminders (highest priority, check often)
                self._check_reminders()
                
                # Check battery (every check interval)
                if self.battery_enabled:
                    self._check_battery()
                
                # Check weather less frequently (every 30 minutes)
                if self.weather_enabled:
                    self._check_weather()
                
            except Exception as e:
                print(f"[PROACTIVE] Error in monitor loop: {e}")
            
            # Sleep in small increments for responsive shutdown
            for _ in range(self.check_interval):
                if not self.running:
                    break
                time.sleep(1)
    
    def _check_reminders(self):
        """Check and announce due reminders."""
        if not self.reminder_service:
            return
        
        due_reminders = self.reminder_service.get_due_reminders()
        
        for reminder in due_reminders:
            # Speak the reminder
            alert_text = f"Reminder: {reminder.text}"
            print(f"[PROACTIVE] {alert_text}")
            
            try:
                self.speak(alert_text)
            except Exception as e:
                print(f"[PROACTIVE] Error speaking reminder: {e}")
            
            # Mark as spoken
            self.reminder_service.mark_spoken(reminder.id)
    
    def _check_battery(self):
        """Check battery level and announce warnings."""
        try:
            battery = psutil.sensors_battery()
            
            if battery is None:
                return  # No battery (desktop)
            
            percent = battery.percent
            plugged = battery.power_plugged
            
            # Announce when plugged in (state change)
            if self._last_plugged_state is not None:
                if plugged and not self._last_plugged_state:
                    # Just plugged in
                    self.speak(f"Charging started. Battery at {percent}%.")
                    # Reset low battery alerts since we're now charging
                    self.state.battery_alerts_fired.clear()
                elif not plugged and self._last_plugged_state:
                    # Just unplugged
                    self.speak(f"Power disconnected. Battery at {percent}%.")
            
            self._last_plugged_state = plugged
            
            # Low battery warnings (only when not plugged in)
            if not plugged:
                for threshold in sorted(self.battery_thresholds, reverse=True):
                    if percent <= threshold and threshold not in self.state.battery_alerts_fired:
                        self.state.battery_alerts_fired.add(threshold)
                        
                        if threshold <= 5:
                            urgency = "Critical"
                            message = f"Battery critically low at {percent}%. Please plug in immediately!"
                        elif threshold <= 10:
                            urgency = "Warning"
                            message = f"Battery very low at {percent}%. Please plug in soon."
                        else:
                            urgency = "Notice"
                            message = f"Battery at {percent}%. Consider plugging in."
                        
                        print(f"[PROACTIVE] {urgency}: {message}")
                        self.speak(message)
                        break  # Only one alert per check
            
            # Clear alerts if battery recovered (e.g., plugged in and charged)
            if percent > max(self.battery_thresholds):
                self.state.battery_alerts_fired.clear()
                
        except Exception as e:
            print(f"[PROACTIVE] Battery check error: {e}")
    
    def _check_weather(self):
        """Check weather and announce extreme conditions."""
        # Only check every 30 minutes
        now = datetime.now()
        if self.state.last_weather_check:
            if (now - self.state.last_weather_check).total_seconds() < 1800:  # 30 min
                return
        
        self.state.last_weather_check = now
        
        if not self.weather_service:
            return
        
        try:
            result = self.weather_service.get_weather()
            
            if not result.success or not result.data:
                return
            
            temp = result.data.get("main", {}).get("temp", 20)
            description = result.data.get("weather", [{}])[0].get("main", "").lower()
            city = result.data.get("name", config.DEFAULT_CITY)
            
            alerts = []
            
            # Temperature alerts
            if temp >= self.temp_high:
                alerts.append(f"Extreme heat warning! It's {temp:.0f} degrees in {city}. Stay hydrated and avoid going outside.")
            elif temp <= self.temp_low:
                alerts.append(f"Cold weather alert. It's only {temp:.0f} degrees in {city}. Bundle up if going out.")
            
            # Weather condition alerts
            if "rain" in description or "storm" in description or "thunder" in description:
                alerts.append(f"Weather alert: {description} expected in {city}. Consider taking an umbrella.")
            elif "snow" in description:
                alerts.append(f"Snow alert in {city}. Roads may be slippery.")
            
            # Announce alerts (limit frequency)
            if alerts and (not self.state.last_weather_alert or 
                          (now - self.state.last_weather_alert).total_seconds() > 3600):  # 1 hour
                self.state.last_weather_alert = now
                for alert in alerts:
                    print(f"[PROACTIVE] Weather: {alert}")
                    self.speak(alert)
                    time.sleep(1)  # Brief pause between alerts
                    
        except Exception as e:
            print(f"[PROACTIVE] Weather check error: {e}")
    
    def get_upcoming_reminders(self, within_minutes: int = 60) -> List[str]:
        """
        Get summary of reminders due within specified time.
        
        Args:
            within_minutes: Look ahead window in minutes
            
        Returns:
            List of reminder descriptions
        """
        if not self.reminder_service:
            return []
        
        upcoming = []
        cutoff = datetime.now() + timedelta(minutes=within_minutes)
        
        for reminder in self.reminder_service.list_reminders():
            if reminder.due_time <= cutoff:
                upcoming.append(f"{reminder.text} ({reminder.human_time()})")
        
        return upcoming
    
    def check_now(self) -> str:
        """
        Perform immediate check of all conditions.
        Returns a status summary.
        """
        status_parts = []
        
        # Battery status
        try:
            battery = psutil.sensors_battery()
            if battery:
                status = "charging" if battery.power_plugged else "on battery"
                status_parts.append(f"Battery at {battery.percent}%, {status}")
        except:
            pass
        
        # Reminder count
        if self.reminder_service:
            reminders = self.reminder_service.list_reminders()
            if reminders:
                status_parts.append(f"{len(reminders)} pending reminder{'s' if len(reminders) > 1 else ''}")
            else:
                status_parts.append("No pending reminders")
        
        # Weather
        if self.weather_service:
            try:
                result = self.weather_service.get_weather()
                if result.success and result.data:
                    temp = result.data.get("main", {}).get("temp", 0)
                    desc = result.data.get("weather", [{}])[0].get("description", "")
                    status_parts.append(f"Weather: {temp:.0f}°C, {desc}")
            except:
                pass
        
        return ". ".join(status_parts) if status_parts else "All systems normal."


# Singleton instance for easy access
_monitor_instance: Optional[ProactiveMonitor] = None


def get_proactive_monitor() -> Optional[ProactiveMonitor]:
    """Get the global proactive monitor instance."""
    return _monitor_instance


def init_proactive_monitor(
    speak_callback: Callable[[str], None],
    reminder_service=None,
    weather_service=None
) -> ProactiveMonitor:
    """
    Initialize and return the global proactive monitor.
    
    Args:
        speak_callback: Function to speak alerts
        reminder_service: Optional ReminderService instance
        weather_service: Optional WeatherService instance
        
    Returns:
        Initialized ProactiveMonitor instance
    """
    global _monitor_instance
    
    _monitor_instance = ProactiveMonitor(
        speak_callback=speak_callback,
        reminder_service=reminder_service,
        weather_service=weather_service
    )
    
    return _monitor_instance


# Quick test
if __name__ == "__main__":
    def mock_speak(text):
        print(f"[SPEAK] {text}")
    
    print("=== Proactive Monitor Test ===")
    
    monitor = ProactiveMonitor(speak_callback=mock_speak)
    
    print("\n=== Immediate Status Check ===")
    status = monitor.check_now()
    print(status)
    
    print("\n=== Battery Check ===")
    monitor._check_battery()
    
    print("\nTest complete!")
