import io
import shutil
from pathlib import Path
from PIL import Image, ImageSequence, UnidentifiedImageError

SUPPORTED = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif"}

FORMAT_OPTS = {
    "JPEG": {"quality": 85, "optimize": True, "progressive": True, "subsampling": 0},
    "PNG":  {"optimize": True, "compress_level": 9},
    "WEBP": {"quality": 85, "method": 6},
    "GIF":  {"optimize": True},
}

def ext_to_fmt(ext):
    return {".jpg":"JPEG",".jpeg":"JPEG",".png":"PNG",".webp":"WEBP",".gif":"GIF",".bmp":"PNG"}.get(ext.lower(),"JPEG")

def out_ext(ext):
    return ".png" if ext.lower() == ".bmp" else ext.lower()

def is_image(path: Path):
    return path.suffix.lower() in SUPPORTED

def compress(src: Path, dst: Path):
    orig = src.stat().st_size
    dst.parent.mkdir(parents=True, exist_ok=True)
    fmt = ext_to_fmt(src.suffix)
    try:
        if fmt == "GIF":
            _gif(src, dst)
        else:
            _still(src, dst, fmt)
        comp = dst.stat().st_size
        if comp >= orig:
            shutil.copy2(src, dst)
            comp = orig
        return orig, comp, ""
    except Exception as e:
        shutil.copy2(src, dst)
        return orig, orig, str(e)

def _still(src, dst, fmt):
    kw = dict(FORMAT_OPTS.get(fmt, {}))
    with Image.open(src) as img:
        exif = img.info.get("exif", b"") if fmt in ("JPEG","WEBP") else None
        img = _fix_mode(img, fmt)
        if exif and fmt in ("JPEG","WEBP"):
            kw["exif"] = exif
        buf = io.BytesIO()
        img.save(buf, format=fmt, **kw)
        dst.write_bytes(buf.getvalue())

def _gif(src, dst):
    with Image.open(src) as img:
        frames = list(ImageSequence.Iterator(img))
        kw = {"save_all": True, "append_images": frames[1:], "loop": img.info.get("loop",0), "optimize": True}
        buf = io.BytesIO()
        frames[0].save(buf, format="GIF", **kw)
        dst.write_bytes(buf.getvalue())

def _fix_mode(img, fmt):
    if fmt == "JPEG" and img.mode in ("RGBA","LA","P"):
        bg = Image.new("RGB", img.size, (255,255,255))
        if img.mode == "P": img = img.convert("RGBA")
        bg.paste(img, mask=img.split()[-1] if img.mode in ("RGBA","LA") else None)
        return bg
    if fmt == "JPEG" and img.mode != "RGB":
        return img.convert("RGB")
    return img
