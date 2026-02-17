"""
Project: J.A.R.V.I.S Voice Assistant
Description: Advanced AI Assistant with Real-time Voice Interaction, GUI, and Automation.
Author: Prince Singh
College Project Submission 2025
"""
import sys
import os
import signal
import time
import threading

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Fix for NVIDIA cuDNN/cuBLAS DLL loading issues on Windows
def _add_nvidia_paths():
    try:
        import site
        site_packages = site.getsitepackages()
        nvidia_paths = []
        for sp in site_packages:
            # Check for nvidia packages (cudnn, cublas, etc)
            nvidia_base = os.path.join(sp, 'nvidia')
            if os.path.isdir(nvidia_base):
                for item in os.listdir(nvidia_base):
                    lib_path = os.path.join(nvidia_base, item, 'bin')
                    if os.path.isdir(lib_path):
                        nvidia_paths.append(lib_path)
                    # Some packages might put dlls in root of package
                    lib_path_root = os.path.join(nvidia_base, item)
                    if os.path.isdir(lib_path_root):
                         nvidia_paths.append(lib_path_root)

        if nvidia_paths:
            os.environ['PATH'] = os.pathsep.join(nvidia_paths) + os.pathsep + os.environ['PATH']
            # Also use add_dll_directory for Python 3.8+
            if hasattr(os, 'add_dll_directory'):
                for p in nvidia_paths:
                    try:
                        os.add_dll_directory(p)
                    except:
                        pass
    except Exception as e:
        print(f"[WARN] Failed to add NVIDIA paths: {e}")

_add_nvidia_paths()

from core.speech_to_text import SpeechToText
from core.enhanced_tts import InterruptibleTTS
from core.fast_tts import FastTTS, HybridTTS
from core.command_parser import CommandParser, CommandResult
from core.llm_brain import LLMBrain
from core.wake_word import SimpleWakeWordDetector, WakeWordDetector
from core.voice_auth import VoiceAuthenticator
from core.long_term_memory import LongTermMemory

from features.app_control import AppController
from features.system_control import SystemController
from features.system_info import SystemInfo
from features.weather import WeatherService
from features.news import NewsService
from features.youtube_player import YouTubePlayer
from features.web_search import WebSearch
from features.ai_tools import AIToolsService
from features.reminders import ReminderService
from features.proactive import ProactiveMonitor, init_proactive_monitor
from features.macros import MacroService
from features.clipboard_ai import ClipboardService
from features.file_search import FileSearchService
from features.workflows import WorkflowService
from features.ui_automation import UIAutomation
from features.calendar_service import CalendarService

import config


