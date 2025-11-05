"""
Main FastAPI application for Meeting Notes and Action Item Extractor.
"""
import os
import tempfile
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, File, UploadFile, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
import uvicorn

from config import settings
from services.audio_processor import AudioProcessor
from services.openai_service import OpenAIService
from services.live_recorder import LiveRecorder
from services.realtime_transcriber import RealtimeTranscriber
from services.pcm_audio_processor import PCMAudioProcessor
from utils.file_utils import validate_audio_file, cleanup_temp_files

# Initialize FastAPI app
app = FastAPI(
    title=settings.app_name,
    debug=settings.debug,
    version="1.0.0"
)

# Mount static files and templates
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

# Initialize services
audio_processor = AudioProcessor()
openai_service = OpenAIService()
live_recorder = LiveRecorder()
realtime_transcriber = RealtimeTranscriber()
pcm_processor = PCMAudioProcessor()


@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    """Serve the main page."""
    return templates.TemplateResponse("index.html", {"request": request, "settings": settings})


@app.post("/upload")
async def upload_audio(file: UploadFile = File(...)):
    """Upload and process audio file."""
    try:
        # Validate file
        if not validate_audio_file(file):
            raise HTTPException(
                status_code=400,
                detail=f"Invalid file format. Allowed formats: {', '.join(settings.allowed_audio_formats)}"
            )
        
        # Stream upload to temp file (avoid loading whole file in memory)
        total_written = 0
        with tempfile.NamedTemporaryFile(delete=False, suffix=f".{file.filename.split('.')[-1]}") as temp_file:
            temp_file_path = temp_file.name
            # Reset file pointer in case it was read earlier by the framework
            try:
                await file.seek(0)
            except Exception:
                pass
            while True:
                chunk = await file.read(1024 * 1024)  # 1MB
                if not chunk:
                    break
                total_written += len(chunk)
                if total_written > settings.max_file_size_bytes:
                    temp_file.close()
                    cleanup_temp_files([temp_file_path])
                    raise HTTPException(
                        status_code=400,
                        detail=f"File too large. Maximum size: {settings.max_file_size_mb}MB"
                    )
                temp_file.write(chunk)
        
        # Ensure file is written and closed
        import time
        time.sleep(0.1)  # Ensure file fully written
        
        print(f"Created temporary file: {temp_file_path}")
        print(f"File exists: {os.path.exists(temp_file_path)}")
        print(f"File size: {os.path.getsize(temp_file_path)} bytes")
        
        # Verify file is readable
        try:
            with open(temp_file_path, 'rb') as f:
                test_read = f.read(1024)
                print(f"File is readable, first 1024 bytes: {len(test_read)}")
        except Exception as e:
            print(f"File read test failed: {e}")
            raise HTTPException(status_code=500, detail="Failed to create temporary file")
        
        try:
            # Process audio
            transcription = await audio_processor.transcribe_audio(temp_file_path)
            
            if not transcription:
                raise HTTPException(status_code=500, detail="Failed to transcribe audio")
            
            # Extract meeting notes and action items using OpenAI
            meeting_analysis = await openai_service.extract_meeting_notes(transcription)
            
            return JSONResponse(content={
                "success": True,
                "transcription": transcription,
                "meeting_notes": meeting_analysis.get("meeting_notes", ""),
                "action_items": meeting_analysis.get("action_items", []),
                "summary": meeting_analysis.get("summary", "")
            })
            
        finally:
            # Clean up temporary file
            cleanup_temp_files([temp_file_path])
            
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Processing error: {str(e)}")


@app.get("/meeting", response_class=HTMLResponse)
async def meeting_page(request: Request):
    """Serve the live meeting page."""
    return templates.TemplateResponse("meeting.html", {"request": request})


