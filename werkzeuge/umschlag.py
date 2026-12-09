"""Umschlag (Blurb Hardcover ImageWrap, Standard Hochformat 20 x 25 cm) als einseitiges PDF: Rückseite | Rücken | Vorderseite.

    python3 werkzeuge/umschlag.py <umschlag-rgb.pdf> [vorschau.png]

Die Maße kommen aus dem Blurb-Rechner (booksize_calculator) für Format, Einband, Papier und Seitenzahl und stehen unten
in MASSE. Ändert sich die Seitenzahl oder das Papier, dort die neuen Werte eintragen und neu erzeugen.
Danach: python3 werkzeuge/druck.py umschlag <umschlag-rgb.pdf> <umschlag.pdf> <beschnitt_mm>
"""
import os, subprocess, sys, html
import kochbuch as kb, themen

e = html.escape
# Gesamtgröße des Umschlag-PDFs, Rückenbreite und umlaufender Einschlag (wird um die Pappe geschlagen) in mm.
# Blurb-Rechner 7.12.2026: Standard-Hochformat, Bedrucktes Hardcover, Premium (glänzend/matt), 156 und 158 Seiten (identisch):
# Einband-PDF 45,366 x 27,904 cm, Beschnitt gesamt 43,814 x 26,352 cm, Anschnitt 0,776 cm rundum, Buchrücken 1,905 cm,
# Sicherheitsrand 0,635 cm von der Beschnittkante.
MASSE = dict(breite=453.66, hoehe=279.04, ruecken=19.05, einschlag=7.76, seiten=158, quelle="Blurb-Rechner 8.12.2026, 158 Seiten, Premium")
ABSTAND = 25.4  # Blurb: wichtige Inhalte bei ImageWrap mindestens 1 in (2,54 cm) von den Außenkanten fernhalten

PAPIER = "#fbf5ea"; TERRA = "#b4572a"


