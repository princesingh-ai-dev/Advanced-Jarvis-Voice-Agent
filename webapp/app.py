"""
Jarvis Web Application - Flask Backend with WebSocket Support
Provides REST API and real-time voice communication
"""
import os
import sys
import json
import threading
import time
import base64
import wave
import tempfile
from datetime import datetime
from uuid import uuid4

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from flask import Flask, render_template, request, jsonify, send_from_directory
from flask_socketio import SocketIO, emit
from flask_cors import CORS
import numpy as np

# Import Jarvis modules
from core.speech_to_text import SpeechToText
from core.enhanced_tts import InterruptibleTTS
from core.command_parser import CommandParser, CommandResult
from core.llm_brain import LLMBrain

from features.app_control import AppController
from features.system_control import SystemController
from features.system_info import SystemInfo
from features.weather import WeatherService
from features.news import NewsService
from features.youtube_player import YouTubePlayer
from features.web_search import WebSearch

# Import authentication and wake word services
try:
    from services.face_auth import FaceAuthService
    FACE_AUTH_AVAILABLE = True
except ImportError:
    try:
        from webapp.services.face_auth import FaceAuthService
        FACE_AUTH_AVAILABLE = True
    except ImportError:
        FACE_AUTH_AVAILABLE = False
        print("[WARN] Face auth service not available")

try:
    from services.wake_word_service import WebWakeWordService
    WAKE_WORD_SERVICE_AVAILABLE = True
except ImportError:
    try:
        from webapp.services.wake_word_service import WebWakeWordService
        WAKE_WORD_SERVICE_AVAILABLE = True
    except ImportError:
        WAKE_WORD_SERVICE_AVAILABLE = False
        print("[WARN] Wake word service not available")

import config

# Initialize Flask app
app = Flask(__name__, 
            static_folder='static',
            template_folder='templates')
app.config['SECRET_KEY'] = 'jarvis-secret-key-2024'
CORS(app)
socketio = SocketIO(app, cors_allowed_origins="*", async_mode='threading')

# ============= Conversation History with Persistence =============
conversation_history = []
HISTORY_FILE = os.path.join(os.path.dirname(__file__), 'conversation_history.json')

def load_history():
    """Load conversation history from file."""
    global conversation_history
    try:
        if os.path.exists(HISTORY_FILE):
            with open(HISTORY_FILE, 'r', encoding='utf-8') as f:
                conversation_history = json.load(f)
            print(f"[OK] Loaded {len(conversation_history)} history entries")
    except Exception as e:
        print(f"[WARN] Could not load history: {e}")
        conversation_history = []

def save_history():
    """Save conversation history to file."""
    try:
        with open(HISTORY_FILE, 'w', encoding='utf-8') as f:
            json.dump(conversation_history[:100], f, indent=2, ensure_ascii=False)
    except Exception as e:
        print(f"[WARN] Could not save history: {e}")

def add_to_history(user_message: str, agent_response: str, status: str = "success"):
    """Add a conversation entry (most recent first order)."""
    entry = {
        "id": str(uuid4()),
        "timestamp": datetime.now().isoformat(),
        "user_message": user_message,
        "agent_response": agent_response,
        "status": status
    }
    conversation_history.insert(0, entry)  # Insert at beginning for most-recent-first
    # Keep only last 100 entries
    if len(conversation_history) > 100:
        conversation_history.pop()
    # Auto-save
    save_history()
    return entry

# Load history on startup
load_history()

# ============= Voice Agent State =============
class VoiceAgentState:
    def __init__(self):
        self.is_listening = False
        self.is_speaking = False
        self.is_processing = False
        self.current_transcript = ""
        self.authenticated = False
        self.user_id = None

voice_state = VoiceAgentState()

# ============= Initialize Services =============
print("[*] Initializing Jarvis Web Services...")

stt = SpeechToText(
    model_size=config.WHISPER_MODEL,
    device=config.WHISPER_DEVICE,
    compute_type=config.WHISPER_COMPUTE_TYPE,
    sample_rate=config.SAMPLE_RATE,
    silence_threshold=config.SILENCE_THRESHOLD,
    silence_duration=config.SILENCE_DURATION,
    max_duration=config.MAX_RECORD_DURATION,
)

tts = InterruptibleTTS(
    voice=config.TTS_VOICE,
    rate=config.TTS_RATE,
    volume=config.TTS_VOLUME
)

