"""
YouTube Player - Play songs/videos on YouTube via voice
"""
import webbrowser
import urllib.parse
from core.command_parser import CommandResult


class YouTubePlayer:
    """Play YouTube videos via voice commands."""
    
    YOUTUBE_SEARCH_URL = "https://www.youtube.com/results?search_query="
    YOUTUBE_WATCH_URL = "https://www.youtube.com/watch?v="
    
    def __init__(self):
        """Initialize YouTube player."""
        pass
    
    def play(self, params: str = "", full_text: str = "") -> CommandResult:
        """
        Search and play a video on YouTube.
        
        Args:
            params: Search query (song name, video title)
            full_text: Full command text
            
        Returns:
            CommandResult indicating success/failure
        """
        query = self._extract_query(params, full_text)
        
        if not query:
            return CommandResult(
                success=False,
                response="What would you like me to play on YouTube?"
            )
        
        try:
            # Try using pywhatkit for direct playback
            try:
                import pywhatkit as kit
                kit.playonyt(query)
                return CommandResult(
                    success=True,
                    response=f"Playing {query} on YouTube"
                )
            except ImportError:
                pass
            except Exception:
                pass
            
            # Fallback: Open YouTube search in browser
            encoded_query = urllib.parse.quote(query)
            search_url = f"{self.YOUTUBE_SEARCH_URL}{encoded_query}"
            
            webbrowser.open(search_url)
            
            return CommandResult(
                success=True,
                response=f"Searching for {query} on YouTube"
            )
            
        except Exception as e:
            return CommandResult(
                success=False,
                response=f"Could not play on YouTube: {str(e)}"
            )
    
    def _extract_query(self, params: str, full_text: str) -> str:
        """Extract the search query from command."""
        text = full_text.lower()
        
        # Common patterns
        patterns = [
            "play on youtube",
            "play on you tube",
            "play song",
            "play music",
            "play video",
            "youtube",
            "play",
        ]
        
        query = text
        
        # Remove trigger phrases
        for pattern in patterns:
            query = query.replace(pattern, "")
        
        # Remove filler words
        for word in ["please", "can you", "could you", "the", "a"]:
            query = query.replace(word, "")
        
        query = query.strip()
        
        # If params has content, prefer it
        if params and params.strip():
            return params.strip()
        
        return query


# Quick test
if __name__ == "__main__":
    player = YouTubePlayer()
    
    test_commands = [
        ("shape of you", "play shape of you on youtube"),
        ("", "play despacito on youtube"),
        ("", "youtube believer by imagine dragons"),
    ]
    
    for params, full_text in test_commands:
        query = player._extract_query(params, full_text)
        print(f"'{full_text}' -> Query: '{query}'")
