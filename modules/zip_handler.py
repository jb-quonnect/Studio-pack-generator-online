"""
Studio Pack Generator Online - ZIP Handler

Handles ZIP file operations:
- Import: Extract and parse ZIP archives containing story structure
- Export: Create final pack ZIP with story.json and assets
- Aggregation: Embed existing pack ZIPs as sub-menus
- Extraction: Reverse-engineer a pack ZIP back to folder structure
"""

import os
import json
import zipfile
import logging
from pathlib import Path
from typing import Optional, Dict, List, Any

from .utils import ensure_dir


logger = logging.getLogger(__name__)


def extract_zip(zip_path: str, output_dir: str) -> bool:
    """
    Extract a ZIP file to a directory.
    
    Args:
        zip_path: Path to ZIP file
        output_dir: Directory to extract to
        
    Returns:
        True if successful
    """
    try:
        ensure_dir(output_dir)
        
        with zipfile.ZipFile(zip_path, 'r') as zf:
            zf.extractall(output_dir)
        
        logger.info(f"Extracted {zip_path} to {output_dir}")
        return True
        
    except Exception as e:
        logger.error(f"Failed to extract ZIP: {e}")
        return False


def is_studio_pack(zip_path: str) -> bool:
    """
    Check if a ZIP file is a valid Studio Pack.
    
    Args:
        zip_path: Path to ZIP file
        
    Returns:
        True if it's a valid Studio Pack
    """
    try:
        with zipfile.ZipFile(zip_path, 'r') as zf:
            names = zf.namelist()
            return 'story.json' in names
    except:
        return False


def create_pack_zip(
    output_dir: str,
    zip_path: str,
    include_files: Optional[List[str]] = None
) -> bool:
    """
    Create a ZIP file from the output directory.
    
    Args:
        output_dir: Directory containing story.json and assets/
        zip_path: Path for output ZIP file
        include_files: Optional list of specific files to include
        
    Returns:
        True if successful
    """
    try:
        with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zf:
            for root, dirs, files in os.walk(output_dir):
                for file in files:
                    file_path = os.path.join(root, file)
                    arcname = os.path.relpath(file_path, output_dir)
                    
                    # Filter if include_files specified
                    if include_files and arcname not in include_files:
                        continue
                    
                    zf.write(file_path, arcname)
        
        logger.info(f"Created pack ZIP: {zip_path}")
        return True
        
    except Exception as e:
        logger.error(f"Failed to create ZIP: {e}")
        return False


def get_zip_info(zip_path: str) -> Optional[Dict[str, Any]]:
    """
    Get information about a ZIP file.
    
    Args:
        zip_path: Path to ZIP file
        
    Returns:
        Dictionary with file count, size info, etc.
    """
    try:
        info = {
            'file_count': 0,
            'total_size': 0,
            'compressed_size': 0,
            'is_studio_pack': False,
            'pack_title': None
        }
        
        with zipfile.ZipFile(zip_path, 'r') as zf:
            info['file_count'] = len(zf.namelist())
            
            for zi in zf.infolist():
                info['total_size'] += zi.file_size
                info['compressed_size'] += zi.compress_size
            
            # Check for story.json
            if 'story.json' in zf.namelist():
                info['is_studio_pack'] = True
                try:
                    with zf.open('story.json') as f:
                        story = json.load(f)
                        info['pack_title'] = story.get('title', 'Unknown')
                except:
                    pass
        
        return info
        
    except Exception as e:
        logger.error(f"Failed to get ZIP info: {e}")
        return None
