<p align="center">
  <img src="docs/icon.png" width="112" alt="App-Symbol von Advanced TTS">
</p>

<h1 align="center">Advanced TTS</h1>

<p align="center">
  <b>Text und Dokumente in natürliche Sprache als MP3 umwandeln – lokal unter Windows und Linux, auf der eigenen GPU</b><br>
  TXT, PDF (mit OCR), DOC, DOCX, Samsung Notes · Sprachausgabe und Oberfläche in 11 Sprachen · Fernsteuerung per Android · komplett offline
</p>

<p align="center">
  <a href="LICENSE"><img alt="License: AGPL-3.0" src="https://img.shields.io/badge/License-AGPL--3.0-blue"></a>
  <img alt="Windows 10/11 x64" src="https://img.shields.io/badge/Windows-10%2F11%20x64-0078D4">
  <img alt="Linux x64" src="https://img.shields.io/badge/Linux-x64-FCC624">
  <a href="../../releases/latest"><img alt="Version 4.0.0" src="https://img.shields.io/badge/Version-4.0.0-success"></a>
  <img alt="Internet: model download only" src="https://img.shields.io/badge/Internet-model%20download%20only-lightgrey">
</p>

<p align="center">
  <a href="README.md">English</a> ·
  <a href="README.fr.md">Français</a> ·
  <b>Deutsch</b> ·
  <a href="README.ru.md">Русский</a> ·
  <a href="README.zh.md">中文</a> ·
  <a href="README.hi.md">हिन्दी</a>
</p>

---

Advanced TTS liest Texte und ganze Dokumente mit einem KI-Sprachmodell vor und speichert das Ergebnis als
MP3-Datei. Alles läuft **lokal auf dem eigenen Rechner**: Die Sprachsynthese rechnet auf der
NVIDIA-Grafikkarte, es gibt keine Cloud-Dienste und keine Telemetrie. Das Internet wird nur einmal
gebraucht, um die TTS-Laufzeit und die Modelle herunterzuladen.

Die App ist auf **lange Texte** ausgelegt: Sie zerlegt Dokumente in sinnvolle Abschnitte, erkennt
pro Absatz (und bei Bedarf pro Satz), welche der elf Sprachen gesprochen werden muss, schreibt Zahlen,
Daten und Abkürzungen aus und setzt die Abschnitte ohne Klicks, Lücken oder Lautstärkesprünge zu einer
MP3-Datei zusammen.

**Download:** Der Windows-Installer liegt auf der [Releases-Seite](../../releases/latest), AppImage und .deb-Paket für Linux im Release [v4.0.0-linux](../../releases/tag/v4.0.0-linux). Benötigt Windows 11 oder 10 oder einen Linux-Desktop (64 bit); empfohlen ist eine NVIDIA-GPU mit mindestens 8 GB VRAM.

## Bildschirmfotos

![Hauptfenster während der Umwandlung](docs/images/de/main-dark.png)

| Hauptfenster (hell) | Direkte Texteingabe (dunkel) |
|---|---|
| ![Hauptfenster (hell)](docs/images/de/main-light.png) | ![Direkte Texteingabe (dunkel)](docs/images/de/text-input.png) |

| Fernzugriff mit dem Handy | Modellverwaltung |
|---|---|
| ![Fernzugriff mit dem Handy](docs/images/de/remote.png) | ![Modellverwaltung](docs/images/de/models.png) |

| Einstellungen: Sprache der Oberfläche | Aussprachewörterbuch mit Live-Test |
|---|---|
| ![Einstellungen: Sprache der Oberfläche](docs/images/de/settings.png) | ![Aussprachewörterbuch mit Live-Test](docs/images/de/pronunciation.png) |

| Sprachauswahl beim ersten Start | Arabisch (von rechts nach links) |
|---|---|
| ![Sprachauswahl beim ersten Start](docs/images/de/first-start.png) | ![Arabisch (von rechts nach links)](docs/images/ar/main-light.png) |

| Hauptfenster unter Linux | Fernzugriff unter Linux |
|---|---|
| ![Hauptfenster unter Linux](docs/images/de/linux-main.png) | ![Fernzugriff unter Linux](docs/images/de/linux-remote.png) |

> Die Bildschirmfotos erzeugt `scripts/screenshots.py` unter Windows 11 (die letzten beiden unter Linux) direkt aus der Oberfläche – mit erfundenen Beispieldateien,
> -pfaden und -adressen, ohne echte Daten.

