"""Setzt das ganze Kochbuch im Landhaus-Design als HTML (-> PDF über werkzeuge/render_buch.js)."""
import glob, json, os, html
import design_vorschau as d, themen

ROOT = d.ROOT
e = html.escape
TITEL = "Unsere Familienrezepte"
UNTERTITEL = "Weil wir Essen lieben"

OBER = [  # Reihenfolge, Farbe, Spruch
    ("Herzhaftes", "#b4572a", ["Pfanne & Co", "Aufläufe", "Pasta", "Herzhaft gebacken", "Suppen", "Fisch"], "Für hungrige Mägen"),
    ("Kleinigkeiten & Beilagen", "#5e7d4f", ["Snacks", "Salate, Dips & Saucen", "Beilagen"], "Für nebenbei und dazu"),
    ("Süßes", "#b0566a", ["Kuchen & Backen", "Desserts", "Weihnachtsbäckerei"], "Für die süßen Momente"),
    ("Getränke", "#3f86a8", ["Getränke"], "Zum Anstoßen"),
    ("Rezepte von Freunden", "#b8653f", ["Rezepte von Freunden"], "Gekocht und geteilt von lieben Menschen"),
]
FREUNDE = "Rezepte von Freunden"
NOTIZSEITEN = 2  # "Notizen" am Buchende (hält die Seitenzahl gerade und den Umschlag passend)
FREUNDE_ERWARTET = 10  # so viele Personen kommen ins Kapitel; fehlende bekommen bis dahin eine Platzhalterseite am Kapitelende
PRIVAT = os.path.join(ROOT, "rezepte", "privat")  # Einleitung (Brief + Fotos) und Umschlagfotos; ebenfalls nicht im Repo
FOTOS = os.path.join(ROOT, "rezepte", "fotos")  # Fotos der Freunde; bewusst nicht im (öffentlichen) Repo, siehe .gitignore
# KI-Bilder der eigenen Gerichte: rezepte/ki-bilder/<rezept-id>.jpg oder .png (nicht im Repo). Nur wenn der Ordner existiert,
# bekommt jedes eigene Rezept ein Foto (fehlende Bilder: beschrifteter Platzhalter). Ohne Ordner bleibt das Buch wie bisher.
KI = os.path.join(ROOT, "rezepte", "ki-bilder")
KI_LAYOUT = os.environ.get("KI_LAYOUT", "oben")  # "oben": 4:3-Foto rechts neben dem Titel; "unten": Streifen über volle Breite am Seitenende
TOC_ZEILEN = 46
REGISTER = {"Pfanne & Co": "Pfanne", "Herzhaft gebacken": "Gebacken", "Salate, Dips & Saucen": "Salate", "Kuchen & Backen": "Kuchen", "Weihnachtsbäckerei": "Advent", FREUNDE: "Freunde"}
ZWEISEITIG = {"apfel-pudding-kuchen-mit-streuseln": (4, "Für die Streusel:")}  # Einträge pro Inhaltsverzeichnis-Seite (2 Spalten)


def rezepte():
    alle = [json.load(open(f, encoding="utf-8")) for f in glob.glob(f"{ROOT}/rezepte/*.json")]
    alle = [r for r in alle if not r.get("nur_web")]  # neue Rezepte nur für die Webseite, das Buch ist gedruckt
    by = {}
    for r in alle:
        by.setdefault(r["kapitel"], []).append(r)
    for k in by:
        by[k].sort(key=lambda r: (r.get("sortierung", r.get("freund", r["titel"])).lower(), r.get("reihenfolge", 0), r["titel"].lower()))
    return by


def motiv(kap):
    return themen.THEMEN.get(kap, {}).get("motiv", "")


# --- Druckformat Blurb Hardcover "Standard Hochformat" 20 x 25 cm (8 x 10 in) ---------------------------
# Endformat 203,2 x 254 mm. Beschnitt 3,175 mm (1/8 in) oben, unten und außen; am Bund kein Beschnitt
# (so verlangt es der Blurb-Rechner: Seitengröße 8,125 x 10,25 in = 585 x 738 pt). Mit BESCHNITT_BUND = True
# bekommt auch der Bund 3,175 mm (Seite dann 209,55 x 260,35 mm), falls der Rechner das anders angibt.
ENDFORMAT = (203.2, 254.0)
BESCHNITT = 3.175
BESCHNITT_BUND = False
BASIS_B = 180.0                       # Layoutbreite in "Basis-mm"; per CSS-zoom auf das Endformat skaliert
Z = ENDFORMAT[0] / BASIS_B            # 1,1289: Schriften wirken 13 % größer als im Basis-Layout
BASIS_H = ENDFORMAT[1] / Z            # 225 mm
BB = BESCHNITT / Z                    # Beschnitt in Basis-mm
PDF_B = ENDFORMAT[0] + BESCHNITT * (2 if BESCHNITT_BUND else 1)
PDF_H = ENDFORMAT[1] + 2 * BESCHNITT
BUND, AUSSEN = 15.0, 13.0             # Innen- (Bund) und Außenrand der Textseiten in Basis-mm (16,9 / 14,7 mm effektiv)
SCHRIFTEN = os.path.join(ROOT, "werkzeuge", "schriften")


