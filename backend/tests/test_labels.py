import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "training"))
from labels import parse

CASES = [
    (("Tomato___Early_blight",), "tomato___early_blight"),
    (("Apple___Apple_scab",), "apple___apple_scab"),
    (("Tomato___Tomato_mosaic_virus",), "tomato___mosaic_virus"),
    (("Healthy_Rice_Leaf", "rice"), "rice___healthy"),
    (("RedRot", "sugarcane"), "sugarcane___red_rot"),
    (("anthracnose", None, ["Cashew", "train"]), "cashew___anthracnose"),
]


def test_parse():
    for args, want in CASES:
        assert parse(*args) == want, (args, parse(*args))


def test_train_folder_is_skipped():
    assert parse("train") is None
