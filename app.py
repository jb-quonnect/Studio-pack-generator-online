"""
Studio Pack Generator Online

Application web pour générer des packs audio compatibles "Studio Pack"
pour les boîtes à histoires (Lunii, Telmi, etc.)

Fonctionnalités:
- Import de fichiers audio/images ou flux RSS
- Conversion automatique au format cible (MP3 44100Hz Mono, PNG 320x240)
- Synthèse vocale pour les menus de navigation
- Simulateur de navigation avant téléchargement
- Mode éphémère (suppression des fichiers après génération)
"""

import streamlit as st
import streamlit.components.v1 as components


# Streamlit refuses to serve static files larger than 200 MB (hard-coded
# MAX_APP_STATIC_FILE_SIZE → HTTP 404 "File is too large"). Big Lunii packs
# exceed that, so raise the cap best-effort. This runs on every script exec,
# i.e. before the user can reach a download link. Guarded: never breaks the app.
def _raise_streamlit_static_limit(limit: int = 4 * 1024 * 1024 * 1024):
    import importlib
    for mod_name in (
        "streamlit.web.server.starlette.starlette_routes",
        "streamlit.web.server.starlette.starlette_server_config",
        "streamlit.web.server.routes",  # older (tornado) layouts
    ):
        try:
            mod = importlib.import_module(mod_name)
            if hasattr(mod, "MAX_APP_STATIC_FILE_SIZE"):
                mod.MAX_APP_STATIC_FILE_SIZE = limit
        except Exception:
            pass


_raise_streamlit_static_limit()
import os
import tempfile
import logging
import time
import subprocess

# Configuration logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Import des modules
from modules.session_manager import get_session_manager, reset_session_manager
from modules.audio_processor import is_ffmpeg_available
from modules.utils import ensure_dir, clean_name
from modules.tts_engine import get_tts_engine
from modules.pack_builder import PackBuilder, BuildOptions, parse_folder_to_tree, TreeNode
from ui.organizer import OrgItem, OrgFolder, OrgState, ROOT, build_children, get_state as get_org_state, init_state as org_init, reset_state as org_reset
from ui.workspace import render_workspace
from modules.zip_handler import extract_zip, get_zip_info
from modules.rss_handler import parse_rss_feed, RssFeed, download_episode_audio
from modules.story_generator import load_story_pack
from modules.lunii_converter import LuniiPackConverter, is_lunii_pack, validate_studio_pack

# Configuration de la page
st.set_page_config(
    page_title="Studio Pack Generator Online",
    page_icon="📦",
    layout="wide",
    initial_sidebar_state="expanded"
)

# CSS personnalisé
st.markdown("""
<style>
    .main-header {
        font-size: 2.5rem;
        font-weight: bold;
        background: linear-gradient(90deg, #FF6B35, #F7C59F);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        text-align: center;
        margin-bottom: 0.5rem;
    }
    .sub-header {
        font-size: 1.2rem;
        color: #888;
        text-align: center;
        margin-bottom: 2rem;
    }
    .stTabs [data-baseweb="tab-list"] {
        gap: 8px;
    }
    .stTabs [data-baseweb="tab"] {
        padding: 10px 20px;
        border-radius: 8px;
    }
    .legal-notice {
        font-size: 0.75rem;
        color: #666;
        text-align: center;
        padding: 1rem;
        border-top: 1px solid #333;
        margin-top: 2rem;
        background: rgba(0,0,0,0.2);
        border-radius: 8px;
    }
    .success-card {
        background: linear-gradient(135deg, #1a472a, #2d5a3d);
        padding: 1.5rem;
        border-radius: 12px;
        border: 1px solid #28A745;
    }
    .warning-card {
        background: linear-gradient(135deg, #4a3f00, #5c4d00);
        padding: 1rem;
        border-radius: 8px;
        border: 1px solid #FFC107;
    }
</style>
""", unsafe_allow_html=True)


# ─── Umami Analytics ──────────────────────────────────────────────────────────

def inject_umami_analytics():
    """Injecte le script de tracking Umami si les variables d'environnement sont configurées.
    
    Variables d'environnement requises :
    - UMAMI_URL       : URL de votre instance Umami (ex: https://umami.example.com)
    - UMAMI_WEBSITE_ID: Identifiant du site dans Umami
    """
    umami_url = os.environ.get("UMAMI_URL", "").rstrip("/")
    website_id = os.environ.get("UMAMI_WEBSITE_ID", "")
    
    if not umami_url or not website_id:
        return  # Umami non configuré, on ne fait rien
    
    # Injecter le script une seule fois par session
    if st.session_state.get('_umami_injected'):
        return
    st.session_state['_umami_injected'] = True
    
    script_url = f"{umami_url}/script.js"
    
    html = f"""
    <script
        defer
        src="{script_url}"
        data-website-id="{website_id}"
        data-auto-track="true"
    ></script>
    """
    components.html(html, height=0)


def track_event(event_name: str, data: dict = None):
    """Envoie un événement personnalisé à Umami via JavaScript.
    
    Args:
        event_name: Nom de l'événement (ex: 'pack_generated')
        data: Dictionnaire de données optionnelles associées à l'événement
    """
    umami_url = os.environ.get("UMAMI_URL", "")
    website_id = os.environ.get("UMAMI_WEBSITE_ID", "")
    
    if not umami_url or not website_id:
        return
    
    import json
    data_json = json.dumps(data or {})
    
    js = f"""
    <script>
    (function() {{
        function sendEvent() {{
            if (typeof umami !== 'undefined') {{
                umami.track('{event_name}', {data_json});
            }} else {{
                // Retry after a delay if umami not loaded yet
                setTimeout(sendEvent, 500);
            }}
        }}
        sendEvent();
    }})();
    </script>
    """
    components.html(js, height=0)


def _write_download_file(data: bytes) -> str:
    """Write `data` under static/downloads/ (content-addressed) and return the
    served relative path (app/static/downloads/<sha1>.zip).

    Shared by serve_download_link (a normal <a download> link) and the Lunii
    auto-install flow (the browser component fetches this same URL). Serving via
    a real HTTP file avoids st.download_button, which embeds the whole payload in
    the page and freezes the browser on large packs.
    """
    import hashlib

    downloads_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static", "downloads")
    os.makedirs(downloads_dir, exist_ok=True)

    # Best-effort cleanup of files older than 1h to avoid unbounded growth.
    now = time.time()
    for old in os.listdir(downloads_dir):
        if old == ".gitkeep":
            continue
        old_path = os.path.join(downloads_dir, old)
        try:
            if now - os.path.getmtime(old_path) > 3600:
                os.remove(old_path)
                logger.info(f"[download] cleaned old file {old_path}")
        except OSError:
            pass

    digest = hashlib.sha1(data).hexdigest()[:16]
    served_path = os.path.join(downloads_dir, f"{digest}.zip")
    if not os.path.exists(served_path):
        with open(served_path, "wb") as f:
            f.write(data)
    logger.info(
        f"[download] served -> {served_path} ({len(data)} bytes) "
        f"exists={os.path.exists(served_path)}"
    )
    return f"app/static/downloads/{digest}.zip"


def serve_download_link(label: str, filename: str, data: bytes):
    """Render a download as a real HTTP link served by Streamlit static serving."""
    import html

    try:
        href = _write_download_file(data)
    except Exception as e:
        logger.error(f"[download] failed to write file: {e}", exc_info=True)
        st.error(f"Erreur lors de la préparation du téléchargement : {e}")
        return

    # If the raised static-serving cap did not take effect, files >200 MB would
    # 404. Warn the user so a failed download is not a mystery.
    if len(data) > 200 * 1024 * 1024:
        st.caption(
            f"⚠️ Ce fichier est volumineux ({len(data) // (1024 * 1024)} Mo). "
            "Si le téléchargement échoue, réessayez ou contactez le support."
        )

    safe_filename = html.escape(filename or "pack.zip", quote=True)
    st.markdown(
        f'<a href="{href}" download="{safe_filename}" '
        f'style="display:inline-flex;align-items:center;justify-content:center;gap:0.4rem;'
        f'width:100%;padding:0.55rem 1rem;background:#FF6B35;color:#fff;border-radius:0.5rem;'
        f'text-decoration:none;font-weight:600;box-sizing:border-box;">{label}</a>',
        unsafe_allow_html=True,
    )


