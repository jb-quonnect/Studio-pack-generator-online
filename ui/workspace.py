"""
Studio Pack Generator Online - Atelier de construction du pack

Un seul écran pour organiser un pack, quelle que soit sa source (RSS, fichiers,
ZIP, pack déjà généré) :

- à gauche, l'explorateur (`custom_components/pack_explorer`) : glisser-déposer,
  chapitres, renommage, avec une miniature pour chaque élément qui a une image ;
- à droite, le panneau de l'élément sélectionné : titre, image (titre mis en
  page ou image importée) et voix du titre (générée, enregistrée au micro ou
  fichier importé). Sans sélection, le panneau règle l'accueil du pack.

Les choix sont rangés dans `OrgItem.meta`, `OrgFolder.meta` et
`OrgState.root_meta` (clés `image_path`, `voice_path`) ; `build_children()` les
reporte sur l'arbre de génération (`TreeNode.item_image` / `item_audio`).

Un seul jeu de widgets, celui de l'élément sélectionné : jamais de widgets par
ligne (cf. CLAUDE.md, « Pièges connus »).
"""

import base64
import hashlib
import io
import os
from typing import Any, Dict, List, Optional, Tuple

import streamlit as st
from PIL import Image

from modules.image_processor import render_text_image
from ui.image_editor import render_image_editor
from ui.organizer import OrgItem, OrgState, get_state, render_organizer

VOICE_TYPES = ["mp3", "wav", "m4a", "ogg", "opus", "flac", "webm"]


def media_dir() -> str:
    """Dossier des images et voix choisies dans l'atelier (propre au visiteur)."""
    from modules.session_manager import get_session_manager
    path = os.path.join(get_session_manager().session.input_dir, "workspace")
    os.makedirs(path, exist_ok=True)
    return path


# ── Miniatures ───────────────────────────────────────────────────────────────

@st.cache_data(max_entries=4000, show_spinner=False)
def _thumb(path: str, mtime: float) -> Optional[str]:
    """Miniature JPEG 64x48 en data URL (affichée en 32x24 dans l'explorateur)."""
    try:
        with Image.open(path) as im:
            im = im.convert("RGB")
            im.thumbnail((64, 48))
            buf = io.BytesIO()
            im.save(buf, "JPEG", quality=70)
        return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()
    except Exception:
        return None


@st.cache_data(max_entries=50, show_spinner=False, ttl=3600)
def _remote_thumb(url: str) -> Optional[str]:
    """Comme `_thumb`, pour une image distante (pochette d'un podcast)."""
    try:
        import requests
        resp = requests.get(url, timeout=15)
        resp.raise_for_status()
        with Image.open(io.BytesIO(resp.content)) as im:
            im = im.convert("RGB")
            im.thumbnail((64, 48))
            buf = io.BytesIO()
            im.save(buf, "JPEG", quality=70)
        return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()
    except Exception:
        return None


def image_of(meta: Dict[str, Any], assets_dir: Optional[str]) -> Optional[str]:
    """Image actuelle d'un élément : choisie dans l'atelier, sinon celle du pack généré."""
    path = meta.get('image_path')
    if path and os.path.exists(path):
        return path
    if assets_dir and meta.get('image'):
        path = os.path.join(assets_dir, meta['image'])
        if os.path.exists(path):
            return path
    return None


def thumbnails(state: OrgState, assets_dir: Optional[str],
               default_image_url: Optional[str] = None) -> Dict[str, str]:
    out = {}
    for obj in [*state.items, *state.folders]:
        path = image_of(obj.meta, assets_dir)
        if path:
            data = _thumb(path, os.path.getmtime(path))
            if data:
                out[obj.id] = data
    if default_image_url:
        # Les chapitres sans image choisie prennent la pochette du podcast. Une seule
        # image à récupérer : les miniatures des épisodes ne sont pas téléchargées ici.
        cover = None
        for folder in state.folders:
            if folder.id not in out:
                cover = cover or _remote_thumb(default_image_url)
                if cover:
                    out[folder.id] = cover
    return out


