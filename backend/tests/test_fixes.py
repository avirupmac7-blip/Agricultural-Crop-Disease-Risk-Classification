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