def _prepare_lunii_pack(zip_bytes: bytes, filename: str):
    """From an uploaded .zip (Studio or Lunii format), return the bytes ready to
    install on the device.

    Returns (lunii_bytes, lunii_name, None) on success, or (None, None, error).
    A pack already in Lunii format is returned as-is; a Studio pack is converted.
    """
    import tempfile

    tmp_in = None
    try:
        with tempfile.NamedTemporaryFile(suffix=".zip", delete=False) as tf:
            tf.write(zip_bytes)
            tmp_in = tf.name

        if is_lunii_pack(tmp_in):
            return zip_bytes, filename, None

        is_valid, msg = validate_studio_pack(tmp_in)
        if not is_valid:
            return None, None, f"Format de pack non reconnu : {msg}"

        out_path = tmp_in[:-4] + "_lunii.zip"
        converter = LuniiPackConverter(zip_path=tmp_in, version="V2")
        result = converter.convert(output_path=out_path)
        if not result or not os.path.exists(result):
            return None, None, f"La conversion au format Lunii a échoué : {converter.last_error or 'erreur inconnue'}"

        with open(result, "rb") as f:
            lunii_bytes = f.read()
        try:
            os.unlink(result)
        except OSError:
            pass

        base = os.path.splitext(os.path.basename(filename))[0]
        return lunii_bytes, f"{base}_lunii.zip", None
    except Exception as e:
        logger.error(f"[lunii import] preparation failed: {e}", exc_info=True)
        return None, None, str(e)
    finally:
        if tmp_in:
            try:
                os.unlink(tmp_in)
            except OSError:
                pass


def forget_lunii_conversion():
    """Le pack a changé : la conversion Lunii précédente ne lui correspond plus."""
    st.session_state.lunii_conversion_complete = False
    st.session_state.lunii_zip_data = None
    st.session_state.lunii_zip_filename = None


def adopt_pack_info(source_sig: str, title: str, description: str = ""):
    """Pré-remplit titre et description du pack depuis la source (podcast, ZIP).

    Une seule fois par source : les modifications de l'utilisateur ensuite
    ne sont pas écrasées, mais un changement de source repart de la nouvelle.
    """
    if st.session_state.get('pack_info_sig') == source_sig:
        return
    import html
    import re
    desc = html.unescape(re.sub(r"<[^>]+>", " ", description or ""))
    desc = re.sub(r"\s+", " ", desc).strip()
    st.session_state.pack_info_sig = source_sig
    st.session_state.pack_title = (title or "").strip() or "Mon Pack"
    st.session_state.pack_description = desc[:500]
    # Les champs sont réalignés par render_pack_settings, avant leur création.


def init_session_state():
    """Initialise l'état de session Streamlit."""
    if 'initialized' not in st.session_state:
        st.session_state.initialized = True
        st.session_state.input_type = 'files'
        st.session_state.pack_title = "Mon Pack"
        st.session_state.pack_description = ""
        st.session_state.generation_complete = False
        st.session_state.view = 'home'  # 'home' (choix) | 'create' | 'lunii'
        st.session_state.output_zip_path = None
        st.session_state.output_zip_data = None  # Store ZIP binary for persistence
        st.session_state.output_pack_filename = None  # Store filename
        
        # RSS settings
        st.session_state.rss_episodes_per_part = 10
        st.session_state.rss_feed = None

        # Tree structure for manual building
        st.session_state.tree_nodes = []
        
        # Lunii settings
        st.session_state.lunii_zip_data = None
        st.session_state.lunii_zip_filename = None
        st.session_state.lunii_conversion_complete = False
        
        # Create a new session
        reset_session_manager()
        
        logger.info("Session state initialized")


def render_header():
    """Affiche l'en-tête de l'application."""
    st.markdown('<div class="main-header">📦 Studio Pack Generator Online</div>', 
                unsafe_allow_html=True)
    st.markdown('<div class="sub-header">Créez des packs audio pour votre boîte à histoires</div>', 
                unsafe_allow_html=True)


def render_options():
    """Options de génération, dans la barre latérale du parcours « Créer un pack »."""
    st.sidebar.markdown("## ⚙️ Options")

    with st.sidebar.expander("🎵 Audio", expanded=False):
        st.checkbox(
            "Normaliser le volume",
            value=True,
            key='normalize_audio',
            help="Applique une normalisation dynamique du volume"
        )
        st.checkbox(
            "Ajouter silence (1s)",
            value=False,
            key='add_delay',
            help="Ajoute 1 seconde de silence au début et à la fin"
        )

    with st.sidebar.expander("🗣️ Synthèse vocale", expanded=False):
        tts_models = [
            ("fr_FR-siwis-medium", "Siwis Medium (Femme) ⭐"),
            ("fr_FR-siwis-low", "Siwis Low (Femme, léger)"),
            ("fr_FR-gilles-low", "Gilles Low (Homme)"),
            ("fr_FR-tom-medium", "Tom Medium (Homme)"),
            ("fr_FR-upmc-medium", "UPMC Medium"),
        ]
        st.selectbox(
            "Modèle TTS",
            options=[m[0] for m in tts_models],
            format_func=lambda x: next((m[1] for m in tts_models if m[0] == x), x),
            key='tts_model'
        )

        status = get_tts_engine().get_engine_status()
        if status['piper']:
            st.success("✅ Piper TTS disponible")
        elif status['gtts']:
            st.warning("⚠️ Utilisation de gTTS (fallback)")
        else:
            st.error("❌ Aucun moteur TTS disponible")


def render_input_tabs():
    """Affiche les onglets de sélection du type d'entrée."""
    tab_rss, tab_files, tab_zip = st.tabs([
        "📡 Flux RSS",
        "📁 Fichiers",
        "📦 Import ZIP",
    ])
    
    with tab_rss:
        render_rss_input()
        
    with tab_files:
        render_file_upload()
    
    with tab_zip:
        render_zip_upload()


@st.cache_resource
def log_system_health():
    """Écrit l'état des outils système dans les journaux du serveur, une fois par processus."""
    health = check_system_health()
    logger.info(
        "System health: ffmpeg=%s piper_module=%s piper_bin=%s espeak=%s write=%s distro=%s",
        health["ffmpeg"], health["piper_module"], health["piper_bin"],
        health["espeak"], health["write_access"], health["details"].get("distro", "N/A"),
    )
    for k, v in health["details"].items():
        if k.endswith("_error"):
            logger.warning("System health %s: %s", k, v)
    return True


def check_system_health():
    """Diagnostique l'état du système."""
    health = {
        "ffmpeg": False,
        "piper_module": False,
        "piper_bin": False,
        "espeak": False,
        "write_access": False,
        "details": {}
    }
    
    # 0. Environment Fingerprint
    import platform
    health["details"]["os"] = platform.system() + " " + platform.release()
    health["details"]["path"] = os.environ.get("PATH", "")
    try:
        if os.path.exists("/etc/os-release"):
            with open("/etc/os-release") as f:
                health["details"]["distro"] = f.read().splitlines()[0] # First line usually NAME="..."
    except: 
        health["details"]["distro"] = "Unknown"

    # 1. Check FFmpeg
    try:
        subprocess.run(["ffmpeg", "-version"], capture_output=True, check=True)
        health["ffmpeg"] = True
    except Exception as e:
        health["details"]["ffmpeg_error"] = str(e)
        
    # 2. Check Piper Module
    try:
        import piper
        health["piper_module"] = True
    except ImportError as e:
        health["details"]["piper_module_error"] = str(e)
        
    # 3. Check Piper Binary
    try:
        subprocess.run(["piper", "--help"], capture_output=True, timeout=2)
        health["piper_bin"] = True
    except Exception as e:
         health["details"]["piper_bin_error"] = str(e)

    # 4. Check Espeak
    try:
        subprocess.run(["espeak-ng", "--version"], capture_output=True, check=True)
        health["espeak"] = True
    except Exception as e:
        health["details"]["espeak_error"] = str(e)
        
    # 5. Write Access
    try:
        test_file = "test_write.txt"
        with open(test_file, "w") as f:
            f.write("test")
        os.remove(test_file)
        health["write_access"] = True
    except Exception as e:
        health["details"]["write_error"] = str(e)
        
    return health