class EnhancedJarvisAssistant:
    """
    Enhanced Jarvis Voice Assistant with:
    - Smart Q&A via LLM (Groq API)
    - Wake Word Detection
    - Speak-to-Interrupt
    - Conversation Memory
    - Voice Customization
    """
    
    def __init__(self, use_gui: bool = True, use_wake_word: bool = False):
        """
        Initialize Enhanced Jarvis.
        
        Args:
            use_gui: Whether to show the GUI
            use_wake_word: Whether to use wake word detection
        """
        print("[*] Initializing Enhanced Jarvis Voice Assistant...")
        
        # Core modules
        self.stt = SpeechToText(
            model_size=config.WHISPER_MODEL,
            device=config.WHISPER_DEVICE,
            compute_type=config.WHISPER_COMPUTE_TYPE,
            sample_rate=config.SAMPLE_RATE,
            silence_threshold=config.SILENCE_THRESHOLD,
            silence_duration=config.SILENCE_DURATION,
            max_duration=config.MAX_RECORD_DURATION,
        )
        
        # Use HybridTTS for automatic fastest engine selection
        # Priority: Kokoro (~0.1s) -> Piper (~0.3s) -> Edge-TTS (~2.5s)
        self.fast_tts = None
        try:
            self.fast_tts = HybridTTS()
        except Exception as e:
            print(f"[WARN] HybridTTS not available: {e}")
        
        # Keep InterruptibleTTS as fallback (for interrupt support)
        self.tts = InterruptibleTTS(
            voice=config.TTS_VOICE,
            rate=config.TTS_RATE,
            volume=config.TTS_VOLUME,
            on_interrupted=self._on_speech_interrupted,
            on_speech_start=self._on_speech_start,
            on_speech_end=self._on_speech_end
        )
        
        self.parser = CommandParser()
        self.llm = LLMBrain()
        
        # Feature modules
        self.app_controller = AppController()
        self.system_controller = SystemController()
        self.system_info = SystemInfo()
        self.weather = WeatherService()
        self.news = NewsService()
        self.youtube = YouTubePlayer()
        self.web_search = WebSearch()
        self.ai_tools = AIToolsService()
        self.reminders = ReminderService(
            storage_path=getattr(config, 'REMINDERS_FILE', None)
        )
        
        # Macro service (needs executor set after parser is configured)
        self.macros = MacroService()
        
        # Clipboard AI service (uses LLM for smart processing)
        self.clipboard = ClipboardService(llm_service=self.llm)
        
        # File search service
        self.file_search = FileSearchService()
        
        # Voice authentication
        self.voice_auth = VoiceAuthenticator()
        
        # Workflow service for task chaining
        self.workflows = WorkflowService()
        
        # UI Automation (mouse, keyboard, screen control)
        self.ui_auto = UIAutomation()
        
        # Long-term memory (permanent semantic storage)
        self.long_memory = LongTermMemory()
        
        # Google Calendar integration
        self.calendar = CalendarService()
        
        # Proactive monitoring (initialized but not started yet)
        self.proactive_monitor = None
        if getattr(config, 'PROACTIVE_ENABLED', True):
            self.proactive_monitor = init_proactive_monitor(
                speak_callback=self._proactive_speak,
                reminder_service=self.reminders,
                weather_service=self.weather
            )
        
        # Register command handlers
        self._register_handlers()
        
        # State
        self.running = False
        self.listening = False
        self.loop_active = False  # Flag for continuous listening loop
        self.speaking = False
        self.interrupted = False
        self.use_gui = use_gui
        self.use_wake_word = use_wake_word or config.WAKE_WORD_ENABLED
        self.gui = None
        self.wake_detector = None  # Deprecated - now using text-based detection
        self._gui_wake_word_active = False  # Flag for GUI wake word loop
        
        if self.use_wake_word:
            print("[*] Wake word mode enabled - will listen for 'Hello Jarvis'")
        
        print("[OK] Enhanced Jarvis initialized successfully!")
    
    def _register_handlers(self):
        """Register all command handlers."""
        # App control
        self.parser.register_handler("open_app", self.app_controller.open_app)
        self.parser.register_handler("close_app", self.app_controller.close_app)
        
        # System control
        self.parser.register_handler("volume_up", self.system_controller.volume_up)
        self.parser.register_handler("volume_down", self.system_controller.volume_down)
        self.parser.register_handler("set_volume", self.system_controller.set_volume_to)
        self.parser.register_handler("mute", self.system_controller.mute)
        self.parser.register_handler("unmute", self.system_controller.unmute)
        self.parser.register_handler("brightness_up", self.system_controller.brightness_up)
        self.parser.register_handler("brightness_down", self.system_controller.brightness_down)
        self.parser.register_handler("set_brightness", self.system_controller.set_brightness_to)
        
        # System info
        self.parser.register_handler("battery", self.system_info.get_battery_status)
        self.parser.register_handler("system_info", self.system_info.get_system_info)
        self.parser.register_handler("temperature", self.system_info.get_temperature)
        self.parser.register_handler("time", self.system_info.get_time)
        self.parser.register_handler("date", self.system_info.get_date)
        
        # Information services
        self.parser.register_handler("weather", self.weather.get_weather)
        self.parser.register_handler("news", self.news.get_news)
        self.parser.register_handler("ai_tools", self.ai_tools.get_trending_tools)
        
        # Media & Web
        self.parser.register_handler("youtube", self.youtube.play)
        self.parser.register_handler("search", self.web_search.search)
        
        # Assistant control
        self.parser.register_handler("help", self._handle_help)
        self.parser.register_handler("stop", self._handle_stop)
        self.parser.register_handler("goodbye", self._handle_goodbye)
        self.parser.register_handler("clear_memory", self._handle_clear_memory)
        self.parser.register_handler("change_voice", self._handle_change_voice)
        
        # Reminder commands
        self.parser.register_handler("set_reminder", self.reminders.handle_set_reminder)
        self.parser.register_handler("list_reminders", self.reminders.handle_list_reminders)
        self.parser.register_handler("delete_reminder", self.reminders.handle_delete_reminder)
        self.parser.register_handler("check_alerts", self._handle_check_alerts)
        
        # Macro commands
        self.parser.register_handler("create_macro", self.macros.handle_create_macro)
        self.parser.register_handler("run_macro", self.macros.handle_run_macro)
        self.parser.register_handler("list_macros", self.macros.handle_list_macros)
        self.parser.register_handler("delete_macro", self.macros.handle_delete_macro)
        self.parser.register_handler("save_macro", self.macros.handle_save_recording)
        self.parser.register_handler("cancel_macro", self.macros.handle_cancel_recording)
        
        # Clipboard AI commands
        self.parser.register_handler("clipboard_read", self.clipboard.handle_read_clipboard)
        self.parser.register_handler("clipboard_summarize", self.clipboard.handle_summarize)
        self.parser.register_handler("clipboard_translate", self.clipboard.handle_translate)
        self.parser.register_handler("clipboard_explain", self.clipboard.handle_explain)
        self.parser.register_handler("clipboard_fix", self.clipboard.handle_fix_code)
        
        # Vision / Camera commands
        self.parser.register_handler("vision_objects", self._handle_vision_objects)
        self.parser.register_handler("vision_faces", self._handle_vision_faces)
        self.parser.register_handler("vision_ocr", self._handle_vision_ocr)
        self.parser.register_handler("vision_full", self._handle_vision_full)
        
        # Vision LLM commands (Llama 3.2 Vision)
        self.parser.register_handler("vision_llm_camera", self._handle_vision_llm_camera)
        self.parser.register_handler("vision_llm_screen", self._handle_vision_llm_screen)
        self.parser.register_handler("vision_llm_image", self._handle_vision_llm_image)
        
        # Enhanced Vision commands
        self.parser.register_handler("vision_error", self._handle_vision_error)
        self.parser.register_handler("vision_help_ui", self._handle_vision_help_ui)
        self.parser.register_handler("vision_identify", self._handle_vision_identify)
        self.parser.register_handler("vision_find", self._handle_vision_find)
        self.parser.register_handler("vision_read_text", self._handle_vision_read_text)
        
        # File search commands
        self.parser.register_handler("file_search", self.file_search.handle_find_file)
        self.parser.register_handler("file_recent", self.file_search.handle_find_recent)
        self.parser.register_handler("file_open", self.file_search.handle_open_file)
        
        # Voice authentication commands
        self.parser.register_handler("voice_enroll", self.voice_auth.handle_enroll_voice)
        self.parser.register_handler("voice_verify", self.voice_auth.handle_verify_voice)
        self.parser.register_handler("voice_who", self.voice_auth.handle_who_am_i)
        
        # Workflow commands
        self.parser.register_handler("workflow_create", self.workflows.handle_create_workflow)
        self.parser.register_handler("workflow_run", self.workflows.handle_run_workflow)
        self.parser.register_handler("workflow_list", self.workflows.handle_list_workflows)
        self.parser.register_handler("workflow_delete", self.workflows.handle_delete_workflow)
        self.parser.register_handler("workflow_done", self.workflows.handle_finish_workflow)
        
        # Set fallback for LLM-based responses
        self.parser.set_fallback(self._handle_llm_query)
        
        # Connect macro service to command executor
        self.macros.set_executor(self.parser.execute)
        
        # Connect workflow service
        self.workflows.set_executor(self.parser.execute)
        self.workflows.set_speak_callback(lambda t: self.tts.speak(t))
        
        # UI Automation commands
        self.parser.register_handler("ui_click", self.ui_auto.handle_click)
        self.parser.register_handler("ui_type", self.ui_auto.handle_type)
        self.parser.register_handler("ui_press", self.ui_auto.handle_press_key)
        self.parser.register_handler("ui_scroll", self.ui_auto.handle_scroll)
        self.parser.register_handler("ui_move", self.ui_auto.handle_move_mouse)
        self.parser.register_handler("ui_hotkey", self.ui_auto.handle_hotkey)
        
        # Long-term Memory commands
        self.parser.register_handler("memory_remember", self.long_memory.handle_remember)
        self.parser.register_handler("memory_recall", self.long_memory.handle_recall)
        self.parser.register_handler("memory_forget", self.long_memory.handle_forget)
        self.parser.register_handler("memory_list", self.long_memory.handle_list_memories)
        
        # Calendar commands
        self.parser.register_handler("calendar_today", self.calendar.handle_schedule_today)
        self.parser.register_handler("calendar_next", self.calendar.handle_next_meeting)
        self.parser.register_handler("calendar_add", self.calendar.handle_add_event)
        self.parser.register_handler("calendar_upcoming", self.calendar.handle_upcoming)
        self.parser.register_handler("calendar_free", self.calendar.handle_free_check)
    
    def _handle_help(self, params: str, full_text: str) -> CommandResult:
        """Handle help command."""
        return CommandResult(
            success=True,
            response="I can open and close apps, control volume and brightness, "
                     "tell you the weather, read news, play YouTube videos, "
                     "search the web, and answer your questions intelligently. "
                     "Just ask me anything!"
        )
    
    def _handle_stop(self, params: str, full_text: str) -> CommandResult:
        """Handle stop command."""
        self.tts.stop()
        return CommandResult(success=True, response="Okay, stopped.")
    
    def _handle_goodbye(self, params: str, full_text: str) -> CommandResult:
        """Handle goodbye command."""
        self.running = False
        return CommandResult(success=True, response="Goodbye! Have a great day!")
    
    def _handle_clear_memory(self, params: str, full_text: str) -> CommandResult:
        """Handle clear memory command."""
        self.llm.clear_memory()
        return CommandResult(success=True, response="Conversation memory cleared.")
    
    def _handle_change_voice(self, params: str, full_text: str) -> CommandResult:
        """Handle voice change command."""
        voice_keywords = {
            "male": "guy",
            "female": "jenny",
            "indian": "neerja",
            "british": "sonia",
            "australian": "natasha"
        }
        
        for keyword, voice in voice_keywords.items():
            if keyword in full_text.lower():
                self.tts.set_voice(voice)
                return CommandResult(
                    success=True,
                    response=f"Voice changed to {voice}."
                )
        
        return CommandResult(
            success=True,
            response="Available voices: male, female, Indian, British, Australian."
        )
    
    def _handle_llm_query(self, text: str) -> CommandResult:
        """Use LLM to answer unknown queries."""
        response = self.llm.ask(text)
        return CommandResult(success=True, response=response)
    
    def _proactive_speak(self, text: str):
        """
        Speak method for proactive monitor.
        Called from background thread, handles TTS safely.
        """
        try:
            # Don't interrupt if currently listening
            if self.listening:
                return
            
            print(f"[PROACTIVE] Speaking: {text}")
            
            # Update GUI if available
            if self.gui:
                self.gui.set_response(f"[Alert] {text}")
            
            self.speak(text)
        except Exception as e:
            print(f"[PROACTIVE] Speak error: {e}")
    
    def _handle_check_alerts(self, params: str, full_text: str) -> CommandResult:
        """Handle manual check alerts command."""
        if not self.proactive_monitor:
            return CommandResult(
                success=False,
                response="Proactive monitoring is not enabled."
            )
        
        status = self.proactive_monitor.check_now()
        return CommandResult(
            success=True,
            response=f"Status check: {status}"
        )
    
    def cleanup(self):
        """Clean up resources before shutdown."""
        print("[*] Cleaning up resources...")
        
        # Stop proactive monitor
        if self.proactive_monitor:
            self.proactive_monitor.stop()
        
        # Stop wake word detector if running
        if self.wake_detector:
            try:
                self.wake_detector.stop()
            except:
                pass
        
        # Stop TTS
        try:
            self.tts.stop()
        except:
            pass
        
        print("[*] Cleanup complete")
    
    def _handle_vision_objects(self, params: str, full_text: str) -> CommandResult:
        """Handle object detection command."""
        try:
            from core.vision import get_vision
            vision = get_vision()
            result = vision.analyze(detect_objects=True, analyze_faces=False, extract_text=False)
            
            if result.status == "error":
                return CommandResult(success=False, response=result.error_message)
            
            if result.detected_objects:
                objects = [o["name"] for o in result.detected_objects[:5]]
                response = f"I can see: {', '.join(objects)}"
            else:
                response = "I don't see any recognizable objects."
            
            return CommandResult(success=True, response=response, data=result.to_dict())
        except Exception as e:
            return CommandResult(success=False, response=f"Vision error: {str(e)}")
    
    def _handle_vision_faces(self, params: str, full_text: str) -> CommandResult:
        """Handle face analysis command."""
        try:
            from core.vision import get_vision
            vision = get_vision()
            result = vision.analyze(detect_objects=False, analyze_faces=True, extract_text=False)
            
            if result.status == "error":
                return CommandResult(success=False, response=result.error_message)
            
            if result.faces:
                descriptions = []
                for face in result.faces[:3]:
                    attrs = face["attributes"]
                    if attrs["age"] > 0:
                        desc = f"a person, approximately {attrs['age']} years old, looking {attrs['expression']}"
                    else:
                        desc = "a person"
                    descriptions.append(desc)
                response = f"I see {', '.join(descriptions)}"
            else:
                response = "I don't see any faces in the frame."
            
            return CommandResult(success=True, response=response, data=result.to_dict())
        except Exception as e:
            return CommandResult(success=False, response=f"Vision error: {str(e)}")
    
    def _handle_vision_ocr(self, params: str, full_text: str) -> CommandResult:
        """Handle OCR text reading command."""
        try:
            from core.vision import get_vision
            vision = get_vision()
            result = vision.analyze(detect_objects=False, analyze_faces=False, extract_text=True)
            
            if result.status == "error":
                return CommandResult(success=False, response=result.error_message)
            
            if result.content:
                texts = [t["text"] for t in result.content[:5]]
                response = f"I can read: {', '.join(texts)}"
            else:
                response = "I don't see any readable text."
            
            return CommandResult(success=True, response=response, data=result.to_dict())
        except Exception as e:
            return CommandResult(success=False, response=f"Vision error: {str(e)}")
    
    def _handle_vision_full(self, params: str, full_text: str) -> CommandResult:
        """Handle full vision analysis command."""
        try:
            from core.vision import get_vision
            vision = get_vision()
            description = vision.get_description()
            return CommandResult(success=True, response=description)
        except Exception as e:
            return CommandResult(success=False, response=f"Vision error: {str(e)}")
    
    def _handle_vision_llm_camera(self, params: str, full_text: str) -> CommandResult:
        """Handle camera analysis with Llama Vision."""
        try:
            from core.vision_llm import get_vision_llm
            vlm = get_vision_llm()
            
            prompt = params if params else "Describe what you see in detail. Be concise but descriptive."
            response = vlm.describe_camera(prompt)
            
            return CommandResult(success=True, response=response)
        except Exception as e:
            return CommandResult(success=False, response=f"Vision error: {str(e)}")
    
    def _handle_vision_llm_screen(self, params: str, full_text: str) -> CommandResult:
        """Handle screen analysis with Llama Vision."""
        try:
            from core.vision_llm import get_vision_llm
            vlm = get_vision_llm()
            
            prompt = params if params else "What's on this screen? Describe the content and any important information."
            response = vlm.describe_screen(prompt)
            
            return CommandResult(success=True, response=response)
        except Exception as e:
            return CommandResult(success=False, response=f"Vision error: {str(e)}")
    
    def _handle_vision_llm_image(self, params: str, full_text: str) -> CommandResult:
        """Handle image file analysis with Llama Vision."""
        try:
            from core.vision_llm import get_vision_llm
            import tkinter as tk
            from tkinter import filedialog
            
            vlm = get_vision_llm()
            
            # Open file dialog to select image
            root = tk.Tk()
            root.withdraw()
            root.attributes('-topmost', True)
            
            image_path = filedialog.askopenfilename(
                title="Select Image to Analyze",
                filetypes=[
                    ("Image files", "*.jpg *.jpeg *.png *.bmp *.gif *.webp"),
                    ("All files", "*.*")
                ]
            )
            root.destroy()
            
            if not image_path:
                return CommandResult(success=False, response="No image selected.")
            
            prompt = params if params else "Describe this image in detail."
            response = vlm.describe_image(image_path, prompt)
            
            return CommandResult(success=True, response=response)
        except Exception as e:
            return CommandResult(success=False, response=f"Vision error: {str(e)}")
    
    # === Enhanced Vision Handlers ===
    
    def _handle_vision_error(self, params: str, full_text: str) -> CommandResult:
        """Analyze screen for error messages and explain them."""
        try:
            from core.vision_llm import get_vision_llm
            vlm = get_vision_llm()
            response = vlm.analyze_error()
            return CommandResult(success=True, response=response)
        except Exception as e:
            return CommandResult(success=False, response=f"Vision error: {str(e)}")
    
    def _handle_vision_help_ui(self, params: str, full_text: str) -> CommandResult:
        """Help user navigate the current UI."""
        try:
            from core.vision_llm import get_vision_llm
            vlm = get_vision_llm()
            response = vlm.help_with_ui()
            return CommandResult(success=True, response=response)
        except Exception as e:
            return CommandResult(success=False, response=f"Vision error: {str(e)}")
    
    def _handle_vision_identify(self, params: str, full_text: str) -> CommandResult:
        """Identify what application is on screen."""
        try:
            from core.vision_llm import get_vision_llm
            vlm = get_vision_llm()
            response = vlm.identify_app()
            return CommandResult(success=True, response=response)
        except Exception as e:
            return CommandResult(success=False, response=f"Vision error: {str(e)}")
    
    def _handle_vision_find(self, params: str, full_text: str) -> CommandResult:
        """Find a specific UI element on screen."""
        try:
            from core.vision_llm import get_vision_llm
            vlm = get_vision_llm()
            
            # Extract what to find from the command
            element = params.strip() if params else "button"
            response = vlm.find_element(element)
            return CommandResult(success=True, response=response)
        except Exception as e:
            return CommandResult(success=False, response=f"Vision error: {str(e)}")
    
    def _handle_vision_read_text(self, params: str, full_text: str) -> CommandResult:
        """Extract and read all text from screen."""
        try:
            from core.vision_llm import get_vision_llm
            vlm = get_vision_llm()
            response = vlm.read_all_text()
            return CommandResult(success=True, response=response)
        except Exception as e:
            return CommandResult(success=False, response=f"Vision error: {str(e)}")
    
    def _on_speech_interrupted(self):
        """Called when user interrupts speech."""
        self.interrupted = True
        print("[*] Speech interrupted by user")
        if self.gui:
            self.gui.set_status("Interrupted - Listening...")
    
    def _on_speech_start(self):
        """Called when speech starts."""
        self.speaking = True
        if self.gui:
            self.gui.set_speaking_state(True)
    
    def _on_speech_end(self):
        """Called when speech ends."""
        self.speaking = False
        if self.gui:
            self.gui.set_speaking_state(False)
    
    def _on_wake_word_detected(self):
        """Called when wake word is detected."""
        print("[WAKE] Wake word detected!")
        if self.gui:
            self.gui.set_status("Wake word detected!")
        # Stop wake detection while listening for command
        if self.wake_detector:
            self.wake_detector.stop()
            # Give time for mic to release - improved speed
            time.sleep(0.2)
            
        # Start listening for command
        self._process_single_command()
        
        # Resume wake detection
        if self.wake_detector:
            # Give time for STT to release mic
            time.sleep(0.1)
            self.wake_detector.start()
    
    def speak(self, text: str):
        """Speak with ultra-fast TTS (Kokoro/Piper) or fallback to Edge-TTS."""
        self.interrupted = False
        
        # Update GUI with response text before speaking
        if self.gui and text:
            self.gui.set_response(text)
        
        # Use HybridTTS if available - automatically uses fastest engine
        if self.fast_tts:
            self._on_speech_start()
            result = self.fast_tts.speak(text)
            self._on_speech_end()
            return result
        
        # Fallback to InterruptibleTTS (Edge-TTS)
        allow_interrupt = getattr(config, 'INTERRUPT_ENABLED', False)
        completed = self.tts.speak(text, allow_interrupt=allow_interrupt)
        return completed
    
    def listen(self) -> str:
        """Listen for user input."""
        self.listening = True
        if self.gui:
            self.gui.set_listening_state(True)
        
        text = self.stt.listen()
        
        self.listening = False
        if self.gui:
            self.gui.set_listening_state(False)
        
        if text and self.gui:
            self.gui.set_transcript(text)
        
        return text
    
    def process_command(self, text: str) -> CommandResult:
        """Process a voice command."""
        return self.parser.execute(text)
    
    def greet(self):
        """Greet the user."""
        greeting = f"Hello! I'm {config.ASSISTANT_NAME}, How can I help you?"
        self.speak(greeting)
    
    def change_voice(self, voice: str):
        """Change TTS voice."""
        self.tts.set_voice(voice)
        if self.gui:
            self.gui.set_response(f"Voice changed to {voice}")
    
    def _process_single_command(self):
        """Process a single command cycle."""
        text = self.listen()
        
        if not text:
            return
        
        # Process command
        result = self.process_command(text)
        
        # Update GUI
        if self.gui and result.response:
            self.gui.set_response(result.response)
        
        # Speak response
        if result.response:
            completed = self.speak(result.response)
            
            # If user interrupted, immediately listen for their new command
            if not completed and self.interrupted:
                print("[INTERRUPT] Listening for your command...")
                time.sleep(0.2)  # Brief pause before listening
                self._process_single_command()  # Recursively handle the new command
    
    def _on_gui_start_listening(self):
        """GUI callback for start listening - stops wake word mode."""
        self._gui_wake_word_active = False  # Stop wake word loop if running
        
        self.loop_active = True
        # Run in a separate thread so we don't block the GUI thread calling this
        threading.Thread(target=self._run_listen_loop, daemon=True).start()
    
    def _on_gui_stop_listening(self):
        """GUI callback for stop listening - resumes wake word mode."""
        self.loop_active = False
        self.listening = False  # Also force stop current listen if check happens
        
        # Resume wake word detection if enabled
        if self.use_wake_word:
            self._start_gui_wake_word()
    
    def _start_gui_wake_word(self):
        """Start background wake word detection for GUI mode."""
        self._gui_wake_word_active = True
        threading.Thread(target=self._gui_wake_word_loop, daemon=True).start()
        print("[WAKE] Background wake word detection started - say 'Hello Jarvis'")
    
    def _stop_gui_wake_word(self):
        """Stop background wake word detection."""
        self._gui_wake_word_active = False
    
    def _gui_wake_word_loop(self):
        """Background loop listening for wake word in GUI mode."""
        while self.running and self._gui_wake_word_active and not self.loop_active:
            try:
                # Update GUI status
                if self.gui:
                    self.gui.set_status("Say 'Hello Jarvis'")
                
                # Listen for audio
                text = self.stt.listen()
                
                if not text or not self._gui_wake_word_active:
                    continue
                
                text_lower = text.lower().strip()
                
                # Check for wake word
                wake_words = ["jarvis", "hey jarvis", "hello jarvis", "hi jarvis", "ok jarvis", "yo jarvis"]
                
                wake_detected = False
                for wake in wake_words:
                    if wake in text_lower:
                        wake_detected = True
                        break
                
                if wake_detected:
                    print(f"[WAKE] Wake word detected: '{text}'")
                    self._gui_wake_word_active = False  # Stop wake word loop
                    
                    # Trigger listening mode in GUI
                    if self.gui:
                        self.gui.set_status("ACTIVATED")
                        self.gui.set_transcript(text)
                        
                        # Speak acknowledgment
                        self.speak("Hello Sir! ")
                        
                        # Trigger listening mode via thread-safe signal
                        self.gui.trigger_listening()
                    break
                else:
                    # Not a wake word - show what was heard
                    print(f"[IGNORE] Heard: '{text}' (not a wake word)", end="\r")
                
            except Exception as e:
                if self._gui_wake_word_active:
                    print(f"[WAKE] Error in wake word loop: {e}")
                time.sleep(0.5)
    
    def _run_listen_loop(self):
        """Run the listen-respond loop."""
        while self.running and self.loop_active:
            try:
                self._process_single_command()
                time.sleep(0.3)
            except Exception as e:
                print(f"[ERROR] Command processing error: {e}")
                time.sleep(1)  # Prevent tight loop on error
            except Exception as e:
                print(f"[ERROR] Command processing error: {e}")
    
    def run_console(self):
        """Run in console mode (no GUI)."""
        self.running = True
        
        # Start proactive monitoring
        if self.proactive_monitor:
            self.proactive_monitor.start()
            print("[PROACTIVE] Background monitoring active (battery, weather, reminders)")
        
        def signal_handler(sig, frame):
            print("\n[*] Shutting down Jarvis...")
            self.running = False
        
        signal.signal(signal.SIGINT, signal_handler)
        
        # Greet user
        self.greet()
        
        print("\n" + "="*50)
        
        if self.use_wake_word:
            print(f"[*] Wake word mode: Say '{config.WAKE_WORD}' to activate")
            print("="*50 + "\n")
            
            # Wake word mode: Wait for keyword, then process commands
            while self.running:
                try:
                    # Wait for wake word
                    if self._wait_for_wake_word():
                        # Wake word detected! Enter command mode
                        print("[ACTIVE] Listening for your command...")
                        self.speak("Yes?")
                        self._process_single_command()
                    
                    time.sleep(0.1)
                except KeyboardInterrupt:
                    break
                except Exception as e:
                    print(f"[ERROR] {e}")
                    time.sleep(1)
        else:
            print("[MIC] Jarvis is listening... (Ctrl+C to exit)")
            print("="*50 + "\n")
            
            # Direct mode: No wake word needed
            while self.running:
                try:
                    self._process_single_command()
                    
                    if not self.running:
                        break
                    
                    time.sleep(0.3)
                except KeyboardInterrupt:
                    break
                except Exception as e:
                    print(f"[ERROR] Command processing error: {e}")
                    time.sleep(1)
        
        self.cleanup()
    
    def _wait_for_wake_word(self) -> bool:
        """
        Listen for audio and check if it contains the wake word.
        Returns True when wake word is detected.
        """
        try:
            # Listen for speech
            text = self.stt.listen()  # Normal listen - will detect speech and transcribe
            
            if not text:
                return False
            
            text_lower = text.lower().strip()
            
            # Check for wake word variations
            wake_words = ["jarvis", "hey jarvis", "hello jarvis", "hi jarvis", "ok jarvis", "yo jarvis"]
            
            for wake in wake_words:
                if wake in text_lower:
                    print(f"[WAKE] Wake word detected: '{text}'                    ")
                    return True
            
            # Not a wake word - show what was heard (for debugging)
            print(f"[IGNORE] Heard: '{text}' (not a wake word)          ", end="\r")
            return False
            
        except Exception as e:
            return False
        
    def run_gui(self):
        """Run with GUI interface."""
        try:
            from gui.jarvis_gui import create_gui, PYQT_AVAILABLE
            
            if not PYQT_AVAILABLE:
                print("[WARN] PyQt6 not available. Falling back to console mode.")
                self.run_console()
                return
            
            from PyQt6.QtWidgets import QApplication
            from PyQt6.QtCore import QTimer
            
            app = QApplication.instance()
            if app is None:
                app = QApplication(sys.argv)
            
            self.gui = create_gui(
                on_start_listening=self._on_gui_start_listening,
                on_stop_listening=self._on_gui_stop_listening,
                on_voice_change=self.change_voice,
                on_clear_memory=lambda: self.llm.clear_memory()
            )
            
            # Connect audio levels to visualizer
            def update_visualizer(level: float):
                if self.gui:
                    self.gui.set_waveform([level] * 5)  # Send list for multiple bars/waves
            
            self.stt.on_audio_level = update_visualizer
            self.tts.on_audio_level = update_visualizer
            
            self.running = True
            
            # Start proactive monitoring
            if self.proactive_monitor:
                self.proactive_monitor.start()
                print("[PROACTIVE] Background monitoring active (battery, weather, reminders)")
            
            # Show GUI
            self.gui.show()
            
            # Start wake word detection if enabled
            if self.use_wake_word:
                # Set flag on GUI so button text resets correctly
                self.gui.wake_word_enabled = True
                # Update button text to show wake word instruction
                self.gui.listen_btn.setText("🎤 Say 'Hello Jarvis' to activate")
                self._start_gui_wake_word()
            
            # Greet after a short delay (in background thread to not block Qt)
            def delayed_greet():
                time.sleep(0.5)
                self.greet()
            threading.Thread(target=delayed_greet, daemon=True).start()
            
            # Run Qt event loop
            sys.exit(app.exec())
            
        except ImportError as e:
            print(f"[WARN] GUI import error: {e}")
            print("[*] Falling back to console mode...")
            self.run_console()
    
    def run(self, mode: str = "console"):
        """
        Run Jarvis in specified mode.
        
        Args:
            mode: "console" or "gui"
        """
        if mode == "gui" and self.use_gui:
            self.run_gui()
        else:
            self.run_console()


