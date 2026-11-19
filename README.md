# CropGuard: Agricultural Crop Disease Risk Classification

Web app (FastAPI + React) that takes a leaf photo for **tomato, potato, rice or wheat** and returns the likely disease,
a Low/Medium/High **risk level** (value out of 100), a **leaf health score** with a five-step grade (Good to Worst), a **severity estimate**, a **Grad-CAM-style heatmap**, treatment advice
(English / हिन्दी / ಕನ್ನಡ / বাংলা, with voice output), a sourced crop disease **Guide**, scan history with trends, an outbreak map and a built-in chatbot.

## Screenshots
| Scan result (risk, health grade, severity, heatmap, advice) | Guide with sourced detail |
|---|---|
| ![Scan result](docs/scan.png) | ![Guide](docs/guide.png) |

| Scan history and risk trend | Outbreak map |
|---|---|
| ![History](docs/history.png) | ![Outbreak map](docs/map.png) |

| Chatbot in Bengali |
|---|
| ![Chatbot](docs/chat.png) |

*Screenshots are from demo mode (no trained model yet).*

## Status
| Part | State |
|---|---|
| API, risk scoring, severity, history, outbreak map, chatbot, i18n, UI | Working, API tests pass (`pytest`) |
| **Disease classifier** | **Demo mode** (colour heuristic) until you train with the Colab notebook. Demo results are flagged in the UI and API and are not real diagnoses |
| Training / evaluation / Grad-CAM (`backend/training`, `TorchPredictor`) | Written but **not yet run**, so test it on your machine |

## Run it
```bash
# backend
cd backend && pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000

# frontend (dev, in another terminal)
cd frontend && npm install && npm run dev        # http://localhost:5173

# or single server: build the UI once, then open http://localhost:8000
cd frontend && npm run build
```
Tests: `cd backend && python -m pytest`

## Train on many crops (Google Colab)
Open `notebooks/train_colab.ipynb` in Google Colab (File > Upload notebook), set the runtime to a T4 GPU, add your Kaggle token as the
Colab secrets `KAGGLE_USERNAME` and `KAGGLE_KEY`, and run all cells. It downloads PlantVillage, PlantDoc and rice, sugarcane, mango,
banana and wheat sets, merges them into `<crop>___<disease>` classes, trains MobileNetV3, tests it and downloads `cropguard_model.zip`.
Extra crops: put your own downloads in `/content/extra/<crop>/` (see the notebook).

Copy `model.pt`, `labels.json` and `meta.json` into `models/` and restart the API. Then:
- the scan page offers **Auto-detect** and lists every trained crop under **More crops**,
- crops and diseases missing from `crops.yaml` are described from `backend/app/library.yaml` (about 40 crops, 70 diseases) or fall back to a readable name, risk 0.5 and general advice,
- if you pick a crop but the model is sure it is another one, the result warns you.

Local training is also possible: `python training/prepare_dataset.py --src ... [--crop rice]` per dataset, then `python training/train.py` and `python training/evaluate.py` (needs `pip install -r requirements-train.txt`).
`notebooks/build_notebook.py` regenerates the notebook from the training scripts.

## Add a crop or disease
Edit `backend/app/crops.yaml` only: name (en/hi/kn), `base_risk`, `peak_stages`, advice. No code changes.

## How risk is computed
`risk = base_risk × stage_factor × (0.6 + 0.8 × severity) × (0.7 + 0.3 × confidence)`; `stage_factor` is 1.25 when the
disease is at a peak-damage growth stage, 0.85 otherwise. Levels: <0.35 low, <0.65 medium, otherwise high.
Severity is the share of leaf pixels that are not healthy green (colour segmentation, so it is an estimate).

## Known limits
- Hindi/Kannada/Bengali text needs review by a native speaker. Kannada voice depends on the voices installed in the browser.
- Outbreak map uses real scans you submit with location; "Load sample outbreak data" adds clearly fake demo points.
- Trained models on lab-style datasets (PlantVillage) drop in accuracy on real field photos.
- Treatment advice is general guidance, not a substitute for an agronomist.

## Layout
`backend/app` API · `backend/training` data prep/train/eval · `frontend/src` React UI · `models/` weights · `data/` datasets + SQLite
