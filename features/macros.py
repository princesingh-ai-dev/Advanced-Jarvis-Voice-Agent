"""
Macro Service - Custom voice macros for chaining multiple commands.
Allows users to create shortcuts like "Good morning" that execute multiple actions.
"""
import os
import json
import re
from datetime import datetime
from typing import Dict, List, Optional, Any, Callable
from dataclasses import dataclass, asdict, field
from core.command_parser import CommandResult


@dataclass
class Macro:
    """A custom voice macro containing multiple commands."""
    name: str
    commands: List[str]  # List of command strings to execute
    created_at: str = ""
    description: str = ""
    is_preset: bool = False  # Built-in macros can't be deleted
    
    def __post_init__(self):
        if not self.created_at:
            self.created_at = datetime.now().isoformat()
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
    
    @classmethod
    def from_dict(cls, data: Dict) -> "Macro":
        return cls(**data)


class MacroService:
    """
    Manage voice macros with persistent storage.
    
    Features:
    - Create custom macros via voice
    - Run macros to execute multiple commands
    - Built-in preset macros
    - Persistent JSON storage
    """
    
    # Built-in preset macros
    PRESETS = {
        "good morning": Macro(
            name="good morning",
            commands=["what's the weather", "tell me the news", "what time is it"],
            description="Start your day with weather, news, and time",
            is_preset=True
        ),
        "work mode": Macro(
            name="work mode",
            commands=["open chrome", "open vs code", "set volume to 30"],
            description="Set up your workspace",
            is_preset=True
        ),
        "sleep mode": Macro(
            name="sleep mode",
            commands=["set brightness to 10", "mute", "goodbye"],
            description="Wind down and exit",
            is_preset=True
        ),
        "system check": Macro(
            name="system check",
            commands=["battery status", "system info", "check alerts"],
            description="Full system status report",
            is_preset=True
        ),
    }
    
    def __init__(self, storage_path: str = None, command_executor: Callable = None):
        """
        Initialize macro service.
        
        Args:
            storage_path: Path to JSON file for storing macros
            command_executor: Function to execute commands (parser.execute)
        """
        if storage_path is None:
            project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            storage_dir = os.path.join(project_root, "memory_data")
            os.makedirs(storage_dir, exist_ok=True)
            storage_path = os.path.join(storage_dir, "macros.json")
        
        self.storage_path = storage_path
        self.command_executor = command_executor
        self.macros: Dict[str, Macro] = {}
        
        # Recording state for creating new macros
        self.is_recording = False
        self.recording_name = ""
        self.recorded_commands: List[str] = []
        
        self._load()
        self._init_presets()
    
    def _init_presets(self):
        """Add preset macros if they don't exist."""
        for name, macro in self.PRESETS.items():
            if name not in self.macros:
                self.macros[name] = macro
        self._save()
    
    def _load(self):
        """Load macros from storage."""
        if os.path.exists(self.storage_path):
            try:
                with open(self.storage_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    for name, macro_data in data.get("macros", {}).items():
                        self.macros[name] = Macro.from_dict(macro_data)
            except Exception as e:
                print(f"[WARN] Could not load macros: {e}")
    
    def _save(self):
        """Save macros to storage."""
        try:
            data = {
                "macros": {name: m.to_dict() for name, m in self.macros.items()}
            }
            with open(self.storage_path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
        except Exception as e:
            print(f"[WARN] Could not save macros: {e}")
    
    def set_executor(self, executor: Callable):
        """Set the command executor function."""
        self.command_executor = executor
    
    def get_macro(self, name: str) -> Optional[Macro]:
        """Get a macro by name (case-insensitive)."""
        name_lower = name.lower().strip()
        return self.macros.get(name_lower)
    
    def create_macro(self, name: str, commands: List[str], description: str = "") -> Macro:
        """Create a new macro."""
        name_lower = name.lower().strip()
        
        # Don't overwrite presets
        if name_lower in self.macros and self.macros[name_lower].is_preset:
            raise ValueError(f"Cannot overwrite built-in macro '{name}'")
        
        macro = Macro(
            name=name_lower,
            commands=commands,
            description=description
        )
        self.macros[name_lower] = macro
        self._save()
        return macro
    
    def delete_macro(self, name: str) -> bool:
        """Delete a macro by name."""
        name_lower = name.lower().strip()
        
        if name_lower not in self.macros:
            return False
        
        if self.macros[name_lower].is_preset:
            return False  # Can't delete presets
        
        del self.macros[name_lower]
        self._save()
        return True
    
    def list_macros(self) -> List[Macro]:
        """Get all macros."""
        return list(self.macros.values())
    
    def run_macro(self, name: str, speak_callback: Callable = None) -> List[CommandResult]:
        """
        Execute all commands in a macro.
        
        Args:
            name: Macro name to run
            speak_callback: Optional function to announce each step
            
        Returns:
            List of CommandResults from each command
        """
        macro = self.get_macro(name)
        if not macro:
            return []
        
        if not self.command_executor:
            print("[WARN] No command executor set for macros")
            return []
        
        results = []
        for i, cmd in enumerate(macro.commands):
            try:
                if speak_callback and i == 0:
                    speak_callback(f"Running {macro.name} macro")
                
                print(f"[MACRO] Executing: {cmd}")
                result = self.command_executor(cmd)
                results.append(result)
                
            except Exception as e:
                print(f"[MACRO] Error executing '{cmd}': {e}")
                results.append(CommandResult(
                    success=False,
                    response=f"Error: {str(e)}"
                ))
        
        return results
    
    # === Recording Mode for Voice Creation ===
    
    def start_recording(self, name: str):
        """Start recording commands for a new macro."""
        self.is_recording = True
        self.recording_name = name.lower().strip()
        self.recorded_commands = []
    
    def add_recorded_command(self, command: str):
        """Add a command to the current recording."""
        if self.is_recording:
            self.recorded_commands.append(command)
    
    def finish_recording(self, description: str = "") -> Optional[Macro]:
        """Finish recording and save the macro."""
        if not self.is_recording or not self.recorded_commands:
            self.is_recording = False
            return None
        
        macro = self.create_macro(
            self.recording_name,
            self.recorded_commands,
            description
        )
        
        self.is_recording = False
        self.recording_name = ""
        self.recorded_commands = []
        
        return macro
    
    def cancel_recording(self):
        """Cancel the current recording."""
        self.is_recording = False
        self.recording_name = ""
        self.recorded_commands = []
    
    # === Command Handlers ===
    
    def handle_create_macro(self, params: str, full_text: str) -> CommandResult:
        """Handle 'create macro' voice command."""
        # Extract macro name
        name = self._extract_macro_name(params, full_text, ["create", "new", "add", "save"])
        
        if not name:
            return CommandResult(
                success=False,
                response="Please specify a name for the macro. For example, 'create macro morning routine'."
            )
        
        # Check if already exists
        if self.get_macro(name):
            if self.get_macro(name).is_preset:
                return CommandResult(
                    success=False,
                    response=f"'{name}' is a built-in macro and cannot be modified."
                )
            return CommandResult(
                success=False,
                response=f"A macro named '{name}' already exists. Say 'delete macro {name}' first to replace it."
            )
        
        # Start recording mode
        self.start_recording(name)
        
        return CommandResult(
            success=True,
            response=f"Recording macro '{name}'. Say your commands one by one. When done, say 'save macro' or 'done recording'.",
            data={"recording": True, "name": name}
        )
    
    def handle_save_recording(self, params: str, full_text: str) -> CommandResult:
        """Handle 'save macro' or 'done recording' command."""
        if not self.is_recording:
            return CommandResult(
                success=False,
                response="No macro recording in progress. Say 'create macro [name]' to start."
            )
        
        if not self.recorded_commands:
            self.cancel_recording()
            return CommandResult(
                success=False,
                response="No commands recorded. Macro cancelled."
            )
        
        macro = self.finish_recording()
        
        commands_summary = ", ".join(macro.commands[:3])
        if len(macro.commands) > 3:
            commands_summary += f", and {len(macro.commands) - 3} more"
        
        return CommandResult(
            success=True,
            response=f"Saved macro '{macro.name}' with {len(macro.commands)} commands: {commands_summary}. Say 'run {macro.name}' to use it.",
            data=macro.to_dict()
        )
    
    def handle_cancel_recording(self, params: str, full_text: str) -> CommandResult:
        """Handle cancelling macro recording."""
        if not self.is_recording:
            return CommandResult(
                success=False,
                response="No recording in progress."
            )
        
        name = self.recording_name
        self.cancel_recording()
        
        return CommandResult(
            success=True,
            response=f"Cancelled recording of '{name}'."
        )
    
    def handle_run_macro(self, params: str, full_text: str) -> CommandResult:
        """Handle 'run macro' voice command."""
        name = self._extract_macro_name(params, full_text, ["run", "execute", "start"])
        
        if not name:
            # List available macros
            macros = self.list_macros()
            if macros:
                names = ", ".join([m.name for m in macros[:5]])
                return CommandResult(
                    success=False,
                    response=f"Please specify which macro to run. Available: {names}"
                )
            return CommandResult(
                success=False,
                response="No macros available. Say 'create macro [name]' to make one."
            )
        
        macro = self.get_macro(name)
        if not macro:
            # Try to find partial match
            for m_name in self.macros:
                if name in m_name or m_name in name:
                    macro = self.macros[m_name]
                    break
        
        if not macro:
            return CommandResult(
                success=False,
                response=f"Macro '{name}' not found. Say 'list macros' to see available macros."
            )
        
        # Run the macro
        results = self.run_macro(macro.name)
        
        # Combine responses
        responses = [r.response for r in results if r.response]
        combined = " ".join(responses)
        
        return CommandResult(
            success=True,
            response=combined if combined else f"Completed {macro.name} macro.",
            data={"macro": macro.name, "commands_run": len(results)}
        )
    
    def handle_list_macros(self, params: str = "", full_text: str = "") -> CommandResult:
        """Handle 'list macros' voice command."""
        macros = self.list_macros()
        
        if not macros:
            return CommandResult(
                success=True,
                response="You don't have any macros. Say 'create macro [name]' to make one."
            )
        
        # Separate presets and custom
        presets = [m for m in macros if m.is_preset]
        custom = [m for m in macros if not m.is_preset]
        
        response_parts = []
        
        if presets:
            preset_names = ", ".join([m.name for m in presets])
            response_parts.append(f"Built-in macros: {preset_names}")
        
        if custom:
            custom_names = ", ".join([m.name for m in custom])
            response_parts.append(f"Your macros: {custom_names}")
        
        response = ". ".join(response_parts) + ". Say 'run' followed by the name to execute."
        
        return CommandResult(
            success=True,
            response=response,
            data={"count": len(macros), "macros": [m.to_dict() for m in macros]}
        )
    
    def handle_delete_macro(self, params: str, full_text: str) -> CommandResult:
        """Handle 'delete macro' voice command."""
        name = self._extract_macro_name(params, full_text, ["delete", "remove", "clear"])
        
        if not name:
            return CommandResult(
                success=False,
                response="Please specify which macro to delete."
            )
        
        macro = self.get_macro(name)
        if not macro:
            return CommandResult(
                success=False,
                response=f"Macro '{name}' not found."
            )
        
        if macro.is_preset:
            return CommandResult(
                success=False,
                response=f"'{name}' is a built-in macro and cannot be deleted."
            )
        
        self.delete_macro(name)
        
        return CommandResult(
            success=True,
            response=f"Deleted macro '{name}'."
        )
    
    def _extract_macro_name(self, params: str, full_text: str, keywords: List[str]) -> Optional[str]:
        """Extract macro name from command text."""
        text = full_text.lower()
        
        # Remove keywords
        for kw in keywords + ["macro", "called", "named"]:
            text = text.replace(kw, "")
        
        # Clean up
        name = text.strip()
        name = re.sub(r'\s+', ' ', name)  # Normalize whitespace
        
        # Remove common filler words
        for word in ["please", "the", "a", "my"]:
            if name.startswith(word + " "):
                name = name[len(word) + 1:]
        
        return name.strip() if name.strip() else None


# Quick test
if __name__ == "__main__":
    service = MacroService()
    
    print("=== List Macros ===")
    result = service.handle_list_macros()
    print(result.response)
    
    print("\n=== Create Macro ===")
    result = service.handle_create_macro("", "create macro test routine")
    print(result.response)
    
    if service.is_recording:
        service.add_recorded_command("tell me the time")
        service.add_recorded_command("battery status")
        result = service.handle_save_recording("", "save macro")
        print(result.response)
    
    print("\n=== List Again ===")
    result = service.handle_list_macros()
    print(result.response)
