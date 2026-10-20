# stadtrevue-rss

Inoffizieller **RSS-Feed** der redaktionellen Magazin-Artikel von
[stadtrevue.de](https://www.stadtrevue.de/) (Kölner Stadtmagazin).

Die Website läuft auf TYPO3 und bietet keinen eigenen Feed an. Dieses Repo
baut sich den Feed selbst: Ein kleines Python-Skript liest die
schema.org-`Article`-Blöcke von der Startseite und dem Artikel-Archiv aus und
erzeugt daraus ein RSS 2.0. Eine GitHub Action läuft **täglich** und
veröffentlicht das Ergebnis über GitHub Pages.

## 📡 Feed-Adresse

```
https://denkacs-star.github.io/stadtrevue-rss/feed.xml
```

Diese URL in einen beliebigen RSS-Reader (z. B. NetNewsWire, Feedly, Reeder,
Miniflux …) eintragen.

Übersichtsseite: https://denkacs-star.github.io/stadtrevue-rss/

## Wie es funktioniert

- `generate_feed.py` — Scraper + Feed-Generator (nur Python-Standardbibliothek,
  keine Abhängigkeiten). Schreibt `feed.xml` und `index.html` in einen
  Ausgabeordner (Standard: `public/`).
- `.github/workflows/build.yml` — baut den Feed täglich um ~06:10 UTC und
  deployt ihn nach GitHub Pages. Lässt sich in den Actions manuell per
  „Run workflow" auslösen. Der Job `keepalive` macht einen leeren Commit,
  wenn der letzte älter als 50 Tage ist — sonst deaktiviert GitHub den
  Zeitplan nach 60 Tagen ohne Repo-Aktivität.

Jeder Feed-Eintrag enthält Titel, Link, Kategorie, Datum, Teaser und
Artikelbild.

## Lokal ausführen

```bash
python3 generate_feed.py public
open public/feed.xml
```

## Einstellungen

Oben in `generate_feed.py`:

- `MAX_ITEMS` — Anzahl der Einträge im Feed (Standard 40)
- `MAX_ARCHIVE_PAGES` — wie viele Archiv-Seiten zusätzlich zur Startseite
  durchsucht werden (Standard 4)

Update-Intervall: `cron` in `.github/workflows/build.yml`.

---

Kein offizielles Angebot der Stadtrevue. Inhalte © Stadtrevue Verlag.
