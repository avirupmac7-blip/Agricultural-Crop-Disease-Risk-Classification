from functools import lru_cache
from pathlib import Path
import yaml
import time
from starlette.concurrency import run_in_threadpool
from fastapi import FastAPI, File, Form, UploadFile, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from . import registry, vision, risk, db, chatbot, weather, field_conditions, affected
from .predictor import get_predictor

app = FastAPI(title="Crop Disease Risk Classification API")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
MAX_BYTES = 8 * 1024 * 1024


@app.get("/api/health")
def health():
    return {"ok": True, "mode": get_predictor().mode}


GENERAL_SOURCES = [
    {"title": "FAO: guidance on integrated pest management for major crop pests and diseases",
     "url": "https://www.fao.org/pest-and-pesticide-management/news/detail/en/c/1737644"},
]


@lru_cache(maxsize=1)
def _guide_texts() -> dict:
    with open(Path(__file__).parent / "guide.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


@app.get("/api/guide")
def guide():
    """Text guidance for every crop and disease the app knows, with the official/open sources it should be checked against."""
    out = {}
    for c, cd in registry.crops().items():
        out[c] = {"name": cd["name"], "sources": cd.get("sources", []),
                  "diseases": {k: {"name": d["name"], "advice": d["advice"], "base_risk": d["base_risk"],
                                   "peak_stages": d.get("peak_stages", []),
                                   "guide": _guide_texts().get(f"{c}/{k}")}
                               for k, d in cd["diseases"].items() if k != "healthy"}}
    return {"crops": out, "general_sources": GENERAL_SOURCES}


@app.get("/api/crops")
def get_crops():
    out = {}
    for c, cd in registry.crops().items():
        out[c] = {"name": cd["name"],
                  "diseases": {k: {"name": d["name"], "base_risk": d["base_risk"]} for k, d in cd["diseases"].items()}}
    return {"crops": out, "stages": registry.stages(), "mode": get_predictor().mode}


@app.post("/api/predict")
async def predict(file: UploadFile = File(...), crop: str | None = Form(None), stage: str | None = Form(None),
                  field: str = Form(""), lat: float | None = Form(None), lon: float | None = Form(None),
                  lang: str = Form("en"), soil_moisture: str | None = Form(None),
                  soil_ph: float | None = Form(None), soil_type: str | None = Form(None)):
    soil_moisture, soil_type = soil_moisture or None, soil_type or None
    if soil_moisture and soil_moisture not in field_conditions.SOIL_MOISTURE:
        raise HTTPException(400, f"Unknown soil moisture. Choose from {field_conditions.SOIL_MOISTURE}")
    if soil_type and soil_type not in field_conditions.SOIL_TYPES:
        raise HTTPException(400, f"Unknown soil type. Choose from {field_conditions.SOIL_TYPES}")
    if soil_ph is not None and not 3.0 <= soil_ph <= 11.0:
        raise HTTPException(400, "Soil pH should be between 3 and 11")
    if crop in ("", "auto"):
        crop = None
    crop_given = crop is not None
    if crop and crop not in registry.crops():
        raise HTTPException(400, f"Unknown crop '{crop}'. Choose from {list(registry.crops())}")
    if stage and stage not in registry.stages():
        raise HTTPException(400, f"Unknown stage '{stage}'. Choose from {registry.stages()}")
    raw = await file.read()
    if len(raw) > MAX_BYTES:
        raise HTTPException(413, "Image too large (max 8 MB)")
    try:
        img = vision.load_image(raw)
    except Exception:
        raise HTTPException(400, "Could not read this file as an image")
    an = vision.analyse(img)
    if not an["leaf_found"]:
        raise HTTPException(422, "No leaf detected. Retake the photo with the leaf filling the frame in good light.")
    pred = get_predictor()
    if crop is None and pred.mode != "trained":
        raise HTTPException(400, "Auto-detect needs a trained model (see notebooks/train_colab.ipynb). Pick a crop for now.")
    res = pred.predict(img, crop, an)
    crop = res.get("crop", crop)
    disease_key = res["disease"]
    sev = an["severity"] if disease_key != "healthy" else min(an["severity"], 0.03)
    r = risk.score(crop, disease_key, sev, res["confidence"], stage)
    d = registry.disease(crop, disease_key)
    ood = bool(res.get("ood", False))
    # An out-of-distribution photo gives no trustworthy disease, so it is not saved to History or the outbreak map.
    scan_id = None if ood else db.add_scan(ts=time.time(), field=field.strip(), crop=crop, stage=stage, disease=disease_key,
                          confidence=res["confidence"], severity=sev, risk_score=r["score"], risk_level=r["level"],
                          lat=lat, lon=lon, demo=int(pred.mode == "demo" or bool(res.get("fallback_demo"))))
    wx = await run_in_threadpool(weather.fetch, lat, lon) if lat is not None and lon is not None else None
    conditions = {"weather": wx,
                  "weather_notes": field_conditions.weather_notes(crop, disease_key, wx),
                  "soil_notes": field_conditions.soil_notes(crop, soil_moisture, soil_ph, soil_type),
                  "weather_requested": lat is not None and lon is not None}
    top = sorted(res["probs"].items(), key=lambda kv: -kv[1])[:3]
    top3 = []
    for k, v in top:
        c, dk = k.split("___", 1) if "___" in k else (crop, k)
        top3.append({"crop": c, "disease": dk, "name": registry.disease(c, dk)["name"], "prob": round(v, 3)})
    return {
        "id": scan_id, "mode": pred.mode, "demo_mode": pred.mode == "demo" or bool(res.get("fallback_demo")), "crop": crop, "stage": stage,
        "disease": disease_key, "disease_name": d["name"], "advice": d["advice"],
        "confidence": round(res["confidence"], 3),
        "low_confidence": res["confidence"] < 0.5,
        "ood": ood, "ood_score": res.get("ood_score"), "not_leaf": bool(res.get("not_leaf", False)), "saved": scan_id is not None,
        "conditions": conditions,
        "top3": top3, "crop_name": registry.crops()[crop]["name"], "auto_detected": res.get("crop") is not None and not crop_given,
        "detected_crop": res.get("detected_crop"),
        "severity": {"fraction": round(sev, 3), "label": vision.severity_label(sev)},
        "risk": r,
        "heatmap_png_b64": vision.heat_to_overlay_b64(img, res["heat"]),
        "affected": affected.affected_regions(img, an["leaf_mask"], an["lesion_mask"]),
    }


@app.get("/api/history")
def history(field: str | None = None):
    return {"scans": db.history(field), "fields": db.fields()}


@app.get("/api/outbreaks")
def outbreaks(days: int = 30):
    return {"clusters": db.outbreaks(days)}


@app.post("/api/outbreaks/seed")
def seed():
    return {"added": db.seed_sample_outbreaks(), "note": "Sample data for demos, not real reports"}


class ChatIn(BaseModel):
    message: str
    lang: str = "en"
    context: dict | None = None


@app.post("/api/chat")
def chat(body: ChatIn):
    return {"reply": chatbot.reply(body.message, body.lang, body.context)}


# Serve the built React app (frontend/dist) from the same server, if it has been built.
from pathlib import Path as _P
from fastapi.staticfiles import StaticFiles as _SF
_dist = _P(__file__).resolve().parents[2] / "frontend" / "dist"
if _dist.exists():
    app.mount("/", _SF(directory=_dist, html=True), name="web")
