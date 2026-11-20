"""Regenerates train_colab.ipynb. The notebook embeds labels.py, prepare_dataset.py, train.py and evaluate.py from
backend/training so it works on its own in Colab (nothing to clone). Run:  python notebooks/build_notebook.py"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
T = ROOT / "backend" / "training"
cells = []
md = lambda s: cells.append({"cell_type": "markdown", "metadata": {}, "source": s.strip("\n").splitlines(True)})
code = lambda s: cells.append({"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": s.strip("\n").splitlines(True)})
wf = lambda name: code(f"%%writefile {name}\n" + (T / name).read_text())

md("""
# CropGuard: train one model on many crops (Google Colab)

This notebook downloads public leaf-disease image datasets, merges them into one label set named `<crop>___<disease>`,
trains a MobileNetV3 classifier on the Colab GPU, tests it, and gives you three files to drop into the app's `models/` folder:
`model.pt`, `labels.json`, `meta.json`. The app then accepts every crop the model learned (and can auto-detect the crop).

**Before you start:** Runtime > Change runtime type > **T4 GPU**.

**What you must supply:** a free Kaggle API token (kaggle.com > Settings > API > *Create New Token*). Add it in Colab's
left sidebar under the key icon (*Secrets*): either one secret `KAGGLE_API_TOKEN` (the new single token) or the pair `KAGGLE_USERNAME` + `KAGGLE_KEY`. Switch "Notebook access" on.
Without it the Kaggle sources are skipped; the Hugging Face and Zenodo sources still work.

**Honest limits:** a crop is only recognised if some dataset here contains photos of it. Lab-style datasets (PlantVillage) score very high but
drop on real field photos; PlantDoc, RiceGuard and the Bangladesh/India field sets help. Each source below is wrapped so one broken link never stops the run;
read the summary table after downloading to see what really loaded.
""")
code("""
!pip -q install kagglehub datasets scikit-learn matplotlib pillow
import torch
print("GPU:", torch.cuda.get_device_name(0) if torch.cuda.is_available() else "NONE - switch runtime to T4 GPU")
""")
md("## 1. Project code (embedded copies of backend/training)")
for n in ("labels.py", "prepare_dataset.py", "train.py", "evaluate.py"):
    wf(n)
md("## 2. Kaggle sign-in")
code("""
import os
from google.colab import userdata
def secret(name):
    try: return userdata.get(name)
    except Exception: return None
tok = secret("KAGGLE_API_TOKEN")          # new-style single token (starts with KGAT_)
user, key = secret("KAGGLE_USERNAME"), secret("KAGGLE_KEY")   # old-style pair from kaggle.json
if tok:
    os.environ["KAGGLE_API_TOKEN"] = tok; print("Kaggle: using KAGGLE_API_TOKEN")
elif user and key:
    os.environ["KAGGLE_USERNAME"], os.environ["KAGGLE_KEY"] = user, key; print("Kaggle: using username + key")
else:
    print("No Kaggle secret found. Kaggle sources will fail; the Hugging Face and Zenodo ones still work.")
""")
md("""
## 3. Choose datasets
`crop=None` means the dataset already names the crop in its folders (PlantVillage, PlantDoc). Otherwise give the crop so folders that
hold only disease names get the right label. Set `"use": False` to skip one. **Tabular Kaggle sets** you shared
(crop production, crop recommendation, global crop-disease risk, Indian agriculture) contain numbers, not leaf photos, so they cannot train this image model.
They could later feed the risk score (weather/soil/region) but are not used here.

