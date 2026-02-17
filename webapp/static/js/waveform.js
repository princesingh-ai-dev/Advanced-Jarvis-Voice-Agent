/**
 * Waveform Visualizer for Jarvis Web Application
 * Animated audio visualization with smooth animations
 */

class WaveformVisualizer {
    constructor(canvasId) {
        this.canvas = document.getElementById(canvasId);
        this.ctx = this.canvas.getContext('2d');
        this.bars = 40;
        this.barValues = new Array(this.bars).fill(0.1);
        this.targetValues = new Array(this.bars).fill(0.1);
        this.isActive = false;
        this.animationId = null;

        // Colors
        this.primaryColor = { r: 0, g: 212, b: 255 };
        this.secondaryColor = { r: 99, g: 102, b: 241 };

        this.resize();
        window.addEventListener('resize', () => this.resize());
        this.animate();
    }

    resize() {
        const rect = this.canvas.parentElement.getBoundingClientRect();
        this.canvas.width = rect.width;
        this.canvas.height = rect.height;
    }

    setActive(active) {
        this.isActive = active;
    }

    updateAudio(levels) {
        if (!levels || levels.length === 0) return;

        for (let i = 0; i < this.bars; i++) {
            const idx = Math.floor(i * levels.length / this.bars);
            this.targetValues[i] = Math.min(1, levels[idx] || 0.1);
        }
    }

    simulateAudio() {
        // Generate random audio-like values for visualization
        for (let i = 0; i < this.bars; i++) {
            if (this.isActive) {
                const base = 0.3 + Math.random() * 0.5;
                const wave = Math.sin(Date.now() / 200 + i * 0.3) * 0.2;
                this.targetValues[i] = Math.max(0.1, Math.min(1, base + wave));
            } else {
                this.targetValues[i] = 0.05 + Math.random() * 0.05;
            }
        }
    }

    animate() {
        // Simulate audio if active (can be replaced with real audio data)
        if (this.isActive) {
            this.simulateAudio();
        } else {
            for (let i = 0; i < this.bars; i++) {
                this.targetValues[i] = 0.05 + Math.random() * 0.03;
            }
        }

        // Smooth interpolation
        for (let i = 0; i < this.bars; i++) {
            const diff = this.targetValues[i] - this.barValues[i];
            this.barValues[i] += diff * 0.2;
        }

        this.draw();
        this.animationId = requestAnimationFrame(() => this.animate());
    }

    draw() {
        const { width, height } = this.canvas;
        this.ctx.clearRect(0, 0, width, height);

        const barWidth = (width / this.bars) * 0.7;
        const gap = (width / this.bars) * 0.3;

        for (let i = 0; i < this.bars; i++) {
            const x = i * (barWidth + gap) + gap / 2;
            const barHeight = Math.max(4, this.barValues[i] * height * 0.8);
            const y = (height - barHeight) / 2;

            // Gradient color based on position
            const t = i / this.bars;
            const r = Math.round(this.primaryColor.r * (1 - t) + this.secondaryColor.r * t);
            const g = Math.round(this.primaryColor.g * (1 - t) + this.secondaryColor.g * t);
            const b = Math.round(this.primaryColor.b * (1 - t) + this.secondaryColor.b * t);

            const alpha = this.isActive ? 0.8 : 0.3;
            this.ctx.fillStyle = `rgba(${r}, ${g}, ${b}, ${alpha})`;

            // Draw rounded bar
            this.ctx.beginPath();
            const radius = barWidth / 2;
            this.ctx.roundRect(x, y, barWidth, barHeight, radius);
            this.ctx.fill();
        }
    }

    destroy() {
        if (this.animationId) {
            cancelAnimationFrame(this.animationId);
        }
    }
}

// Export for use
window.WaveformVisualizer = WaveformVisualizer;
