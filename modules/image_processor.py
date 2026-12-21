"""
Studio Pack Generator Online - Image Processor

Handles image resizing, padding, and format conversion using Pillow.
Target format: 320x240 PNG with black padding to preserve aspect ratio.
"""

import os
import logging
from pathlib import Path
from typing import Optional, Tuple

from PIL import Image, ImageDraw, ImageFont, ImageOps

from .utils import compute_sha1, ensure_dir


logger = logging.getLogger(__name__)


# Target dimensions for Lunii/Studio Pack
TARGET_WIDTH = 320
TARGET_HEIGHT = 240

# Supported input formats
SUPPORTED_IMAGE_FORMATS = {'.png', '.jpg', '.jpeg', '.bmp', '.gif', '.webp'}

# Default colors
BACKGROUND_COLOR = (0, 0, 0)  # Black
TEXT_COLOR = (255, 255, 255)  # White

# Polices essayées dans l'ordre. L'image Docker installe fonts-dejavu-core ;
# sous Windows on trouve Arial. Sans aucune police, Pillow (>= 10.1) fournit
# une police vectorielle à la taille demandée : on n'utilise jamais
# load_default() sans taille, qui donne un texte de 10 px illisible.
_FONT_CANDIDATES = {
    False: ["/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "DejaVuSans.ttf",
            "C:/Windows/Fonts/arial.ttf", "arial.ttf"],
    True: ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "DejaVuSans-Bold.ttf",
           "C:/Windows/Fonts/arialbd.ttf", "arialbd.ttf"],
}


def load_font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    """Charge une police lisible à la taille demandée."""
    for path in _FONT_CANDIDATES[bold] + _FONT_CANDIDATES[not bold]:
        try:
            return ImageFont.truetype(path, size)
        except (OSError, IOError):
            continue
    try:
        return ImageFont.load_default(size=size)
    except TypeError:  # Pillow < 10.1
        return ImageFont.load_default()


def _wrap(draw: ImageDraw.ImageDraw, text: str, font, max_width: int) -> list:
    """Coupe le texte en lignes de largeur max_width ; respecte les retours à la ligne
    saisis et coupe les mots trop longs."""
    def width(t):
        return draw.textlength(t, font=font)

    lines = []
    for paragraph in text.splitlines() or [""]:
        current = ""
        for word in paragraph.split():
            while width(word) > max_width and len(word) > 1:
                # mot plus large que l'image : on le coupe
                cut = len(word)
                while cut > 1 and width(word[:cut] + "-") > max_width:
                    cut -= 1
                if current:
                    lines.append(current)
                    current = ""
                lines.append(word[:cut] + "-")
                word = word[cut:]
            candidate = f"{current} {word}".strip()
            if width(candidate) <= max_width:
                current = candidate
            else:
                lines.append(current)
                current = word
        lines.append(current)
    return [l for l in lines if l] or [""]


