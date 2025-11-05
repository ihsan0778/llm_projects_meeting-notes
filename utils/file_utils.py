"""
File utility functions for handling audio files and cleanup.
"""
import os
from pathlib import Path
from typing import List
from fastapi import UploadFile

from config import settings


def validate_audio_file(file: UploadFile) -> bool:
    """
    Validate if the uploaded file is a supported audio format.
    
    Args:
        file: The uploaded file
        
    Returns:
        True if valid, False otherwise
    """
    if not file.filename:
        return False
    
    file_extension = Path(file.filename).suffix.lower().lstrip('.')
    return file_extension in settings.allowed_audio_formats


def get_file_size_mb(file: UploadFile) -> float:
    """
    Get file size in MB.
    
    Args:
        file: The uploaded file
        
    Returns:
        File size in MB
    """
    if hasattr(file, 'size') and file.size:
        return file.size / (1024 * 1024)
    return 0.0


def cleanup_temp_files(file_paths: List[str]) -> None:
    """
    Clean up temporary files.
    
    Args:
        file_paths: List of file paths to delete
    """
    for file_path in file_paths:
        try:
            if os.path.exists(file_path):
                os.unlink(file_path)
        except Exception as e:
            print(f"Error deleting temporary file {file_path}: {e}")


def ensure_directory_exists(directory_path: str) -> None:
    """
    Ensure a directory exists, create if it doesn't.
    
    Args:
        directory_path: Path to the directory
    """
    Path(directory_path).mkdir(parents=True, exist_ok=True)

