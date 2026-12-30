"""Erzeugt die Webseite zum Kochbuch (für GitHub Pages).

    python3 werkzeuge/webseite.py [ZIELORDNER]      (Standard: _site)

- index.html            Wochenplan (QR-Code auf Seite 2 im Buch): alle gescannten Rezepte, per Tipp einem
                        Wochentag zuordnen, mit × löschen; oben steht, was es heute gibt
- <rezept-id>/          eine Kochansicht pro Rezept (QR-Code neben jedem Rezept); beim Öffnen landet
                        das Rezept automatisch auf dem Wochenplan
- index.html#rezepte     alle Rezepte nach Kapiteln, mit Suche (Titel und Zutaten)
- index.html#favoriten  die mit ♥ gemerkten Rezepte (pro Gerät)
- index.html#vorrat     gemeinsame Liste, was noch im Tiefkühler ist (Online-Speicher …/vorrat.json)
- bilder/               verkleinerte KI-Bilder der Gerichte, in bilder/freunde/ die Fotos der Freunde (siehe werkzeuge/web_bilder.py)
- sw.js                 Offline-Speicher: App, alle Rezeptseiten und kleinen Bilder liegen nach dem ersten Besuch im Handy
- app.js / app.css / Icons aus werkzeuge/web/

Datenquelle sind ausschließlich die Dateien in rezepte/. Interne Felder (Quellfoto,
Änderungsprotokoll, Freigabe) landen nicht auf der Webseite.
"""
import glob, html, json, os, re, shutil, sys
from urllib.parse import quote

HIER = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HIER)
sys.path.insert(0, HIER)
import themen, vorrat
from kochbuch import OBER, TITEL

BASE = "https://bufrgit.github.io/Kochbuch/"  # so steht es in den QR-Codes im Buch
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "_site")
WEB = os.path.join(HIER, "web")
FONTS = ("https://fonts.googleapis.com/css2?family=Fraunces:ital,opsz,wght@0,9..144,400;0,9..144,600;1,9..144,400"
         "&family=Caveat:wght@500;700&family=Karla:wght@400;600&display=swap")
e = html.escape
# Versionskennung von app.css/app.js: steht als ?v=… in jeder Seite. So holt jedes Handy nach einer Änderung sicher
# die neuen Dateien und mischt nie neue Seiten mit altem Aussehen (GitHub Pages lässt Browser Dateien 10 Min. zwischenspeichern).
import hashlib
V = hashlib.sha1(b"".join(open(os.path.join(HIER, "web", f), "rb").read() for f in ("app.css", "app.js"))).hexdigest()[:10]
# Adresse des gemeinsamen Online-Speichers (Firebase Realtime Database, …/wochenplan.json; siehe README).
# Fehlt die Datei, speichert jedes Gerät für sich.
_sp = os.path.join(HIER, "speicher.txt")
SPEICHER = open(_sp).read().strip() if os.path.exists(_sp) else ""

REZEPTE = sorted((json.load(open(f, encoding="utf-8")) for f in glob.glob(os.path.join(ROOT, "rezepte", "*.json"))),
                 key=lambda r: r["titel"].lower())
FARBE = {k: themen.THEMEN.get(k, themen.STANDARD)["a"] for _, _, ks, _ in OBER for k in ks}
BILDER = os.path.join(ROOT, "bilder")
HAT_BILD = {r["id"] for r in REZEPTE if os.path.exists(os.path.join(BILDER, "klein", r["id"] + ".jpg"))}


def leiste(tiefe, aktiv=""):
    """Navigationsleiste unten (wie bei einer App)."""
    p = "../" * tiefe or "./"
    punkte = [("plan", p, "Wochenplan", '<path d="M4 7h16M4 7v12h16V7M8 3v4M16 3v4M8 12h3M13 12h3M8 16h3"/>'),
              ("rezepte", p + "#rezepte", "Rezepte", '<path d="M5 4h11a3 3 0 0 1 3 3v13H8a3 3 0 0 1-3-3zM5 17a3 3 0 0 1 3-3h11"/>'),
              ("favoriten", p + "#favoriten", "Favoriten", '<path d="M12 20s-7-4.4-7-10a4 4 0 0 1 7-2.6A4 4 0 0 1 19 10c0 5.6-7 10-7 10z"/>'),
              ("vorrat", p + "#vorrat", "Vorrat", '<path d="M12 3v18M4.2 7.5l15.6 9M4.2 16.5l15.6-9M9.5 4.5 12 7l2.5-2.5M9.5 19.5 12 17l2.5 2.5M4 10.5l3.4.9-.9 3.4M20 13.5l-3.4-.9.9-3.4M4 13.5l3.4-.9-.9-3.4M20 10.5l-3.4.9.9 3.4"/>')]
    return '<nav class="leiste" aria-label="Hauptmenü">' + "".join(
        f'<a href="{h}" data-nav="{k}"{" aria-current=page" if k == aktiv else ""}><svg viewBox="0 0 24 24" aria-hidden="true">{ic}</svg>{t}</a>'
        for k, h, t, ic in punkte) + "</nav>"


