"""
Studio Pack Generator Online - Éditeur du pack généré

Permet, après génération, de renommer / réordonner / déplacer / retirer les
histoires et les chapitres, et de changer les images.

Toutes les modifications sont **différées** : elles s'accumulent dans
l'organiseur (cf. `ui/organizer.py`) et ne sont écrites qu'au clic sur
« Appliquer ». L'application ne rafistole pas le story.json : elle **reconstruit
le pack** via `PackBuilder` à partir des assets déjà convertis. Le câblage des
transitions (controlSettings, optionIndex, homeTransition) reste donc celui,
éprouvé, de la génération — cf. docs/LUNII-FORMAT.md §7.
"""

import os
from typing import List, Optional, Tuple

import streamlit as st

from modules.story_generator import StoryPack, StageNode
from ui.organizer import (
    OrgFolder, OrgItem, OrgState, ROOT, init_state as org_init, render_organizer,
)

NS = "pack"  # espace de noms de l'organiseur pour le pack généré


# ── Pack ↔ organiseur ────────────────────────────────────────────────────────

def _asset_name(path: Optional[str]) -> Optional[str]:
    """« assets/ab12.mp3 » → « ab12.mp3 » (ce qu'attend TreeNode.*_asset)."""
    return os.path.basename(path) if path else None


def _pack_to_org(pack: StoryPack) -> Tuple[List[OrgItem], List[OrgFolder], Optional[StageNode]]:
    """
    Parcourt le graphe du pack et en extrait la structure éditable.

    Le graphe généré est : entrypoint → « Choisis une histoire » → menus/histoires.
    On repart donc du nœud intermédiaire pour lister le contenu réel du pack.
    """
    nodes = {n.uuid: n for n in pack.stage_nodes}
    actions = {a.id: a for a in pack.action_nodes}

    entrypoint = next((n for n in pack.stage_nodes if n.type == 'entrypoint'), None)
    if not entrypoint:
        return [], [], None

    def options_of(node: Optional[StageNode]) -> List[StageNode]:
        if not node or not node.ok_transition:
            return []
        action = actions.get(node.ok_transition)
        if not action:
            return []
        return [nodes[uuid] for uuid in action.options if uuid in nodes]

    # entrypoint → [« Choisis une histoire »] → contenu
    intermediate = options_of(entrypoint)
    top_level = options_of(intermediate[0]) if intermediate else []

    items: List[OrgItem] = []
    folders: List[OrgFolder] = []

    def make_item(node: StageNode, folder_id) -> OrgItem:
        return OrgItem(
            id=node.uuid,
            title=node.name,
            folder=folder_id,
            payload=node,
            meta={
                'orig_name': node.name,
                'image': _asset_name(node.image),
                'audio': _asset_name(node.audio),
                'story_audio': _asset_name(node.story_audio),
            },
        )

    def is_menu(node: StageNode) -> bool:
        return node.type == 'menu' or bool(options_of(node))

    # Parcours récursif : les chapitres peuvent être imbriqués sans limite
    # (cf. `_build_node` dans modules/pack_builder.py, qui descend jusqu'à 10).
    visited: set = set()

    def walk(nodes: List[StageNode], parent_id: Optional[str], depth: int = 0) -> None:
        if depth > 12:
            return
        for node in nodes:
            if node.uuid in visited:   # garde-fou : graphe cyclique
                continue
            visited.add(node.uuid)
            if is_menu(node):
                folder = OrgFolder(id=node.uuid, name=node.name, parent=parent_id, payload=node)
                folders.append(folder)
                walk(options_of(node), folder.id, depth + 1)
            else:
                items.append(make_item(node, parent_id))

    walk(top_level, ROOT)

    return items, folders, entrypoint


def _org_to_tree(state: OrgState, entrypoint: Optional[StageNode], title: str):
    """Reconstruit l'arbre de génération avec les assets déjà convertis."""
    from modules.pack_builder import TreeNode
    from ui.organizer import build_children

    def make_story(item: OrgItem):
        node = TreeNode(name=item.title, path="", is_folder=False)
        node.audio_asset = item.meta.get('story_audio')
        node.image_asset = item.meta.get('image')
        # Renommé → l'annonce vocale doit être resynthétisée ; sinon on réutilise
        if item.title == item.meta.get('orig_name'):
            node.nav_audio_asset = item.meta.get('audio')
        return node

    def make_folder(folder: OrgFolder, _hint):
        node = TreeNode(name=folder.name, path="", is_folder=True)
        source: Optional[StageNode] = folder.payload
        if source is not None:
            node.image_asset = _asset_name(source.image)
            if folder.name == source.name:
                node.nav_audio_asset = _asset_name(source.audio)
        return node

    root = TreeNode(name=title, path="", is_folder=True)
    if entrypoint is not None:
        root.image_asset = _asset_name(entrypoint.image)
        root.nav_audio_asset = _asset_name(entrypoint.audio)
    cover = st.session_state.get('editor_pending_cover')
    if cover:
        root.image_asset = cover

    root.children.extend(build_children(state, make_story, make_folder))
    return root