def render_file_upload():
    """Affiche l'interface d'upload de fichiers."""
    st.markdown("### 📁 Upload de fichiers audio")
    st.markdown("Uploadez vos fichiers audio pour créer un pack simple.")
    
    # Audio files upload
    audio_files = st.file_uploader(
        "Glissez vos fichiers audio ici",
        type=['mp3', 'ogg', 'opus', 'wav', 'm4a', 'flac'],
        accept_multiple_files=True,
        key='audio_files',
        help="Formats supportés: MP3, OGG, OPUS, WAV, M4A, FLAC"
    )
    
    if audio_files:
        st.success(f"✅ {len(audio_files)} fichier(s) audio chargé(s)")
    else:
        org_reset("files")

    # Images en lot, associées par nom de fichier
    st.markdown("---")
    st.markdown("#### 🖼️ Images en lot (facultatif)")
    st.caption(
        "Une image qui porte le nom d'un fichier audio lui est associée : `mon_histoire.png` "
        "(ou `mon_histoire.item.png`) pour `mon_histoire.mp3`. Vous pouvez aussi choisir "
        "l'image de chaque élément, et celle de l'accueil du pack, dans l'atelier ci-dessous."
    )
    image_files = st.file_uploader(
        "Images",
        type=['png', 'jpg', 'jpeg', 'bmp', 'gif', 'webp'],
        accept_multiple_files=True,
        key='image_files'
    )

    # Pack settings
    st.markdown("---")
    render_pack_settings(key_prefix="files")

    if not audio_files:
        return

    # ─── ORGANISEUR ──────────────────────────────────────────────────────────
    st.markdown("---")
    st.markdown("#### 🗂 Organisation du pack")
    org_init(
        "files",
        [
            OrgItem(id=f.name, title=clean_name(os.path.splitext(f.name)[0]), payload=f.name)
            for f in audio_files
        ],
        signature=";".join(f"{f.name}:{f.size}" for f in audio_files),
    )
    _attach_named_images(get_org_state("files"), audio_files, image_files)
    state = render_workspace("files", pack_title=st.session_state.pack_title)

    # Generate button
    st.markdown("---")
    n_kept = len(state.kept)
    if st.button(f"🚀 Générer le pack ({n_kept} histoires)", type="primary",
                 use_container_width=True, key='gen_files', disabled=(n_kept == 0)):
        generate_pack_from_files(audio_files, image_files, state)


def _attach_named_images(state, audio_files, image_files) -> None:
    """Associe les images envoyées en lot aux histoires de même nom de fichier.

    Une image déjà choisie dans l'atelier n'est pas remplacée.
    """
    if state is None or not image_files:
        return
    from ui.workspace import media_dir
    import hashlib
    by_base = {}
    for img in image_files:
        base = os.path.splitext(img.name)[0]
        if base.endswith('.item'):
            base = base[:-len('.item')]
        data = img.getvalue()
        path = os.path.join(media_dir(), f"named_{hashlib.sha1(data).hexdigest()[:16]}{os.path.splitext(img.name)[1].lower()}")
        if not os.path.exists(path):
            with open(path, 'wb') as f:
                f.write(data)
        by_base[base] = path
    for item in state.items:
        base = os.path.splitext(str(item.payload))[0]
        if base in by_base and not item.meta.get('image_path'):
            item.meta['image_path'] = by_base[base]


def render_zip_upload():
    """Affiche l'interface d'upload de ZIP."""
    st.markdown("### 📦 Import d'un fichier ZIP")
    st.markdown("Importez un dossier zippé contenant votre arborescence de fichiers.")
    
    st.info("""
    **Structure attendue du ZIP:**
    ```
    📂 Mon Pack/
    ├── 📂 Menu 1/
    │   ├── 🎵 histoire1.mp3
    │   └── 🎵 histoire2.mp3
    └── 📂 Menu 2/
        └── 🎵 histoire3.mp3
    ```
    """)
    
    uploaded_zip = st.file_uploader(
        "Glissez votre fichier ZIP",
        type=['zip'],
        key='zip_file'
    )
    
    if not uploaded_zip:
        org_reset("zip")
        return

    st.success(f"✅ ZIP chargé: {uploaded_zip.name}")

    # Show ZIP info
    session = get_session_manager()
    temp_zip = os.path.join(session.session.temp_dir, uploaded_zip.name)

    with open(temp_zip, 'wb') as f:
        f.write(uploaded_zip.getbuffer())

    info = get_zip_info(temp_zip)
    if info:
        col1, col2 = st.columns(2)
        with col1:
            st.metric("Fichiers", info['file_count'])
        with col2:
            size_mb = info['total_size'] / (1024 * 1024)
            st.metric("Taille", f"{size_mb:.1f} MB")

    # ── Extraction + organiseur pré-rempli avec l'arborescence du ZIP ────────
    signature = f"{uploaded_zip.name}:{uploaded_zip.size}"
    tree = _extract_zip_tree(temp_zip, signature)
    if tree is None:
        st.error("❌ Erreur lors de l'extraction du ZIP")
        return

    adopt_pack_info("zip:" + signature,
                    clean_name(os.path.splitext(uploaded_zip.name)[0]) or tree.display_name)

    items, folders, flattened = _tree_to_org(tree)
    org_init("zip", items, folders, signature=signature)

    # Pack settings
    st.markdown("---")
    render_pack_settings(key_prefix="zip")

    st.markdown("---")
    st.markdown("#### 🗂 Organisation du pack")
    if flattened:
        st.caption(
            f"⚠️ {flattened} dossier(s) au-delà du 2e niveau ont été remontés : "
            "un pack se limite ici à chapitres et sous-chapitres."
        )
    state = render_workspace("zip", pack_title=st.session_state.pack_title)

    # Generate button
    st.markdown("---")
    n_kept = len(state.kept)
    if st.button(f"🚀 Générer le pack ({n_kept} histoires)", type="primary",
                 use_container_width=True, key='gen_zip', disabled=(n_kept == 0)):
        generate_pack_from_zip(tree, state)


@st.cache_data(show_spinner="Extraction du ZIP…")
def _extract_zip_tree_cached(zip_path: str, extract_dir: str, signature: str):
    """Extrait le ZIP et en parse l'arborescence (mise en cache par signature)."""
    if not extract_zip(zip_path, extract_dir):
        return None
    contents = os.listdir(extract_dir)
    if len(contents) == 1 and os.path.isdir(os.path.join(extract_dir, contents[0])):
        root_dir = os.path.join(extract_dir, contents[0])
    else:
        root_dir = extract_dir
    return parse_folder_to_tree(root_dir)


def _extract_zip_tree(temp_zip: str, signature: str):
    session = get_session_manager()
    extract_dir = os.path.join(session.session.input_dir, "extracted")
    return _extract_zip_tree_cached(temp_zip, extract_dir, signature)


def _tree_to_org(tree: TreeNode):
    """
    Convertit un arbre de dossiers en éléments d'organiseur (2 niveaux max).

    Le `TreeNode` d'origine est conservé en `payload` : les fichiers associés
    (`0-item.mp3`, `.item.png`…) survivent donc à la réorganisation.
    """
    items, folders = [], []
    flattened = 0

    def add_stories(node: TreeNode, folder_id):
        for child in node.children:
            if not child.is_folder:
                items.append(OrgItem(
                    id=child.path,
                    title=clean_name(os.path.splitext(child.name)[0]),
                    folder=folder_id,
                    payload=child,
                ))

    add_stories(tree, ROOT)

    for top in [c for c in tree.children if c.is_folder]:
        top_folder = OrgFolder(id=top.path, name=clean_name(top.name))
        folders.append(top_folder)
        add_stories(top, top_folder.id)

        for sub in [c for c in top.children if c.is_folder]:
            sub_folder = OrgFolder(id=sub.path, name=clean_name(sub.name), parent=top_folder.id)
            folders.append(sub_folder)
            add_stories(sub, sub_folder.id)

            # Au-delà du 2e niveau : les histoires remontent dans le sous-chapitre
            deeper = [c for c in sub.children if c.is_folder]
            while deeper:
                flattened += len(deeper)
                nxt = []
                for node in deeper:
                    add_stories(node, sub_folder.id)
                    nxt.extend(c for c in node.children if c.is_folder)
                deeper = nxt

    return items, folders, flattened


