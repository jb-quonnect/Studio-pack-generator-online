"""Jauge de progression avec temps écoulé et temps restant estimé."""
import time

import streamlit as st


def format_duration(seconds: float) -> str:
    seconds = max(0, int(round(seconds)))
    m, s = divmod(seconds, 60)
    h, m = divmod(m, 60)
    return f"{h} h {m:02d} min" if h else f"{m}:{s:02d}"


def estimate_remaining(progress: float, elapsed: float):
    """Temps restant, ou None tant que l'estimation ne vaut rien (début de tâche)."""
    if progress < 0.03 or elapsed < 3:
        return None
    return elapsed * (1 - progress) / progress


class TimedProgress:
    """Barre + ligne d'état : étape, temps écoulé, temps restant estimé.

    L'affichage ne se rafraîchit qu'à chaque avancée de la tâche (Streamlit ne
    permet pas de tick pendant qu'un fichier se convertit).
    """

    def __init__(self, text: str = "Démarrage…"):
        self.start = time.monotonic()
        self.bar = st.progress(0, text=text)
        self.status = st.empty()
        self._last = 0.0

    def __call__(self, progress: float, message: str):
        now = time.monotonic()
        if progress < 1.0 and now - self._last < 0.15:
            return          # inutile de saturer le websocket
        self._last = now
        elapsed = now - self.start
        progress = min(max(progress, 0.0), 1.0)
        self.bar.progress(progress, text=f"{int(progress * 100)} % · {message}")
        remaining = estimate_remaining(progress, elapsed)
        tail = (f"reste environ {format_duration(remaining)}" if remaining is not None
                else "estimation du temps restant en cours…")
        self.status.caption(f"⏱ Écoulé {format_duration(elapsed)} · {tail}")

    def done(self, message: str = "Terminé !"):
        elapsed = time.monotonic() - self.start
        self.bar.progress(1.0, text=message)
        self.status.caption(f"⏱ Terminé en {format_duration(elapsed)}")