parser = CommandParser()
llm = LLMBrain()

# Feature modules
app_controller = AppController()
system_controller = SystemController()
system_info = SystemInfo()
weather = WeatherService()
news = NewsService()
youtube = YouTubePlayer()
web_search = WebSearch()

# ============= Authentication & Wake Word Services =============
face_auth = None
wake_word_service = None

if FACE_AUTH_AVAILABLE:
    face_auth = FaceAuthService(data_dir=os.path.join(os.path.dirname(__file__), 'face_data'))
    print("[OK] Face authentication service initialized")

def on_wake_word_detected(word):
    """Handle wake word detection."""
    print(f"[*] Wake word '{word}' detected!")
    socketio.emit('wake_word_detected', {"word": word})
    # Auto-start listening when wake word is detected
    if face_auth and face_auth.is_authenticated:
        socketio.emit('start_listening_auto', {})

if WAKE_WORD_SERVICE_AVAILABLE:
    wake_word_service = WebWakeWordService(
        wake_word="jarvis",
        on_wake=on_wake_word_detected
    )
    # Don't auto-start - controlled via settings
    print("[OK] Wake word service initialized")

# ============= Register Command Handlers =============
def register_handlers():
    # App control
    parser.register_handler("open_app", app_controller.open_app)
    parser.register_handler("close_app", app_controller.close_app)
    
    # System control
    parser.register_handler("volume_up", system_controller.volume_up)
    parser.register_handler("volume_down", system_controller.volume_down)
    parser.register_handler("set_volume", system_controller.set_volume_to)
    parser.register_handler("mute", system_controller.mute)
    parser.register_handler("unmute", system_controller.unmute)
    parser.register_handler("brightness_up", system_controller.brightness_up)
    parser.register_handler("brightness_down", system_controller.brightness_down)
    parser.register_handler("set_brightness", system_controller.set_brightness_to)
    
    # System info
    parser.register_handler("battery", system_info.get_battery_status)
    parser.register_handler("system_info", system_info.get_system_info)
    parser.register_handler("time", system_info.get_time)
    parser.register_handler("date", system_info.get_date)
    
    # Information services
    parser.register_handler("weather", weather.get_weather)
    parser.register_handler("news", news.get_news)
    
    # Media & Web
    parser.register_handler("youtube", youtube.play)
    parser.register_handler("search", web_search.search)
    
    # LLM fallback
    parser.set_fallback(lambda text: CommandResult(success=True, response=llm.ask(text)))

register_handlers()
print("[OK] Jarvis Web Services initialized!")

# ============= Routes =============

@app.route('/')
def index():
    """Serve main application page."""
    return render_template('index.html')

@app.route('/popup')
def popup():
    """Serve minimized popup view."""
    return render_template('popup.html')

@app.route('/auth')
def auth_page():
    """Serve face authentication page."""
    return render_template('auth.html')

@app.route('/api/status')
def get_status():
    """Get current voice agent status."""
    return jsonify({
        "is_listening": voice_state.is_listening,
        "is_speaking": voice_state.is_speaking,
        "is_processing": voice_state.is_processing,
        "current_transcript": voice_state.current_transcript,
        "authenticated": voice_state.authenticated
    })

@app.route('/api/history')
def get_history():
    """Get conversation history (most recent first)."""
    return jsonify(conversation_history)

@app.route('/api/history', methods=['DELETE'])
def clear_history():
    """Clear conversation history."""
    global conversation_history
    conversation_history = []
    llm.clear_memory()
    return jsonify({"status": "cleared"})

@app.route('/api/voices')
def get_voices():
    """Get available voices."""
    return jsonify({
        "voices": [
            {"id": "en-IN-NeerjaNeural", "name": "Neerja (Indian Female)"},
            {"id": "en-IN-PrabhatNeural", "name": "Prabhat (Indian Male)"},
            {"id": "en-US-JennyNeural", "name": "Jenny (US Female)"},
            {"id": "en-US-GuyNeural", "name": "Guy (US Male)"},
            {"id": "en-US-AriaNeural", "name": "Aria (US Expressive)"},
            {"id": "en-GB-SoniaNeural", "name": "Sonia (UK Female)"},
            {"id": "en-GB-RyanNeural", "name": "Ryan (UK Male)"},
        ],
        "current": tts.voice
    })

