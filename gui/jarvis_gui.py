"""
JARVIS HUD - Stunning AI Voice Assistant GUI
Siri-style flowing wave animations with glowing orb effects
"""
import sys
import math
import numpy as np
from datetime import datetime
from typing import Optional, Callable, List
import threading
import psutil
import random

try:
    from PyQt6.QtWidgets import (
        QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
        QLabel, QPushButton, QFrame
    )
    from PyQt6.QtCore import Qt, QTimer, pyqtSignal, QObject, QPointF, QRectF
    from PyQt6.QtGui import (
        QPainter, QColor, QPen, QBrush, QLinearGradient, QRadialGradient,
        QFont, QPainterPath
    )
    PYQT_AVAILABLE = True
except ImportError:
    PYQT_AVAILABLE = False
    print("[WARN] PyQt6 not installed. Install with: pip install PyQt6")


if PYQT_AVAILABLE:
    
    class SignalBridge(QObject):
        """Thread-safe signal communication."""
        update_status = pyqtSignal(str)
        update_transcript = pyqtSignal(str)
        update_response = pyqtSignal(str)
        update_waveform = pyqtSignal(list)
        set_listening = pyqtSignal(bool)
        set_speaking = pyqtSignal(bool)
        activate_listening = pyqtSignal()  # Signal to activate listening from wake word
    
    
    class SiriWaveVisualizer(QWidget):
        """Stunning Siri-style flowing wave visualizer with orb effect."""
        
        def __init__(self, parent=None):
            super().__init__(parent)
            self.setMinimumSize(400, 250)
            
            # Animation state
            self.phase = 0
            self.time = 0
            self.is_listening = False
            self.is_speaking = False
            self.audio_level = 0.0
            self.target_audio = 0.0
            
            # Wave parameters
            self.num_waves = 5
            self.wave_points = []
            for i in range(self.num_waves):
                self.wave_points.append({
                    'amplitude': 0.1,
                    'target_amp': 0.1,
                    'phase_offset': i * 0.5,
                    'frequency': 1.5 + i * 0.3,
                    'color_offset': i * 0.2
                })
            
            # Particles for sparkle effect
            self.particles = []
            for _ in range(30):
                self.particles.append({
                    'x': random.random(),
                    'y': random.random() * 0.4 + 0.3,
                    'size': random.random() * 3 + 1,
                    'speed': random.random() * 0.02 + 0.005,
                    'alpha': random.random(),
                    'phase': random.random() * math.pi * 2
                })
            
            # Colors
            self.color_cyan = QColor(0, 220, 255)
            self.color_magenta = QColor(255, 0, 200)
            self.color_purple = QColor(150, 50, 255)
            self.color_white = QColor(255, 255, 255)
            
            # Animation timer (60 FPS)
            self.timer = QTimer(self)
            self.timer.timeout.connect(self._animate)
            self.timer.start(16)
        
        def set_listening(self, listening: bool):
            self.is_listening = listening
            if listening:
                self.target_audio = 0.4
        
        def set_speaking(self, speaking: bool):
            self.is_speaking = speaking
            if speaking:
                self.target_audio = 0.6
        
        def update_audio(self, levels: List[float]):
            if levels:
                self.target_audio = min(1.0, max(0.1, sum(levels) / len(levels) * 2))
        
        def _animate(self):
            self.time += 0.016
            self.phase += 0.05
            
            # Smooth audio level transition
            diff = self.target_audio - self.audio_level
            self.audio_level += diff * 0.15
            
            # Update wave amplitudes based on audio
            for i, wave in enumerate(self.wave_points):
                if self.is_listening or self.is_speaking:
                    base_amp = 0.3 + self.audio_level * 0.5
                    variation = math.sin(self.phase * 0.5 + i) * 0.15
                    wave['target_amp'] = base_amp + variation
                else:
                    wave['target_amp'] = 0.08 + math.sin(self.phase * 0.3 + i * 0.5) * 0.05
                
                amp_diff = wave['target_amp'] - wave['amplitude']
                wave['amplitude'] += amp_diff * 0.1
            
            # Update particles
            for p in self.particles:
                p['x'] += p['speed']
                if p['x'] > 1.2:
                    p['x'] = -0.2
                p['alpha'] = 0.3 + 0.7 * abs(math.sin(self.phase + p['phase']))
            
            # Decay target audio when not active
            if not self.is_listening and not self.is_speaking:
                self.target_audio *= 0.95
            
            self.update()
        
        def paintEvent(self, event):
            painter = QPainter(self)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            
            w = self.width()
            h = self.height()
            center_y = h * 0.5
            
            # Background glow when active
            if self.is_listening or self.is_speaking:
                glow = QRadialGradient(w/2, center_y, w * 0.4)
                if self.is_speaking:
                    glow.setColorAt(0, QColor(0, 255, 200, 40))
                    glow.setColorAt(0.5, QColor(0, 200, 255, 20))
                else:
                    glow.setColorAt(0, QColor(0, 180, 255, 40))
                    glow.setColorAt(0.5, QColor(150, 50, 255, 20))
                glow.setColorAt(1, QColor(0, 0, 0, 0))
                painter.fillRect(0, 0, w, h, glow)
            
            # Draw flowing waves
            for i, wave in enumerate(self.wave_points):
                self._draw_wave(painter, w, h, center_y, wave, i)
            
            # Draw center glow/orb effect
            self._draw_center_orb(painter, w, center_y)
            
            # Draw particles
            self._draw_particles(painter, w, h)
        
        def _draw_wave(self, painter, w, h, center_y, wave, index):
            """Draw a single flowing wave with gradient."""
            path = QPainterPath()
            
            amp = wave['amplitude'] * h * 0.3
            freq = wave['frequency']
            phase_off = wave['phase_offset']
            
            # Create smooth wave path
            points = []
            for x in range(0, w + 10, 3):
                t = x / w
                
                # Complex wave formula for organic feel
                y_offset = amp * math.sin(t * math.pi * freq + self.phase + phase_off)
                y_offset += amp * 0.3 * math.sin(t * math.pi * freq * 2.1 + self.phase * 1.3)
                y_offset += amp * 0.15 * math.sin(t * math.pi * freq * 3.7 + self.phase * 0.7)
                
                # Envelope - stronger in center
                envelope = abs(math.sin(t * math.pi)) ** 0.5
                y_offset *= envelope
                
                points.append(QPointF(float(x), float(center_y + y_offset)))
            
            if points:
                path.moveTo(points[0])
                for p in points[1:]:
                    path.lineTo(p)
            
            # Gradient color along the wave - RGB Rainbow effect
            gradient = QLinearGradient(0, 0, w, 0)
            
            # Calculate phase offset for animated RGB cycling
            phase_shift = self.phase * 0.5 + index * 0.3
            
            if self.is_speaking or self.is_listening:
                # Full RGB rainbow gradient with animation
                alpha = 150 + index * 20
                
                # Create rainbow stops that shift with animation
                for i in range(7):
                    pos = i / 6.0
                    hue = (pos + phase_shift) % 1.0
                    # Convert HSV to RGB (simplified)
                    h = hue * 6
                    x = 1 - abs(h % 2 - 1)
                    if h < 1:
                        r, g, b = 1, x, 0
                    elif h < 2:
                        r, g, b = x, 1, 0
                    elif h < 3:
                        r, g, b = 0, 1, x
                    elif h < 4:
                        r, g, b = 0, x, 1
                    elif h < 5:
                        r, g, b = x, 0, 1
                    else:
                        r, g, b = 1, 0, x
                    
                    gradient.setColorAt(pos, QColor(int(r * 255), int(g * 255), int(b * 255), alpha))
            else:
                # Subtle RGB when idle
                alpha = 40 + index * 15
                gradient.setColorAt(0, QColor(150, 50, 100, alpha))
                gradient.setColorAt(0.33, QColor(50, 150, 100, alpha))
                gradient.setColorAt(0.66, QColor(50, 100, 150, alpha))
                gradient.setColorAt(1, QColor(150, 50, 100, alpha))
            
            pen = QPen(QBrush(gradient), 2 + (self.num_waves - index) * 0.5)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            painter.setPen(pen)
            painter.drawPath(path)
            
            # Draw glow effect for active waves
            if (self.is_listening or self.is_speaking) and index < 3:
                glow_pen = QPen(QBrush(gradient), 8 + (3 - index) * 3)
                glow_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
                painter.setOpacity(0.15)
                painter.setPen(glow_pen)
                painter.drawPath(path)
                painter.setOpacity(1.0)
        
        def _draw_center_orb(self, painter, w, center_y):
            """Draw glowing center orb."""
            orb_radius = 30 + self.audio_level * 20
            pulse = math.sin(self.phase * 2) * 5
            orb_radius += pulse
            
            orb_x = w / 2
            orb_y = center_y
            
            # Outer glow
            for i in range(3):
                glow_r = orb_radius + 20 + i * 15
                alpha = 30 - i * 10
                
                if self.is_speaking:
                    color = QColor(0, 255, 200, alpha)
                elif self.is_listening:
                    color = QColor(0, 200, 255, alpha)
                else:
                    color = QColor(100, 100, 200, alpha // 2)
                
                painter.setBrush(QBrush(color))
                painter.setPen(Qt.PenStyle.NoPen)
                painter.drawEllipse(QRectF(orb_x - glow_r, orb_y - glow_r, glow_r * 2, glow_r * 2))
            
            # Core orb
            core_gradient = QRadialGradient(orb_x, orb_y, orb_radius)
            if self.is_speaking:
                core_gradient.setColorAt(0, QColor(200, 255, 255, 255))
                core_gradient.setColorAt(0.3, QColor(0, 255, 200, 200))
                core_gradient.setColorAt(0.7, QColor(0, 200, 180, 100))
                core_gradient.setColorAt(1, QColor(0, 150, 150, 0))
            elif self.is_listening:
                core_gradient.setColorAt(0, QColor(220, 240, 255, 255))
                core_gradient.setColorAt(0.3, QColor(0, 200, 255, 200))
                core_gradient.setColorAt(0.7, QColor(100, 100, 255, 100))
                core_gradient.setColorAt(1, QColor(150, 0, 200, 0))
            else:
                core_gradient.setColorAt(0, QColor(150, 150, 200, 150))
                core_gradient.setColorAt(0.5, QColor(80, 80, 150, 80))
                core_gradient.setColorAt(1, QColor(50, 50, 100, 0))
            
            painter.setBrush(QBrush(core_gradient))
            painter.drawEllipse(QRectF(orb_x - orb_radius, orb_y - orb_radius, 
                                      orb_radius * 2, orb_radius * 2))
        
        def _draw_particles(self, painter, w, h):
            """Draw sparkle particles."""
            if not (self.is_listening or self.is_speaking):
                return
            
            for p in self.particles:
                x = p['x'] * w
                y = p['y'] * h + math.sin(self.phase + p['phase']) * 20
                size = p['size'] * (0.5 + self.audio_level)
                alpha = int(p['alpha'] * 200 * self.audio_level)
                
                if self.is_speaking:
                    color = QColor(200, 255, 255, alpha)
                else:
                    color = QColor(200, 200, 255, alpha)
                
                painter.setBrush(QBrush(color))
                painter.setPen(Qt.PenStyle.NoPen)
                painter.drawEllipse(QRectF(x - size, y - size, size * 2, size * 2))
    
    
    class SystemStatsWidget(QWidget):
        """Compact system stats display."""
        
        def __init__(self, parent=None):
            super().__init__(parent)
            layout = QVBoxLayout(self)
            layout.setSpacing(5)
            layout.setContentsMargins(0, 0, 0, 0)
            
            title = QLabel("SYSTEM")
            title.setStyleSheet("color: #00AACC; font-size: 11px; font-weight: bold;")
            layout.addWidget(title)
            
            self.cpu_label = QLabel("CPU: --%")
            self.ram_label = QLabel("RAM: --%") 
            self.power_label = QLabel("PWR: --%")
            
            for lbl in [self.cpu_label, self.ram_label, self.power_label]:
                lbl.setStyleSheet("color: #00D4FF; font-size: 10px; font-family: Consolas;")
                layout.addWidget(lbl)
            
            self.timer = QTimer(self)
            self.timer.timeout.connect(self._update)
            self.timer.start(2000)
            self._update()
        
        def _update(self):
            try:
                self.cpu_label.setText(f"CPU: {psutil.cpu_percent():.0f}%")
                self.ram_label.setText(f"RAM: {psutil.virtual_memory().percent:.0f}%")
                bat = psutil.sensors_battery()
                self.power_label.setText(f"PWR: {bat.percent:.0f}%" if bat else "PWR: AC")
            except:
                pass
    
    
    class TimeWidget(QWidget):
        """Time display widget."""
        
        def __init__(self, parent=None):
            super().__init__(parent)
            layout = QVBoxLayout(self)
            layout.setSpacing(0)
            layout.setContentsMargins(0, 0, 0, 0)
            
            self.time_label = QLabel("00:00")
            self.time_label.setStyleSheet("""
                color: #00D4FF; font-size: 42px; font-weight: bold;
                font-family: 'Segoe UI', Consolas;
            """)
            self.time_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            layout.addWidget(self.time_label)
            
            self.date_label = QLabel("")
            self.date_label.setStyleSheet("color: #0088AA; font-size: 12px;")
            self.date_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            layout.addWidget(self.date_label)
            
            self.timer = QTimer(self)
            self.timer.timeout.connect(self._update)
            self.timer.start(1000)
            self._update()
        
        def _update(self):
            now = datetime.now()
            self.time_label.setText(now.strftime("%H:%M"))
            self.date_label.setText(now.strftime("%A, %d %b"))
    
    
    class JarvisGUI(QMainWindow):
        """Modern Jarvis HUD with Siri-style animations."""
        
        def __init__(
            self,
            on_start_listening: Optional[Callable] = None,
            on_stop_listening: Optional[Callable] = None,
            on_voice_change: Optional[Callable] = None,
            on_clear_memory: Optional[Callable] = None
        ):
            super().__init__()
            
            self.on_start_listening = on_start_listening
            self.on_stop_listening = on_stop_listening
            self.on_voice_change = on_voice_change
            self.on_clear_memory = on_clear_memory
            
            self.signals = SignalBridge()
            self.signals.update_status.connect(self._update_status)
            self.signals.update_transcript.connect(self._update_transcript)
            self.signals.update_response.connect(self._update_response)
            self.signals.update_waveform.connect(self._update_waveform)
            self.signals.set_listening.connect(self._set_listening)
            self.signals.set_speaking.connect(self._set_speaking)
            self.signals.activate_listening.connect(self._activate_from_wake_word)
            
            self._setup_ui()
            self.is_listening = False
            self.is_speaking = False
        
        def _setup_ui(self):
            self.setWindowTitle("J.A.R.V.I.S")
            self.setMinimumSize(800, 550)
            self.resize(1000, 650)
            
            # Always on top
            self.setWindowFlags(self.windowFlags() | Qt.WindowType.WindowStaysOnTopHint)
            
            self.setStyleSheet("QMainWindow { background-color: #050510; }")
            
            central = QWidget()
            self.setCentralWidget(central)
            main_layout = QVBoxLayout(central)
            main_layout.setContentsMargins(25, 20, 25, 20)
            main_layout.setSpacing(15)
            
            # Header
            header = QHBoxLayout()
            
            title = QLabel("J.A.R.V.I.S")
            title.setStyleSheet("""
                color: #00D4FF; font-size: 26px; font-weight: bold;
                letter-spacing: 4px;
            """)
            header.addWidget(title)
            header.addStretch()
            
            self.status_label = QLabel("● READY")
            self.status_label.setStyleSheet("""
                color: #00CC88; font-size: 13px; font-weight: bold;
            """)
            header.addWidget(self.status_label)
            
            main_layout.addLayout(header)
            
            # Content
            content = QHBoxLayout()
            content.setSpacing(20)
            
            # Left - Stats
            left = QVBoxLayout()
            self.stats = SystemStatsWidget()
            left.addWidget(self.stats)
            left.addStretch()
            content.addLayout(left)
            
            # Center - Visualizer + Messages
            center = QVBoxLayout()
            center.setSpacing(15)
            
            self.visualizer = SiriWaveVisualizer()
            center.addWidget(self.visualizer, stretch=1)
            
            # Messages container
            msg_frame = QFrame()
            msg_frame.setStyleSheet("""
                QFrame {
                    background-color: rgba(0, 40, 60, 40);
                    border: 1px solid rgba(0, 150, 200, 40);
                    border-radius: 10px;
                }
            """)
            msg_layout = QVBoxLayout(msg_frame)
            msg_layout.setContentsMargins(15, 12, 15, 12)
            msg_layout.setSpacing(10)
            
            # User message
            you_lbl = QLabel("YOU")
            you_lbl.setStyleSheet("color: #666; font-size: 10px; font-weight: bold;")
            msg_layout.addWidget(you_lbl)
            
            self.transcript_label = QLabel("")
            self.transcript_label.setWordWrap(True)
            self.transcript_label.setStyleSheet("""
                color: #FFF; font-size: 14px; padding: 5px 0;
            """)
            msg_layout.addWidget(self.transcript_label)
            
            jarvis_lbl = QLabel("JARVIS")
            jarvis_lbl.setStyleSheet("color: #00AACC; font-size: 10px; font-weight: bold;")
            msg_layout.addWidget(jarvis_lbl)
            
            self.response_label = QLabel("")
            self.response_label.setWordWrap(True)
            self.response_label.setStyleSheet("""
                color: #00D4FF; font-size: 14px; padding: 5px 0;
            """)
            msg_layout.addWidget(self.response_label)
            
            center.addWidget(msg_frame)
            content.addLayout(center, stretch=1)
            
            # Right - Time
            right = QVBoxLayout()
            self.time_widget = TimeWidget()
            right.addWidget(self.time_widget)
            right.addStretch()
            content.addLayout(right)
            
            main_layout.addLayout(content, stretch=1)
            
            # Controls
            controls = QHBoxLayout()
            controls.setSpacing(12)
            
            self.listen_btn = QPushButton("● Click to activate listening")
            self.listen_btn.setMinimumHeight(45)
            self.listen_btn.setStyleSheet("""
                QPushButton {
                    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                        stop:0 rgba(0, 150, 200, 50), stop:1 rgba(0, 100, 180, 50));
                    color: #00D4FF; border: 2px solid #00AACC;
                    border-radius: 8px; font-size: 15px; font-weight: bold;
                    padding: 0 30px;
                }
                QPushButton:hover {
                    background: rgba(0, 180, 220, 80);
                }
            """)
            self.listen_btn.clicked.connect(self._toggle_listening)
            controls.addWidget(self.listen_btn, stretch=1)
            
            clear_btn = QPushButton("CLEAR")
            clear_btn.setStyleSheet("""
                QPushButton {
                    background: rgba(80, 40, 40, 50); color: #AA6666;
                    border: 1px solid #664444; border-radius: 6px;
                    padding: 10px 20px; font-size: 12px;
                }
                QPushButton:hover { background: rgba(100, 50, 50, 80); }
            """)
            clear_btn.clicked.connect(self._on_clear_memory)
            controls.addWidget(clear_btn)
            
            exit_btn = QPushButton("EXIT")
            exit_btn.setStyleSheet("""
                QPushButton {
                    background: rgba(50, 50, 50, 50); color: #888;
                    border: 1px solid #444; border-radius: 6px;
                    padding: 10px 20px; font-size: 12px;
                }
                QPushButton:hover { background: rgba(80, 40, 40, 80); color: #F66; }
            """)
            exit_btn.clicked.connect(self.close)
            controls.addWidget(exit_btn)
            
            main_layout.addLayout(controls)
        
        def _toggle_listening(self):
            if self.is_listening:
                self.is_listening = False
                # Check if wake word mode is enabled (set externally)
                if hasattr(self, 'wake_word_enabled') and self.wake_word_enabled:
                    self.listen_btn.setText("🎤 Say 'Hello Jarvis' to activate")
                else:
                    self.listen_btn.setText("● Click to activate listening")
                self.listen_btn.setStyleSheet("""
                    QPushButton {
                        background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                            stop:0 rgba(0, 150, 200, 50), stop:1 rgba(0, 100, 180, 50));
                        color: #00D4FF; border: 2px solid #00AACC;
                        border-radius: 8px; font-size: 15px; font-weight: bold;
                        padding: 0 30px;
                    }
                    QPushButton:hover { background: rgba(0, 180, 220, 80); }
                """)
                self.visualizer.set_listening(False)
                self.status_label.setText("● READY")
                self.status_label.setStyleSheet("color: #00CC88; font-size: 13px; font-weight: bold;")
                if self.on_stop_listening:
                    threading.Thread(target=self.on_stop_listening, daemon=True).start()
            else:
                self.is_listening = True
                self.listen_btn.setText("■ STOP")
                self.listen_btn.setStyleSheet("""
                    QPushButton {
                        background: rgba(200, 50, 50, 60); color: #FF8888;
                        border: 2px solid #AA4444; border-radius: 8px;
                        font-size: 15px; font-weight: bold; padding: 0 30px;
                    }
                    QPushButton:hover { background: rgba(200, 50, 50, 100); }
                """)
                self.visualizer.set_listening(True)
                self.status_label.setText("● LISTENING")
                self.status_label.setStyleSheet("color: #00D4FF; font-size: 13px; font-weight: bold;")
                if self.on_start_listening:
                    threading.Thread(target=self.on_start_listening, daemon=True).start()
        
        def _on_clear_memory(self):
            if self.on_clear_memory:
                self.on_clear_memory()
            self.response_label.setText("Memory cleared.")
        
        def _update_status(self, text: str):
            self.status_label.setText(f"● {text.upper()}")
        
        def _update_transcript(self, text: str):
            self.transcript_label.setText(text)
        
        def _update_response(self, text: str):
            self.response_label.setText(text)
        
        def _update_waveform(self, levels: list):
            self.visualizer.update_audio(levels)
        
        def _set_listening(self, listening: bool):
            self.is_listening = listening
            self.visualizer.set_listening(listening)
        
        def _set_speaking(self, speaking: bool):
            self.is_speaking = speaking
            self.visualizer.set_speaking(speaking)
            if speaking:
                self.status_label.setText("● SPEAKING")
                self.status_label.setStyleSheet("color: #00FFAA; font-size: 13px; font-weight: bold;")
        
        def _activate_from_wake_word(self):
            """Handle wake word activation - simulate clicking the listen button."""
            if not self.is_listening:
                # Manually set to listening state
                self.is_listening = True
                self.listen_btn.setText("■ STOP")
                self.listen_btn.setStyleSheet("""
                    QPushButton {
                        background: rgba(200, 50, 50, 60); color: #FF8888;
                        border: 2px solid #AA4444; border-radius: 8px;
                        font-size: 15px; font-weight: bold; padding: 0 30px;
                    }
                    QPushButton:hover { background: rgba(200, 50, 50, 100); }
                """)
                self.visualizer.set_listening(True)
                self.status_label.setText("● LISTENING")
                self.status_label.setStyleSheet("color: #00D4FF; font-size: 13px; font-weight: bold;")
                # Start the listening callback
                if self.on_start_listening:
                    threading.Thread(target=self.on_start_listening, daemon=True).start()
        
        # Public API
        def set_status(self, text: str):
            self.signals.update_status.emit(text)
        
        def set_transcript(self, text: str):
            self.signals.update_transcript.emit(text)
        
        def set_response(self, text: str):
            self.signals.update_response.emit(text)
        
        def set_waveform(self, levels: List[float]):
            self.signals.update_waveform.emit(levels)
        
        def set_listening_state(self, listening: bool):
            self.signals.set_listening.emit(listening)
        
        def set_speaking_state(self, speaking: bool):
            self.signals.set_speaking.emit(speaking)
        
        def trigger_listening(self):
            """Thread-safe method to trigger listening mode from wake word detection."""
            self.signals.activate_listening.emit()


def create_gui(
    on_start_listening: Optional[Callable] = None,
    on_stop_listening: Optional[Callable] = None,
    on_voice_change: Optional[Callable] = None,
    on_clear_memory: Optional[Callable] = None
) -> Optional['JarvisGUI']:
    if not PYQT_AVAILABLE:
        return None
    
    gui = JarvisGUI(
        on_start_listening=on_start_listening,
        on_stop_listening=on_stop_listening,
        on_voice_change=on_voice_change,
        on_clear_memory=on_clear_memory
    )
    return gui


if __name__ == "__main__":
    if PYQT_AVAILABLE:
        app = QApplication(sys.argv)
        gui = JarvisGUI()
        gui.show()
        
        # Demo
        from PyQt6.QtCore import QTimer
        QTimer.singleShot(1000, lambda: gui.set_transcript("Hello Jarvis"))
        QTimer.singleShot(2000, lambda: gui.set_response("Hello! How can I help you today?"))
        QTimer.singleShot(3000, lambda: gui.visualizer.set_listening(True))
        
        sys.exit(app.exec())
