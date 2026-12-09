"""Macht aus dem Chromium-PDF ein druckfertiges PDF/X-3:2002 für Blurb (CMYK, FOGRA39, Fließtext 100 % K).

    python3 werkzeuge/druck.py innen  <chromium.pdf> <innenteil.pdf>
    python3 werkzeuge/druck.py umschlag <chromium.pdf> <umschlag.pdf> <beschnitt_mm> <breite_mm> <hoehe_mm>

Schritte:
 1. Reines Schwarz (RGB 0/0/0, z. B. Fließtext und QR-Codes) wird zu 0/0/0/100 CMYK, damit Ghostscript es nicht
    in ein Vierfarbschwarz umrechnet. Reines Weiß wird zu 0/0/0/0.
 2. Ghostscript wandelt alle übrigen Farben und Fotos mit dem Profil FOGRA39 nach CMYK und schreibt PDF/X-3:2002
    (OutputIntent mit eingebettetem ICC-Profil, alle Schriften eingebettet, keine Neuberechnung der Fotos).
 3. MediaBox/BleedBox/TrimBox werden exakt gesetzt (Endformat + Beschnitt).
"""
import os, re, subprocess, sys, tempfile
import pikepdf

ICC = "/usr/share/color/icc/colord/FOGRA39L_coated.icc"   # Paket colord-data (FOGRA39L Coated)
PT = 72 / 25.4

PDFX_DEF = r"""
[ /GTS_PDFXVersion (PDF/X-3:2002) /Title (%(title)s) /Trapped /False /DOCINFO pdfmark
/ICCProfile (%(icc)s) def
[/_objdef {icc_PDFX} /type /stream /OBJ pdfmark
[{icc_PDFX} << /N 4 >> /PUT pdfmark
[{icc_PDFX} ICCProfile (r) file /PUT pdfmark
[/_objdef {OutputIntent_PDFX} /type /dict /OBJ pdfmark
[{OutputIntent_PDFX} << /Type /OutputIntent /S /GTS_PDFX
  /OutputCondition (Offset commercial and specialty printing according to ISO 12647-2:2004 / Amd 1, paper type 1 or 2)
  /OutputConditionIdentifier (FOGRA39) /RegistryName (http://www.color.org) /Info (Coated FOGRA39 \(ISO 12647-2:2004\))
  /DestOutputProfile {icc_PDFX} >> /PUT pdfmark
[{Catalog} << /OutputIntents [ {OutputIntent_PDFX} ] >> /PUT pdfmark
"""

ERSATZ = [  # (Muster, Ersatz) für Inhaltsströme; nur exakte Werte, keine Grautöne
    (rb"(?<![\d.])0 0 0 rg\b", b"0 0 0 1 k"), (rb"(?<![\d.])0 0 0 RG\b", b"0 0 0 1 K"),
    (rb"(?<![\d.])1 1 1 rg\b", b"0 0 0 0 k"), (rb"(?<![\d.])1 1 1 RG\b", b"0 0 0 0 K"),
]


def _stroeme(pdf):
    seen = set()
    def walk(res):
        if res is None:
            return
        for x in (res.get("/XObject") or {}).values():
            if x.get("/Subtype") == "/Form" and x.objgen not in seen:
                seen.add(x.objgen); yield x; yield from walk(x.get("/Resources"))
        for pat in (res.get("/Pattern") or {}).values():
            if isinstance(pat, pikepdf.Stream) and pat.objgen not in seen and pat.get("/PatternType") == 1:
                seen.add(pat.objgen); yield pat; yield from walk(pat.get("/Resources"))
    for page in pdf.pages:
        for c in ([page.obj["/Contents"]] if isinstance(page.obj["/Contents"], pikepdf.Stream) else list(page.obj["/Contents"])):
            yield c
        yield from walk(page.obj.get("/Resources"))


def schwarz_k(src, dst):
    pdf = pikepdf.open(src); n = 0
    for s in _stroeme(pdf):
        # Chromium legt manche gedrehten Elemente in eine "Transparenzgruppe", obwohl nichts darin transparent ist.
        # Ghostscript würde solche Seiten für PDF/X-3 komplett in ein Bild umrechnen; die (wirkungslose) Gruppe entfällt.
        # Echte Transparenz (Deckkraft < 1, weiche Masken) prüft werkzeuge/preflight.py und bricht dann ab.
        if s.get("/Subtype") == "/Form" and "/Group" in s:
            del s["/Group"]
        data = s.read_bytes(); neu = data
        for pat, rep in ERSATZ:
            neu, k = re.subn(pat, rep, neu); n += k
        if neu != data:
            s.write(neu)
    pdf.save(dst); return n


