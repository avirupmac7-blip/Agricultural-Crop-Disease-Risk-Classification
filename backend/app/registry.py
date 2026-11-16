"""Loads crops.yaml: the single source of truth for crops, diseases, risk and translations."""
from functools import lru_cache
from pathlib import Path
import yaml

REGISTRY_PATH = Path(__file__).parent / "crops.yaml"
LANGS = ("en", "hi", "kn")


@lru_cache(maxsize=1)
def load() -> dict:
    with open(REGISTRY_PATH, encoding="utf-8") as f:
        return yaml.safe_load(f)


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
