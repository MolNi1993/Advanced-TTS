# Testbericht – Advanced TTS

Abschnitte 1–5 stammen aus den Tests der Version 1 (damals „TextToMP3“ 1.0.0); Qwen3-TTS und die
Audioverarbeitung sind seitdem unverändert. Die Tests der Version 2 (damals „ADV TTS“) stehen in Abschnitt 6, die der
Version 3 in Abschnitt 7, die der Version 4 (elf Vorlesesprachen, Libra-TTS) in Abschnitt 8 und die der
Linux-Version in Abschnitt 9.

Testsystem (Abschnitte 1–8): Windows 11 Pro 25H2 (Build 26200), AMD Ryzen 9 3900X, 64 GB RAM,
NVIDIA GeForce RTX 3090 (24 GB, Treiber 616.92), TTS-Laufzeit Python 3.12 + PyTorch 2.8.0 (CUDA 12.8).
Die Tests dieser Abschnitte liefen auf genau diesem Rechner. Die Testdokumente erzeugt `tests/make_testdocs.py`,
die Samsung-Notes-Dateien stammen aus dem öffentlichen Projekt twangodev/sdocx (nicht im Repository,
siehe `tests/fetch_sdocx_samples.py`).

## 1. Geschwindigkeit und VRAM (Qwen3-TTS 1.7B, bf16)

| Modus | Stapelgröße | Rechenzeit / Audiodauer | Faktor schneller als Echtzeit |
|---|---|---|---|
| Standard-Inferenz (qwen-tts) | 1 | 2,97 | 0,34× |
| Standard-Inferenz | 4 | 1,03 | 0,97× |
| Standard-Inferenz | 8 | 0,63 | 1,6× |
| **CUDA-Graphen (faster-qwen3-tts) – Standard der App** | 1 | **0,33–0,45** | **≈ 2,5–3×** |

* Reine Generierung im beschleunigten Modus: ≈ 3,2 s Audio pro Sekunde (25,5 ms pro Codec-Schritt).
* Langes Dokument (14 133 Zeichen, 56 Abschnitte): 851 s Audio in 283 s.
* VRAM: ca. 4,3 GB (nur Base-Modell) bzw. 8,5 GB (Base + CustomVoice).
* Modell laden inkl. CUDA-Graph-Aufnahme: 6–16 s, einmal pro Sitzung.

## 2. Funktionstest aller Formate (Batch mit 19 Einträgen, `tests/e2e_test.py`)

| Datei | Erwartung | Ergebnis |
|---|---|---|
| de_kurz.txt (UTF-8) | MP3 | ✔ Fertig, 19,8 s Audio |
| de_utf8bom.txt (UTF-8 mit BOM) | MP3 | ✔ Fertig |
| de_lang_cp1252.txt (Windows-1252, 14 133 Zeichen, 56 Chunks) | MP3, Chunking | ✔ Fertig, 851 s Audio |
| en_utf16.txt (UTF-16 mit BOM) | MP3, Englisch | ✔ Fertig |
| gemischt_de_en.txt | Sprachwechsel pro Absatz | ✔ DE/EN/DE korrekt erkannt und gesprochen |
| test_dokument.docx (Überschriften, Absätze, Liste, Tabelle) | MP3 | ✔ Fertig |
| alte_word_datei.doc (Word 97) | über LibreOffice | ✔ Fertig (Konvertierung 4,6 s) |
| mehrseitig.pdf (5 Seiten, Kopf-/Fußzeilen, 2 Spalten) | Text in Lesereihenfolge | ✔ Fertig, Kopf-/Fußzeilen entfernt, Spalten in richtiger Reihenfolge |
| english.pdf | MP3 | ✔ Fertig |
| gescannt_ocr.pdf (nur Bild) | OCR (Tesseract deu+eng) | ✔ Fertig, Umlaute korrekt |
| 01-basic-formatting.sdocx (getippter Text, Tabelle, Codeblock) | MP3 | ✔ Fertig |
| 02-shapes…sdocx, 04-marker4…sdocx (Handschrift) | Rendern + OCR | ✔ Fertig (OCR-Qualität bei Handschrift begrenzt, Hinweis in der Vorschau) |
| 03-image-placement.sdocx (nur Fotos) | verständliche Meldung | ✔ „kein lesbarer Text gefunden“ |
| leer.txt | Meldung | ✔ „ist leer“ |
| kaputt.docx | Meldung | ✔ „keine gültige DOCX-Datei“ |
| beschaedigt.pdf | Meldung | ✔ „enthält keine Seiten“ |
| verschluesselt.pdf | Meldung | ✔ „kennwortgeschützt“ |
| Direkteingabe mit Dateiname „Direkte Eingabe: Test?“ | ungültige Zeichen ersetzen | ✔ „Direkte Eingabe_ Test_.mp3“ |

