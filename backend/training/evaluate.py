"""Held-out test evaluation: per-class precision/recall/F1 + confusion matrix image (docs/confusion_matrix.png)."""
import json, sys
from pathlib import Path
import numpy as np, torch, torchvision
from PIL import Image
from torchvision import transforms as T
from sklearn.metrics import classification_report, confusion_matrix
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[min(2, len(Path(__file__).resolve().parents) - 1)]
M = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "models"      # optional: python evaluate.py <models_dir>
DOCS = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "docs"
labels = json.loads((M / "labels.json").read_text())
test = json.loads((M / "split.json").read_text())["test"]
m = torchvision.models.mobilenet_v3_small(weights=None)
m.classifier[-1] = torch.nn.Linear(m.classifier[-1].in_features, len(labels))
m.load_state_dict(torch.load(M / "model.pt", map_location="cpu")); m.eval()
tf = T.Compose([T.Resize((224, 224)), T.ToTensor(), T.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225])])
yt, yp = [], []
with torch.no_grad():
    for p, y in test:
        try:
            x = tf(Image.open(p).convert("RGB")).unsqueeze(0)
        except Exception:
            continue                                  # unreadable file: skip
        yp.append(int(m(x).argmax())); yt.append(y)
report = classification_report(yt, yp, labels=range(len(labels)), target_names=labels, zero_division=0)
print(report)
(M / "report.txt").write_text(report)
cm = confusion_matrix(yt, yp, labels=range(len(labels)))
fig, ax = plt.subplots(figsize=(max(6, len(labels) * .45),) * 2)
ax.imshow(cm, cmap="Greens"); ax.set_xticks(range(len(labels))); ax.set_yticks(range(len(labels)))
ax.set_xticklabels(labels, rotation=90, fontsize=7); ax.set_yticklabels(labels, fontsize=7)
ax.set_xlabel("Predicted"); ax.set_ylabel("True"); plt.tight_layout()
DOCS.mkdir(exist_ok=True); plt.savefig(DOCS / "confusion_matrix.png", dpi=150)
acc = float((np.array(yt) == np.array(yp)).mean())
rep = classification_report(yt, yp, labels=range(len(labels)), target_names=labels, zero_division=0, output_dict=True)
meta = json.loads((M / "meta.json").read_text()) if (M / "meta.json").exists() else {}
meta.update({"test_acc": acc, "test_macro_f1": rep["macro avg"]["f1-score"], "test_images": len(yt)})
if "not_leaf___not_leaf" in rep:   # how often a non-leaf photo is correctly rejected
    meta["not_leaf_recall"] = rep["not_leaf___not_leaf"]["recall"]
(M / "meta.json").write_text(json.dumps(meta, indent=1))
print("test accuracy", round(acc, 4), "| macro F1", round(meta["test_macro_f1"], 4), "| saved confusion_matrix.png, report.txt, meta.json")
