"""Vorrat (werkzeuge/vorrat.txt) aus der Zutatenliste für Bring! herausnehmen.

    bring_zutaten(r)  -> Liste der Zutaten-Texte, die Bring! bekommt

Ganze Zeile Vorrat („Salz“, „1 Prise Salz“, „Öl zum Braten“, „Salz und Pfeffer“) -> fällt weg.
Gemischt („Muskatnuss, Pfeffer, Salz“) -> nur der Rest bleibt („Muskatnuss“).
Alternativen („Butterschmalz oder Öl“) -> fällt weg, wenn eine davon im Vorrat ist.
Alles andere bleibt unverändert, auch Ähnliches wie „Kräutersalz“, „Sesamöl“ oder „getrocknete Tomaten (in Öl)“.
"""
import os, re

_DATEI = os.path.join(os.path.dirname(os.path.abspath(__file__)), "vorrat.txt")
TRENNER = re.compile(r"\s*(?<!\d),(?!\d)\s*|\s+(?:und|&|oder|sowie)\s+")
MENGE = re.compile(r"^(?:ca\.\s*)?(?:[\d½¼¾⅓⅔]+(?:[.,]\d+)?(?:\s*[½¼¾⅓⅔])?\s*(?:[–-]\s*[\d½¼¾⅓⅔]+)?\s*)?"
                   r"(?:kg|g|mg|ml|l|el|tl|prisen?|schuss|msp\.?|n\.\s*b\.|nach belieben|etwas|wenig|kleine?)?\s+", re.I)
FUELL = re.compile(r"\b(?:etwas|wenig|nach belieben|n\.\s*b\.|frisch gemahlen(?:er|en)?|gemahlen(?:er|en)?|"
                   r"zum (?:an)?braten|zum frittieren|zum einfetten|zum kochen|zum würzen|für (?:den|die|das) \w+|neutral|schwarz|weiß)\b", re.I)


def _laden():
    return {_norm(z) for z in open(_DATEI, encoding="utf-8").read().splitlines() if z.strip() and not z.startswith("#")}


def _norm(t):
    t = re.sub(r"\([^)]*\)", " ", t.lower())
    t = MENGE.sub("", t.strip() + " ").strip()
    t = FUELL.sub(" ", t)
    return re.sub(r"\s+", " ", t).strip()


VORRAT = _laden()


def ist_vorrat(teil):
    n = _norm(teil)
    return n == "" or n in VORRAT


def bring_zutat(text):
    """Text für Bring! oder None, wenn alles davon im Vorrat ist."""
    if re.search(r"\boder\b", text) and any(ist_vorrat(t) for t in re.split(r"\s+oder\s+", re.sub(r"\([^)]*\)", "", text))):
        return None
    teile = TRENNER.split(text)
    if not any(_norm(t) in VORRAT for t in teile):   # nichts aus dem Vorrat drin: unverändert
        return text
    rest = [t for t in teile if not ist_vorrat(t)]
    if not rest:
        return None
    if len(rest) == len(teile):
        return text
    return ", ".join(rest)


if __name__ == "__main__":  # Übersicht: python3 werkzeuge/vorrat.py
    import glob, json
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    seen = {}
    for f in sorted(glob.glob(os.path.join(root, "rezepte", "*.json"))):
        for z in json.load(open(f, encoding="utf-8"))["zutaten"]:
            t = f"{z['menge']} {z['zutat']}".strip()
            b = bring_zutat(t)
            if b != t:
                seen[t] = b
    for t, b in sorted(seen.items(), key=lambda x: x[0].lower()):
        print(f"{t!r:50} -> {b!r}")
