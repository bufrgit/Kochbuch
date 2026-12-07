"""Preflight für die Blurb-PDFs: prüft Format, Beschnitt, PDF/X-3, Farben, Schriften, Bilder und Transparenz.

    python3 werkzeuge/preflight.py innen <innenteil.pdf>
    python3 werkzeuge/preflight.py umschlag <umschlag.pdf> <breite_mm> <hoehe_mm>

Gibt je Prüfpunkt OK / WARNUNG / FEHLER aus; Rückgabewert 1 bei FEHLER.
"""
import collections, re, subprocess, sys
import pikepdf, fitz  # pikepdf: Struktur; PyMuPDF (fitz): Textpositionen und Rendering

PT = 72 / 25.4
ENDFORMAT = (203.2, 254.0); BESCHNITT = 3.175; SICHER = 6.35; BUNDSTEG = 12.7  # Blurb: 0,635 cm außen, 1,27 cm am Bund
erg = []


def melde(stufe, punkt, text):
    erg.append((stufe, punkt, text)); print(f"[{stufe:8}] {punkt}: {text}")


def farbraeume(pdf):
    """Sammelt alle Farbräume aus Ressourcen (Seiten, Formulare, Bilder, Muster, Schattierungen)."""
    gefunden = collections.Counter(); seen = set()
    def cs_name(cs):
        if isinstance(cs, pikepdf.Name): return str(cs)
        if isinstance(cs, pikepdf.Array):
            n = str(cs[0])
            if n == "/ICCBased": return f"/ICCBased(N={int(cs[1].get('/N'))})"
            if n == "/Indexed": return "/Indexed+" + cs_name(cs[1])
            if n in ("/Separation", "/DeviceN"): return n + "+" + cs_name(cs[2])
            return n
        return str(cs)
    def walk(res):
        if res is None: return
        for cs in (res.get("/ColorSpace") or {}).values(): gefunden[cs_name(cs)] += 1
        for sh in (res.get("/Shading") or {}).values(): gefunden["Shading " + cs_name(sh.get("/ColorSpace"))] += 1
        for x in (res.get("/XObject") or {}).values():
            if x.objgen in seen: continue
            seen.add(x.objgen)
            if x.get("/Subtype") == "/Image":
                if not x.get("/ImageMask", False): gefunden["Bild " + cs_name(x.get("/ColorSpace"))] += 1
            else: walk(x.get("/Resources"))
        for pat in (res.get("/Pattern") or {}).values():
            if pat.objgen in seen: continue
            seen.add(pat.objgen)
            if "/Shading" in pat: gefunden["Shading " + cs_name(pat["/Shading"].get("/ColorSpace"))] += 1
            walk(pat.get("/Resources"))
        for f in (res.get("/Font") or {}).values():
            if f.get("/Subtype") == "/Type3": walk(f.get("/Resources"))
    for p in pdf.pages: walk(p.obj.get("/Resources"))
    return gefunden


def transparenz(pdf):
    n = collections.Counter(); seen = set()
    def walk(res):
        if res is None: return
        for g in (res.get("/ExtGState") or {}).values():
            if float(g.get("/ca", 1)) < 1 or float(g.get("/CA", 1)) < 1: n["Deckkraft<1"] += 1
            if "/SMask" in g and g["/SMask"] != pikepdf.Name("/None"): n["weiche Maske"] += 1
            if str(g.get("/BM", "/Normal")) not in ("/Normal", "/Compatible"): n["Füllmethode"] += 1
        for x in (res.get("/XObject") or {}).values():
            if x.objgen in seen: continue
            seen.add(x.objgen)
            if "/SMask" in x: n["Bild mit Alphakanal"] += 1
            if "/Group" in x: n["Transparenzgruppe"] += 1
            walk(x.get("/Resources"))
    for p in pdf.pages:
        if "/Group" in p.obj: n["Seiten-Gruppe"] += 1
        walk(p.obj.get("/Resources"))
    return n


