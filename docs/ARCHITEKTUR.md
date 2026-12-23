# Advanced TTS – Technische Architektur

## Überblick

```
┌───────────────────────── Advanced-TTS.exe (PyInstaller, PySide6) ───────────────────────────┐
│  GUI-Thread (Qt)          Hintergrund-Threads                                                │
│  ├ Hauptfenster           ├ BatchProcessor (jobs/processor.py)                               │
│  ├ Dialoge                │   Extraktion → Bereinigung → Spracherkennung → Normalisierung    │
│  └ Tray                   │   → Chunking → Synthese (über Worker) → Zusammensetzen → MP3     │
│                           ├ Vorschau-Extraktion, Downloads, Stimmtest (TaskRunner)           │
│                           └ WorkerClient: JSON-Zeilen über stdin/stdout ─────────┐           │
└──────────────────────────────────────────────────────────────────────────────────┼───────────┘
                                                                                   │
┌──────────── TTS-Worker-Prozess (eigene Python-Laufzeit mit PyTorch/CUDA) ────────▼───────────┐
│  python -m ttsworker   (Quellcode im Ordner „worker“)                                        │
│  ├ Qwen3Engine  – Qwen3-TTS 1.7B, bf16, CUDA-Graphen (faster-qwen3-tts), Stimmklonen         │
│  ├ LibraEngine  – Libra-TTS 0,3B für alle elf Sprachen (GPU oder CPU)                        │
│  └ PiperEngine  – Piper/ONNX auf der CPU (schneller Fallback)                                │
│  schreibt pro Textabschnitt eine verlustfreie WAV-Datei (24 kHz, float32) ins Temp-Verzeichnis│
└──────────────────────────────────────────────────────────────────────────────────────────────┘
```

### Warum zwei Prozesse?

* **GUI und Inferenz blockieren sich nie**: Die Oberfläche bleibt während der Synthese voll bedienbar.
* **Stabilität**: Ein CUDA-Fehler, Out-of-Memory oder Absturz im Worker reißt die GUI nicht mit. Der
  Worker wird bei Bedarf automatisch neu gestartet und der Abschnitt wiederholt.
* **Packaging**: PyTorch + CUDA (mehrere GB) müssen nicht in die EXE eingefroren werden. Die GUI-EXE
  bleibt klein und zuverlässig; die TTS-Laufzeit wird beim ersten Start geführt installiert
  (`%LOCALAPPDATA%\Advanced TTS\runtime`) und danach offline genutzt.
* **Austauschbarkeit**: Jede Engine ist ein eigenes Backend im Worker. Ein neues Modell erfordert nur
  einen Eintrag in `src/advtts/tts/catalog.py` und eine Klasse in `worker/ttsworker/engines/`.

### Modell nur einmal laden

Der Worker bleibt für den ganzen Batch geladen. `WorkerClient.ensure_engine()` lädt nur neu, wenn
Engine, Modellpfade, Device oder Präzision sich ändern. Nach jeder Datei werden nur die temporären
WAV-Dateien gelöscht.

## Verarbeitungskette

| Schritt | Modul | Details |
|---|---|---|
| Import | `text/extract_*.py` | TXT (Codierungserkennung inkl. UTF-16/BOM, cp1252 …), DOCX (Lesereihenfolge: Überschriften, Absätze, Listen, Tabellen, Textfelder), DOC (LibreOffice headless → DOCX), PDF (PyMuPDF, Spaltenerkennung, Kopf-/Fußzeilen-Filter, Überschriften über Schriftgröße, OCR-Fallback mit Tesseract für Seiten ohne Text), SDOCX (eigener Parser für die text-common-Datensätze; Handschrift → Rendern mit sdocx-cli → RapidOCR) |
| Vorschau/Bearbeitung | `ui/main_window.py` | Text wird angezeigt und kann bearbeitet werden; `# ` markiert Überschriften |
| Bereinigung | `text/cleanup.py` | Leerzeichen, Leerzeilen, Silbentrennung, Zeilenumbrüche im Satz, Unicode – optional, Original wird nie verändert |
| Spracherkennung | `text/langdetect.py` | eigene Schriften (ru, zh, hi, bn, ar/ur) an den Buchstaben, de/en/fr/es/pt mit py3langid plus Wortlisten-Abgleich; Dokument-, Absatz- und Satzebene mit Glättung |
| Aussprachewörterbuch | `text/lexicon.py` | getrennte Regeln für DE/EN/beide, ganze Wörter, Groß-/Kleinschreibung |
| Normalisierung | `text/normalize.py` (de, en), `text/normalize_more.py` und `text/numwords.py` (übrige) | Zahlen, Jahre, Datum, Uhrzeit, Prozent, Geld, Einheiten, Abkürzungen, Telefonnummern, E-Mail/URL – streng sprachspezifisch |
| Chunking | `text/segment.py` | Absatz → Satz → Satzzeichen → (letzte Möglichkeit) Wortgrenze, max. 300 Zeichen; Pausen je Satz/Absatz/Überschrift |
| Synthese | `worker/ttsworker/engines/qwen3.py`, `libra.py` | bf16, SDPA, CUDA-Graphen; Dauer-Plausibilitätsprüfung mit Neuversuch (anderer Seed); OOM → kleinere Stapel |
| Zusammensetzen | `audio/assembler.py` | Stille trimmen, definierte Pausen, Pegelangleichung (±9 dB, Peak −1 dBFS), Ein-/Ausblendungen gegen Klicks; Streaming in RF64-WAV |
| MP3 | `audio/encode.py` | FFmpeg/libmp3lame (CBR 128–320 kbit/s), optional Tempo (atempo) und Loudness-Normalisierung, ID3-Tags; atomares Schreiben |