@app.route('/api/voice', methods=['POST'])
def set_voice():
    """Set TTS voice."""
    data = request.json
    voice = data.get('voice', 'en-IN-NeerjaNeural')
    tts.set_voice(voice)
    return jsonify({"status": "ok", "voice": tts.voice})

@app.route('/api/settings')
def get_settings():
    """Get current settings."""
    return jsonify({
        "interrupt_enabled": getattr(config, 'INTERRUPT_ENABLED', False),
        "wake_word_enabled": getattr(config, 'WAKE_WORD_ENABLED', False),
        "whisper_model": config.WHISPER_MODEL,
        "current_voice": tts.voice,
        "tts_rate": config.TTS_RATE
    })

@app.route('/api/settings', methods=['POST'])
def update_settings():
    """Update settings dynamically."""
    data = request.json
    
    if 'interrupt_enabled' in data:
        config.INTERRUPT_ENABLED = bool(data['interrupt_enabled'])
    if 'wake_word_enabled' in data:
        config.WAKE_WORD_ENABLED = bool(data['wake_word_enabled'])
    
    return jsonify({
        "status": "ok",
        "interrupt_enabled": config.INTERRUPT_ENABLED,
        "wake_word_enabled": config.WAKE_WORD_ENABLED
    })

@app.route('/api/interrupt', methods=['POST'])
def trigger_interrupt():
    """Trigger speech interrupt from web UI."""
    tts.stop()
    voice_state.is_speaking = False
    socketio.emit('status_update', {"is_speaking": False})
    return jsonify({"status": "interrupted"})

# ============= Authentication API =============

@app.route('/api/auth/status')
def auth_status():
    """Get authentication status."""
    if face_auth:
        status = face_auth.get_status()
        status["face_auth_available"] = True
    else:
        status = {
            "authenticated": False,
            "user_id": None,
            "username": None,
            "registered_users": 0,
            "face_auth_available": False
        }
    
    # Add wake word status
    if wake_word_service:
        status["wake_word"] = wake_word_service.get_status()
    else:
        status["wake_word"] = {"available": False, "enabled": False}
    
    return jsonify(status)

@app.route('/api/auth/register', methods=['POST'])
def auth_register():
    """Register a new user."""
    if not face_auth:
        return jsonify({"success": False, "error": "Face auth not available"}), 503
    
    data = request.json or {}
    username = data.get('username', 'User')
    face_image = data.get('face_image')
    
    result = face_auth.register_user(username, face_image)
    return jsonify(result)

@app.route('/api/auth/login', methods=['POST'])
def auth_login():
    """Authenticate user by face."""
    if not face_auth:
        return jsonify({"success": False, "error": "Face auth not available"}), 503
    
    data = request.json or {}
    face_image = data.get('face_image')
    
    result = face_auth.authenticate(face_image)
    
    if result.get("authenticated"):
        voice_state.authenticated = True
        socketio.emit('auth_status', {"authenticated": True, "username": result.get("username")})
        
        # Auto-start wake word if enabled
        if wake_word_service and config.WAKE_WORD_ENABLED:
            wake_word_service.start()
    
    return jsonify(result)

@app.route('/api/auth/logout', methods=['POST'])
def auth_logout():
    """Log out current user."""
    if face_auth:
        result = face_auth.logout()
    else:
        result = {"success": True}
    
    voice_state.authenticated = False
    socketio.emit('auth_status', {"authenticated": False})
    
    # Stop wake word
    if wake_word_service:
        wake_word_service.stop()
    
    return jsonify(result)

@app.route('/api/auth/users')
def auth_users():
    """Get list of registered users."""
    if face_auth:
        return jsonify(face_auth.get_users())
    return jsonify([])

# ============= Wake Word API =============

@app.route('/api/wake-word/status')
def wake_word_status():
    """Get wake word service status."""
    if wake_word_service:
        return jsonify(wake_word_service.get_status())
    return jsonify({"available": False, "enabled": False})

@app.route('/api/wake-word/toggle', methods=['POST'])
def wake_word_toggle():
    """Toggle wake word detection."""
    if not wake_word_service:
        return jsonify({"success": False, "error": "Wake word not available"}), 503
    
    data = request.json or {}
    enabled = data.get('enabled', True)
    
    wake_word_service.set_enabled(enabled)
    config.WAKE_WORD_ENABLED = enabled
    
    return jsonify({
        "success": True,
        "enabled": wake_word_service.is_enabled
    })