@app.post("/start-recording")
async def start_recording(request: Request):
    """Start live recording and transcription."""
    try:
        data = await request.json()
        meeting_info = {
            "title": data.get("title", "Untitled Meeting"),
            "participants": data.get("participants", ""),
            "agenda": data.get("agenda", "")
        }
        
        # Start real-time transcription
        realtime_transcriber.start_transcription(meeting_info)
        
        return JSONResponse(content={
            "success": True,
            "message": "Recording and transcription started",
            "meeting_info": meeting_info
        })
    except Exception as e:
        return JSONResponse(content={
            "success": False,
            "message": f"Error starting recording: {str(e)}"
        }, status_code=500)


@app.post("/stop-recording")
async def stop_recording():
    """Stop live recording and get meeting summary."""
    try:
        # Stop real-time transcription
        realtime_transcriber.stop_transcription()
        
        # Get meeting summary
        summary = realtime_transcriber.get_meeting_summary()
        
        return JSONResponse(content={
            "success": True,
            "message": "Recording stopped",
            "summary": summary
        })
    except Exception as e:
        return JSONResponse(content={
            "success": False,
            "message": f"Error stopping recording: {str(e)}"
        }, status_code=500)


@app.get("/get-live-transcription")
async def get_live_transcription():
    """Get live transcription updates."""
    try:
        status = realtime_transcriber.get_live_status()
        
        if status["is_active"]:
            # Get latest transcriptions, notes, and actions from both processors
            realtime_summary = realtime_transcriber.get_meeting_summary()
            pcm_summary = pcm_processor.get_meeting_summary()
            
            # Combine data from both sources
            combined_transcriptions = realtime_summary.get("transcriptions", []) + pcm_summary.get("transcriptions", [])
            combined_notes = realtime_summary.get("notes", []) + pcm_summary.get("notes", [])
            combined_actions = realtime_summary.get("actions", []) + pcm_summary.get("actions", [])
            
            latest_transcription = ""
            latest_notes = ""
            latest_actions = ""
            
            if combined_transcriptions:
                latest_transcription = combined_transcriptions[-1]["text"]
            
            if combined_notes:
                latest_notes = combined_notes[-1]["text"]
            
            if combined_actions:
                latest_actions = combined_actions[-1]["task"]
            
            # Calculate combined stats
            combined_stats = {
                "total_transcriptions": len(combined_transcriptions),
                "total_notes": len(combined_notes),
                "total_actions": len(combined_actions),
                "total_words": sum(len(t.get("text", "").split()) for t in combined_transcriptions)
            }
            
            return JSONResponse(content={
                "transcription": latest_transcription,
                "notes": latest_notes,
                "actions": latest_actions,
                "status": status,
                "stats": combined_stats
            })
        else:
            return JSONResponse(content={
                "transcription": "",
                "notes": "",
                "actions": "",
                "status": status,
                "stats": {"total_transcriptions": 0, "total_notes": 0, "total_actions": 0, "total_words": 0}
            })
    except Exception as e:
        return JSONResponse(content={
            "success": False,
            "message": f"Error getting transcription: {str(e)}"
        }, status_code=500)


@app.post("/upload-audio-chunk")
async def upload_audio_chunk(request: Request):
    """Upload audio chunk for real-time transcription."""
    try:
        data = await request.json()
        audio_data = data.get("audio_data")
        mime_type = data.get("mime_type", "audio/webm")
        
        if not audio_data:
            return JSONResponse(content={
                "success": False,
                "message": "No audio data provided"
            }, status_code=400)
        
        print(f"Received audio chunk: {len(audio_data)} characters, MIME type: {mime_type}")
        
        # Decode base64 audio data
        import base64
        audio_bytes = base64.b64decode(audio_data)
        
        print(f"Decoded audio bytes: {len(audio_bytes)} bytes")
        
        # Save audio chunk for debugging
        import tempfile
        with tempfile.NamedTemporaryFile(suffix=".webm", delete=False) as temp_file:
            temp_file.write(audio_bytes)
            temp_file.flush()  # Ensure data is written
            temp_file_path = temp_file.name
        
        print(f"Saved audio chunk to: {temp_file_path}")
        
        # Verify the file integrity
        if os.path.getsize(temp_file_path) != len(audio_bytes):
            print(f"Warning: File size mismatch! Expected {len(audio_bytes)}, got {os.path.getsize(temp_file_path)}")
        
        # Check if it's a valid WebM file by reading the header
        with open(temp_file_path, 'rb') as f:
            header = f.read(4)
            print(f"File header: {header.hex()}")
            if header != b'\x1a\x45\xdf\xa3':  # WebM header
                print("Warning: File doesn't have valid WebM header")
        
        # Process audio chunk
        transcription = await realtime_transcriber.process_audio_chunk(audio_bytes)
        
        # Clean up temp file
        import os
        os.unlink(temp_file_path)
        
        print(f"Transcription result: {transcription}")
        
        return JSONResponse(content={
            "success": True,
            "transcription": transcription or "",
            "message": "Audio chunk processed"
        })
    except Exception as e:
        print(f"Error processing audio chunk: {e}")
        return JSONResponse(content={
            "success": False,
            "message": f"Error processing audio chunk: {str(e)}"
        }, status_code=500)