def render_rss_input():
    """Affiche l'interface d'import RSS avec moteur de recherche unifié."""
    st.markdown("### 📡 Import de Podcast")
    st.markdown("Recherchez un podcast ou collez directement l'URL d'un flux RSS.")
    
    # Initialize session state for search (guard — init_session_state handles the rest)
    if 'rss_search_results' not in st.session_state:
        st.session_state.rss_search_results = None

    # ─── SEARCH BAR ──────────────────────────────────────────────────────────
    with st.form("search_form"):
        col_search, col_btn = st.columns([4, 1])
        
        with col_search:
            search_query = st.text_input(
                "Recherche / RSS",
                placeholder="Ex: France Inter, Les Odyssées, ou https://...",
                key='rss_input',
                label_visibility="collapsed"
            )
        
        with col_btn:
            search_submitted = st.form_submit_button("🔎 Rechercher", use_container_width=True)
    
    # Handle Input (Search vs URL)
    if search_submitted and search_query:
        from urllib.parse import urlparse
        parsed = urlparse(search_query)
        if parsed.scheme in ('http', 'https') and parsed.netloc:
            with st.spinner("Chargement du flux RSS..."):
                feed = parse_rss_feed(search_query)
                if feed:
                    st.session_state.rss_feed = feed
                    st.session_state.rss_search_results = None
                    st.success(f"✅ {len(feed.episodes)} épisodes trouvés")
                    st.rerun()
                else:
                    st.error("❌ Impossible de charger le flux RSS")
        else:
            from modules.podcast_search import unified_search
            with st.spinner(f"Recherche de '{search_query}'..."):
                results = unified_search(search_query)
            if results:
                st.session_state.rss_search_results = results
            else:
                st.session_state.rss_search_results = []
                st.warning("Aucun podcast trouvé. Essayez une autre recherche ou une URL directe.")

    # Display Search Results (Persisted)
    if st.session_state.rss_search_results:
        st.markdown(f"**{len(st.session_state.rss_search_results)} résultats trouvés :**")
        cols = st.columns(3)
        for idx, res in enumerate(st.session_state.rss_search_results):
            with cols[idx % 3]:
                with st.container(border=True):
                    if res.image_url:
                        st.image(res.image_url, use_container_width=True)
                    st.markdown(f"**{res.title}**")
                    st.caption(res.author)
                    if st.button("Choisir", key=f"sel_{idx}", use_container_width=True):
                        with st.spinner("Chargement..."):
                            feed = parse_rss_feed(
                                res.feed_url,
                                existing_title=res.title,
                                existing_image_url=res.image_url
                            )
                            if feed:
                                st.session_state.rss_feed = feed
                                st.session_state.rss_search_results = None
                                st.rerun()
                            else:
                                st.error(f"Erreur lors du chargement : {res.feed_url}")
        st.markdown("---")

    # ─── FEED DISPLAY (Step 1 : episode selection) ────────────────────────────
    if st.session_state.get('rss_feed'):
        feed = st.session_state.rss_feed
        
        col_title, col_reset = st.columns([4, 1])
        with col_title:
            st.markdown(f"### 🎙️ {feed.title}")
        with col_reset:
            if st.button("↩ Changer", use_container_width=True):
                st.session_state.rss_feed = None
                org_reset("rss")
                st.rerun()

        if feed.description:
            st.caption(feed.description[:200] + "..." if len(feed.description) > 200 else feed.description)

        # ─── ORGANISEUR (sélection + chapitres en un seul écran) ──────────────
        org_init("rss", _rss_org_items(feed), signature=_rss_signature(feed))

        st.session_state.rss_prefix_ep_num = st.toggle(
            "Annoncer « Épisode X »",
            help="Ajoute « Épisode X - » devant le titre, pour la voix et l'image",
            value=st.session_state.get("rss_prefix_ep_num", True),
            key="rss_prefix_toggle",
        )

        state = render_workspace(
            "rss",
            pack_title=st.session_state.get('pack_title') or feed.title,
            autosplit=[("📅 Par saison", "season", "Saison"),
                       ("🗓 Par année", "year", "")],
            item_noun="épisode",
            default_image_url=feed.image_url,
        )

        # Pack settings
        st.markdown("---")
        adopt_pack_info("rss:" + _rss_signature(feed), feed.title, feed.description)
        render_pack_settings(key_prefix="rss")

        st.markdown("---")
        n_kept = len(state.kept)
        n_chap = len(state.folders)
        label = (f"🚀 Générer le pack ({n_kept} épisodes, {n_chap} chapitres)"
                 if n_chap else f"🚀 Générer le pack ({n_kept} épisodes, sans chapitre)")
        if st.button(label, type="primary", use_container_width=True,
                     key='gen_rss', disabled=(n_kept == 0)):
            generate_pack_from_rss(feed, state)


def _rss_signature(feed: RssFeed) -> str:
    """Identifie un flux : ré-initialise l'organiseur seulement si le flux change."""
    return f"{feed.link or feed.title}:{len(feed.episodes)}"


def _rss_org_items(feed: RssFeed) -> list:
    """Convertit les épisodes d'un flux en éléments d'organiseur (ordre chronologique)."""
    import re

    items = []
    seen = set()
    for ep in reversed(feed.episodes):  # le flux est généralement du plus récent au plus ancien
        raw_id = ep.guid or ep.url or ep.title
        item_id = raw_id
        n = 1
        while item_id in seen:  # garantit l'unicité, indispensable aux clés de widget
            n += 1
            item_id = f"{raw_id}#{n}"
        seen.add(item_id)

        year = None
        match = re.search(r"\b(?:19|20)\d{2}\b", ep.published or "")
        if match:
            year = match.group(0)

        items.append(OrgItem(
            id=item_id,
            title=ep.title,
            duration=ep.duration or None,
            payload=ep,
            meta={"season": ep.season, "year": year, "number": ep.episode_number,
                  "image_url": ep.image_url},
        ))
    return items


def render_pack_settings(key_prefix: str = "files"):
    """Affiche les paramètres du pack.
    
    Args:
        key_prefix: Préfixe unique pour les clés Streamlit (évite les doublons entre onglets)
    """
    st.markdown("#### 📝 Informations du pack")
    
    col1, col2 = st.columns(2)
    
    title_key = f'{key_prefix}_title_input'
    desc_key = f'{key_prefix}_desc_input'

    def _field(col, label, widget_key, state_key):
        # Les trois onglets ont chacun leur champ, tous liés au même état. Un champ
        # que l'utilisateur n'a pas touché depuis son dernier affichage suit l'état
        # (changement de source, saisie faite dans un autre onglet) ; un champ
        # modifié par l'utilisateur impose sa valeur.
        seen_key = f'{widget_key}_seen'
        current = st.session_state[state_key]
        if widget_key in st.session_state and st.session_state[widget_key] == st.session_state.get(seen_key):
            st.session_state[widget_key] = current
        with col:
            value = st.text_input(label, value=current, key=widget_key)
        st.session_state[seen_key] = value
        if value != current:
            st.session_state[state_key] = value

    _field(col1, "Titre du pack", title_key, 'pack_title')
    _field(col2, "Description (optionnel)", desc_key, 'pack_description')



