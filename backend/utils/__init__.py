from pathlib import Path
from backend.config import IMAGE_EXTENSIONS

def is_image(path):
    return path.suffix.lower() in IMAGE_EXTENSIONS

def pillow_format(path):
    return {".jpg":"JPEG",".jpeg":"JPEG",".png":"PNG",".webp":"WEBP",".gif":"GIF",".bmp":"PNG"}.get(path.suffix.lower(),"JPEG")

def output_extension(path):
    return ".png" if path.suffix.lower() == ".bmp" else path.suffix.lower()

def human_size(n):
    for u in ("B","KB","MB","GB"):
        if n < 1024: return f"{n:.1f} {u}"
        n /= 1024
    return f"{n:.1f} TB"
