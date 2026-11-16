"""Convert any image-folder dataset into data/processed/<crop>___<disease>/ (names worked out by labels.py).

Usage:
  python training/prepare_dataset.py --src data/raw/plantvillage
  python training/prepare_dataset.py --src data/raw/rice_leaf --crop rice          # folders are just disease names
  python training/prepare_dataset.py --src data/raw/x --map "Brown spot=rice___brown_spot"   # explicit overrides
Run it once per dataset; images from different datasets with the same label are merged.
Files are symlinked, not copied. The Colab notebook (notebooks/train_colab.ipynb) does the same for many datasets."""
import argparse, os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from labels import parse

IMG_EXT = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}


def link_dataset(src: Path, dst: Path, default_crop=None, overrides=None, tag=""):
    """Returns ({label: n_images}, [skipped folder names])."""
    overrides = overrides or {}
    mapped, skipped = {}, []
    for d in sorted(p for p in src.rglob("*") if p.is_dir()):
        files = [f for f in d.iterdir() if f.is_file() and f.suffix.lower() in IMG_EXT]
        if not files:
            continue
        rel = d.relative_to(src).parts
        label = overrides.get(d.name) or parse(d.name, default_crop, parents=list(reversed(rel[:-1])))
        if not label:
            skipped.append("/".join(rel)); continue
        out = dst / label; out.mkdir(parents=True, exist_ok=True)
        for i, f in enumerate(files):
            link = out / f"{tag}{d.name}_{i}_{f.name}"[:180]
            if not link.exists():
                os.symlink(f.resolve(), link)
        mapped[label] = mapped.get(label, 0) + len(files)
    return mapped, skipped


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--dst", default="data/processed")
    ap.add_argument("--crop", help="crop name if the dataset folders contain only disease names")
    ap.add_argument("--map", action="append", default=[], help='"Folder Name=crop___disease"')
    a = ap.parse_args()
    mapped, skipped = link_dataset(Path(a.src), Path(a.dst), a.crop, dict(m.split("=", 1) for m in a.map))
    print("Mapped classes:")
    for k, v in sorted(mapped.items()):
        print(f"  {k:44s} {v:6d} images")
    if skipped:
        print("\nSkipped (no crop found, pass --crop or --map):", ", ".join(skipped))


if __name__ == "__main__":
    main()
