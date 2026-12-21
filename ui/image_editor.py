"""
Studio Pack Generator Online - Éditeur d'images

Change l'image de la couverture, d'un chapitre ou d'une histoire du pack généré
(onglet « Modifier »). Deux sources : un titre mis en page automatiquement, ou
une image importée. L'aperçu montre aussi le rendu sur la Lunii, dont l'écran
n'affiche que 16 niveaux de gris : deux couleurs différentes peuvent y devenir
identiques.
"""

import os
from typing import Callable, Optional

import streamlit as st
from PIL import Image

from modules.image_processor import (
    fit_image, gray_levels, process_image_to_asset, render_text_image, to_lunii_preview,
)

# Écart minimal, sur 15 niveaux de gris, entre le fond et le texte
MIN_GRAY_GAP = 6


def save_image_asset(image: Image.Image, assets_dir: str) -> Optional[str]:
    """Enregistre une image 320x240 dans les assets du pack et retourne son nom."""
    from modules.utils import generate_uuid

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


def _previews(img: Image.Image) -> None:
    col_a, col_b = st.columns(2)
    with col_a:
        st.image(img, caption="Aperçu", width=240)
    with col_b:
        st.image(to_lunii_preview(img), caption="Sur la Lunii (16 gris)", width=240)


def render_image_editor(target_key: str, target_label: str, assets_dir: str,
                        current_asset: Optional[str],
                        on_apply: Callable[[str], None],
                        on_close: Callable[[], None]) -> None:
    """
    Affiche l'éditeur pour une cible (couverture, chapitre ou histoire).

    Les clés des widgets contiennent `target_key` : passer d'une cible à l'autre
    repart des valeurs par défaut de la nouvelle cible.
    """
    k = f"img_{target_key}"
    st.markdown(f"##### 🖼️ Image de « {target_label} »")

    if current_asset:
        current_path = os.path.join(assets_dir, current_asset)
        if os.path.exists(current_path):
            st.image(current_path, caption="Image actuelle", width=160)

    tab_text, tab_upload = st.tabs(["✏️ Titre", "📤 Importer une image"])

    with tab_text:
        text = st.text_area("Texte (Entrée pour forcer un retour à la ligne)",
                            value=target_label, key=f"{k}_text", height=80)
        c1, c2, c3 = st.columns([1, 1, 2])
        with c1:
            bg = st.color_picker("Fond", "#000000", key=f"{k}_bg")
        with c2:
            fg = st.color_picker("Texte", "#FFFFFF", key=f"{k}_fg")
        with c3:
            max_size = st.slider("Taille maximale du texte", 16, 72, 44, key=f"{k}_size",
                                 help="Le texte est réduit automatiquement s'il ne tient pas.")
        if text.strip():
            img = render_text_image(text, background_color=bg, text_color=fg,
                                    max_font_size=max_size)
            _previews(img)
            if abs(gray_levels(bg) - gray_levels(fg)) < MIN_GRAY_GAP:
                st.warning("Sur la Lunii, le texte se distinguera mal du fond : "
                           "choisissez des couleurs plus claire et plus foncée.")
            if st.button("✅ Utiliser cette image", type="primary", key=f"{k}_apply_text"):
                on_apply(save_image_asset(img, assets_dir))
                on_close()
                st.rerun()

    with tab_upload:
        uploaded = st.file_uploader("Image", type=["png", "jpg", "jpeg", "bmp", "gif", "webp"],
                                    key=f"{k}_file")
        if uploaded:
            mode = st.radio("Cadrage", ["fit", "fill"], horizontal=True, key=f"{k}_mode",
                            format_func=lambda m: "Image entière (bandes noires)" if m == "fit"
                            else "Plein écran (recadrée)")
            try:
                img = fit_image(Image.open(uploaded), mode)
            except Exception as e:  # fichier illisible
                st.error(f"Image illisible : {e}")
            else:
                _previews(img)
                if st.button("✅ Utiliser cette image", type="primary", key=f"{k}_apply_up"):
                    on_apply(save_image_asset(img, assets_dir))
                    on_close()
                    st.rerun()

    if st.button("❌ Fermer", key=f"{k}_close"):
        on_close()
        st.rerun()
