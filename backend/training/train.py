"""Train one multi-crop MobileNetV3 classifier on data/processed (see prepare_dataset.py).
  python training/train.py --epochs 8
  python training/train.py --epochs 8 --out /content/drive/MyDrive/cropguard/models   # survives Colab disconnects
Outputs to --out: model.pt (best so far), labels.json, meta.json, split.json (held-out test files),
checkpoint.pt (resume point, written after every epoch).

Disconnect-safe: if checkpoint.pt exists in --out, training continues from the next epoch with the same
train/val/test split, so a dropped Colab session loses at most one epoch. Pass --fresh to start over.
Fast: the chosen images are first shrunk once to 256 px into --cache, so each epoch reads small files."""
import argparse, json, os, random, sys, tarfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import torch, torchvision
from torch import nn
from torch.utils.data import DataLoader, Dataset
from torchvision import transforms as T
from PIL import Image

ROOT = Path(__file__).resolve().parents[min(2, len(Path(__file__).resolve().parents) - 1)]
sys.path.insert(0, str(ROOT / "backend"))


class Files(Dataset):
    def __init__(self, items, tf):
        self.items, self.tf = items, tf
    def __len__(self): return len(self.items)
    def __getitem__(self, i):
        for k in range(len(self.items)):          # skip unreadable/corrupt files instead of crashing mid-training
            p, y = self.items[(i + k) % len(self.items)]
            try:
                return self.tf(Image.open(p).convert("RGB")), y
            except Exception:
                continue
        raise RuntimeError("no readable images")


