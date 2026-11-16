"""Convert any Kaggle-style image-folder dataset into data/processed/<crop>___<disease>/ using the registry.

Usage:
  python training/prepare_dataset.py --src data/raw/plantvillage
  python training/prepare_dataset.py --src data/raw/rice_leaf --crop rice          # folders are just disease names
  python training/prepare_dataset.py --src data/raw/x --map "Brown spot=rice___brown_spot"   # explicit overrides
Unmapped folders are listed so you can add an alias below or a --map flag. Files are symlinked, not copied."""
import argparse, os, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import registry

IMG_EXT = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}

# normalised-folder-name -> disease key (extend freely when a dataset uses different names)
ALIASES = {
    "healthy": "healthy", "normal": "healthy", "healthy_leaf": "healthy",
    "early_blight": "early_blight", "late_blight": "late_blight", "leaf_mold": "leaf_mold",
    "bacterial_spot": "bacterial_spot", "brown_spot": "brown_spot",
    "leaf_blast": "leaf_blast", "blast": "leaf_blast", "rice_blast": "leaf_blast",
    "bacterial_leaf_blight": "bacterial_leaf_blight", "bacterial_blight": "bacterial_leaf_blight", "blb": "bacterial_leaf_blight",
    "leaf_rust": "leaf_rust", "brown_rust": "leaf_rust", "rust": "leaf_rust",
    "powdery_mildew": "powdery_mildew", "septoria": "septoria", "septoria_leaf_blotch": "septoria",
}


def norm(s: str) -> str:
    return re.sub(r"_+", "_", re.sub(r"[^a-z0-9]+", "_", s.lower())).strip("_")


def resolve(folder: str, default_crop: str | None, overrides: dict):
    if folder in overrides:
        return overrides[folder]
    n = norm(folder)
    crop, dis = default_crop, n
    for c in registry.crops():                       # PlantVillage style: Tomato___Early_blight / tomato_early_blight
        if n.startswith(c + "_"):
            crop, dis = c, n[len(c) + 1:]
            break
    dis = ALIASES.get(dis, dis)
    if crop in registry.crops() and dis in registry.crops()[crop]["diseases"]:
        return f"{crop}___{dis}"
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--dst", default="data/processed")
    ap.add_argument("--crop", help="crop name if the dataset folders contain only disease names")
    ap.add_argument("--map", action="append", default=[], help='"Folder Name=crop___disease"')
    a = ap.parse_args()
    overrides = dict(m.split("=", 1) for m in a.map)
    src, dst = Path(a.src), Path(a.dst)
    mapped, skipped = {}, []
    for d in sorted(p for p in src.rglob("*") if p.is_dir()):
        files = [f for f in d.iterdir() if f.suffix.lower() in IMG_EXT]
        if not files:
            continue
        label = resolve(d.name, a.crop, overrides)
        if not label:
            skipped.append(d.name); continue
        out = dst / label; out.mkdir(parents=True, exist_ok=True)
        for f in files:
            link = out / f"{d.name}_{f.name}"
            if not link.exists():
                os.symlink(f.resolve(), link)
        mapped[label] = mapped.get(label, 0) + len(files)
    print("Mapped classes:")
    for k, v in sorted(mapped.items()):
        print(f"  {k:40s} {v:6d} images")
    if skipped:
        print("\nSkipped (no registry match, add an alias or --map):", ", ".join(skipped))


if __name__ == "__main__":
    main()