@app.route('/api/command', methods=['POST'])
def execute_command():
    """Execute a text command."""
    data = request.json
    text = data.get('text', '')
    
    if not text:
        return jsonify({"error": "No text provided"}), 400
    
    voice_state.is_processing = True
    socketio.emit('status_update', {"is_processing": True})
    
    try:
        result = parser.execute(text)
        entry = add_to_history(text, result.response, "success" if result.success else "error")
        
        # Emit to all clients
        socketio.emit('new_message', entry)
        socketio.emit('response', {"text": result.response})
        
        return jsonify({
            "success": result.success,
            "response": result.response,
            "history_entry": entry
        })
    finally:
        voice_state.is_processing = False
        socketio.emit('status_update', {"is_processing": False})

# ============= WebSocket Events =============

@socketio.on('connect')
def handle_connect():
    """Handle client connection."""
    print(f"[WS] Client connected: {request.sid}")
    emit('connected', {"status": "ok", "message": "Connected to Jarvis"})

@socketio.on('disconnect')
def handle_disconnect():
    """Handle client disconnection."""
    print(f"[WS] Client disconnected: {request.sid}")

@socketio.on('start_listening')
def handle_start_listening():
    """Start listening for voice input."""
    voice_state.is_listening = True
    emit('status_update', {"is_listening": True}, broadcast=True)
    
    # Start listening in background thread
    def listen_thread():
        try:
            voice_state.current_transcript = ""
            text = stt.listen()
            
            if text:
                voice_state.current_transcript = text
                socketio.emit('transcript', {"text": text})
                
                # Process command
                voice_state.is_processing = True
                socketio.emit('status_update', {"is_processing": True})
                
                result = parser.execute(text)
                entry = add_to_history(text, result.response)
                
                socketio.emit('new_message', entry)
                socketio.emit('response', {"text": result.response})
                
                # Speak response
                voice_state.is_speaking = True
                socketio.emit('status_update', {"is_speaking": True})
                
                tts.speak(result.response, allow_interrupt=False)
                
                voice_state.is_speaking = False
                socketio.emit('status_update', {"is_speaking": False})
        except Exception as e:
            print(f"[ERROR] Listen error: {e}")
            socketio.emit('error', {"message": str(e)})
        finally:
            voice_state.is_listening = False
            voice_state.is_processing = False
            socketio.emit('status_update', {
                "is_listening": False,
                "is_processing": False
            })
    
    threading.Thread(target=listen_thread, daemon=True).start()

@socketio.on('stop_listening')
def handle_stop_listening():
    """Stop listening for voice input."""
    voice_state.is_listening = False
    emit('status_update', {"is_listening": False}, broadcast=True)

@socketio.on('stop_speaking')
def handle_stop_speaking():
    """Stop TTS playback (interrupt)."""
    tts.stop()
    voice_state.is_speaking = False
    emit('status_update', {"is_speaking": False}, broadcast=True)

@socketio.on('audio_data')
def handle_audio_data(data):
    """Handle incoming audio data from browser."""
    try:
        # Decode base64 audio
        audio_bytes = base64.b64decode(data['audio'])
        
        # Process audio (this would require more complex handling for streaming)
        # For now, save to temp file and transcribe
        with tempfile.NamedTemporaryFile(suffix='.wav', delete=False) as f:
            f.write(audio_bytes)
            temp_path = f.name
        
        # Transcribe
        text = stt.transcribe_file(temp_path) if hasattr(stt, 'transcribe_file') else ""
        
        if text:
            emit('transcript', {"text": text})
        
        # Cleanup
        os.unlink(temp_path)
        
    except Exception as e:
        print(f"[ERROR] Audio processing error: {e}")
        emit('error', {"message": str(e)})

# ============= Main =============

def main():
    """Start the web application."""
    print("""
    +---------------------------------------------------+
    |                                                   |
    |          J.A.R.V.I.S - Web Application            |
    |                                                   |
    |          Open http://localhost:5000               |
    |                                                   |
    +---------------------------------------------------+
    """)
    
    socketio.run(app, host='0.0.0.0', port=5000, debug=False, allow_unsafe_werkzeug=True)

if __name__ == '__main__':
    main()
