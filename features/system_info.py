"""
System Information - Battery, CPU, Memory, Temperature
"""
import psutil
import platform
from datetime import datetime
from core.command_parser import CommandResult


class SystemInfo:
    """Retrieve and report system information."""
    
    def __init__(self):
        """Initialize system info module."""
        pass
    
    def get_battery_status(self, params: str = "", full_text: str = "") -> CommandResult:
        """Get battery status and charging state."""
        try:
            battery = psutil.sensors_battery()
            
            if battery is None:
                return CommandResult(
                    success=True,
                    response="No battery detected. You might be on a desktop computer."
                )
            
            percent = battery.percent
            plugged = battery.power_plugged
            
            # Calculate time remaining
            if battery.secsleft == psutil.POWER_TIME_UNLIMITED:
                time_info = "charging"
            elif battery.secsleft == psutil.POWER_TIME_UNKNOWN:
                time_info = "unknown time remaining"
            else:
                hours = battery.secsleft // 3600
                minutes = (battery.secsleft % 3600) // 60
                if hours > 0:
                    time_info = f"{hours} hours and {minutes} minutes remaining"
                else:
                    time_info = f"{minutes} minutes remaining"
            
            status = "plugged in and charging" if plugged else "on battery power"
            
            response = f"Battery is at {percent}%, {status}. {time_info.capitalize()}."
            
            return CommandResult(
                success=True,
                response=response,
                data={"percent": percent, "plugged": plugged}
            )
            
        except Exception as e:
            return CommandResult(
                success=False,
                response=f"Could not get battery status: {str(e)}"
            )
    
    def get_system_info(self, params: str = "", full_text: str = "") -> CommandResult:
        """Get CPU and memory usage."""
        try:
            # CPU usage
            cpu_percent = psutil.cpu_percent(interval=1)
            cpu_count = psutil.cpu_count()
            
            # Memory usage
            memory = psutil.virtual_memory()
            mem_percent = memory.percent
            mem_used = memory.used / (1024 ** 3)  # Convert to GB
            mem_total = memory.total / (1024 ** 3)
            
            # Disk usage
            disk = psutil.disk_usage('/')
            disk_percent = disk.percent
            
            response = (
                f"CPU usage is at {cpu_percent}% across {cpu_count} cores. "
                f"Memory usage is {mem_percent}%, using {mem_used:.1f} GB out of {mem_total:.1f} GB. "
                f"Disk usage is at {disk_percent}%."
            )
            
            return CommandResult(
                success=True,
                response=response,
                data={
                    "cpu_percent": cpu_percent,
                    "cpu_count": cpu_count,
                    "mem_percent": mem_percent,
                    "disk_percent": disk_percent
                }
            )
            
        except Exception as e:
            return CommandResult(
                success=False,
                response=f"Could not get system info: {str(e)}"
            )
    
    def get_temperature(self, params: str = "", full_text: str = "") -> CommandResult:
        """Get CPU temperature (if available)."""
        try:
            # Try using WMI on Windows
            import wmi
            w = wmi.WMI(namespace="root\\wmi")
            
            temperature_info = w.MSAcpi_ThermalZoneTemperature()
            if temperature_info:
                # Temperature is in tenths of Kelvin
                temp_kelvin = temperature_info[0].CurrentTemperature / 10
                temp_celsius = temp_kelvin - 273.15
                temp_fahrenheit = (temp_celsius * 9/5) + 32
                
                response = f"CPU temperature is approximately {temp_celsius:.1f}°C or {temp_fahrenheit:.1f}°F."
                
                return CommandResult(
                    success=True,
                    response=response,
                    data={"celsius": temp_celsius}
                )
            
            return CommandResult(
                success=False,
                response="Temperature sensors not available on this system."
            )
            
        except ImportError:
            return CommandResult(
                success=False,
                response="Temperature monitoring requires WMI module. Install with: pip install wmi"
            )
        except Exception as e:
            # Temperature might not be accessible on all systems
            return CommandResult(
                success=False,
                response="Temperature information is not available on this system. This is common on many laptops."
            )
    
    def get_time(self, params: str = "", full_text: str = "") -> CommandResult:
        """Get current time."""
        now = datetime.now()
        time_str = now.strftime("%I:%M %p")
        
        return CommandResult(
            success=True,
            response=f"The current time is {time_str}"
        )
    
    def get_date(self, params: str = "", full_text: str = "") -> CommandResult:
        """Get current date."""
        now = datetime.now()
        date_str = now.strftime("%A, %B %d, %Y")
        
        return CommandResult(
            success=True,
            response=f"Today is {date_str}"
        )
    
    def get_full_status(self) -> str:
        """Get a complete system status report."""
        parts = []
        
        # Battery
        battery_result = self.get_battery_status()
        if battery_result.success:
            parts.append(battery_result.response)
        
        # System
        system_result = self.get_system_info()
        if system_result.success:
            parts.append(system_result.response)
        
        return " ".join(parts)


# Quick test
if __name__ == "__main__":
    info = SystemInfo()
    
    print("=== Battery ===")
    print(info.get_battery_status().response)
    
    print("\n=== System Info ===")
    print(info.get_system_info().response)
    
    print("\n=== Time & Date ===")
    print(info.get_time().response)
    print(info.get_date().response)