def ghostscript(src, dst, title, groesse_mm=None):
    with tempfile.NamedTemporaryFile("w", suffix=".ps", delete=False) as f:
        f.write(PDFX_DEF % dict(title=title, icc=ICC)); deff = f.name
    cmd = ["gs", "-q", "-dBATCH", "-dNOPAUSE", "-dSAFER", f"-sOutputFile={dst}", f"--permit-file-read={ICC}", "-sDEVICE=pdfwrite",
           "-dPDFX=true", "-dPDFXCompatibilityPolicy=1", "-dCompatibilityLevel=1.3",
           "-sColorConversionStrategy=CMYK", "-dProcessColorModel=/DeviceCMYK", f"-sOutputICCProfile={ICC}",
           "-dRenderIntent=1", "-dEmbedAllFonts=true", "-dSubsetFonts=true",
           "-dDownsampleColorImages=false", "-dDownsampleGrayImages=false", "-dDownsampleMonoImages=false",
           "-dAutoFilterColorImages=false", "-sColorImageFilter=DCTEncode", "-dAutoFilterGrayImages=false", "-sGrayImageFilter=DCTEncode",
           "-c", "<< /ColorImageDict << /QFactor 0.15 /Blend 1 /HSamples [1 1 1 1] /VSamples [1 1 1 1] >> "
                 "/GrayImageDict << /QFactor 0.15 /Blend 1 /HSamples [1 1 1 1] /VSamples [1 1 1 1] >> >> setdistillerparams",
           "-f", deff, src]
    if groesse_mm:  # Chromium rundet die Seitengröße um bis zu 0,1 mm; Ghostscript bringt sie auf das exakte Maß
        cmd[1:1] = ["-dFIXEDMEDIA", "-dPDFFitPage", f"-dDEVICEWIDTHPOINTS={groesse_mm[0] * PT:.3f}", f"-dDEVICEHEIGHTPOINTS={groesse_mm[1] * PT:.3f}"]
    subprocess.run(cmd, check=True)
    os.unlink(deff)


def boxen(path, breite_mm, hoehe_mm, trim):
    """trim(i) -> (x0, y0, x1, y1) in mm für Seite i (0-basiert)."""
    pdf = pikepdf.open(path, allow_overwriting_input=True)
    titel = str(pdf.docinfo.get("/Title", ""))
    with pdf.open_metadata(set_pikepdf_as_editor=False, update_docinfo=False) as xmp:  # XMP-Titel = Dokumenttitel
        xmp["dc:title"] = titel
    mb = [0, 0, round(breite_mm * PT, 3), round(hoehe_mm * PT, 3)]
    for i, p in enumerate(pdf.pages):
        p.obj["/MediaBox"] = pikepdf.Array(mb); p.obj["/BleedBox"] = pikepdf.Array(mb)
        p.obj["/TrimBox"] = pikepdf.Array([round(v * PT, 3) for v in trim(i)])
        for k in ("/CropBox", "/ArtBox"):
            if k in p.obj: del p.obj[k]
    pdf.save(path, force_version="1.3")


def innenteil(src, dst, endformat=(203.2, 254.0), beschnitt=3.175, bund=False):
    tmp = dst + ".k.pdf"
    print("Schwarz -> 100 % K:", schwarz_k(src, tmp), "Farbangaben")
    w = endformat[0] + beschnitt * (2 if bund else 1); h = endformat[1] + 2 * beschnitt
    ghostscript(tmp, dst, "Unser Familienkochbuch - Innenteil", (w, h)); os.unlink(tmp)
    def trim(i):  # Seite 1 (i=0) ist eine rechte Seite: Beschnitt rechts; linke Seiten: Beschnitt links
        links = beschnitt if (bund or i % 2 == 1) else 0
        return (links, beschnitt, links + endformat[0], beschnitt + endformat[1])
    boxen(dst, w, h, trim)


def umschlag(src, dst, beschnitt, w, h):
    tmp = dst + ".k.pdf"
    print("Schwarz -> 100 % K:", schwarz_k(src, tmp), "Farbangaben")
    ghostscript(tmp, dst, "Unser Familienkochbuch - Umschlag", (w, h)); os.unlink(tmp)
    boxen(dst, w, h, lambda i: (beschnitt, beschnitt, w - beschnitt, h - beschnitt))


if __name__ == "__main__":
    art = sys.argv[1]
    if art == "innen":
        innenteil(sys.argv[2], sys.argv[3])
    else:
        umschlag(sys.argv[2], sys.argv[3], float(sys.argv[4]), float(sys.argv[5]), float(sys.argv[6]))