def render_text_image(
    text: str,
    width: int = TARGET_WIDTH,
    height: int = TARGET_HEIGHT,
    background_color=BACKGROUND_COLOR,
    text_color=TEXT_COLOR,
    max_font_size: int = 44,
    min_font_size: int = 14,
    margin: int = 16,
    bold: bool = True,
) -> Image.Image:
    """
    Image de titre : texte centré, à la plus grande taille qui tient dans l'image.

    La taille descend de max_font_size à min_font_size ; si le texte ne tient
    toujours pas, les dernières lignes sont remplacées par « … ».
    """
    img = Image.new("RGB", (width, height), background_color)
    draw = ImageDraw.Draw(img)
    text = (text or "").strip()
    if not text:
        return img

    max_w, max_h = width - 2 * margin, height - 2 * margin
    size = max_font_size
    while True:
        font = load_font(size, bold)
        line_h = int(size * 1.2)
        lines = _wrap(draw, text, font, max_w)
        if len(lines) * line_h <= max_h or size <= min_font_size:
            break
        size -= 2

    max_lines = max(1, max_h // line_h)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        last = lines[-1]
        while last and draw.textlength(last + "…", font=font) > max_w:
            last = last[:-1]
        lines[-1] = last.rstrip() + "…"

    y = (height - len(lines) * line_h) // 2
    for line in lines:
        x = (width - draw.textlength(line, font=font)) / 2
        draw.text((x, y + line_h / 2), line, fill=text_color, font=font, anchor="lm")
        y += line_h
    return img


def to_lunii_preview(img: Image.Image) -> Image.Image:
    """Rendu approché sur l'écran Lunii : 320x240, 16 niveaux de gris
    (même quantification que convert_image_to_lunii_bmp)."""
    gray = ImageOps.fit(img.convert("L"), (TARGET_WIDTH, TARGET_HEIGHT),
                        method=Image.Resampling.LANCZOS)
    return gray.point(lambda v: (v // 16) * 17).convert("RGB")


def gray_levels(hex_color: str) -> int:
    """Niveau de gris Lunii (0-15) d'une couleur « #rrggbb »."""
    h = hex_color.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return int(0.299 * r + 0.587 * g + 0.114 * b) // 16


def fit_image(img: Image.Image, mode: str = "fit",
              background_color=BACKGROUND_COLOR) -> Image.Image:
    """Ramène une image à 320x240. mode « fit » : image entière, bandes noires ;
    « fill » : remplit l'écran en recadrant. Applique l'orientation EXIF."""
    img = ImageOps.exif_transpose(img)
    if img.mode in ("RGBA", "LA", "P"):
        rgba = img.convert("RGBA")
        base = Image.new("RGB", rgba.size, background_color)
        base.paste(rgba, mask=rgba.split()[-1])
        img = base
    else:
        img = img.convert("RGB")
    size = (TARGET_WIDTH, TARGET_HEIGHT)
    if mode == "fill":
        return ImageOps.fit(img, size, method=Image.Resampling.LANCZOS)
    return ImageOps.pad(img, size, method=Image.Resampling.LANCZOS, color=background_color)


def process_image(
    input_path: str,
    output_path: str,
    target_width: int = TARGET_WIDTH,
    target_height: int = TARGET_HEIGHT,
    background_color: Tuple[int, int, int] = BACKGROUND_COLOR
) -> bool:
    """
    Process an image to target dimensions with padding.
    
    Resizes the image to fit within target dimensions while preserving
    aspect ratio, then centers it on a background-colored canvas.
    
    Args:
        input_path: Source image file
        output_path: Destination path
        target_width: Target width (default 320)
        target_height: Target height (default 240)
        background_color: RGB tuple for padding (default black)
        
    Returns:
        True if successful
    """
    try:
        # Open and convert to RGB
        with Image.open(input_path) as img:
            img = ImageOps.exif_transpose(img)
            # Convert to RGB if necessary (handles RGBA, P mode, etc.)
            if img.mode in ('RGBA', 'LA', 'P'):
                # Create white background for transparency
                background = Image.new('RGB', img.size, (255, 255, 255))
                if img.mode == 'P':
                    img = img.convert('RGBA')
                background.paste(img, mask=img.split()[-1] if img.mode == 'RGBA' else None)
                img = background
            elif img.mode != 'RGB':
                img = img.convert('RGB')
            
            # Calculate scaling to fit within target dimensions
            img_ratio = img.width / img.height
            target_ratio = target_width / target_height
            
            if img_ratio > target_ratio:
                # Image is wider - fit to width
                new_width = target_width
                new_height = int(target_width / img_ratio)
            else:
                # Image is taller - fit to height
                new_height = target_height
                new_width = int(target_height * img_ratio)
            
            # Resize with high-quality resampling
            resized = img.resize((new_width, new_height), Image.Resampling.LANCZOS)
            
            # Create canvas with background color
            canvas = Image.new('RGB', (target_width, target_height), background_color)
            
            # Calculate position to center the image
            x = (target_width - new_width) // 2
            y = (target_height - new_height) // 2
            
            # Paste resized image onto canvas
            canvas.paste(resized, (x, y))
            
            # Save as PNG
            canvas.save(output_path, 'PNG', optimize=True)
            
            logger.info(f"Processed image: {input_path} -> {output_path}")
            return True
            
    except Exception as e:
        logger.error(f"Failed to process image {input_path}: {e}")
        return False


def generate_text_image(
    text: str,
    output_path: str,
    target_width: int = TARGET_WIDTH,
    target_height: int = TARGET_HEIGHT,
    background_color: Tuple[int, int, int] = BACKGROUND_COLOR,
    text_color: Tuple[int, int, int] = TEXT_COLOR,
    font_name: str = "Arial"
) -> bool:
    """
    Generate an image with centered text.
    
    Used for automatically generating menu/item images when none provided.
    
    Args:
        text: Text to display
        output_path: Destination path
        target_width: Image width (default 320)
        target_height: Image height (default 240)
        background_color: RGB tuple for background
        text_color: RGB tuple for text
        font_name: Font family name
        
    Returns:
        True if successful
    """
    try:
        img = render_text_image(text, target_width, target_height,
                                background_color, text_color)
        img.save(output_path, 'PNG', optimize=True)
        logger.info(f"Generated text image: {output_path}")
        return True
    except Exception as e:
        logger.error(f"Failed to generate text image: {e}")
        return False


def process_image_to_asset(
    input_path: str,
    assets_dir: str
) -> Optional[str]:
    """
    Process an image and save it to assets with SHA1 filename.
    
    Args:
        input_path: Source image file
        assets_dir: Assets directory path
        
    Returns:
        Asset filename (SHA1.png) or None if failed
    """
    ensure_dir(assets_dir)
    
    # Create temp output path
    temp_output = os.path.join(assets_dir, "temp_processing.png")
    
    # Process image
    if not process_image(input_path, temp_output):
        return None
    
    # Compute SHA1 of processed file
    sha1 = compute_sha1(temp_output)
    asset_filename = f"{sha1}.png"
    final_path = os.path.join(assets_dir, asset_filename)
    
    # Rename to SHA1 filename (or remove if duplicate)
    if os.path.exists(final_path):
        os.remove(temp_output)  # Already have this asset
    else:
        os.rename(temp_output, final_path)
    
    return asset_filename


def generate_text_image_to_asset(
    text: str,
    assets_dir: str,
    font_name: str = "Arial"
) -> Optional[str]:
    """
    Generate a text image and save it to assets with SHA1 filename.
    
    Args:
        text: Text to display
        assets_dir: Assets directory path
        font_name: Font family name
        
    Returns:
        Asset filename (SHA1.png) or None if failed
    """
    ensure_dir(assets_dir)
    
    # Create temp output path
    temp_output = os.path.join(assets_dir, "temp_text_image.png")
    
    # Generate image
    if not generate_text_image(text, temp_output, font_name=font_name):
        return None
    
    # Compute SHA1 of generated file
    sha1 = compute_sha1(temp_output)
    asset_filename = f"{sha1}.png"
    final_path = os.path.join(assets_dir, asset_filename)
    
    # Rename to SHA1 filename (or remove if duplicate)
    if os.path.exists(final_path):
        os.remove(temp_output)  # Already have this asset
    else:
        os.rename(temp_output, final_path)
    
    return asset_filename


def extract_image_from_mp3(mp3_path: str, output_path: str) -> bool:
    """
    Extract embedded cover art from an MP3 file.
    
    Args:
        mp3_path: Path to MP3 file
        output_path: Path to save extracted image
        
    Returns:
        True if image was extracted
    """
    try:
        import subprocess
        
        result = subprocess.run([
            'ffmpeg', '-y',
            '-i', mp3_path,
            '-an',  # No audio
            '-vcodec', 'copy',
            output_path
        ], capture_output=True, timeout=30)
        
        # Check if output file was created and has content
        if os.path.exists(output_path) and os.path.getsize(output_path) > 0:
            logger.info(f"Extracted cover art from {mp3_path}")
            return True
        
        return False
        
    except Exception as e:
        logger.debug(f"No cover art in {mp3_path}: {e}")
        return False

