"""
Studio Pack Generator Online - Session Manager

Manages temporary directories and session state for ephemeral file processing.
Each user session gets a unique temporary folder that is cleaned up after use.
"""

import os
import shutil
import tempfile
import logging
from pathlib import Path
from typing import Optional, Dict
from dataclasses import dataclass, field


logger = logging.getLogger(__name__)


@dataclass
class SessionState:
    """Holds state for a single user session."""
    
    # Temporary directory for this session
    temp_dir: str = ""
    
    # Subdirectories
    input_dir: str = ""      # For uploaded files
    output_dir: str = ""     # For generated pack
    assets_dir: str = ""     # For processed assets
    
    # Counter for generated files (for resource warning)
    files_generated: int = 0
    
    # Warning threshold
    file_warning_threshold: int = 500
    
    # Pack metadata
    pack_title: str = "Mon Pack"
    pack_description: str = ""
    
    # Processing options
    add_delay: bool = False
    night_mode: bool = False
    normalize_audio: bool = True
    
    # TTS settings
    tts_model: str = "fr_FR-siwis-medium"
    
    # Asset tracking: maps original path -> SHA1 filename
    asset_map: Dict[str, str] = field(default_factory=dict)
    
    # Node structure for story.json
    nodes: list = field(default_factory=list)


class SessionManager:
    """
    Manages temporary file storage for a user session.
    
    Creates isolated temp directories and handles cleanup.
    """
    
    def __init__(self):
        self._session: Optional[SessionState] = None
        self._base_temp_dir: Optional[str] = None
    
    @property
    def session(self) -> SessionState:
        """Get current session, creating one if needed."""
        if self._session is None or not os.path.isdir(self._session.temp_dir):
            self.create_session()
        self._touch()
        return self._session

    def _touch(self) -> None:
        """Marque le dossier comme utilisé (cf. purge_stale_sessions)."""
        import time
        now = time.time()
        if now - getattr(self, "_last_touch", 0) > 60:
            try:
                os.utime(self._base_temp_dir, None)
            except OSError:
                pass
            self._last_touch = now

    def clear_output(self) -> None:
        """Vide le dossier de sortie avant une nouvelle génération : sinon les
        fichiers du pack précédent se retrouvent dans le ZIP du suivant."""
        out = self.session.output_dir
        shutil.rmtree(out, ignore_errors=True)
        os.makedirs(self.session.assets_dir, exist_ok=True)
    
    def create_session(self) -> SessionState:
        """
        Create a new session with a unique temporary directory.
        
        Returns:
            New SessionState with initialized directories
        """
        # Clean up any existing session
        if self._session is not None:
            self.cleanup_session()
        self._session = None
        
        # Create base temp directory
        self._base_temp_dir = tempfile.mkdtemp(prefix="spg_")
        
        # Create subdirectories
        input_dir = os.path.join(self._base_temp_dir, "input")
        output_dir = os.path.join(self._base_temp_dir, "output")
        assets_dir = os.path.join(self._base_temp_dir, "output", "assets")
        
        os.makedirs(input_dir, exist_ok=True)
        os.makedirs(output_dir, exist_ok=True)
        os.makedirs(assets_dir, exist_ok=True)
        
        self._session = SessionState(
            temp_dir=self._base_temp_dir,
            input_dir=input_dir,
            output_dir=output_dir,
            assets_dir=assets_dir
        )
        
        logger.info(f"Created session in {self._base_temp_dir}")
        return self._session
    
    def cleanup_session(self) -> None:
        """
        Clean up the current session's temporary files.
        
        Removes all files and directories associated with the session.
        """
        if self._base_temp_dir and os.path.exists(self._base_temp_dir):
            try:
                shutil.rmtree(self._base_temp_dir)
                logger.info(f"Cleaned up session: {self._base_temp_dir}")
            except Exception as e:
                logger.error(f"Failed to cleanup session: {e}")
        
        self._session = None
        self._base_temp_dir = None
    
    def increment_file_count(self, count: int = 1) -> int:
        """
        Increment the generated file counter.
        
        Args:
            count: Number to add to counter
            
        Returns:
            New total count
        """
        self.session.files_generated += count
        return self.session.files_generated
    
    def get_output_zip_path(self) -> str:
        """
        Get the path for the output ZIP file.
        
        Returns:
            Path for output ZIP
        """
        safe_title = self.session.pack_title.replace(' ', '_')[:50]
        return os.path.join(self.session.temp_dir, f"{safe_title}.zip")


# ── Un gestionnaire par visiteur ─────────────────────────────────────────────
# Le gestionnaire vit dans st.session_state : chaque onglet de navigateur a son
# propre dossier de travail. Hors de Streamlit (scripts, tests), on retombe sur
# une instance globale au processus.

_STATE_KEY = "_spgo_session_manager"
_STALE_AFTER_S = 6 * 3600   # dossiers de sessions terminées effacés après 6 h
_global_manager: Optional["SessionManager"] = None


def _streamlit_state():
    try:
        from streamlit.runtime.scriptrunner import get_script_run_ctx
        if get_script_run_ctx() is None:
            return None
        import streamlit as st
        return st.session_state
    except Exception:
        return None


def purge_stale_sessions(max_age_s: int = _STALE_AFTER_S) -> int:
    """Efface les dossiers spg_* que plus aucune session n'a touchés depuis max_age_s."""
    import time
    base = tempfile.gettempdir()
    now, removed = time.time(), 0
    try:
        names = os.listdir(base)
    except OSError:
        return 0
    for name in names:
        if not name.startswith("spg_"):
            continue
        path = os.path.join(base, name)
        try:
            if os.path.isdir(path) and now - os.path.getmtime(path) > max_age_s:
                shutil.rmtree(path, ignore_errors=True)
                removed += 1
        except OSError:
            continue
    if removed:
        logger.info(f"Purged {removed} stale session folder(s)")
    return removed


def get_session_manager() -> SessionManager:
    """Gestionnaire du visiteur courant (ou global hors Streamlit)."""
    global _global_manager
    state = _streamlit_state()
    if state is not None:
        manager = state.get(_STATE_KEY)
        if manager is None:
            manager = SessionManager()
            state[_STATE_KEY] = manager
        return manager
    if _global_manager is None:
        _global_manager = SessionManager()
    return _global_manager


def reset_session_manager() -> SessionManager:
    """Remplace le gestionnaire du visiteur courant par un neuf (dossier vide)."""
    global _global_manager
    purge_stale_sessions()
    state = _streamlit_state()
    old = state.get(_STATE_KEY) if state is not None else _global_manager
    if old is not None:
        old.cleanup_session()
    manager = SessionManager()
    if state is not None:
        state[_STATE_KEY] = manager
    else:
        _global_manager = manager
    return manager
