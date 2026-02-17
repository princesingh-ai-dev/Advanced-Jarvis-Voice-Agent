"""
Command Parser - Intent recognition and command routing
"""
import re
from typing import Callable, Optional, Any
from dataclasses import dataclass


@dataclass
class CommandResult:
    """Result of a command execution."""
    success: bool
    response: str
    data: Any = None


class CommandParser:
    """
    Parse voice commands and route to appropriate handlers.
    Uses keyword matching for reliable intent recognition.
    """
    
    def __init__(self):
        """Initialize the command parser with command patterns."""
        self.commands = {}
        self.fallback_handler = None
        self._register_default_patterns()
    
    def _register_default_patterns(self):
        """Register default command patterns."""
        # Command patterns: (keywords, intent_name)
        self.patterns = {
            # App Control
            "open_app": ["open", "launch", "start", "run"],
            "close_app": ["close", "exit", "quit", "terminate", "kill"],
            
            # System Control
            "volume_up": ["increase volume", "volume up", "louder", "raise volume"],
            "volume_down": ["decrease volume", "volume down", "quieter", "lower volume"],
            "set_volume": ["set volume to", "volume to", "volume at"],
            "mute": ["mute", "silence", "quiet"],
            "unmute": ["unmute", "unsilence"],
            "brightness_up": ["increase brightness", "brightness up", "brighter"],
            "brightness_down": ["decrease brightness", "brightness down", "dimmer"],
            "set_brightness": ["set brightness to", "brightness to", "brightness at"],
            
            # System Info
            "battery": ["battery", "battery status", "power level", "charge"],
            "system_info": ["system info", "system status", "performance", "cpu", "memory", "ram"],
            "temperature": ["temperature", "cpu temp", "how hot"],
            
            # Web & Media
            "youtube": ["play on youtube", "youtube", "play song", "play music", "play video"],
            "search": ["search for", "search", "google", "look up", "find"],
            
            # Information
            "weather": ["weather", "temperature outside", "forecast", "how's the weather"],
            "news": ["news", "headlines", "what's happening", "latest news"],
            "ai_tools": ["ai tools", "trending ai", "artificial intelligence tools", "ai trends"],
            
            # Assistant Control
            "stop": ["stop", "cancel", "never mind", "forget it"],
            "help": ["help", "what can you do", "commands", "capabilities"],
            "goodbye": ["goodbye", "bye", "exit jarvis", "quit jarvis", "shutdown"],
            "time": ["what time", "current time", "time now", "what's the time"],
            "date": ["what date", "today's date", "what day", "current date"],
            "clear_memory": ["clear memory", "forget everything", "reset memory", "clear conversation"],
            "change_voice": ["change voice", "switch voice", "different voice", "voice to"],
            
            # Reminders & Alerts
            "set_reminder": ["remind me", "set reminder", "set a reminder", "reminder for", "remind me to", "remind me in"],
            "list_reminders": ["list reminders", "my reminders", "show reminders", "what are my reminders", "pending reminders"],
            "delete_reminder": ["delete reminder", "remove reminder", "cancel reminder", "clear reminder", "delete all reminders"],
            "check_alerts": ["check alerts", "status check", "system status", "check status", "alert status"],
            
            # Vision / Camera Commands
            "vision_objects": ["what do you see", "look around", "what's in front", "identify objects", "what objects"],
            "vision_faces": ["who is there", "analyze face", "who do you see", "identify person", "analyze faces"],
            "vision_ocr": ["read this", "what does it say", "read text", "ocr", "scan text"],
            "vision_full": ["analyze everything", "full scan", "vision scan", "complete analysis", "take a look"],
            
            # Vision LLM Commands (Llama 3.2 Vision)
            "vision_llm_camera": ["what can you see", "look at me", "see me", "describe what you see"],
            "vision_llm_screen": ["what's on my screen", "analyze my screen", "look at my screen", "describe my screen", "screen analysis"],
            "vision_llm_image": ["analyze this image", "describe this image", "what's in this picture"],
            
            # Macros
            "create_macro": ["create macro", "new macro", "add macro", "record macro"],
            "run_macro": ["run macro", "execute macro", "run good morning", "run work mode", "run sleep mode", "run system check"],
            "list_macros": ["list macros", "show macros", "my macros", "what macros"],
            "delete_macro": ["delete macro", "remove macro", "clear macro"],
            "save_macro": ["save macro", "done recording", "finish recording", "stop recording"],
            "cancel_macro": ["cancel macro", "cancel recording", "abort macro"],
            
            # Clipboard AI
            "clipboard_read": ["what did i copy", "clipboard", "read clipboard", "my clipboard", "show clipboard"],
            "clipboard_summarize": ["summarize clipboard", "summarize my clipboard", "sum up clipboard"],
            "clipboard_translate": ["translate clipboard", "translate my clipboard"],
            "clipboard_explain": ["explain clipboard", "explain my clipboard", "what does clipboard mean", "explain what i copied"],
            "clipboard_fix": ["fix clipboard", "fix clipboard code", "fix my code", "debug clipboard"],
            
            # Enhanced Vision
            "vision_error": ["read error", "explain error", "what's this error", "analyze error", "read this error"],
            "vision_help_ui": ["help me with this", "guide me", "help with this screen", "help with form"],
            "vision_identify": ["what app is this", "what program", "identify app", "what application"],
            "vision_find": ["find button", "find the", "locate button", "where is the"],
            "vision_read_text": ["read screen text", "read everything", "extract text", "read the screen"],
            
            # File Search
            "file_search": ["find file", "find my", "search for file", "locate file", "find pdf", "find python", "find document", "find image"],
            "file_recent": ["find recent", "recent files", "files from today", "latest files", "new files"],
            "file_open": ["open file", "open the file", "launch file"],
            
            # Voice Authentication
            "voice_enroll": ["enroll my voice", "register my voice", "add my voice", "save my voice"],
            "voice_verify": ["verify my voice", "check my voice", "authenticate voice"],
            "voice_who": ["who am i", "identify me", "recognize me"],
            
            # Workflows
            "workflow_create": ["create workflow", "new workflow", "build workflow"],
            "workflow_run": ["run workflow", "execute workflow", "start workflow", "run morning routine", "run work mode", "run sleep mode", "run system check", "run meeting prep", "run end my day", "end my day"],
            "workflow_list": ["list workflows", "show workflows", "my workflows", "what workflows"],
            "workflow_delete": ["delete workflow", "remove workflow"],
            "workflow_done": ["done", "finish workflow", "save workflow"],
            
            # UI Automation
            "ui_click": ["click", "click on", "click the", "click button", "tap"],
            "ui_type": ["type", "write", "enter text", "type text"],
            "ui_press": ["press", "press key", "hit", "push"],
            "ui_scroll": ["scroll", "scroll up", "scroll down", "page up", "page down"],
            "ui_move": ["move mouse", "move cursor", "position mouse"],
            "ui_hotkey": ["hotkey", "copy", "paste", "cut", "undo", "save", "select all", "ctrl"],
            
            # Long-term Memory
            "memory_remember": ["remember", "remember that", "don't forget", "save this", "note that"],
            "memory_recall": ["what do you remember", "recall", "what do you know about", "tell me about"],
            "memory_forget": ["forget", "forget about", "delete memory", "remove memory"],
            "memory_list": ["list memories", "show memories", "my memories", "what have you remembered"],
            
            # Calendar
            "calendar_today": ["my schedule today", "what's my schedule", "today's events", "calendar today", "what do i have today"],
            "calendar_next": ["next meeting", "next event", "upcoming meeting", "what's next"],
            "calendar_add": ["add meeting", "add event", "schedule meeting", "create event", "add to calendar"],
            "calendar_upcoming": ["my schedule this week", "upcoming events", "this week's events", "schedule this week"],
            "calendar_free": ["am i free", "check availability", "am i busy", "do i have time"],
        }
    
    def register_handler(self, intent: str, handler: Callable):
        """
        Register a handler function for an intent.
        
        Args:
            intent: Intent name (e.g., "open_app")
            handler: Function to call when intent is matched
        """
        self.commands[intent] = handler
    
    def set_fallback(self, handler: Callable):
        """Set fallback handler for unrecognized commands."""
        self.fallback_handler = handler
    
    def parse(self, text: str) -> tuple[str, str]:
        """
        Parse text to extract intent and parameters.
        
        Args:
            text: Input text to parse
            
        Returns:
            Tuple of (intent_name, extracted_params)
        """
        text_lower = text.lower().strip()
        
        if not text_lower:
            return ("empty", "")
        
        # Check each pattern
        for intent, keywords in self.patterns.items():
            for keyword in keywords:
                if keyword in text_lower:
                    # Extract parameters (text after the keyword)
                    idx = text_lower.find(keyword)
                    params = text[idx + len(keyword):].strip()
                    return (intent, params)
        
        # No pattern matched
        return ("unknown", text)
    
    def execute(self, text: str) -> CommandResult:
        """
        Parse and execute a command.
        
        Args:
            text: Voice command text
            
        Returns:
            CommandResult with success status and response
        """
        intent, params = self.parse(text)
        
        if intent == "empty":
            return CommandResult(
                success=False,
                response="I didn't catch that. Could you please repeat?"
            )
        
        if intent in self.commands:
            try:
                handler = self.commands[intent]
                return handler(params, text)
            except Exception as e:
                return CommandResult(
                    success=False,
                    response=f"Error executing command: {str(e)}"
                )
        
        # Use fallback handler if available
        if self.fallback_handler:
            try:
                return self.fallback_handler(text)
            except Exception as e:
                return CommandResult(
                    success=False,
                    response=f"Sorry, I encountered an error: {str(e)}"
                )
        
        return CommandResult(
            success=False,
            response=f"I'm not sure how to handle: {text}"
        )
    
    def get_help(self) -> str:
        """Get help text listing available commands."""
        help_text = """
Here's what I can do:

🖥️ **App Control**
- "Open Chrome" / "Close Notepad"

🔊 **Volume Control**
- "Increase volume" / "Decrease volume"
- "Set volume to 50" / "Mute" / "Unmute"

💡 **Brightness Control**
- "Increase brightness" / "Decrease brightness"
- "Set brightness to 70"

📊 **System Information**
- "Battery status" / "System info" / "Temperature"

🎵 **Media**
- "Play [song] on YouTube"

🔍 **Search**
- "Search for [query]"

🌤️ **Information**
- "What's the weather" / "Tell me the news"
- "Trending AI tools"

⏰ **Utilities**
- "What time is it" / "What's the date"

🛑 **Control**
- "Stop" / "Help" / "Goodbye"
"""
        return help_text.strip()


# Quick test
if __name__ == "__main__":
    parser = CommandParser()
    
    test_commands = [
        "open chrome",
        "play shape of you on youtube",
        "what's the weather in delhi",
        "increase volume",
        "set brightness to 50",
        "tell me the news",
        "search for python tutorials",
        "battery status",
    ]
    
    for cmd in test_commands:
        intent, params = parser.parse(cmd)
        print(f"'{cmd}' -> Intent: {intent}, Params: {params}")
