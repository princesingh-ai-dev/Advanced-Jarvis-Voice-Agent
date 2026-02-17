"""
Weather Service - Get current weather using OpenWeatherMap API (free)
"""
import requests
from typing import Optional
from core.command_parser import CommandResult
import config


class WeatherService:
    """Get weather information using OpenWeatherMap API."""
    
    BASE_URL = "https://api.openweathermap.org/data/2.5/weather"
    
    def __init__(self, api_key: str = None):
        """
        Initialize weather service.
        
        Args:
            api_key: OpenWeatherMap API key (free tier)
        """
        self.api_key = api_key or config.WEATHER_API_KEY
    
    def get_weather(self, params: str = "", full_text: str = "") -> CommandResult:
        """
        Get current weather for a city.
        
        Args:
            params: City name (optional, uses default if not provided)
            full_text: Full command text
            
        Returns:
            CommandResult with weather information
        """
        # Extract city from params or use default
        city = self._extract_city(params, full_text)
        
        if not city:
            city = config.DEFAULT_CITY
        
        if not self.api_key:
            return CommandResult(
                success=False,
                response="Weather service is not configured. Please add your OpenWeatherMap API key to the .env file."
            )
        
        try:
            response = requests.get(
                self.BASE_URL,
                params={
                    "q": city,
                    "appid": self.api_key,
                    "units": "metric"  # Celsius
                },
                timeout=10
            )
            
            if response.status_code == 401:
                return CommandResult(
                    success=False,
                    response="Invalid weather API key. Please check your OpenWeatherMap API key."
                )
            
            if response.status_code == 404:
                return CommandResult(
                    success=False,
                    response=f"Could not find weather data for {city}. Please try a different city name."
                )
            
            response.raise_for_status()
            data = response.json()
            
            # Parse weather data
            temp = data["main"]["temp"]
            feels_like = data["main"]["feels_like"]
            humidity = data["main"]["humidity"]
            description = data["weather"][0]["description"]
            city_name = data["name"]
            country = data["sys"]["country"]
            
            # Wind info
            wind_speed = data["wind"]["speed"] * 3.6  # Convert m/s to km/h
            
            weather_response = (
                f"The weather in {city_name}, {country} is currently {description}. "
                f"Temperature is {temp:.1f}°C, feels like {feels_like:.1f}°C. "
                f"Humidity is at {humidity}% with wind speed of {wind_speed:.1f} kilometers per hour."
            )
            
            return CommandResult(
                success=True,
                response=weather_response,
                data=data
            )
            
        except requests.exceptions.Timeout:
            return CommandResult(
                success=False,
                response="Weather service is taking too long to respond. Please try again."
            )
        except requests.exceptions.RequestException as e:
            return CommandResult(
                success=False,
                response=f"Could not fetch weather data: {str(e)}"
            )
        except Exception as e:
            return CommandResult(
                success=False,
                response=f"Error getting weather: {str(e)}"
            )
    
    def _extract_city(self, params: str, full_text: str) -> Optional[str]:
        """Extract city name from command."""
        # Common patterns: "weather in Delhi", "what's the weather in Mumbai"
        text = full_text.lower()
        
        # Remove common words to find the city
        markers = ["in", "for", "at", "of"]
        
        for marker in markers:
            if f" {marker} " in text:
                parts = text.split(f" {marker} ")
                if len(parts) > 1:
                    city = parts[-1].strip()
                    # Clean up
                    for word in ["please", "thanks", "?", "."]:
                        city = city.replace(word, "")
                    if city:
                        return city.strip().title()
        
        # Try params directly
        if params:
            params = params.strip()
            for word in ["please", "thanks", "?", "."]:
                params = params.replace(word, "")
            if params:
                return params.title()
        
        return None


# Quick test
if __name__ == "__main__":
    weather = WeatherService()
    
    # Test with default city
    result = weather.get_weather()
    print(result.response)
