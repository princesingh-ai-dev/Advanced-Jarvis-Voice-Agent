/**
 * Jarvis Web Application - Main JavaScript
 * Handles WebSocket communication, UI updates, and voice interactions
 */

class JarvisApp {
    constructor() {
        this.socket = null;
        this.waveform = null;
        this.holographicOrb = null;
        this.isListening = false;
        this.isSpeaking = false;
        this.isProcessing = false;
        this.audioAnalyser = null;
        this.audioContext = null;

        this.init();
    }

    init() {
        // Initialize waveform (for audio analysis)
        this.waveform = new WaveformVisualizer('waveformCanvas');

        // Initialize Holographic Orb
        this.initHolographicOrb();

        // Connect to WebSocket
        this.connectSocket();

        // Setup event listeners
        this.setupEventListeners();

        // Load conversation history
        this.loadHistory();

        // Load voices
        this.loadVoices();

        // Start audio analysis for orb
        this.initAudioAnalysis();

        console.log('[Jarvis] Application initialized with Holographic Orb');
    }

    initHolographicOrb() {
        // Create the holographic orb visualization
        this.holographicOrb = new HolographicOrb('holographicOrb', {
            size: 280,
            primaryColor: '#00d4ff',
            secondaryColor: '#6366f1',
            accentColor: '#22d3ee',
            glowIntensity: 1.2,
            particleCount: 60,
            ringCount: 5
        });

        console.log('[Jarvis] Holographic Orb initialized');
    }

    initAudioAnalysis() {
        // Set up audio context for microphone visualization
        // This will update the orb based on audio levels
        this.audioUpdateInterval = setInterval(() => {
            if (this.holographicOrb) {
                // Simulate audio levels when listening or speaking
                let audioLevel = 0;
                if (this.isListening) {
                    // Generate smooth random audio levels when listening
                    audioLevel = 0.2 + Math.sin(Date.now() * 0.005) * 0.15 + Math.random() * 0.1;
                } else if (this.isSpeaking) {
                    // More dynamic audio levels when speaking
                    audioLevel = 0.3 + Math.sin(Date.now() * 0.008) * 0.25 + Math.random() * 0.15;
                } else if (this.isProcessing) {
                    // Steady pulse when processing
                    audioLevel = 0.15 + Math.sin(Date.now() * 0.003) * 0.1;
                }
                this.holographicOrb.setAudioLevel(audioLevel);
            }
        }, 50);
    }

    updateOrbState(state) {
        if (this.holographicOrb) {
            this.holographicOrb.setState(state);
        }

        // Update the section container for CSS effects
        const orbSection = document.getElementById('orbSection');
        if (orbSection) {
            orbSection.setAttribute('data-state', state);
        }

        // Update status text
        const orbStatusText = document.getElementById('orbStatusText');
        if (orbStatusText) {
            const statusMessages = {
                'idle': 'SYSTEM READY',
                'listening': 'LISTENING...',
                'processing': 'PROCESSING...',
                'speaking': 'SPEAKING...',
                'error': 'ERROR DETECTED'
            };
            orbStatusText.textContent = statusMessages[state] || 'SYSTEM READY';
        }
    }

    connectSocket() {
        this.socket = io({
            transports: ['websocket', 'polling']
        });

        this.socket.on('connect', () => {
            console.log('[WS] Connected to server');
            this.updateStatus('Connected', 'ready');
        });

        this.socket.on('disconnect', () => {
            console.log('[WS] Disconnected');
            this.updateStatus('Disconnected', 'error');
        });

        this.socket.on('connected', (data) => {
            console.log('[WS] Server message:', data.message);
        });

        this.socket.on('status_update', (data) => {
            if (data.is_listening !== undefined) {
                this.isListening = data.is_listening;
                this.updateListeningUI(data.is_listening);
            }
            if (data.is_speaking !== undefined) {
                this.isSpeaking = data.is_speaking;
                this.updateSpeakingUI(data.is_speaking);
            }
            if (data.is_processing !== undefined) {
                this.isProcessing = data.is_processing;
                this.updateProcessingUI(data.is_processing);
            }
        });

        this.socket.on('transcript', (data) => {
            this.updateTranscript(data.text);
        });

        this.socket.on('response', (data) => {
            this.updateResponse(data.text);
        });

        this.socket.on('new_message', (data) => {
            this.addHistoryItem(data);
        });

        this.socket.on('error', (data) => {
            console.error('[WS] Error:', data.message);
            this.showError(data.message);
        });
    }

