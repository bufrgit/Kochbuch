"""Verkleinert die Bilder für die Web-App.

    python3 werkzeuge/web_bilder.py QUELLORDNER
    python3 werkzeuge/web_bilder.py --freunde FOTOORDNER

QUELLORDNER enthält <rezept-id>.jpg/.png (z. B. die finalen KI-Bilder aus dem Projektordner).
Ergebnis: bilder/<id>.jpg (800 px breit, für die Rezeptseite) und bilder/klein/<id>.jpg (360 px, für Listen).

--freunde: für Freunde-Rezepte mit Feld "web_bild" (ein reines Essensfoto der Freunde, z. B. aus
kochbuch/freunde/fotos) wird daraus das Kopfbild bilder/<id>.jpg, mittig auf 4:3 zugeschnitten.
Fotos mit Personen kommen nicht auf die Seite (sie ist öffentlich), auch nicht in dieses Repository.
"""
import glob, json, os, sys
from PIL import Image, ImageOps

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if sys.argv[1] == "--freunde":
    QUELLE, n = sys.argv[2], 0
    for f in sorted(glob.glob(os.path.join(ROOT, "rezepte", "*.json"))):
        r = json.load(open(f, encoding="utf-8"))
        if not (r.get("freund") and r.get("web_bild")):
            continue
        k = ImageOps.exif_transpose(Image.open(os.path.join(QUELLE, r["web_bild"]))).convert("RGB")
        b, h = k.size  # mittig 4:3 zuschneiden
        w, hh = (b, round(b * 3 / 4)) if b * 3 <= h * 4 else (round(h * 4 / 3), h)
        k = k.crop(((b - w) // 2, (h - hh) // 2, (b - w) // 2 + w, (h - hh) // 2 + hh))
        for breite, ziel, q in ((800, f"bilder/{r['id']}.jpg", 72), (360, f"bilder/klein/{r['id']}.jpg", 68)):
            k.resize((breite, breite * 3 // 4), Image.LANCZOS).save(os.path.join(ROOT, ziel), "JPEG", quality=q, optimize=True, progressive=True)
        n += 1
    print(n, "Kopfbilder aus Essensfotos der Freunde")
    sys.exit()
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
