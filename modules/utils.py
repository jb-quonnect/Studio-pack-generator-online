"""
Studio Pack Generator Online - Utility Functions

Provides helper functions for SHA1 hashing, file naming, and path manipulation.
"""

import hashlib
import os
import re
from pathlib import Path


def compute_sha1(file_path: str) -> str:
    """
    Compute SHA1 hash of a file.
    
    Args:
        file_path: Path to the file
        
    Returns:
        SHA1 hash as hexadecimal string
    """
    sha1 = hashlib.sha1()
    with open(file_path, 'rb') as f:
        while chunk := f.read(8192):
            sha1.update(chunk)
    return sha1.hexdigest()


_KNOWN_EXTENSIONS = {'.mp3', '.ogg', '.opus', '.wav', '.m4a', '.flac', '.png', '.jpg',
                     '.jpeg', '.gif', '.webp', '.zip'}


def clean_name(name: str) -> str:
    """
    Clean a file or folder name for display.
    
    - Removes leading numbers and separators (e.g., "01 - " or "12_")
    - Replaces underscores with spaces
    - Removes file extension
    
    Args:
        name: Original filename or folder name
        
    Returns:
        Cleaned name suitable for display and TTS
    """
    # Retire l'extension seulement si c'en est une (« Dr. Seuss raconte » garde
    # son titre entier, « Questions/Réponses » aussi)
    name_without_ext = name
    if Path(name).suffix.lower() in _KNOWN_EXTENSIONS:
        name_without_ext = name[:-len(Path(name).suffix)]
    
    # Retire un numéro d'ordre en tête : « 01 - », « 12_ », « 1. », « 01 ».
    # Un chiffre suivi d'un simple espace (« 3 petits cochons ») fait partie du titre.
    cleaned = re.sub(r'^(?:\d+\s*[\-_.]+\s*|0\d*\s+)', '', name_without_ext)
    cleaned = re.sub(r'^\s+', '', cleaned)
    
    # Replace underscores with spaces
    cleaned = cleaned.replace('_', ' ')
    
    # Trim whitespace
    cleaned = cleaned.strip()
    
    # If cleaning removed everything, use original
    return cleaned if cleaned else name_without_ext


def ensure_dir(path: str) -> str:
    """
    Ensure a directory exists, creating it if necessary.
    
    Args:
        path: Directory path
        
    Returns:
        The path that was created/verified
    """
    os.makedirs(path, exist_ok=True)
    return path


def is_audio_file(filename: str) -> bool:
    """
    Check if a file is a supported audio format.
    
    Args:
        filename: Filename to check
        
    Returns:
        True if audio file, False otherwise
    """
    audio_extensions = {'.mp3', '.ogg', '.opus', '.wav', '.m4a', '.flac'}
    return Path(filename).suffix.lower() in audio_extensions


def is_special_file(filename: str) -> bool:
    """
    Check if a file is a special control file (0-item, thumbnail, etc.).
    
    Args:
        filename: Filename to check
        
    Returns:
        True if special file, False otherwise
    """
    special_patterns = [
        '0-item.mp3', '0-item.png', '0-item.jpg',
        'thumbnail.png', 'thumbnail.jpg',
        'metadata.json', '0-config.json',
        '0-night-mode.mp3'
    ]
    return Path(filename).name.lower() in [p.lower() for p in special_patterns]


def sanitize_filename(filename: str) -> str:
    """
    Remove or replace characters that are invalid in filenames.
    
    Args:
        filename: Original filename
        
    Returns:
        Sanitized filename
    """
    # Replace problematic characters
    invalid_chars = '<>:"/\\|?*'
    result = filename
    for char in invalid_chars:
        result = result.replace(char, '_')
    return result


def generate_uuid() -> str:
    """
    Generate a unique identifier for story nodes.
    
    Returns:
        UUID string
    """
    import uuid
    return str(uuid.uuid4())