def schriften_css():
    """Feste Schriftschnitte (aus den Google-Fonts-Variablen-Fonts erzeugt), damit sie als TrueType eingebettet werden."""
    faces = [("Fraunces", 400, "normal", "Fraunces-Regular"), ("Fraunces", 600, "normal", "Fraunces-SemiBold"),
             ("Fraunces", 700, "normal", "Fraunces-SemiBold"), ("Fraunces", 400, "italic", "Fraunces-Italic"),
             ("FrauncesDisplay", 600, "normal", "FrauncesDisplay-SemiBold"),
             ("Caveat", 400, "normal", "Caveat-Medium"), ("Caveat", 500, "normal", "Caveat-Medium"), ("Caveat", 700, "normal", "Caveat-Bold"),
             ("Karla", 400, "normal", "Karla-Regular"), ("Karla", 600, "normal", "Karla-SemiBold"), ("Karla", 700, "normal", "Karla-Bold")]
    # ♥, ☺, ⅓ und ⅔ fehlen in den Buchschriften -> DejaVu Sans (statt Farb-Emoji-Schrift, die nur als Type 3 in RGB eingebettet würde).
    # Nur für Schnitte, die es auch gibt: sonst bestünde z. B. "Fraunces 500" allein aus diesem Teil-Face und der Rest fiele auf eine Systemschrift.
    dv = lambda w: "DejaVuSans-Bold" if w >= 600 else "DejaVuSans"
    extra = "".join(f'@font-face{{font-family:"{f}";font-weight:{w};font-style:{st};src:url("file:///usr/share/fonts/truetype/dejavu/{dv(w)}.ttf");unicode-range:U+2665,U+263A,U+2153,U+2154}}'
                    for f, w, st, _ in faces)
    return extra + "".join(f'@font-face{{font-family:"{f}";font-weight:{w};font-style:{st};src:url("file://{SCHRIFTEN}/{n}.ttf")}}' for f, w, st, n in faces)


def format_css():
    b = BB; bi = BB if BESCHNITT_BUND else 0
    return f"""
@page{{size:{PDF_B:.3f}mm {PDF_H:.3f}mm;margin:0}}
.page{{width:{BASIS_B}mm;height:{BASIS_H:.4f}mm;zoom:{Z:.6f};margin:{b:.4f}mm {b:.4f}mm {b:.4f}mm {bi:.4f}mm;overflow:clip;overflow-clip-margin:{b:.4f}mm}}
.page:nth-of-type(even){{margin:{b:.4f}mm {bi:.4f}mm {b:.4f}mm {b:.4f}mm}}
.rz.su,.notizen.su,.toc:nth-of-type(odd){{padding-left:{BUND}mm;padding-right:{AUSSEN}mm}}.rz.sg,.notizen.sg,.toc:nth-of-type(even){{padding-right:{BUND}mm;padding-left:{AUSSEN}mm}}
.rz.sg .motiv{{right:{BUND + 1}mm}}
.reg.r{{right:-{b:.4f}mm;padding-right:{b + 5.8:.4f}mm;width:{b + 9.8:.4f}mm}}.reg.l{{left:-{b:.4f}mm;padding-left:{b + 5.8:.4f}mm;width:{b + 9.8:.4f}mm}}
.nr{{bottom:7mm}}
.cols{{grid-template-columns:50mm 1fr}}.zut .m{{flex:0 0 17mm}}.qr{{width:56mm}}
"""