# ── Atelier ──────────────────────────────────────────────────────────────────

def render_workspace(
    ns: str,
    *,
    pack_title: str,
    height: int = 460,
    autosplit: Optional[List[Tuple[str, str, str]]] = None,
    item_noun: str = "histoire",
    assets_dir: Optional[str] = None,
    default_image_url: Optional[str] = None,
) -> OrgState:
    """
    Affiche l'explorateur et le panneau de l'élément sélectionné.

    Args:
        ns: espace de noms de l'organiseur (déjà initialisé par `init_state`).
        pack_title: titre du pack, pour le panneau d'accueil.
        assets_dir: dossier des assets d'un pack déjà généré (onglet « Modifier »),
            pour afficher ses images d'origine.
        default_image_url: pochette de la source (podcast), image par défaut de l'accueil,
            des chapitres et des éléments qui n'ont pas d'image propre.
    """
    current = get_state(ns)
    thumbs = thumbnails(current, assets_dir, default_image_url) if current else {}

    col_tree, col_panel = st.columns([3, 2], gap="medium")
    with col_tree:
        state = render_organizer(ns, height=height, autosplit=autosplit,
                                 item_noun=item_noun, thumbs=thumbs)
    with col_panel:
        with st.container(border=True):
            _render_panel(ns, state, pack_title, item_noun, assets_dir, default_image_url)
    return state


def _render_panel(ns: str, state: OrgState, pack_title: str, item_noun: str,
                  assets_dir: Optional[str], default_image_url: Optional[str] = None) -> None:
    selected = [o for o in [*state.items, *state.folders] if o.id in state.selected]
    if len(selected) > 1:
        st.markdown(f"#### {len(selected)} éléments sélectionnés")
        st.caption("Sélectionnez un seul élément pour régler son titre, son image et sa voix. "
                   "Échap ou un clic dans le vide de la liste revient au pack.")
        return

    if selected:
        obj = selected[0]
        is_item = isinstance(obj, OrgItem)
        title = obj.title if is_item else obj.name
        meta = obj.meta
        key = obj.id
        st.markdown(f"#### {'🎵' if is_item else '📁'} {item_noun.capitalize() if is_item else 'Chapitre'}")
        _render_title(ns, state, obj, title, is_item)
    else:
        title = pack_title
        meta = state.root_meta
        key = "__root__"
        st.markdown("#### 📦 Accueil du pack")
        st.caption(f"« {pack_title} » : image et voix affichées à l'ouverture du pack. "
                   "Sélectionnez un chapitre ou une histoire pour le régler.")

    _render_image(ns, key, title, meta, assets_dir, default_image_url)
    _render_voice(ns, key, title, meta)


def _render_title(ns: str, state: OrgState, obj: Any, title: str, is_item: bool) -> None:
    # Le champ garde sa valeur d'un rerun à l'autre : on le réaligne quand le
    # titre a changé ailleurs (renommage dans l'explorateur), sinon il
    # annulerait ce renommage.
    wkey = f"ws_{ns}_{obj.id}_title"
    seen = f"{wkey}_seen"
    if st.session_state.get(seen) != title:
        st.session_state[wkey] = title
        st.session_state[seen] = title
    new = st.text_input("Titre", key=wkey,
                        help="Sert à la voix générée et à l'image automatique. "
                             "Vous pouvez aussi renommer dans l'explorateur (F2).").strip()
    if new and new != title:
        if is_item:
            obj.title = new
        else:
            obj.name = new
        st.session_state[seen] = new
        state.sync_rev += 1     # resynchronise l'explorateur (cf. ui/organizer.py, règle 1)
        st.rerun()