def zahl_portionen(r):
    """(Grundzahl, Einheit) für den Portionsrechner, z. B. „ca. 40 Stück“ → (40, "Stück"), 4 → (4, "Portionen")."""
    p = r["portionen"]
    if isinstance(p, (int, float)):
        return p, r.get("einheit") or "Portionen"
    m = re.search(r"(\d+(?:[,.]\d+)?)\s*(?:[–-]\s*\d+)?\s*(.*)", str(p or ""))
    if not m:
        return 1, "× Rezept"
    return float(m.group(1).replace(",", ".")), (m.group(2).strip() or r.get("einheit") or "Portionen")


def kopf(titel, tiefe, beschreibung=""):
    p = "../" * tiefe
    return f"""<!doctype html><html lang="de"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="robots" content="noindex,nofollow">
<title>{e(titel)}</title>{f'<meta name="description" content="{e(beschreibung)}">' if beschreibung else ''}
<meta name="theme-color" content="#fbf5ea" media="(prefers-color-scheme: light)">
<meta name="theme-color" content="#1f1a16" media="(prefers-color-scheme: dark)">
<link rel="manifest" href="{p}manifest.webmanifest">
<link rel="icon" href="{p}icon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="{p}icon-180.png">
<meta name="apple-mobile-web-app-title" content="Kochbuch">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="{FONTS}">
<link rel="stylesheet" href="{p}app.css?v={V}">"""


def bring_url(r):
    n = round(zahl_portionen(r)[0]) or 1
    return ("https://api.getbring.com/rest/bringrecipes/deeplink?url=" + quote(BASE + r["id"] + "/", safe="")
            + f"&source=web&baseQuantity={n}&requestedQuantity={n}")


def ist_gruppe(z):
    return not z["menge"] and z["zutat"].rstrip().endswith(":")


def minuten(zeit):
    h = re.search(r"(\d+)\s*Std", zeit or ""); m = re.search(r"(\d+)\s*Min", zeit or "")
    return (int(h.group(1)) * 60 if h else 0) + (int(m.group(1)) if m else 0)


def freunde_fotos(r):
    """Die Fotos der Freunde (wie im Buch) als Bildleiste unter dem Namen; antippen öffnet das Foto groß."""
    if not r.get("freund"):
        return ""
    namen = [os.path.splitext(f)[0] + ".jpg" for f in r.get("fotos", []) + ([r["foto_gross"]] if r.get("foto_gross") else [])]
    kopf = os.path.splitext(r.get("web_bild") or "")[0] + ".jpg"  # steht schon oben als Kopfbild
    namen = [n for n in dict.fromkeys(namen) if n != kopf and os.path.exists(os.path.join(BILDER, "freunde", n))]
    if not namen:
        return ""
    return (f'<div class="freunde-fotos" role="list" aria-label="Fotos von {e(r["freund"])}">'
            + "".join(f'<a role="listitem" href="../bilder/freunde/{n}"><img src="../bilder/freunde/{n}" loading="lazy" alt="Foto von {e(r["freund"])}"></a>'
                      for n in namen) + "</div>")


