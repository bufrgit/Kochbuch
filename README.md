# Unser Familienkochbuch

Digitale Rezeptseiten zum gedruckten Familienkochbuch. Die QR-Codes im Buch führen hierher.
Jede Seite enthält die Zutaten (inkl. Übernahme in die Bring!-Einkaufsliste) und eine Kochansicht.

## Aufbau

- `rezepte/` – ein Rezept pro JSON-Datei (Titel, Zutaten, Schritte, Notiz, Quellfoto). Das ist die einzige Datenquelle.
- `werkzeuge/webseite.py` – erzeugt aus den Rezepten die Webseite: Startseite mit Wochenplan, „Heute kochen“, Rezeptsuche und Einkaufsliste, dazu eine Kochansicht pro Rezept. Das Aussehen steckt in `werkzeuge/web/` (app.css, app.js).
- `werkzeuge/kochbuch.py` – setzt das ganze Buch im Landhaus-Design (HTML → PDF über Chromium), siehe „Druck bei Blurb“.
- `werkzeuge/buch.py` – ältere A5-Fassung mit QR-Codes: `python3 werkzeuge/buch.py kochbuch.pdf`

Design-Änderungen passieren nur in den Werkzeugen; die Rezepte müssen dafür nicht neu eingelesen werden.

## Druck bei Blurb (Hardcover 20 × 25 cm)

Ein Befehl erzeugt Innenteil und Umschlag als PDF/X-3:2002 und prüft beide:

    python3 werkzeuge/blurb.py <ausgabe-ordner>

- **Format** (`werkzeuge/kochbuch.py`, oben): Blurb „Standard Hochformat“ 20,32 × 25,4 cm, Beschnitt 3,175 mm oben,
  unten und außen (Seite 206,375 × 260,35 mm = 585 × 738 pt, wie der Blurb-Rechner es angibt). Das Layout wird per
  CSS-`zoom` (1,129) auf das Format skaliert. Bund 16,9 mm, außen 14,7 mm, aller Text ≥ 6,35 mm vom Rand.
- **Farbe** (`werkzeuge/druck.py`): Fließtext und QR-Codes reines Schwarz → 0/0/0/100 (kein Vierfarbschwarz), alles
  andere über Ghostscript mit FOGRA39 nach CMYK; OutputIntent FOGRA39, keine Transparenzen, Schriften eingebettet.
- **Schriften**: feste Schnitte in `werkzeuge/schriften/` (siehe LIESMICH dort).
- **Umschlag** (`werkzeuge/umschlag.py`): Rückseite | Rücken | Vorderseite für Hardcover ImageWrap. Die Maße
  (Gesamtgröße, Rückenbreite) kommen aus dem Blurb-Rechner und stehen in `MASSE`; bei anderer Seitenzahl oder
  anderem Papier dort neu eintragen.
- **Preflight** (`werkzeuge/preflight.py`): Seitenzahl, Seitengröße/TrimBox, PDF/X, Schriften, Farbräume, 100 % K,
  Transparenz, Bildauflösung, Sicherheitsabstand, Beschnitt, Platzhalter.
- **Platzhalter**: `FREUNDE_ERWARTET` in `kochbuch.py` hält Seiten für noch fehlende Freunde frei; fehlende Fotos
  erscheinen als Rahmen „Foto folgt“. Beides meldet der Preflight als Warnung.

Benötigt: `ghostscript`, `poppler-utils`, `qpdf`, `colord-data` (ICC-Profil FOGRA39L), Python `pikepdf pymupdf fonttools`,
Node `playwright`.

## Kapitel „Rezepte von Freunden“

Ein Rezept pro Freund in `rezepte/` mit `"kapitel": "Rezepte von Freunden"` und zusätzlich `freund` (Name unter dem Titel),
`fotos` (1–3 Dateinamen), optional `widmung` (Handschrift-Zettel) und `reihenfolge` (bei mehreren Rezepten einer Person).
Sortiert wird nach dem Namen; mit `sortierung` lässt sich ein Rezept woanders einreihen (Tobi: `"Hanna 9"` = direkt hinter Hanna).
Die Fotos liegen in `rezepte/fotos/` und werden **nicht** ins (öffentliche) Repo hochgeladen; eine Kopie liegt im
Projektordner unter `kochbuch/freunde/fotos/`. Fehlt ein Foto, wird es einfach weggelassen (z. B. Beppis Personenfoto, bis es da ist).

Nur das Kapitel als PDF: `python3 werkzeuge/kochbuch.py freunde.pdf --nur "Rezepte von Freunden"`

## Neue Rezepte nach dem Druck