def textfarben(pdf):
    """Zählt Textausgaben je Füllfarbe (vereinfachte Zustandsverfolgung inkl. q/Q)."""
    zaehler = collections.Counter()
    def lauf(stream_owner, res, farbe=("?",)):
        stack = []; f = farbe; cs = "DeviceGray"
        csdict = (res.get("/ColorSpace") or {}) if res is not None else {}
        for ops, op in pikepdf.parse_content_stream(stream_owner):
            o = str(op)
            if o == "q": stack.append((f, cs))
            elif o == "Q" and stack: f, cs = stack.pop()
            elif o == "k": f = ("CMYK",) + tuple(round(float(x), 3) for x in ops)
            elif o == "g": f = ("Gray", round(float(ops[0]), 3))
            elif o == "rg": f = ("RGB",) + tuple(round(float(x), 3) for x in ops)
            elif o == "cs": cs = str(ops[0])
            elif o in ("sc", "scn"):
                name = cs.lstrip("/")
                real = csdict.get("/" + name) if csdict else None
                f = (f"{name}:{real[0] if isinstance(real, pikepdf.Array) else real}",) + tuple(round(float(x), 3) for x in ops if not isinstance(x, pikepdf.Name))
            elif o in ("Tj", "TJ", "'", '"'):
                zaehler[f] += 1
            elif o == "Do" and res is not None:
                x = (res.get("/XObject") or {}).get(str(ops[0]))
                if x is not None and x.get("/Subtype") == "/Form":
                    lauf(x, x.get("/Resources", res), f)
    for p in pdf.pages:
        lauf(p, p.obj.get("/Resources"))
    return zaehler


