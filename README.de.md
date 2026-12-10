<p align="center">
  <img src="docs/images/symbol.png" width="112" alt="ADV TTS (W01 V2)">
</p>

<h1 align="center">ADV TTS (W01 V2)</h1>

<p align="center">
  <b>Text und Dokumente lokal in natürliche Sprache als MP3 umwandeln – unter Windows 11, auf der eigenen GPU</b><br>
  Qwen3-TTS 1.7B mit CUDA-Graphen · TXT, PDF (mit OCR), DOC, DOCX, Samsung Notes · Deutsch und Englisch · komplett offline
</p>

<p align="center">
  <a href="LICENSE"><img alt="Lizenz: MIT" src="https://img.shields.io/badge/Lizenz-MIT-blue"></a>
  <img alt="Windows 11 x64" src="https://img.shields.io/badge/Windows-11%20x64-0078D4">
  <img alt="Version 2.0.0" src="https://img.shields.io/badge/Version-2.0.0-success">
  <img alt="GPU: NVIDIA CUDA" src="https://img.shields.io/badge/GPU-NVIDIA%20CUDA-76B900">
  <img alt="Oberfläche: 11 Sprachen" src="https://img.shields.io/badge/Oberfl%C3%A4che-11%20Sprachen-orange">
</p>

<p align="center">
  <a href="README.md">English</a> ·
  <b>Deutsch</b> ·
  <a href="README.fr.md">Français</a> ·
  <a href="README.ru.md">Русский</a> ·
  <a href="README.zh-CN.md">中文</a> ·
  <a href="README.hi.md">हिन्दी</a>
</p>

---

ADV TTS liest Texte und ganze Dokumente mit einem KI-Sprachmodell vor und speichert das Ergebnis als
MP3-Datei. Alles läuft **lokal auf dem eigenen Rechner**: Die Sprachsynthese rechnet auf der
NVIDIA-Grafikkarte, es gibt keine Cloud-Dienste und keine Telemetrie. Das Internet wird nur einmal
gebraucht, um die TTS-Laufzeit und die Modelle herunterzuladen.

Die App ist auf **lange Texte** ausgelegt: Sie zerlegt Dokumente in sinnvolle Abschnitte, erkennt
pro Absatz (und bei Bedarf pro Satz), ob Deutsch oder Englisch gesprochen werden muss, schreibt Zahlen,
Daten und Abkürzungen aus und setzt die Abschnitte ohne Klicks, Lücken oder Lautstärkesprünge zu einer
MP3-Datei zusammen.

![Hauptfenster während der Umwandlung](docs/images/de/main-dark.png)

## Inhalt