# ── Images ───────────────────────────────────────────────────────────────────

def _save_image_asset(image, assets_dir: str) -> Optional[str]:
    """Convertit une image PIL au format Studio (320x240) et retourne son nom d'asset."""
    from modules.utils import generate_uuid
    from modules.image_processor import process_image_to_asset

    os.makedirs(assets_dir, exist_ok=True)
    temp_path = os.path.join(assets_dir, f"_edit_{generate_uuid()}.png")
    image.save(temp_path, "PNG")

    asset = process_image_to_asset(temp_path, assets_dir)
    if asset:
        try:
            os.remove(temp_path)
        except OSError:
            pass
        return asset
    return os.path.basename(temp_path)  # repli : on garde le PNG tel quel


def _render_image_editor(target_label: str, assets_dir: str, output_dir: str,
                         current_asset: Optional[str], on_apply) -> None:
    """Éditeur d'image (génération de texte ou upload) pour une cible donnée."""
    st.markdown(f"##### 🖼️ Image — **{target_label}**")

    if current_asset:
        current_path = os.path.join(assets_dir, current_asset)
        if os.path.exists(current_path):
            st.image(current_path, caption="Image actuelle", width=160)

    tab_generate, tab_upload = st.tabs(["✏️ Générer un texte", "📤 Importer"])

    with tab_generate:
        text = st.text_input("Texte à afficher", value=target_label, key="img_gen_text")
        col1, col2 = st.columns(2)
        with col1:
            bg_color = st.color_picker("Fond", "#000000", key="img_bg")
        with col2:
            text_color = st.color_picker("Texte", "#FFFFFF", key="img_txt")
        font_size = st.slider("Taille", 16, 64, 32, key="img_font")

        if text:
            from ui.image_editor import generate_text_image
            preview = generate_text_image(text, 320, 240, bg_color, text_color, font_size)
            st.image(preview, caption="Aperçu", width=320)
            if st.button("✅ Utiliser cette image", type="primary", key="img_apply_gen"):
                on_apply(_save_image_asset(preview, assets_dir))
                st.session_state.editing_image_uuid = None
                st.rerun()

    with tab_upload:
        uploaded = st.file_uploader("Image", type=['png', 'jpg', 'jpeg', 'bmp'], key="img_upload")
        if uploaded:
            from PIL import Image
            img = Image.open(uploaded)
            st.image(img, caption="Aperçu", width=320)
            if st.button("✅ Utiliser cette image", type="primary", key="img_apply_up"):
                on_apply(_save_image_asset(img, assets_dir))
                st.session_state.editing_image_uuid = None
                st.rerun()

    if st.button("❌ Fermer", key="img_close"):
        st.session_state.editing_image_uuid = None
        st.rerun()


# ── Écran principal ──────────────────────────────────────────────────────────

def render_pack_editor(pack: StoryPack, story_json_path: str):
    """
    Affiche l'éditeur du pack généré.

    Args:
        pack: le StoryPack chargé
        story_json_path: chemin du story.json (dans le dossier de sortie de la session)
    """
    output_dir = os.path.dirname(story_json_path)
    assets_dir = os.path.join(output_dir, "assets")

    items, folders, entrypoint = _pack_to_org(pack)
    if not items and not folders:
        st.warning("Aucun élément à modifier dans ce pack.")
        return

    # La signature change quand le pack est régénéré : l'organiseur repart alors
    # du nouveau story.json, sans être réinitialisé à chaque rerun.
    try:
        stamp = os.path.getmtime(story_json_path)
    except OSError:
        stamp = 0
    org_init(NS, items, folders, signature=f"{stamp}:{len(pack.stage_nodes)}")

    st.markdown("### ✏️ Modifier le pack")
    flash = st.session_state.pop('editor_flash', None)
    if flash:
        st.success(flash)
    st.caption(
        "Renommez, réordonnez, déplacez ou écartez les histoires, puis cliquez sur "
        "**Appliquer** : le pack est reconstruit et le ZIP mis à jour."
    )

    # ── Couverture ───────────────────────────────────────────────────────────
    col_cover, col_btn = st.columns([5, 1])
    with col_cover:
        pending = st.session_state.get('editor_pending_cover')
        st.markdown(f"📦 **{pack.title}** *(couverture du pack)*"
                    + (" — image modifiée" if pending else ""))
    with col_btn:
        if st.button("🖼️", key="edit_cover_img", help="Modifier l'image de couverture"):
            st.session_state.editing_image_uuid = "__cover__"
            st.rerun()

    state = render_organizer(NS, height=460)

    # ── Image d'un élément sélectionné ───────────────────────────────────────
    selected_items = [i for i in state.items if i.id in state.selected]
    if len(selected_items) == 1:
        if st.button(f"🖼️ Modifier l'image de « {selected_items[0].title} »", key="edit_item_img"):
            st.session_state.editing_image_uuid = selected_items[0].id
            st.rerun()
    elif state.selected:
        st.caption("🖼️ Sélectionnez une seule histoire pour en modifier l'image.")

    editing = st.session_state.get('editing_image_uuid')
    if editing:
        st.markdown("---")
        if editing == "__cover__":
            def apply_cover(asset):
                st.session_state.editor_pending_cover = asset
            _render_image_editor(pack.title, assets_dir, output_dir,
                                 st.session_state.get('editor_pending_cover')
                                 or _asset_name(entrypoint.image if entrypoint else None),
                                 apply_cover)
        else:
            target = next((i for i in state.items if i.id == editing), None)
            if target is None:
                st.session_state.editing_image_uuid = None
                st.rerun()
            else:
                def apply_item(asset, item=target):
                    item.meta['image'] = asset
                _render_image_editor(target.title, assets_dir, output_dir,
                                     target.meta.get('image'), apply_item)

    # ── Application ──────────────────────────────────────────────────────────
    st.markdown("---")
    n_kept = len(state.kept)
    n_drop = len(state.items) - n_kept
    if n_drop:
        st.caption(f"⚠️ {n_drop} histoire(s) écartée(s) : elles seront retirées du pack.")

    if st.button(f"✅ Appliquer et régénérer le pack ({n_kept} histoires)",
                 type="primary", use_container_width=True, key="editor_apply",
                 disabled=(n_kept == 0)):
        apply_changes(state, pack, entrypoint, story_json_path)