def rezeptseite(r):
    zut = [f"{z['menge']} {z['zutat']}".strip() for z in r["zutaten"] if not ist_gruppe(z)]
    ld = {"@context": "https://schema.org", "@type": "Recipe", "name": r["titel"], "description": r["untertitel"] or "",
          "recipeYield": str(r["portionen"]), "recipeCategory": r["kapitel"], "recipeIngredient": zut,
          "recipeInstructions": [{"@type": "HowToStep", "text": s} for s in r["schritte"]]}
    if minuten(r["zeit"]):
        ld["totalTime"] = f"PT{minuten(r['zeit'])}M"
    # Vorrat (Salz, Pfeffer, Öl …, siehe werkzeuge/vorrat.txt) nicht an Bring! – im Rezept steht er weiter
    ld["recipeIngredient"] = [b for b in map(vorrat.bring_zutat, ld["recipeIngredient"]) if b]
    if r["id"] in HAT_BILD:
        ld["image"] = BASE + "bilder/" + r["id"] + ".jpg"
    basis, einheit = zahl_portionen(r)
    meta = "  ·  ".join([r["zeit"] or "", *r["merkmale"]]).strip(" ·")
    motiv = themen.THEMEN.get(r["kapitel"], {}).get("motiv", "")
    farbe = FARBE.get(r["kapitel"], "#b4572a")
    kopfbild = (f'<figure class="foto"><img src="../bilder/{r["id"]}.jpg" width="800" height="600" alt="{e(r["titel"])}"></figure>'
                if r["id"] in HAT_BILD else motiv)
    von = f'<p class="von">von {e(r["freund"])}</p>' if r.get("freund") else ""
    von += freunde_fotos(r)
    zl = "".join(f'<li class="grp">{e(z["zutat"].rstrip(":"))}</li>' if ist_gruppe(z)
                 else f'<li><b data-m="{e(z["menge"])}">{e(z["menge"])}</b><span>{e(z["zutat"])}</span></li>' for z in r["zutaten"])
    return f"""{kopf(r['titel'], 1, r['untertitel'] or '')}
<style>.rezept .kap{{color:{farbe}}}</style>
<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>
</head><body data-seite="rezept" data-speicher="{e(SPEICHER)}" data-id="{e(r['id'])}" data-titel="{e(r['titel'])}" data-basis="{basis:g}" data-einheit="{e(einheit)}" data-text="{e(r['portionen'] if isinstance(r['portionen'], str) else '')}">
<main class="rezept{' mit-foto' if r['id'] in HAT_BILD else ''}">
<div class="oben"><a class="zurueck" href="../#rezepte">← Alle Rezepte</a>
<button class="ico herz" id="fav" aria-pressed="false" aria-label="Als Favorit merken"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 20s-7-4.4-7-10a4 4 0 0 1 7-2.6A4 4 0 0 1 19 10c0 5.6-7 10-7 10z"/></svg></button></div>
{kopfbild}
<p class="kap">{e(r['kapitel'])}</p>
<h1>{e(r['titel'])}</h1>{f'<p class="sub">{e(r["untertitel"])}</p>' if r['untertitel'] else ''}{von}
<p class="meta">{e(meta) if meta else '&nbsp;'}</p>
<div class="actions">
<button class="btn voll" id="kochmodus">👩‍🍳 Kochmodus</button>
<a class="btn bring" id="bring" href="{e(bring_url(r))}">🛒 Zu Bring!</a>
<button class="btn" id="plan" aria-pressed="false">📅 Auf den Wochenplan</button>
</div>
<div class="grid">
<section><h2>Zutaten</h2>
<div class="portionen" role="group" aria-label="Portionen umrechnen"><button class="ico" data-p="-1" aria-label="Weniger">−</button><output id="pz" aria-live="polite">{e(r['portionen'] if isinstance(r['portionen'], str) else f"{basis:g} {einheit}")}</output><button class="ico" data-p="1" aria-label="Mehr">+</button></div>
<ul class="zut">{zl}</ul>
<p class="hinweis" id="umgerechnet" hidden>Umgerechnet. Zahlen im Zubereitungstext gelten weiter für {e(r['portionen'] if isinstance(r['portionen'], str) else f"{basis:g} {einheit}") if r['portionen'] else 'das Originalrezept'}. <button class="link" id="zurueckrechnen">Original</button></p></section>
<section><h2>Zubereitung</h2><ol class="schritte">{''.join(f'<li>{e(s)}</li>' for s in r['schritte'])}</ol>
<p class="hinweis">Tipp: Erledigte Schritte antippen, dann werden sie ausgegraut.</p>
{f'<p class="note">{e(r["notiz"])}</p>' if r['notiz'] else ''}</section>
</div></main>
{leiste(1)}
<script src="../app.js?v={V}"></script></body></html>"""


def suchtext(r):
    return " ".join([r["titel"], r["untertitel"] or "", r["kapitel"], r.get("freund") or "", *r["merkmale"],
                     *(z["zutat"] for z in r["zutaten"] if not ist_gruppe(z))])


