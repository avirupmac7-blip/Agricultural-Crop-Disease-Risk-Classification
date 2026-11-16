"""SQLite storage for scan history and outbreak reports."""
import os, sqlite3, time, random
from pathlib import Path

DB_PATH = Path(os.environ.get("DB_PATH", Path(__file__).resolve().parents[2] / "data" / "app.db"))


def conn():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(DB_PATH)
    c.row_factory = sqlite3.Row
    c.execute("""CREATE TABLE IF NOT EXISTS scans(
        id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, field TEXT, crop TEXT, stage TEXT,
        disease TEXT, confidence REAL, severity REAL, risk_score REAL, risk_level TEXT,
        lat REAL, lon REAL, demo INTEGER, seeded INTEGER DEFAULT 0)""")
    return c


def add_scan(**r) -> int:
    with conn() as c:
        cur = c.execute("""INSERT INTO scans(ts,field,crop,stage,disease,confidence,severity,risk_score,risk_level,lat,lon,demo,seeded)
            VALUES(:ts,:field,:crop,:stage,:disease,:confidence,:severity,:risk_score,:risk_level,:lat,:lon,:demo,:seeded)""",
                        {"seeded": 0, **r})
        return cur.lastrowid


def history(field: str | None = None, limit: int = 200):
    q, a = "SELECT * FROM scans WHERE seeded=0", []
    if field:
        q += " AND field=?"; a.append(field)
    q += " ORDER BY ts DESC LIMIT ?"; a.append(limit)
    with conn() as c:
        return [dict(r) for r in c.execute(q, a)]


def fields():
    with conn() as c:
        return [r[0] for r in c.execute("SELECT DISTINCT field FROM scans WHERE seeded=0 AND field!='' ORDER BY field")]


def outbreaks(days: int = 30):
    since = time.time() - days * 86400
    with conn() as c:
        rows = c.execute("""SELECT crop, disease, ROUND(lat,1) AS lat, ROUND(lon,1) AS lon, COUNT(*) AS cases,
            AVG(risk_score) AS avg_risk, MAX(seeded) AS has_sample FROM scans
            WHERE disease!='healthy' AND lat IS NOT NULL AND lon IS NOT NULL AND ts>=?
            GROUP BY crop, disease, ROUND(lat,1), ROUND(lon,1) ORDER BY cases DESC""", (since,))
        return [dict(r) for r in rows]


def seed_sample_outbreaks():
    """Clearly-labelled SAMPLE data around Karnataka/India so the map has something to show in demos."""
    with conn() as c:
        if c.execute("SELECT COUNT(*) FROM scans WHERE seeded=1").fetchone()[0]:
            return 0
    rnd = random.Random(7)
    spots = [(12.97, 77.59, "tomato", "late_blight"), (13.34, 77.10, "tomato", "early_blight"),
             (15.36, 75.12, "rice", "leaf_blast"), (12.30, 76.64, "rice", "brown_spot"),
             (30.90, 75.85, "wheat", "leaf_rust"), (28.61, 77.21, "wheat", "powdery_mildew"),
             (31.10, 77.17, "potato", "late_blight")]
    n = 0
    for lat, lon, crop, dis in spots:
        for _ in range(rnd.randint(2, 7)):
            add_scan(ts=time.time() - rnd.random() * 20 * 86400, field="", crop=crop, stage=None, disease=dis,
                     confidence=0.8, severity=rnd.random() * 0.4, risk_score=rnd.uniform(0.4, 0.9),
                     risk_level="high", lat=lat + rnd.uniform(-0.05, 0.05), lon=lon + rnd.uniform(-0.05, 0.05),
                     demo=1, seeded=1)
            n += 1
    return n