BUCH_CSS = """
.reg{position:absolute;width:12.6mm;height:16mm;display:flex;align-items:center;color:#fff;font:700 6.4pt Karla,sans-serif;letter-spacing:.12em;text-transform:uppercase}
.reg span{writing-mode:vertical-rl;white-space:nowrap}
.reg.r{border-radius:1.6mm 0 0 1.6mm;justify-content:flex-end}.reg.l{border-radius:0 1.6mm 1.6mm 0;justify-content:flex-start}.reg.l span{writing-mode:sideways-lr}.page:last-of-type{page-break-after:auto}
.titel{background:#fbf5ea;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;color:#3a2e26}
.titel .kranz{display:grid;grid-template-columns:repeat(4,16mm);gap:3mm 5mm;margin-bottom:12mm;opacity:.85}
.titel .kranz svg{width:16mm;height:16mm}
.titel h1{font:600 30pt/1.05 Fraunces,serif;margin:0}
.titel .ut{font:500 17pt Caveat,cursive;color:#b4572a;margin-top:5mm}
.titel .linie{width:30mm;border-top:1px dashed #d9c6a8;margin:9mm auto}
.titel .fuer{font:7.5pt Karla,sans-serif;letter-spacing:.2em;text-transform:uppercase;color:#7d6b5c}
.leer{background:#fbf5ea}
.widmung{background:#fbf5ea;display:flex;align-items:center;justify-content:center;text-align:center;font:500 16pt/1.35 Caveat,cursive;color:#7d6b5c;padding:30mm}
.toc{background:#fbf5ea;color:#3a2e26;font:7.7pt/1.2 Fraunces,serif;padding-top:11mm}
.toc h1{font:600 20pt Fraunces,serif;margin-bottom:3mm}
.toc{display:flex;flex-direction:column}.toc .sp{columns:2;column-gap:7mm;column-fill:auto;flex:1;min-height:0}
.toc .o{font:700 7pt Karla,sans-serif;letter-spacing:.16em;text-transform:uppercase;margin:2.5mm 0 .6mm;break-after:avoid}
.toc .u{font:700 10.5pt Caveat,cursive;margin:1.2mm 0 .3mm;break-after:avoid}
.toc .r{display:flex;gap:1.5mm;padding:.35mm 0}.toc .r{break-inside:avoid}.toc .r span:first-child{flex:1}
.toc .r span:last-child{color:#7d6b5c;font-variant-numeric:tabular-nums}
.trenn{display:flex;flex-direction:column;justify-content:center;padding:20mm 16mm;color:#fff}
.trenn .nr{color:#ffffffb0;font-family:Fraunces,serif}
.trenn .k{font:700 8pt Karla,sans-serif;letter-spacing:.25em;text-transform:uppercase;opacity:.8}
.trenn h1{font:600 32pt/1.05 Fraunces,serif;margin:3mm 0 2mm}
.trenn .spruch{font:500 19pt Caveat,cursive;opacity:.9}
.trenn ul{margin-top:14mm}
.trenn li{display:flex;align-items:center;gap:4mm;padding:2.2mm 0;border-top:1px dashed #ffffff60;font:500 12pt Fraunces,serif}
.trenn li:last-child{border-bottom:1px dashed #ffffff60}
.trenn li span{margin-left:auto;font:8pt Karla,sans-serif;opacity:.8}
.trenn li span.wer{margin-left:0;font:inherit;opacity:1;flex:0 0 30mm}.trenn li span.was{margin-left:0;font:500 13.5pt Caveat,cursive;opacity:1;flex:1}
.trenn .mv{width:11mm;height:11mm;background:#fbf5ea;border-radius:50%;padding:1mm;flex:none}
.trenn .mv svg{width:100%;height:100%}
.landhaus .kap .ok{opacity:.65}
.page.landhaus .note{background:none!important;transform:none;box-shadow:none;font:inherit;font-style:italic;color:#5a4a3e;padding:3mm 0 0;margin-top:4mm;border-top:1px dashed #d9c6a8}
.hinweis{background:#fbf5ea;color:#3a2e26;font:10pt/1.5 Fraunces,serif;padding:40mm 22mm;text-align:center}
.hinweis h1{font:600 18pt Fraunces,serif;margin-bottom:10mm}.hinweis svg{width:30mm;height:30mm;margin-bottom:8mm}
.hinweis.kombi{padding-top:24mm}.hinweis .wd{font:500 16pt/1.35 Caveat,cursive;color:#7d6b5c;margin:0 0 22mm}.hinweis.kombi h1{font-size:13pt;margin-bottom:6mm}.hinweis.kombi svg{width:22mm;height:22mm;margin-bottom:5mm}.hinweis.kombi p:not(.wd):not(.hand){font-size:9pt}
.hinweis .hand{font:500 17pt Caveat,cursive;color:#b4572a;margin-top:8mm}
/* Rezepte von Freunden: Fotostreifen (Polaroids), "von …" und Widmung in Handschrift */
.von{font:700 15pt Caveat,cursive;color:#b8653f;margin-top:.5mm}
.kopf{display:flex;gap:5mm;align-items:center}.kopf .kt{flex:1;min-width:0}.page.landhaus .kopf h1{padding-right:0;font-size:21pt}
.mitfotos .motiv{display:none}
/* Doppelseite: zwei Rezepte einer Person auf einer Seite */
.doppel .von.vgross{font-size:24pt;margin-top:0}.doppel .kopf{margin-bottom:1mm}.doppel .fotos{--fh:34mm}
.page.landhaus.doppel .teil h1{font-size:18pt;margin-top:3mm;padding-right:0}.doppel .teil .meta{margin-top:1.5mm;padding-bottom:2mm}
.doppel .teil .cols{margin-top:3mm}.doppel .teil+.teil{margin-top:4mm;border-top:.3mm dashed #d9c6a8;padding-top:1mm}
.doppel .teil{position:relative}.doppel .teil .qr{position:absolute;right:0;top:3mm;margin:0;width:auto;flex-direction:row-reverse;text-align:right}
.doppel .teil .qr svg{width:15mm;height:15mm}.doppel .teil .meta{margin-right:44mm}.doppel .teil h1{margin-right:44mm}
.gross{margin:7mm 0 0 6mm;width:max-content;background:#fff;padding:1.6mm 1.6mm 6mm;box-shadow:0 .35mm 0 #d9cdbd;transform:rotate(1.8deg)}
.zut li.zeile{display:block}
.notizen{background:#fbf5ea;color:#3a2e26;padding-top:16mm}
.notizen h1{font:700 22pt Caveat,cursive;color:#b4572a;margin:0 0 4mm}
.notizen .zl{height:6.6mm;border-bottom:.3mm solid #c9b08c}
.notizen .nr{font:italic 8pt Fraunces,serif;color:#7d6b5c}
.gross img{height:56mm;width:auto;display:block}
/* KI-Bilder der eigenen Rezepte: gerade, weiß gerahmt (bewusst keine Polaroids wie bei den Freunden) */
.ki{margin:0;background:#fff;padding:1.1mm;box-shadow:0 .35mm 0 #d9cdbd;flex:none}
.ki img,.ki div{display:block;width:100%;height:100%;object-fit:cover}
.ki.oben{width:60mm;height:46.1mm}
.ki.unten{position:absolute;left:var(--kl);right:var(--kr);bottom:12mm;height:var(--kh,50mm)}
.ki div{background:#efe3d3;display:flex;align-items:center;justify-content:center;text-align:center;font:700 9pt Karla,sans-serif;color:#b8653f}
.ki div small{font-weight:400;font-size:6.5pt}
.fotos{display:flex;gap:3mm;height:var(--fh,42mm);margin:1mm 0 0;flex:none}
.fotos figure{margin:0;height:100%;background:#fff;padding:1.4mm 1.4mm 4.5mm;box-shadow:0 .4mm 1.2mm #0000002e}
.fotos figure:nth-child(odd){transform:rotate(-1.6deg)}.fotos figure:nth-child(even){transform:rotate(1.4deg)}
.fotos img{height:100%;width:auto;aspect-ratio:4/5;object-fit:cover;display:block}
.fotos.eins img{aspect-ratio:auto}
.fotos.viele{display:grid;grid-template-columns:auto auto;grid-template-rows:1fr 1fr;gap:2.5mm 3mm}.fotos.viele figure:first-child{grid-row:span 2}
.fotos.viele figure{padding:1.2mm 1.2mm 3.5mm;min-height:0}.fotos.viele figure:first-child img{aspect-ratio:3/4}.fotos.viele figure:not(:first-child) img{aspect-ratio:1}
.page.landhaus .widm{font:500 13pt/1.22 Caveat,cursive;color:#3a2e26;background:#f4e2d2;padding:3mm 4mm;transform:rotate(-.8deg);margin-top:4mm}
.fotos figure.fehlt div{height:100%;aspect-ratio:4/5;background:#efe3d3;display:flex;align-items:center;justify-content:center;text-align:center;font:700 9pt Karla,sans-serif;color:#b8653f}
.fotos figure.fehlt small{font-weight:400;font-size:6.5pt}
.platzhalter{background:#fbf4ec;display:flex;align-items:center;justify-content:center;text-align:center;font:11pt/1.6 Karla,sans-serif;color:#b8653f;border:2mm dashed #b8653f}
.landhaus .fort{font:500 12pt Caveat,cursive;color:#7d6b5c}
"""