## Fortschritt

Der Fortschritt wird ausschließlich aus fertig synthetisierten Textabschnitten berechnet
(„37 / 112 Textabschnitte verarbeitet“). Die Restzeit basiert auf der gemessenen Geschwindigkeit
(Zeichen pro Sekunde) der aktuellen Sitzung.

## Steuerung

* **Pause**: Der aktuelle Stapel wird fertiggestellt, danach wartet der Batch.
* **Aktuelle Datei abbrechen / Alles abbrechen**: Der Worker beendet die Synthese nach dem aktuellen
  Abschnitt; temporäre Dateien werden gelöscht, fertige MP3-Dateien bleiben erhalten. MP3s werden
  zuerst als `.part.mp3` geschrieben und erst nach Erfolg umbenannt.

## Fehlerbehandlung

Alle Fehler werden in verständliche Meldungen (Spalte „Ergebnis“) übersetzt und mit vollständigem
Stacktrace im Debug-Protokoll festgehalten. Eine fehlerhafte Datei bricht nie den Batch ab.
Zusätzlich: `faulthandler` schreibt harte Abstürze in `*.fault.txt`.

## Datenschutz

* Keine Cloud-TTS, keine Telemetrie. Der Worker setzt `HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`,
  `HF_HUB_DISABLE_TELEMETRY=1`, `GRADIO_ANALYTICS_ENABLED=False`.
* Internetzugriff gibt es nur in der Modellverwaltung (Download von Laufzeit, Modellen, LibreOffice).
* Der Fernzugriff ist ausgeschaltet, bis er im Programm eingeschaltet wird, und nimmt nur gekoppelte Geräte an.
* Das Debug-Protokoll enthält keine Dokumentinhalte, nur Metadaten (Dateiname, Format, Zeichen-/Chunkanzahl).
  Benutzerordner, Benutzer- und Rechnername werden beim Schreiben durch `%USERPROFILE%`, `%USERNAME%`
  und `%COMPUTERNAME%` ersetzt (`logsetup.PrivacyFormatter`).

## Sprachen und Engines (seit V4)

* `advtts/langs.py` ist die einzige Liste der Vorlesesprachen (Name, OCR-Daten, Sprechtempo, Hörprobe).
* Jede Sprache hat ihre eigene Stimme (`settings.voices`), und die Stimme bestimmt die Engine. Kennt die gewählte Engine
  eine Sprache nicht, übernimmt Libra-TTS (`catalog.engine_for`).
* In gemischten Dokumenten werden erst alle Abschnitte der einen, dann alle der anderen Engine gesprochen und danach in
  Dokumentreihenfolge zusammengesetzt. Mit weniger als 10 GB VRAM ist immer nur ein Modell geladen.
* Die Abschnittslänge richtet sich nach der Sprechdauer: 300 Zeichen auf Deutsch entsprechen rund 90 auf Chinesisch.
* OCR: Tesseract erkennt je Seite die Schrift; bei Französisch, Spanisch, Portugiesisch, Arabisch und Urdu folgt ein zweiter
  Durchgang mit den passenden Sprachdaten.
* `python tests/language_test.py` prüft alle elf Sprachen ohne GPU, `tests/worker_libra_test.py` das echte Modell.

## Fernzugriff (seit V3)