def generate_pack_from_files(audio_files, image_files, state: OrgState):
    """Génère un pack à partir des fichiers uploadés et de l'organisation choisie."""
    session = get_session_manager()

    with st.spinner("Préparation des fichiers..."):
        # Save uploaded files
        input_folder = os.path.join(session.session.input_dir, "stories")
        ensure_dir(input_folder)

        audio_paths = {}
        for audio in audio_files:
            path = os.path.join(input_folder, audio.name)
            with open(path, 'wb') as f:
                f.write(audio.getbuffer())
            audio_paths[audio.name] = path


    # ── Arbre construit depuis l'organiseur ──────────────────────────────────
    root = TreeNode(
        name=st.session_state.pack_title,
        path=input_folder,
        is_folder=True,
    )

    def make_story_node(item):
        path = audio_paths.get(item.payload)
        if not path:
            return None
        return TreeNode(
            name=clean_name(item.title),
            path=path,
            is_folder=False,
            audio_file=path,
        )

    def make_folder_node(folder, _hint_items):
        return TreeNode(name=folder.name,
                        path=os.path.join(input_folder, clean_name(folder.name)),
                        is_folder=True)

    root.children.extend(build_children(state, make_story_node, make_folder_node, root=root))

    if not root.children:
        st.error("❌ Aucune histoire à inclure dans le pack")
        return


    # Build options
    options = BuildOptions(
        title=st.session_state.pack_title,
        description=st.session_state.get('pack_description', ''),
        normalize_audio=st.session_state.get('normalize_audio', True),
        add_delay=st.session_state.get('add_delay', False),
        night_mode=st.session_state.get('night_mode', False),
        tts_model=st.session_state.get('tts_model', 'fr_FR-siwis-medium')
    )
    
    # Progress bar
    progress_bar = st.progress(0, text="Démarrage...")
    
    def update_progress(progress: float, message: str):
        progress_bar.progress(progress, text=message)
    
    options.progress_callback = update_progress
    
    # Build pack
    get_session_manager().clear_output()  # pas de reste du pack précédent
    builder = PackBuilder(options)
    
    if builder.build_from_tree(root):
        progress_bar.progress(1.0, text="Terminé!")
        
        zip_path = builder.get_output_zip_path()
        st.session_state.generation_complete = True
        st.session_state.build_warnings = builder.warnings
        st.session_state.output_zip_path = zip_path
        
        # Store ZIP data for persistence across tabs
        with open(zip_path, 'rb') as f:
            st.session_state.output_zip_data = f.read()
        forget_lunii_conversion()
        st.session_state.output_pack_filename = os.path.basename(zip_path)
        
        # Track pack generation event
        track_event('pack_generated', {
            'source': 'files',
            'title': st.session_state.pack_title
        })
        
        # Rerun to show updated layout with preview/download sections
        st.rerun()
    
    else:
        st.error("❌ Erreur lors de la génération du pack")


def _folder_special(folder_path: str, names: tuple):
    """Retourne le premier fichier spécial (0-item.mp3/png…) présent dans un dossier."""
    for name in names:
        candidate = os.path.join(folder_path, name)
        if os.path.exists(candidate):
            return candidate
    return None


def generate_pack_from_zip(tree: TreeNode, state: OrgState):
    """Génère un pack à partir d'un ZIP extrait et de l'organisation choisie."""
    def make_story_node(item):
        """Réutilise le TreeNode d'origine (fichiers associés compris), renommé."""
        node = item.payload
        node.name = clean_name(item.title)
        node.children = []
        return node

    def make_folder_node(folder, _hint_items):
        source = folder.id if os.path.isdir(folder.id) else tree.path
        return TreeNode(name=folder.name, path=source, is_folder=True,
                        item_audio=_folder_special(source, ('0-item.mp3', '0-item.wav')),
                        item_image=_folder_special(source, ('0-item.png', '0-item.jpg')))

    root = TreeNode(name=st.session_state.pack_title, path=tree.path, is_folder=True,
                    item_audio=tree.item_audio, item_image=tree.item_image)
    root.children.extend(build_children(state, make_story_node, make_folder_node, root=root))

    if not root.children:
        st.error("❌ Aucune histoire à inclure dans le pack")
        return

    tree = root

    # Build options
    options = BuildOptions(
        title=st.session_state.pack_title,
        description=st.session_state.get('pack_description', ''),
        normalize_audio=st.session_state.get('normalize_audio', True),
        add_delay=st.session_state.get('add_delay', False),
        night_mode=st.session_state.get('night_mode', False),
        tts_model=st.session_state.get('tts_model', 'fr_FR-siwis-medium')
    )
    
    # Progress bar
    progress_bar = st.progress(0, text="Démarrage...")
    
    def update_progress(progress: float, message: str):
        progress_bar.progress(progress, text=message)
    
    options.progress_callback = update_progress
    
    # Build pack
    get_session_manager().clear_output()  # pas de reste du pack précédent
    builder = PackBuilder(options)
    
    if builder.build_from_tree(tree):
        progress_bar.progress(1.0, text="Terminé!")
        
        zip_path = builder.get_output_zip_path()
        st.session_state.generation_complete = True
        st.session_state.build_warnings = builder.warnings
        st.session_state.output_zip_path = zip_path
        
        # Store ZIP data for persistence across tabs
        with open(zip_path, 'rb') as f:
            st.session_state.output_zip_data = f.read()
        forget_lunii_conversion()
        st.session_state.output_pack_filename = os.path.basename(zip_path)
        
        # Track pack generation event
        track_event('pack_generated', {
            'source': 'zip',
            'title': st.session_state.pack_title
        })
        
        # Rerun to show updated layout with preview/download sections
        st.rerun()
    else:
        st.error("❌ Erreur lors de la génération du pack")


def generate_pack_from_rss(feed: RssFeed, state: OrgState):
    """Génère un pack à partir d'un flux RSS et de l'organisation choisie.

    Args:
        feed: Le flux RSS parsé
        state: L'état de l'organiseur (épisodes conservés, chapitres, ordre).
    """
    from modules.rss_handler import (
        download_episode_audio, download_episode_image,
        download_feed_image
    )

    kept = state.kept
    if not kept:
        st.error("❌ Aucun épisode sélectionné")
        return

    session = get_session_manager()
    input_folder = os.path.join(session.session.input_dir, "podcast")
    ensure_dir(input_folder)

    eps_to_download = [item.payload for item in kept]

    # Progress tracking
    total_steps = len(eps_to_download) + 5
    current_step = 0
    progress_bar = st.progress(0, text="Préparation...")
    
    def update_progress(step: int, message: str):
        nonlocal current_step
        current_step = step
        progress_bar.progress(min(current_step / total_steps, 0.99), text=message)
    
    # Download feed image
    update_progress(1, "Téléchargement de l'image du podcast...")
    feed_image_path = download_feed_image(feed, input_folder)
    
    # Download all episode audio + images
    st.info(f"📥 Téléchargement de {len(eps_to_download)} épisode(s)...")
    
    for i, ep in enumerate(eps_to_download):
        update_progress(i + 2, f"Téléchargement: {ep.title[:40]}...")
        if not download_episode_audio(ep, input_folder):
            st.warning(f"⚠️ Impossible de télécharger: {ep.title}")
        else:
            download_episode_image(ep, input_folder)
    
    update_progress(len(eps_to_download) + 2, "Construction de la structure...")
    
    # ── Build tree ────────────────────────────────────────────────────────────
    pack_title = st.session_state.pack_title or feed.title
    root = TreeNode(
        name=pack_title,
        path=input_folder,
        is_folder=True,
        item_image=feed_image_path
    )

    def make_story_node(item):
        """Nœud histoire pour un épisode téléchargé, ou None s'il a échoué."""
        ep = item.payload
        if not ep.audio_path:
            return None

        # Le titre vient de l'organiseur : il peut avoir été renommé par l'utilisateur
        name = clean_name(item.title)
        if st.session_state.get("rss_prefix_ep_num", True) and ep.episode_number:
            name = f"Épisode {ep.episode_number} - {name}"

        return TreeNode(
            name=name,
            path=ep.audio_path,
            is_folder=False,
            audio_file=ep.audio_path,
            item_image=ep.image_path or feed_image_path   # repli : pochette du podcast
        )

    def make_folder_node(folder, hint_items):
        """Nœud chapitre : illustré par la pochette du podcast, sinon par la 1re image d'épisode."""
        image = feed_image_path or next(
            (i.payload.image_path for i in hint_items if getattr(i.payload, 'image_path', None)),
            None,
        )
        path = os.path.join(input_folder, clean_name(folder.name))
        ensure_dir(path)
        return TreeNode(name=folder.name, path=path, is_folder=True, item_image=image)

    root.children.extend(build_children(state, make_story_node, make_folder_node, root=root))

    if not root.children:
        st.error("❌ Aucun épisode n'a pu être téléchargé")
        return
    
    # ── Build options ─────────────────────────────────────────────────────────
    options = BuildOptions(
        title=pack_title,
        description=st.session_state.get("pack_description", ""),
        normalize_audio=st.session_state.get('normalize_audio', True),
        add_delay=st.session_state.get('add_delay', False),
        night_mode=st.session_state.get('night_mode', False),
        tts_model=st.session_state.get('tts_model', 'fr_FR-siwis-medium')
    )
    
    def build_progress(progress: float, message: str):
        update_progress(
            len(eps_to_download) + 3 + int(progress * 2),
            message
        )
    
    options.progress_callback = build_progress
    
    # ── Generate pack ─────────────────────────────────────────────────────────
    update_progress(len(eps_to_download) + 3, "Génération du pack...")
    get_session_manager().clear_output()  # pas de reste du pack précédent
    builder = PackBuilder(options)
    
    if builder.build_from_tree(root):
        progress_bar.progress(1.0, text="Terminé!")
        
        zip_path = builder.get_output_zip_path()
        st.session_state.generation_complete = True
        st.session_state.build_warnings = builder.warnings
        st.session_state.output_zip_path = zip_path
        
        with open(zip_path, 'rb') as f:
            st.session_state.output_zip_data = f.read()
        forget_lunii_conversion()
        st.session_state.output_pack_filename = f"{clean_name(feed.title)}_pack.zip"
        
        # Track pack generation event
        track_event('pack_generated', {
            'source': 'rss',
            'title': feed.title,
            'episodes': len(eps_to_download),
            'chaptered': bool(state.folders)
        })

        st.rerun()
    else:
        st.error("❌ Erreur lors de la génération du pack")


