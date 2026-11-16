"""Turns dataset folder names into model labels of the form  <crop>___<disease>.
Used by prepare_dataset.py and copied into the Colab notebook, so keep it free of project imports.

  parse("Tomato___Early_blight")                      -> "tomato___early_blight"
  parse("Corn_(maize)___Common_rust_")                -> "maize___common_rust"
  parse("RedRot", default_crop="sugarcane")           -> "sugarcane___red_rot"
  parse("anthracnose", parents=["Cashew", "train"])   -> "cashew___anthracnose"
"""
import re

CROP_ALIASES = {
    "corn_maize": "maize", "corn": "maize", "maize": "maize",
    "pepper_bell": "bell_pepper", "bell_pepper": "bell_pepper", "capsicum": "bell_pepper",
    "cherry_including_sour": "cherry", "cherry": "cherry",
    "soyabean": "soybean", "soybean": "soybean", "paddy": "rice", "rice": "rice",
    "chili": "chilli", "chilli": "chilli", "chillies": "chilli",
    "sugar_cane": "sugarcane", "sugarcane": "sugarcane", "eggplant": "brinjal", "brinjal": "brinjal",
    "peanut": "groundnut", "groundnut": "groundnut", "ladyfinger": "okra", "okra": "okra",
    "grapes": "grape", "grape": "grape", "beans": "bean", "bean": "bean",
}
for _c in ("tomato potato wheat apple peach orange citrus lemon strawberry blueberry raspberry squash cotton mango "
           "banana cassava cashew coffee tea cucumber guava papaya jackfruit pomegranate onion coconut mustard sunflower").split():
    CROP_ALIASES[_c] = _c
_CROPS_BY_LENGTH = sorted(CROP_ALIASES, key=len, reverse=True)

DISEASE_ALIASES = {
    "": "healthy", "healthy": "healthy", "normal": "healthy", "fresh": "healthy", "good": "healthy",
    "blast": "leaf_blast", "rice_blast": "leaf_blast", "leafblast": "leaf_blast", "neckblast": "neck_blast",
    "bacterialblight": "bacterial_leaf_blight", "bacterial_leaf_blight": "bacterial_leaf_blight", "blb": "bacterial_leaf_blight",
    "bacterialleafblight": "bacterial_leaf_blight", "brownspot": "brown_spot", "leafsmut": "leaf_smut", "leafscald": "leaf_scald",
    "sheathblight": "sheath_blight", "tungro_virus": "tungro", "rice_tungro": "tungro",
    "brown_rust": "leaf_rust", "leafrust": "leaf_rust", "yellow_rust": "stripe_rust", "striperust": "stripe_rust",
    "strip_rust": "stripe_rust", "black_rust": "stem_rust", "septoria_leaf_blotch": "septoria", "mildew": "powdery_mildew",
    "scab": "scab", "apple_scab": "apple_scab", "esca_black_measles": "black_measles", "esca": "black_measles",
    "leaf_blight_isariopsis_leaf_spot": "leaf_blight", "haunglongbing_citrus_greening": "citrus_greening",
    "huanglongbing": "citrus_greening", "cercospora_leaf_spot_gray_leaf_spot": "gray_leaf_spot", "gray_spot": "gray_leaf_spot",
    "grey_leaf_spot": "gray_leaf_spot", "spider_mites_two_spotted_spider_mite": "spider_mites", "two_spotted_spider_mites": "spider_mites",
    "spider_mite": "spider_mites", "yellow_leaf_curl_virus": "yellow_leaf_curl_virus", "yellow_virus": "yellow_leaf_curl_virus",
    "curl_virus": "leaf_curl", "leaf_curl_virus": "leaf_curl", "curl": "leaf_curl", "mosaic": "mosaic_virus", "mosaic_virus": "mosaic_virus",
    "redrot": "red_rot", "yellow": "yellow_leaf_disease", "yellow_disease": "yellow_leaf_disease", "yld": "yellow_leaf_disease",
    "dieback": "die_back", "sooty_mold": "sooty_mould", "powdery": "powdery_mildew", "army_worm": "fall_armyworm",
    "armyworm": "fall_armyworm", "aphid": "aphids", "mite": "spider_mites", "leaf_blotch": "leaf_spot",
    "northern_corn_leaf_blight": "northern_leaf_blight", "fussarium_wilt": "fusarium_wilt",
}
SKIP = {"train", "test", "val", "valid", "validation", "images", "image", "data", "dataset", "all", "original", "augmented"}
KNOWN = {"healthy", "early_blight", "late_blight", "leaf_mold", "bacterial_spot", "septoria_leaf_spot", "target_spot",
         "black_rot", "common_rust", "powdery_mildew", "leaf_blight", "leaf_spot", "rust", "anthracnose", "mosaic_virus",
         "yellow_leaf_curl_virus", "leaf_scorch", "leaf_curl", "leaf_miner", "leaf_beetle", "gray_leaf_spot", "brown_spot"}
KNOWN |= set(DISEASE_ALIASES.values())
KNOWN |= {"apple_scab"}


def norm(s: str) -> str:
    s = re.sub(r"([a-z])([A-Z])", r"\1_\2", s)            # RedRot -> Red_Rot
    return re.sub(r"_+", "_", re.sub(r"[^a-z0-9]+", "_", s.lower())).strip("_")


def _crop_prefix(n: str):
    for alias in _CROPS_BY_LENGTH:
        if n == alias or n.startswith(alias + "_"):
            return CROP_ALIASES[alias], n[len(alias):].strip("_")
    return None, n


def _disease(rest: str, crop: str) -> str:
    for alias in _CROPS_BY_LENGTH:                        # "Tomato___Tomato_mosaic_virus" repeats the crop
        if rest not in KNOWN and CROP_ALIASES[alias] == crop and (rest == alias or rest.startswith(alias + "_")):
            rest = rest[len(alias):].strip("_")
            break
    rest = re.sub(r"_(leaf|leaves|disease|diseased)$", "", rest)
    if rest in ("leaf", "leaves"):
        rest = ""
    for alias in _CROPS_BY_LENGTH:                        # "Healthy_Rice_Leaf" -> healthy
        if CROP_ALIASES[alias] == crop and rest.endswith("_" + alias):
            rest = rest[: -len(alias) - 1]
            break
    rest = DISEASE_ALIASES.get(rest, rest)
    if rest not in KNOWN and rest.startswith("leaf_"):   # PlantDoc: "Tomato leaf bacterial spot"
        short = DISEASE_ALIASES.get(rest[5:], rest[5:])
        if short in KNOWN:
            rest = short
    return rest


def parse(folder: str, default_crop: str | None = None, parents=()) -> str | None:
    """Label for a folder of images, or None when no crop can be worked out."""
    n = norm(folder)
    if n in SKIP:
        return None
    crop, rest = _crop_prefix(n)
    if not crop:
        for p in parents:                                 # nearest parent folder first
            crop = _crop_prefix(norm(p))[0]
            if crop:
                break
        crop = crop or default_crop
        rest = n
    if not crop:
        return None
    return f"{crop}___{_disease(rest, crop)}"
