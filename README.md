# J.A.R.V.I.S. - Advanced Voice-Activated AI Assistant
### *Final Year Minor Project Summary*

![Status](https://img.shields.io/badge/Status-Operational-brightgreen?style=for-the-badge&logo=rocket)
![Python](https://img.shields.io/badge/Python-3.10%2B-blue?style=for-the-badge&logo=python)
![Architecture](https://img.shields.io/badge/Architecture-Modular-orange?style=for-the-badge)

---

## 📋 Abstract
**J.A.R.V.I.S.** (Just A Rather Very Intelligent System) is a sophisticated desktop voice assistant developed as a comprehensive solution for human-computer interaction. It leverages state-of-the-art Natural Language Processing (NLP), Speech Recognition (Faster-Whisper), and Large Language Models (LLM) to create a conversational agent capable of automating system tasks, providing real-time information, and simulating a natural dialogue flow. The project features a futuristic **Iron Man-inspired GUI** built with PyQt6, providing visual feedback through dynamic waveform visualizations.

---

## 🚀 Key Capabilities & Features

### 1. 🧠 Advanced Intelligence
*   **LLM Integration**: Powered by **Llama-3-70b/8b** (via Groq API) for near-instant, context-aware responses to complex queries.
*   **Conversation Memory**: Remembers context from previous turns in the conversation, allowing for follow-up questions and natural flow.
*   **Smart Fallback**: Automatically routes queries to the LLM if regular command handlers cannot process them.

### 2. 🎙️ High-Performance Audio Engine
*   **Real-time Speech-to-Text (STT)**: Utilizes `faster-whisper` (an optimized implementation of OpenAI's Whisper model) for high-accuracy, offline-capable transcription.
*   **Natural Text-to-Speech (TTS)**: Implements `edge-tts` for ultra-realistic neural voices with support for multiple accents (including optimized Indian English).
*   **Interrupt Capability**: Listen-while-speaking architecture allows the user to interrupt the assistant mid-sentence, enabling faster interactions.
*   **Wake Word Detection**: Background energy-based listener for hands-free activation.

### 3. 🖥️ System Automation & Control
*   **Application Management**: Voice commands to *Open* and *Close* desktop applications (Chrome, Spotify, VS Code, Notepad, etc.).
*   **System Controls**: commands to adjust **Volume** and **Brightness** (e.g., *"Set volume to 50%"*, *"Mute system"*).
*   **System Monitoring**: Real-time reporting of **Battery percentage**, **CPU temperature**, and Resource usage.

### 4. 🌐 Internet & Information Services
*   **Real-time Weather**: Fetches live weather data for any city using OpenWeatherMap API.
*   **Global News**: Reads top headlines and news summaries via NewsAPI.
*   **Web Browsing**: Performs Google searches and summaries results.
*   **YouTube Integration**: Searches and plays videos directly on YouTube via voice.
*   **AI Tool Finder**: Specialized agent component to find and recommend trending AI tools.

### 5. 🎨 Futuristic User Interface (GUI)
*   **Iron Man HUD Design**: A sleek, dark-themed interface with cyan accents reminiscent of Sci-Fi interfaces.
*   **Dynamic Visualizer**: Real-time RGB audio visualization that reacts to both input (Microphone) and output (TTS) audio levels.
*   **Interactive Controls**: Buttons for manual listening, memory clearing, and settings adjustment.
*   **Status Indicators**: Visual cues for *Listening*, *Processing*, and *Speaking* states.

---

## ⚙️ Working Principle (Architecture)

The system operates on a **Modular Event-Driven Architecture**:

1.  **Input Layer**:
    *   **Wake Word/Trigger**: Energy detector listens for activation thresholds.
    *   **Audio Capture**: `sounddevice` captures raw audio.
    *   **Transcription**: The audio buffer is processed by the `SpeechToText` engine to generate text.

2.  **Processing Layer (Brain)**:
    *   **Command Parser**: The text is analyzed by the `CommandParser` using regex and semantic matching to identify intent (e.g., "open spotify").
    *   **Intent Routing**:
        *   If a specific command matches (Automation, Weather, System), the corresponding **Feature Module** is executed.
        *   If no command matches, the text is forwarded to the **LLM Brain** (Llama-3) for a generative response.

3.  **Output Layer**:
    *   **Action Execution**: Python scripts execute system calls (e.g., `os.system`, `pycaw` for volume).
    *   **Response Generation**: Text response is sent to the `InterruptibleTTS` engine.
    *   **Audio Synthesis**: Neural speech is generated and played back via `pygame`.
    *   **Visualization**: Audio amplitude data drives the GUI waveform animation in real-time.

---

## 🛠️ Installation & Setup Guide

### Prerequisites
*   OS: Windows 10/11
*   Python: Version 3.10 or higher
*   Internet Connection: Required for LLM, Weather, News, and TTS APIs.

### Step 1: Clone the Repository
```bash
git clone https://github.com/princesingh110/JARVIS-Voice-Assistant.git
cd JARVIS-Voice-Assistant
```

### Step 2: Automatic Setup (Recommended)
1.  Navigate to the project folder.
2.  Double-click the **`install_requirements.bat`** file.
    *   This script will automatically create a secure Python virtual environment (`.venv`).
    *   It will install all required libraries (PyQt6, Torch, Whisper, etc.).

### Step 3: Download ML Models
The speech models are **not included** in the repo due to their size (~264 MB). Download and extract them into a `models/` folder:

| Model | Download Link | Extract To |
| :--- | :--- | :--- |
| **Vosk** (Speech Recognition) | [vosk-model-en-us-0.22-lgraph](https://alphacephei.com/vosk/models/vosk-model-en-us-0.22-lgraph.zip) | `models/vosk/` |
| **Piper** (TTS - Optional) | [en_US-lessac-medium.onnx](https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/lessac/medium/en_US-lessac-medium.onnx) | `models/piper_models/` |

> **Note:** Also download the Piper JSON config: [en_US-lessac-medium.onnx.json](https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/lessac/medium/en_US-lessac-medium.onnx.json) into the same `models/piper_models/` folder.

### Step 4: API Configuration
1.  Copy the example environment file:
    ```bash
    copy .env.example .env
    ```
2.  Open `.env` with a text editor and fill in your **FREE** API keys:
    ```env
    GROQ_API_KEY=gsk_...        # Get from console.groq.com
    WEATHER_API_KEY=...         # Get from openweathermap.org
    NEWS_API_KEY=...            # Get from newsapi.org
    OPENROUTER_API_KEY=...      # Get from openrouter.ai
    ```

### Step 5: Run the Assistant
Double-click the **`run_jarvis.bat`** file to launch the application.

---

## 🗣️ User Guide (Voice Commands)

Once the GUI is open, click the **"Activate"** button or say **"Hello Jarvis"** (if wake word is enabled).

| Category | Example Commands |
| :--- | :--- |
| **General** | "Hello", "How are you?", "Who made you?" |
| **Apps** | "Open Google Chrome", "Close Spotify", "Open Notepad" |
| **System** | "Set volume to 80%", "Mute volume", "System Info", "Battery status" |
| **Web** | "Search for Python tutorials", "Play Iron Man trailer on YouTube" |
| **Info** | "What is the weather in Delhi?", "Tell me the latest news" |
| **Math** | "Calculate 150 times 4", "Solve 25 percent of 800" |
| **AI/Tools** | "Find me an AI tool for video editing", "Suggest an AI for coding" |

---

## 📂 Project Structure

```text
Final Project Minor/
├── jarvis.py              # Main Entry Point (Orchestrator)
├── config.py              # Global Settings (Prompts, Paths, API Keys)
├── .env                   # Secrets & API Keys
├── run_jarvis.bat         # 1-Click Launcher
├── install_requirements.bat # 1-Click Installer
├── gui/
│   └── jarvis_gui.py      # PyQt6 Interface & Visualizer Logic
├── core/
│   ├── llm_brain.py       # LLM Integration (Groq)
│   ├── speech_to_text.py  # ASR Engine (Whisper)
│   ├── enhanced_tts.py    # TTS Engine (Edge-TTS)
│   └── command_parser.py  # Intent Recognition
└── features/
    ├── app_control.py     # Application Automation
    ├── system_control.py  # Volume/Brightness/OS
    ├── web_search.py      # Google Search Scraper
    └── ... (Weather, News, YouTube, etc.)
```

---

## 👨‍💻 Credits & References

**Project By:** Prince Singh
**Submission Year:** 2025

**Libraries Used:**
*   **PyQt6**: GUI Framework
*   **Faster-Whisper**: Speech Recognition
*   **Edge-TTS**: Speech Synthesis
*   **Groq**: LLM Inference
*   **SoundDevice/PyGame**: Audio Processing

---
*Developed for Educational Purposes as a Minor Project.*