**Adding more crops (cotton, cassava, maize, mango, groundnut...):** many good sets live on Mendeley Data, which has no stable download link.
Download the zip in your browser, then put it in Colab's file panel (or Google Drive) under `/content/extra/<crop>/` for example `/content/extra/cotton/cotton.zip`.
Section 4 unzips and labels everything under `extra/`. Mendeley dataset ids found in research: cotton `t9hgvk2h9p`, `b3jy2p6k8w`; mango `7ghdbftp54`, `jpwtpv2c4s`;
banana `wzshm7ky49`; wheat `5gc7hwydwg`; maize/cassava/cashew/tomato (CCMT) `bwh3zbpkpv`; cassava `3832tx2cb2`; mango+groundnut `7m8n4ym4nm`.
""")
code("""
SOURCES = [
  # ---- Kaggle (need your token) ----
  {"use": True, "kind": "kaggle", "id": "vipoooool/new-plant-diseases-dataset", "crop": None,
   "note": "PlantVillage augmented: 38 classes, 14 crops. Augmented copies make test scores optimistic."},
  {"use": True, "kind": "kaggle", "id": "nirmalsankalana/plantdoc-dataset", "crop": None, "note": "PlantDoc: real field photos, many crops"},
  {"use": True, "kind": "kaggle", "id": "chaitanyakamble69/rice-leaf-disease-riceguard-19k-cleaned", "crop": "rice", "note": "RiceGuard ~19k rice images"},
  {"use": True, "kind": "kaggle", "id": "nischallal/rice-disease-dataset", "crop": "rice", "note": "rice diseases"},
  {"use": True, "kind": "kaggle", "id": "wardaruhin/sugarcane-leaf-diseases", "crop": "sugarcane", "note": "sugarcane leaf diseases"},
  {"use": True, "kind": "kaggle", "id": "ajithdari/indian-hybrid-papaya-multimodal-dataset", "crop": "papaya",
   "note": "papaya multimodal: check the summary, folders may be unlabeled or non-image"},
  # ---- Hugging Face (no token) ----
  {"use": True, "kind": "hf", "id": "Project-AgML/MangoLeafBD_disease_classification", "crop": "mango", "note": "mango, 8 classes"},
  {"use": True, "kind": "hf", "id": "Project-AgML/BananaLSD_leaf_disease_classification", "crop": "banana", "note": "banana leaf spots"},
  {"use": True, "kind": "hf", "id": "Project-AgML/sugarcane_leaf_disease_classification", "crop": "sugarcane", "note": "sugarcane"},
  {"use": True, "kind": "hf", "id": "Project-AgML/rice_leaf_disease_classification", "crop": "rice", "note": "rice, 6 classes"},
  # ---- Zenodo (no token) ----
  {"use": True, "kind": "url", "id": "https://zenodo.org/records/7573133/files/Long%202023%20Plant%20Path%20999%20photos.zip?download=1",
   "crop": "wheat", "note": "wheat rusts, septoria, mildew (999 field photos, ~1 GB)"},
]
PER_CLASS_CAP_AT_EXPORT = 1500   # limit images exported from big Hugging Face sets
""")
md("## 4. Download everything and map it to `<crop>___<disease>`")
code("""
import os, shutil, subprocess, zipfile, pathlib, collections, sys
sys.path.insert(0, "/content")
from pathlib import Path
from labels import parse, norm
from prepare_dataset import link_dataset

RAW, PROC = Path("/content/raw"), Path("/content/processed")
shutil.rmtree(PROC, ignore_errors=True); RAW.mkdir(exist_ok=True); PROC.mkdir()
report = []

def fetch_kaggle(ds):
    import kagglehub
    return Path(kagglehub.dataset_download(ds))

def fetch_hf(ds, dest):
    from datasets import load_dataset, DatasetDict
    d = load_dataset(ds)
    d = d if isinstance(d, DatasetDict) else {"all": d}
    counts = collections.Counter()
    for split, part in d.items():
        feat = part.features
        lab_col = next((k for k, v in feat.items() if getattr(v, "names", None)), None)
        img_col = next(k for k, v in feat.items() if v.__class__.__name__ == "Image")
        names = feat[lab_col].names
        for i, row in enumerate(part):
            name = names[row[lab_col]]
            if counts[name] >= PER_CLASS_CAP_AT_EXPORT: continue
            counts[name] += 1
            out = dest / name; out.mkdir(parents=True, exist_ok=True)
            row[img_col].convert("RGB").save(out / f"{split}_{i}.jpg", quality=92)
    return dest

