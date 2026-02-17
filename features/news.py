"""
News Service - Get top headlines using free news APIs
Uses Google News RSS as primary source (always free and reliable)
"""
import requests
from typing import List, Dict, Optional
from core.command_parser import CommandResult
import config


class NewsService:
    """Get news headlines using free news APIs."""
    
    # NewsAPI endpoints (secondary)
    NEWSAPI_URL = "https://newsapi.org/v2/top-headlines"
    
    # Google News RSS URLs (primary - always free and reliable)
    GOOGLE_NEWS_RSS = {
        "general": "https://news.google.com/rss?hl=en-IN&gl=IN&ceid=IN:en",
        "technology": "https://news.google.com/rss/topics/CAAqJggKIiBDQkFTRWdvSUwyMHZNRGRqTVhZU0FtVnVHZ0pKVGlnQVAB?hl=en-IN&gl=IN&ceid=IN:en",
        "sports": "https://news.google.com/rss/topics/CAAqJggKIiBDQkFTRWdvSUwyMHZNRFp1ZEdvU0FtVnVHZ0pKVGlnQVAB?hl=en-IN&gl=IN&ceid=IN:en",
        "business": "https://news.google.com/rss/topics/CAAqJggKIiBDQkFTRWdvSUwyMHZNRGx6TVdZU0FtVnVHZ0pKVGlnQVAB?hl=en-IN&gl=IN&ceid=IN:en",
        "entertainment": "https://news.google.com/rss/topics/CAAqJggKIiBDQkFTRWdvSUwyMHZNREpxYW5RU0FtVnVHZ0pKVGlnQVAB?hl=en-IN&gl=IN&ceid=IN:en",
        "health": "https://news.google.com/rss/topics/CAAqIQgKIhtDQkFTRGdvSUwyMHZNR3QwTlRFU0FtVnVLQUFQAQ?hl=en-IN&gl=IN&ceid=IN:en",
        "science": "https://news.google.com/rss/topics/CAAqJggKIiBDQkFTRWdvSUwyMHZNRFp0Y1RjU0FtVnVHZ0pKVGlnQVAB?hl=en-IN&gl=IN&ceid=IN:en",
    }
    
    def __init__(self, api_key: str = None):
        """
        Initialize news service.
        
        Args:
            api_key: NewsAPI key (optional, for secondary source)
        """
        self.api_key = api_key or config.NEWS_API_KEY
    
    def get_news(self, params: str = "", full_text: str = "") -> CommandResult:
        """
        Get top news headlines.
        
        Args:
            params: Optional category (tech, sports, business, etc.)
            full_text: Full command text
            
        Returns:
            CommandResult with news headlines
        """
        category = self._extract_category(params, full_text)
        
        # Try Google News RSS first (always free and reliable)
        result = self._get_google_news(category)
        
        if result.success:
            return result
        
        # Fallback to NewsAPI if Google News fails and we have an API key
        if self.api_key:
            result = self._get_newsapi_headlines(category)
            if result.success:
                return result
        
        # Final fallback message
        return CommandResult(
            success=False,
            response="I couldn't fetch the news right now. Please check your internet connection and try again."
        )
    
    def _get_google_news(self, category: str = None) -> CommandResult:
        """Get headlines from Google News RSS (primary, always free)."""
        try:
            from bs4 import BeautifulSoup
            
            # Select appropriate RSS feed based on category
            if category and category in self.GOOGLE_NEWS_RSS:
                rss_url = self.GOOGLE_NEWS_RSS[category]
            else:
                rss_url = self.GOOGLE_NEWS_RSS["general"]
            
            response = requests.get(
                rss_url,
                timeout=10,
                headers={
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
                }
            )
            response.raise_for_status()
            
            soup = BeautifulSoup(response.content, 'xml')
            items = soup.find_all('item', limit=5)
            
            if not items:
                return CommandResult(
                    success=False,
                    response="No news items found in RSS feed."
                )
            
            headlines = []
            for i, item in enumerate(items, 1):
                title = item.find('title')
                if title:
                    # Clean up the title text
                    title_text = title.text.strip()
                    # Remove source suffix if present (e.g., " - The Times of India")
                    if " - " in title_text:
                        title_text = title_text.rsplit(" - ", 1)[0]
                    headlines.append(f"{i}. {title_text}")
            
            if not headlines:
                return CommandResult(
                    success=False,
                    response="Could not parse news headlines."
                )
            
            category_text = f" in {category}" if category else ""
            news_text = f"Here are the top headlines{category_text}: " + " ... ".join(headlines)
            
            return CommandResult(
                success=True,
                response=news_text
            )
            
        except ImportError:
            return CommandResult(
                success=False,
                response="BeautifulSoup is not installed. Please install it with: pip install beautifulsoup4 lxml"
            )
        except requests.exceptions.RequestException as e:
            print(f"[NEWS] Google News RSS error: {e}")
            return CommandResult(
                success=False,
                response=f"Could not connect to news service."
            )
        except Exception as e:
            print(f"[NEWS] Unexpected error: {e}")
            return CommandResult(
                success=False,
                response="An error occurred while fetching news."
            )
    
    def _get_newsapi_headlines(self, category: str = None) -> CommandResult:
        """Get headlines from NewsAPI (secondary source)."""
        try:
            params = {
                "apiKey": self.api_key,
                "country": "in",  # India
                "pageSize": 5
            }
            
            if category:
                params["category"] = category
            
            response = requests.get(
                self.NEWSAPI_URL,
                params=params,
                timeout=10
            )
            
            if response.status_code == 401:
                return CommandResult(
                    success=False,
                    response="Invalid news API key."
                )
            
            response.raise_for_status()
            data = response.json()
            
            articles = data.get("articles", [])
            
            if not articles:
                return CommandResult(
                    success=False,
                    response="No articles from NewsAPI."
                )
            
            # Format headlines
            headlines = []
            for i, article in enumerate(articles[:5], 1):
                title = article.get("title", "No title")
                # Clean up title (remove source suffix like " - CNN")
                if " - " in title:
                    title = title.rsplit(" - ", 1)[0]
                headlines.append(f"{i}. {title}")
            
            category_text = f" in {category}" if category else ""
            news_text = f"Here are the top headlines{category_text}: " + " ... ".join(headlines)
            
            return CommandResult(
                success=True,
                response=news_text,
                data=articles
            )
            
        except requests.exceptions.RequestException as e:
            return CommandResult(
                success=False,
                response=f"Could not fetch news from NewsAPI."
            )
    
    def _extract_category(self, params: str, full_text: str) -> Optional[str]:
        """Extract news category from command."""
        text = (params + " " + full_text).lower()
        
        categories = {
            "technology": ["tech", "technology", "gadgets", "software", "ai", "artificial intelligence"],
            "sports": ["sports", "cricket", "football", "game", "match", "ipl"],
            "business": ["business", "finance", "market", "economy", "stock", "stocks"],
            "entertainment": ["entertainment", "movies", "bollywood", "celebrity", "film"],
            "health": ["health", "medical", "covid", "wellness", "medicine"],
            "science": ["science", "research", "discovery", "space", "nasa"],
        }
        
        for category, keywords in categories.items():
            for keyword in keywords:
                if keyword in text:
                    return category
        
        return None  # General news


# Quick test
if __name__ == "__main__":
    news = NewsService()
    result = news.get_news()
    print(f"Success: {result.success}")
    print(f"Response: {result.response}")
