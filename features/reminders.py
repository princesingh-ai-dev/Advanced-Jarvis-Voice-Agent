"""
Reminder Service - Schedule and manage voice reminders with natural language parsing.
Supports: "remind me in 30 minutes to call mom", "set reminder at 3pm for meeting"
"""
import os
import json
import re
from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any
from dataclasses import dataclass, asdict
from core.command_parser import CommandResult


@dataclass
class Reminder:
    """A scheduled reminder."""
    id: int
    text: str
    due_time: datetime
    created_at: datetime
    spoken: bool = False  # Whether the reminder has been announced
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON storage."""
        return {
            "id": self.id,
            "text": self.text,
            "due_time": self.due_time.isoformat(),
            "created_at": self.created_at.isoformat(),
            "spoken": self.spoken
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Reminder":
        """Create from dictionary."""
        return cls(
            id=data["id"],
            text=data["text"],
            due_time=datetime.fromisoformat(data["due_time"]),
            created_at=datetime.fromisoformat(data["created_at"]),
            spoken=data.get("spoken", False)
        )
    
    def time_until(self) -> timedelta:
        """Get time remaining until reminder is due."""
        return self.due_time - datetime.now()
    
    def is_due(self) -> bool:
        """Check if reminder is due now."""
        return datetime.now() >= self.due_time and not self.spoken
    
    def human_time(self) -> str:
        """Get human-readable time description."""
        delta = self.time_until()
        
        if delta.total_seconds() < 0:
            return "overdue"
        
        total_minutes = int(delta.total_seconds() / 60)
        hours = total_minutes // 60
        minutes = total_minutes % 60
        
        if hours > 0:
            if minutes > 0:
                return f"in {hours} hour{'s' if hours > 1 else ''} and {minutes} minute{'s' if minutes > 1 else ''}"
            return f"in {hours} hour{'s' if hours > 1 else ''}"
        elif minutes > 0:
            return f"in {minutes} minute{'s' if minutes > 1 else ''}"
        else:
            return "now"


class ReminderService:
    """Manage scheduled reminders with persistent storage."""
    
    def __init__(self, storage_path: str = None):
        """
        Initialize reminder service.
        
        Args:
            storage_path: Path to JSON file for storing reminders
        """
        if storage_path is None:
            # Default to memory_data folder in project root
            project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            storage_dir = os.path.join(project_root, "memory_data")
            os.makedirs(storage_dir, exist_ok=True)
            storage_path = os.path.join(storage_dir, "reminders.json")
        
        self.storage_path = storage_path
        self.reminders: List[Reminder] = []
        self._next_id = 1
        self._load()
    
    def _load(self):
        """Load reminders from storage."""
        if os.path.exists(self.storage_path):
            try:
                with open(self.storage_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    self.reminders = [Reminder.from_dict(r) for r in data.get("reminders", [])]
                    self._next_id = data.get("next_id", 1)
                    
                    # Clean up old spoken reminders (older than 24 hours)
                    cutoff = datetime.now() - timedelta(hours=24)
                    self.reminders = [r for r in self.reminders 
                                      if not r.spoken or r.due_time > cutoff]
            except Exception as e:
                print(f"[WARN] Could not load reminders: {e}")
                self.reminders = []
    
    def _save(self):
        """Save reminders to storage."""
        try:
            data = {
                "reminders": [r.to_dict() for r in self.reminders],
                "next_id": self._next_id
            }
            with open(self.storage_path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
        except Exception as e:
            print(f"[WARN] Could not save reminders: {e}")
    
    def add_reminder(self, text: str, due_time: datetime) -> Reminder:
        """
        Add a new reminder.
        
        Args:
            text: Reminder text/message
            due_time: When the reminder should trigger
            
        Returns:
            The created Reminder object
        """
        reminder = Reminder(
            id=self._next_id,
            text=text,
            due_time=due_time,
            created_at=datetime.now()
        )
        self._next_id += 1
        self.reminders.append(reminder)
        self._save()
        return reminder
    
    def remove_reminder(self, reminder_id: int) -> bool:
        """
        Remove a reminder by ID.
        
        Returns:
            True if removed, False if not found
        """
        for i, r in enumerate(self.reminders):
            if r.id == reminder_id:
                del self.reminders[i]
                self._save()
                return True
        return False
    
    def get_due_reminders(self) -> List[Reminder]:
        """Get all reminders that are due now."""
        return [r for r in self.reminders if r.is_due()]
    
    def mark_spoken(self, reminder_id: int):
        """Mark a reminder as spoken/announced."""
        for r in self.reminders:
            if r.id == reminder_id:
                r.spoken = True
                self._save()
                break
    
    def get_pending_reminders(self) -> List[Reminder]:
        """Get all pending (not yet spoken) reminders."""
        return [r for r in self.reminders if not r.spoken]
    
    def list_reminders(self) -> List[Reminder]:
        """Get all active reminders sorted by due time."""
        pending = self.get_pending_reminders()
        return sorted(pending, key=lambda r: r.due_time)
    
    def parse_time(self, text: str) -> Optional[datetime]:
        """
        Parse natural language time expressions.
        
        Supports:
        - "in X minutes/hours"
        - "at X:XX pm/am"
        - "at X pm/am"
        - "tomorrow at X"
        
        Returns:
            Parsed datetime or None if unparsable
        """
        text = text.lower().strip()
        now = datetime.now()
        
        # Pattern: "in X minutes/hours/seconds"
        in_pattern = r"in\s+(\d+)\s*(minute|minutes|min|mins|hour|hours|hr|hrs|second|seconds|sec|secs)"
        match = re.search(in_pattern, text)
        if match:
            amount = int(match.group(1))
            unit = match.group(2)
            
            if "minute" in unit or "min" in unit:
                return now + timedelta(minutes=amount)
            elif "hour" in unit or "hr" in unit:
                return now + timedelta(hours=amount)
            elif "second" in unit or "sec" in unit:
                return now + timedelta(seconds=amount)
        
        # Pattern: "at X:XX pm/am" or "at X pm/am"
        at_pattern = r"at\s+(\d{1,2})(?::(\d{2}))?\s*(am|pm|a\.m\.|p\.m\.)"
        match = re.search(at_pattern, text)
        if match:
            hour = int(match.group(1))
            minute = int(match.group(2)) if match.group(2) else 0
            period = match.group(3).replace(".", "")
            
            if period == "pm" and hour < 12:
                hour += 12
            elif period == "am" and hour == 12:
                hour = 0
            
            target = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
            
            # If time has passed, assume tomorrow
            if target <= now:
                target += timedelta(days=1)
            
            # Check for "tomorrow"
            if "tomorrow" in text:
                if target.date() == now.date():
                    target += timedelta(days=1)
            
            return target
        
        # Pattern: just a number of minutes (e.g., "30 minutes")
        simple_pattern = r"(\d+)\s*(minute|minutes|min|mins|hour|hours|hr|hrs)"
        match = re.search(simple_pattern, text)
        if match:
            amount = int(match.group(1))
            unit = match.group(2)
            
            if "minute" in unit or "min" in unit:
                return now + timedelta(minutes=amount)
            elif "hour" in unit or "hr" in unit:
                return now + timedelta(hours=amount)
        
        return None
    
    def parse_reminder_text(self, full_text: str) -> tuple:
        """
        Extract reminder text and time from natural language.
        
        Examples:
        - "remind me in 30 minutes to call mom" -> ("call mom", 30min from now)
        - "set reminder at 3pm for meeting" -> ("meeting", 3pm today/tomorrow)
        
        Returns:
            Tuple of (reminder_text, due_time) or (None, None) if unparsable
        """
        text = full_text.lower()
        
        # Remove common prefixes
        prefixes = ["remind me", "set reminder", "set a reminder", "reminder", "add reminder"]
        for prefix in prefixes:
            if text.startswith(prefix):
                text = text[len(prefix):].strip()
                break
        
        # Try to find time expression
        due_time = self.parse_time(text)
        
        if due_time is None:
            return None, None
        
        # Extract the reminder content (what comes after "to" or "for")
        reminder_text = None
        
        # Pattern: "to <action>"
        to_match = re.search(r"\bto\s+(.+?)(?:\s+(?:in|at)\s+|$)", full_text, re.IGNORECASE)
        if to_match:
            reminder_text = to_match.group(1).strip()
        
        # Pattern: "for <event>"
        if not reminder_text:
            for_match = re.search(r"\bfor\s+(.+?)(?:\s+(?:in|at)\s+|$)", full_text, re.IGNORECASE)
            if for_match:
                reminder_text = for_match.group(1).strip()
        
        # Clean up reminder text
        if reminder_text:
            # Remove time expressions from the reminder text
            reminder_text = re.sub(r"\s*(in\s+\d+\s*(?:minutes?|mins?|hours?|hrs?))", "", reminder_text, flags=re.IGNORECASE)
            reminder_text = re.sub(r"\s*(at\s+\d{1,2}(?::\d{2})?\s*(?:am|pm)?)", "", reminder_text, flags=re.IGNORECASE)
            reminder_text = reminder_text.strip()
        
        # If no text found, use generic message
        if not reminder_text:
            reminder_text = "your scheduled reminder"
        
        return reminder_text, due_time

    # === Command Handlers ===
    
    def handle_set_reminder(self, params: str, full_text: str) -> CommandResult:
        """Handle 'set reminder' voice command."""
        reminder_text, due_time = self.parse_reminder_text(full_text)
        
        if due_time is None:
            return CommandResult(
                success=False,
                response="I couldn't understand when to remind you. Try saying something like 'remind me in 30 minutes to check email'."
            )
        
        reminder = self.add_reminder(reminder_text, due_time)
        
        time_str = reminder.human_time()
        return CommandResult(
            success=True,
            response=f"Got it! I'll remind you {time_str} to {reminder_text}.",
            data=reminder.to_dict()
        )
    
    def handle_list_reminders(self, params: str = "", full_text: str = "") -> CommandResult:
        """Handle 'list reminders' voice command."""
        reminders = self.list_reminders()
        
        if not reminders:
            return CommandResult(
                success=True,
                response="You don't have any reminders set."
            )
        
        if len(reminders) == 1:
            r = reminders[0]
            return CommandResult(
                success=True,
                response=f"You have one reminder: {r.text}, {r.human_time()}."
            )
        
        # Multiple reminders
        lines = []
        for i, r in enumerate(reminders[:5], 1):  # Limit to 5 for voice
            lines.append(f"Reminder {i}: {r.text}, {r.human_time()}")
        
        response = f"You have {len(reminders)} reminders. " + ". ".join(lines) + "."
        
        return CommandResult(
            success=True,
            response=response,
            data=[r.to_dict() for r in reminders]
        )
    
    def handle_delete_reminder(self, params: str, full_text: str) -> CommandResult:
        """Handle 'delete reminder' voice command."""
        # Try to extract reminder ID or index
        text = full_text.lower()
        
        # Look for a number
        match = re.search(r"(\d+)", text)
        if match:
            reminder_id = int(match.group(1))
            
            # Check if it's an index (1-based) or actual ID
            reminders = self.list_reminders()
            
            # First try as index
            if 1 <= reminder_id <= len(reminders):
                actual_reminder = reminders[reminder_id - 1]
                if self.remove_reminder(actual_reminder.id):
                    return CommandResult(
                        success=True,
                        response=f"Deleted reminder: {actual_reminder.text}."
                    )
            
            # Then try as actual ID
            if self.remove_reminder(reminder_id):
                return CommandResult(
                    success=True,
                    response=f"Reminder {reminder_id} has been deleted."
                )
        
        # Delete all
        if "all" in text:
            count = len(self.reminders)
            self.reminders = []
            self._save()
            return CommandResult(
                success=True,
                response=f"Deleted all {count} reminders."
            )
        
        return CommandResult(
            success=False,
            response="Please specify which reminder to delete. Say 'delete reminder 1' or 'delete all reminders'."
        )


# Quick test
if __name__ == "__main__":
    service = ReminderService()
    
    # Test parsing
    test_phrases = [
        "remind me in 30 minutes to call mom",
        "set reminder at 3pm for the meeting",
        "remind me in 2 hours to take a break",
        "set a reminder in 1 minute to test this"
    ]
    
    print("=== Time Parsing Test ===")
    for phrase in test_phrases:
        text, time = service.parse_reminder_text(phrase)
        print(f"'{phrase}'")
        print(f"  -> Text: {text}")
        print(f"  -> Time: {time}")
        print()
    
    # Test adding reminder
    print("=== Add Reminder Test ===")
    result = service.handle_set_reminder("", "remind me in 1 minute to test the system")
    print(result.response)
    
    print("\n=== List Reminders ===")
    result = service.handle_list_reminders()
    print(result.response)
