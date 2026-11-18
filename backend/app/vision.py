"""Image analysis that needs no trained model: leaf segmentation, lesion severity, heatmap overlay.
Severity here is a colour-based estimate (share of leaf pixels that are not healthy green)."""
import base64, io
import numpy as np
from PIL import Image, ImageFilter

MAX_SIDE = 512


def load_image(data: bytes) -> Image.Image:
    img = Image.open(io.BytesIO(data))
    img.load()
    img = img.convert("RGB")
    img.thumbnail((MAX_SIDE, MAX_SIDE))
    return img


def _hsv(img: Image.Image) -> np.ndarray:
    return np.asarray(img.convert("HSV"), dtype=np.float32) / 255.0


def _close(mask: np.ndarray, k: int = 9) -> np.ndarray:
    """Morphological closing on a downsized mask: joins green patches and fills lesions between them."""
    h, w = mask.shape
    small = Image.fromarray((mask * 255).astype("uint8")).resize((max(w // 4, 1), max(h // 4, 1)), Image.NEAREST)
    small = small.filter(ImageFilter.MaxFilter(k)).filter(ImageFilter.MinFilter(k))
    return np.asarray(small.resize((w, h), Image.NEAREST)) > 127


def segment(img: Image.Image):
    """Returns (leaf_mask, lesion_mask) boolean arrays.
    Leaf = coloured pixels (not near-white/near-black). Lesion = leaf pixels that are brown/yellow/dark rather than green.
    Brown soil looks like a lesion, so when the photo has a clear green leaf we only trust coloured pixels that sit
    inside or touching the green region (closing). Fully brown leaves (almost no green) fall back to the plain rule."""
    hsv = _hsv(img)
    h, s, v = hsv[..., 0] * 360, hsv[..., 1], hsv[..., 2]
    coloured = (s > 0.18) & (v > 0.12) & (v < 0.97)
    green = (h >= 70) & (h <= 170) & (s > 0.25) & (v >= 0.28)
    if green.mean() >= 0.05:
        leaf = coloured & _close(green)
    else:
        leaf = coloured
    dark = (v < 0.28)
    lesion = leaf & (~green | dark)
    return leaf, lesion


def analyse(img: Image.Image) -> dict:
    leaf, lesion = segment(img)
    leaf_px = int(leaf.sum())
    if leaf_px < 0.05 * leaf.size:
        return {"leaf_found": False, "severity": 0.0, "leaf_fraction": leaf_px / leaf.size,
                "lesion_mask": lesion, "features": {}}
    sev = float(lesion.sum() / max(leaf_px, 1))
    hsv = _hsv(img)
    feats = {"hue": 0.0, "val": 0.0}
    if lesion.any():
        feats = {"hue": float(np.median(hsv[..., 0][lesion]) * 360),
                 "val": float(np.median(hsv[..., 2][lesion]))}
    return {"leaf_found": True, "severity": min(1.0, sev), "leaf_fraction": leaf_px / leaf.size,
            "lesion_mask": lesion, "features": feats}


def severity_label(sev: float) -> str:
    return "none" if sev < 0.02 else "mild" if sev < 0.10 else "moderate" if sev < 0.30 else "severe"


def heat_to_overlay_b64(img: Image.Image, heat: np.ndarray) -> str:
    """heat: 2D float array 0-1 (any size). Returns base64 PNG of image blended with a red-yellow heatmap."""
    heat = np.clip(heat, 0, 1)
    hm = Image.fromarray((heat * 255).astype("uint8")).resize(img.size, Image.BILINEAR)
    hm = hm.filter(ImageFilter.GaussianBlur(4))
    a = np.asarray(hm, dtype=np.float32) / 255.0
    rgb = np.stack([np.clip(a * 2, 0, 1), np.clip(a * 2 - 0.6, 0, 1) * 0.9, np.zeros_like(a)], -1)
    base = np.asarray(img, dtype=np.float32) / 255.0
    alpha = (a * 0.65)[..., None]
    out = (base * (1 - alpha) + rgb * alpha)
    buf = io.BytesIO()
    Image.fromarray((out * 255).astype("uint8")).save(buf, "PNG")
    return base64.b64encode(buf.getvalue()).decode()


def lesion_heat(lesion: np.ndarray) -> np.ndarray:
    im = Image.fromarray((lesion * 255).astype("uint8")).filter(ImageFilter.GaussianBlur(6))
    return np.asarray(im, dtype=np.float32) / 255.0