def render_simulator_tab():
    """Affiche l'onglet simulateur et éditeur."""
    if not st.session_state.get('generation_complete'):
        st.info("📦 Générez d'abord un pack pour pouvoir le tester ici.")
        return
    
    session = get_session_manager()
    
    # Sub-tabs for simulator and editor
    tab_sim, tab_edit = st.tabs(["🎮 Simulateur", "✏️ Modifier"])
    
    with tab_sim:
        # Import and render simulator
        from ui.simulator import render_simulator_tab as render_sim
        render_sim(session.session.output_dir)
    
    with tab_edit:
        # Import and render editor
        from ui.editor import render_pack_editor
        from modules.story_generator import load_story_pack
        
        story_json_path = os.path.join(session.session.output_dir, "story.json")
        pack = load_story_pack(story_json_path)
        
        if pack:
            render_pack_editor(pack, story_json_path)
        else:
            st.error("❌ Impossible de charger le pack pour l'édition")


def render_lunii_conversion():
    """Convertit le pack de la session au format Lunii et propose le téléchargement.

    Le gestionnaire d'appareil vit désormais dans la vue « Ma Lunii » ; ici on ne
    fait que convertir + télécharger, avec un renvoi vers « Ma Lunii » pour installer.
    """

    st.markdown(
        "La conversion prépare le pack au format de la Lunii. Ensuite, vous pouvez "
        "l'installer directement sur l'appareil ou le télécharger pour le garder."
    )

    if st.session_state.get('lunii_conversion_complete') and st.session_state.get('lunii_zip_data'):
        # Already converted — show results
        st.success(f"✅ Pack Lunii prêt: **{st.session_state.lunii_zip_filename}**")
        
        serve_download_link(
            "📥 Télécharger le Pack Lunii",
            st.session_state.lunii_zip_filename,
            st.session_state.lunii_zip_data,
        )
        st.caption(
            "« Installer sur ma Lunii » ouvre l'onglet « Ma Lunii » : connectez l'appareil, "
            "puis cliquez sur « Installer le pack préparé »."
        )

        col_go, col_re = st.columns(2)
        with col_go:
            if st.button("🎧 Installer sur ma Lunii", type="primary",
                         use_container_width=True, key="goto_lunii"):
                # Hand the freshly converted pack to the "Ma Lunii" view for install.
                st.session_state.lunii_pending_install = True
                st.session_state.view = "lunii"
                st.rerun()
        with col_re:
            if st.button("🔄 Reconvertir", use_container_width=True, key="reconvert_lunii"):
                st.session_state.lunii_conversion_complete = False
                st.session_state.lunii_zip_data = None
                st.session_state.lunii_zip_filename = None
                st.rerun()

    elif st.button("🎧 Convertir pour Lunii", type="primary", use_container_width=True, key="convert_lunii"):
        _run_lunii_conversion()


def _with_current_pack_info(zip_data: bytes) -> bytes:
    """Reporte le titre et la description actuels dans le story.json du ZIP.

    Le titre peut avoir été modifié après la génération : c'est celui du ZIP
    qui devient le nom du pack sur la Lunii.
    """
    import io
    import json
    import zipfile
    try:
        src = zipfile.ZipFile(io.BytesIO(zip_data))
        story = json.loads(src.read('story.json'))
        title = (st.session_state.get('pack_title') or '').strip()
        if title:
            story['title'] = title
        story['description'] = st.session_state.get('pack_description', '')
        out = io.BytesIO()
        with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as dst:
            for info in src.infolist():
                data = json.dumps(story, ensure_ascii=False, indent=2).encode('utf-8') \
                    if info.filename == 'story.json' else src.read(info.filename)
                dst.writestr(info, data)
        return out.getvalue()
    except Exception as e:
        logger.warning(f"Titre non reporté dans le ZIP : {e}")
        return zip_data


def _run_lunii_conversion():
    """Execute the Lunii conversion with progress tracking."""
    import tempfile
    
    progress_bar = st.progress(0, text="Démarrage de la conversion...")
    status_text = st.empty()
    
    def update_progress(progress: float, message: str):
        progress_bar.progress(min(progress, 1.0), text=message)
        status_text.caption(message)
    
    try:
        # Write current pack ZIP to temp file
        with tempfile.NamedTemporaryFile(suffix='.zip', delete=False) as tmp:
            tmp.write(_with_current_pack_info(st.session_state.output_zip_data))
            tmp_path = tmp.name
        
        # Run conversion
        converter = LuniiPackConverter(zip_path=tmp_path, version="V2")
        
        result_path = converter.convert(progress_callback=update_progress)
        
        if result_path:
            # Read result
            with open(result_path, 'rb') as f:
                lunii_data = f.read()
            
            # Store in session
            base_name = os.path.splitext(st.session_state.output_pack_filename or "pack")[0]
            st.session_state.lunii_zip_data = lunii_data
            st.session_state.lunii_zip_filename = f"{base_name}_lunii.zip"
            st.session_state.lunii_conversion_complete = True
            
            # Cleanup temp files
            try:
                os.unlink(tmp_path)
                if result_path != tmp_path:
                    os.unlink(result_path)
            except Exception:
                pass
            
            st.rerun()
        else:
            st.error(f"❌ La conversion a échoué : {converter.last_error or 'erreur inconnue'}")
            
    except Exception as e:
        st.error(f"❌ Erreur: {e}")
        logger.error(f"Lunii conversion error: {e}", exc_info=True)