def _render_image(ns: str, key: str, title: str, meta: Dict[str, Any],
                  assets_dir: Optional[str], default_image_url: Optional[str] = None) -> None:
    st.markdown("**Image**")
    editing_key = f"ws_{ns}_img_editing"
    current = image_of(meta, assets_dir)

    col_img, col_btn = st.columns([3, 2])
    with col_img:
        remote = meta.get('image_url') or default_image_url
        if current:
            st.image(current, width=200)
        elif remote:
            st.image(remote, width=200,
                     caption="Image d'origine" if meta.get('image_url') and meta['image_url'] != default_image_url
                     else "Pochette du podcast")
        else:
            st.image(render_text_image(title), width=200,
                     caption="Automatique : image du fichier s'il en a une, sinon le titre")
    with col_btn:
        if st.button("🖼️ Changer", key=f"ws_{ns}_{key}_img_change", use_container_width=True):
            st.session_state[editing_key] = key
            st.rerun()
        if meta.get('image_path') and st.button("↩️ Annuler", key=f"ws_{ns}_{key}_img_reset",
                                                use_container_width=True,
                                                help="Revenir à l'image d'origine ou automatique"):
            meta.pop('image_path', None)
            st.rerun()

    if st.session_state.get(editing_key) == key:
        def apply(name: str) -> None:
            meta['image_path'] = os.path.join(media_dir(), name)

        def close() -> None:
            st.session_state.pop(editing_key, None)

        render_image_editor(f"{ns}_{key}", title, media_dir(), None, apply, close)


def _render_voice(ns: str, key: str, title: str, meta: Dict[str, Any]) -> None:
    st.markdown("**Voix du titre**")
    rkey = f"ws_{ns}_{key}_voice"
    # Si la voix a changé hors de ce widget (comme le titre, cf. _render_title),
    # l'état mémorisé du bouton radio est périmé : on le réaligne sur le modèle,
    # sinon un « Voix générée » resté en mémoire effacerait l'enregistrement.
    seen_key = f"{rkey}_seen"
    current = meta.get('voice_path')
    if rkey not in st.session_state or st.session_state.get(seen_key, current) != current:
        st.session_state[rkey] = "own" if current else "tts"
    st.session_state[seen_key] = current
    choice = st.radio(
        "Voix du titre", ["tts", "own"], key=rkey, horizontal=True,
        label_visibility="collapsed",
        format_func=lambda v: "🤖 Voix générée" if v == "tts" else "🎙️ Ma voix",
    )

    if choice == "tts":
        meta.pop('voice_path', None)
        st.session_state[seen_key] = None
        if st.button("🔊 Écouter la voix générée", key=f"{rkey}_listen"):
            _preview_tts(title)
        return

    recorded = st.audio_input("Enregistrer au micro", key=f"{rkey}_rec")
    uploaded = st.file_uploader("ou importer un fichier audio", type=VOICE_TYPES,
                                key=f"{rkey}_file")
    source = recorded or uploaded
    if source is not None:
        data = source.getvalue()
        if data:
            ext = os.path.splitext(getattr(source, "name", "") or "")[1].lower() or ".wav"
            path = os.path.join(media_dir(), f"voice_{hashlib.sha1(data).hexdigest()[:16]}{ext}")
            if not os.path.exists(path):
                with open(path, "wb") as f:
                    f.write(data)
            meta['voice_path'] = path
            st.session_state[seen_key] = path

    if meta.get('voice_path') and os.path.exists(meta['voice_path']):
        st.audio(meta['voice_path'])
    else:
        st.caption("Tant qu'aucun enregistrement n'est fourni, la voix générée est utilisée.")


def _preview_tts(text: str) -> None:
    import tempfile
    from modules.tts_engine import synthesize_navigation_audio

    with tempfile.TemporaryDirectory() as tmp:
        out = os.path.join(tmp, "preview.mp3")
        ok = synthesize_navigation_audio(text, out, st.session_state.get('tts_model'))
        if ok and os.path.exists(out):
            with open(out, "rb") as f:
                st.audio(f.read(), format="audio/mp3")
        else:
            st.warning("Synthèse vocale indisponible pour le moment.")
