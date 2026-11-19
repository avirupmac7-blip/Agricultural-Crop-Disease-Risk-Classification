"""Turns weather and soil inputs into short notes, each tied to a source. The notes are returned as
codes plus parameters so the frontend can show them in the user's language. Nothing here changes the risk score."""
from functools import lru_cache
from pathlib import Path
import yaml

SOIL_MOISTURE = ("dry", "moist", "waterlogged")
SOIL_TYPES = ("sandy", "sandy_loam", "loam", "clay_loam", "clay")


@lru_cache(maxsize=1)
def _data() -> dict:
    with open(Path(__file__).parent / "conditions.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)


def _note(code: str, source: dict | None = None, **params) -> dict:
    return {"code": code, "params": params, "source": source}


def weather_notes(crop: str, disease: str, wx: dict | None) -> list[dict]:
    if not wx:
        return []
    notes = [_note("wx_summary", **wx)]
    c = _data()["disease_weather"].get(f"{crop}/{disease}")
    if not c:
        return notes
    src = c["source"]
    if "temp_c" in c:
        lo, hi = c["temp_c"]
        notes.append(_note("cond_temp_in" if lo <= wx["temp_c"] <= hi else "cond_temp_out", src, temp=wx["temp_c"], lo=lo, hi=hi))
    if "humidity_min" in c:
        notes.append(_note("cond_rh_in" if wx["humidity"] >= c["humidity_min"] else "cond_rh_out", src, rh=wx["humidity"], min=c["humidity_min"]))
    if c.get("wet"):
        notes.append(_note("cond_wet", src, past=wx["rain_past3_mm"], nxt=wx["rain_next3_mm"]))
    if c.get("wind"):
        notes.append(_note("cond_wind", src, wind=wx["wind_kmh"]))
    return notes


def soil_notes(crop: str, moisture: str | None, ph: float | None, soil_type: str | None) -> list[dict]:
    s = _data()["crop_soil"].get(crop)
    if not s:
        return [_note("soil_no_data")] if (moisture or ph is not None or soil_type) else []
    src, notes = s["source"], []
    if ph is not None:
        if "ph" in s:
            lo, hi = s["ph"]
            code = "soil_ph_low" if ph < lo else "soil_ph_high" if ph > hi else "soil_ph_in"
            notes.append(_note(code, src, ph=ph, lo=lo, hi=hi))
        else:
            notes.append(_note("soil_ph_none"))
    if soil_type and "best_types" in s:
        best = s["best_types"]
        notes.append(_note("soil_type_best" if soil_type in best else "soil_type_other", src, type=soil_type, best=best))
    if moisture == "waterlogged" and s.get("drainage") == "well":
        notes.append(_note("soil_wet_bad", src))
    elif moisture == "waterlogged" and s.get("drainage") == "submerged":
        notes.append(_note("soil_wet_rice", src))
    return notes