DRUCK_CSS = """
.landhaus,.toc,.titel,.hinweis,.page.landhaus .widm{color:#000}
.landhaus h1,.titel h1,.toc h1,.trenn h1,.hinweis h1{font-family:FrauncesDisplay,Fraunces,serif}
.titel .kranz{opacity:1}
.trenn .nr{color:color-mix(in srgb,#fff 69%,var(--bg))}
.trenn .k,.trenn li span{opacity:1;color:color-mix(in srgb,#fff 80%,var(--bg))}
.trenn li span.wer{color:#fff}.trenn li span.was{color:color-mix(in srgb,#fff 90%,var(--bg))}
.trenn .spruch{opacity:1;color:color-mix(in srgb,#fff 90%,var(--bg))}
.trenn li{border-top-color:color-mix(in srgb,#fff 38%,var(--bg))}.trenn li:last-child{border-bottom-color:color-mix(in srgb,#fff 38%,var(--bg))}
.fotos figure{box-shadow:0 .35mm 0 #d9cdbd}
.fotos img.ganz{aspect-ratio:auto}
.fotos.viele.quer figure:first-child img,.fotos img.ganz{aspect-ratio:auto}
.fotos.viele.quer figure:not(:first-child) img{aspect-ratio:4/3}
/* Einleitung: Fotoseite links, Brief rechts */
.einl-bild{background:#fbf5ea;position:relative}
.einl-bild figure{position:absolute;margin:0;background:#fff;padding:2.2mm 2.2mm 9mm;box-shadow:0 .5mm 0 #d9cdbd}
.einl-bild figure img{display:block;object-fit:cover}
.einl-bild .f1{left:34mm;top:30mm;transform:rotate(-2.2deg)}.einl-bild .f1 img{width:84mm;height:112mm}
.einl-bild .f2{left:16mm;top:138mm;transform:rotate(4deg)}.einl-bild .f2 img{width:44mm;height:46mm;object-fit:contain;background:#fff}
.brief{background:#fbf5ea;padding:24mm 20mm 20mm 24mm;display:flex;flex-direction:column;justify-content:center;color:#000;font:10pt/1.55 Fraunces,serif}
.brief .anrede{font:700 22pt Caveat,cursive;color:#b4572a;margin-bottom:5mm}
.brief p{margin:0 0 3mm;text-align:left;hyphens:auto}
.brief .gruss{font:500 18pt/1.25 Caveat,cursive;color:#b4572a;margin-top:7mm}
"""