def fetch_url(url, dest):
    dest.mkdir(parents=True, exist_ok=True)
    z = dest / "file.zip"
    subprocess.run(["wget", "-q", "-O", str(z), url], check=True)
    with zipfile.ZipFile(z) as f: f.extractall(dest)
    z.unlink()
    return dest

for i, s in enumerate(SOURCES):
    if not s["use"]: continue
    name = s["id"].split("/")[-1][:40]
    try:
        dest = RAW / f"{i}_{name}"
        root = {"kaggle": lambda: fetch_kaggle(s["id"]), "hf": lambda: fetch_hf(s["id"], dest),
                "url": lambda: fetch_url(s["id"], dest)}[s["kind"]]()
        mapped, skipped = link_dataset(Path(root), PROC, s["crop"], tag=f"s{i}_")
        report.append((s["id"].split("/")[-1], "ok", sum(mapped.values()), len(mapped), "; ".join(skipped[:4])))
    except Exception as e:
        report.append((s["id"].split("/")[-1], "FAILED", 0, 0, f"{type(e).__name__}: {str(e)[:90]}"))

# your own downloads: /content/extra/<crop>/ (zips or folders)
EXTRA = Path("/content/extra")
if EXTRA.exists():
    for cropdir in sorted(p for p in EXTRA.iterdir() if p.is_dir()):
        for z in cropdir.rglob("*.zip"):
            with zipfile.ZipFile(z) as f: f.extractall(cropdir / z.stem)
        crop = parse(cropdir.name + "_x", None)  # reuse alias table to normalise the crop name
        crop = crop.split("___")[0] if crop else norm(cropdir.name)
        mapped, skipped = link_dataset(cropdir, PROC, crop, tag=f"x{cropdir.name}_")
        report.append((f"extra/{cropdir.name}", "ok", sum(mapped.values()), len(mapped), "; ".join(skipped[:4])))

import pandas as pd
pd.set_option("display.width", 200, "display.max_colwidth", 90)
print(pd.DataFrame(report, columns=["source", "status", "images", "classes", "skipped / error"]).to_string(index=False))
""")
md("""
## 4b. Add a "not a leaf" class
Without this the model must call every photo some crop disease, so a keyboard can come out as "maize leaf blight".
This cell adds everyday non-leaf photos (objects and faces from Caltech-101, indoor rooms, plated food) as one extra class,
`not_leaf___not_leaf`. The app treats that class as "not a leaf": it shows a warning and saves nothing. Plant-like categories
(sunflower, bonsai, florist, greenhouse, salads...) are skipped so real leaves are never taught as "not a leaf". No token needed.
""")
code("""
from datasets import load_dataset
NOT_LEAF_PER_SOURCE = 400
NL = PROC / "not_leaf___not_leaf"; shutil.rmtree(NL, ignore_errors=True); NL.mkdir(parents=True)
NOT_LEAF_SOURCES = [   # (dataset, config, split, label column, plant-like classes to skip)
  ("dpdl-benchmark/caltech101", None, "train", "label",
   {"bonsai", "joshua_tree", "lotus", "strawberry", "sunflower", "water_lilly", "background_google"}),
  ("keremberke/indoor-scene-classification", "full", "train", "labels", {"florist", "greenhouse", "grocerystore"}),
  ("ethz/food101", None, "train", "label",
   {"beet_salad", "caesar_salad", "caprese_salad", "greek_salad", "seaweed_salad", "edamame"}),
]
for ds, cfg, split, col, skip in NOT_LEAF_SOURCES:
    try:
        d = load_dataset(ds, cfg, split=split, streaming=True).shuffle(seed=0, buffer_size=2000)
        names = d.features[col].names
        n = 0
        for i, row in enumerate(d):
            if names[row[col]] in skip: continue
            row["image"].convert("RGB").save(NL / f"{ds.split('/')[-1]}_{i}.jpg", quality=90)
            n += 1
            if n >= NOT_LEAF_PER_SOURCE: break
        print(f"{ds}: {n} images")
    except Exception as e:
        print(f"{ds}: FAILED ({type(e).__name__}: {e}); the others still count")
