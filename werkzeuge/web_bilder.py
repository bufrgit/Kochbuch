"""Verkleinert die KI-Bilder der Gerichte für die Web-App.

    python3 werkzeuge/web_bilder.py QUELLORDNER

QUELLORDNER enthält <rezept-id>.jpg/.png (z. B. die finalen KI-Bilder aus dem Projektordner).
Ergebnis: bilder/<id>.jpg (800 px breit, für die Rezeptseite) und bilder/klein/<id>.jpg (360 px, für Listen).
Nur Bilder, zu denen es ein Rezept gibt; Fotos von Personen gehören nicht hierher (die Seite ist öffentlich).
"""
import glob, json, os, sys
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
QUELLE = sys.argv[1]
IDS = {json.load(open(f, encoding="utf-8"))["id"] for f in glob.glob(os.path.join(ROOT, "rezepte", "*.json"))}
os.makedirs(os.path.join(ROOT, "bilder", "klein"), exist_ok=True)
n = 0
for f in sorted(os.listdir(QUELLE)):
    rid, ext = os.path.splitext(f)
    if rid not in IDS or ext.lower() not in (".jpg", ".jpeg", ".png"):
        continue
    im = Image.open(os.path.join(QUELLE, f)).convert("RGB")
    for breite, ziel, q in ((800, f"bilder/{rid}.jpg", 72), (360, f"bilder/klein/{rid}.jpg", 68)):
        k = im.copy()
        k.thumbnail((breite, breite * 2), Image.LANCZOS)
        k.save(os.path.join(ROOT, ziel), "JPEG", quality=q, optimize=True, progressive=True)
    n += 1
print(n, "Bilder ->", os.path.join(ROOT, "bilder"))