Batch lief nach jedem Fehler weiter. Pause-Test: während 8 s Pause wurde kein weiterer Abschnitt erzeugt,
danach wurde fortgesetzt.

## 3. Automatische Audioprüfung (`tests/verify_audio.py`, Whisper large-v3-turbo)

* Alle MP3-Dateien gültig: 44,1 kHz, mono, CBR 192 kbit/s; zusätzlich 128/256/320 kbit/s geprüft.
* **Klicks an Abschnittsgrenzen: 0** in allen Dateien; **ungewollte Pausen > 2 s: 0**.
* Vollständigkeit langes Dokument: 1 980 erwartete Wörter, 1 977 erkannt, Wortfehlerrate 4,9 %
  (Abweichungen fast ausschließlich Schreibweisen von Zahlen) → kein Textverlust zwischen Chunks,
  korrekte Reihenfolge, keine abgeschnittenen Sätze.
* mehrseitig.pdf 4,5 %, test_dokument.docx 6,3 %, alte_word_datei.doc 5,0 %, gescannt_ocr.pdf 5,6 %.
* Bei Kurztexten mit vielen Zahlen liegt die gemessene Rate höher, weil Whisper „dritter Oktober
  zweitausendsechsundzwanzig“ als „3. Oktober 2026“ schreibt; die Aussprache selbst ist korrekt.
* Gemischter Text: Abschnittsweise Transkription bestätigt Deutsch – Englisch – Deutsch.

## 4. Test der gebauten EXE V1 (Bildschirmsteuerung auf dem Testsystem, hochkant gestellter Monitor)

* Die EXE startet, erkennt RTX 3090, Laufzeit, Modelle, LibreOffice, Tesseract, sdocx-cli, FFmpeg.
* Übergabe von Dateien per Kommandozeile → Warteschlange; Start → Worker-Prozess mit CUDA/bf16.
* Fortschritt pro Datei („18 / 21“) und gesamt, verstrichene Zeit und Restzeit werden angezeigt.
* Pause/Fortsetzen, „Aktuelle Datei abbrechen“ und „Alles abbrechen“ funktionieren; abgebrochene Dateien
  hinterlassen keine Teil-MP3, bereits fertige MP3s bleiben erhalten.
* Schließen während der Verarbeitung → Rückfrage „In den Infobereich minimieren / Abbrechen und beenden /
  Weiterarbeiten“; im Infobereich wurden alle drei Einträge (PDF, gemischter TXT, Direkteingabe) fertig umgewandelt.
* Direkteingabe: „Jetzt umwandeln“ wandelt nur den eingegebenen Text um (fehlt der Dateiname, wird einer
  vorgeschlagen), andere wartende Einträge bleiben unverändert.
* „▶ Stimme testen“: Hörprobe wird erzeugt und abgespielt.
* Aussprachewörterbuch mit Live-Test: „Das ADV-Treffen ist am 3.10. um 14:30 Uhr.“ → „Das A De Fau-Treffen
  ist am dritten Oktober um vierzehn Uhr dreißig.“
* Einstellungen → Design Hell/Dunkel/System wird sofort umgeschaltet (inkl. Titelleiste).
* Modellverwaltung, Einstellungen, Aussprachewörterbuch, Debug-Protokolle öffnen und funktionieren.
* Nach hartem Beenden werden beim nächsten Start übrig gebliebene temporäre Dateien erkannt und auf Wunsch entfernt.
* Zweiter Programmstart: holt das laufende Fenster nach vorn und reiht die übergebene Datei dort ein.
* Debug-Protokoll enthält nur Metadaten (Dateinamen, Zeichen-/Abschnittszahlen, Zeiten), keine Dokumentinhalte.
* Erzeugte MP3s: 44,1 kHz, mono, CBR 192 kbit/s.

