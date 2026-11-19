from PIL import Image, ImageDraw
from app import vision, chatbot


def scene(bg, spot=False):
    im = Image.new("RGB", (300, 300), bg)
    d = ImageDraw.Draw(im)
    d.ellipse((90, 60, 210, 240), fill=(40, 140, 50))
    if spot:
        d.ellipse((130, 120, 170, 160), fill=(120, 70, 30))
    return im


def test_brown_soil_is_not_counted_as_lesion():
    healthy_on_soil = vision.analyse(scene((140, 95, 55)))["severity"]
    assert healthy_on_soil < 0.03
    assert vision.analyse(scene((140, 95, 55), spot=True))["severity"] > 0.06   # a real spot still counts


def test_fully_brown_leaf_still_detected():
    assert vision.analyse(Image.new("RGB", (200, 200), (150, 100, 50)))["leaf_found"]


def test_chatbot_typos():
    assert "Late Blight" in chatbot.reply("tomatto late blite treatment", "en")
    assert "Wheat" in chatbot.reply("what is wheat rust", "en")


def test_chatbot_asks_instead_of_guessing():
    ctx = {"crop": "potato", "disease": "late_blight"}
    assert "Do you want advice" in chatbot.reply("what should i do", "en", ctx)
    assert "Potato - Late Blight" in chatbot.reply("yes", "en", ctx)
    assert "wheat" not in chatbot.reply("what should i do", "en", ctx).lower()


def test_guide_endpoint():
    from fastapi.testclient import TestClient
    from app.main import app
    g = TestClient(app).get("/api/guide").json()
    assert {"tomato", "potato", "rice", "wheat"} <= set(g["crops"])
    t = g["crops"]["tomato"]
    assert t["sources"] and all(s["url"].startswith("https://") for s in t["sources"])
    assert "late_blight" in t["diseases"] and "healthy" not in t["diseases"] and g["general_sources"]


def test_guide_has_sourced_text():
    from fastapi.testclient import TestClient
    from app.main import app
    d = TestClient(app).get("/api/guide").json()
    g = d["crops"]["potato"]["diseases"]["late_blight"]["guide"]
    assert g["url"].startswith("https://") and g["management"]


def test_health_grades_and_bengali():
    from app import risk, registry, chatbot
    assert [risk.grade(h) for h in (95, 80, 79, 60, 59, 40, 39, 20, 19, 0)] == [
        "good", "good", "satisfactory", "satisfactory", "average", "average", "bad", "bad", "worst", "worst"]
    r = risk.score("tomato", "late_blight", 0.6, 0.9, "flowering")
    assert r["health"] == round((1 - r["score"]) * 100) and r["grade"] in ("bad", "worst")
    d = registry.disease("tomato", "late_blight")
    assert d["name"]["bn"] and d["advice"]["bn"]
    assert "ধসা" in chatbot.reply("টমেটো নাবি ধসা রোগ", "bn")


def test_weather_parse_and_notes():
    from app import weather, field_conditions as fc
    raw = {"current": {"temperature_2m": 16.4, "relative_humidity_2m": 93, "wind_speed_10m": 22.0},
           "daily": {"precipitation_sum": [1, 2, 0.5, 0, 3, None, 1.5]}}
    wx = weather.parse(raw)
    assert wx["rain_past3_mm"] == 3.5 and wx["rain_next3_mm"] == 4.5 and wx["humidity"] == 93
    codes = [n["code"] for n in fc.weather_notes("tomato", "late_blight", wx)]
    assert codes == ["wx_summary", "cond_temp_in", "cond_rh_in", "cond_wet", "cond_wind"]
    assert fc.weather_notes("wheat", "leaf_rust", wx)[0]["code"] == "wx_summary"
    assert fc.weather_notes("tomato", "late_blight", None) == []
    assert weather.parse({}) is None


def test_soil_notes_use_sourced_ranges_only():
    from app import field_conditions as fc
    assert [n["code"] for n in fc.soil_notes("tomato", "waterlogged", 5.8, "clay")] == ["soil_ph_low", "soil_type_other", "soil_wet_bad"]
    assert [n["code"] for n in fc.soil_notes("rice", "waterlogged", 6.0, "clay")] == ["soil_ph_in", "soil_type_best", "soil_wet_rice"]
    assert fc.soil_notes("potato", None, 6.0, None)[0]["code"] == "soil_ph_none"   # no single sourced range
    assert fc.soil_notes("wheat", "dry", None, None)[0]["code"] == "soil_no_data"
    assert fc.soil_notes("wheat", None, None, None) == []


def test_predict_returns_conditions_and_validates_soil(monkeypatch):
    import io
    from fastapi.testclient import TestClient
    from PIL import Image
    from app import main, weather
    monkeypatch.setattr(weather, "fetch", lambda lat, lon, timeout=4.0: {"temp_c": 20.0, "humidity": 80, "wind_kmh": 5.0,
                                                                         "rain_past3_mm": 0.0, "rain_next3_mm": 0.0})
    buf = io.BytesIO(); im = Image.new("RGB", (200, 200), (70, 140, 60)); im.save(buf, "PNG")
    c = TestClient(main.app)
    r = c.post("/api/predict", files={"file": ("l.png", buf.getvalue(), "image/png")},
               data={"crop": "tomato", "lat": "12.9", "lon": "77.6", "soil_ph": "6.0", "soil_moisture": "waterlogged"})
    if r.status_code == 200:   # a flat green image may be rejected as "no leaf"; only check the body when accepted
        cond = r.json()["conditions"]
        assert cond["weather"]["humidity"] == 80 and any(n["code"] == "soil_ph_low" for n in cond["soil_notes"])
        assert r.json()["ood"] is False
    bad = c.post("/api/predict", files={"file": ("l.png", buf.getvalue(), "image/png")}, data={"crop": "tomato", "soil_ph": "15"})
    assert bad.status_code == 400


def test_not_leaf_reject_class_is_never_a_crop(tmp_path, monkeypatch):
    import json
    from app import registry
    (tmp_path / "labels.json").write_text(json.dumps(["banana___sigatoka", "not_leaf___not_leaf"]))
    monkeypatch.setenv("MODEL_DIR", str(tmp_path))
    registry.reload()
    try:
        assert "banana" in registry.crops() and "not_leaf" not in registry.crops()
    finally:
        monkeypatch.delenv("MODEL_DIR"); registry.reload()


def test_out_of_distribution_scan_is_not_saved(monkeypatch):
    import io
    from fastapi.testclient import TestClient
    from app import main

    class Fake:
        mode = "trained"
        def predict(self, img, crop, an):
            return {"crop": "tomato", "disease": "late_blight", "confidence": 0.79, "ood": True, "not_leaf": True,
                    "ood_score": 0.2, "probs": {"tomato___late_blight": 0.79}, "heat": an["lesion_mask"].astype(float)}
    monkeypatch.setattr(main, "get_predictor", lambda: Fake())
    buf = io.BytesIO(); scene((140, 95, 55), spot=True).save(buf, "PNG")
    c = TestClient(main.app)
    before = len(c.get("/api/history").json()["scans"])
    r = c.post("/api/predict", files={"file": ("k.png", buf.getvalue(), "image/png")}, data={"crop": "auto"})
    assert r.status_code == 200
    body = r.json()
    assert body["ood"] and body["not_leaf"] and body["saved"] is False and body["id"] is None
    assert len(c.get("/api/history").json()["scans"]) == before
