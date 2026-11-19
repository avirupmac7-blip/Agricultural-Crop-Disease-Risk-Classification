"""Crop/disease registry.
 * crops.yaml  - hand-written, curated crops (tomato, potato, rice, wheat) with their own advice.
 * library.yaml - names, risk and advice for ~40 crops / ~70 diseases, used for ANY label the trained
   model knows (models/labels.json, "<crop>___<disease>"). Unknown pieces fall back to a readable
   English name, risk 0.5 and general advice, so a newly trained crop works without editing YAML."""
import json, os
from functools import lru_cache
from pathlib import Path
import yaml

HERE = Path(__file__).parent
REGISTRY_PATH = HERE / "crops.yaml"
LIBRARY_PATH = HERE / "library.yaml"
LANGS = ("en", "hi", "kn", "bn")


def _model_dir() -> Path:
    return Path(os.environ.get("MODEL_DIR", HERE.resolve().parents[1] / "models"))


def _pretty(key: str) -> str:
    return key.replace("_", " ").strip().title()


def _trained_labels() -> list[str]:
    p = _model_dir() / "labels.json"
    try:
        # "not_leaf___..." is a reject class (photos that are not leaves), not a crop
        return [l for l in json.loads(p.read_text()) if "___" in l and not l.startswith("not_leaf___")]
    except Exception:
        return []


@lru_cache(maxsize=1)
def library() -> dict:
    with open(LIBRARY_PATH, encoding="utf-8") as f:
        return yaml.safe_load(f)


@lru_cache(maxsize=1)
def load() -> dict:
    with open(REGISTRY_PATH, encoding="utf-8") as f:
        reg = yaml.safe_load(f)
    lib = library()
    for label in _trained_labels():
        crop, dis = label.split("___", 1)
        c = reg["crops"].setdefault(crop, {"name": lib["crop_names"].get(crop) or {"en": _pretty(crop)}, "diseases": {}})
        if dis in c["diseases"]:
            continue
        info = lib["diseases"].get(dis, {})
        kind = info.get("kind", "healthy" if dis == "healthy" else "unknown")
        c["diseases"][dis] = {
            "name": info.get("name") or {"en": _pretty(dis)},
            "base_risk": info.get("risk", 0.05 if dis == "healthy" else 0.5),
            "peak_stages": info.get("peak", []),
            "advice": lib["advice"].get(kind) or lib["advice"]["unknown"],
        }
    return reg


def reload():
    load.cache_clear()


def crops() -> dict:
    return load()["crops"]


def stages() -> list[str]:
    return load()["stages"]


def disease(crop: str, key: str) -> dict:
    return crops()[crop]["diseases"][key]


def label_list() -> list[str]:
    """Every '<crop>___<disease>' label the registry knows (sorted: stable class order)."""
    return sorted(f"{c}___{d}" for c, cd in crops().items() for d in cd["diseases"])


def pick(d: dict, lang: str) -> str:
    return d.get(lang) or d["en"]