Gefundene und behobene Fehler bei diesen Tests:
* Auf schmalen/hochkant gestellten Bildschirmen wurden Knopfbeschriftungen abgeschnitten bzw. überlappten
  → Knopfleisten brechen jetzt automatisch um, das Hauptfenster schaltet unter 1180 px Breite auf übereinander
  angeordnete Bereiche um.
* Dialoge (z. B. Modellverwaltung) waren breiter als ein hochkant gestellter Bildschirm → Dialoge werden auf den
  sichtbaren Bildschirmbereich begrenzt, Knopfleisten umbrechen.
* „Jetzt umwandeln“ hat die ganze Warteschlange gestartet → wandelt jetzt nur den eingegebenen Text um.
* Nach „Alles abbrechen“ zeigten nicht begonnene Einträge und der Gesamtfortschritt 100 % → zeigen jetzt den
  tatsächlichen Stand.
* Ein zweiter Programmstart zeigte nur einen Hinweis → aktiviert jetzt die laufende Instanz.
* Nach der Installation per Setup startete der TTS-Prozess in einem Fall nicht („uv trampoline failed to spawn
  Python child process“) → scheitert der Start über den venv-Starter, wird der echte Python-Interpreter der
  Laufzeit direkt gestartet (site-packages werden im Worker eingebunden). Zusätzlich Diagnose-Schalter
  `--selftest-worker` (startet den TTS-Prozess ohne Oberfläche, Ergebnis im Debug-Protokoll);
  geprüft beim Start aus PowerShell, über den Explorer und aus einem 32-Bit-Prozess.

## 5. Installer V1

* Inno Setup 6, ohne Administratorrechte, Startmenü-/Desktop-Verknüpfung mit App-Symbol, Deinstallation über
  die Windows-Einstellungen; stilles Installieren, Starten und Deinstallieren geprüft.

## 6. Tests der Version 2

**Oberflächensprachen**
* `scripts/i18n_check.py --strict`: alle 546 Texte in allen 10 Übersetzungen vorhanden; Platzhalter,
  Tastenkürzel und Zeilenumbrüche stimmen mit dem deutschen Quelltext überein.
* `scripts/i18n_ui_scan.py` mit Pseudosprache „qps“: Hauptfenster und alle Dialoge (Modellverwaltung,
  Einstellungen, Aussprachewörterbuch, Debug-Protokolle, Eigene Stimme, Lizenzen) enthalten keinen
  sichtbaren Text mehr, der nicht übersetzt wird (einzige Ausnahme: der Produktname „Tesseract (OCR):“).
* Derselbe Scan in allen 10 Sprachen: kein deutscher Text mehr sichtbar.
* Darstellung geprüft (Bildschirmfotos): Chinesisch, Hindi, Bengalisch in eigener Schrift; Arabisch und Urdu
  gespiegelt von rechts nach links, inklusive der umbrechenden Knopfleisten und Fortschrittsbalken.
* Gefundene und behobene Fehler: Zahlenpaare wie „37 / 112“ erschienen in Arabisch/Urdu als „112 / 37“
  (werden jetzt als Links-nach-rechts-Einheit eingebettet); Pfeile in Menüpfaden zeigten in Arabisch/Urdu in
  die falsche Richtung; umbrechende Hinweistexte wurden bei längeren Übersetzungen abgeschnitten; Spaltenköpfe
  der Warteschlange waren in manchen Sprachen zu schmal; Zahlen werden im Format der Oberflächensprache
  ausgegeben (z. B. 4.334 / 4,334 / 4 334).
* Vorher unbemerkter Fehler in der Modellverwaltung behoben: der Download-Fortschritt in der Oberfläche
  brach mit einem Entpackfehler ab (5 statt 6 Werte).

**Datenübernahme und Datenschutz**
* Übernahme des V1-Datenordners (Umbenennen, `pyvenv.cfg` und gespeicherte Pfade nachziehen) automatisiert
  getestet; ein Pfad, der nur mit dem alten Ordnernamen beginnt („TextToMP3x“), bleibt unverändert.
