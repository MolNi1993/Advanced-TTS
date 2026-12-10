# Änderungen

## Nach 2.0.0 – Dokumentation und Darstellung (noch nicht in einem Release)
- **Dokumentation in sechs Sprachen:** `README.md` ist jetzt Englisch (Hauptversion); dazu
  `README.de.md`, `README.fr.md`, `README.ru.md`, `README.zh-CN.md` und `README.hi.md`, jeweils mit
  Bildschirmfotos der Oberfläche in der jeweiligen Sprache (`docs/images/<Sprache>/`).
- `scripts/screenshots.py`: Beispieldaten je Sprache (deutsche Dokumente bei deutscher Oberfläche,
  sonst englische).
- Darstellung: Die Überschrift der letzten Spalte der Modellverwaltung und die Spaltenköpfe
  „Groß/Klein beachten“ und „Nur ganzes Wort“ im Aussprachewörterbuch werden nicht mehr abgeschnitten;
  umbrechende Texte in der Modellverwaltung bekommen auch bei Schriften mit Ersatzschriftart (z. B. Hindi)
  genug Höhe.

## 2.0.0 – ADV TTS (W01 V2) – 09.12.2026
- **Neuer Name:** „ADV TTS (W01 V2)“ (vorher „TextToMP3“). Programm `ADV-TTS.exe`, installiert nach
  `%LOCALAPPDATA%\Programs\ADV TTS (W01 V2)`, Daten unter `%LOCALAPPDATA%\ADV TTS (W01)`.
- **Übernahme von V1:** Beim ersten Start wird der Datenordner der Vorgängerversion
  (`%LOCALAPPDATA%\TextToMP3`) mit TTS-Laufzeit, Modellen, Stimmen, Einstellungen und
  Aussprachewörterbuch übernommen – nichts muss neu heruntergeladen werden. Der Installer entfernt
  die alte Programmversion „TextToMP3“ automatisch.
- **Oberfläche in 11 Sprachen:** Deutsch (Standard), Englisch, Mandarin (Chinesisch), Hindi, Spanisch,
  Französisch, Arabisch (Hocharabisch), Bengalisch, Portugiesisch, Russisch und Urdu.
  Auswahl unter *Extras → Einstellungen → Allgemein → Sprache der Benutzeroberfläche*; die Liste ist
  standardmäßig eingeklappt. Arabisch und Urdu werden von rechts nach links dargestellt.
  Die Sprachausgabe selbst bleibt auf Deutsch und Englisch ausgelegt.
- **Datenschutz im Debug-Protokoll:** Benutzerordner, Benutzer- und Rechnername werden durch
  `%USERPROFILE%`, `%USERNAME%` und `%COMPUTERNAME%` ersetzt.
- LibreOffice-Bereitstellung funktioniert auch bei Pfaden mit Leerzeichen.

## 1.0.0 – TextToMP3 – 01.10.2026
- Erste Version: Qwen3-TTS 1.7B mit CUDA-Graphen, Piper als CPU-Fallback, Import von TXT, PDF
  (inkl. OCR), DOC, DOCX und Samsung Notes (SDOCX), Spracherkennung DE/EN pro Absatz und Satz,
  Normalisierung von Zahlen und Abkürzungen, Aussprachewörterbuch, Stimmklonen, Warteschlange mit
  Pause/Abbruch, Hintergrundbetrieb, Modellverwaltung, Debug-Protokoll, Installer.
