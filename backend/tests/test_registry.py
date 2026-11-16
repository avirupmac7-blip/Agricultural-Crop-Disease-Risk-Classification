import json
from app import registry


def test_trained_labels_register_new_crops(tmp_path, monkeypatch):
    labels = ["tomato___healthy", "tomato___late_blight", "mango___anthracnose", "mango___healthy",
              "dragonfruit___stem_canker", "apple___apple_scab"]
    (tmp_path / "labels.json").write_text(json.dumps(labels))
    monkeypatch.setenv("MODEL_DIR", str(tmp_path))
    registry.reload()
    try:
        c = registry.crops()
        assert {"mango", "dragonfruit", "apple"} <= set(c)
        assert c["mango"]["name"]["hi"] == "आम"                          # from library
        assert c["mango"]["diseases"]["anthracnose"]["base_risk"] > 0.5
        d = c["dragonfruit"]["diseases"]["stem_canker"]                    # not in library: fallbacks
        assert d["name"]["en"] == "Stem Canker" and d["base_risk"] == 0.5 and d["advice"]["en"]
        assert "late_blight" in c["tomato"]["diseases"] and "hi" in c["tomato"]["name"]  # curated entry kept
    finally:
        monkeypatch.delenv("MODEL_DIR"); registry.reload()