* Debug-Protokoll: Benutzerordner, Benutzername (auch in Groß-/Kleinschreibung und mit `/`) und Rechnername
  werden ersetzt; gewöhnliche Wörter, die den Benutzernamen enthalten, bleiben unverändert.
* Repository: keine Benutzernamen, Pfade, Rechnernamen, Dokumente oder Protokolle des Testsystems; die
  Samsung-Notes-Testdateien eines Drittprojekts sind nicht enthalten.

**Build, Installation und Betrieb auf dem Testsystem (Windows 11, RTX 3090)**
* Release-Build mit Übersetzungsprüfung: Programmordner 759 MB, portable ZIP 304 MB, Installer 268 MB.
* Installer auf einem Rechner mit installierter V1: V1 wurde erkannt und still deinstalliert (Registry-Eintrag
  und Programmordner entfernt), Startmenü-Einträge „ADV TTS (W01 V2)“ und „… deinstallieren“ angelegt.
* Erster Start: Der V1-Datenordner wurde übernommen (`%LOCALAPPDATA%\TextToMP3` → `%LOCALAPPDATA%\ADV TTS (W01)`),
  `pyvenv.cfg` zeigt auf den neuen Interpreter-Ordner, alle Modelle (Qwen3-TTS Base/CustomVoice, drei
  Piper-Stimmen), Stimmen, Einstellungen und das Aussprachewörterbuch sind ohne erneuten Download vorhanden.
* TTS-Selbsttest (`ADV-TTS.exe --selftest-worker`): OK mit RTX 3090 und CUDA. Der venv-Starter von uv
  funktioniert nach dem Verschieben nicht mehr („uv trampoline failed …“); die App startet dann automatisch den
  Basis-Interpreter direkt und merkt sich das für die nächsten Starts.
* Debug-Protokoll des Testsystems enthält den Benutzernamen nicht mehr (geprüft per Suche im Protokoll).
* End-to-End auf der GPU (10 Einträge, `tests/e2e_test.py`): 8 × Fertig (DOC über das übernommene LibreOffice,
  gescanntes PDF mit OCR, englisches PDF, DOCX, gemischter DE/EN-Text, TXT, Samsung-Notes-Tabelle,
  Direkteingabe), 2 × erwartete Fehlermeldung (kennwortgeschütztes PDF, Samsung-Notiz ohne lesbaren Text).
  Gesamtdauer 163 s für rund 317 s Audio.
* Bildschirmfotos in `docs/images` wurden auf dem Testsystem mit Windows-Schriften erzeugt
  (`scripts/screenshots.py`, eigener leerer Datenordner, Beispielpfade).
* Gefundener und behobener Fehler: Samsung-Notizen mit wenig getipptem Text und ohne Handschrift wurden per OCR
  gelesen und der getippte Text dadurch ersetzt – jetzt bleibt der getippte Text erhalten.


## 7. Version 3.0.0

**Fernzugriff** (`tests/remote_test.py`, 54 Prüfungen, auf Windows 11 und Linux bestanden): Kopplung (Einmalcode, Ablauf, Sperre nach
Fehlversuchen), Zugangsschlüssel, Hochladen mit Umlauten und Größengrenze, doppelte Sendungen, alle Steuerbefehle, Einstellungen,
Bibliothek, MP3-Abruf mit Teilbereichen, Abweisen öffentlicher Absenderadressen, Neustart des Servers, belegter Port.

**Ausgabe und Datenübernahme** (`tests/edition_test.py`): Daten von Version 1 und 2 werden übernommen und Pfade angepasst, der
Datenordner einer anders benannten Ausgabe bleibt unberührt, Sprachauswahl beim ersten Start in allen 11 Sprachen.

**Gebautes Programm auf dem Testsystem** (`tests/remote_exe_test.py`): Datei über die Schnittstelle gesendet, mit Qwen3-TTS auf der
RTX 3090 gesprochen, MP3 über die Schnittstelle abgeholt und mit der Datei auf dem PC verglichen – identisch.

**Installer:** Installation ohne Administratorrechte, erster Start mit Sprachauswahl, vollständige Deinstallation.

