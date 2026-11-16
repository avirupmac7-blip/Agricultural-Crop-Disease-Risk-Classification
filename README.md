# CropGuard: Agricultural Crop Disease Risk Classification

Web app (FastAPI + React) that takes a leaf photo for **tomato, potato, rice or wheat** and returns the likely disease,
a Low/Medium/High **risk level**, a **severity estimate**, a **Grad-CAM-style heatmap**, treatment advice
(English / हिन्दी / ಕನ್ನಡ, with voice output), scan history with trends, an outbreak map and a built-in chatbot.

## Screenshots
| Scan result (risk, severity, heatmap, advice) | Scan history and risk trend |
|---|---|
| ![Scan result](docs/scan.png) | ![History](docs/history.png) |

| Outbreak map | Chatbot |
|---|---|
| ![Outbreak map](docs/map.png) | ![Chatbot](docs/chat.png) |

*Screenshots are from demo mode (no trained model yet).*

## Status
| Part | State |
|---|---|
| API, risk scoring, severity, history, outbreak map, chatbot, i18n, UI | Working, API tests pass (`pytest`) |
| **Disease classifier** | **Demo mode** (colour heuristic) until you train on Kaggle data. Demo results are flagged in the UI and API and are not real diagnoses |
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

## Plug in the Kaggle datasets (later step)
1. Download datasets into `data/raw/` (e.g. PlantVillage for tomato/potato; a rice-leaf and a wheat-disease dataset).
2. Map folders to the registry labels (`<crop>___<disease>`):
   ```bash
   cd backend
   python training/prepare_dataset.py --src ../data/raw/plantvillage
   python training/prepare_dataset.py --src ../data/raw/rice --crop rice
   python training/prepare_dataset.py --src ../data/raw/x --map "Brown spot=rice___brown_spot"   # explicit overrides
   ```
   Unmatched folders are listed; add an alias in `prepare_dataset.py` or use `--map`.
3. Train and evaluate (needs `pip install -r requirements-train.txt`):
   ```bash
   python training/train.py --epochs 8
   python training/evaluate.py          # report + docs/confusion_matrix.png
   ```
   This writes `models/model.pt`, `labels.json`, `meta.json`. Restart the API and it switches to **trained** mode
   automatically. Crops missing from the training data still fall back to demo mode (flagged).

## Add a crop or disease
Edit `backend/app/crops.yaml` only: name (en/hi/kn), `base_risk`, `peak_stages`, advice. No code changes.

## How risk is computed
`risk = base_risk × stage_factor × (0.6 + 0.8 × severity) × (0.7 + 0.3 × confidence)`; `stage_factor` is 1.25 when the
disease is at a peak-damage growth stage, 0.85 otherwise. Levels: <0.35 low, <0.65 medium, otherwise high.
Severity is the share of leaf pixels that are not healthy green (colour segmentation, so it is an estimate).

## Known limits
- Hindi/Kannada text needs review by a native speaker. Kannada voice depends on the voices installed in the browser.
- Outbreak map uses real scans you submit with location; "Load sample outbreak data" adds clearly fake demo points.
- Trained models on lab-style datasets (PlantVillage) drop in accuracy on real field photos.
- Treatment advice is general guidance, not a substitute for an agronomist.

## Layout
`backend/app` API · `backend/training` data prep/train/eval · `frontend/src` React UI · `models/` weights · `data/` datasets + SQLite