Neue Rezepte kommen nur in die App, nicht ins Buch: in der Rezeptdatei `"nur_web": true` setzen
(Buch-Werkzeuge überspringen sie). Teilt sich eine Zutat auf mehrere Schritte auf, die Teilmenge in den Schritt
schreiben („3 Eier“, „1 EL Öl“), dann zeigt der Kochmodus sie richtig; prüfen mit `python3 werkzeuge/schritt_zutaten.py <id>`.

## Kochbuch-App (Web-App, GitHub Pages)

Die Webseite ist zugleich eine App: Im Handy-Browser öffnen und „Zum Startbildschirm hinzufügen“ (iPhone: Teilen-Knopf,
Android: Menü ⋮ → „App installieren“). Unten gibt es drei Bereiche:

- **Wochenplan** – wie bisher (siehe unten).
- **Rezepte** – alle Rezepte mit Bild, nach Kapiteln; Suche nach Titel oder Zutat („feta“, „kase“ findet auch „Käse“).
- **Favoriten** – Rezepte, bei denen oben rechts das Herz angetippt wurde (pro Gerät).
- **Vorrat** – gemeinsame Liste mit zwei Reitern: „❄️ Tiefkühler“ und „🥫 Vorratsschrank“ (Was + Menge, antippen zum Ändern
  oder in den anderen Reiter verschieben, 🔍 sucht Rezepte damit). Alte Einträge ohne Ort zählen zum Tiefkühler.
  Liegt im Online-Speicher unter `…/vorrat.json` neben dem Wochenplan.

Im Wochenplan gibt es außerdem „✎ Eigener Eintrag“ für Tage ohne Rezept aus dem Buch (z. B. „Essen gehen“).

Auf jeder Rezeptseite: Portionen mit − / + umrechnen (Mengen der Zutaten und die Menge für Bring! passen sich an),
**Kochmodus** (ein Schritt pro Bildschirm, große Schrift, Display bleibt an), „Auf den Wochenplan“.
Nach dem ersten Öffnen liegen alle Rezepte und kleinen Bilder im Handy und sind auch ohne Internet lesbar (`sw.js`).

Bilder: `bilder/` enthält verkleinerte KI-Bilder der Gerichte (öffentlich). Neu erzeugen mit
`python3 werkzeuge/web_bilder.py <ordner-mit-ki-bildern>`. Rezepte von Freunden zeigen bewusst keine Fotos von Personen.

## Webseite & Wochenplan (GitHub Pages)

Bei jedem Push auf `main` baut `.github/workflows/pages.yml` die Seite neu und veröffentlicht sie unter
https://bufrgit.github.io/Kochbuch/ – geänderte Rezepte sind also automatisch online.

- **QR-Code neben einem Rezept scannen:** Kochansicht mit Bring!-Knopf; das Rezept steht damit auch auf dem Wochenplan.
  (Wer ein Rezept innerhalb der App öffnet, setzt es nur per Knopf „Auf den Wochenplan“ dorthin.)
- **QR-Code auf Seite 2 (bzw. die Startseite):** der Wochenplan mit allen gescannten Rezepten. Per Tipp auf Mo–So einem Tag zuordnen, mit × löschen. Oben steht, was es heute gibt.

Der Plan liegt in einer kostenlosen Firebase-Datenbank (Google) und ist dadurch auf allen Handys und PCs gleich.
Ihre Adresse steht in `werkzeuge/speicher.txt` (z. B. `https://kochbuch-xyz-default-rtdb.europe-west1.firebasedatabase.app/wochenplan.json`).
Fehlt die Datei, speichert jedes Gerät für sich. Ohne Verbindung merkt sich jedes Gerät die Änderungen und überträgt sie später.

**Firebase einmalig einrichten (ca. 5 Minuten):**
1. https://console.firebase.google.com → „Projekt erstellen“, Name z. B. `kochbuch`, Google Analytics aus.
2. Links „Build → Realtime Database“ → „Datenbank erstellen“ → Standort Europa → „Im gesperrten Modus starten“.
3. Reiter „Regeln“, Inhalt ersetzen und „Veröffentlichen“:
   `{ "rules": { "wochenplan": { ".read": true, ".write": true }, "vorrat": { ".read": true, ".write": true } } }`
   („vorrat“ ist seit Dezember 2026 dazugekommen: die Tiefkühler-Liste im Bereich „Vorrat“. Fehlt die Freigabe,
   speichert jedes Gerät seinen Vorrat für sich und überträgt ihn, sobald sie da ist.)
4. Die oben angezeigte Adresse (endet auf `firebasedatabase.app`) + `/wochenplan.json` in `werkzeuge/speicher.txt` eintragen.

Wer die Adresse kennt, kann den Plan lesen und ändern – drin stehen aber nur Rezeptnamen und Wochentage.

Lokal ansehen: `python3 werkzeuge/webseite.py _site && python3 -m http.server -d _site`