**Oberfläche:** Kontrollkästchen ohne Haken waren unter Windows im hellen Design kaum zu erkennen, Pfeile in Auswahl- und
Zahlenfeldern wurden verzerrt gezeichnet; beides ist behoben.

## 8. Version 4.0.0

**Geschwindigkeit und VRAM von Libra-TTS** (RTX 3090, bf16): 22 Aufnahmen in elf Sprachen, 535 s Audio in 111 s, also rund 4,8× schneller
als Echtzeit, ohne nennenswerten Unterschied zwischen den Sprachen. Modell laden 1–3 s, höchstens 1,6 GB VRAM. Zusammen mit beiden
Qwen3-Modellen sind 9,6 GB belegt; bei weniger als 10 GB VRAM hält die App nur eine Engine gleichzeitig geladen.

**Verständlichkeit:** je Sprache fünf Sätze mit zwei Stimmen, mit Whisper und MMS-1B zurückerkannt. Ergebnisse je Sprache in
[`MODELLE.md`](MODELLE.md). Kein Satz fehlte und keiner war abgeschnitten. Aussprache und Klang wurden nicht von Muttersprachlern beurteilt.

**Spracherkennung und Textaufbereitung** (`tests/language_test.py`, 69 Prüfungen, auf Windows 11 und Linux bestanden): Erkennung je Absatz
und Satz, Satzenden für Chinesisch, Hindi, Bengalisch, Arabisch und Urdu, Zahlen, Daten, Uhrzeiten, Beträge und Einheiten in allen elf
Sprachen, indische, bengalische und arabische Ziffern, Textdateien in kyrillischen, chinesischen und arabischen Windows-Zeichensätzen,
Aussprachewörterbuch, Übernahme der Stimmen aus Version 3.

**Texterkennung in gescannten PDFs** (`tests/ocr_test.py`, je zwei Seiten in 11 und 16 Punkt, Sprache nicht vorgegeben): in allen elf
Sprachen richtig erkannt. Gefundene und behobene Fehler:
* Tesseract übersprang oder verdrehte auf chinesischen, bengalischen und arabischen Seiten je nach Schriftgröße ganze Zeilen
  (Chinesisch in 16 Punkt: nur 39 % des Textes gelesen). Seiten in chinesischer, indischer und arabischer Schrift werden jetzt
  mehrmals gelesen (verkleinert und mit anderer Seitenanalyse) und zeilenweise zusammengeführt. Das dauert je Seite einige Sekunden länger.
* Kurze oder gemischte Seiten wurden vereinzelt der falschen Schrift zugeordnet; im Zweifel entscheidet jetzt eine Leseprobe.
* Das Hindi-Satzzeichen „।“ kam als „|“ an, die Sätze wurden dadurch nicht getrennt.

Übereinstimmung der Zeichen auf 90 Seiten mit Windows-Schriften (9 bis 19 Punkt, 300 dpi): Hindi 99,9 %, Urdu 99,7 %, Arabisch 99,2 %,
Chinesisch 99,0 %, Bengalisch 98,7 %; schlechteste Seite 96 %.

**Fernzugriff** (`tests/remote_test.py`, 56 Prüfungen, auf Windows 11 und Linux bestanden): Sprachen und Stimmen je Sprache über die
Schnittstelle, die alten Felder für Version 1 der Handy-App werden weiter bedient. Handy-App im Emulator (Android 15): öffentliche und
private Ausgabe je 32 von 32 Prüfungen, darunter Update von Version 1 mit erhaltener Kopplung und Stimmenwahl für Hindi.

**Gebautes Programm auf dem Testsystem** (`tests/remote_exe_test.py`): Text in elf Sprachen gesendet, jede Sprache richtig erkannt, mit
Qwen3-TTS und Libra-TTS auf der RTX 3090 gesprochen, elf MP3-Dateien in 40 s.

**Installer:** Version 3.0.0 installiert, Version 4.0.0 darüber installiert (gleicher Ordner), erster Start, vollständige Deinstallation.

## 9. Linux-Version 4.0.0