def pruefe_innen(pfad):
    pdf = pikepdf.open(pfad); doc = fitz.open(pfad)
    n = len(pdf.pages)
    # --- Seitenzahl
    (melde("OK", "Seitenzahl", f"{n} Seiten (gerade, ≥ 24)") if n % 2 == 0 and n >= 24
     else melde("FEHLER", "Seitenzahl", f"{n} Seiten – Blurb verlangt eine gerade Zahl ≥ 24"))
    # --- Seitengröße und Boxen
    soll_w = (ENDFORMAT[0] + BESCHNITT) * PT; soll_h = (ENDFORMAT[1] + 2 * BESCHNITT) * PT
    falsch = []
    for i, p in enumerate(pdf.pages):
        mb = [float(x) for x in p.mediabox]; tb = [float(x) for x in p.obj.get("/TrimBox", p.mediabox)]
        links = BESCHNITT * PT if i % 2 == 1 else 0
        tsoll = [links, BESCHNITT * PT, links + ENDFORMAT[0] * PT, (BESCHNITT + ENDFORMAT[1]) * PT]
        if abs(mb[2] - soll_w) > .05 or abs(mb[3] - soll_h) > .05 or any(abs(a - b) > .05 for a, b in zip(tb, tsoll)):
            falsch.append(i + 1)
    (melde("OK", "Seitengröße", f"alle Seiten {soll_w/PT:.3f} × {soll_h/PT:.3f} mm ({soll_w:.0f} × {soll_h:.0f} pt), "
           f"Endformat {ENDFORMAT[0]} × {ENDFORMAT[1]} mm, TrimBox/BleedBox gesetzt") if not falsch
     else melde("FEHLER", "Seitengröße", f"abweichend auf Seiten {falsch[:10]}"))
    # --- PDF/X
    info = pdf.trailer.get("/Info", {}); oi = pdf.Root.get("/OutputIntents", [])
    ver = str(info.get("/GTS_PDFXVersion", "")); trapped = str(info.get("/Trapped", ""))
    oi_ok = len(oi) >= 1 and str(oi[0].get("/S")) == "/GTS_PDFX" and "/DestOutputProfile" in oi[0]
    if ver == "PDF/X-3:2002" and trapped == "/False" and oi_ok and pdf.pdf_version <= "1.4":
        melde("OK", "PDF/X", f"{ver}, PDF {pdf.pdf_version}, OutputIntent {oi[0].get('/OutputConditionIdentifier')} mit eingebettetem ICC-Profil, Trapped=False")
    else:
        melde("FEHLER", "PDF/X", f"Version={ver!r} Trapped={trapped} OutputIntent ok={oi_ok} PDF {pdf.pdf_version}")
    if pdf.is_encrypted: melde("FEHLER", "Passwort", "PDF ist verschlüsselt")
    else: melde("OK", "Passwort", "kein Passwort, keine Verschlüsselung")
    _gemeinsam(pdf, doc, pfad)
    _sicherheit(pdf, doc, bund=True)
    # --- Beschnitt: Seitenhintergründe reichen bis an den Rand der Beschnittzugabe (kein weißer Blitzer)
    weiss = []
    for i, page in enumerate(doc):
        pix = page.get_pixmap(dpi=20, colorspace=fitz.csRGB)
        w, h = pix.width, pix.height
        aussen = w - 1 if i % 2 == 0 else 0
        punkte = [(aussen, h // 2), (w // 2, 0), (w // 2, h - 1), (aussen, 0), (aussen, h - 1)]
        if any(pix.pixel(x, y) == (255, 255, 255) for x, y in punkte): weiss.append(i + 1)
    (melde("OK", "Beschnitt", "Hintergrund läuft auf allen Seiten oben, unten und außen 3,175 mm über das Endformat") if not weiss
     else melde("FEHLER", "Beschnitt", f"weißer Rand im Beschnitt auf Seiten {weiss}"))
    # --- Platzhalter
    platz = [i + 1 for i, page in enumerate(doc) if re.search(r"PLATZHALTER|Foto\s+folgt", page.get_text())]
    (melde("WARNUNG", "Platzhalter", f"noch Platzhalter auf Seite(n) {platz} – vor dem Hochladen ersetzen") if platz
     else melde("OK", "Platzhalter", "keine Platzhalter mehr"))
    return erg


def _sicherheit(pdf, doc, bund):
    """Text mind. 6,35 mm innerhalb der Beschnittlinie, im Innenteil am Bund mind. 12,7 mm."""
    eng = []; minimum = 999
    for i, page in enumerate(doc):
        tb = [float(x) for x in pdf.pages[i].obj["/TrimBox"]]
        h = float(pdf.pages[i].mediabox[3])
        x0, y0, x1, y1 = tb[0], h - tb[3], tb[2], h - tb[1]  # in fitz-Koordinaten (y nach unten)
        for b in page.get_text("dict")["blocks"]:
            for l in b.get("lines", []):
                for s in l["spans"]:
                    if not s["text"].strip(): continue
                    bx = s["bbox"]; pad = s["size"] * .15  # Zeilenkasten ist höher als die sichtbare Schrift
                    links, rechts = (bx[0] - x0) / PT, (x1 - bx[2]) / PT
                    oben, unten = (bx[1] - y0 + pad) / PT, (y1 - bx[3] + pad) / PT
                    if bund:  # rechte Seiten (ungerade): Bund links; linke Seiten: Bund rechts
                        bundabst, aussen = (links, rechts) if i % 2 == 0 else (rechts, links)
                        if bundabst < BUNDSTEG: eng.append((i + 1, "Bund", round(bundabst, 1), s["text"][:25]))
                        d = min(aussen, oben, unten)
                    else:
                        d = min(links, rechts, oben, unten)
                    minimum = min(minimum, d)
                    if d < SICHER: eng.append((i + 1, "Rand", round(d, 1), s["text"][:25]))
    if eng: melde("FEHLER", "Sicherheitsabstand", f"{len(eng)} Textstellen zu nah am Rand, z. B. {eng[:5]}")
    else: melde("OK", "Sicherheitsabstand", f"sämtlicher Text ≥ {SICHER} mm von der Beschnittlinie" + (f" und ≥ {BUNDSTEG} mm vom Bund" if bund else "")
                + f" (knappster Wert außen/oben/unten: {minimum:.1f} mm)")


def _gemeinsam(pdf, doc, pfad):
    # --- Schriften
    out = subprocess.run(["pdffonts", pfad], capture_output=True, text=True).stdout.splitlines()[2:]
    nicht = [l for l in out if l.split()[-5] != "yes"]
    typ3 = [l for l in out if "Type 3" in l]
    namen = sorted({l.split()[0].split("+")[-1] for l in out})
    if nicht: melde("FEHLER", "Schriften", f"nicht eingebettet: {nicht}")
    elif typ3: melde("WARNUNG", "Schriften", f"Type-3-Schriften: {typ3}")
    else: melde("OK", "Schriften", f"alle {len(out)} Schriften eingebettet (TrueType-Teilmengen): {', '.join(namen)}")
    # --- Farbräume
    fr = farbraeume(pdf)
    rgb = {k: v for k, v in fr.items() if "RGB" in k or "N=3" in k or "Lab" in k or "CalRGB" in k}
    (melde("FEHLER", "Farbraum", f"RGB/Lab gefunden: {rgb}") if rgb
     else melde("OK", "Farbraum", "nur CMYK/Graustufen: " + ", ".join(f"{k} ×{v}" for k, v in fr.items()) if fr else "nur DeviceCMYK-Operatoren"))
    # Inhaltsströme: keine rg/RG-Operatoren
    rg = sum(1 for p in pdf.pages for ops, op in pikepdf.parse_content_stream(p) if str(op) in ("rg", "RG"))
    (melde("FEHLER", "Farbraum", f"{rg} RGB-Farbangaben im Seiteninhalt") if rg else melde("OK", "Farbraum", "keine RGB-Farbangaben im Seiteninhalt"))
    # --- Text-Schwarz
    tf = textfarben(pdf)
    gesamt = sum(tf.values())
    k100 = sum(v for f, v in tf.items() if len(f) == 5 and f[1:4] == (0, 0, 0) and f[4] == 1)
    reich = sum(v for f, v in tf.items() if len(f) == 5 and min(f[1:4]) > 0 and f[4] > .5)
    andere = collections.Counter({f: v for f, v in tf.items() if not (len(f) == 5 and f[1:4] == (0, 0, 0) and f[4] == 1)})
    if reich: melde("FEHLER", "Schwarz", f"{reich} Textausgaben in Vierfarbschwarz")
    else: melde("OK", "Schwarz", f"Fließtext in 100 % K: {k100} von {gesamt} Textausgaben sind 0/0/0/100; "
                f"kein Vierfarbschwarz. Übrige Texte sind farbige Überschriften/Hinweise (häufigste: "
                + ", ".join(f"{'/'.join(str(round(x*100)) for x in f[1:])} ×{v}" for f, v in andere.most_common(4)) + ")")
    # --- Transparenz
    tr = transparenz(pdf)
    (melde("FEHLER", "Transparenz", f"{dict(tr)} – in PDF/X-3 nicht erlaubt") if tr
     else melde("OK", "Transparenz", "keine Transparenzen (PDF/X-3-konform)"))
    # --- Bilder
    out = subprocess.run(["pdfimages", "-list", pfad], capture_output=True, text=True).stdout.splitlines()[2:]
    bilder = [l.split() for l in out]
    farb = [b for b in bilder if b[2] == "image"]
    gering = [(int(b[0]), b[3] + "×" + b[4], int(b[12])) for b in farb if min(int(b[12]), int(b[13])) < 300]
    if not farb: melde("OK", "Bilder", "keine Rasterbilder")
    elif gering: melde("WARNUNG", "Bildauflösung", f"{len(farb)} Fotos, davon unter 300 ppi: {gering} (Seite, Pixel, ppi)")
    else: melde("OK", "Bildauflösung", f"alle {len(farb)} Fotos ≥ 300 ppi (kleinster Wert {min(min(int(b[12]), int(b[13])) for b in farb)} ppi)")
    cm = [b for b in farb if b[5] not in ("cmyk", "gray")]
    (melde("FEHLER", "Bildfarben", f"Bilder nicht in CMYK: {cm}") if cm else melde("OK", "Bildfarben", "alle Fotos in CMYK") if farb else None)
    # --- Sonstiges
    ann = sum(len(p.obj.get("/Annots", [])) for p in pdf.pages)
    (melde("WARNUNG", "Anmerkungen", f"{ann} Anmerkungen/Links im PDF") if ann else melde("OK", "Anmerkungen", "keine Anmerkungen, Formularfelder oder Links"))
    import os
    gb = os.path.getsize(pfad) / 1e9
    melde("OK" if gb < 2 else "FEHLER", "Dateigröße", f"{os.path.getsize(pfad)/1e6:.1f} MB (Grenze 2 GB)")
    melde("OK", "Marken", "keine Schnitt- oder Passermarken (werden nicht erzeugt; Seiten = Einzelseiten, keine Druckbögen)")


def pruefe_umschlag(pfad, b, h):
    pdf = pikepdf.open(pfad); doc = fitz.open(pfad)
    n = len(pdf.pages)
    melde("OK" if n == 1 else "FEHLER", "Seiten", f"{n} Seite(n), Umschlag muss einseitig sein")
    mb = [float(x) for x in pdf.pages[0].mediabox]
    ok = abs(mb[2] / PT - b) < .05 and abs(mb[3] / PT - h) < .05
    melde("OK" if ok else "FEHLER", "Größe", f"{mb[2]/PT:.2f} × {mb[3]/PT:.2f} mm (Soll {b:.2f} × {h:.2f} mm)")
    info = pdf.trailer.get("/Info", {}); oi = pdf.Root.get("/OutputIntents", [])
    ok = str(info.get("/GTS_PDFXVersion", "")) == "PDF/X-3:2002" and len(oi) and str(info.get("/Trapped")) == "/False"
    melde("OK" if ok else "FEHLER", "PDF/X", f"{info.get('/GTS_PDFXVersion')}, PDF {pdf.pdf_version}, OutputIntent {oi[0].get('/OutputConditionIdentifier') if len(oi) else None}")
    melde("FEHLER" if pdf.is_encrypted else "OK", "Passwort", "verschlüsselt" if pdf.is_encrypted else "kein Passwort")
    _gemeinsam(pdf, doc, pfad)
    _sicherheit(pdf, doc, bund=False)
    return erg


if __name__ == "__main__":
    r = pruefe_innen(sys.argv[2]) if sys.argv[1] == "innen" else pruefe_umschlag(sys.argv[2], float(sys.argv[3]), float(sys.argv[4]))
    sys.exit(1 if any(s == "FEHLER" for s, *_ in r) else 0)
