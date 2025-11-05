"""
Alternative speech processing using SpeechRecognition library.
"""
import os
import tempfile
import wave
import speech_recognition as sr
from typing import Optional
import asyncio


class SpeechProcessor:
    """Speech processing using SpeechRecognition library."""
    
    def __init__(self):
        """Initialize the speech processor without requiring a microphone at startup.

        This avoids a hard dependency on PyAudio so the web server can start
        even if no microphone/driver is available. File-based transcription
        uses sr.AudioFile and does not need a microphone.
        """
        self.recognizer = sr.Recognizer()
    
    async def transcribe_audio(self, file_path: str) -> Optional[str]:
        """Transcribe audio file using SpeechRecognition."""
        try:
            print(f"SpeechRecognition transcribing file: {file_path}")
            
            # Load audio file
            with sr.AudioFile(file_path) as source:
                audio = self.recognizer.record(source)
            
            # Try different recognition engines
            try:
                # Try Google Speech Recognition first
                text = self.recognizer.recognize_google(audio)
                print(f"Google Speech Recognition result: '{text}'")
                return text
            except sr.UnknownValueError:
                print("Google Speech Recognition could not understand audio")
            except sr.RequestError as e:
                print(f"Google Speech Recognition error: {e}")
            
            try:
                # Try Sphinx as fallback
                text = self.recognizer.recognize_sphinx(audio)
                print(f"Sphinx result: '{text}'")
                return text
            except sr.UnknownValueError:
                print("Sphinx could not understand audio")
            except sr.RequestError as e:
                print(f"Sphinx error: {e}")
            
            return None
            
        except Exception as e:
            print(f"SpeechRecognition error: {e}")
            return None
    
    def transcribe_audio_sync(self, file_path: str) -> Optional[str]:
        """Synchronous version of transcribe_audio."""
        try:
            print(f"SpeechRecognition transcribing file: {file_path}")
            
            # Load audio file
            with sr.AudioFile(file_path) as source:
                audio = self.recognizer.record(source)
            
            # Try different recognition engines
            try:
                # Try Google Speech Recognition first
                text = self.recognizer.recognize_google(audio)
                print(f"Google Speech Recognition result: '{text}'")
                return text
            except sr.UnknownValueError:
                print("Google Speech Recognition could not understand audio")
            except sr.RequestError as e:
                print(f"Google Speech Recognition error: {e}")
            
            try:
                # Try Sphinx as fallback
                text = self.recognizer.recognize_sphinx(audio)
                print(f"Sphinx result: '{text}'")
                return text
            except sr.UnknownValueError:
                print("Sphinx could not understand audio")
            except sr.RequestError as e:
                print(f"Sphinx error: {e}")
            
            return None
            
        except Exception as e:
            print(f"SpeechRecognition error: {e}")
            return None

