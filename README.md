# Unser Familienkochbuch

Digitale Rezeptseiten zum gedruckten Familienkochbuch. Die QR-Codes im Buch führen hierher.
Jede Seite enthält die Zutaten (inkl. Übernahme in die Bring!-Einkaufsliste) und eine Kochansicht.

## Aufbau

- `rezepte/` – ein Rezept pro JSON-Datei (Titel, Zutaten, Schritte, Notiz, Quellfoto). Das ist die einzige Datenquelle.
- `werkzeuge/webseite.py` – erzeugt aus den Rezepten die Webseite: Startseite mit Wochenplan, „Heute kochen“, Rezeptsuche und Einkaufsliste, dazu eine Kochansicht pro Rezept. Das Aussehen steckt in `werkzeuge/web/` (app.css, app.js).
- `werkzeuge/buch.py` – erzeugt das druckfertige PDF (A5) mit QR-Codes: `python3 werkzeuge/buch.py kochbuch.pdf`

Design-Änderungen passieren nur in den Werkzeugen; die Rezepte müssen dafür nicht neu eingelesen werden.

## Kapitel „Rezepte von Freunden“

Ein Rezept pro Freund in `rezepte/` mit `"kapitel": "Rezepte von Freunden"` und zusätzlich `freund` (Name unter dem Titel),
`fotos` (1–3 Dateinamen), optional `widmung` (Handschrift-Zettel) und `reihenfolge` (bei mehreren Rezepten einer Person).
Sortiert wird nach dem Namen; mit `sortierung` lässt sich ein Rezept woanders einreihen (Tobi: `"Hanna 9"` = direkt hinter Hanna).
Die Fotos liegen in `rezepte/fotos/` und werden **nicht** ins (öffentliche) Repo hochgeladen; eine Kopie liegt im
Projektordner unter `kochbuch/freunde/fotos/`. Fehlt ein Foto, wird es einfach weggelassen (z. B. Beppis Personenfoto, bis es da ist).

Nur das Kapitel als PDF: `python3 werkzeuge/kochbuch.py freunde.pdf --nur "Rezepte von Freunden"`

## Webseite & Wochenplan (GitHub Pages)

Bei jedem Push auf `main` baut `.github/workflows/pages.yml` die Seite neu und veröffentlicht sie unter
https://bufrgit.github.io/Kochbuch/ – geänderte Rezepte sind also automatisch online.

- **QR-Code neben einem Rezept scannen:** Kochansicht mit Bring!-Knopf; das Rezept steht damit auch auf dem Wochenplan.
- **QR-Code auf Seite 2 (bzw. die Startseite):** der Wochenplan mit allen gescannten Rezepten. Per Tipp auf Mo–So einem Tag zuordnen, mit × löschen. Oben steht, was es heute gibt.

Der Plan liegt in einer kostenlosen Firebase-Datenbank (Google) und ist dadurch auf allen Handys und PCs gleich.
Ihre Adresse steht in `werkzeuge/speicher.txt` (z. B. `https://kochbuch-xyz-default-rtdb.europe-west1.firebasedatabase.app/wochenplan.json`).
Fehlt die Datei, speichert jedes Gerät für sich. Ohne Verbindung merkt sich jedes Gerät die Änderungen und überträgt sie später.

**Firebase einmalig einrichten (ca. 5 Minuten):**
1. https://console.firebase.google.com → „Projekt erstellen“, Name z. B. `kochbuch`, Google Analytics aus.
2. Links „Build → Realtime Database“ → „Datenbank erstellen“ → Standort Europa → „Im gesperrten Modus starten“.
3. Reiter „Regeln“, Inhalt ersetzen und „Veröffentlichen“:
   `{ "rules": { "wochenplan": { ".read": true, ".write": true } } }`
4. Die oben angezeigte Adresse (endet auf `firebasedatabase.app`) + `/wochenplan.json` in `werkzeuge/speicher.txt` eintragen.

Wer die Adresse kennt, kann den Plan lesen und ändern – drin stehen aber nur Rezeptnamen und Wochentage.

Lokal ansehen: `python3 werkzeuge/webseite.py _site && python3 -m http.server -d _site`