- [Funktionen](#funktionen)
- [Bildschirmfotos](#bildschirmfotos)
- [Leistung](#leistung)
- [Installation](#installation)
- [Bedienung](#bedienung)
- [Sprache der Oberfläche](#sprache-der-oberfläche)
- [Datenschutz und Debug-Protokoll](#datenschutz-und-debug-protokoll)
- [Technik](#technik)
- [Aus dem Quellcode bauen](#aus-dem-quellcode-bauen)
- [Projektstruktur](#projektstruktur)
- [Lizenz und Drittkomponenten](#lizenz-und-drittkomponenten)
- [Bekannte Grenzen](#bekannte-grenzen)

## Funktionen

**Eingabe**
- Großes Textfeld für direkte Eingabe mit frei wählbarem Dateinamen
- Einzelne Dateien, Mehrfachauswahl, ganze Ordner (optional mit Unterordnern), Ziehen und Ablegen
- **TXT** mit automatischer Erkennung von UTF-8 (mit/ohne BOM), UTF-16 und Windows-Codierungen (cp1252, cp850 …)
- **DOCX** in Lesereihenfolge: Überschriften, Absätze, Listen, Tabellen, Textfelder
- **DOC** über LibreOffice im Hintergrund (kein Microsoft Word nötig; LibreOffice kann die App ohne
  Administratorrechte selbst bereitstellen)
- **PDF** mit PyMuPDF: Spaltenerkennung, Entfernen von Kopf-/Fußzeilen und Seitenzahlen,
  Überschriften über die Schriftgröße; Seiten ohne Text werden per **Offline-OCR** (Tesseract, Deutsch + Englisch) gelesen
- **Samsung Notes (SDOCX)** mit eigenem Parser für getippten Text, Tabellen und Codeblöcke;
  Handschrift wird lokal gerendert und per OCR erkannt; gesperrte oder beschädigte Notizen werden mit
  verständlicher Meldung abgelehnt

**Text**
- Vorschau und Bearbeitung vor der Umwandlung; Zeilen mit `# ` gelten als Überschrift
- Optionale Bereinigung (Leerzeichen, Leerzeilen, PDF-Silbentrennung, Zeilenumbrüche im Satz);
  Originaldateien werden nie verändert
- Sprache **Automatisch / Deutsch / Englisch** – automatisch pro Absatz und bei gemischten Absätzen pro Satz
- Sprachspezifische Normalisierung: „3.10.2026“ → „dritter Oktober zweitausendsechsundzwanzig“,
  „14:30 Uhr“, „12,50 €“, „87,5 %“, „z. B.“, „km/h“ … bzw. „$42.50“ → „forty-two dollars and fifty cents“
- **Aussprachewörterbuch** mit Regeln für Deutsch, Englisch oder beide und Live-Test
  (z. B. `ADV` → „A De Fau“)

**Stimmen und Ausgabe**
- Vier mitgelieferte Stimmen (Lena und Jonas für Deutsch, Emma und Daniel für Englisch), eingebaute
  Sprecher des CustomVoice-Modells, Piper als schnelle CPU-Alternative
- „▶“ spielt eine Hörprobe ab; eigene Stimme aus einer kurzen Referenzaufnahme (5–15 s) klonen
- Geschwindigkeit, Bitrate 128/192/256/320 kbit/s, MP3-Qualität, optionale Lautheits-Normalisierung
- Ausgabeordner frei wählbar oder neben der Quelldatei; bei vorhandener Datei Nummer anhängen,
  überschreiben oder überspringen
- Aufteilung: eine MP3 pro Dokument, nach Überschriften, alle X Minuten oder alle X Zeichen

**Lange Texte und Warteschlange**
- Chunking Absatz → Satz → Satzzeichen → erst zuletzt Wortgrenze; eigene Pausen für Sätze, Absätze und Überschriften
- Nahtloses Zusammensetzen (Stille-Trimmung, Pegelangleichung, Ein-/Ausblendungen), verlustfreie
  Zwischenspeicherung, MP3 erst am Ende
- Warteschlange mit Status, erkannter Sprache, Fortschritt in echten Textabschnitten („37 / 112“),
  geschätzter Audiodauer und Ergebnis; Gesamtfortschritt, verstrichene Zeit, Restzeit
- Pause, Fortsetzen, aktuelle Datei abbrechen, alles abbrechen – fertige MP3-Dateien bleiben erhalten;
  eine fehlerhafte Datei bricht nie den ganzen Stapel ab

**Bedienung und Betrieb**
- Arbeitet minimiert und im Infobereich weiter; versehentliches Schließen während der Umwandlung wird abgefangen
- GPU-Erkennung mit Anzeige von GPU, VRAM, Device und Präzision; bei Speichermangel automatisch kleinere Stapel
- Design Hell, Dunkel oder Windows-Einstellung; passt sich schmalen und hochkant gestellten Bildschirmen an
- **Oberfläche in 11 Sprachen** (Deutsch als Standard), Arabisch und Urdu von rechts nach links
- Modellverwaltung mit geführtem Download, Fortschritt, Speicherort, Löschen und Wechseln der Modelle
- Ausführliches **Debug-Protokoll** pro Programmstart – ohne Dokumentinhalte und ohne persönliche Pfade

## Bildschirmfotos

| Hauptfenster (hell) | Direkte Texteingabe (dunkel) |
|---|---|
| ![Hauptfenster hell](docs/images/de/main-light.png) | ![Texteingabe](docs/images/de/text-input.png) |

| Einstellungen: Sprache der Oberfläche (aufgeklappt) | Modellverwaltung |
|---|---|
| ![Einstellungen](docs/images/de/settings.png) | ![Modellverwaltung](docs/images/de/models.png) |

| Aussprachewörterbuch mit Live-Test | Arabisch (von rechts nach links) |
|---|---|
| ![Aussprachewörterbuch](docs/images/de/pronunciation.png) | ![Arabische Oberfläche](docs/images/ar/main-light.png) |

> Die Bildschirmfotos erzeugt `scripts/screenshots.py` unter Windows 11 direkt aus der Oberfläche – mit
> erfundenen Beispieldateien, Beispielpfaden und Beispielfortschritt, ohne echte Daten. Dieselben
> Bildschirmfotos gibt es in jeder Dokumentationssprache: [English](README.md) · [Français](README.fr.md) ·
> [Русский](README.ru.md) · [中文](README.zh-CN.md) · [हिन्दी](README.hi.md).

## Leistung

Gemessen unter Windows 11 mit einer NVIDIA GeForce RTX 3090 (24 GB):

| | Wert |
|---|---|
| Geschwindigkeit Qwen3-TTS 1.7B (bf16, CUDA-Graphen) | ca. 2,5–3× schneller als Echtzeit (14 133 Zeichen → 851 s Audio in 283 s) |
| VRAM | ca. 4,3 GB (Base) bzw. 8,5 GB (Base + CustomVoice) |
| Modell laden | 6–16 s, einmal pro Sitzung |
| Vollständigkeit (Kontrolle per Whisper) | Wortfehlerrate 4,5–6,3 %, keine fehlenden Abschnitte, 0 Klicks, 0 ungewollte Pausen |

Alle Messwerte und Testergebnisse: [`docs/TESTBERICHT.md`](docs/TESTBERICHT.md).

## Installation

Unter [Releases](../../releases) liegen zwei Varianten:

- **`ADV-TTS-W01-V2-Setup.exe`** – Installer ohne Administratorrechte. Installiert nach
  `%LOCALAPPDATA%\Programs\ADV TTS (W01 V2)` mit Startmenü- und optional Desktop-Verknüpfung.
- **`ADV-TTS-W01-V2-win64-portable.zip`** – entpacken und `ADV-TTS.exe` starten.

Beim ersten Start öffnet sich die **Modellverwaltung**. Mit „Empfohlene Komponenten installieren“
werden geladen (Anzeige von Modell, Größe, Fortschritt und Ziel):

- TTS-Laufzeit (Python 3.12 + PyTorch 2.8 mit CUDA 12.8), ca. 3,5 GB
- Qwen3-TTS 1.7B Base, ca. 4,3 GB
- Piper-Stimmen Thorsten (Deutsch) und Lessac (Englisch), je ca. 110 MB

Alles landet unter `%LOCALAPPDATA%\ADV TTS (W01)`; danach arbeitet die App **vollständig offline**.
Die Modelle sind nicht in der EXE enthalten.

**Systemvoraussetzungen:** Windows 11 (oder 10) 64 bit; empfohlen eine NVIDIA-GPU mit mindestens
8 GB VRAM und Treiber ≥ 570; 16 GB RAM (empfohlen 32–64 GB); etwa 15–20 GB freier Speicher.
Ohne CUDA-fähige GPU läuft die Synthese auf der CPU (deutlich langsamer, die App weist darauf hin);
dafür ist Piper gedacht.

Prüfsummen (SHA-256) stehen in `SHA256SUMS.txt` im Release.

**Update von V1 („TextToMP3“):** Der Installer entfernt die alte Programmversion. Beim ersten Start
übernimmt V2 den alten Datenordner `%LOCALAPPDATA%\TextToMP3` mit Laufzeit, Modellen, eigenen Stimmen,
Einstellungen und Aussprachewörterbuch – es muss nichts erneut heruntergeladen werden.

## Bedienung

1. Dateien ins Fenster ziehen oder „Dateien hinzufügen …“ / „Ordner hinzufügen …“ wählen –
   oder im Reiter „Text eingeben“ Text einfügen.
2. Optional „Text anzeigen“ und den erkannten Text in der Vorschau prüfen oder bearbeiten.
3. Sprache, TTS-Modell und Stimmen wählen; mit „▶“ eine Hörprobe abspielen.
4. Ausgabeordner, Bitrate und Aufteilung festlegen und **Start** drücken.

Optional in der Modellverwaltung: das CustomVoice-Modell (4,3 GB) für eingebaute Sprecher und
LibreOffice für alte `.doc`-Dateien (wird ohne Installation entpackt).

| Problem | Lösung |
|---|---|
| „TTS-Laufzeit nicht installiert“ | Extras → Modellverwaltung → „Empfohlene Komponenten installieren“ |
| „.doc benötigt LibreOffice“ | Modellverwaltung → Zusatzkomponenten → „LibreOffice bereitstellen“ |
| Sehr langsam, „CPU“ in der Systemanzeige | NVIDIA-Treiber aktualisieren (≥ 570), Laufzeit neu installieren |
| „Nicht genug Grafikspeicher“ | andere GPU-Programme schließen, Einstellungen → GPU & Technik → Stapelgröße verringern |
| Text in falscher Reihenfolge (PDF) oder Handschrift falsch erkannt | in der Textvorschau korrigieren und dann starten |
| TTS-Prozess startet nicht | `ADV-TTS.exe --selftest-worker` ausführen, Ergebnis steht im Debug-Protokoll |

## Sprache der Oberfläche

Die Oberfläche gibt es in **Deutsch** (Standard nach der Installation), **Englisch**, **Mandarin
(Chinesisch)**, **Hindi**, **Spanisch**, **Französisch**, **Arabisch (Hocharabisch)**, **Bengalisch**,
**Portugiesisch**, **Russisch** und **Urdu**.

Umstellen unter *Extras → Einstellungen → Allgemein → Sprache der Benutzeroberfläche*. Die Liste ist
standardmäßig eingeklappt und öffnet sich mit einem Klick auf die Überschrift. Die neue Sprache gilt
nach einem Neustart, den die App direkt anbietet. Arabisch und Urdu werden von rechts nach links
dargestellt; für Chinesisch, Hindi und Bengalisch wählt die App passende Windows-Schriften.

Die **Sprachausgabe** selbst bleibt auf Deutsch und Englisch ausgelegt – die Oberflächensprache ändert
nur Menüs, Knöpfe und Meldungen. Wie neue Texte übersetzt werden: [`docs/UEBERSETZUNG.md`](docs/UEBERSETZUNG.md).

## Datenschutz und Debug-Protokoll

- Dokumente und Texte werden ausschließlich lokal verarbeitet; es gibt keine Cloud-TTS und keine Telemetrie.
  Internetzugriff gibt es nur, wenn in der Modellverwaltung aktiv Komponenten geladen werden.
- Pro Programmstart entsteht `ADV-TTS_JJJJ-MM-TT_HH-MM-SS.txt` unter `%LOCALAPPDATA%\ADV TTS (W01)\logs`:
  App-/Windows-Version, CPU, GPU, CUDA, VRAM, Modell, Dateinamen, Extraktionsschritte, Zeichen- und
  Abschnittsanzahl, Zeiten, Warnungen und vollständige Fehlermeldungen.
- **Keine Dokumentinhalte.** Benutzerordner, Benutzer- und Rechnername werden durch `%USERPROFILE%`,
  `%USERNAME%` und `%COMPUTERNAME%` ersetzt, damit ein Protokoll weitergegeben werden kann.
- Menü *Hilfe → Debug-Protokolle*: anzeigen, öffnen, Ordner öffnen, exportieren, alte löschen.

## Technik

```
ADV-TTS.exe (PySide6, PyInstaller)                TTS-Prozess (eigene Python-3.12-Laufzeit)
├─ Oberfläche, Warteschlange, Dialoge             ├─ Qwen3-TTS 1.7B, bf16, SDPA, CUDA-Graphen
├─ Import: TXT · DOCX · DOC · PDF · SDOCX + OCR   │  (faster-qwen3-tts), Stimmklonen
├─ Bereinigung → Spracherkennung → Normalisierung  └─ Piper (ONNX, CPU)
├─ Chunking → Synthese ── JSON-Zeilen über stdin/stdout ──┘
└─ Zusammensetzen (RF64-WAV) → MP3 (FFmpeg/LAME)
```

- **Zwei Prozesse:** Die Oberfläche bleibt während der Synthese bedienbar; ein CUDA-Fehler oder
  Speichermangel im TTS-Prozess reißt die Oberfläche nicht mit, der Abschnitt wird wiederholt.
  PyTorch und CUDA (mehrere GB) stecken nicht in der EXE, sondern in einer separat verwalteten Laufzeit.
- **Qwen3-TTS 1.7B** (Apache-2.0) mit den CUDA-Graphen von `faster-qwen3-tts`; das Modell wird einmal
  pro Sitzung geladen. Plausibilitätsprüfung der Audiodauer mit Neuversuch, bei Speichermangel kleinere Stapel.
- **Spracherkennung** mit py3langid (auf Deutsch/Englisch beschränkt) plus Wortlisten-Abgleich auf
  Dokument-, Absatz- und Satzebene; **Normalisierung** mit num2words und eigenen Regeln je Sprache.
- **Audio:** Stille-Trimmung, Pegelangleichung (±9 dB, Spitze −1 dBFS), Ein-/Ausblendungen,
  definierte Pausen, verlustfreie Zwischenspeicherung, MP3 mit libmp3lame (44,1 kHz, CBR).
- **Übersetzungen:** `tr()` mit deutschen Quelltexten und je einer JSON-Datei pro Sprache;
  Prüfskripte für Vollständigkeit, Platzhalter und vergessene Texte.

Ausführlich: [`docs/ARCHITEKTUR.md`](docs/ARCHITEKTUR.md) · Modellauswahl: [`docs/MODELLE.md`](docs/MODELLE.md) ·
Tests: [`docs/TESTBERICHT.md`](docs/TESTBERICHT.md).

## Aus dem Quellcode bauen

Voraussetzungen: Windows 11, Python 3.12, [uv](https://docs.astral.sh/uv/), optional Inno Setup 6.

```powershell
# 1. Build-Umgebung
uv venv build_env --python 3.12
uv pip install --python build_env\Scripts\python.exe -r requirements-build.txt uv

# 2. Werkzeuge für den Release (FFmpeg, Tesseract mit deu/eng, uv) in einen Cache legen
#    (Tesseract vorher installieren, z. B. winget install UB-Mannheim.TesseractOCR)
build_env\Scripts\python.exe build\ci\prepare_tools.py ..\toolcache ffmpeg uv tesseract

# 3. Release bauen (Übersetzungsprüfung, PyInstaller, Worker, Stimmen, Werkzeuge, ZIP)
powershell -ExecutionPolicy Bypass -File build\build_release.ps1 -BuildEnv build_env -ToolCache ..\toolcache -Out ..\release

# 4. Installer (optional)
ISCC.exe "/DSourceDir=..\release\dist\ADV TTS (W01 V2)" /DOutDir=..\release build\installer.iss
```

Ergebnis: `release\dist\ADV TTS (W01 V2)\ADV-TTS.exe`, `release\ADV-TTS-W01-V2-win64-portable.zip`
und `release\ADV-TTS-W01-V2-Setup.exe`.

Weitere Skripte: `scripts/i18n_extract.py`, `scripts/i18n_check.py`, `scripts/i18n_lint.py`,
`scripts/i18n_ui_scan.py` (Übersetzungen), `scripts/screenshots.py` (Bildschirmfotos),
`build/ci/bench.py` (GPU-Messung und Whisper-Kontrolle), `tests/` (Testdokumente und Testläufe;
Samsung-Notes-Beispiele lädt `tests/fetch_sdocx_samples.py`).

## Projektstruktur

```
src/main.py                    Einstiegspunkt (ADV-TTS.exe)
src/advtts/
  i18n/                        Übersetzungen der Oberfläche (de als Quelle, 10 JSON-Dateien)
  text/                        Importer, OCR, Bereinigung, Spracherkennung, Normalisierung, Chunking, Wörterbuch
  tts/                         Modellkatalog, Downloads, Laufzeitverwaltung, Worker-Client
  audio/                       Zusammensetzen, MP3-Codierung
  jobs/                        Warteschlange und Stapelverarbeitung
  ui/                          PySide6-Oberfläche und Dialoge
worker/ttsworker/              TTS-Prozess (läuft in der TTS-Laufzeit), Engines: qwen3, piper
assets/                        App-Symbol, mitgelieferte Stimmen (Referenzaufnahmen)
build/                         PyInstaller-Spezifikation, Release-Skript, Installer, CI-Hilfen
scripts/                       Übersetzungswerkzeuge, Bildschirmfotos
docs/                          Architektur, Modelle, Testbericht, Übersetzung, Bilder
tests/                         Testdokumente und Testskripte
third_party_bin/               sdocx-cli.exe (GPL-3.0) zum Rendern handschriftlicher Samsung-Notizen
```

## Lizenz und Drittkomponenten

Der Quellcode von ADV TTS steht unter der [MIT-Lizenz](LICENSE). Für Modelle, Stimmen und mitgelieferte
Programme gelten deren eigene Lizenzen – siehe [`THIRD_PARTY_LICENSES.md`](THIRD_PARTY_LICENSES.md).
Wichtig: PyMuPDF (im Programmpaket) steht unter AGPL-3.0, FFmpeg und sdocx-cli unter GPL-3.0, und die
Piper-Stimme „Lessac“ darf nur nicht-kommerziell genutzt werden. Das fertige Programmpaket ist deshalb
für die private, nicht-kommerzielle Nutzung gedacht.

Die mitgelieferten Stimmen Lena, Jonas, Emma und Daniel wurden lokal mit Qwen3-TTS-VoiceDesign aus
Textbeschreibungen erzeugt und stellen keine realen Personen dar.

## Bekannte Grenzen

- Die Sprachausgabe ist auf Deutsch und Englisch ausgelegt (Oberfläche in 11 Sprachen).
- Handschrift-OCR (Samsung Notes) ist naturgemäß fehleranfällig – Text vor der Umwandlung in der Vorschau prüfen.
- Die Lesereihenfolge sehr komplexer PDF-Layouts kann von der Optik abweichen – Korrektur in der Vorschau möglich.
- Gesperrte Samsung-Notizen und kennwortgeschützte PDFs können nicht gelesen werden.
- Ein Wechsel der Oberflächensprache wird erst nach einem Neustart wirksam.