Eingebauter HTTPS-Server für die Android-App „[Advanced TTS Remote](https://github.com/MolNi1993/Advanced-TTS-Remote)“ (`src/advtts/remote/`, standardmäßig aus):
siehe `docs/FERNZUGRIFF.md`.

## Oberflächensprache (seit V2)

* Quellsprache im Code ist Deutsch; jeder sichtbare Text läuft über `advtts.i18n.tr()`.
  Übersetzungen: `src/advtts/i18n/<code>.json` für en, zh, hi, es, fr, ar, bn, pt, ru, ur.
* Beim allerersten Start fragt `ui/first_start.py` nach der Sprache (Vorgabe Englisch); wer von einer
  älteren Version kommt, behält seine Einstellung.
* Die Sprache wird in `main()` aus den Einstellungen gelesen und **vor** dem Import der Oberfläche
  gesetzt; ein Wechsel gilt nach einem Neustart (die App startet sich auf Wunsch selbst neu, nachdem
  die Einzelinstanz-Sperre freigegeben wurde).
* Arabisch und Urdu: `Qt.RightToLeft` für die ganze Anwendung; das eigene Umbruch-Layout der
  Knopfleisten spiegelt sich mit `QStyle.visualRect`.
* Qt-Standardtexte: `qtbase_*.qm`, soweit vorhanden, plus ein eigener `QTranslator` für Ja/Nein/
  Abbrechen usw. in Sprachen ohne Qt-Übersetzung (Hindi, Bengalisch, Urdu).
* Zahlen werden mit `fmt_num()` im Format der Oberflächensprache ausgegeben.
* Prüfwerkzeuge: `scripts/i18n_extract.py` (Katalog), `scripts/i18n_check.py` (Vollständigkeit,
  Platzhalter, Tastenkürzel – läuft auch im Release-Build), `scripts/i18n_lint.py` und
  `scripts/i18n_ui_scan.py` (Pseudosprache „qps“ findet nicht übersetzte sichtbare Texte).

## Windows und Linux

Ein Quellcode für beide Systeme; Unterschiede stehen an diesen Stellen:

| Aufgabe | Windows | Linux |
|---|---|---|
| Datenordner (`paths.py`) | `%LOCALAPPDATA%\Advanced TTS` | `$XDG_DATA_HOME/advanced-tts` (`~/.local/share/…`) |
| Firewall, Autostart, Wachhalten (`remote/osconf.py`) | `winconf.py`: netsh, Registry, SetThreadExecutionState | `linuxconf.py`: ufw/firewalld über pkexec, `.desktop`-Datei, systemd-inhibit |
| Prozesse (`proc.py`) | ohne Konsolenfenster, `taskkill /T` | eigene Prozessgruppe; `LD_LIBRARY_PATH` und Qt-Variablen des Pakets werden nicht vererbt |
| LibreOffice (`tools_manager.py`) | MSI mit `msiexec /a` entpackt | `.deb`-Archive ohne dpkg entpackt |
| Infobereich (`ui/tray.py`) | immer vorhanden | wird beim Autostart abgewartet, Ersatz über notify-send |
| Pakete | `packaging/build_release.ps1`, Inno Setup | `packaging/linux/`: AppImage, .deb |

Ins Linux-Paket kommen keine Systembibliotheken des Baurechners, nur die xcb-Hilfsbibliotheken von Qt (`packaging/app.spec`).

## Name der Ausgabe

Alle Namen (Fenster, EXE, Datenordner, Installer, Links) stehen in `EDITION` in `src/advtts/__init__.py`. Wer das
Programm unter eigenem Namen baut, legt daneben eine `edition.json` mit den abweichenden Werten ab; Spezifikation,
Release-Skript und Installer übernehmen sie. Die Datei ist in `.gitignore` eingetragen.

## Übernahme der Daten früherer Versionen

Beim ersten Start sucht `paths.data_dir()` die Datenordner der früheren Versionen: `%LOCALAPPDATA%\ADV TTS (W01)`
(Version 2) und `%LOCALAPPDATA%\TextToMP3` (Version 1). Existiert der neue Ordner noch nicht, wird der alte umbenannt (gleiches Laufwerk, sofort). Danach werden absolute
Pfade nachgezogen: `home` in `runtime\venv\pyvenv.cfg` zeigt auf den echten Interpreter-Ordner, und in
`settings.json`/`runtime.json` gespeicherte Pfade werden umgeschrieben. Läuft die alte Version noch (Ordner gesperrt),
wird für diese Sitzung der alte Ordner verwendet und die Übernahme beim nächsten Start wiederholt.

## Verzeichnisse

| Pfad | Inhalt |
|---|---|
| `%LOCALAPPDATA%\Advanced TTS\models` | TTS-Modelle |
| `%LOCALAPPDATA%\Advanced TTS\runtime` | TTS-Laufzeit (Python 3.12, PyTorch CUDA) |
| `%LOCALAPPDATA%\Advanced TTS\logs` | Debug-Protokolle |
| `%LOCALAPPDATA%\Advanced TTS\temp` | temporäre WAV-Abschnitte (werden aufgeräumt) |
| `%LOCALAPPDATA%\Advanced TTS\voices` | eigene Stimmen (Referenzaufnahmen) |
| `%LOCALAPPDATA%\Advanced TTS\tools` | bei Bedarf bereitgestelltes LibreOffice |
| `%LOCALAPPDATA%\Advanced TTS\remote` | Fernzugriff: Zertifikat, gekoppelte Geräte, Eingangsordner |
| `%LOCALAPPDATA%\Advanced TTS\settings.json` | Einstellungen |
| `%LOCALAPPDATA%\Advanced TTS\pronunciation.json` | Aussprachewörterbuch |