def apply_changes(state: OrgState, pack: StoryPack, entrypoint: Optional[StageNode],
                  story_json_path: str):
    """
    Reconstruit le pack depuis l'organiseur.

    Réutilise `PackBuilder` : les assets déjà convertis sont réinjectés dans
    l'arbre, donc seules les annonces vocales manquantes (éléments renommés ou
    chapitres créés ici) sont resynthétisées.
    """
    from modules.pack_builder import PackBuilder, BuildOptions

    output_dir = os.path.dirname(story_json_path)
    root = _org_to_tree(state, entrypoint, pack.title)

    options = BuildOptions(
        title=pack.title,
        description=pack.description,
        normalize_audio=st.session_state.get('normalize_audio', True),
        add_delay=st.session_state.get('add_delay', False),
        night_mode=st.session_state.get('night_mode', False),
        tts_model=st.session_state.get('tts_model', 'fr_FR-siwis-medium'),
    )

    progress = st.progress(0, text="Reconstruction du pack…")
    options.progress_callback = lambda value, message: progress.progress(value, text=message)

    builder = PackBuilder(options)
    if not builder.build_from_tree(root):
        st.error("❌ Erreur lors de la reconstruction du pack")
        return

    removed = _prune_unused_assets(output_dir)
    regenerate_pack_zip(output_dir)

    progress.progress(1.0, text="Terminé !")
    st.session_state.editor_pending_cover = None
    st.session_state.editing_image_uuid = None
    # Le message est affiché après le rerun, qui recharge le story.json régénéré
    st.session_state.editor_flash = (
        f"✅ Pack mis à jour ({len(state.kept)} histoires"
        + (f", {removed} fichier(s) inutilisé(s) supprimé(s)" if removed else "") + ")"
    )
    st.rerun()


def _prune_unused_assets(output_dir: str) -> int:
    """
    Supprime les assets qui ne sont plus référencés par le story.json.

    Sans cela, les histoires retirées continueraient d'alourdir le ZIP — critique
    sur un pack de podcasts de plusieurs centaines de méga-octets.
    """
    import json

    assets_dir = os.path.join(output_dir, "assets")
    story_path = os.path.join(output_dir, "story.json")
    if not os.path.isdir(assets_dir) or not os.path.exists(story_path):
        return 0

    try:
        with open(story_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
    except (OSError, ValueError):
        return 0

    used = set()
    for node in data.get('stageNodes', []):
        for key in ('image', 'audio', 'storyAudio'):
            value = node.get(key)
            if value:
                used.add(os.path.basename(value))

    removed = 0
    for name in os.listdir(assets_dir):
        if name in used:
            continue
        try:
            os.remove(os.path.join(assets_dir, name))
            removed += 1
        except OSError:
            pass
    return removed


def regenerate_pack_zip(output_dir: str):
    """Régénère le ZIP du pack après modification."""
    from modules.zip_handler import create_pack_zip
    from modules.session_manager import get_session_manager

    session = get_session_manager()
    zip_path = session.get_output_zip_path()

    if create_pack_zip(output_dir, zip_path):
        with open(zip_path, 'rb') as f:
            st.session_state.output_zip_data = f.read()
        st.session_state.output_pack_filename = os.path.basename(zip_path)
