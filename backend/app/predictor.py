"""Disease prediction. Two modes:
 * trained : models/model.pt + models/labels.json exist and torch is installed -> real CNN + Grad-CAM
 * demo    : no weights yet -> colour-heuristic guess so the whole app still runs end to end.
Demo predictions are NOT scientifically valid; the API flags them with demo_mode=true."""
import json, os
from pathlib import Path
import numpy as np
from PIL import Image
from . import registry, vision

MODEL_DIR = Path(os.environ.get("MODEL_DIR", Path(__file__).resolve().parents[2] / "models"))
OOD_MAXPROB = float(os.environ.get("OOD_MAXPROB", "0.40"))   # top probability below this = "not something the model knows"
REJECT_CROP = "not_leaf"   # optional training class of non-leaf photos (label "not_leaf___not_leaf"); never shown as a crop


class DemoPredictor:
    mode = "demo"

    def predict(self, img: Image.Image, crop: str, analysis: dict) -> dict:
        keys = list(registry.crops()[crop]["diseases"])
        diseases = [k for k in keys if k != "healthy"]
        sev = analysis["severity"]
        if sev < 0.04 or not diseases:
            probs = {k: 0.02 for k in diseases}
            probs["healthy"] = 1 - 0.02 * len(diseases)
        else:
            # deterministic pseudo-choice from lesion colour so the same image gives the same answer
            f = analysis["features"]
            idx = int((f.get("hue", 0) * 3 + f.get("val", 0) * 100)) % len(diseases)
            probs = {k: 0.08 for k in diseases}
            probs["healthy"] = 0.04
            probs[diseases[idx]] = 0.55 + min(sev, 0.4)
            tot = sum(probs.values()); probs = {k: v / tot for k, v in probs.items()}
        top = max(probs, key=probs.get)
        heat = vision.lesion_heat(analysis["lesion_mask"])
        return {"disease": top, "confidence": float(probs[top]), "probs": probs, "heat": heat}


class TorchPredictor:
    mode = "trained"

    def __init__(self, weights: Path, labels: list[str]):
        import torch, torchvision  # noqa: optional dependency
        self.torch = torch
        self.labels = labels
        self.arch = json.loads((MODEL_DIR / "meta.json").read_text()).get("arch", "mobilenet_v3_small")
        self.size = 224
        m = getattr(torchvision.models, self.arch)(weights=None)
        if self.arch.startswith("mobilenet"):
            m.classifier[-1] = torch.nn.Linear(m.classifier[-1].in_features, len(labels))
            self.target_layer = m.features[-1]
        else:
            raise ValueError(f"Unsupported arch {self.arch}")
        m.load_state_dict(torch.load(weights, map_location="cpu"))
        self.model = m.eval()
        self.mean = torch.tensor([0.485, 0.456, 0.406]).view(1, 3, 1, 1)
        self.std = torch.tensor([0.229, 0.224, 0.225]).view(1, 3, 1, 1)

    def _tensor(self, img):
        a = np.asarray(img.resize((self.size, self.size)), dtype=np.float32) / 255.0
        t = self.torch.from_numpy(a).permute(2, 0, 1).unsqueeze(0)
        return (t - self.mean) / self.std

    def predict(self, img, crop, analysis):
        """crop=None -> auto-detect: choose among ALL trained labels. Otherwise restrict to that crop."""
        torch = self.torch
        x = self._tensor(img).requires_grad_(True)
        acts, grads = [], []
        h1 = self.target_layer.register_forward_hook(lambda m, i, o: acts.append(o))
        h2 = self.target_layer.register_full_backward_hook(lambda m, gi, go: grads.append(go[0]))
        logits = self.model(x)[0]
        everything = torch.softmax(logits, 0).detach()
        best_all = int(everything.argmax())
        if crop:
            idxs = [i for i, l in enumerate(self.labels) if l.startswith(crop + "___")]
            if not idxs:   # crop not in the training data -> demo guess, clearly flagged
                h1.remove(); h2.remove()
                r = DemoPredictor().predict(img, crop, analysis); r["fallback_demo"] = True; return r
        else:
            idxs = [i for i, l in enumerate(self.labels) if not l.startswith(REJECT_CROP + "___")]
        sub = logits[idxs]
        probs_t = torch.softmax(sub, 0)
        j = int(probs_t.argmax())
        self.model.zero_grad()
        sub[j].backward()
        h1.remove(); h2.remove()
        w = grads[0].mean(dim=(2, 3), keepdim=True)
        cam = torch.relu((w * acts[0]).sum(1))[0].detach().numpy()
        cam = (cam - cam.min()) / (cam.max() - cam.min() + 1e-8)
        labels = [self.labels[i] for i in idxs]
        probs = {l: float(p) for l, p in zip(labels, probs_t.detach().numpy())}
        best_crop, best_dis = labels[j].split("___", 1)
        out = {"crop": best_crop, "disease": best_dis, "confidence": float(probs_t[j]), "probs": probs, "heat": cam}
        # Out-of-distribution check: the baseline of Hendrycks & Gimpel (2017) flags an input when the model's top
        # probability over ALL classes is low. The threshold is a setting; tune it on non-leaf and unseen-crop photos.
        out["ood_score"] = round(1 - float(everything[best_all]), 3)
        rejected = self.labels[best_all].startswith(REJECT_CROP + "___")
        out["ood"] = rejected or float(everything[best_all]) < OOD_MAXPROB
        out["not_leaf"] = rejected
        if crop and not rejected:  # does the model think this is a different crop altogether?
            other = self.labels[best_all].split("___", 1)[0]
            if other != crop and float(everything[best_all]) >= 0.6:
                out["detected_crop"] = other
        return out


_predictor = None


def get_predictor():
    global _predictor
    if _predictor is None:
        w, lab = MODEL_DIR / "model.pt", MODEL_DIR / "labels.json"
        if w.exists() and lab.exists():
            try:
                _predictor = TorchPredictor(w, json.loads(lab.read_text()))
            except Exception as e:  # torch missing or bad weights -> stay usable
                print(f"[predictor] could not load trained model ({e}); using demo mode")
        if _predictor is None:
            _predictor = DemoPredictor()
    return _predictor


def reset():
    global _predictor
    _predictor = None