## Inhalt

- [Funktionen](#funktionen)
- [Leistung](#leistung)
- [Installation](#installation)
- [Linux](#linux)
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
  Überschriften über die Schriftgröße; Seiten ohne Text werden per **Offline-OCR** (Tesseract, alle elf
  Sprachen; Schrift und Sprache werden je Seite erkannt) gelesen
- **Samsung Notes (SDOCX)** mit eigenem Parser für getippten Text, Tabellen und Codeblöcke;
  Handschrift wird lokal gerendert und per OCR erkannt; gesperrte oder beschädigte Notizen werden mit
  verständlicher Meldung abgelehnt

**Text**
- Vorschau und Bearbeitung vor der Umwandlung; Zeilen mit `# ` gelten als Überschrift
- Optionale Bereinigung (Leerzeichen, Leerzeilen, PDF-Silbentrennung, Zeilenumbrüche im Satz);
  Originaldateien werden nie verändert
- **Sprachausgabe in 11 Sprachen:** Deutsch, Englisch, Französisch, Spanisch, Portugiesisch, Russisch, Chinesisch
  (Mandarin), Hindi, Arabisch, Bengalisch und Urdu – automatisch erkannt pro Absatz, bei gemischten Absätzen pro Satz,
  oder fest eingestellt
- Sprachspezifische Normalisierung: „3.10.2026“ → „dritter Oktober zweitausendsechsundzwanzig“,
  „14:30 Uhr“, „12,50 €“, „87,5 %“, „z. B.“, „km/h“ … bzw. „$42.50“ → „forty-two dollars and fifty cents“
- **Aussprachewörterbuch** mit Regeln für alle Sprachen oder eine bestimmte und Live-Test
  (z. B. `ADV` → „A De Fau“)

**Stimmen und Ausgabe**
- Eigene Stimme je Sprache: vier mitgelieferte Qwen3-TTS-Stimmen (Lena und Jonas für Deutsch, Emma und Daniel für
  Englisch), acht Libra-TTS-Stimmen, die alle elf Sprachen sprechen, eingebaute Sprecher des CustomVoice-Modells,
  Piper als schnelle CPU-Alternative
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
- Design Hell, Dunkel oder Systemeinstellung; passt sich schmalen und hochkant gestellten Bildschirmen an
- **Oberfläche in 11 Sprachen** (Auswahl beim ersten Start), Arabisch und Urdu von rechts nach links
- Modellverwaltung mit geführtem Download, Fortschritt, Speicherort, Löschen und Wechseln der Modelle
- Ausführliches **Debug-Protokoll** pro Programmstart – ohne Dokumentinhalte und ohne persönliche Pfade

**Fernzugriff mit dem Handy**
- Android-App [Advanced TTS Remote](https://github.com/MolNi1993/Advanced-TTS-Remote): Dateien und Texte senden, Umwandlung steuern, Stimme und Tempo ändern,
  MP3-Dateien anhören oder herunterladen
- Zu Hause direkt über WLAN, unterwegs über Tailscale (keine Portfreigabe nötig)
- Verschlüsselt, Zugriff nur für per QR-Code gekoppelte Geräte, standardmäßig ausgeschaltet ([Einzelheiten](docs/FERNZUGRIFF.md))

## Leistung

Gemessen unter Windows 11 mit einer NVIDIA GeForce RTX 3090 (24 GB):

| | Wert |
|---|---|
| Geschwindigkeit Qwen3-TTS 1.7B (bf16, CUDA-Graphen) | ca. 2,5–3× schneller als Echtzeit (14 133 Zeichen → 851 s Audio in 283 s) |
| Geschwindigkeit Libra-TTS (bf16) | ca. 5× schneller als Echtzeit in allen 11 Sprachen |
| VRAM | ca. 4,3 GB (Base) bzw. 8,5 GB (Base + CustomVoice); Libra-TTS 1,6 GB |
| Modell laden | 6–16 s, einmal pro Sitzung |
| Vollständigkeit Qwen3-TTS (Kontrolle per Whisper) | Wortfehlerrate 4,5–6,3 %, keine fehlenden Abschnitte, 0 Klicks, 0 ungewollte Pausen |
| Verständlichkeit Libra-TTS (Zeichenfehlerrate der Spracherkennung) | 0–0,4 % Deutsch, Englisch, Französisch, Spanisch, Portugiesisch, Russisch; 0–5,3 % Arabisch; 3,6 % Chinesisch; 1,4–5,6 % Hindi; 2,8–5,2 % Bengalisch; 1,4–5,7 % Urdu |

Alle Messwerte und Testergebnisse: [`docs/TESTBERICHT.md`](docs/TESTBERICHT.md).

## Installation

Der Installer **`Advanced-TTS-v4.0.0-Setup.exe`** liegt auf der [Releases-Seite](../../releases/latest). Er braucht keine
Administratorrechte, installiert nach `%LOCALAPPDATA%\Programs\Advanced TTS` und legt eine Startmenü- und auf Wunsch eine
Desktop-Verknüpfung an.

Beim ersten Start öffnet sich die **Modellverwaltung**. Mit „Empfohlene Komponenten installieren“
werden geladen (Anzeige von Modell, Größe, Fortschritt und Ziel):

- TTS-Laufzeit (Python 3.12 + PyTorch 2.8 mit CUDA 12.8), ca. 3,5 GB
- Qwen3-TTS 1.7B Base, ca. 4,3 GB
- Libra-TTS, ca. 1 GB (liest Hindi, Arabisch, Bengalisch und Urdu und auf Wunsch auch alle anderen Sprachen)
- Piper-Stimmen Thorsten (Deutsch) und Lessac (Englisch), je ca. 110 MB

Alles landet unter `%LOCALAPPDATA%\Advanced TTS`; danach arbeitet die App **vollständig offline**.
Die Modelle sind nicht in der EXE enthalten.

**Systemvoraussetzungen:** Windows 11 (oder 10) 64 bit; empfohlen eine NVIDIA-GPU mit mindestens
8 GB VRAM und Treiber ≥ 570; 16 GB RAM (empfohlen 32–64 GB); etwa 15–20 GB freier Speicher.
Ohne CUDA-fähige GPU läuft die Synthese auf der CPU (deutlich langsamer, die App weist darauf hin);
dafür sind Piper (Deutsch, Englisch) und Libra-TTS gedacht.

Prüfsummen (SHA-256) stehen in `SHA256SUMS.txt` im Release. Der Installer ist nicht digital signiert; Windows SmartScreen kann
beim ersten Start nachfragen.

**Update von Version 3:** Der Installer aktualisiert das Programm an Ort und Stelle; Einstellungen, Stimmen und Modelle bleiben
erhalten. Beim ersten Start bietet die App an, Libra-TTS herunterzuladen.

**Update von Version 2 („ADV TTS“) oder 1 („TextToMP3“):** Der Installer entfernt das alte Programm. Beim ersten Start
übernimmt die App den alten Datenordner (`%LOCALAPPDATA%\ADV TTS (W01)` oder `%LOCALAPPDATA%\TextToMP3`) mit Laufzeit, Modellen,
eigenen Stimmen, Einstellungen und Aussprachewörterbuch – es muss nichts erneut heruntergeladen werden.

## Linux

Die Linux-Version hat dieselben Funktionen, Stimmen und Modelle wie die Windows-Version. Das Release
[v4.0.0-linux](../../releases/tag/v4.0.0-linux) enthält zwei Dateien mit demselben Programm:

**AppImage** – läuft ohne Installation auf 64-bit-Distributionen ab glibc 2.28 (Ubuntu, Debian, Linux Mint, Fedora, openSUSE, Arch …):

```bash
chmod +x Advanced-TTS-v4.0.0-linux-x86_64.AppImage
./Advanced-TTS-v4.0.0-linux-x86_64.AppImage
```

**.deb-Paket** für Debian, Ubuntu und Linux Mint – mit Menüeintrag und „Öffnen mit“ für Dokumente:

```bash
sudo apt install ./Advanced-TTS-v4.0.0-linux-amd64.deb
```

- **Grafikkarte:** NVIDIA mit dem proprietären Treiber ab 570. Ohne sie rechnet die App auf der CPU; dafür sind Libra-TTS und Piper gedacht.
- **Daten** (Modelle, Einstellungen, Protokolle): `~/.local/share/advanced-tts`
- **`.doc`-Dateien:** Ein installiertes LibreOffice wird verwendet, sonst richtet die Modellverwaltung eines ohne Administratorrechte ein.
- **Teststand:** Die Pakete wurden unter Ubuntu 24.04 ohne Grafikkarte geprüft, mit Libra-TTS in allen elf Sprachen und mit Piper.
  Das Rechnen auf einer NVIDIA-Karte nutzt denselben Code wie unter Windows, ist unter Linux aber noch nicht erprobt – Rückmeldungen sind willkommen.

Infobereich, Firewall, Schriften, Entfernen und Fehlerhilfe: [`docs/LINUX.de.md`](docs/LINUX.de.md).

## Bedienung

1. Dateien ins Fenster ziehen oder „Dateien hinzufügen …“ / „Ordner hinzufügen …“ wählen –
   oder im Reiter „Text eingeben“ Text einfügen.
2. Optional „Text anzeigen“ und den erkannten Text in der Vorschau prüfen oder bearbeiten.
3. Sprache, TTS-Modell und Stimmen wählen; mit „▶“ eine Hörprobe abspielen.
4. Ausgabeordner, Bitrate und Aufteilung festlegen und **Start** drücken.

Optional in der Modellverwaltung: das CustomVoice-Modell (4,3 GB) für eingebaute Sprecher und
LibreOffice für alte `.doc`-Dateien (wird ohne Installation entpackt).

**Fernsteuerung:** [Advanced TTS Remote](https://github.com/MolNi1993/Advanced-TTS-Remote) auf dem Handy installieren, am PC *Extras → Fernzugriff (Android)* öffnen,
einschalten und den QR-Code scannen.

| Problem | Lösung |
|---|---|
| „TTS-Laufzeit nicht installiert“ | Extras → Modellverwaltung → „Empfohlene Komponenten installieren“ |
| „.doc benötigt LibreOffice“ | Modellverwaltung → Zusatzkomponenten → „LibreOffice bereitstellen“ |
| Sehr langsam, „CPU“ in der Systemanzeige | NVIDIA-Treiber aktualisieren (≥ 570), Laufzeit neu installieren |
| „Nicht genug Grafikspeicher“ | andere GPU-Programme schließen, Einstellungen → GPU & Technik → Stapelgröße verringern |
| Text in falscher Reihenfolge (PDF) oder Handschrift falsch erkannt | in der Textvorschau korrigieren und dann starten |
| TTS-Prozess startet nicht | `Advanced-TTS.exe --selftest-worker` ausführen (Linux: `advanced-tts --selftest-worker`), Ergebnis steht im Debug-Protokoll |

## Sprache der Oberfläche

Beim ersten Start fragt die App nach der Sprache der Oberfläche: **Englisch**, **Deutsch**, **Mandarin (Chinesisch)**,
**Hindi**, **Spanisch**, **Französisch**, **Arabisch (Hocharabisch)**, **Bengalisch**, **Portugiesisch**, **Russisch** und
**Urdu**.

Umstellen unter *Extras → Einstellungen → Allgemein → Sprache der Benutzeroberfläche*. Die Liste ist
standardmäßig eingeklappt und öffnet sich mit einem Klick auf die Überschrift. Die neue Sprache gilt
nach einem Neustart, den die App direkt anbietet. Arabisch und Urdu werden von rechts nach links
dargestellt; für Chinesisch, Hindi und Bengalisch wählt die App passende Schriften des Systems.

Die **Sprachausgabe** beherrscht dieselben elf Sprachen und hängt nicht von der Oberflächensprache ab. Wie neue Texte übersetzt werden: [`docs/UEBERSETZUNG.md`](docs/UEBERSETZUNG.md).

## Datenschutz und Debug-Protokoll

- Dokumente und Texte werden ausschließlich lokal verarbeitet; es gibt keine Cloud-TTS und keine Telemetrie.
  Internetzugriff gibt es nur, wenn in der Modellverwaltung aktiv Komponenten geladen werden.
- Pro Programmstart entsteht `Advanced-TTS_JJJJ-MM-TT_HH-MM-SS.txt` unter `%LOCALAPPDATA%\Advanced TTS\logs`:
  App-/Windows-Version, CPU, GPU, CUDA, VRAM, Modell, Dateinamen, Extraktionsschritte, Zeichen- und
  Abschnittsanzahl, Zeiten, Warnungen und vollständige Fehlermeldungen.
- **Keine Dokumentinhalte.** Benutzerordner, Benutzer- und Rechnername werden durch `%USERPROFILE%`,
  `%USERNAME%` und `%COMPUTERNAME%` ersetzt, damit ein Protokoll weitergegeben werden kann.
- Menü *Hilfe → Debug-Protokolle*: anzeigen, öffnen, Ordner öffnen, exportieren, alte löschen.

## Technik

```
Advanced-TTS.exe (PySide6, PyInstaller)           TTS-Prozess (eigene Python-3.12-Laufzeit)
├─ Oberfläche, Warteschlange, Dialoge             ├─ Qwen3-TTS 1.7B, bf16, SDPA, CUDA-Graphen
├─ Import: TXT · DOCX · DOC · PDF · SDOCX + OCR   │  (faster-qwen3-tts), Stimmklonen
├─ Bereinigung → Spracherkennung → Normalisierung  ├─ Libra-TTS 0,3B (alle 11 Sprachen, GPU oder CPU)
│                                                 └─ Piper (ONNX, CPU)
├─ Chunking → Synthese ── JSON-Zeilen über stdin/stdout ──┘
└─ Zusammensetzen (RF64-WAV) → MP3 (FFmpeg/LAME)
```

- **Zwei Prozesse:** Die Oberfläche bleibt während der Synthese bedienbar; ein CUDA-Fehler oder
  Speichermangel im TTS-Prozess reißt die Oberfläche nicht mit, der Abschnitt wird wiederholt.
  PyTorch und CUDA (mehrere GB) stecken nicht in der EXE, sondern in einer separat verwalteten Laufzeit.
- **Qwen3-TTS 1.7B** (Apache-2.0) mit den CUDA-Graphen von `faster-qwen3-tts`; das Modell wird einmal
  pro Sitzung geladen. Plausibilitätsprüfung der Audiodauer mit Neuversuch, bei Speichermangel kleinere Stapel.
- **Libra-TTS** (Apache-2.0, 0,3 Mrd. Parameter) läuft in derselben Laufzeit und liest, was Qwen3-TTS nicht kennt. In
  gemischten Dokumenten geht jede Sprache an das Modell ihrer Stimme; ab 10 GB VRAM bleiben beide Modelle geladen.
- **Spracherkennung** anhand der Schrift (Kyrillisch, Chinesisch, Devanagari, Bengalisch, Arabisch/Urdu) sowie mit
  py3langid und Wortlisten für die lateinisch geschriebenen Sprachen; **Normalisierung** mit num2words und eigenen Regeln
  für jede der 11 Sprachen.
- **Audio:** Stille-Trimmung, Pegelangleichung (±9 dB, Spitze −1 dBFS), Ein-/Ausblendungen,
  definierte Pausen, verlustfreie Zwischenspeicherung, MP3 mit libmp3lame (44,1 kHz, CBR).
- **Übersetzungen:** `tr()` mit deutschen Quelltexten und je einer JSON-Datei pro Sprache;
  Prüfskripte für Vollständigkeit, Platzhalter und vergessene Texte.

Ausführlich: [`docs/ARCHITEKTUR.md`](docs/ARCHITEKTUR.md) · Modellauswahl: [`docs/MODELLE.md`](docs/MODELLE.md) ·
Tests: [`docs/TESTBERICHT.md`](docs/TESTBERICHT.md).

## Aus dem Quellcode bauen

Die Linux-Pakete bauen die Skripte in `packaging/linux`, siehe [`docs/LINUX.de.md`](docs/LINUX.de.md#aus-dem-quellcode-bauen). Für Windows:

Voraussetzungen: Windows 11, Python 3.12, [uv](https://docs.astral.sh/uv/), optional Inno Setup 6.

```powershell
# 1. Build-Umgebung
uv venv build_env --python 3.12
uv pip install --python build_env\Scripts\python.exe -r requirements-build.txt uv

# 2. Werkzeuge für den Release (FFmpeg, Tesseract mit deu/eng, uv) in einen Cache legen
#    (Tesseract vorher installieren, z. B. winget install UB-Mannheim.TesseractOCR)
build_env\Scripts\python.exe packaging\ci\prepare_tools.py ..\toolcache ffmpeg uv tesseract

# 3. Release bauen (Übersetzungsprüfung, PyInstaller, Worker, Stimmen, Werkzeuge, ZIP)
powershell -ExecutionPolicy Bypass -File packaging\build_release.ps1 -BuildEnv build_env -ToolCache ..\toolcache -Out ..\release

# 4. Installer (optional)
powershell -ExecutionPolicy Bypass -File packaging\build_installer.ps1 -BuildEnv build_env -Out ..\release
```

Ergebnis: `release\dist\Advanced TTS\Advanced-TTS.exe`, `release\Advanced-TTS-v4.0.0-portable.zip`
und `release\Advanced-TTS-v4.0.0-Setup.exe`.

Weitere Skripte: `scripts/i18n_extract.py`, `scripts/i18n_check.py`, `scripts/i18n_lint.py`,
`scripts/i18n_ui_scan.py` (Übersetzungen), `scripts/screenshots.py` (Bildschirmfotos),
`packaging/ci/bench.py` (GPU-Messung und Whisper-Kontrolle), `tests/` (Testdokumente und Testläufe;
Samsung-Notes-Beispiele lädt `tests/fetch_sdocx_samples.py`).

## Projektstruktur

```
src/main.py                    Einstiegspunkt (Advanced-TTS.exe)
src/advtts/
  i18n/                        Übersetzungen der Oberfläche (de als Quelle, 10 JSON-Dateien)
  text/                        Importer, OCR, Bereinigung, Spracherkennung, Normalisierung, Chunking, Wörterbuch
  tts/                         Modellkatalog, Downloads, Laufzeitverwaltung, Worker-Client
  audio/                       Zusammensetzen, MP3-Codierung
  jobs/                        Warteschlange und Stapelverarbeitung
  remote/                      Fernzugriff: HTTPS-Server, Kopplung, Firewall und Autostart (Windows und Linux)
  ui/                          PySide6-Oberfläche und Dialoge
worker/ttsworker/              TTS-Prozess (läuft in der TTS-Laufzeit), Engines: qwen3, libra, piper
worker/libra_tts/              Inferenzcode von Libra-TTS (Apache-2.0)
assets/                        App-Symbol, mitgelieferte Stimmen (Referenzaufnahmen)
packaging/                     PyInstaller-Spezifikation, Release-Skript, Installer, CI-Hilfen
packaging/linux/               Hilfsprogramme, AppImage und .deb-Paket
scripts/                       Übersetzungswerkzeuge, Bildschirmfotos
docs/                          Architektur, Modelle, Testbericht, Übersetzung, Bilder
tests/                         Testdokumente und Testskripte
third_party_bin/               sdocx-cli.exe (GPL-3.0) zum Rendern handschriftlicher Samsung-Notizen
```

## Lizenz und Drittkomponenten

Advanced TTS ist freie Software unter der [GNU Affero General Public License 3.0](LICENSE) (AGPL-3.0): Sie dürfen das Programm
nutzen, ändern und weitergeben; wer eine geänderte Fassung weitergibt, muss deren Quellcode unter derselben Lizenz
veröffentlichen. Grund ist PyMuPDF, das zum Programmpaket gehört und selbst unter der AGPL-3.0 steht. Version 2.0.0 erschien
unter der MIT-Lizenz.

Modelle, Stimmen und mitgelieferte Programme behalten ihre eigenen Lizenzen – siehe
[`THIRD_PARTY_LICENSES.md`](THIRD_PARTY_LICENSES.md). FFmpeg und sdocx-cli stehen unter der GPL-3.0. Nur die optionale
Piper-Stimme „Lessac“ ist auf nicht-kommerzielle Nutzung beschränkt; sie ist nicht Teil des Pakets. Die mitgelieferten Stimmen
Lena, Jonas, Emma und Daniel wurden lokal mit Qwen3-TTS-VoiceDesign aus Textbeschreibungen erzeugt und stellen keine realen
Personen dar.

## Bekannte Grenzen

- Hindi, Arabisch, Bengalisch und Urdu liest nur Libra-TTS; eigene geklonte Stimmen gibt es für die sieben Sprachen von
  Qwen3-TTS.
- Arabisch und Urdu werden meist ohne kurze Vokale geschrieben – das Modell muss sie erschließen und kann bei seltenen
  Wörtern und Namen danebenliegen. Dagegen hilft das Aussprachewörterbuch.
- Handschrift-OCR (Samsung Notes) ist naturgemäß fehleranfällig – Text vor der Umwandlung in der Vorschau prüfen.
- Die Lesereihenfolge sehr komplexer PDF-Layouts kann von der Optik abweichen – Korrektur in der Vorschau möglich.
- Gesperrte Samsung-Notizen und kennwortgeschützte PDFs können nicht gelesen werden.
- Ein Wechsel der Oberflächensprache wird erst nach einem Neustart wirksam.
