"""Welche Zutaten gehören zu welchem Zubereitungsschritt? (für den Kochmodus der Web-App)

    zuordnen(r) -> Liste pro Schritt mit den Nummern der Zutaten (Zählung wie r["zutaten"])

Automatisch über die Namen: Kommt das Hauptwort einer Zutat im Schritt vor („Zwiebeln“ → „Zwiebel würfeln“),
wird die Zutat mit Menge zum Schritt gestellt. Zusammengesetzte Namen wie „Zartbitter-Kuvertüre“ müssen ganz
vorkommen. Steht die Menge schon im Text („100 ml Sahne“), wird nichts ergänzt.
Übersicht: python3 werkzeuge/schritt_zutaten.py [rezept-id]
"""
import re, unicodedata

UNWICHTIG = {"etwas", "prise", "prisen", "stück", "packung", "pck", "dose", "dosen", "glas", "becher", "bund", "zehe",
             "zehen", "scheibe", "scheiben", "tasse", "tassen", "frisch", "frische", "optional", "belieben", "n.b."}


def _norm(t):
    t = unicodedata.normalize("NFD", t.lower().replace("ß", "ss"))
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    t = re.sub(r"(?<!\d)[.!?;:](?!\d)", " | ", t)      # Satzende als eigenes Zeichen
    return re.sub(r"[^a-z0-9| ]", " ", t.replace("-", ""))


def _stamm(w):
    for end in ("ern", "en", "er", "n", "e", "s"):
        if w.endswith(end) and len(w) - len(end) >= 4:
            return w[: -len(end)]
    return w


def suchwoerter(zutat):
    """Suchwörter einer Zutat: Hauptwörter (groß geschrieben) ohne Klammerzusätze; Bindestrich-Wörter als Ganzes."""
    t = re.sub(r"\([^)]*\)", " ", zutat)
    t = re.split(r",| zum | für | oder ", t)[0]
    woerter = [w for w in re.findall(r"[A-ZÄÖÜ][\wäöüÄÖÜß-]*", t) if len(w) >= 2]
    out = []
    for w in woerter:
        n = _norm(w).strip()
        if n in UNWICHTIG or len(n) < 2:
            continue
        out.append(_stamm(n))
    return out


# Kurzform im Text erlaubt, wenn nur so ein Zusatz fehlt: „Knoblauch“ für „Knoblauchzehe“, „Hack“ für „Hackfleisch“
ZUSATZ = ("zeh", "zehe", "fleisch", "stang", "stange", "schot", "schote", "pulv", "pulver", "blatt", "blatter", "saft",
          "zweig", "wurfel", "flock", "flocken", "streifen", "raspel")


def passt(w, t):
    """Passt das Suchwort w (aus der Zutat) zum Wort t im Schritt?"""
    if len(w) < 4:
        return t == w                                   # kurze Wörter nur ganz („Ei“)
    if t.startswith(w) and len(t) - len(w) <= 3:        # Beugung: Zwiebel/Zwiebeln
        return True
    if len(t) >= 4 and w.startswith(t) and w[len(t):] in ZUSATZ:
        return True
    ts = _stamm(t)
    if len(ts) >= 4 and w.endswith(ts) and len(w) - len(ts) <= 8:   # Rinderhackfleisch ← Hackfleisch, Hühnerbrühe ← Brühe
        return True
    # Rinderhack ← Hackfleisch: Wortende der Zutat + Zusatz
    return any(w.endswith(t[:n]) and t[n:] in ZUSATZ for n in range(4, len(t)))


def zuordnen(r):
    zut = r["zutaten"]
    ergebnis = []
    for s in r["schritte"]:
        sn = _norm(s)
        toks = sn.split()
        nr = []
        for i, z in enumerate(zut):
            if not z["menge"].strip() or z["zutat"].rstrip().endswith(":"):
                continue
            treffer = [k for k, t in enumerate(toks) for w in suchwoerter(z["zutat"]) if passt(w, t)]
            if not treffer:
                continue
            # Menge steht schon im Schritt („100 ml Sahne“, „13 Kinderbueno-Riegel“, „die 425 g Schokolade“)?
            def menge_davor(k):
                for j in range(k - 1, max(-1, k - 4), -1):
                    if toks[j] == "|":
                        return False
                    if re.fullmatch(r"\d+", toks[j]):
                        return True
                return False
            if any(menge_davor(k) for k in treffer):
                continue
            nr.append(i)
        ergebnis.append(nr)
    # „Alle anderen / restlichen / übrigen Zutaten“: alles, was bis dahin noch nicht vorkam
    schon = set()
    for k, s in enumerate(r["schritte"]):
        if re.search(r"(alle|die) (anderen|restlichen|übrigen) zutaten|restliche zutaten|übrige zutaten", s.lower()):
            ergebnis[k] = [i for i, z in enumerate(zut) if z["menge"].strip() and not z["zutat"].rstrip().endswith(":")
                           and i not in schon]
        schon.update(ergebnis[k])
    return ergebnis

if __name__ == "__main__":
    import glob, json, os, sys
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    dateien = sorted(glob.glob(os.path.join(root, "rezepte", (sys.argv[1] if len(sys.argv) > 1 else "*") + ".json")))
    for f in dateien:
        r = json.load(open(f, encoding="utf-8"))
        print("==", r["titel"])
        for s, nr in zip(r["schritte"], zuordnen(r)):
            print("  ", s[:70], "\n      ->", "; ".join(f"{r['zutaten'][i]['menge']} {r['zutaten'][i]['zutat']}" for i in nr))
