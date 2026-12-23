# Brief for translators of the Advanced TTS user interface

Source: `src/advtts/i18n/catalog.json` – list of German UI strings (`"de"`) with the code locations
where they are used (`"where"`, file:line relative to the repository root). Open the code when the context is unclear.

Output: `src/advtts/i18n/<code>.json` – one JSON object:
`{"@language": "<language name>", "<German source string>": "<translation>", ...}` with EVERY catalog string as key
(key copied byte-for-byte from catalog.json). UTF-8, `ensure_ascii=False`. Best: write a small Python script that builds
the dict and dumps it with json.dump(..., ensure_ascii=False, indent=1).

The app: Advanced TTS – a local desktop app for Windows and Linux that converts text and documents (TXT, PDF, DOC, DOCX, Samsung Notes)
into MP3 audio with an AI text-to-speech model on the user's GPU. The speech covers the same eleven languages as the interface; the
UI is being translated.

## Hard rules (checked automatically by `python3 scripts/i18n_check.py`)
1. Placeholders in braces must appear unchanged in the translation (same names, same format spec, e.g. `{vram:.0f}`);
   they may be reordered. Do not add new braces; a literal brace is never needed.
2. Keyboard accelerators: if the source has a single `&` before a letter (e.g. `&Datei`), the translation must also
   contain exactly one accelerator `&`. Latin/Cyrillic scripts: put `&` before a suitable letter of the translation.
   Chinese, Hindi, Bengali, Arabic, Urdu: append ` (&X)` where X is the Latin letter of the English equivalent
   (e.g. `文件(&F)`, `फ़ाइल (&F)`).
   `&&` is a literal ampersand, NOT an accelerator – keep `&&` (or use the word for "and" without any `&`).
3. Keep line breaks (`\n`) in the same number and places, HTML tags (`<p>`, `<b>`, `<br>` …), symbols and emoji
   (✔ ✖ ◌ ★ ▶ ⏸ · ≈ → …), and leading/trailing spaces exactly (e.g. `" min"`, `" Zeichen"` keep the leading space).
4. Never translate: Advanced TTS, Qwen3-TTS, CustomVoice, VoiceDesign, Piper, PyTorch, CUDA, GPU, VRAM, CPU, MP3, WAV, OCR,
   PDF, DOC, DOCX, TXT, SDOCX, Samsung Notes, LibreOffice, Tesseract, RapidOCR, FFmpeg, sdocx-cli, uv, Hugging Face,
   Windows, Whisper, BF16/FP16, units (MB, GB, kbit/s, ms, s, min), voice/person names (Lena, Jonas, Emma, Daniel,
   Thorsten, Kerstin, Lessac, Aiden, Ryan …), file names/extensions, license identifiers (Apache-2.0, CC0-1.0, GPL-3.0 …).
5. Every key needs a non-empty translation (use the same text if it really stays identical, e.g. "OK", "OCR").

## Terminology (German → English meaning, translate consistently)
Warteschlange = queue · Textvorschau = text preview · Textabschnitt(e) = text segment(s) (chunks of text sent to the
speech model) · Sprachsynthese = speech synthesis · Stimme = voice · Stimme testen = test voice / play voice sample ·
Hörprobe = audio sample · Eigene Stimme = custom (cloned) voice · Referenzaufnahme = reference recording ·
Modellverwaltung = model manager · TTS-Laufzeit = TTS runtime (Python + PyTorch environment) · Zusatzkomponenten =
additional components · Infobereich = notification area (system tray) · Debug-Protokoll = debug log ·
Aussprachewörterbuch = pronunciation dictionary · Ausgabeordner = output folder · Bereinigung = text cleanup ·
Überschrift = heading · Absatz = paragraph · Stapelgröße = batch size · Präzision = precision (numeric) ·
Design: Hell/Dunkel/Windows-Einstellung = theme: light/dark/system setting · Handschrift = handwriting ·
Deutsch/Englisch = the languages German/English (speech languages) · Automatisch erkennen = detect automatically ·
„Wartend“ = waiting (queued) · Abgebrochen = cancelled · Übersprungen = skipped · Fertig = done.

## Style
Concise UI language that fits buttons and labels. Polite/formal address where the language distinguishes it.
Use the target language's own quotation marks instead of German „…“ (e.g. English "…", French « … », Chinese “…”,
Russian «…»). Numbers are inserted via placeholders – do not hard-code number formats.