print("not_leaf total:", sum(1 for _ in NL.iterdir()))
""")
code("""
# Review the merged label set. Drop tiny classes; they only add noise.
MIN_IMAGES = 60
sizes = {d.name: sum(1 for _ in d.iterdir()) for d in PROC.iterdir() if d.is_dir()}
for lab, n in sizes.items():
    if n < MIN_IMAGES:
        shutil.rmtree(PROC / lab); print("dropped", lab, n)
sizes = {k: v for k, v in sizes.items() if v >= MIN_IMAGES}
by_crop = collections.defaultdict(list)
for lab, n in sorted(sizes.items()): by_crop[lab.split("___")[0]].append((lab.split("___")[1], n))
print(f"\\n{len(by_crop)} crops, {len(sizes)} classes, {sum(sizes.values())} images\\n")
for c, ds in by_crop.items(): print(f"{c:14s}", ", ".join(f"{d}({n})" for d, n in ds))
""")
md("""
Read the list above. If a folder was mapped to a strange disease name, fix it by editing `DISEASE_ALIASES` in `labels.py` (cell 3), re-running cells 3 and 4.
Odd names still work in the app: unknown diseases get a readable name, a middle risk (0.5) and general advice.
""")
md("""
## 5. Train (saved to Google Drive, so a disconnect does not lose the work)
The first cell connects your Google Drive (allow access when asked). Training writes a checkpoint to
`MyDrive/cropguard/models` after **every epoch**, plus the shrunken training images as one `images.tar`.

**If Colab disconnects:** reconnect (T4 GPU), then run only: the first cell (pip), all cells in section 1, and the two cells below.
Do **not** re-run section 4; training unpacks the images from Drive and continues from the last finished epoch.
To start a brand-new training run instead, add `--fresh` to the train command.
""")
code("""
from google.colab import drive
drive.mount("/content/drive")
OUT = "/content/drive/MyDrive/cropguard/models"
import os; os.makedirs(OUT, exist_ok=True); print("saving to", OUT, "| files there now:", os.listdir(OUT))
""")
code("""
MAX_PER_CLASS = 800     # lower = faster; higher = better for rare classes
EPOCHS = 8
!python train.py --data /content/processed --out {OUT} --cache /content/cache --epochs {EPOCHS} --max-per-class {MAX_PER_CLASS}
""")
md("## 6. Test on held-out images")
code("""
!python evaluate.py {OUT} {OUT}
from IPython.display import Image as Img, display
display(Img(f"{OUT}/confusion_matrix.png"))
""")
md("""
## 7. Download the model files
Unzip `cropguard_model.zip` and copy `model.pt`, `labels.json` and `meta.json` into your project's `models/` folder, restart the backend
(`uvicorn app.main:app --reload`) and the scan page will show an **Auto-detect** option plus every trained crop under "More crops".
`confusion_matrix.png`, `report.txt` (per-class precision, recall, F1) and the test accuracy in `meta.json` go in your project report.
""")
code("""
import shutil, json
assert Path(f"{OUT}/model.pt").exists(), "training did not finish; re-run the Train cell"
!cd {OUT} && zip -q -r /content/cropguard_model.zip model.pt labels.json meta.json confusion_matrix.png report.txt
print(json.loads(Path(f"{OUT}/meta.json").read_text()))
from google.colab import files
files.download("/content/cropguard_model.zip")
""")

nb = {"cells": cells, "metadata": {"accelerator": "GPU", "colab": {"provenance": []},
      "kernelspec": {"display_name": "Python 3", "name": "python3"}, "language_info": {"name": "python"}},
      "nbformat": 4, "nbformat_minor": 5}
(ROOT / "notebooks" / "train_colab.ipynb").write_text(json.dumps(nb, indent=1))
print("wrote notebooks/train_colab.ipynb with", len(cells), "cells")
