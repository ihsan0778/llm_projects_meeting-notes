# Meeting Notes & Action Item Extractor

An intelligent web application that automatically transcribes meeting audio files and extracts structured meeting notes, action items, and summaries using AI-powered analysis.

## Features

- 🎤 **Audio Transcription**: Supports multiple audio formats (MP3, WAV, M4A, FLAC, OGG) using OpenAI Whisper
- 📝 **Smart Analysis**: Extracts meeting notes, action items, and summaries using LLM providers (Ollama or OpenAI)
- ✅ **Action Item Extraction**: Automatically identifies actionable tasks with clean, imperative formatting
- 📋 **Structured Notes**: Generates organized meeting notes with numbered sections and bullet points
- 🔄 **Live Recording**: Real-time meeting transcription and analysis capabilities
- 🎯 **Multiple Providers**: Supports Ollama (local) or OpenAI API for analysis
- 💾 **Fallback Processing**: Rule-based analysis when LLM providers are unavailable

## Requirements

- Python 3.13+
- FFmpeg (for audio processing)
- Ollama (optional, for local LLM analysis) or OpenAI API key

## Installation

1. **Clone or download the repository**

2. **Create a virtual environment**:
   ```bash
   python -m venv venv
   ```

3. **Activate the virtual environment**:
   - Windows: `venv\Scripts\activate`
   - Linux/Mac: `source venv/bin/activate`

4. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

5. **Install FFmpeg** (if not already installed):
   - Windows: Install via winget or download from [FFmpeg website](https://ffmpeg.org/download.html)
   - The app will auto-detect FFmpeg in common Windows locations

6. **Install Ollama** (optional, for local analysis):
   - Download from [Ollama website](https://ollama.ai)
   - Install and run: `ollama pull gemma3:latest` (or your preferred model)

## Configuration

Edit `config.py` to customize settings:

```python
# Analysis Provider (choose one)
analysis_provider: str = "ollama"  # Options: "ollama", "openai", "rule_based"
ollama_model: str = "gemma3:latest"  # Your Ollama model
openai_model: str = "gpt-4o-mini"  # OpenAI model

# Server Configuration
port: int = 8002
host: str = "0.0.0.0"

# File Upload Limits
max_file_size_mb: int = 100
allowed_audio_formats: str = "mp3,wav,m4a,flac,ogg"

# Whisper Model
whisper_model: str = "base"  # Options: tiny, base, small, medium, large
```

**Note**: For OpenAI, set your API key in `config.py` (or use environment variables for production).

## Usage

### Starting the Server

1. **Activate the virtual environment** (if not already activated)

2. **Start the server**:
   ```bash
   python main.py
   ```
   Or using uvicorn directly:
   ```bash
   uvicorn main:app --host 127.0.0.1 --port 8002 --reload
   ```

3. **Open your browser** and navigate to:
   ```
   http://localhost:8002/
   ```

### Uploading Audio Files

1. Click "Choose File" and select your meeting audio file
2. Click "Extract Notes & Action Items"
3. Wait for processing (transcription + analysis)
4. View the extracted:
   - **Meeting Notes**: Structured notes with numbered sections
   - **Action Items**: Clear, actionable tasks
   - **Summary**: Concise meeting overview

### Live Recording

1. Click "Start Live Recording" on the home page
2. Configure meeting details (title, participants, agenda)
3. Start recording and speak
4. View real-time transcription and analysis
5. Stop recording to get final summary

## API Endpoints

### Main Endpoints

- `GET /` - Home page with upload form
- `GET /meeting` - Live recording interface
- `POST /upload` - Upload and process audio file
- `GET /health` - Health check endpoint

### Live Recording Endpoints

- `POST /start-recording` - Start live transcription session
- `POST /stop-recording` - Stop recording and get summary
- `GET /get-live-transcription` - Get live transcription updates
- `POST /upload-audio-chunk` - Upload audio chunk for real-time processing
- `POST /upload-pcm-audio` - Upload raw PCM audio data

### Testing Endpoints

- `POST /test-analysis` - Test analysis with sample transcription
- `GET /docs` - Interactive API documentation (Swagger UI)

## Architecture

### Components

1. **Audio Processor** (`services/audio_processor.py`):
   - Uses OpenAI Whisper for transcription
   - Handles multiple audio formats with FFmpeg conversion
   - Falls back to SpeechRecognition if Whisper fails

2. **Analysis Service** (`services/openai_service.py`):
   - Orchestrates LLM provider calls (Ollama/OpenAI)
   - Post-processes and normalizes action items
   - Falls back to rule-based analysis

3. **LLM Providers** (`services/llm_providers.py`):
   - Ollama integration for local models
   - OpenAI API integration
   - Structured JSON prompt engineering

4. **Web Interface**:
   - FastAPI backend with Jinja2 templates
   - Bootstrap-based responsive UI
   - Real-time updates via JavaScript

### Processing Flow

```
Audio File Upload
    ↓
Whisper Transcription
    ↓
LLM Analysis (Ollama/OpenAI)
    ↓
Post-processing & Normalization
    ↓
Extracted Notes, Actions, Summary
```

## Output Format

### Meeting Notes
- Multi-line string with numbered sections
- Bullet points for key details
- Organized by topic (welcomes, decisions, risks, etc.)

### Action Items
- Array of objects with:
  - `task`: Imperative command (e.g., "Review project proposal")
  - `assignee`: Person responsible (or "TBD")
  - `deadline`: Due date (or "TBD")

### Summary
- 1-3 neutral sentences
- Captures core topics and outcomes
- No first-person pronouns

## Troubleshooting

### Transcription Fails
- Ensure FFmpeg is installed and accessible
- Check audio file format is supported
- Verify file size is under 100MB
- Try converting audio to WAV format

### Analysis Provider Not Working
- **Ollama**: Ensure Ollama is running (`ollama serve`) and model is installed
- **OpenAI**: Verify API key is set correctly in `config.py`
- Check server logs for specific error messages

### Server Won't Start
- Verify Python version (3.13+)
- Check if port 8002 is already in use
- Ensure all dependencies are installed
- Check virtual environment is activated

## Development

### Project Structure

```
.
├── main.py                 # FastAPI application entry point
├── config.py              # Configuration settings
├── requirements.txt       # Python dependencies
├── services/
│   ├── audio_processor.py    # Whisper transcription
│   ├── openai_service.py     # Analysis orchestration
│   ├── llm_providers.py      # LLM provider integrations
│   ├── speech_processor.py   # SpeechRecognition fallback
│   └── ...
├── templates/
│   ├── index.html        # Upload interface
│   └── meeting.html      # Live recording interface
├── static/
│   ├── script.js         # Upload form handling
│   └── ...
└── utils/
    └── file_utils.py     # File validation utilities
```

### Running Tests

Test the analysis endpoint:
```bash
curl -X POST http://localhost:8002/test-analysis
```

## License

This project is provided as-is for educational and development purposes.

## Contributing

Feel free to submit issues, fork the repository, and create pull requests for any improvements.

## Acknowledgments

- OpenAI Whisper for speech transcription
- Ollama for local LLM capabilities
- FastAPI for the web framework

