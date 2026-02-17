"""
Web Search - Search the web via voice commands
"""
import webbrowser
import urllib.parse
from core.command_parser import CommandResult


class WebSearch:
    """Perform web searches via voice commands."""
    
    SEARCH_ENGINES = {
        "google": "https://www.google.com/search?q=",
        "bing": "https://www.bing.com/search?q=",
        "duckduckgo": "https://duckduckgo.com/?q=",
    }
    
    def __init__(self, engine: str = "google"):
        """
        Initialize web search.
        
        Args:
            engine: Search engine to use (google, bing, duckduckgo)
        """
        self.engine = engine.lower()
        self.base_url = self.SEARCH_ENGINES.get(self.engine, self.SEARCH_ENGINES["google"])
    
    def search(self, params: str = "", full_text: str = "") -> CommandResult:
        """
        Perform a web search.
        
        Args:
            params: Search query
            full_text: Full command text
            
        Returns:
            CommandResult indicating success/failure
        """
        query = self._extract_query(params, full_text)
        
        if not query:
            return CommandResult(
                success=False,
                response="What would you like me to search for?"
            )
        
        try:
            encoded_query = urllib.parse.quote(query)
            search_url = f"{self.base_url}{encoded_query}"
            
            webbrowser.open(search_url)
            
            return CommandResult(
                success=True,
                response=f"Searching for {query}"
            )
            
        except Exception as e:
            return CommandResult(
                success=False,
                response=f"Could not perform search: {str(e)}"
            )
    
    def _extract_query(self, params: str, full_text: str) -> str:
        """Extract the search query from command."""
        text = full_text.lower()
        
        # Remove trigger phrases
        patterns = [
            "search for",
            "search",
            "google",
            "look up",
            "find",
            "look for",
            "what is",
            "what are",
            "who is",
            "where is",
            "when is",
            "how to",
        ]
        
        query = text
        
        for pattern in patterns:
            if query.startswith(pattern):
                query = query[len(pattern):]
            query = query.replace(pattern, " ")
        
        # Remove filler words
        for word in ["please", "can you", "could you", "the"]:
            query = query.replace(word, "")
        
        query = " ".join(query.split()).strip()
        
        # Prefer params if available
        if params and params.strip():
            return params.strip()
        
        return query


# Quick test
if __name__ == "__main__":
    search = WebSearch()
    
    test_commands = [
        ("python tutorials", "search for python tutorials"),
        ("", "google how to make pasta"),
        ("", "look up weather forecast"),
    ]
    
    for params, full_text in test_commands:
        query = search._extract_query(params, full_text)
        print(f"'{full_text}' -> Query: '{query}'")
