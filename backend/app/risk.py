"""Crop-stage-aware risk scoring."""
from . import registry

PEAK_BOOST = 1.25      # disease is at a stage where it does most damage
OFF_PEAK = 0.85


def stage_factor(crop: str, disease_key: str, stage: str | None) -> float:
    d = registry.disease(crop, disease_key)
    peaks = d.get("peak_stages")
    if not stage or not peaks:
        return 1.0
    return PEAK_BOOST if stage in peaks else OFF_PEAK


def score(crop: str, disease_key: str, severity: float, confidence: float, stage: str | None) -> dict:
    """risk = base_risk * stage_factor * (0.6 + 0.8*severity), scaled down when the model is unsure.
    Healthy leaves keep a small floor score. severity is 0-1 (fraction of leaf area affected)."""
    base = registry.disease(crop, disease_key)["base_risk"]
    if disease_key == "healthy":
        s = base
    else:
        sf = stage_factor(crop, disease_key, stage)
        s = base * sf * (0.6 + 0.8 * severity)
        s *= 0.7 + 0.3 * confidence
    s = max(0.0, min(1.0, s))
    level = "low" if s < 0.35 else "medium" if s < 0.65 else "high"
    return {"score": round(s, 3), "level": level,
            "stage_factor": 1.0 if disease_key == "healthy" else stage_factor(crop, disease_key, stage)}