def _render_lunii_manager(autoinstall=None):
    """Render the embedded Lunii device manager.

    `autoinstall` (optional dict {"path": <served zip url>, "title": str}) is
    injected as window.LUNII_AUTOINSTALL; the component then offers a one-click
    install that fetches that URL — no large payload embedded in the page.
    """
    import json
    import streamlit.components.v1 as components

    # Read the JS file
    js_path = os.path.join(os.path.dirname(__file__), "static", "lunii_manager.js")
    try:
        with open(js_path, 'r', encoding='utf-8') as f:
            js_code = f.read()
    except FileNotFoundError:
        st.error("Fichier lunii_manager.js introuvable")
        return

    # Inject the prepared-pack info (escape </ so a title can't break out of <script>).
    autoinstall_js = json.dumps(autoinstall or None).replace("</", "<\\/")
    
    html = f"""
    <!DOCTYPE html>
    <html>
    <head>
    <style>
      * {{ margin: 0; padding: 0; box-sizing: border-box; }}
      body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; background: transparent; color: #e0e0e0; }}
      
      /* Connect screen */
      .lm-connect, .lm-unsupported {{ text-align: center; padding: 40px 20px; }}
      .lm-connect .lm-icon, .lm-unsupported .lm-icon {{ font-size: 48px; margin-bottom: 12px; }}
      .lm-connect h3, .lm-unsupported h3 {{ font-size: 18px; margin-bottom: 8px; color: #fff; }}
      .lm-connect p, .lm-unsupported p {{ color: #999; font-size: 14px; margin-bottom: 20px; }}
      
      /* Buttons */
      .lm-btn {{ border: none; border-radius: 8px; padding: 10px 20px; font-size: 14px; cursor: pointer; transition: all 0.2s; }}
      .lm-btn-primary {{ background: linear-gradient(135deg, #667eea, #764ba2); color: #fff; }}
      .lm-btn-primary:hover {{ transform: translateY(-1px); box-shadow: 0 4px 12px rgba(102,126,234,0.4); }}
      .lm-btn-sm {{ background: rgba(255,255,255,0.1); color: #ccc; padding: 6px 12px; font-size: 13px; }}
      .lm-btn-sm:hover {{ background: rgba(255,255,255,0.2); }}
      .lm-btn-install {{ display: inline-flex; align-items: center; gap: 8px; }}
      
      /* Header */
      .lm-header {{ display: flex; align-items: center; justify-content: space-between; padding: 8px 0; margin-bottom: 8px; border-bottom: 1px solid rgba(255,255,255,0.1); }}
      .lm-device-info {{ display: flex; align-items: center; gap: 12px; font-size: 13px; color: #999; }}
      .lm-badge {{ padding: 3px 10px; border-radius: 12px; font-size: 11px; font-weight: bold; text-transform: uppercase; }}
      .lm-badge-v2 {{ background: #2d5a27; color: #7ed47e; }}
      .lm-badge-v3 {{ background: #1a3a5c; color: #5da8e8; }}
      
      /* Install bar */
      .lm-install-bar {{ display: flex; align-items: center; gap: 16px; padding: 10px 0; margin-bottom: 8px; }}
      .lm-install-hint {{ font-size: 13px; color: #888; }}
      .lm-installing {{ display: flex; align-items: center; gap: 12px; padding: 12px 0; color: #aaa; font-size: 14px; }}
      
      /* Spinner */
      .lm-spinner {{ width: 20px; height: 20px; border: 2px solid rgba(255,255,255,0.2); border-top-color: #667eea; border-radius: 50%; animation: lm-spin 0.8s linear infinite; }}
      @keyframes lm-spin {{ to {{ transform: rotate(360deg); }} }}
      
      /* Pack list */
      .lm-pack-list {{ max-height: 440px; overflow-y: auto; outline: none; border-radius: 8px; padding: 2px; }}
      .lm-pack-list:focus {{ box-shadow: 0 0 0 1px rgba(102,126,234,0.5); }}
      .lm-toolbar {{ display: flex; flex-wrap: wrap; align-items: center; gap: 6px; margin-bottom: 8px; }}
      .lm-toolbar .lm-btn:disabled {{ opacity: 0.35; cursor: default; }}
      .lm-spacer {{ flex: 1; }}
      .lm-btn-danger {{ color: #e85d5d; }}
      .lm-hint {{ font-size: 11px; color: #777; margin-top: 8px; }}
      .lm-pack {{ cursor: pointer; user-select: none; }}
      .lm-pack.lm-selected {{ background: rgba(102,126,234,0.16); border-color: rgba(102,126,234,0.6); }}
      .lm-pack.lm-cursor {{ box-shadow: inset 3px 0 0 #667eea; }}
      .lm-pack.lm-removed {{ opacity: 0.5; }}
      .lm-pack.lm-removed .lm-pack-title {{ text-decoration: line-through; }}
      .lm-pack.lm-dragging {{ opacity: 0.4; }}
      .lm-pack.lm-drop-before {{ box-shadow: 0 -3px 0 #667eea; }}
      .lm-pack.lm-drop-after {{ box-shadow: 0 3px 0 #667eea; }}
      .lm-pack-num {{ flex: 0 0 26px; text-align: center; color: #888; font-size: 13px; }}
      .lm-tag {{ font-size: 11px; font-weight: 400; color: #e85d5d; margin-left: 8px; }}
      .lm-pack {{ display: flex; align-items: center; gap: 12px; padding: 12px; margin-bottom: 6px; background: rgba(255,255,255,0.04); border: 1px solid rgba(255,255,255,0.08); border-radius: 8px; transition: border-color 0.2s; position: relative; }}
      .lm-pack:hover {{ border-color: rgba(102,126,234,0.3); }}
      
      /* Arrows */
      .lm-pack-arrows {{ display: flex; flex-direction: column; gap: 2px; }}
      .lm-arrow {{ background: rgba(255,255,255,0.08); border: none; color: #888; padding: 3px 8px; border-radius: 4px; cursor: pointer; font-size: 12px; }}
      .lm-arrow:hover:not(:disabled) {{ background: rgba(102,126,234,0.3); color: #fff; }}
      .lm-arrow:disabled {{ opacity: 0.2; cursor: default; }}
      
      /* Pack info */
      .lm-pack-info {{ flex: 1; min-width: 0; }}
      .lm-pack-uuid {{ font-family: monospace; font-size: 11px; color: #667eea; background: rgba(102,126,234,0.12); padding: 2px 8px; border-radius: 4px; display: inline-block; margin-bottom: 4px; }}
      .lm-pack-title {{ font-weight: 600; font-size: 15px; color: #e8e8e8; }}
      .lm-pack-desc {{ font-size: 12px; color: #888; margin-top: 2px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }}
      
      /* Actions menu */
      .lm-pack-actions {{ position: relative; }}
      .lm-menu-btn {{ background: none; border: none; color: #888; font-size: 20px; cursor: pointer; padding: 4px 8px; border-radius: 4px; }}
      .lm-menu-btn:hover {{ background: rgba(255,255,255,0.1); color: #fff; }}
      .lm-menu {{ position: absolute; right: 0; top: 100%; background: #2a2a2e; border: 1px solid rgba(255,255,255,0.15); border-radius: 8px; padding: 4px; z-index: 100; min-width: 180px; box-shadow: 0 8px 24px rgba(0,0,0,0.4); }}
      .lm-menu button {{ display: block; width: 100%; text-align: left; background: none; border: none; color: #ddd; padding: 8px 12px; border-radius: 4px; font-size: 13px; cursor: pointer; }}
      .lm-menu button:hover {{ background: rgba(255,255,255,0.08); }}
      .lm-menu .lm-danger {{ color: #e85d5d; }}
      .lm-menu .lm-danger:hover {{ background: rgba(232,93,93,0.12); }}
      
      /* Notification */
      .lm-notification {{ position: fixed; top: 12px; left: 50%; transform: translateX(-50%); padding: 10px 24px; border-radius: 8px; font-size: 14px; z-index: 1000; animation: lm-fade-in 0.2s; }}
      .lm-success {{ background: #1a3d1a; color: #7ed47e; border: 1px solid #2d5a27; }}
      .lm-error {{ background: #3d1a1a; color: #e85d5d; border: 1px solid #5a2727; }}
      @keyframes lm-fade-in {{ from {{ opacity: 0; transform: translateX(-50%) translateY(-10px); }} to {{ opacity: 1; transform: translateX(-50%) translateY(0); }} }}
      
      .lm-empty {{ text-align: center; padding: 30px; color: #666; font-size: 14px; }}
    </style>
    </head>
    <body>
      <div id="lunii-manager"></div>
      <script>window.LUNII_AUTOINSTALL = {autoinstall_js};</script>
      <script>{js_code}</script>
    </body>
    </html>
    """

    components.html(html, height=600, scrolling=True)


