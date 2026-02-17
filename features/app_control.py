"""
Application Control - Open and close applications via voice
"""
import subprocess
import os
import psutil
from typing import Optional
from core.command_parser import CommandResult


class AppController:
    """Control applications on Windows via voice commands."""
    
    # Common application mappings
    APP_ALIASES = {
        # Browsers
        "chrome": ["chrome", "google chrome", "google"],
        "firefox": ["firefox", "mozilla"],
        "edge": ["edge", "microsoft edge"],
        
        # Productivity
        "notepad": ["notepad", "text editor", "notes"],
        "word": ["word", "microsoft word", "ms word"],
        "excel": ["excel", "microsoft excel", "spreadsheet"],
        "powerpoint": ["powerpoint", "ppt", "presentation"],
        
        # System
        "calculator": ["calc", "calculator"],
        "explorer": ["explorer", "file explorer", "files", "my computer"],
        "cmd": ["cmd", "command prompt", "terminal", "command line"],
        "powershell": ["powershell", "power shell"],
        "settings": ["settings", "system settings", "control panel"],
        "task manager": ["task manager", "taskmanager"],
        
        # Media
        "spotify": ["spotify", "music"],
        "vlc": ["vlc", "vlc player", "media player"],
        
        # Development
        "vscode": ["vscode", "vs code", "code", "visual studio code"],
        
        # Communication
        "teams": ["teams", "microsoft teams"],
        "discord": ["discord"],
        "whatsapp": ["whatsapp"],
    }
    
    # Windows command mappings
    APP_COMMANDS = {
        "chrome": "start chrome",
        "firefox": "start firefox",
        "edge": "start msedge",
        "notepad": "notepad",
        "calculator": "calc",
        "explorer": "explorer",
        "cmd": "start cmd",
        "powershell": "start powershell",
        "settings": "start ms-settings:",
        "task manager": "taskmgr",
        "word": "start winword",
        "excel": "start excel",
        "powerpoint": "start powerpnt",
        "spotify": "start spotify:",
        "vlc": "start vlc",
        "vscode": "code",
        "teams": "start msteams:",
        "discord": "start discord:",
        "whatsapp": "start whatsapp:",
    }
    
    def __init__(self):
        """Initialize the application controller."""
        pass
    
    def _find_app(self, query: str) -> Optional[str]:
        """
        Find the application name from a query.
        
        Args:
            query: User's query (e.g., "chrome", "google chrome")
            
        Returns:
            Standardized app name or None
        """
        query_lower = query.lower().strip()
        
        # Direct match in commands
        if query_lower in self.APP_COMMANDS:
            return query_lower
        
        # Check aliases
        for app_name, aliases in self.APP_ALIASES.items():
            for alias in aliases:
                if alias in query_lower or query_lower in alias:
                    return app_name
        
        return None
    
    def open_app(self, params: str, full_text: str) -> CommandResult:
        """
        Open an application.
        
        Args:
            params: Application name/alias
            full_text: Full command text
            
        Returns:
            CommandResult indicating success/failure
        """
        # Clean up the params
        app_query = params.strip().lower()
        
        # Remove common words
        for word in ["please", "the", "app", "application", "program"]:
            app_query = app_query.replace(word, "").strip()
        
        if not app_query:
            return CommandResult(
                success=False,
                response="Which application would you like me to open?"
            )
        
        app_name = self._find_app(app_query)
        
        if not app_name:
            # Try to open it directly
            return self._try_direct_open(app_query)
        
        command = self.APP_COMMANDS.get(app_name)
        
        if not command:
            return CommandResult(
                success=False,
                response=f"I don't know how to open {app_query}"
            )
        
        try:
            subprocess.Popen(
                command,
                shell=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL
            )
            return CommandResult(
                success=True,
                response=f"Opening {app_name}"
            )
        except Exception as e:
            return CommandResult(
                success=False,
                response=f"Failed to open {app_name}: {str(e)}"
            )
    
    def _try_direct_open(self, app_name: str) -> CommandResult:
        """Try to open an application directly by name."""
        try:
            subprocess.Popen(
                f"start {app_name}",
                shell=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL
            )
            return CommandResult(
                success=True,
                response=f"Trying to open {app_name}"
            )
        except Exception:
            return CommandResult(
                success=False,
                response=f"I couldn't find an application called {app_name}"
            )
    
    def close_app(self, params: str, full_text: str) -> CommandResult:
        """
        Close an application.
        
        Args:
            params: Application name/alias
            full_text: Full command text
            
        Returns:
            CommandResult indicating success/failure
        """
        app_query = params.strip().lower()
        
        # Remove common words
        for word in ["please", "the", "app", "application", "program"]:
            app_query = app_query.replace(word, "").strip()
        
        if not app_query:
            return CommandResult(
                success=False,
                response="Which application would you like me to close?"
            )
        
        # Find processes to kill
        process_names = self._get_process_names(app_query)
        
        if not process_names:
            return CommandResult(
                success=False,
                response=f"I couldn't find {app_query} running"
            )
        
        killed = False
        for proc in psutil.process_iter(['name', 'pid']):
            try:
                proc_name = proc.info['name'].lower()
                for target in process_names:
                    if target in proc_name:
                        proc.terminate()
                        killed = True
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue
        
        if killed:
            return CommandResult(
                success=True,
                response=f"Closed {app_query}"
            )
        else:
            return CommandResult(
                success=False,
                response=f"Couldn't close {app_query}. It may not be running."
            )
    
    def _get_process_names(self, app_query: str) -> list:
        """Get possible process names for an application."""
        process_map = {
            "chrome": ["chrome.exe"],
            "firefox": ["firefox.exe"],
            "edge": ["msedge.exe"],
            "notepad": ["notepad.exe"],
            "calculator": ["calculator.exe", "calc.exe"],
            "explorer": ["explorer.exe"],
            "spotify": ["spotify.exe"],
            "vscode": ["code.exe"],
            "word": ["winword.exe"],
            "excel": ["excel.exe"],
            "powerpoint": ["powerpnt.exe"],
            "teams": ["teams.exe"],
            "discord": ["discord.exe"],
            "vlc": ["vlc.exe"],
        }
        
        # Check aliases first
        app_name = self._find_app(app_query)
        if app_name and app_name in process_map:
            return process_map[app_name]
        
        # Try direct match
        return [f"{app_query}.exe"]


# Quick test
if __name__ == "__main__":
    controller = AppController()
    
    # Test app finding
    test_queries = ["chrome", "google", "notepad", "vs code", "spotify"]
    for q in test_queries:
        app = controller._find_app(q)
        print(f"'{q}' -> {app}")
