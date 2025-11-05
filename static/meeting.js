class MeetingCapture {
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
        
        // Audio recording
        this.mediaRecorder = null;
        this.audioChunks = [];
        this.audioStream = null;
        this.recordingInterval = null;
        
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
        
        // Add microphone test on page load
        this.testMicrophoneAccess();
    }
    
    async testMicrophoneAccess() {
        try {
            console.log('Testing microphone access...');
            const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
            console.log('Microphone test successful');
            console.log('Available audio tracks:', stream.getAudioTracks().length);
            
            // Test audio recording
            const testRecorder = new MediaRecorder(stream);
            let testChunks = [];
            
            testRecorder.ondataavailable = (event) => {
                console.log('Test audio data:', event.data.size, 'bytes');
                testChunks.push(event.data);
            };
            
            testRecorder.onstop = () => {
                console.log('Test recording stopped, chunks:', testChunks.length);
                if (testChunks.length > 0) {
                    this.showMicrophoneStatus('Microphone access: ✅ Ready (Audio detected)');
                } else {
                    this.showMicrophoneStatus('Microphone access: ⚠️ Ready (No audio detected)');
                }
            };
            
            // Record for 2 seconds
            testRecorder.start();
            setTimeout(() => {
                testRecorder.stop();
                stream.getTracks().forEach(track => track.stop());
            }, 2000);
            
        } catch (error) {
            console.error('Microphone test failed:', error);
            this.showMicrophoneStatus('Microphone access: ❌ Failed - Check permissions');
        }
    }
    
    showMicrophoneStatus(message) {
        // Create or update status element
        let statusElement = document.getElementById('micStatus');
        if (!statusElement) {
            statusElement = document.createElement('div');
            statusElement.id = 'micStatus';
            statusElement.style.cssText = 'position: fixed; top: 10px; right: 10px; background: #f8f9fa; padding: 10px; border-radius: 5px; border: 1px solid #dee2e6; z-index: 1000; font-size: 12px;';
            document.body.appendChild(statusElement);
        }
        statusElement.textContent = message;
        
        // Auto-hide after 5 seconds
        setTimeout(() => {
            if (statusElement) {
                statusElement.remove();
            }
        }, 5000);
    }
    
    async startMeeting() {
        try {
            console.log('Requesting microphone access...');
            
            // Clear previous content
            this.clearDisplayedContent();
            
            // Request microphone permission with fallback options
            let audioConstraints = {
                audio: {
                    echoCancellation: true,
                    noiseSuppression: true,
                    autoGainControl: true
                }
            };
            
            try {
                this.audioStream = await navigator.mediaDevices.getUserMedia(audioConstraints);
                console.log('Microphone access granted');
            } catch (audioError) {
                console.log('Trying fallback audio constraints...');
                // Fallback to basic audio
                this.audioStream = await navigator.mediaDevices.getUserMedia({ audio: true });
                console.log('Microphone access granted with fallback');
            }
            
            // Check if we got a stream
            if (!this.audioStream) {
                throw new Error('No audio stream available');
            }
            
            console.log('Audio stream:', this.audioStream);
            console.log('Audio tracks:', this.audioStream.getAudioTracks());
            
            // Start recording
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
                this.startAudioRecording();
                this.startLiveTranscription();
                console.log('Meeting started successfully');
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
        this.stopAudioRecording();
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
    
    startAudioRecording() {
        if (!this.audioStream) {
            console.error('No audio stream available for recording');
            return;
        }
        
        console.log('Audio stream tracks:', this.audioStream.getAudioTracks());
        
        // Check if audio track is active
        const audioTrack = this.audioStream.getAudioTracks()[0];
        if (audioTrack) {
            console.log('Audio track state:', audioTrack.readyState);
            console.log('Audio track enabled:', audioTrack.enabled);
            console.log('Audio track muted:', audioTrack.muted);
        }
        
        // Check supported MIME types
        const mimeTypes = [
            'audio/webm;codecs=opus',
            'audio/webm',
            'audio/mp4',
            'audio/wav'
        ];
        
        let selectedMimeType = null;
        for (const mimeType of mimeTypes) {
            if (MediaRecorder.isTypeSupported(mimeType)) {
                selectedMimeType = mimeType;
                break;
            }
        }
        
        console.log('Selected MIME type:', selectedMimeType);
        console.log('All supported types:', mimeTypes.filter(type => MediaRecorder.isTypeSupported(type)));
        
        // Create MediaRecorder with fallback
        const options = selectedMimeType ? { mimeType: selectedMimeType } : {};
        
        try {
            this.mediaRecorder = new MediaRecorder(this.audioStream, options);
            console.log('MediaRecorder created successfully');
        } catch (error) {
            console.error('Error creating MediaRecorder:', error);
            // Try without options
            this.mediaRecorder = new MediaRecorder(this.audioStream);
            console.log('MediaRecorder created with default options');
        }
        
        this.audioChunks = [];
        
        this.mediaRecorder.ondataavailable = (event) => {
            console.log('Audio data available:', event.data.size, 'bytes');
            if (event.data.size > 0) {
                this.audioChunks.push(event.data);
                console.log(`Total chunks collected: ${this.audioChunks.length}`);
                
                // Process immediately for testing
                this.processAudioChunks();
            } else {
                console.log('Empty audio data received');
            }
        };
        
        this.mediaRecorder.onstop = () => {
            console.log('MediaRecorder stopped, processing chunks...');
            this.processAudioChunks();
        };
        
        this.mediaRecorder.onerror = (event) => {
            console.error('MediaRecorder error:', event.error);
        };
        
        this.mediaRecorder.onstart = () => {
            console.log('MediaRecorder started');
        };
        
        // Start recording with shorter intervals for testing
        try {
            this.mediaRecorder.start(3000); // Collect data every 3 seconds
            console.log('Audio recording started with MIME type:', this.mediaRecorder.mimeType);
        } catch (error) {
            console.error('Error starting MediaRecorder:', error);
        }
    }
    
    stopAudioRecording() {
        if (this.mediaRecorder && this.mediaRecorder.state === 'recording') {
            this.mediaRecorder.stop();
        }
        
        if (this.audioStream) {
            this.audioStream.getTracks().forEach(track => track.stop());
            this.audioStream = null;
        }
        
        console.log('Audio recording stopped');
    }
    
    async processAudioChunks() {
        if (this.audioChunks.length === 0) {
            console.log('No audio chunks to process');
            return;
        }
        
        console.log(`Processing ${this.audioChunks.length} audio chunks`);
        
        // Get the MIME type from the recorder
        const mimeType = this.mediaRecorder.mimeType || 'audio/webm';
        const audioBlob = new Blob(this.audioChunks, { type: mimeType });
        this.audioChunks = [];
        
        console.log('Audio blob created:', {
            size: audioBlob.size,
            type: audioBlob.type
        });
        
        if (audioBlob.size === 0) {
            console.log('Empty audio blob, skipping...');
            return;
        }
        
        // Convert to base64
        const arrayBuffer = await audioBlob.arrayBuffer();
        const base64Audio = btoa(String.fromCharCode(...new Uint8Array(arrayBuffer)));
        
        console.log('Audio converted to base64, length:', base64Audio.length);
        
        // Send to server for transcription
        try {
            console.log('Sending audio to server...');
            const response = await fetch('/upload-audio-chunk', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({ 
                    audio_data: base64Audio,
                    mime_type: mimeType
                })
            });
            
            console.log('Server response status:', response.status);
            
            if (response.ok) {
                const data = await response.json();
                console.log('Server response:', data);
                
                if (data.transcription && data.transcription.trim()) {
                    console.log('Transcription received:', data.transcription);
                    this.updateLiveTranscription(data.transcription);
                } else {
                    console.log('No transcription in response');
                }
            } else {
                const errorText = await response.text();
                console.error('Server error:', response.status, errorText);
            }
        } catch (error) {
            console.error('Error processing audio chunk:', error);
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
        }, 2000); // Check every 2 seconds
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

// Initialize the meeting capture when page loads
document.addEventListener('DOMContentLoaded', () => {
    new MeetingCapture();
});
