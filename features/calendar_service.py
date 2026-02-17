"""
Calendar Service - Google Calendar integration with voice commands.
Read, create, and manage calendar events with natural language.
"""
import os
import re
from pathlib import Path
from typing import Optional, List, Dict, Any
from datetime import datetime, timedelta
from core.command_parser import CommandResult

# Google Calendar API
try:
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    from google.auth.transport.requests import Request
    from googleapiclient.discovery import build
    import pickle
    GOOGLE_API_AVAILABLE = True
except ImportError:
    GOOGLE_API_AVAILABLE = False
    print("[WARN] Google API not available. Install with: pip install google-api-python-client google-auth-oauthlib")


class CalendarService:
    """
    Google Calendar integration with voice commands.
    
    Features:
    - Read today's events, upcoming meetings
    - Create events with natural language
    - Check availability
    - Quick lookups (next meeting, free slots)
    """
    
    # OAuth scopes
    SCOPES = ['https://www.googleapis.com/auth/calendar']
    
    def __init__(self, credentials_path: str = None, token_path: str = None):
        """
        Initialize calendar service.
        
        Args:
            credentials_path: Path to credentials.json from Google Cloud
            token_path: Path to store auth token
        """
        project_root = Path(__file__).parent.parent
        
        if credentials_path is None:
            credentials_path = project_root / "credentials.json"
        if token_path is None:
            token_path = project_root / "memory_data" / "calendar_token.pickle"
        
        self.credentials_path = Path(credentials_path)
        self.token_path = Path(token_path)
        self.token_path.parent.mkdir(parents=True, exist_ok=True)
        
        self.enabled = GOOGLE_API_AVAILABLE
        self.service = None
        self.authenticated = False
        
        if self.enabled:
            self._init_service()
        else:
            print("[WARN] Calendar service disabled - Google API not available")
    
    def _init_service(self):
        """Initialize Google Calendar API service."""
        creds = None
        
        # Load existing token
        if self.token_path.exists():
            try:
                with open(self.token_path, 'rb') as token:
                    creds = pickle.load(token)
            except Exception as e:
                print(f"[WARN] Could not load calendar token: {e}")
        
        # Refresh or get new credentials
        if creds and creds.expired and creds.refresh_token:
            try:
                creds.refresh(Request())
            except Exception:
                creds = None
        
        if not creds or not creds.valid:
            if not self.credentials_path.exists():
                print(f"[INFO] Calendar: credentials.json not found at {self.credentials_path}")
                print("[INFO] To enable: Get credentials from Google Cloud Console")
                return
            
            try:
                flow = InstalledAppFlow.from_client_secrets_file(
                    str(self.credentials_path), self.SCOPES
                )
                print("\n" + "="*60)
                print("GOOGLE CALENDAR AUTHENTICATION")
                print("If the browser does not open automatically, please check the terminal")
                print("and copy-paste the URL manually.")
                print("="*60 + "\n")
                
                creds = flow.run_local_server(port=0)
                
                # Save token
                with open(self.token_path, 'wb') as token:
                    pickle.dump(creds, token)
            except Exception as e:
                print(f"[ERROR] Calendar auth failed: {e}")
                return
        
        try:
            self.service = build('calendar', 'v3', credentials=creds)
            self.authenticated = True
            print("[OK] Calendar: Connected to Google Calendar")
        except Exception as e:
            print(f"[ERROR] Could not build calendar service: {e}")
    
    def _parse_time(self, text: str) -> Optional[datetime]:
        """Parse natural language time to datetime."""
        text_lower = text.lower().strip()
        now = datetime.now()
        
        # Relative days
        if "today" in text_lower:
            base = now
        elif "tomorrow" in text_lower:
            base = now + timedelta(days=1)
        elif "next week" in text_lower:
            base = now + timedelta(weeks=1)
        else:
            base = now
        
        # Time patterns
        time_match = re.search(r'(\d{1,2})\s*(?::(\d{2}))?\s*(am|pm)?', text_lower)
        if time_match:
            hour = int(time_match.group(1))
            minute = int(time_match.group(2)) if time_match.group(2) else 0
            period = time_match.group(3)
            
            if period == 'pm' and hour < 12:
                hour += 12
            elif period == 'am' and hour == 12:
                hour = 0
            
            return base.replace(hour=hour, minute=minute, second=0, microsecond=0)
        
        return base.replace(hour=9, minute=0, second=0, microsecond=0)
    
    def _format_event(self, event: Dict) -> str:
        """Format an event for speech."""
        summary = event.get('summary', 'Untitled')
        
        start = event.get('start', {})
        if 'dateTime' in start:
            start_time = datetime.fromisoformat(start['dateTime'].replace('Z', '+00:00'))
            time_str = start_time.strftime('%I:%M %p')
        else:
            time_str = "All day"
        
        return f"{time_str}: {summary}"
    
    def get_events_today(self) -> List[Dict]:
        """Get today's events."""
        if not self.authenticated:
            return []
        
        try:
            now = datetime.utcnow()
            today_start = now.replace(hour=0, minute=0, second=0).isoformat() + 'Z'
            today_end = now.replace(hour=23, minute=59, second=59).isoformat() + 'Z'
            
            result = self.service.events().list(
                calendarId='primary',
                timeMin=today_start,
                timeMax=today_end,
                singleEvents=True,
                orderBy='startTime'
            ).execute()
            
            return result.get('items', [])
        except Exception as e:
            print(f"[ERROR] Could not get events: {e}")
            return []
    
    def get_upcoming_events(self, days: int = 7, max_results: int = 10) -> List[Dict]:
        """Get upcoming events."""
        if not self.authenticated:
            return []
        
        try:
            now = datetime.utcnow()
            end = now + timedelta(days=days)
            
            result = self.service.events().list(
                calendarId='primary',
                timeMin=now.isoformat() + 'Z',
                timeMax=end.isoformat() + 'Z',
                maxResults=max_results,
                singleEvents=True,
                orderBy='startTime'
            ).execute()
            
            return result.get('items', [])
        except Exception as e:
            print(f"[ERROR] Could not get upcoming events: {e}")
            return []
    
    def get_next_event(self) -> Optional[Dict]:
        """Get the next upcoming event."""
        events = self.get_upcoming_events(days=7, max_results=1)
        return events[0] if events else None
    
    def create_event(self, summary: str, start_time: datetime, 
                     duration_minutes: int = 60, description: str = "") -> Optional[Dict]:
        """
        Create a new calendar event.
        
        Args:
            summary: Event title
            start_time: Start datetime
            duration_minutes: Duration in minutes
            description: Event description
            
        Returns:
            Created event or None
        """
        if not self.authenticated:
            return None
        
        try:
            end_time = start_time + timedelta(minutes=duration_minutes)
            
            event = {
                'summary': summary,
                'description': description,
                'start': {
                    'dateTime': start_time.isoformat(),
                    'timeZone': 'Asia/Kolkata',  # Indian timezone
                },
                'end': {
                    'dateTime': end_time.isoformat(),
                    'timeZone': 'Asia/Kolkata',
                },
            }
            
            result = self.service.events().insert(
                calendarId='primary', 
                body=event
            ).execute()
            
            print(f"[+] Event created: {summary}")
            return result
        except Exception as e:
            print(f"[ERROR] Could not create event: {e}")
            return None
    
    def delete_event(self, event_id: str) -> bool:
        """Delete an event by ID."""
        if not self.authenticated:
            return False
        
        try:
            self.service.events().delete(
                calendarId='primary',
                eventId=event_id
            ).execute()
            return True
        except Exception as e:
            print(f"[ERROR] Could not delete event: {e}")
            return False
    
    def check_availability(self, time: datetime) -> bool:
        """Check if a time slot is free."""
        if not self.authenticated:
            return True
        
        try:
            start = time - timedelta(minutes=30)
            end = time + timedelta(minutes=30)
            
            result = self.service.events().list(
                calendarId='primary',
                timeMin=start.isoformat() + 'Z',
                timeMax=end.isoformat() + 'Z',
                singleEvents=True
            ).execute()
            
            return len(result.get('items', [])) == 0
        except Exception:
            return True
    
    # === Command Handlers ===
    
    def handle_schedule_today(self, params: str, full_text: str) -> CommandResult:
        """Handle 'what's my schedule today' command."""
        if not self.enabled:
            return CommandResult(
                success=False,
                response="Calendar not available. Install google-api-python-client."
            )
        
        if not self.authenticated:
            return CommandResult(
                success=False,
                response="Calendar not connected. Please add credentials.json and restart."
            )
        
        events = self.get_events_today()
        
        if not events:
            return CommandResult(
                success=True,
                response="You have no events scheduled for today. Your calendar is clear!"
            )
        
        # Format events
        event_list = [self._format_event(e) for e in events[:5]]
        response = f"You have {len(events)} event(s) today: " + "; ".join(event_list)
        
        return CommandResult(
            success=True,
            response=response,
            data={"events": [e.get('summary') for e in events]}
        )
    
    def handle_next_meeting(self, params: str, full_text: str) -> CommandResult:
        """Handle 'next meeting' command."""
        if not self.authenticated:
            return CommandResult(
                success=False,
                response="Calendar not connected."
            )
        
        event = self.get_next_event()
        
        if not event:
            return CommandResult(
                success=True,
                response="No upcoming meetings."
            )
        
        formatted = self._format_event(event)
        return CommandResult(
            success=True,
            response=f"Your next meeting is {formatted}",
            data={"event": event.get('summary')}
        )
    
    def handle_add_event(self, params: str, full_text: str) -> CommandResult:
        """Handle 'add meeting/event' command."""
        if not self.authenticated:
            return CommandResult(
                success=False,
                response="Calendar not connected."
            )
        
        if not params:
            return CommandResult(
                success=False,
                response="What event should I add? Say 'add meeting [title] at [time]'"
            )
        
        # Parse event details
        params_lower = params.lower()
        
        # Try to find time
        time = self._parse_time(params)
        
        # Remove time words to get title
        title = re.sub(
            r'\b(at|on|tomorrow|today|next week|\d{1,2}(:\d{2})?\s*(am|pm)?)\b',
            '', params, flags=re.IGNORECASE
        ).strip()
        
        if not title:
            title = "Meeting"
        
        event = self.create_event(title, time)
        
        if event:
            time_str = time.strftime('%I:%M %p on %B %d')
            return CommandResult(
                success=True,
                response=f"Added '{title}' to your calendar at {time_str}",
                data={"event_id": event.get('id')}
            )
        
        return CommandResult(
            success=False,
            response="Could not create event. Please try again."
        )
    
    def handle_upcoming(self, params: str, full_text: str) -> CommandResult:
        """Handle 'my schedule this week' command."""
        if not self.authenticated:
            return CommandResult(
                success=False,
                response="Calendar not connected."
            )
        
        # Parse days
        days = 7
        if "week" in params.lower():
            days = 7
        elif "month" in params.lower():
            days = 30
        elif "tomorrow" in params.lower():
            days = 2
        
        events = self.get_upcoming_events(days=days, max_results=10)
        
        if not events:
            return CommandResult(
                success=True,
                response=f"No events in the next {days} days."
            )
        
        event_list = [self._format_event(e) for e in events[:5]]
        response = f"Upcoming events: " + "; ".join(event_list)
        
        if len(events) > 5:
            response += f" And {len(events) - 5} more."
        
        return CommandResult(
            success=True,
            response=response,
            data={"count": len(events)}
        )
    
    def handle_free_check(self, params: str, full_text: str) -> CommandResult:
        """Handle 'am I free at [time]' command."""
        if not self.authenticated:
            return CommandResult(
                success=False,
                response="Calendar not connected."
            )
        
        time = self._parse_time(params if params else full_text)
        is_free = self.check_availability(time)
        
        time_str = time.strftime('%I:%M %p')
        
        if is_free:
            return CommandResult(
                success=True,
                response=f"Yes, you're free at {time_str}."
            )
        else:
            return CommandResult(
                success=True,
                response=f"No, you have something at {time_str}."
            )


# Quick test
if __name__ == "__main__":
    cal = CalendarService()
    
    print("=== Calendar Service Test ===")
    print(f"Enabled: {cal.enabled}")
    print(f"Authenticated: {cal.authenticated}")
    
    if cal.authenticated:
        print("\nToday's events:")
        for event in cal.get_events_today():
            print(f"  - {cal._format_event(event)}")
    
    print("\nSUCCESS!")
