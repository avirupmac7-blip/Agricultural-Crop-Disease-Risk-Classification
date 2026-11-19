"""Train one multi-crop MobileNetV3 classifier on data/processed (see prepare_dataset.py).
  python training/train.py --epochs 8
Outputs to models/: model.pt, labels.json, meta.json (metrics), split.json (held-out test files)."""
import argparse, json, random, sys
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=str(ROOT / "data/processed"))
    ap.add_argument("--out", default=str(ROOT / "models"))
    ap.add_argument("--epochs", type=int, default=8)
    ap.add_argument("--batch", type=int, default=32)
    ap.add_argument("--lr", type=float, default=1e-3)
    ap.add_argument("--max-per-class", type=int, default=1500, help="cap images/class to balance + speed up")
    ap.add_argument("--no-pretrained", action="store_true")
    ap.add_argument("--seed", type=int, default=42)
    a = ap.parse_args()
    random.seed(a.seed); torch.manual_seed(a.seed)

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
    print(f"{len(labels)} classes | train {len(train)} val {len(val)} test {len(test)}")

    norm = T.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225])
    # Strong augmentation so lab-style photos look more like phone photos taken in a field
    # (zoomed/cropped, tilted, uneven light, slightly out of focus).
    tf_train = T.Compose([T.RandomResizedCrop(224, scale=(0.35, 1)), T.RandomHorizontalFlip(), T.RandomVerticalFlip(),
                          T.RandomRotation(25), T.ColorJitter(0.35, 0.35, 0.3, 0.03),
                          T.RandomApply([T.GaussianBlur(5, sigma=(0.1, 2.0))], p=0.25), T.ToTensor(), norm])
    tf_eval = T.Compose([T.Resize((224, 224)), T.ToTensor(), norm])
    dl = lambda items, tf, sh: DataLoader(Files(items, tf), batch_size=a.batch, shuffle=sh, num_workers=2)
    tr, va = dl(train, tf_train, True), dl(val, tf_eval, False)

    weights = None if a.no_pretrained else torchvision.models.MobileNet_V3_Small_Weights.DEFAULT
    m = torchvision.models.mobilenet_v3_small(weights=weights)
    m.classifier[-1] = nn.Linear(m.classifier[-1].in_features, len(labels))
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    m.to(dev)
    opt = torch.optim.AdamW(m.parameters(), lr=a.lr, weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, a.epochs)
    lossf = nn.CrossEntropyLoss(label_smoothing=0.05)

    best, out = 0.0, Path(a.out); out.mkdir(exist_ok=True)
    for ep in range(a.epochs):
        m.train(); tot = 0
        for x, y in tr:
            x, y = x.to(dev), y.to(dev)
            opt.zero_grad(); loss = lossf(m(x), y); loss.backward(); opt.step(); tot += loss.item() * len(y)
        sched.step()
        m.eval(); ok = 0
        with torch.no_grad():
            for x, y in va:
                ok += (m(x.to(dev)).argmax(1).cpu() == y).sum().item()
        acc = ok / max(len(val), 1)
        print(f"epoch {ep + 1}/{a.epochs} train_loss {tot / len(train):.4f} val_acc {acc:.4f}")
        if acc >= best:
            best = acc; torch.save(m.state_dict(), out / "model.pt")
    (out / "labels.json").write_text(json.dumps(labels, indent=1))
    (out / "split.json").write_text(json.dumps({"test": test}))
    (out / "meta.json").write_text(json.dumps({"arch": "mobilenet_v3_small", "best_val_acc": best, "epochs": a.epochs}, indent=1))
    print(f"saved best model (val_acc {best:.4f}) to {out}. Run evaluate.py for test metrics.")


if __name__ == "__main__":
    main()