FIT_JS = """<script>
function splitToc(){let pg=document.querySelector('.toc'),n=1;if(!pg){console.log('TOC 0');return;}
 for(;;){const sp=pg.querySelector('.sp'),r=sp.getBoundingClientRect(),kids=[...sp.children];
  const i=kids.findIndex(k=>k.getBoundingClientRect().left>=r.right-2);if(i<0)break;
  const np=pg.cloneNode(false);np.innerHTML='<div class="sp"></div><div class="nr">'+(TOC0+n)+'</div>';pg.after(np);
  kids.slice(i).forEach(k=>np.querySelector('.sp').appendChild(k));pg=np;n++;}
 console.log('TOC '+n);}
document.fonts.ready.then(()=>{splitToc();for(const pg of document.querySelectorAll('.page.rz')){
 const L=pg.querySelector('.left'),R=pg.querySelector('.right'),q=pg.querySelector('.qr');
 const unten=c=>c.lastElementChild?c.lastElementChild.getBoundingClientRect().bottom:0;
 if(q&&!pg.classList.contains('qrlinks'))(pg.classList.contains('mitfotos')?(unten(R)<unten(L)?R:L):(R.scrollHeight<L.scrollHeight?R:L)).appendChild(q);
 const limit=pg.getBoundingClientRect().bottom-pg.querySelector('.nr').offsetHeight-28;
 let fs=parseFloat(getComputedStyle(pg).fontSize);
 const LR=[...pg.querySelectorAll('.left,.right')];const low=()=>Math.max(...LR.map(c=>c.getBoundingClientRect().bottom));
 const ku=pg.querySelector('.ki.unten');if(ku){const mm=pg.getBoundingClientRect().width/BASIS_B;
  const frei=()=>(ku.getBoundingClientRect().bottom-low())/mm-4;let kh=Math.min(70,frei());
  while(kh<KI_MIN&&fs>9){fs-=.3;pg.style.fontSize=fs+'px';kh=Math.min(70,frei());}
  ku.style.setProperty('--kh',Math.max(kh,KI_MIN)+'mm');if(kh<KI_MIN)console.log('ZU LANG ki '+pg.dataset.id);}
 const fo=pg.querySelector('.fotos');if(fo){let fh=pg.classList.contains('doppel')?34:42;while(low()>limit&&fh>32){fh-=2;fo.style.setProperty('--fh',fh+'mm');}}
 while(low()>limit&&fs>9){fs-=.3;pg.style.fontSize=fs+'px';}
 if(fs<11)console.log("ZU LANG klein "+pg.dataset.id+" "+fs.toFixed(1));if(low()>limit){pg.classList.add('zu-lang');console.log('ZU LANG '+pg.dataset.id);}}
 for(const pg of document.querySelectorAll(".page"))pg.style.boxShadow="0 0 0 "+BB+"mm "+getComputedStyle(pg).backgroundColor;
 document.body.dataset.fertig=1;});
</script>"""


def quer(f):
    from PIL import Image
    pfad = os.path.join(FOTOS, f)
    if not os.path.exists(pfad):
        return False
    w, h = Image.open(pfad).size
    return w > h * 1.1


def ki_bild(p, r, n):
    """Setzt das KI-Bild eines eigenen Rezepts ein (Layout siehe KI_LAYOUT)."""
    pfad = next((os.path.join(KI, r["id"] + x) for x in (".jpg", ".png") if os.path.exists(os.path.join(KI, r["id"] + x))), "")
    inhalt = (f'<img src="file://{pfad}">' if os.path.exists(pfad)
              else f'<div data-platzhalter="1">KI-Bild folgt<br><small>{e(r["id"])}.jpg</small></div>')
    if KI_LAYOUT == "unten":
        links, rechts = (BUND, AUSSEN) if n % 2 else (AUSSEN, BUND)
        fig = f'<figure class="ki unten" style="--kl:{links}mm;--kr:{rechts}mm">{inhalt}</figure>'
        return p.replace('<div class="nr">', fig + '<div class="nr">', 1)
    p = p.replace('<h1>', '<div class="kopf"><div class="kt"><h1>', 1)
    p = p.replace('<div class="cols">', f'</div><figure class="ki oben">{inhalt}</figure></div><div class="cols">', 1)
    return p.replace('class="page rz', 'class="page mitfotos rz', 1)


def doppelseite(rs, n, css_parts):
    """Zwei (oder mehr) Rezepte einer Person auf einer Seite: gemeinsamer Kopf mit Fotos, darunter je Rezept Titel,
    Zutaten (mit eigenem QR-Code) und Zubereitung."""
    r0 = rs[0]; sel = f".s{n}"
    c, t = themen.css(r0["kapitel"], sel); css_parts.append(c)
    fotos = [f for f in r0.get("fotos", [])]
    figs = "".join(f'<figure><img src="file://{os.path.join(FOTOS, f)}"></figure>' if os.path.exists(os.path.join(FOTOS, f))
                   else f'<figure class="fehlt" data-platzhalter="1"><div>Foto folgt<br><small>{e(f)}</small></div></figure>' for f in fotos)
    teile = ""
    for r in rs:
        url = f"{d.BASE}/{r['id']}/"
        steps = "".join(f"<li>{e(x.replace(' (von mir ergänzt)', ''))}</li>" for x in r["schritte"])
        note = f'<div class="note">{e(r["notiz"])}</div>' if r.get("notiz") else ""
        m = "".join(f"<span>{e(x)}</span>" for x in d.meta(r))
        teile += (f'<div class="teil"><div class="qr">{d.qr_svg(url)}<div class="qrt"><b>Scannen</b><br>Kochansicht &amp;<br>Bring!-Einkaufsliste</div></div>'
                  f'<h1>{e(r["titel"])}</h1><div class="meta">{m}</div><div class="cols">'
                  f'<div class="left"><h2>Zutaten</h2><ul class="zut">{d.zutaten(r)}</ul></div>'
                  f'<div class="right"><h2>Zubereitung</h2><ol class="steps">{steps}</ol>{note}</div></div></div>')
    alle = [k for _, _, ks, _ in OBER for k in ks]; i = alle.index(r0["kapitel"])
    top = 8 + i * (BASIS_H - 32) / (len(alle) - 1)
    farbe = themen.THEMEN.get(r0["kapitel"], themen.STANDARD)["a"]
    reg = f'<div class="reg {"r" if n % 2 else "l"}" style="top:{top:.1f}mm;background:{farbe}"><span>{REGISTER.get(r0["kapitel"], r0["kapitel"])}</span></div>'
    return (f'<section data-ober="{e(r0["oberkapitel"])}" data-id="{r0["id"]}" class="page mitfotos qrlinks doppel dicht rz {"su" if n % 2 else "sg"} landhaus s{n}">'
            f'{reg}<div class="kap">{e(r0["kapitel"])}</div>'
            f'<div class="kopf"><div class="kt"><div class="von vgross">von {e(r0["freund"])}</div></div><div class="fotos">{figs}</div></div>'
            f'{teile}<div class="nr">{n}</div></section>')


