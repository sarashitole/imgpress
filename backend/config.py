import os
from pathlib import Path

BASE_DIR   = Path(__file__).parent.parent
TEMP_DIR   = BASE_DIR / "temp"
OUTPUT_DIR = BASE_DIR / "output"
TEMP_DIR.mkdir(exist_ok=True)
OUTPUT_DIR.mkdir(exist_ok=True)

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif"}

FORMAT_OPTIONS = {
    "JPEG": {"quality": 85, "optimize": True, "progressive": True, "subsampling": 0},
    "PNG":  {"optimize": True, "compress_level": 9},
    "WEBP": {"quality": 85, "method": 6},
    "GIF":  {"optimize": True},
}

MAX_WORKERS     = max(1, (os.cpu_count() or 2) - 1)
SECRET_KEY      = os.getenv("SECRET_KEY", "dev-secret")
MAX_CONTENT_MB  = int(os.getenv("MAX_CONTENT_MB", "4096"))