def html_doc(m):
    W, H, R, E = m["breite"], m["hoehe"], m["ruecken"], m["einschlag"]
    panel = (W - R) / 2                         # Rückseite bzw. Vorderseite inkl. Einschlag
    vorne_x0 = panel + R                        # linke Kante der Vorderseite
    sicht = panel - E                           # sichtbare Breite einer Deckelseite
    kranz = "".join(kb.motiv(k) for k in ["Pfanne & Co", "Suppen", "Pasta", "Fisch", "Salate, Dips & Saucen", "Kuchen & Backen", "Desserts", "Getränke"])
    herzen = themen.THEMEN["Rezepte von Freunden"]["motiv"]
    css = f"""{kb.schriften_css()}
@page{{size:{W}mm {H}mm;margin:0}}*{{box-sizing:border-box}}html,body{{margin:0}}
.u{{position:relative;width:{W}mm;height:{H}mm;background:{PAPIER};overflow:hidden;color:#000}}
.feld{{position:absolute;top:{E}mm;height:{H - 2 * E}mm;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center}}
.vorne{{left:{vorne_x0}mm;width:{sicht}mm}}
.hinten{{left:{E}mm;width:{sicht}mm}}
.ruecken{{position:absolute;top:0;left:{panel}mm;width:{R}mm;height:{H}mm;background:{TERRA};display:flex;align-items:center;justify-content:center}}
.ruecken span{{writing-mode:vertical-rl;white-space:nowrap;color:#fff;font:600 {min(13, R / 19 * 13):.1f}pt FrauncesDisplay,serif;letter-spacing:.04em}}
.kranz{{display:grid;grid-template-columns:repeat(4,19mm);gap:4mm 6mm;margin-bottom:14mm}}.kranz svg{{width:19mm;height:19mm}}
h1{{font:600 34pt/1.05 FrauncesDisplay,serif;margin:0;max-width:150mm}}
.ut{{font:500 20pt Caveat,cursive;color:{TERRA};margin-top:6mm}}
.linie{{width:34mm;border-top:.3mm dashed #d9c6a8;margin:10mm auto}}
.fuer{{font:600 8.5pt Karla,sans-serif;letter-spacing:.2em;text-transform:uppercase;color:#7d6b5c}}
.hinten .wd{{font:500 19pt/1.35 Caveat,cursive;color:#7d6b5c;max-width:120mm;text-wrap:balance}}
.hinten svg{{width:24mm;height:24mm;margin-top:12mm}}
.collage .vorne{{justify-content:flex-start;padding-top:24mm}}.collage .vorne h1{{font-size:36pt}}.collage .vorne .linie{{margin:7mm auto 5mm}}
.collage .hinten{{justify-content:flex-end;padding-bottom:36mm}}.collage .hinten .wd{{font-size:16pt;max-width:74mm;margin-left:-4mm}}.collage .hinten svg{{display:none}}
.pol{{position:absolute;margin:0;background:#fff;padding:2.4mm 2.4mm 10mm;box-shadow:0 .6mm 0 #d9cdbd}}.pol img{{display:block;object-fit:cover}}
"""
    anzahl = sum(len(v) for v in kb.rezepte().values())
    # Fotos (privat, nicht im Repo): (Datei, links, oben, Bildbreite, Bildhöhe, Drehung) in mm relativ zur sichtbaren Deckelseite
    VORNE = [("cover-pizza", 136, 84, 50, 66, 5), ("cover-rippchen", 32, 96, 112, 84, -2.5),
             ("cover-backen", 14, 160, 48, 64, -6), ("cover-grill", 140, 158, 50, 66, 3.5)]
    HINTEN = [("cover-paprika", 18, 20, 46, 61, -4), ("cover-frikandel", 80, 16, 82, 61, 3),
              ("cover-weihnachten", 12, 102, 46, 61, 3.5), ("cover-penne", 70, 98, 60, 62, -2.5),
              ("cover-eis", 146, 100, 32, 57, 5),
              ("cover-nudel", 14, 180, 40, 53, -5), ("cover-churros", 148, 176, 36, 49, 4)]
    def pols(liste, x0):
        out = ""
        for f, x, y, w, h, r in liste:
            pfad = os.path.join(kb.PRIVAT, f + ".jpg")
            if os.path.exists(pfad):
                out += (f'<figure class="pol" style="left:{x0 + x}mm;top:{E + y}mm;transform:rotate({r}deg)">'
                        f'<img src="file://{pfad}" style="width:{w}mm;height:{h}mm"></figure>')
        return out
    fotos = pols(VORNE, vorne_x0) + pols(HINTEN, E)
    body = f"""<div class="u{' collage' if fotos else ''}">
<div class="feld hinten"><div class="wd">Für dich – damit unsere Lieblingsrezepte nie verloren gehen.</div>{herzen}</div>
<div class="ruecken"><span>{e(kb.TITEL)}</span></div>
<div class="feld vorne">{'' if fotos else f'<div class="kranz">{kranz}</div>'}<h1>{e(kb.TITEL)}</h1><div class="ut">{e(kb.UNTERTITEL)}</div>
<div class="linie"></div><div class="fuer">{anzahl} Rezepte</div></div>
{fotos}</div><script>document.fonts.ready.then(()=>document.body.dataset.fertig=1)</script>"""
    return f'<!doctype html><html lang="de"><head><meta charset="utf-8"><style>{css}</style></head><body>{body}</body></html>'


RENDER = r"""
const {chromium} = require('playwright');
(async () => {
  const [src, pdf, png] = process.argv.slice(2);
  const b = await chromium.launch(); const p = await b.newPage();
  await p.goto('file://' + src); await p.waitForSelector('body[data-fertig]', {state: 'attached'});
  await p.pdf({path: pdf, preferCSSPageSize: true, printBackground: true});
  if (png) { await p.setViewportSize({width: 1800, height: 1200}); await p.locator('.u').screenshot({path: png}); }
  await b.close();
})();
"""

if __name__ == "__main__":
    out = sys.argv[1]; png = sys.argv[2] if len(sys.argv) > 2 else ""
    src = os.path.join(kb.ROOT, "design", "umschlag.html")
    open(src, "w", encoding="utf-8").write(html_doc(MASSE))
    js = os.path.join(kb.ROOT, "design", "umschlag_render.js"); open(js, "w").write(RENDER)
    subprocess.run(["node", js, src, out, png], check=True, cwd=kb.ROOT)
    print("Umschlag", MASSE)
