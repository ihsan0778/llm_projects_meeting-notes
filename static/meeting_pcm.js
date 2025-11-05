class PCMMeetingCapture {
    constructor() {
        this.isRecording = false;
        this.isPaused = false;
        this.startTime = null;
        this.timerInterval = null;
        this.transcriptionCount = 0;
        this.actionCount = 0;
        this.keyPointCount = 0;
        
        // Track displayed content to prevent duplicates
        this.displayedNotes = new Set();
        this.displayedActions = new Set();
        
        // Audio processing
        this.audioContext = null;
        this.audioSource = null;
        this.scriptProcessor = null;
        this.audioStream = null;
        
        // PCM buffer
        this.pcmBuffer = [];
        this.bufferSize = 4096; // Process every 4096 samples
        this.sampleRate = 16000;
        
        this.initializeElements();
        this.bindEvents();
    }
    
    initializeElements() {
        this.startBtn = document.getElementById('startBtn');
        this.stopBtn = document.getElementById('stopBtn');
        this.pauseBtn = document.getElementById('pauseBtn');
        this.timer = document.getElementById('timer');
        this.recordingDot = document.getElementById('recordingDot');
        this.recordingStatus = document.getElementById('recordingStatus');
        this.liveTranscription = document.getElementById('liveTranscription');
        this.liveNotes = document.getElementById('liveNotes');
        this.liveActions = document.getElementById('liveActions');
        this.wordCount = document.getElementById('wordCount');
        this.actionCountEl = document.getElementById('actionCount');
        this.keyPointCountEl = document.getElementById('keyPointCount');
    }
    
    bindEvents() {
        this.startBtn.addEventListener('click', () => this.startMeeting());
        this.stopBtn.addEventListener('click', () => this.stopMeeting());
        this.pauseBtn.addEventListener('click', () => this.togglePause());
        
        // Test microphone on page load
        this.testMicrophoneAccess();
    }
    
    async testMicrophoneAccess() {
        try {
            console.log('Testing microphone access...');
            const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
            console.log('Microphone test successful');
            
            // Test AudioContext
            const audioContext = new (window.AudioContext || window.webkitAudioContext)({
                sampleRate: 16000
            });
            
            if (audioContext.state === 'running') {
                this.showMicrophoneStatus('Microphone access: ✅ Ready (PCM processing available)');
            } else {
                this.showMicrophoneStatus('Microphone access: ⚠️ Ready (AudioContext suspended)');
            }
            
            // Clean up test
            stream.getTracks().forEach(track => track.stop());
            audioContext.close();
            
        } catch (error) {
            console.error('Microphone test failed:', error);
            this.showMicrophoneStatus('Microphone access: ❌ Failed - Check permissions');
        }
    }
    
    showMicrophoneStatus(message) {
        let statusElement = document.getElementById('micStatus');
        if (!statusElement) {
            statusElement = document.createElement('div');
            statusElement.id = 'micStatus';
            statusElement.style.cssText = 'position: fixed; top: 10px; right: 10px; background: #f8f9fa; padding: 10px; border-radius: 5px; border: 1px solid #dee2e6; z-index: 1000; font-size: 12px;';
            document.body.appendChild(statusElement);
        }
        statusElement.textContent = message;
        
        setTimeout(() => {
            if (statusElement) {
                statusElement.remove();
            }
        }, 5000);
    }
    
    async startMeeting() {
        try {
            console.log('Starting PCM-based meeting capture...');
            
            // Clear previous content
            this.clearDisplayedContent();
            
            // Request microphone permission with enhanced audio settings
            this.audioStream = await navigator.mediaDevices.getUserMedia({
                audio: {
                    echoCancellation: true,
                    noiseSuppression: true,
                    autoGainControl: true,
                    sampleRate: 16000,
                    channelCount: 1,
                    volume: 1.0,
                    latency: 0.01
                }
            });
            
            if (!this.audioStream) {
                throw new Error('No audio stream available');
            }
            
            console.log('Audio stream obtained:', this.audioStream);
            
            // Start recording on server
            const response = await fetch('/start-recording', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({
                    title: document.getElementById('meetingTitle').value || 'Untitled Meeting',
                    participants: document.getElementById('meetingParticipants').value || '',
                    agenda: document.getElementById('meetingAgenda').value || ''
                })
            });
            
            if (response.ok) {
                this.isRecording = true;
                this.startTime = new Date();
                this.startTimer();
                this.updateUI();
                this.startPCMRecording();
                this.startLiveTranscription();
                console.log('PCM meeting started successfully');
            } else {
                alert('Failed to start recording');
            }
        } catch (error) {
            console.error('Error starting meeting:', error);
            alert(`Error accessing microphone: ${error.message}\n\nPlease:\n1. Check microphone permissions\n2. Make sure microphone is connected\n3. Try refreshing the page`);
        }
    }
    
    async stopMeeting() {
        this.isRecording = false;
        this.isPaused = false;
        this.stopTimer();
        this.stopPCMRecording();
        this.updateUI();
        
        // Stop recording on server and get summary
        try {
            const response = await fetch('/stop-recording', { method: 'POST' });
            const data = await response.json();
            
            if (data.success) {
                this.showMeetingSummary(data.summary);
            }
        } catch (error) {
            console.error('Error stopping meeting:', error);
        }
    }
    
    togglePause() {
        this.isPaused = !this.isPaused;
        this.updateUI();
        
        if (this.isPaused) {
            this.stopTimer();
        } else {
            this.startTimer();
        }
    }
    
    startTimer() {
        this.timerInterval = setInterval(() => {
            if (!this.isPaused && this.startTime) {
                const elapsed = new Date() - this.startTime;
                this.updateTimer(elapsed);
            }
        }, 1000);
    }
    
    stopTimer() {
        if (this.timerInterval) {
            clearInterval(this.timerInterval);
            this.timerInterval = null;
        }
    }
    
    updateTimer(elapsed) {
        const hours = Math.floor(elapsed / 3600000);
        const minutes = Math.floor((elapsed % 3600000) / 60000);
        const seconds = Math.floor((elapsed % 60000) / 1000);
        
        this.timer.textContent = 
            `${hours.toString().padStart(2, '0')}:${minutes.toString().padStart(2, '0')}:${seconds.toString().padStart(2, '0')}`;
    }
    
    updateUI() {
        this.startBtn.disabled = this.isRecording;
        this.stopBtn.disabled = !this.isRecording;
        this.pauseBtn.disabled = !this.isRecording;
        
        if (this.isRecording && !this.isPaused) {
            this.recordingDot.classList.add('recording');
            this.recordingStatus.textContent = 'Recording';
            this.pauseBtn.innerHTML = '<i class="fas fa-pause"></i> Pause';
        } else if (this.isPaused) {
            this.recordingDot.classList.remove('recording');
            this.recordingStatus.textContent = 'Paused';
            this.pauseBtn.innerHTML = '<i class="fas fa-play"></i> Resume';
        } else {
            this.recordingDot.classList.remove('recording');
            this.recordingStatus.textContent = 'Stopped';
        }
    }
    
    startPCMRecording() {
        if (!this.audioStream) {
            console.error('No audio stream available for PCM recording');
            return;
        }
        
        try {
            // Create AudioContext
            this.audioContext = new (window.AudioContext || window.webkitAudioContext)({
                sampleRate: 16000
            });
            
            // Resume AudioContext if suspended
            if (this.audioContext.state === 'suspended') {
                this.audioContext.resume();
            }
            
            // Create audio source
            this.audioSource = this.audioContext.createMediaStreamSource(this.audioStream);
            
            // Create script processor for real-time PCM processing
            this.scriptProcessor = this.audioContext.createScriptProcessor(this.bufferSize, 1, 1);
            
            this.scriptProcessor.onaudioprocess = (event) => {
                if (!this.isRecording || this.isPaused) {
                    return;
                }
                
                const inputBuffer = event.inputBuffer;
                const inputData = inputBuffer.getChannelData(0);
                
                // Calculate audio level for monitoring
                const audioLevel = Math.sqrt(inputData.reduce((sum, val) => sum + val * val, 0) / inputData.length);
                
                // Only process if audio level is above threshold
                if (audioLevel > 0.01) {
                    console.log(`Audio level: ${(audioLevel * 100).toFixed(1)}%`);
                    
                    // Convert float32 to int16 PCM
                    const pcmData = new Int16Array(inputData.length);
                    for (let i = 0; i < inputData.length; i++) {
                        pcmData[i] = Math.max(-32768, Math.min(32767, inputData[i] * 32768));
                    }
                    
                    // Send PCM data to server
                    this.sendPCMData(pcmData);
                } else {
                    console.log('Audio too quiet, skipping...');
                }
            };
            
            // Connect audio processing
            this.audioSource.connect(this.scriptProcessor);
            this.scriptProcessor.connect(this.audioContext.destination);
            
            console.log('PCM recording started');
            
        } catch (error) {
            console.error('Error starting PCM recording:', error);
        }
    }
    
    stopPCMRecording() {
        if (this.scriptProcessor) {
            this.scriptProcessor.disconnect();
            this.scriptProcessor = null;
        }
        
        if (this.audioSource) {
            this.audioSource.disconnect();
            this.audioSource = null;
        }
        
        if (this.audioContext) {
            this.audioContext.close();
            this.audioContext = null;
        }
        
        if (this.audioStream) {
            this.audioStream.getTracks().forEach(track => track.stop());
            this.audioStream = null;
        }
        
        console.log('PCM recording stopped');
    }
    
    async sendPCMData(pcmData) {
        try {
            // Convert PCM data to base64
            const base64PCM = btoa(String.fromCharCode(...new Uint8Array(pcmData.buffer)));
            
            // Send to server
            const response = await fetch('/upload-pcm-audio', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({
                    pcm_data: base64PCM
                })
            });
            
            if (response.ok) {
                const data = await response.json();
                if (data.transcription && data.transcription.trim()) {
                    console.log('Transcription received:', data.transcription);
                    this.updateLiveTranscription(data.transcription);
                }
                if (data.notes && data.notes.trim()) {
                    console.log('Notes received:', data.notes);
                    this.updateLiveNotes(data.notes);
                }
                if (data.actions && data.actions.trim()) {
                    console.log('Actions received:', data.actions);
                    this.updateLiveActions(data.actions);
                }
            } else {
                console.error('Server error:', response.status);
            }
        } catch (error) {
            console.error('Error sending PCM data:', error);
        }
    }
    
    async startLiveTranscription() {
        // Get live transcription updates
        setInterval(async () => {
            if (this.isRecording && !this.isPaused) {
                try {
                    const response = await fetch('/get-live-transcription');
                    if (response.ok) {
                        const data = await response.json();
                        
                        // Update transcription
                        if (data.transcription && data.transcription.trim()) {
                            this.updateLiveTranscription(data.transcription);
                        }
                        
                        // Update notes
                        if (data.notes && data.notes.trim()) {
                            this.updateLiveNotes(data.notes);
                        }
                        
                        // Update actions
                        if (data.actions && data.actions.trim()) {
                            this.updateLiveActions(data.actions);
                        }
                        
                        // Update stats
                        if (data.stats) {
                            this.updateStats(data.stats);
                        }
                    }
                } catch (error) {
                    console.error('Error getting live transcription:', error);
                }
            }
        }, 2000);
    }
    
    updateLiveTranscription(text) {
        if (text && text.trim()) {
            const textElement = document.createElement('div');
            textElement.className = 'live-text';
            textElement.textContent = text;
            
            this.liveTranscription.appendChild(textElement);
            this.liveTranscription.scrollTop = this.liveTranscription.scrollHeight;
            
            // Update word count
            this.transcriptionCount += text.split(' ').length;
            this.wordCount.textContent = this.transcriptionCount;
        }
    }
    
    updateLiveNotes(notes) {
        if (notes && notes.trim() && !this.displayedNotes.has(notes)) {
            this.displayedNotes.add(notes);
            
            const noteElement = document.createElement('div');
            noteElement.className = 'note-item';
            noteElement.textContent = notes;
            
            this.liveNotes.appendChild(noteElement);
            this.liveNotes.scrollTop = this.liveNotes.scrollHeight;
            
            this.keyPointCount++;
            this.keyPointCountEl.textContent = this.keyPointCount;
        }
    }
    
    updateLiveActions(actions) {
        if (actions && actions.trim() && !this.displayedActions.has(actions)) {
            this.displayedActions.add(actions);
            
            const actionElement = document.createElement('div');
            actionElement.className = 'action-item';
            actionElement.textContent = actions;
            
            this.liveActions.appendChild(actionElement);
            this.liveActions.scrollTop = this.liveActions.scrollHeight;
            
            this.actionCount++;
            this.actionCountEl.textContent = this.actionCount;
        }
    }
    
    updateStats(stats) {
        this.wordCount.textContent = stats.total_words || 0;
        this.actionCountEl.textContent = stats.total_actions || 0;
        this.keyPointCountEl.textContent = stats.total_notes || 0;
    }
    
    clearDisplayedContent() {
        // Clear displayed content tracking
        this.displayedNotes.clear();
        this.displayedActions.clear();
        
        // Clear UI elements
        if (this.liveNotes) {
            this.liveNotes.innerHTML = '<p class="text-muted">Notes will appear here...</p>';
        }
        if (this.liveActions) {
            this.liveActions.innerHTML = '<p class="text-muted">Action items will appear here...</p>';
        }
        if (this.liveTranscription) {
            this.liveTranscription.innerHTML = '<p class="text-muted text-center">Start recording to see live transcription...</p>';
        }
        
        // Reset counters
        this.transcriptionCount = 0;
        this.keyPointCount = 0;
        this.actionCount = 0;
    }
    
    showMeetingSummary(summary) {
        if (!summary) {
            const duration = this.timer.textContent;
            const basicSummary = `
                Meeting Summary:
                - Duration: ${duration}
                - Words Transcribed: ${this.transcriptionCount}
                - Key Points: ${this.keyPointCount}
                - Action Items: ${this.actionCount}
            `;
            alert(basicSummary);
            return;
        }
        
        const meetingInfo = summary.meeting_info;
        const stats = summary.stats;
        
        const fullSummary = `
            Meeting Summary:
            - Title: ${meetingInfo.title}
            - Duration: ${Math.floor(meetingInfo.duration_seconds / 60)} minutes
            - Words Transcribed: ${stats.total_words}
            - Key Points: ${stats.total_notes}
            - Action Items: ${stats.total_actions}
            - Transcriptions: ${stats.total_transcriptions}
        `;
        
        alert(fullSummary);
        
        // Show detailed summary in console
        console.log('Full Meeting Summary:', summary);
    }
}

// Initialize the PCM meeting capture when page loads
document.addEventListener('DOMContentLoaded', () => {
    new PCMMeetingCapture();
});