def einleitung():
    """Einleitung als Doppelseite (links Fotos, rechts Brief). Text wird unverändert übernommen."""
    t = os.path.join(PRIVAT, "einleitung.txt")
    if not os.path.exists(t):
        return []
    zeilen = [z.rstrip() for z in open(t, encoding="utf-8").read().lstrip("\ufeff").splitlines()]
    while zeilen and not zeilen[-1]:
        zeilen.pop()
    anrede = zeilen[0]
    rest = zeilen[1:]
    # Grußformel = letzter Block nach der letzten Leerzeile
    j = max(i for i, z in enumerate(rest) if not z)
    body, gruss = [z for z in rest[:j] if z], rest[j + 1:]
    figs = ""
    for cls, f in (("f1", "einleitung-mcdonalds.jpg"), ("f2", "einleitung-fruehstuecksfleisch.jpg")):
        if os.path.exists(os.path.join(PRIVAT, f)):
            figs += f'<figure class="{cls}"><img src="file://{os.path.join(PRIVAT, f)}"></figure>'
    return [f'<section class="page einl-bild">{figs}</section>',
            f'<section class="page brief"><div class="anrede">{e(anrede)}</div>{"".join(f"<p>{e(z)}</p>" for z in body)}'
            f'<div class="gruss">{"<br>".join(e(z) for z in gruss)}</div></section>']