def shrink(items, cache: Path, side=256):
    """Copy each image once as a small JPEG (longest side = side px). Unreadable files are dropped."""
    cache.mkdir(parents=True, exist_ok=True)

    def one(it):
        i, (p, y) = it
        dst = cache / f"{y}_{i}.jpg"
        if not dst.exists():
            try:
                im = Image.open(p).convert("RGB"); im.thumbnail((side, side)); im.save(dst, quality=90)
            except Exception:
                return None
        return (str(dst), y)

    with ThreadPoolExecutor(max_workers=(os.cpu_count() or 2) * 4) as ex:
        out = list(ex.map(one, enumerate(items)))
    return [o for o in out if o]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=str(ROOT / "data/processed"))
    ap.add_argument("--out", default=str(ROOT / "models"))
    ap.add_argument("--cache", default="/tmp/cropguard_cache", help="where the shrunken copies go (local disk)")
    ap.add_argument("--epochs", type=int, default=8)
    ap.add_argument("--batch", type=int, default=64)
    ap.add_argument("--lr", type=float, default=1e-3)
    ap.add_argument("--max-per-class", type=int, default=1500, help="cap images/class to balance + speed up")
    ap.add_argument("--no-pretrained", action="store_true")
    ap.add_argument("--fresh", action="store_true", help="ignore an existing checkpoint and start again")
    ap.add_argument("--seed", type=int, default=42)
    a = ap.parse_args()
    random.seed(a.seed); torch.manual_seed(a.seed)
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    ckpt_path, split_path = out / "checkpoint.pt", out / "split_full.json"
    resume = ckpt_path.exists() and split_path.exists() and not a.fresh

    if resume:   # same labels and split as the interrupted run
        s = json.loads(split_path.read_text())
        labels, train, val, test = s["labels"], s["train"], s["val"], s["test"]
        print(f"resuming from {ckpt_path}")
    else:
        data = Path(a.data)
        labels = sorted(d.name for d in data.iterdir() if d.is_dir() and "___" in d.name)
        if len(labels) < 2:
            sys.exit(f"Need >=2 class folders named <crop>___<disease> in {data}. Run prepare_dataset.py first.")
        train, val, test = [], [], []
        for yi, lab in enumerate(labels):
            files = sorted(p for p in (data / lab).iterdir())
            random.shuffle(files); files = files[: a.max_per_class]
            n = len(files); nv, nt = max(1, int(.1 * n)), max(1, int(.1 * n))
            test += [(str(p), yi) for p in files[:nt]]
            val += [(str(p), yi) for p in files[nt:nt + nv]]
            train += [(str(p), yi) for p in files[nt + nv:]]
        print(f"shrinking {len(train) + len(val) + len(test)} images to 256 px (one-off, a few minutes)...")
        cache = Path(a.cache)
        train, val, test = shrink(train, cache / "train"), shrink(val, cache / "val"), shrink(test, cache / "test")
        split_path.write_text(json.dumps({"labels": labels, "train": train, "val": val, "test": test}))
        (out / "split.json").write_text(json.dumps({"test": test}))
        (out / "labels.json").write_text(json.dumps(labels, indent=1))
        # one archive file next to the checkpoint, so a new Colab machine can resume without downloading again
        print("saving the small images as one archive next to the model (for resuming)...")
        with tarfile.open(out / "images.tar", "w") as t:
            t.add(a.cache, arcname=".")
    # resumed on a new Colab machine: the local copies are gone, unpack them from the archive
    if resume and not all(Path(p).exists() for p, _ in train[:50] + val[:20] + test[:20]):
        if not (out / "images.tar").exists():
            sys.exit("Image cache and images.tar are both missing. Re-run the download cells, then train with --fresh.")
        print("unpacking images.tar (new machine)...")
        Path(a.cache).mkdir(parents=True, exist_ok=True)
        with tarfile.open(out / "images.tar") as t:
            t.extractall(a.cache)
    print(f"{len(labels)} classes | train {len(train)} val {len(val)} test {len(test)}")

    norm = T.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225])
    # Strong augmentation so lab-style photos look more like phone photos taken in a field
    # (zoomed/cropped, tilted, uneven light, slightly out of focus).
    tf_train = T.Compose([T.RandomResizedCrop(224, scale=(0.35, 1)), T.RandomHorizontalFlip(), T.RandomVerticalFlip(),
                          T.RandomRotation(25), T.ColorJitter(0.35, 0.35, 0.3, 0.03),
                          T.RandomApply([T.GaussianBlur(5, sigma=(0.1, 2.0))], p=0.25), T.ToTensor(), norm])
    tf_eval = T.Compose([T.Resize((224, 224)), T.ToTensor(), norm])
    workers = min(8, os.cpu_count() or 2)
    dl = lambda items, tf, sh: DataLoader(Files(items, tf), batch_size=a.batch, shuffle=sh, num_workers=workers,
                                          pin_memory=True, persistent_workers=workers > 0)
    tr, va = dl(train, tf_train, True), dl(val, tf_eval, False)

    weights = None if a.no_pretrained else torchvision.models.MobileNet_V3_Small_Weights.DEFAULT
    m = torchvision.models.mobilenet_v3_small(weights=weights)
    m.classifier[-1] = nn.Linear(m.classifier[-1].in_features, len(labels))
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    m.to(dev)
    opt = torch.optim.AdamW(m.parameters(), lr=a.lr, weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, a.epochs)
    scaler = torch.cuda.amp.GradScaler(enabled=dev == "cuda")   # mixed precision: faster on the T4
    lossf = nn.CrossEntropyLoss(label_smoothing=0.05)

    best, start = 0.0, 0
    if resume:
        ck = torch.load(ckpt_path, map_location=dev)
        m.load_state_dict(ck["model"]); opt.load_state_dict(ck["opt"]); sched.load_state_dict(ck["sched"])
        scaler.load_state_dict(ck["scaler"]); best, start = ck["best"], ck["epoch"] + 1
        if start >= a.epochs:
            print(f"all {a.epochs} epochs already done (best val_acc {best:.4f})")

    def save_meta(done):
        (out / "meta.json").write_text(json.dumps({"arch": "mobilenet_v3_small", "best_val_acc": best,
                                                   "epochs": a.epochs, "epochs_done": done}, indent=1))

    for ep in range(start, a.epochs):
        m.train(); tot = 0
        for x, y in tr:
            x, y = x.to(dev, non_blocking=True), y.to(dev, non_blocking=True)
            opt.zero_grad()
            with torch.autocast(device_type=dev, enabled=dev == "cuda"):
                loss = lossf(m(x), y)
            scaler.scale(loss).backward(); scaler.step(opt); scaler.update(); tot += loss.item() * len(y)
        sched.step()
        m.eval(); ok = 0
        with torch.no_grad():
            for x, y in va:
                ok += (m(x.to(dev)).argmax(1).cpu() == y).sum().item()
        acc = ok / max(len(val), 1)
        print(f"epoch {ep + 1}/{a.epochs} train_loss {tot / len(train):.4f} val_acc {acc:.4f}", flush=True)
        if acc >= best:
            best = acc; torch.save(m.state_dict(), out / "model.pt")
        torch.save({"model": m.state_dict(), "opt": opt.state_dict(), "sched": sched.state_dict(),
                    "scaler": scaler.state_dict(), "epoch": ep, "best": best}, ckpt_path)
        save_meta(ep + 1)
    save_meta(a.epochs)
    print(f"saved best model (val_acc {best:.4f}) to {out}. Run evaluate.py for test metrics.")


if __name__ == "__main__":
    main()
