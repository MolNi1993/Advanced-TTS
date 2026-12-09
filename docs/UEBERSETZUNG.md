# Übersetzung der Oberfläche

Quellsprache ist **Deutsch**. Jeder Text, der in der Oberfläche erscheint, steht im Code auf
Deutsch und wird mit `tr()` aus `advtts.i18n` übersetzt. Die Übersetzungen liegen in
`src/advtts/i18n/<code>.json` (deutscher Text → Übersetzung).

## Regeln für den Code

1. Importieren: `from ..i18n import tr, N_` (relativ, Tiefe passend zum Modul) bzw. in `src/main.py`
   `from advtts.i18n import tr`.
2. **Mit `tr()` markieren:** alles, was Benutzer sehen – Beschriftungen, Knöpfe, Fenstertitel,
   Menüs, Tooltips, Platzhaltertexte, Einträge in Auswahllisten (nur der angezeigte Text, nicht die
   Daten/IDs), Tabellenköpfe, Meldungsfenster, Statusleiste, Infobereich-Meldungen,
   Fortschritts- und Statustexte, Fehlermeldungen, die in der Oberfläche landen (z. B.
   `ExtractionError(user_message=…)`, `WorkerUnavailable(…)`, `RuntimeError(…)`, die als Meldung
   angezeigt werden), Titel und Filterbeschreibungen von Dateidialogen.
3. **Nicht markieren:** Meldungen fürs Debug-Protokoll (`log.info(...)` usw.), Kennungen,
   Einstellungswerte, Wörterbuchschlüssel, Dateinamen, reguläre Ausdrücke, Sprachdaten für die
   Sprachausgabe (`text/normalize.py`, `text/langdetect.py`, `text/segment.py`, Aussprachewörterbuch),
   Vorlese-Beispieltexte (`PREVIEW_TEXT`), Stimmnamen (Lena, Jonas, Emma, Daniel), Modell-IDs,
   Texte an den TTS-Worker.
4. **f-Strings** werden zu Platzhaltern: `f"Datei {p.name} fehlt"` → `tr("Datei {name} fehlt", name=p.name)`.
   Platzhalter sind einfache Namen, Formatangaben sind erlaubt: `tr("{gb:.1f} GB frei", gb=x)`.
5. **Ganze Sätze** übersetzen: Satzteile, die bisher mit `+` oder in mehreren f-String-Teilen
   zusammengesetzt wurden, zu einem `tr()`-Text mit Platzhaltern zusammenfassen.
6. Der deutsche Wortlaut bleibt unverändert (Ausnahme: Zusammenfassen nach Regel 5).
7. Tastenkürzel-`&` bleiben im Text (`tr("&Datei")`).
8. Konstanten, die zugleich als Kennung dienen (z. B. Status in `jobs/model.py`), werden mit
   `N_()` markiert und bei der Anzeige mit `tr(status)` übersetzt.
9. `tr()` darf auch auf Modulebene stehen: Die Sprache wird beim Start festgelegt, bevor die
   Oberfläche importiert wird; ein Sprachwechsel wird nach einem Neustart wirksam.

## Werkzeuge

```
python scripts/i18n_extract.py   # Textkatalog src/advtts/i18n/catalog.json neu erzeugen
python scripts/i18n_check.py     # Vollständigkeit und Platzhalter aller Sprachen prüfen
python scripts/i18n_lint.py      # vermutlich vergessene deutsche Texte finden
```

Eine neue Sprache: Code in `UI_LANGUAGES` (`src/advtts/i18n/__init__.py`) ergänzen und
`<code>.json` mit allen Texten aus `catalog.json` anlegen.