def startseite():
    daten = {
        "rezepte": [{"id": r["id"], "titel": r["titel"], "kapitel": r["kapitel"], "zeit": r["zeit"], "freund": r.get("freund"),
                     "bild": 1 if r["id"] in HAT_BILD else 0, "s": suchtext(r)} for r in REZEPTE],
        "ober": [{"name": n, "farbe": f, "kapitel": ks} for n, f, ks, _ in OBER],
        "farben": FARBE,
        "motive": {k: themen.THEMEN.get(k, {}).get("motiv", "") for _, _, ks, _ in OBER for k in ks},
    }
    js = json.dumps(daten, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    return f"""{kopf(TITEL, 0, 'Unser Familienkochbuch: Rezepte, Wochenplan und Einkaufsliste')}
</head><body data-seite="app" data-speicher="{e(SPEICHER)}">
<main id="app"><noscript><p>Für das Kochbuch bitte JavaScript einschalten.</p></noscript></main>
{leiste(0, "plan")}
<script type="application/json" id="daten">{js}</script>
<script src="app.js?v={V}"></script></body></html>"""


def serviceworker():
    """sw.js mit Versionsnummer und der Liste, was offline vorgehalten wird."""
    vorab = (["./", f"app.css?v={V}", f"app.js?v={V}", "manifest.webmanifest", "icon.svg", "icon-180.png", "icon-512.png"]
             + [r["id"] + "/" for r in REZEPTE] + [f"bilder/klein/{i}.jpg" for i in sorted(HAT_BILD)])
    h = hashlib.sha1()
    for f in sorted(glob.glob(f"{OUT}/**/*", recursive=True)):
        if os.path.isfile(f) and not f.endswith("sw.js"):
            h.update(f.encode()); h.update(open(f, "rb").read())
    vorlage = open(os.path.join(WEB, "sw.js"), encoding="utf-8").read()
    return (vorlage.replace('"__VERSION__"', json.dumps(h.hexdigest()[:10]))
            .replace("__VORAB__", json.dumps(vorab, ensure_ascii=False)))


MANIFEST = {
    "name": TITEL, "short_name": "Kochbuch", "lang": "de", "start_url": "./", "scope": "./",
    # "standalone": vom Startbildschirm aus läuft das Kochbuch wie eine eigene App (ohne Adressleiste).
    # Der Wochenplan liegt im Online-Speicher, deshalb sieht die App auch Rezepte, die in Safari/Chrome gescannt wurden.
    "id": "./", "display": "standalone", "orientation": "portrait", "background_color": "#fbf5ea", "theme_color": "#b4572a",
    # Symbol: Kochtopf mit Herz. „maskable“ = randlos, damit Android es selbst rund/eckig zuschneiden kann.
    "icons": [{"src": "icon.svg", "sizes": "any", "type": "image/svg+xml"},
              {"src": "icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any"},
              {"src": "icon-maskable-512.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"},
              {"src": "icon-192.png", "sizes": "192x192", "type": "image/png", "purpose": "maskable"},
              {"src": "icon-180.png", "sizes": "180x180", "type": "image/png"}],
    "shortcuts": [{"name": "Wochenplan", "url": "./"}, {"name": "Rezepte", "url": "./#rezepte"},
                  {"name": "Favoriten", "url": "./#favoriten"}],
}

if __name__ == "__main__":
    if os.path.isdir(OUT):
        shutil.rmtree(OUT)
    os.makedirs(OUT)
    for f in os.listdir(WEB):
        if f != "sw.js":
            shutil.copy(os.path.join(WEB, f), OUT)
    if os.path.isdir(BILDER):
        shutil.copytree(BILDER, f"{OUT}/bilder")
    open(f"{OUT}/.nojekyll", "w").write("")
    open(f"{OUT}/index.html", "w", encoding="utf-8").write(startseite())
    open(f"{OUT}/404.html", "w", encoding="utf-8").write(
        kopf("Nicht gefunden", 0) + '</head><body><main><p class="kap">Familienkochbuch</p><h1>Diese Seite gibt es nicht.</h1>'
        f'<p><a class="btn voll" href="{BASE}">Zum Kochbuch</a></p></main></body></html>')
    open(f"{OUT}/manifest.webmanifest", "w", encoding="utf-8").write(json.dumps(MANIFEST, ensure_ascii=False, indent=1))
    for r in REZEPTE:
        os.makedirs(f"{OUT}/{r['id']}")
        open(f"{OUT}/{r['id']}/index.html", "w", encoding="utf-8").write(rezeptseite(r))
    open(f"{OUT}/sw.js", "w", encoding="utf-8").write(serviceworker())
    print(f"{len(REZEPTE)} Rezepte -> {OUT}", f"(Online-Speicher: {SPEICHER})" if SPEICHER else "(ohne Online-Speicher)")
