"""Affected-areas view: outlines each diseased patch on the photo and colour-grades it by severity."""
import base64, io
import numpy as np
from PIL import Image, ImageFilter
from .vision import _hsv


# ---------------------------------------------------------------------------
# "Affected areas" view: outline each diseased patch on the photo and colour-grade it.
# Grades come from lesion colour: dark/brown tissue = severe, orange-brown = moderate,
# yellow/pale (chlorosis) = mild. Healthy green is left untouched.
GRADE_RGB = {3: (215, 48, 31), 2: (242, 140, 40), 1: (245, 208, 51)}
GRADE_NAME = {3: "severe", 2: "moderate", 1: "mild"}


def _grade_map(img: Image.Image, lesion: np.ndarray) -> np.ndarray:
    hsv = _hsv(img)
    h, s, v = hsv[..., 0] * 360, hsv[..., 1], hsv[..., 2]
    severe = (v < 0.35) | ((h < 35) & (s > 0.35) & (v < 0.6))
    moderate = ~severe & ((h < 50) | (h > 330))
    g = np.where(severe, 3, np.where(moderate, 2, 1)).astype(np.uint8)
    return np.where(lesion, g, 0).astype(np.uint8)


def _components(mask: np.ndarray):
    """4-connected components of a small boolean mask. Returns (labels, count)."""
    h, w = mask.shape
    lab = np.zeros((h, w), dtype=np.int32)
    n = 0
    for y0 in range(h):
        for x0 in range(w):
            if mask[y0, x0] and not lab[y0, x0]:
                n += 1
                stack = [(y0, x0)]
                lab[y0, x0] = n
                while stack:
                    y, x = stack.pop()
                    for yy, xx in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
                        if 0 <= yy < h and 0 <= xx < w and mask[yy, xx] and not lab[yy, xx]:
                            lab[yy, xx] = n
                            stack.append((yy, xx))
    return lab, n


def affected_regions(img: Image.Image, leaf: np.ndarray, lesion: np.ndarray, max_outlined: int = 12) -> dict:
    W, H = img.size
    leaf_px = max(int(leaf.sum()), 1)
    grades = _grade_map(img, lesion)
    by_level = {GRADE_NAME[k]: round(float((grades == k).sum()) / leaf_px * 100, 1) for k in (3, 2, 1)}
    total = round(float(lesion.sum()) / leaf_px * 100, 1)

    # colour-grade the lesion pixels
    base = np.asarray(img, dtype=np.float32)
    out = base.copy()
    for k, rgb in GRADE_RGB.items():
        m = grades == k
        out[m] = base[m] * 0.45 + np.array(rgb, dtype=np.float32) * 0.55

    # patches on a downsized mask (fast), then mapped back to full size for outlines
    scale = max(W, H) / 128.0
    sw, sh = max(1, round(W / scale)), max(1, round(H / scale))
    small = Image.fromarray((lesion * 255).astype("uint8")).resize((sw, sh), Image.BILINEAR)
    small = small.filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.MinFilter(3))
    smask = np.asarray(small) > 90
    sgrade = np.asarray(Image.fromarray(grades).resize((sw, sh), Image.NEAREST))
    lab, n = _components(smask)
    leaf_small = max(leaf_px / (scale * scale), 1.0)
    patches = []
    for i in range(1, n + 1):
        m = lab == i
        area = int(m.sum())
        if area < 3:
            continue
        g = sgrade[m]
        g = g[g > 0]
        mean_g = float(g.mean()) if g.size else 1.0
        level = int(np.bincount(g.astype(np.int64), minlength=4)[1:].argmax()) + 1 if g.size else 1
        ys, xs = np.nonzero(m)
        patches.append({"i": i, "area": area, "level": max(1, min(3, level)), "score": area * mean_g,
                        "box": (int(xs.min() * scale), int(ys.min() * scale), int((xs.max() + 1) * scale), int((ys.max() + 1) * scale)),
                        "share": round(area / leaf_small * 100, 1)})
    patches.sort(key=lambda p: -p["score"])

    # outlines for the biggest/worst patches
    for p in patches[:max_outlined]:
        m = Image.fromarray(((lab == p["i"]) * 255).astype("uint8")).resize((W, H), Image.BILINEAR).point(lambda q: 255 if q > 127 else 0)
        grown = np.asarray(m.filter(ImageFilter.MaxFilter(5))) > 127
        inner = np.asarray(m) > 127
        edge = grown & ~inner
        r, g_, b = GRADE_RGB[p["level"]]
        dark = np.array([int(r * 0.55), int(g_ * 0.55), int(b * 0.55)], dtype=np.float32)
        out[edge] = dark

    most = None
    if patches:
        p = patches[0]
        x0, y0, x1, y1 = p["box"]
        pad = 6
        x0, y0, x1, y1 = max(0, x0 - pad), max(0, y0 - pad), min(W - 1, x1 + pad), min(H - 1, y1 + pad)
        for t, col in ((4, (255, 255, 255)), (2, (17, 17, 17))):
            out[y0:y0 + t, x0:x1] = col; out[y1 - t:y1, x0:x1] = col
            out[y0:y1, x0:x0 + t] = col; out[y0:y1, x1 - t:x1] = col
        most = {"level": GRADE_NAME[p["level"]], "share": p["share"],
                "box": [round(x0 / W, 4), round(y0 / H, 4), round(x1 / W, 4), round(y1 / H, 4)]}

    buf = io.BytesIO()
    Image.fromarray(np.clip(out, 0, 255).astype("uint8")).save(buf, "PNG")
    return {"png_b64": base64.b64encode(buf.getvalue()).decode(), "total": total, "by_level": by_level,
            "patches": len(patches), "most": most}