Testsystem: Ubuntu 24.04 (glibc 2.39), 2 CPU-Kerne eines Xeon mit 2,8 GHz, 8 GB RAM, **keine Grafikkarte**, virtueller Bildschirm (X11,
Fenstermanager Openbox), Programm als gewöhnlicher Benutzer. Das Rechnen auf einer NVIDIA-Karte unter Linux, Qwen3-TTS unter Linux,
vollständige Desktops (GNOME, KDE …) und die Freigabe in einer laufenden Firewall wurden **nicht** ausprobiert. Geprüft ist, dass die
CUDA-Laufzeit (PyTorch 2.8.0, cu128 und cu126) für Linux vollständig verfügbar ist.

**Bestehende Tests** laufen unter Linux: `language_test.py` 69 von 69, `remote_test.py` 56 von 56, `edition_test.py`, `ocr_test.py`
(alle elf Sprachen) und `extract_test.py` ohne Fehler. **Neu:** `linux_test.py` prüft Ordner, Dateinamenlänge in Byte, Protokoll ohne
persönliche Angaben, Autostart-Eintrag, Firewall-Befehle, Wachhalten samt Absturz, Beenden von Kindprozessen und das Entpacken der
LibreOffice-Pakete.

**Installation der Laufzeit und Modelle** über die App-eigenen Funktionen: Python 3.12 mit PyTorch 2.8.0 (CPU), Libra-TTS, Piper-Stimmen;
LibreOffice 26.8.4 geladen und ohne Administratorrechte entpackt, damit eine `.doc`-Datei gelesen.

**Installiertes .deb-Paket** (`tests/remote_exe_test.py`): Start, Datei über die Fernzugriffs-Schnittstelle gesendet, mit Libra-TTS gesprochen,
MP3 abgeholt und mit der Datei auf dem Rechner verglichen – identisch. Danach Text in elf Sprachen: jede richtig erkannt und gesprochen.
Rückerkennung mit Whisper small: Deutsch und Englisch ohne Abweichung, Französisch, Spanisch, Portugiesisch und Chinesisch 1–7 %.

**Start und Fenster:** AppImage mit FUSE und mit `--appimage-extract-and-run`, .deb-Paket unter X11 und unter Wayland (Weston); Autostart in einen
nachgebildeten Infobereich, der erst nach dem Programm erscheint; ein zweiter Start mit Datei holt das laufende Fenster nach vorn und
reiht die Datei ein; `--selftest-worker`.

**Dokumente mit Piper** (`tests/e2e_test.py`, 19 Einträge): 13 × fertig (DOC, DOCX, PDF mit und ohne OCR, TXT in vier Codierungen,
Samsung-Notizen mit Tabelle, Direkteingabe), 6 × die erwartete Meldung (beschädigt, leer, verschlüsselt, Notiz ohne Text). Während der Pause
entstand kein weiterer Abschnitt.

**Gefundener und behobener Fehler (alle Systeme):** Libra-TTS war auf der CPU kaum benutzbar, weil der hintere Teil des Decoders in
float16 rechnete, das Prozessoren nur in Software beherrschen. In float32 braucht er für 1,9 s Audio 1,1 s statt 100 s; ein
ganzer Satz von 3,4 s Länge ist nach 12,9 s fertig statt nach 183,5 s. Die Ausgabe weicht um höchstens 0,33 % der Vollaussteuerung ab.
Auf dem kleinen Testsystem ist Libra-TTS damit rund 4,5-mal langsamer als Echtzeit, Piper etwas schneller als Echtzeit.

## 10. Bekannte Einschränkungen

* Handschrift-OCR (Samsung Notes) ist naturgemäß fehleranfällig; Text vor der Umwandlung in der Vorschau prüfen.
* Die Lesereihenfolge sehr komplexer PDF-Layouts (Tabellen, verschachtelte Spalten) kann von der
  Original-Optik abweichen – Korrektur in der Textvorschau möglich.
* Mehrspaltige gescannte Seiten in chinesischer, indischer oder arabischer Schrift werden nicht zuverlässig Spalte für Spalte gelesen
  (lateinische und kyrillische schon); die Reihenfolge lässt sich in der Textvorschau korrigieren.
* Gesperrte (verschlüsselte) Samsung-Notizen und kennwortgeschützte PDFs können nicht gelesen werden.
