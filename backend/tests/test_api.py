import io, os, tempfile
os.environ["DB_PATH"] = os.path.join(tempfile.mkdtemp(), "t.db")
os.environ["MODEL_DIR"] = tempfile.mkdtemp()          # empty -> demo mode
import numpy as np
from PIL import Image, ImageDraw
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def leaf(spots=0, size=300) -> bytes:
    im = Image.new("RGB", (size, size), (245, 245, 245))
    d = ImageDraw.Draw(im)
    d.ellipse((40, 30, size - 40, size - 30), fill=(40, 140, 50))
    rng = np.random.default_rng(1)
    for _ in range(spots):
        x, y = rng.integers(80, size - 80, 2)
        d.ellipse((x, y, x + 28, y + 28), fill=(120, 70, 30))
    b = io.BytesIO(); im.save(b, "PNG"); return b.getvalue()


def post(img, crop="tomato", **kw):
    return client.post("/api/predict", files={"file": ("l.png", img, "image/png")}, data={"crop": crop, **kw})


def test_health_and_crops():
    assert client.get("/api/health").json()["ok"]
    c = client.get("/api/crops").json()
    assert set(c["crops"]) == {"tomato", "potato", "rice", "wheat"}


def test_healthy_leaf_is_low_risk():
    r = post(leaf(0)); assert r.status_code == 200
    j = r.json()
    assert j["disease"] == "healthy" and j["risk"]["level"] == "low" and j["demo_mode"]


def test_diseased_leaf_has_severity_and_heatmap():
    j = post(leaf(12), crop="potato", stage="flowering").json()
    assert j["disease"] != "healthy" and j["severity"]["fraction"] > 0.04 and len(j["heatmap_png_b64"]) > 100


def test_stage_changes_risk():
    img = leaf(12)
    peak = post(img, crop="potato", stage="flowering").json()
    off = post(img, crop="potato", stage="seedling").json()
    assert peak["disease"] == off["disease"] != "healthy"
    assert peak["risk"]["score"] > off["risk"]["score"]


def test_rejects_bad_input():
    assert post(b"not an image").status_code == 400
    assert post(leaf(0), crop="banana").status_code == 400
    blank = io.BytesIO(); Image.new("RGB", (100, 100), (250, 250, 250)).save(blank, "PNG")
    assert post(blank.getvalue()).status_code == 422


def test_history_and_outbreaks():
    post(leaf(12), field="North plot", lat=12.97, lon=77.59)
    assert client.get("/api/history", params={"field": "North plot"}).json()["scans"]
    assert client.post("/api/outbreaks/seed").json()["added"] > 0
    assert client.get("/api/outbreaks").json()["clusters"]


def test_chatbot_languages():
    for lang, q in [("en", "tomato late blight treatment"), ("hi", "टमाटर पछेती झुलसा"), ("kn", "ಟೊಮೆಟೊ ತಡವಾದ ಅಂಗಮಾರಿ")]:
        r = client.post("/api/chat", json={"message": q, "lang": lang}).json()["reply"]
        assert len(r) > 30, (lang, r)
    r = client.post("/api/chat", json={"message": "rice leaf blast risk"}).json()["reply"]
    assert "85/100" in r