def render_legal_notice():
    """Affiche les mentions légales."""
    st.markdown("""
    <div class="legal-notice">
        ⚖️ <strong>Mentions légales</strong><br>
        Cet outil est réservé à un usage strictement personnel et privé.<br>
        L'utilisateur est seul responsable du respect des droits d'auteur 
        des fichiers qu'il traite avec cette application.<br>
        Projet personnel et indépendant, non affilié à Lunii SAS.<br>
        Les fichiers envoyés sont stockés temporairement sur le serveur le temps de fabriquer le pack.
    </div>
    """, unsafe_allow_html=True)


def check_dependencies():
    """Vérifie les dépendances système."""
    issues = []
    
    if not is_ffmpeg_available():
        issues.append("⚠️ FFmpeg non détecté. La conversion audio peut ne pas fonctionner.")
    
    return issues


def render_top_nav(active: str):
    """Barre de navigation façon onglets (pilotable par code, contrairement à st.tabs)."""
    c1, c2, _ = st.columns([1, 1, 3])
    with c1:
        if st.button("🆕 Créer un pack", use_container_width=True,
                     type="primary" if active == "create" else "secondary",
                     key="nav_create"):
            st.session_state.view = "create"
            st.rerun()
    with c2:
        if st.button("🎧 Ma Lunii", use_container_width=True,
                     type="primary" if active == "lunii" else "secondary",
                     key="nav_lunii"):
            st.session_state.view = "lunii"
            st.rerun()
    st.markdown("")


def render_home_choice():
    """Écran d'accueil : choix entre créer un pack ou gérer sa Lunii."""
    st.markdown("### Que souhaitez-vous faire ?")
    c1, c2 = st.columns(2)
    with c1:
        with st.container(border=True):
            st.markdown("#### 🆕 Créer un pack")
            st.markdown(
                "Importez du contenu (podcast RSS, fichiers audio, ZIP), prévisualisez "
                "la navigation et générez un pack pour votre boîte à histoires."
            )
            if st.button("Commencer", type="primary", use_container_width=True, key="home_create"):
                st.session_state.view = "create"
                st.rerun()
    with c2:
        with st.container(border=True):
            st.markdown("#### 🎧 Ma Lunii")
            st.markdown(
                "Connectez votre Lunii pour installer un pack déjà téléchargé, "
                "réordonner ou supprimer vos packs — sans rien générer."
            )
            if st.button("Gérer ma Lunii", type="primary", use_container_width=True, key="home_lunii"):
                st.session_state.view = "lunii"
                st.rerun()


def render_create_flow():
    """Parcours de création d'un pack : import → aperçu → pack pour la Lunii (conversion, téléchargement, installation)."""
    pack_ready = st.session_state.get('generation_complete') and st.session_state.get('output_zip_data')

    # === SECTION 1: Import ===
    with st.expander("📥 1. Importer votre contenu", expanded=not pack_ready):
        render_input_tabs()

    if pack_ready:
        warnings = st.session_state.get('build_warnings') or []
        if warnings:
            st.warning("Le pack a été généré avec des manques :\n\n" + "\n".join(f"- {w}" for w in warnings[:10])
                       + (f"\n- … et {len(warnings) - 10} autre(s)" if len(warnings) > 10 else ""))
        # === SECTION 2: Aperçu & Vérification ===
        with st.expander("👁️ 2. Aperçu & Vérification", expanded=True):
            render_simulator_tab()

        # === SECTION 3: Pack pour la Lunii (conversion, téléchargement, installation) ===
        with st.expander("🎧 3. Mon pack pour la Lunii", expanded=True):
            render_lunii_conversion()

            with st.expander("Autre appareil : pack au format Studio", expanded=False):
                st.caption(
                    "Le format Studio sert pour les autres boîtes à histoires (Telmi, Conty…) "
                    "ou pour le logiciel STUdio. Pour une Lunii, utilisez le pack ci-dessus."
                )
                serve_download_link(
                    "📥 Télécharger le pack Studio",
                    st.session_state.output_pack_filename,
                    st.session_state.output_zip_data,
                )
    else:
        st.markdown("---")
        st.markdown("##### 👁️ 2. Aperçu & Vérification")
        st.info("💡 Générez d'abord un pack pour accéder à l'aperçu")

        st.markdown("##### 🎧 3. Mon pack pour la Lunii")
        st.info("💡 Générez d'abord un pack pour le convertir et l'installer")


def render_lunii_view():
    """Vue « Ma Lunii » : gestionnaire d'appareil autonome (sans génération préalable).

    Prépare éventuellement un pack à installer (issu de la création ou d'un import
    Studio/Lunii) et le passe au composant, qui le récupère par fetch d'URL.
    """
    st.markdown("### 🎧 Ma Lunii")
    st.markdown(
        "Connectez votre boîte à histoires Lunii pour installer un pack, "
        "réordonner ou supprimer vos histoires."
    )

    autoinstall = None

    # (a) Pack fraîchement converti dans le parcours de création → prêt à installer.
    if st.session_state.get('lunii_pending_install') and st.session_state.get('lunii_zip_data'):
        try:
            href = _write_download_file(st.session_state.lunii_zip_data)
            autoinstall = {"path": href, "title": st.session_state.get('lunii_zip_filename') or "pack"}
        except Exception as e:
            logger.error(f"[lunii view] failed to stage pending pack: {e}", exc_info=True)

    # (b) Import d'un pack (Studio → conversion auto, ou Lunii → tel quel).
    with st.expander("📦 Importer un pack (Studio ou Lunii)", expanded=not autoinstall):
        st.caption(
            "Déposez un .zip au format Studio (converti automatiquement) ou déjà au "
            "format Lunii. Il sera prêt à installer sur l'appareil ci-dessous."
        )
        uploaded = st.file_uploader("Fichier .zip", type=["zip"], key="lunii_import_upload")
        if uploaded is not None:
            file_sig = f"{uploaded.name}:{uploaded.size}"
            if st.session_state.get('lunii_import_sig') != file_sig:
                with st.spinner("Préparation du pack (conversion si nécessaire)…"):
                    lunii_bytes, lunii_name, err = _prepare_lunii_pack(uploaded.getvalue(), uploaded.name)
                if err:
                    st.session_state.lunii_import_result = None
                    st.session_state.lunii_import_error = err
                else:
                    st.session_state.lunii_import_result = {
                        "path": _write_download_file(lunii_bytes),
                        "title": lunii_name,
                    }
                    st.session_state.lunii_import_error = None
                st.session_state.lunii_import_sig = file_sig
            if st.session_state.get('lunii_import_error'):
                st.error(f"❌ {st.session_state.lunii_import_error}")
            elif st.session_state.get('lunii_import_result'):
                autoinstall = st.session_state.lunii_import_result
                st.success(f"✅ Prêt à installer : **{autoinstall['title']}**")

    if autoinstall:
        st.info(
            "🎧 Connectez votre Lunii ci-dessous, puis cliquez sur "
            "**« Installer le pack préparé »**."
        )

    _render_lunii_manager(autoinstall=autoinstall)


def main():
    """Point d'entrée principal de l'application."""
    # Initialisation
    init_session_state()
    log_system_health()

    # Tracking Umami (analytics)
    inject_umami_analytics()

    # En-tête
    render_header()

    # Vérification des dépendances
    issues = check_dependencies()
    for issue in issues:
        st.warning(issue)

    view = st.session_state.get('view', 'home')

    if view == 'lunii':
        render_top_nav('lunii')
        render_lunii_view()
    elif view == 'create':
        render_top_nav('create')
        # Sidebar (options de génération) — pertinente uniquement pour la création
        render_options()
        render_create_flow()
    else:  # 'home'
        render_home_choice()

    # Legal notice
    render_legal_notice()


if __name__ == "__main__":
    main()
