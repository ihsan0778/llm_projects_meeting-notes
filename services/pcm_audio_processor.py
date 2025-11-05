"""
PCM Audio Processor for real-time transcription.
Handles raw PCM audio data instead of WebM chunks.
"""
import os
import tempfile
import wave
import numpy as np
from typing import Optional, List
import asyncio
from services.audio_processor import AudioProcessor
from services.openai_service import OpenAIService
from services.speech_processor import SpeechProcessor


class PCMAudioProcessor:
    """Processes raw PCM audio data for real-time transcription."""
    
    def __init__(self):
        self.audio_processor = AudioProcessor()
        self.openai_service = OpenAIService()
        self.speech_processor = SpeechProcessor()
        
        # Audio configuration
        self.sample_rate = 16000
        self.channels = 1
        self.sample_width = 2  # 16-bit
        
        # Buffer for accumulating audio data
        self.audio_buffer = []
        self.buffer_duration = 5.0  # seconds - longer for better accuracy
        self.buffer_size = int(self.sample_rate * self.buffer_duration)
        
        # Meeting data
        self.meeting_data = {
            "transcriptions": [],
            "notes": [],
            "actions": []
        }
    
    async def add_audio_data(self, pcm_data: bytes) -> Optional[str]:
        """Add PCM audio data to buffer and process when full."""
        # Convert bytes to numpy array
        audio_array = np.frombuffer(pcm_data, dtype=np.int16)
        
        # Add to buffer
        self.audio_buffer.extend(audio_array)
        
        # Process if buffer is full
        if len(self.audio_buffer) >= self.buffer_size:
            return await self._process_buffer()
        
        return None
    
    async def _process_buffer(self) -> Optional[str]:
        """Process the accumulated audio buffer."""
        if len(self.audio_buffer) < self.buffer_size:
            return None
        
        # Get audio data from buffer
        audio_data = np.array(self.audio_buffer[:self.buffer_size], dtype=np.int16)
        
        # Clear processed data from buffer
        self.audio_buffer = self.audio_buffer[self.buffer_size:]
        
        # Check if audio has enough energy (not just silence)
        audio_energy = np.sqrt(np.mean(audio_data.astype(np.float32) ** 2))
        if audio_energy < 100:  # Threshold for silence detection
            print(f"Audio too quiet (energy: {audio_energy:.2f}), skipping transcription")
            return None
        
        print(f"Processing audio with energy: {audio_energy:.2f}")
        
        # Create temporary WAV file
        temp_file_path = None
        try:
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as temp_file:
                temp_file_path = temp_file.name
                
                # Write WAV file
                with wave.open(temp_file_path, 'wb') as wf:
                    wf.setnchannels(self.channels)
                    wf.setsampwidth(self.sample_width)
                    wf.setframerate(self.sample_rate)
                    wf.writeframes(audio_data.tobytes())
                
                print(f"Created WAV file: {temp_file_path}, size: {os.path.getsize(temp_file_path)} bytes")
                
                # Try Whisper first, then fallback to SpeechRecognition
                transcription = await self.audio_processor.transcribe_audio(temp_file_path)
                
                # If Whisper fails, try SpeechRecognition
                if not transcription or not transcription.strip():
                    print("Whisper failed, trying SpeechRecognition...")
                    transcription = self.speech_processor.transcribe_audio_sync(temp_file_path)
                
                if transcription and transcription.strip():
                    print(f"Transcription result: '{transcription}'")
                    
                    # Store transcription
                    from datetime import datetime
                    self.meeting_data["transcriptions"].append({
                        "text": transcription.strip(),
                        "timestamp": datetime.now().isoformat()
                    })
                    
                    print(f"Stored transcription: {transcription.strip()}")
                    
                    # Extract notes and actions
                    analysis = self.openai_service._simple_analysis(transcription)
                    print(f"Analysis result: {analysis}")
                    
                    if analysis["meeting_notes"]:
                        self.meeting_data["notes"].append({
                            "text": analysis["meeting_notes"],
                            "timestamp": datetime.now().isoformat()
                        })
                        print(f"Stored note: {analysis['meeting_notes']}")
                    
                    if analysis["action_items"]:
                        for action in analysis["action_items"]:
                            self.meeting_data["actions"].append({
                                "task": action["task"],
                                "assignee": action["assignee"],
                                "deadline": action["deadline"],
                                "timestamp": datetime.now().isoformat()
                            })
                            print(f"Stored action: {action['task']}")
                    
                    return transcription.strip()
                
        except Exception as e:
            print(f"Error processing audio buffer: {e}")
            return None
        finally:
            # Clean up temp file
            if temp_file_path and os.path.exists(temp_file_path):
                try:
                    os.unlink(temp_file_path)
                except:
                    pass
        
        return None
    
    def get_meeting_summary(self) -> dict:
        """Get complete meeting summary."""
        return {
            "transcriptions": self.meeting_data["transcriptions"],
            "notes": self.meeting_data["notes"],
            "actions": self.meeting_data["actions"],
            "stats": {
                "total_transcriptions": len(self.meeting_data["transcriptions"]),
                "total_notes": len(self.meeting_data["notes"]),
                "total_actions": len(self.meeting_data["actions"]),
                "total_words": sum(len(t["text"].split()) for t in self.meeting_data["transcriptions"])
            }
        }
    
    def clear_buffer(self):
        """Clear the audio buffer."""
        self.audio_buffer = []
