"""Erzeugt beide Blurb-Druckdateien und prüft sie (Preflight).

    python3 werkzeuge/blurb.py <ausgabe-ordner>

Ergebnis: kochbuch-innenteil.pdf und kochbuch-umschlag.pdf (PDF/X-3:2002, CMYK FOGRA39) im Ausgabeordner,
dazu preflight.txt. Voraussetzungen: ghostscript, poppler-utils, colord-data (ICC-Profil), Python: pikepdf, pymupdf,
fonttools; Node: playwright. Fotos der Freunde in rezepte/fotos/ (nicht im Repo).
"""
import os, subprocess, sys
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import kochbuch as kb, umschlag as us

ziel = os.path.abspath(sys.argv[1]); os.makedirs(ziel, exist_ok=True)
tmp = os.path.join(kb.ROOT, "design")
py = sys.executable
run = lambda *a: subprocess.run([py, *a], check=True, cwd=kb.ROOT)
run(os.path.join(HIER, "kochbuch.py"), f"{tmp}/innen-rgb.pdf")
run(os.path.join(HIER, "druck.py"), "innen", f"{tmp}/innen-rgb.pdf", f"{ziel}/kochbuch-innenteil.pdf")
m = us.MASSE
run(os.path.join(HIER, "umschlag.py"), f"{tmp}/umschlag-rgb.pdf", f"{ziel}/umschlag-vorschau.png")
run(os.path.join(HIER, "druck.py"), "umschlag", f"{tmp}/umschlag-rgb.pdf", f"{ziel}/kochbuch-umschlag.pdf", str(m["einschlag"]), str(m["breite"]), str(m["hoehe"]))
with open(f"{ziel}/preflight.txt", "w", encoding="utf-8") as f:
    for args in (["innen", f"{ziel}/kochbuch-innenteil.pdf"], ["umschlag", f"{ziel}/kochbuch-umschlag.pdf", str(m["breite"]), str(m["hoehe"])]):
        r = subprocess.run([py, "-W", "ignore", os.path.join(HIER, "preflight.py"), *args], capture_output=True, text=True, cwd=kb.ROOT)
        out = r.stdout
        if args[0] == "umschlag" and "SCHÄTZUNG" in m.get("quelle", ""):
            out += "[WARNUNG ] Umschlagmaße: noch geschätzt – Werte aus dem Blurb-Rechner in werkzeuge/umschlag.py (MASSE) eintragen\n"
        if args[0] == "umschlag":
            import fitz
            n = len(fitz.open(f"{ziel}/kochbuch-innenteil.pdf"))
            if n != m.get("seiten"):
                out += f"[WARNUNG ] Umschlagmaße: gelten für {m.get('seiten')} Seiten, der Innenteil hat {n} – Blurb-Rechner mit {n} Seiten neu abfragen und MASSE anpassen\n"
        f.write(f"== {args[0]} ==\n{out}\n"); print(out)
print("Umschlagmaße:", m)
