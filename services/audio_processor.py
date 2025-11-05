"""
Audio processing service using OpenAI Whisper.
"""
import asyncio
import os
import whisper
from pathlib import Path
from typing import Optional
import subprocess
import sys

from config import settings
from services.speech_processor import SpeechProcessor


class AudioProcessor:
    """Handles audio transcription using OpenAI Whisper."""
    
    def __init__(self):
        """Initialize the audio processor with Whisper model."""
        self.model = None
        self.speech_fallback = SpeechProcessor()
        self._load_model()
    
    def _load_model(self):
        """Load the Whisper model."""
        try:
            print(f"Loading Whisper model: {settings.whisper_model}")
            
            # Set FFmpeg path directly
            import whisper
            import os
            
            # Add FFmpeg to PATH
            ffmpeg_path = r"C:\Users\{}\AppData\Local\Microsoft\WinGet\Packages\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-8.0-full_build\bin".format(os.getenv('USERNAME'))
            os.environ["PATH"] = ffmpeg_path + ";" + os.environ["PATH"]
            whisper.ffmpeg_path = os.path.join(ffmpeg_path, "ffmpeg.exe")
            
            print(f"Set FFmpeg path: {whisper.ffmpeg_path}")
            
            self.model = whisper.load_model(settings.whisper_model, download_root="./models")
            print("Whisper model loaded successfully!")
        except Exception as e:
            print(f"Error loading Whisper model: {e}")
            print("Trying to download model...")
            try:
                self.model = whisper.load_model(settings.whisper_model)
                print("Whisper model downloaded and loaded successfully!")
            except Exception as e2:
                print(f"Failed to load Whisper model: {e2}")
                self.model = None
    
    async def transcribe_audio(self, file_path: str) -> Optional[str]:
        """
        Transcribe audio file to text using Whisper.
        
        Args:
            file_path: Path to the audio file
            
        Returns:
            Transcribed text or None if transcription fails
        """
        if not self.model:
            print("Whisper model not loaded, attempting to reload...")
            self._load_model()
            if not self.model:
                raise Exception("Whisper model not loaded")
        
        if not Path(file_path).exists():
            raise FileNotFoundError(f"Audio file not found: {file_path}")
        
        try:
            print(f"Starting transcription of: {file_path}")
            # Run transcription in a thread pool to avoid blocking
            loop = asyncio.get_event_loop()
            result = await loop.run_in_executor(
                None, 
                self._transcribe_sync, 
                file_path
            )
            print("Transcription completed successfully!")
            return result
        except Exception as e:
            print(f"Transcription error: {e}")
            return None
    
    def _transcribe_sync(self, file_path: str) -> str:
        """Synchronous transcription method."""
        print(f"Whisper transcribing file: {file_path}")
        print(f"File exists before transcription: {os.path.exists(file_path)}")
        
        try:
            # First try native format
            try:
                result = self.model.transcribe(
                    file_path,
                    language=settings.whisper_language if settings.whisper_language != "auto" else None,
                    fp16=False,
                    verbose=False,
                    temperature=0.0,
                )
                if result and result.get("text"):
                    return result["text"].strip()
            except Exception as e:
                print(f"Whisper direct transcription failed, will try WAV conversion: {e}")

            # Convert to 16kHz mono PCM WAV via ffmpeg for tricky codecs
            import tempfile, subprocess
            wav_path = None
            try:
                with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as wav_file:
                    wav_path = wav_file.name
                ffmpeg_bin = getattr(whisper, 'ffmpeg_path', 'ffmpeg')
                cmd = [
                    ffmpeg_bin,
                    '-y',
                    '-hide_banner',
                    '-loglevel', 'error',
                    '-i', file_path,
                    '-vn',
                    '-acodec', 'pcm_s16le',
                    '-ac', '1',
                    '-ar', '16000',
                    wav_path,
                ]
                print(f"Converting to wav via ffmpeg: {' '.join(cmd)}")
                subprocess.run(cmd, check=True)
                size_ok = os.path.exists(wav_path) and os.path.getsize(wav_path) > 8000
                if not size_ok:
                    raise RuntimeError("ffmpeg produced empty wav")
                # Try Whisper on WAV
                result = self.model.transcribe(
                    wav_path,
                    language=settings.whisper_language if settings.whisper_language != "auto" else None,
                    fp16=False,
                    verbose=False,
                    temperature=0.0,
                )
                if result and result.get("text"):
                    return result["text"].strip()
                print("Whisper on WAV returned empty text, trying SpeechRecognition...")
                # Try SpeechRecognition on WAV
                fallback_text = self.speech_fallback.transcribe_audio_sync(wav_path)
                if fallback_text and fallback_text.strip():
                    return fallback_text.strip()
            finally:
                if wav_path:
                    try:
                        os.unlink(wav_path)
                    except Exception:
                        pass

            # If still no text, try SpeechRecognition fallback gracefully
            try:
                fallback_text = self.speech_fallback.transcribe_audio_sync(file_path)
                if fallback_text and fallback_text.strip():
                    return fallback_text.strip()
            except Exception as e3:
                print(f"SpeechRecognition fallback (no-exception path) error: {e3}")
                
        except Exception as e:
            print(f"Transcription error: {e}")
            print(f"File still exists: {os.path.exists(file_path)}")
            # Fall back to SpeechRecognition on exceptions
            try:
                fallback_text = self.speech_fallback.transcribe_audio_sync(file_path)
                if fallback_text and fallback_text.strip():
                    return fallback_text.strip()
            except Exception as e2:
                print(f"SpeechRecognition fallback error: {e2}")
            raise e
    
    def get_model_info(self) -> dict:
        """Get information about the loaded model."""
        return {
            "model_name": settings.whisper_model,
            "language": settings.whisper_language,
            "loaded": self.model is not None
        }