def main():
    """Entry point."""
    print("""
    +-------------------------------------------------------+
    |                                                       |
    |           J.A.R.V.I.S - Enhanced Edition              |
    |                                                       |
    |           Voice-to-Voice Assistant v2.0               |
    |       LLM + Wake Word + Interrupt + Memory            |
    |           + Face Authentication Security              |
    |                                                       |
    +-------------------------------------------------------+
    """)
    
    # Parse command line arguments
    # GUI is now the default mode - use --console to run without GUI
    use_console = "--console" in sys.argv or "-c" in sys.argv
    use_gui = not use_console  # GUI is default
    use_wake = "--wake" in sys.argv or "-w" in sys.argv
    skip_auth = "--no-auth" in sys.argv
    register_mode = "--register" in sys.argv or "-r" in sys.argv
    
    # ========== FACE AUTHENTICATION ==========
    if config.FACE_AUTH_ENABLED and not skip_auth:
        try:
            from core.face_auth import FaceAuthenticator
            
            print("\n[SECURITY] Face Authentication Required")
            print("=" * 50)
            
            auth = FaceAuthenticator(data_dir=config.FACE_AUTH_DATA_DIR)
            
            # Registration mode
            if register_mode:
                # Get username from command line or prompt
                username = None
                for i, arg in enumerate(sys.argv):
                    if arg in ("--register", "-r") and i + 1 < len(sys.argv):
                        next_arg = sys.argv[i + 1]
                        if not next_arg.startswith("-"):
                            username = next_arg
                            break
                
                result = auth.register_face(username)
                if result.get("success"):
                    print(f"\n[OK] {result['message']}")
                    print("[INFO] You can now run Jarvis without --register to authenticate.")
                else:
                    print(f"\n[ERROR] {result.get('error', 'Registration failed')}")
                return
            
            # Authentication mode
            result = auth.authenticate(timeout=config.FACE_AUTH_TIMEOUT)
            
            if not result.get("authenticated"):
                print("\n" + "=" * 50)
                print("[ACCESS DENIED] Face not recognized.")
                print("=" * 50)
                print("\nOptions:")
                print("  1. Run with --register to add your face")
                print("  2. Run with --no-auth to skip authentication")
                sys.exit(1)
            
            # Authentication successful
            username = result.get("username", "User")
            print("\n" + "=" * 50)
            print(f"[ACCESS GRANTED] Welcome, {username}!")
            print("=" * 50 + "\n")
            
        except ImportError as e:
            print(f"[WARN] Face auth module not available: {e}")
            print("[INFO] Continuing without face authentication...")
        except Exception as e:
            print(f"[ERROR] Face authentication error: {e}")
            print("[INFO] Continuing without face authentication...")
    
    elif skip_auth:
        print("[INFO] Face authentication skipped (--no-auth flag)")
    
    # ========== INITIALIZE AND RUN JARVIS ==========
    try:
        jarvis = EnhancedJarvisAssistant(
            use_gui=use_gui,
            use_wake_word=use_wake
        )
        
        if use_gui:
            jarvis.run("gui")
        else:
            jarvis.run("console")
            
    except KeyboardInterrupt:
        print("\n[*] Goodbye!")
    except Exception as e:
        print(f"[FATAL] Fatal error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
