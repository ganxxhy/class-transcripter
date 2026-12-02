"""Store a local, normalized avatar without EXIF or external requests."""
from pathlib import Path
import re
import uuid


def avatar_path(root, filename):
    if not isinstance(filename, str) or not re.fullmatch(r"qt-avatar-[0-9a-f]{32}\.png", filename):
        return None
    path = Path(root) / filename
    return path if path.is_file() and not path.is_symlink() else None


def create_avatar(root, source):
    from PIL import Image, ImageOps, ImageDraw
    source = Path(source)
    if source.stat().st_size > 20 * 1024 * 1024:
        raise ValueError("Elige una imagen de menos de 20 MB.")
    with Image.open(source) as image:
        if image.width * image.height > 40_000_000:
            raise ValueError("La imagen supera los 40 megapíxeles.")
        image = ImageOps.fit(ImageOps.exif_transpose(image).convert("RGB"), (256, 256)).convert("RGBA")
        mask = Image.new("L", (1024, 1024), 0)
        ImageDraw.Draw(mask).ellipse((0, 0, 1023, 1023), fill=255)
        image.putalpha(mask.resize((256, 256), Image.Resampling.LANCZOS))
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    filename = "qt-avatar-" + uuid.uuid4().hex + ".png"
    image.info.clear()
    image.save(root / filename, "PNG")
    return filename
