"""
Real-time audio transcription service using WebRTC and Whisper.
"""

import os
import tempfile
from datetime import datetime
from typing import Any, Callable, Dict, Optional

from services.audio_processor import AudioProcessor
from services.openai_service import OpenAIService


class RealtimeTranscriber:
    """Handles real-time audio transcription for live meetings."""

    def __init__(self):
        """Initialize the real-time transcriber."""
        self.audio_processor = AudioProcessor()
        self.openai_service = OpenAIService()
        self.is_active = False
        self.audio_buffer = []
        self.transcription_callback = None
        self.notes_callback = None
        self.actions_callback = None

        # Transcription settings
        self.chunk_duration = 5  # Process every 5 seconds
        self.sample_rate = 16000
        self.channels = 1

        # Meeting data
        self.meeting_data = {
            "title": "",
            "participants": "",
            "agenda": "",
            "start_time": None,
            "transcriptions": [],
            "notes": [],
            "actions": [],
        }

    def start_transcription(
        self,
        meeting_info: Dict[str, Any],
        transcription_callback: Optional[Callable] = None,
        notes_callback: Optional[Callable] = None,
        actions_callback: Optional[Callable] = None,
    ):
        """Start real-time transcription."""
        self.is_active = True
        self.meeting_data.update(meeting_info)
        self.meeting_data["start_time"] = datetime.now()

        self.transcription_callback = transcription_callback
        self.notes_callback = notes_callback
        self.actions_callback = actions_callback

        print(
            f"Started real-time transcription for: {meeting_info.get('title', 'Untitled Meeting')}"
        )

    def stop_transcription(self):
        """Stop real-time transcription."""
        self.is_active = False
        print("Stopped real-time transcription")

    async def process_audio_chunk(self, audio_data: bytes) -> Optional[str]:
        """Process a chunk of audio data for transcription."""
        if not self.is_active:
            return None

        temp_file_path = None
        try:
            # Save WebM audio data to temporary file
            with tempfile.NamedTemporaryFile(suffix=".webm", delete=False) as temp_file:
                temp_file.write(audio_data)
                temp_file.flush()  # Ensure data is written to disk
                temp_file_path = temp_file.name

            print(
                f"Saved WebM file: {temp_file_path}, size: {os.path.getsize(temp_file_path)} bytes"
            )
            
            # Verify the file is valid by checking if it's readable
            if os.path.getsize(temp_file_path) == 0:
                print("Error: WebM file is empty")
                return None

            # Convert WebM to WAV using FFmpeg
            wav_path = temp_file_path.replace(".webm", ".wav")
            
            # Use FFmpeg to convert WebM to WAV
            import subprocess
            ffmpeg_paths = [
                r"C:\Users\seq_seena\AppData\Local\Microsoft\WinGet\Packages\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-7.0.1-full_build\bin\ffmpeg.exe",
                r"C:\Program Files\ffmpeg\bin\ffmpeg.exe",
                "ffmpeg"  # Fallback to PATH
            ]
            
            ffmpeg_cmd = None
            for ffmpeg_path in ffmpeg_paths:
                try:
                    result = subprocess.run([ffmpeg_path, "-version"], 
                                          capture_output=True, text=True, timeout=5)
                    if result.returncode == 0:
                        ffmpeg_cmd = ffmpeg_path
                        print(f"Found FFmpeg at: {ffmpeg_path}")
                        break
                except:
                    continue
            
            if not ffmpeg_cmd:
                print("FFmpeg not found, trying alternative method...")
                # Fallback: try to use the existing audio processor
                transcription = await self.audio_processor.transcribe_audio(temp_file_path)
                if transcription and transcription.strip():
                    print(f"Direct transcription result: '{transcription}'")
                    return transcription.strip()
                else:
                    print("Direct transcription failed")
                    return None
            
            # Convert WebM to WAV using FFmpeg
            cmd = [
                ffmpeg_cmd,
                "-i", temp_file_path,
                "-ar", "16000",  # Sample rate
                "-ac", "1",      # Mono
                "-y",            # Overwrite output
                wav_path
            ]
            
            print(f"Running FFmpeg command: {' '.join(cmd)}")
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
            
            if result.returncode != 0:
                print(f"FFmpeg conversion failed: {result.stderr}")
                print("Trying fallback method...")
                # Fallback: try to use the existing audio processor directly
                transcription = await self.audio_processor.transcribe_audio(temp_file_path)
                if transcription and transcription.strip():
                    print(f"Fallback transcription result: '{transcription}'")
                    return transcription.strip()
                else:
                    print("Fallback transcription also failed")
                    return None
            
            print(f"FFmpeg conversion successful: {wav_path}, size: {os.path.getsize(wav_path)} bytes")

            # Transcribe the audio
            transcription = await self.audio_processor.transcribe_audio(wav_path)

            print(f"Transcription result: '{transcription}'")

            if transcription and transcription.strip():
                # Store transcription
                self.meeting_data["transcriptions"].append(
                    {
                        "timestamp": datetime.now().isoformat(),
                        "text": transcription.strip(),
                    }
                )

                # Extract notes and actions
                analysis = self.openai_service._simple_analysis(transcription)

                if analysis["meeting_notes"]:
                    self.meeting_data["notes"].append(
                        {
                            "timestamp": datetime.now().isoformat(),
                            "text": analysis["meeting_notes"],
                        }
                    )

                if analysis["action_items"]:
                    for action in analysis["action_items"]:
                        self.meeting_data["actions"].append(
                            {
                                "timestamp": datetime.now().isoformat(),
                                "task": action["task"],
                                "assignee": action["assignee"],
                                "deadline": action["deadline"],
                            }
                        )

                # Call callbacks
                if self.transcription_callback:
                    self.transcription_callback(transcription.strip())

                if self.notes_callback and analysis["meeting_notes"]:
                    self.notes_callback(analysis["meeting_notes"])

                if self.actions_callback and analysis["action_items"]:
                    for action in analysis["action_items"]:
                        self.actions_callback(action["task"])

                return transcription.strip()
            else:
                print("No transcription content received")
                return None

        except Exception as e:
            print(f"Error processing audio chunk: {e}")
            import traceback

            traceback.print_exc()
            return None
        finally:
            # Clean up temp files
            if temp_file_path:
                for file_path in [temp_file_path, temp_file_path.replace(".webm", ".wav")]:
                    if file_path and os.path.exists(file_path):
                        try:
                            os.unlink(file_path)
                            print(f"Cleaned up temp file: {file_path}")
                        except Exception as e:
                            print(f"Error cleaning up temp file: {e}")

        return None

    def get_meeting_summary(self) -> Dict[str, Any]:
        """Get complete meeting summary."""
        duration = 0
        if self.meeting_data["start_time"]:
            duration = (
                datetime.now() - self.meeting_data["start_time"]
            ).total_seconds()

        # Calculate stats
        total_words = sum(
            len(t["text"].split()) for t in self.meeting_data["transcriptions"]
        )

        return {
            "meeting_info": {
                "title": self.meeting_data["title"],
                "participants": self.meeting_data["participants"],
                "agenda": self.meeting_data["agenda"],
                "start_time": self.meeting_data["start_time"].isoformat()
                if self.meeting_data["start_time"]
                else None,
                "duration_seconds": duration,
            },
            "transcriptions": self.meeting_data["transcriptions"],
            "notes": self.meeting_data["notes"],
            "actions": self.meeting_data["actions"],
            "stats": {
                "total_transcriptions": len(self.meeting_data["transcriptions"]),
                "total_notes": len(self.meeting_data["notes"]),
                "total_actions": len(self.meeting_data["actions"]),
                "total_words": total_words,
            },
        }

    def get_live_status(self) -> Dict[str, Any]:
        """Get current live status."""
        return {
            "is_active": self.is_active,
            "meeting_title": self.meeting_data["title"],
            "start_time": self.meeting_data["start_time"].isoformat()
            if self.meeting_data["start_time"]
            else None,
            "transcription_count": len(self.meeting_data["transcriptions"]),
            "notes_count": len(self.meeting_data["notes"]),
            "actions_count": len(self.meeting_data["actions"]),
        }
