"""
Jarvis Voice Assistant - Configuration
Enhanced Edition with LLM, GUI, Wake Word, and more
"""
import os
from dotenv import load_dotenv

load_dotenv()

# === ASSISTANT SETTINGS ===
ASSISTANT_NAME = "Jarvis"
WAKE_WORD = "hello jarvis"
WAKE_WORD_ENABLED = True  # Wake word detection enabled

# === SPEECH-TO-TEXT SETTINGS ===
# Using 'small.en' model for best speed/accuracy balance on GPU
# Options: tiny, base, small, small.en, medium, large (most accurate)
# Note: small.en is English-only but more accurate than 'small' for English
WHISPER_MODEL = "small.en"
WHISPER_DEVICE = "cuda"  # GPU acceleration (RTX 2050)
WHISPER_COMPUTE_TYPE = "float16"  # Best for GPU

# === TEXT-TO-SPEECH SETTINGS ===
# Kokoro TTS (Fast, Local) - Used by default
# American Male: am_adam, am_michael, am_echo, am_eric, am_fenrir, am_liam, am_onyx
# American Female: af_heart, af_bella, af_nicole, af_sarah, af_sky
# British Male: bm_george, bm_lewis, bm_daniel (Closest to Jarvis)
KOKORO_VOICE = "bm_daniel"  # Authentic Jarvis-like British voice

# Edge-TTS (Fallback) - Used when Kokoro unavailable
# Available voices: neerja, prabhat (Indian), jenny, guy, aria (US), sonia, ryan (UK)
TTS_VOICE = "en-GB-RyanNeural"  # British English male voice (Better fallback)
TTS_RATE = "+0%"  # Standard rate
TTS_VOLUME = "+0%"  # Volume adjustment

# === SPEAK-TO-INTERRUPT SETTINGS ===
INTERRUPT_ENABLED = False  # Set True to allow interrupting while assistant speaks
INTERRUPT_THRESHOLD = 0.04  # Optimized: balanced sensitivity

# === AUDIO SETTINGS (Optimized for accuracy) ===
SAMPLE_RATE = 16000  # Whisper optimal sample rate
CHANNELS = 1
SILENCE_THRESHOLD = 0.008  # Lower threshold for better speech detection
SILENCE_DURATION = 0.8  # Faster response after speech ends (was 1.2)
MAX_RECORD_DURATION = 15  # Extended recording duration for longer commands

# === LLM SETTINGS (For Smart Q&A) ===
# Get free API key at: https://console.groq.com/keys
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
LLM_MODEL = "llama-3.1-8b-instant"  # Fast, free model
LLM_MAX_TOKENS = 150  # Keep responses concise

# === CONVERSATION MEMORY ===
MEMORY_ENABLED = True
MAX_MEMORY_MESSAGES = 20  # Number of messages to remember
MEMORY_DATA_DIR = None   # Directory for long-term memory (None = default)

# === GUI SETTINGS ===
GUI_ENABLED = True  # Set to False for console-only mode
GUI_ALWAYS_ON_TOP = True
GUI_OPACITY = 0.95

# === FACE AUTHENTICATION SETTINGS ===
FACE_AUTH_ENABLED = True  # Enable face auth on startup
FACE_AUTH_TIMEOUT = 30    # Seconds to wait for authentication
FACE_AUTH_DATA_DIR = None  # Directory for face data (None = default)

# === API KEYS (Get free keys from respective services) ===
WEATHER_API_KEY = os.getenv("WEATHER_API_KEY", "")
NEWS_API_KEY = os.getenv("NEWS_API_KEY", "")

# === DEFAULT LOCATION ===
DEFAULT_CITY = "Varanasi"
DEFAULT_COUNTRY = "IN"

# === APPLICATION PATHS (Windows) ===
APP_PATHS = {
    "chrome": r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    "firefox": r"C:\Program Files\Mozilla Firefox\firefox.exe",
    "notepad": "notepad.exe",
    "calculator": "calc.exe",
    "explorer": "explorer.exe",
    "cmd": "cmd.exe",
    "spotify": r"C:\Users\{}\AppData\Roaming\Spotify\Spotify.exe",
    "code": r"C:\Users\{}\AppData\Local\Programs\Microsoft VS Code\Code.exe",
}

# === PROACTIVE NOTIFICATIONS ===
PROACTIVE_ENABLED = True               # Enable background monitoring
PROACTIVE_CHECK_INTERVAL = 30          # Seconds between checks (30 = responsive, 60 = relaxed)

# Battery alerts
BATTERY_ALERT_ENABLED = True
BATTERY_ALERT_THRESHOLDS = [20, 10, 5]  # Percentage levels to trigger alerts

# Weather alerts
WEATHER_ALERT_ENABLED = True
WEATHER_ALERT_TEMP_HIGH = 40           # Celsius - extreme heat warning
WEATHER_ALERT_TEMP_LOW = 5             # Celsius - cold weather warning

# Reminder storage
REMINDERS_FILE = None                  # Path to reminders JSON (None = default)