def build(out, toc_pages=2, nur=None):
    by = rezepte()
    # Seitenplan: 1 Titel, 2 Widmung, dann Inhaltsverzeichnis, dann je Überkapitel Trennseite + Rezepte
    toc_items = []
    for o, _, kaps, _ in OBER:
        toc_items.append(("o", o))
        for k in kaps:
            if len(kaps) > 1:
                toc_items.append(("u", k))
            toc_items += [("r", r) for r in by.get(k, [])]
    hinweis = toc_pages % 2 == 1  # ungerade -> Hinweisseite füllt auf, damit Trennseiten rechts beginnen
    einl = einleitung()
    toc0 = 3 + (2 if einl else 0)  # erste Inhaltsseite: nach Titel, ggf. Einleitung (Doppelseite) und Widmung
    nr = toc0 + toc_pages + (1 if hinweis else 0)
    seiten_nr, plan = {}, []
    for o, farbe, kaps, spruch in OBER:
        if nr % 2 == 0:
            plan.append(("leer", None, nr)); nr += 1
        plan.append(("trenn", (o, farbe, kaps, spruch), nr)); nr += 1
        for k in kaps:
            for r in by.get(k, []):
                g = r.get("gemeinsame_seite")  # mehrere Rezepte einer Person teilen sich eine Seite (z. B. Pauline & Jonas)
                if g and plan and plan[-1][0] == "doppel" and plan[-1][1][0].get("gemeinsame_seite") == g:
                    plan[-1][1].append(r); seiten_nr[r["id"]] = plan[-1][2]; continue
                seiten_nr[r["id"]] = nr
                if g:
                    plan.append(("doppel", [r], nr)); nr += 1
                elif r["id"] in ZWEISEITIG:
                    k2, zg = ZWEISEITIG[r["id"]] or ((len(r["schritte"]) + 1) // 2, None)
                    zi = next((i for i, z in enumerate(r["zutaten"]) if z["zutat"] == zg), len(r["zutaten"]))
                    a = dict(r, zutaten=r["zutaten"][:zi], schritte=r["schritte"][:k2], notiz=None, _ohne_qr=True)
                    b = dict(r, zutaten=r["zutaten"][zi:], schritte=r["schritte"][k2:], _start=k2, _fort=True)
                    plan.append(("rz", a, nr)); plan.append(("rz", b, nr + 1)); nr += 2
                else:
                    plan.append(("rz", r, nr)); nr += 1
        if o == FREUNDE:  # noch fehlende Freundes-Seiten freihalten, damit Seitenzahl und Umschlag schon stimmen
            for _ in range(FREUNDE_ERWARTET - len({r.get("freund") for r in by.get(FREUNDE, [])})):
                plan.append(("platzhalter", None, nr)); nr += 1
    for k in range(NOTIZSEITEN):
        plan.append(("notiz", k, nr)); nr += 1

    css_parts, pages = [], []
    pages.append(f'''<section class="page titel"><div class="kranz">{"".join(motiv(k) for k in ["Pfanne & Co","Suppen","Pasta","Fisch","Salate, Dips & Saucen","Kuchen & Backen","Desserts","Getränke"])}</div>
<h1>{e(TITEL)}</h1><div class="ut">{e(UNTERTITEL)}</div><div class="linie"></div><div class="fuer">{len(seiten_nr)} Rezepte</div></section>''')
    WIDMUNG = "Für dich – damit unsere Lieblingsrezepte nie verloren gehen."
    HINWEIS = ('<h1>So benutzt du dieses Buch</h1>' + d.qr_svg(d.BASE + "/") + '<p>Dieser QR-Code führt zu unserem <b>Wochenplan</b>: Dort stehen alle Rezepte, die du gescannt hast. Mit einem Tipp teilst du sie einem Wochentag zu, mit × sind sie wieder weg.</p><p>Neben jedem Rezept findest du einen eigenen <b>QR-Code</b>. Mit der Handy-Kamera scannen, dann öffnet sich das Rezept als Kochansicht und steht gleich auf dem Wochenplan. Mit einem Tipp landen alle Zutaten auf der <b>Bring!-Einkaufsliste</b>.</p><p class="hand">Viel Spaß beim Nachkochen!</p>')
    if einl:
        pages += einl
    if hinweis:
        pages.append(f'<section class="page widmung">{WIDMUNG}</section>')
    else:  # Widmung und Hinweis teilen sich Seite 2
        pages.append(f'<section class="page hinweis kombi"><p class="wd">{WIDMUNG}</p>{HINWEIS}</section>')
    for t in range(1):
        chunk = toc_items
        rows = []
        for typ, x in chunk:
            if typ == "o":
                farbe = next(f for o, f, *_ in OBER if o == x)
                rows.append(f'<div class="o" style="color:{farbe}">{e(x)}</div>')
            elif typ == "u":
                rows.append(f'<div class="u" style="color:{themen.THEMEN.get(x, themen.STANDARD)["a"]}">{e(x)}</div>')
            else:
                rows.append(f'<div class="r"><span>{e(x["titel"])}</span><span>{seiten_nr[x["id"]]}</span></div>')
        h = "<h1>Inhalt</h1>" if t == 0 else ""
        pages.append(f'<section class="page toc">{h}<div class="sp">{"".join(rows)}</div><div class="nr">{toc0 + t}</div></section>')
    if hinweis:
        pages.append(f'<section class="page hinweis">{HINWEIS}<div class="nr">{toc0 + toc_pages}</div></section>')

    for typ, x, n in plan:
        if typ == "leer":
            pages.append('<section class="page leer"></section>')
        elif typ == "notiz":
            kopf = '<h1>Notizen</h1>' if x == 0 else ''
            pages.append(f'<section class="page notizen {"su" if n % 2 else "sg"}">{kopf}{"<div class=zl></div>" * (24 if x == 0 else 28)}<div class="nr">{n}</div></section>')
        elif typ == "platzhalter":
            pages.append(f'<section data-ober="{e(FREUNDE)}" data-platzhalter="1" class="page platzhalter"><div><b>PLATZHALTER</b><br>'
                         f'Hier kommt noch das Rezept einer weiteren Person.<br>Vor dem Druck ersetzen!</div><div class="nr">{n}</div></section>')
        elif typ == "doppel":
            pages.append(doppelseite(x, n, css_parts))
        elif typ == "trenn":
            o, farbe, kaps, spruch = x
            li = "".join(f'<li><div class="mv">{motiv(k)}</div>{e(k)}<span>{len(by.get(k, []))} Rezepte</span></li>' for k in kaps) if len(kaps) > 1 else ""
            if o == FREUNDE:
                pers = {}
                for r in by.get(FREUNDE, []):
                    pers.setdefault(r.get("freund", ""), []).append(r)
                li = "".join(f'<li><span class="wer">{e(w)}</span><span class="was">{" · ".join(e(r["titel"]) for r in rs)}</span><span>{seiten_nr[rs[0]["id"]]}</span></li>'
                             for w, rs in pers.items())
            pages.append(f'<section data-ober="{e(o)}" class="page trenn" style="background:{farbe};--bg:{farbe}"><div class="k">Kapitel {[a[0] for a in OBER].index(o) + 1}</div><h1>{e(o)}</h1><div class="spruch">{e(spruch)}</div><ul>{li}</ul><div class="nr">{n}</div></section>')
        else:
            r = x; sel = f'.s{n}'
            if r.get("druck_zutaten"):  # kompaktere Zutatenliste nur fürs Buch (Webseite/Bring! nutzen weiter "zutaten")
                r = dict(r, zutaten=r["druck_zutaten"])
            c, t = themen.css(r["kapitel"], sel); css_parts.append(c)
            p = d.page(r, n, "landhaus").replace('<section class="page landhaus', f'<section data-ober="{e(r["oberkapitel"])}" data-id="{r["id"]}" class="page rz {"su" if n % 2 else "sg"} landhaus s{n}', 1)
            if r.get("freund"):
                p = p.replace('</h1>', f'</h1><div class="von">von {e(r["freund"])}</div>', 1)
                fotos = r.get("fotos", [])
                if fotos:  # Fotos stehen rechts neben Titel und Untertitel (statt des Kapitel-Motivs)
                    # fehlt ein Foto noch (z. B. Beppis Personenfoto), hält ein beschrifteter Rahmen den Platz frei
                    ganz = set(r.get("fotos_ganz", []))  # diese Fotos unbeschnitten im eigenen Seitenverhältnis zeigen (z. B. Gruppenfotos)
                    figs = "".join(f'<figure><img src="file://{os.path.join(FOTOS, f)}"{" class=ganz" if f in ganz else ""}></figure>' if os.path.exists(os.path.join(FOTOS, f))
                                   else f'<figure class="fehlt" data-platzhalter="1"><div>Foto folgt<br><small>{e(f)}</small></div></figure>' for f in fotos)
                    p = p.replace('<h1>', '<div class="kopf"><div class="kt"><h1>', 1)
                    art = " viele" if len(fotos) > 2 else " eins" if len(fotos) == 1 else ""
                    if len(fotos) > 2 and all(quer(f) for f in fotos):
                        art += " quer"  # nur Querformate (z. B. Gruppenfoto): Rahmen 4:3 statt hoch/quadratisch
                    p = p.replace('<div class="cols">', f'</div><div class="fotos{art}">{figs}</div></div><div class="cols">', 1)
                    p = p.replace('class="page rz', 'class="page mitfotos rz', 1)
                if r.get("foto_gross") and os.path.exists(os.path.join(FOTOS, r["foto_gross"])):  # ein Foto zusätzlich groß unter der Zubereitung
                    p = p.replace('</ol>', f'</ol><figure class="gross"><img src="file://{os.path.join(FOTOS, r["foto_gross"])}"></figure>', 1)
                    p = p.replace('class="page ', 'class="page qrlinks ', 1)  # QR-Code bleibt links unter den Zutaten
                if r.get("widmung"):
                    p = p.replace('</ol>', f'</ol><div class="widm">{e(r["widmung"])}</div>', 1)
            if not r.get("freund") and os.path.isdir(KI) and not r.get("_fort"):
                p = ki_bild(p, r, n)
            kap = e(r["kapitel"]) if r["kapitel"] == r["oberkapitel"] else f'<span class="ok">{e(r["oberkapitel"])} · </span>{e(r["kapitel"])}'
            p = p.replace(f'<div class="kap">{e(r["kapitel"])}</div>', t["motiv"] + f'<div class="kap">{kap}</div>', 1)
            if r.get("_ohne_qr"):
                p = p.replace('<div class="qr">', '<div class="qr" style="display:none">', 1)
            if r.get("_fort"):
                if not r["zutaten"]: p = p.replace('<h2>Zutaten</h2>', '', 1)
                p = p.replace('<ol class="steps">', f'<ol class="steps" style="counter-reset:s {r["_start"]}">', 1)
                p = p.replace('<div class="meta">', '<div class="fort">Fortsetzung</div><div class="meta" style="display:none">', 1)
            alle = [k for _, _, ks, _ in OBER for k in ks]; i = alle.index(r["kapitel"])
            top = 8 + i * (BASIS_H - 32) / (len(alle) - 1)  # Reiter 16 mm hoch, oben/unten mind. 8 mm (9 mm effektiv) Abstand
            farbe = themen.THEMEN.get(r["kapitel"], themen.STANDARD)["a"]
            seite = "r" if n % 2 else "l"
            p = p.replace('<div class="kap">', f'<div class="reg {seite}" style="top:{top:.1f}mm;background:{farbe}"><span>{REGISTER.get(r["kapitel"], r["kapitel"])}</span></div><div class="kap">', 1)
            pages.append(p)

    if nur:  # nur ein Überkapitel (Trennseite + Rezepte) zur Durchsicht
        pages = [p for p in pages if f'data-ober="{e(nur)}"' in p]
    name, font, css = d.STYLES["landhaus"]
    doc = (f'<!doctype html><html lang="de"><head><meta charset="utf-8">'
           f'<style>{schriften_css()}{d.COMMON}{css}{BUCH_CSS}{format_css()}{"".join(css_parts)}{DRUCK_CSS}</style></head>'
           f'<body>{"".join(pages)}<script>const BB={BB:.4f},TOC0={toc0},BASIS_B={BASIS_B},KI_MIN=38</script>{FIT_JS}</body></html>')
    doc = doc.replace("😊", "☺")  # Druck: einfarbiges Smiley statt Farb-Emoji
    open(out, "w", encoding="utf-8").write(doc)
    print(out, len(pages), "Seiten")


if __name__ == "__main__":
    import sys, subprocess
    out = f"{ROOT}/design/buch.html"; pdf = sys.argv[1] if len(sys.argv) > 1 else f"{ROOT}/design/buch.pdf"
    nur = None
    if "--nur" in sys.argv:  # z. B.: python3 werkzeuge/kochbuch.py freunde.pdf --nur "Rezepte von Freunden"
        i = sys.argv.index("--nur"); nur = sys.argv[i + 1]; del sys.argv[i:i + 2]
        pdf = sys.argv[1] if len(sys.argv) > 1 else f"{ROOT}/design/kapitel.pdf"
    ganz = f"{ROOT}/design/buch.pdf" if nur else pdf  # Seitenzahlen kommen immer aus dem ganzen Buch
    n = 2
    for _ in range(3):
        build(out, n)
        res = subprocess.run(["node", f"{ROOT}/werkzeuge/render_buch.js", out, ganz], capture_output=True, text=True)
        print(res.stdout.strip(), res.stderr.strip()[-500:])
        got = int(next(l for l in res.stdout.splitlines() if l.startswith("TOC")).split()[1])
        if got == n: break
        n = got
    if nur:
        build(out, n, nur)
        res = subprocess.run(["node", f"{ROOT}/werkzeuge/render_buch.js", out, pdf], capture_output=True, text=True)
        print(res.stdout.strip(), res.stderr.strip()[-500:])
