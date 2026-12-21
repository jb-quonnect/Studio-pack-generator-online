"""
Studio Pack Generator Online - Image Editor UI

Provides image editing capabilities:
- Edit text overlay on images
- Upload custom images
- Generate text-based images
"""


from PIL import Image, ImageDraw, ImageFont


def get_default_font(size: int = 32) -> ImageFont.FreeTypeFont:
    """Get a default font for text rendering."""
    try:
        # Try common system fonts
        for font_name in ['arial.ttf', 'Arial.ttf', 'DejaVuSans.ttf', '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf']:
            try:
                return ImageFont.truetype(font_name, size)
            except (OSError, IOError):
                continue
        # Fallback to default
        return ImageFont.load_default()
    except Exception:
        return ImageFont.load_default()


def generate_text_image(
    text: str,
    width: int = 320,
    height: int = 240,
    bg_color: str = "#000000",
    text_color: str = "#FFFFFF",
    font_size: int = 32
) -> Image.Image:
    """
    Generate an image with centered text.
    
    Args:
        text: Text to display
        width: Image width
        height: Image height
        bg_color: Background color (hex)
        text_color: Text color (hex)
        font_size: Font size
        
    Returns:
        PIL Image
    """
    # Create image
    img = Image.new('RGB', (width, height), bg_color)
    draw = ImageDraw.Draw(img)
    
    # Get font
    font = get_default_font(font_size)
    
    # Word wrap text
    words = text.split()
    lines = []
    current_line = ""
    
    for word in words:
        test_line = f"{current_line} {word}".strip()
        bbox = draw.textbbox((0, 0), test_line, font=font)
        if bbox[2] - bbox[0] < width - 40:
            current_line = test_line
        else:
            if current_line:
                lines.append(current_line)
            current_line = word
    
    if current_line:
        lines.append(current_line)
    
    # Calculate text position
    line_height = font_size + 5
    total_height = len(lines) * line_height
    y_start = (height - total_height) // 2
    
    # Draw text
    for i, line in enumerate(lines):
        bbox = draw.textbbox((0, 0), line, font=font)
        text_width = bbox[2] - bbox[0]
        x = (width - text_width) // 2
        y = y_start + i * line_height
        draw.text((x, y), line, fill=text_color, font=font)
    
    return img