    setupEventListeners() {
        // Listen button
        const listenBtn = document.getElementById('listenBtn');
        listenBtn.addEventListener('click', () => this.toggleListening());

        // Stop button
        const stopBtn = document.getElementById('stopBtn');
        stopBtn.addEventListener('click', () => this.stopSpeaking());

        // Voice selection
        const voiceSelect = document.getElementById('voiceSelect');
        voiceSelect.addEventListener('change', (e) => this.changeVoice(e.target.value));

        // Clear history
        const clearBtn = document.getElementById('clearHistoryBtn');
        clearBtn.addEventListener('click', () => this.clearHistory());

        // Settings
        const settingsBtn = document.getElementById('settingsBtn');
        settingsBtn.addEventListener('click', () => this.openSettings());

        // Minimize
        const minimizeBtn = document.getElementById('minimizeBtn');
        minimizeBtn.addEventListener('click', () => this.minimize());

        // Keyboard shortcuts
        document.addEventListener('keydown', (e) => {
            if (e.code === 'Space' && e.target === document.body) {
                e.preventDefault();
                this.toggleListening();
            }
            if (e.code === 'Escape') {
                this.stopSpeaking();
            }
        });
    }

    toggleListening() {
        if (this.isListening) {
            this.stopListening();
        } else {
            this.startListening();
        }
    }

    startListening() {
        this.socket.emit('start_listening');
        this.isListening = true;
        this.updateListeningUI(true);
        this.updateStatus('Listening...', 'listening');
        this.updateOrbState('listening');
        this.waveform.setActive(true);
    }

    stopListening() {
        this.socket.emit('stop_listening');
        this.isListening = false;
        this.updateListeningUI(false);
        this.updateStatus('Ready', 'ready');
        this.updateOrbState('idle');
        this.waveform.setActive(false);
    }

    stopSpeaking() {
        this.socket.emit('stop_speaking');
        this.isSpeaking = false;
        this.updateSpeakingUI(false);
    }

    updateListeningUI(listening) {
        const listenBtn = document.getElementById('listenBtn');
        const statusIndicator = document.getElementById('statusIndicator');

        if (listening) {
            listenBtn.classList.add('active');
            listenBtn.querySelector('.btn-text').textContent = 'Listening...';
            statusIndicator.classList.add('listening');
        } else {
            listenBtn.classList.remove('active');
            listenBtn.querySelector('.btn-text').textContent = 'Start Listening';
            statusIndicator.classList.remove('listening');
        }
    }

    updateSpeakingUI(speaking) {
        const statusIndicator = document.getElementById('statusIndicator');
        const stopBtn = document.getElementById('stopBtn');

        if (speaking) {
            statusIndicator.classList.add('speaking');
            stopBtn.style.display = 'flex';
            this.waveform.setActive(true);
            this.updateStatus('Speaking...', 'speaking');
            this.updateOrbState('speaking');
        } else {
            statusIndicator.classList.remove('speaking');
            stopBtn.style.display = 'none';
            if (!this.isListening) {
                this.waveform.setActive(false);
                if (!this.isProcessing) {
                    this.updateOrbState('idle');
                }
            }
        }
    }

    updateProcessingUI(processing) {
        const statusIndicator = document.getElementById('statusIndicator');

        if (processing) {
            statusIndicator.classList.add('processing');
            this.updateStatus('Processing...', 'processing');
            this.updateOrbState('processing');
        } else {
            statusIndicator.classList.remove('processing');
            if (!this.isSpeaking && !this.isListening) {
                this.updateOrbState('idle');
            }
        }
    }

    updateStatus(text, state) {
        const statusText = document.getElementById('statusText');
        statusText.textContent = text;
    }

    updateTranscript(text) {
        const transcriptText = document.getElementById('transcriptText');
        transcriptText.textContent = `"${text}"`;
        transcriptText.classList.add('highlight');
        setTimeout(() => transcriptText.classList.remove('highlight'), 500);
    }

    updateResponse(text) {
        const responseText = document.getElementById('responseText');
        responseText.textContent = text;
    }