@app.post("/upload-pcm-audio")
async def upload_pcm_audio(request: Request):
    """Upload raw PCM audio data for real-time transcription."""
    try:
        data = await request.json()
        pcm_data = data.get("pcm_data")
        
        if not pcm_data:
            return JSONResponse(content={
                "success": False,
                "message": "No PCM data provided"
            }, status_code=400)
        
        print(f"Received PCM data: {len(pcm_data)} characters")
        
        # Decode base64 PCM data
        import base64
        pcm_bytes = base64.b64decode(pcm_data)
        
        print(f"Decoded PCM bytes: {len(pcm_bytes)} bytes")
        
        # Process PCM audio data
        transcription = await pcm_processor.add_audio_data(pcm_bytes)
        
        # Get the latest notes and actions from the processor
        meeting_summary = pcm_processor.get_meeting_summary()
        latest_notes = ""
        latest_actions = ""
        
        if meeting_summary.get("notes"):
            latest_notes = meeting_summary["notes"][-1]["text"] if meeting_summary["notes"] else ""
        
        if meeting_summary.get("actions"):
            latest_actions = meeting_summary["actions"][-1]["task"] if meeting_summary["actions"] else ""
        
        return JSONResponse(content={
            "success": True,
            "transcription": transcription,
            "notes": latest_notes,
            "actions": latest_actions,
            "message": "PCM audio processed successfully"
        })
        
    except Exception as e:
        print(f"Error processing PCM audio: {e}")
        return JSONResponse(content={
            "success": False,
            "message": f"Error processing PCM audio: {str(e)}"
        }, status_code=500)


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy", "app": settings.app_name}


@app.get("/test-pcm")
async def test_pcm():
    """Test PCM processor endpoint."""
    try:
        # Create test PCM data (1 second of silence at 16kHz)
        import numpy as np
        test_pcm = np.zeros(16000, dtype=np.int16)
        pcm_bytes = test_pcm.tobytes()
        
        # Test the PCM processor
        result = pcm_processor.add_audio_data(pcm_bytes)
        
        return JSONResponse(content={
            "success": True,
            "message": "PCM processor is working",
            "result": result
        })
    except Exception as e:
        return JSONResponse(content={
            "success": False,
            "message": f"PCM processor error: {str(e)}"
        }, status_code=500)


@app.post("/test-analysis")
async def test_analysis():
    """Test analysis with sample transcription."""
    try:
        # Test with sample transcription
        sample_transcription = "Hello everyone. We need to schedule a follow-up meeting next week. I will send the agenda by Friday. Please review the project proposal and prepare your feedback."
        
        # Test the analysis (use the robust extractor)
        analysis = await openai_service.extract_meeting_notes(sample_transcription)
        
        return JSONResponse(content={
            "success": True,
            "transcription": sample_transcription,
            "analysis": analysis
        })
    except Exception as e:
        return JSONResponse(content={
            "success": False,
            "message": f"Analysis test error: {str(e)}"
        }, status_code=500)


if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host=settings.host,
        port=settings.port,
        reload=settings.debug
    )
