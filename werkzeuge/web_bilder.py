"""Verkleinert die Bilder für die Web-App.

    python3 werkzeuge/web_bilder.py QUELLORDNER
    python3 werkzeuge/web_bilder.py --freunde FOTOORDNER

QUELLORDNER enthält <rezept-id>.jpg/.png (z. B. die finalen KI-Bilder aus dem Projektordner).
Ergebnis: bilder/<id>.jpg (800 px breit, für die Rezeptseite) und bilder/klein/<id>.jpg (360 px, für Listen).

--freunde: die Fotos der Freunde (Felder "fotos" und "foto_gross" der Freunde-Rezepte, z. B. aus
kochbuch/freunde/fotos) nach bilder/freunde/<datei>.jpg, längste Seite 1000 px, sonst unverändert.
Steht im Rezept "web_bild" (ein Essensfoto der Freunde), wird daraus auch das Kopfbild bilder/<id>.jpg
(mittig auf 4:3 zugeschnitten), statt eines KI-Bildes; in der Bildleiste erscheint es dann nicht noch einmal.
Achtung: die Seite ist öffentlich, jeder mit dem Link sieht diese Fotos.
"""
import glob, json, os, sys
from PIL import Image, ImageOps

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if sys.argv[1] == "--freunde":
    QUELLE, ZIEL = sys.argv[2], os.path.join(ROOT, "bilder", "freunde")
    os.makedirs(ZIEL, exist_ok=True)
    n = 0
    for f in sorted(glob.glob(os.path.join(ROOT, "rezepte", "*.json"))):
        r = json.load(open(f, encoding="utf-8"))
        if not r.get("freund"):
            continue
        for name in r.get("fotos", []) + ([r["foto_gross"]] if r.get("foto_gross") else []):
            q = os.path.join(QUELLE, name)
            if not os.path.exists(q):
                print("fehlt:", name); continue
            im = ImageOps.exif_transpose(Image.open(q)).convert("RGB")
            im.thumbnail((1000, 1000), Image.LANCZOS)
            im.save(os.path.join(ZIEL, os.path.splitext(name)[0] + ".jpg"), "JPEG", quality=74, optimize=True, progressive=True)
            n += 1
            if name == r.get("web_bild"):  # aus dem Original (volle Auflösung) mittig 4:3 zuschneiden
                k = ImageOps.exif_transpose(Image.open(q)).convert("RGB")
                b, h = k.size
                w, hh = (b, round(b * 3 / 4)) if b * 3 <= h * 4 else (round(h * 4 / 3), h)
                k = k.crop(((b - w) // 2, (h - hh) // 2, (b - w) // 2 + w, (h - hh) // 2 + hh))
                for breite, ziel, qq in ((800, f"bilder/{r['id']}.jpg", 72), (360, f"bilder/klein/{r['id']}.jpg", 68)):
                    kk = k.resize((breite, breite * 3 // 4), Image.LANCZOS)
                    kk.save(os.path.join(ROOT, ziel), "JPEG", quality=qq, optimize=True, progressive=True)
                print("Kopfbild aus Freunde-Foto:", r["id"], "<-", name)
    print(n, "Freunde-Fotos ->", ZIEL)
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