    addHistoryItem(item) {
        const historyList = document.getElementById('historyList');

        const div = document.createElement('div');
        div.className = 'history-item';
        div.innerHTML = `
            <div class="history-timestamp">${this.formatTime(item.timestamp)}</div>
            <div class="history-user">You: ${item.user_message}</div>
            <div class="history-agent">Jarvis: ${item.agent_response}</div>
        `;

        // Insert at beginning (most recent first)
        historyList.insertBefore(div, historyList.firstChild);

        // Keep only last 20 visible
        while (historyList.children.length > 20) {
            historyList.removeChild(historyList.lastChild);
        }
    }

    formatTime(isoString) {
        const date = new Date(isoString);
        return date.toLocaleTimeString('en-US', {
            hour: '2-digit',
            minute: '2-digit'
        });
    }

    async loadHistory() {
        try {
            const response = await fetch('/api/history');
            const history = await response.json();

            const historyList = document.getElementById('historyList');
            historyList.innerHTML = '';

            history.slice(0, 20).forEach(item => {
                this.addHistoryItem(item);
            });
        } catch (error) {
            console.error('[Jarvis] Failed to load history:', error);
        }
    }

    async clearHistory() {
        try {
            await fetch('/api/history', { method: 'DELETE' });
            document.getElementById('historyList').innerHTML = '';
            this.updateResponse('Memory cleared.');
        } catch (error) {
            console.error('[Jarvis] Failed to clear history:', error);
        }
    }

    async loadVoices() {
        try {
            const response = await fetch('/api/voices');
            const data = await response.json();

            const voiceSelect = document.getElementById('voiceSelect');
            voiceSelect.innerHTML = '';

            data.voices.forEach(voice => {
                const option = document.createElement('option');
                option.value = voice.id;
                option.textContent = voice.name;
                if (voice.id === data.current) {
                    option.selected = true;
                }
                voiceSelect.appendChild(option);
            });
        } catch (error) {
            console.error('[Jarvis] Failed to load voices:', error);
        }
    }

    async changeVoice(voiceId) {
        try {
            await fetch('/api/voice', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ voice: voiceId })
            });
            console.log('[Jarvis] Voice changed to:', voiceId);
        } catch (error) {
            console.error('[Jarvis] Failed to change voice:', error);
        }
    }

    async openSettings() {
        // Load current settings first
        try {
            const response = await fetch('/api/settings');
            const settings = await response.json();

            document.getElementById('interruptEnabled').checked = settings.interrupt_enabled;
            document.getElementById('wakeWordEnabled').checked = settings.wake_word_enabled;
        } catch (error) {
            console.error('[Jarvis] Failed to load settings:', error);
        }

        document.getElementById('settingsModal').style.display = 'flex';
    }

    async saveSettings() {
        try {
            const settings = {
                interrupt_enabled: document.getElementById('interruptEnabled').checked,
                wake_word_enabled: document.getElementById('wakeWordEnabled').checked
            };

            await fetch('/api/settings', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(settings)
            });

            console.log('[Jarvis] Settings saved:', settings);
        } catch (error) {
            console.error('[Jarvis] Failed to save settings:', error);
        }
    }

    async interruptSpeech() {
        try {
            await fetch('/api/interrupt', { method: 'POST' });
            this.isSpeaking = false;
            this.updateSpeakingUI(false);
            this.updateResponse('Speech interrupted.');
        } catch (error) {
            console.error('[Jarvis] Failed to interrupt:', error);
        }
    }

    minimize() {
        // Open popup in new window
        window.open('/popup', 'jarvis-popup',
            'width=200,height=200,resizable=no,scrollbars=no');
    }

    showError(message) {
        const responseText = document.getElementById('responseText');
        responseText.textContent = `Error: ${message}`;
        responseText.style.color = '#ef4444';
        this.updateOrbState('error');
        setTimeout(() => {
            responseText.style.color = '';
            this.updateOrbState('idle');
        }, 3000);
    }

    destroy() {
        // Cleanup
        if (this.audioUpdateInterval) {
            clearInterval(this.audioUpdateInterval);
        }
        if (this.holographicOrb) {
            this.holographicOrb.destroy();
        }
    }
}

// Close settings modal
function closeSettings() {
    document.getElementById('settingsModal').style.display = 'none';
}

// Initialize app when DOM is ready
document.addEventListener('DOMContentLoaded', () => {
    window.jarvis = new JarvisApp();
});
