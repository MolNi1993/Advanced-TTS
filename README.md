<p align="center">
  <img src="docs/icon.png" width="112" alt="Advanced TTS app icon">
</p>

<h1 align="center">Advanced TTS</h1>

<p align="center">
  <b>Turn text and documents into natural speech as MP3 – locally on Windows and Linux, on your own GPU</b><br>
  TXT, PDF (with OCR), DOC, DOCX, Samsung Notes · speech and interface in 11 languages · Android remote control · fully offline
</p>

<p align="center">
  <a href="LICENSE"><img alt="License: AGPL-3.0" src="https://img.shields.io/badge/License-AGPL--3.0-blue"></a>
  <img alt="Windows 10/11 x64" src="https://img.shields.io/badge/Windows-10%2F11%20x64-0078D4">
  <img alt="Linux x64" src="https://img.shields.io/badge/Linux-x64-FCC624">
  <a href="../../releases/latest"><img alt="Version 4.0.0" src="https://img.shields.io/badge/Version-4.0.0-success"></a>
  <img alt="Internet: model download only" src="https://img.shields.io/badge/Internet-model%20download%20only-lightgrey">
</p>

<p align="center">
  <b>English</b> ·
  <a href="README.fr.md">Français</a> ·
  <a href="README.de.md">Deutsch</a> ·
  <a href="README.ru.md">Русский</a> ·
  <a href="README.zh.md">中文</a> ·
  <a href="README.hi.md">हिन्दी</a>
</p>

---

Advanced TTS reads texts and whole documents aloud with an AI speech model and saves the result as an MP3
file. Everything runs **locally**: speech synthesis is computed on the NVIDIA graphics card, there are
no cloud services and no telemetry. Internet access is only needed once, to download the TTS runtime
and the models.

The app is built for **long texts**: it splits documents into sensible segments, detects per paragraph
(and per sentence where needed) which of the eleven languages must be spoken, spells out numbers, dates and
abbreviations, and joins the segments into one MP3 without clicks, gaps or volume jumps.

**Download:** the Windows installer is on the [Releases page](../../releases/latest), the AppImage and the .deb package for Linux are in the release [v4.0.0-linux](../../releases/tag/v4.0.0-linux). Requires Windows 11 or 10 or a 64-bit Linux desktop; an NVIDIA GPU with at least 8 GB VRAM is recommended.

## Screenshots

![Main window during a conversion](docs/images/en/main-dark.png)

| Main window (light) | Direct text input (dark) |
|---|---|
| ![Main window (light)](docs/images/en/main-light.png) | ![Direct text input (dark)](docs/images/en/text-input.png) |

| Remote access from the phone | Model manager |
|---|---|
| ![Remote access from the phone](docs/images/en/remote.png) | ![Model manager](docs/images/en/models.png) |

| Settings: user-interface language | Pronunciation dictionary with live test |
|---|---|
| ![Settings: user-interface language](docs/images/en/settings.png) | ![Pronunciation dictionary with live test](docs/images/en/pronunciation.png) |

| Language selection on first start | Arabic (right-to-left) |
|---|---|
| ![Language selection on first start](docs/images/en/first-start.png) | ![Arabic (right-to-left)](docs/images/ar/main-light.png) |

| Main window on Linux | Remote access on Linux |
|---|---|
| ![Main window on Linux](docs/images/en/linux-main.png) | ![Remote access on Linux](docs/images/en/linux-remote.png) |

> The screenshots are produced on Windows 11 (the last two on Linux) by `scripts/screenshots.py` straight from the UI, with invented sample files, paths and
> addresses – no real data.

## Contents

- [Features](#features)
- [Performance](#performance)
- [Installation](#installation)
- [Linux](#linux)
- [Usage](#usage)
- [User-interface language](#user-interface-language)
- [Privacy and debug log](#privacy-and-debug-log)
- [Technology](#technology)
- [Building from source](#building-from-source)
- [Project structure](#project-structure)
- [License and third-party components](#license-and-third-party-components)
- [Known limitations](#known-limitations)

## Features

**Input**
- Large text field for direct input with a freely chosen file name
- Single files, multiple selection, whole folders (optionally recursive), drag and drop
- **TXT** with automatic detection of UTF-8 (with/without BOM), UTF-16 and Windows code pages (cp1252, cp850 …)
- **DOCX** in reading order: headings, paragraphs, lists, tables, text boxes
- **DOC** via LibreOffice in the background (no Microsoft Word needed; the app can set LibreOffice up
  itself without admin rights)
- **PDF** with PyMuPDF: column detection, removal of headers/footers and page numbers, headings by font
  size; pages without text are read with **offline OCR** (Tesseract, all eleven languages; script and language are
  detected per page)
- **Samsung Notes (SDOCX)** with its own parser for typed text, tables and code blocks; handwriting is
  rendered locally and recognised with OCR; locked or broken notes are rejected with a clear message

**Text**
- Preview and editing before conversion; lines starting with `# ` are headings
- Optional cleanup (spaces, blank lines, PDF hyphenation, line breaks inside sentences); original files are never changed
- **Speech in 11 languages:** German, English, French, Spanish, Portuguese, Russian, Chinese (Mandarin), Hindi, Arabic,
  Bengali and Urdu – detected automatically per paragraph, per sentence in mixed paragraphs, or set to one language
- Language-specific normalisation: "3.10.2026" → "dritter Oktober zweitausendsechsundzwanzig", "14:30 Uhr",
  "12,50 €", "87,5 %", "z. B.", "km/h" … and "$42.50" → "forty-two dollars and fifty cents"
- **Pronunciation dictionary** with rules for all languages or a single one and a live test (e.g. `ADV` → "A De Fau")

**Voices and output**
- A separate voice for each language: four bundled Qwen3-TTS voices (Lena and Jonas for German, Emma and Daniel for
  English), eight Libra-TTS voices that speak all eleven languages, built-in speakers of the CustomVoice model, Piper as
  a fast CPU alternative
- "▶" plays a voice sample; clone your own voice from a short reference recording (5–15 s)
- Speed, bitrate 128/192/256/320 kbit/s, MP3 quality, optional loudness normalisation
- Output folder of your choice or next to the source file; existing files: append a number, overwrite or skip
- Splitting: one MP3 per document, by headings, every X minutes or every X characters

**Long texts and queue**
- Chunking paragraph → sentence → punctuation → word boundary only as a last resort; separate pauses
  for sentences, paragraphs and headings
- Seamless joining (silence trimming, level matching, fades), lossless intermediate files, MP3 at the end
- Queue with status, detected language, progress in real text segments ("37 / 112"), estimated audio
  length and result; overall progress, elapsed and remaining time
- Pause, resume, cancel current file, cancel all – finished MP3 files are kept; one failing file never
  stops the batch

**Operation**
- Keeps working minimised or in the notification area; accidental closing during a conversion is caught
- GPU detection showing GPU, VRAM, device and precision; smaller batches automatically when memory runs short
- Light, dark or system theme; adapts to narrow and portrait screens
- **User interface in 11 languages** (chosen on first start); Arabic and Urdu right-to-left
- Model manager with guided download, progress, location, deleting and switching models
- Detailed **debug log** per start – without document contents and without personal paths

**Remote access from your phone**
- Android app [Advanced TTS Remote](https://github.com/MolNi1993/Advanced-TTS-Remote): send files and text, control the conversion, change voice and speed,
  listen to or download the MP3 files
- At home directly over Wi-Fi, on the go via Tailscale (no port forwarding needed)
- Encrypted, only for devices paired by QR code, turned off by default ([details](docs/REMOTE-ACCESS.md))

## Performance

Measured on Windows 11 with an NVIDIA GeForce RTX 3090 (24 GB):

| | Value |
|---|---|
| Speed Qwen3-TTS 1.7B (bf16, CUDA graphs) | about 2.5–3× faster than real time (14,133 characters → 851 s audio in 283 s) |
| Speed Libra-TTS (bf16) | about 5× faster than real time in all 11 languages |
| VRAM | about 4.3 GB (Base) or 8.5 GB (Base + CustomVoice); Libra-TTS 1.6 GB |
| Model loading | 6–16 s, once per session |
| Completeness Qwen3-TTS (checked with Whisper) | word error rate 4.5–6.3 %, no missing segments, 0 clicks, 0 unwanted pauses |
| Intelligibility Libra-TTS (character error rate of speech recognition) | 0–0.4 % German, English, French, Spanish, Portuguese, Russian; 0–5.3 % Arabic; 3.6 % Chinese; 1.4–5.6 % Hindi; 2.8–5.2 % Bengali; 1.4–5.7 % Urdu |

All measurements and test results (German): [`docs/TESTBERICHT.md`](docs/TESTBERICHT.md).

## Installation

The installer **`Advanced-TTS-v4.0.0-Setup.exe`** is on the [Releases page](../../releases/latest). It needs no admin rights, installs to
`%LOCALAPPDATA%\Programs\Advanced TTS` and adds a Start-menu and an optional desktop shortcut.

On first start the **model manager** opens. "Install Recommended Components" downloads (showing model,
size, progress and target):

- TTS runtime (Python 3.12 + PyTorch 2.8 with CUDA 12.8), about 3.5 GB
- Qwen3-TTS 1.7B Base, about 4.3 GB
- Libra-TTS, about 1 GB (reads Hindi, Arabic, Bengali and Urdu and can read all other languages too)
- Piper voices Thorsten (German) and Lessac (English), about 110 MB each

Everything is stored in `%LOCALAPPDATA%\Advanced TTS`; afterwards the app works **fully offline**.
The models are not part of the EXE.

**Requirements:** Windows 11 (or 10) 64-bit; recommended an NVIDIA GPU with at least 8 GB VRAM and
driver ≥ 570; 16 GB RAM (32–64 GB recommended); about 15–20 GB free disk space. Without a CUDA GPU the
synthesis runs on the CPU (much slower, the app tells you); Piper (German, English) and Libra-TTS are meant for that case.

SHA-256 checksums are in `SHA256SUMS.txt` in the release. The installer is not code-signed, so Windows
SmartScreen may ask for confirmation on first start.

**Upgrading from version 3:** the installer updates the program in place; settings, voices and models are kept. On first start
the app offers to download Libra-TTS.

**Upgrading from version 2 ("ADV TTS") or 1 ("TextToMP3"):** the installer removes the old program. On first start the app
takes over the old data folder (`%LOCALAPPDATA%\ADV TTS (W01)` or `%LOCALAPPDATA%\TextToMP3`) with runtime, models, custom
voices, settings and pronunciation dictionary – nothing has to be downloaded again.

## Linux

The Linux version has the same functions, voices and models as the Windows version. The release
[v4.0.0-linux](../../releases/tag/v4.0.0-linux) contains two files with the same program:

**AppImage** – runs without installation on 64-bit distributions with glibc 2.28 or newer (Ubuntu, Debian, Linux Mint, Fedora, openSUSE, Arch …):

```bash
chmod +x Advanced-TTS-v4.0.0-linux-x86_64.AppImage
./Advanced-TTS-v4.0.0-linux-x86_64.AppImage
```

**.deb package** for Debian, Ubuntu and Linux Mint – adds a menu entry and "Open with" for documents:

```bash
sudo apt install ./Advanced-TTS-v4.0.0-linux-amd64.deb
```

- **Graphics card:** NVIDIA with the proprietary driver ≥ 570. Without one the app computes on the CPU; Libra-TTS and Piper are meant for that.
- **Data** (models, settings, logs): `~/.local/share/advanced-tts`
- **`.doc` files:** an installed LibreOffice is used; otherwise the model manager sets one up without admin rights.
- **State of testing:** the packages were tested on Ubuntu 24.04 without a graphics card, with Libra-TTS in all eleven languages and with
  Piper. Computing on an NVIDIA card uses the same code as on Windows but has not been tried on Linux yet – feedback is welcome.

Tray icon, firewall, fonts, removal and troubleshooting: [`docs/LINUX.md`](docs/LINUX.md).

## Usage

1. Drop files onto the window or choose "Add Files…" / "Add Folder…" – or paste text in the "Enter Text" tab.
2. Optionally click "Show Text" to check or edit the recognised text in the preview.
3. Choose language, TTS model and voices; play a sample with "▶".
4. Set output folder, bitrate and splitting, then press **Start**.

Optional in the model manager: the CustomVoice model (4.3 GB) for built-in speakers and LibreOffice for
old `.doc` files (unpacked without installation).

**Remote control:** install [Advanced TTS Remote](https://github.com/MolNi1993/Advanced-TTS-Remote) on the phone, open *Tools → Remote access (Android)* on the PC, turn it
on and scan the QR code.

| Problem | Solution |
|---|---|
| "The TTS runtime is not installed yet" | Tools → Model Manager → "Install Recommended Components" |
| ".doc files need LibreOffice" | Model Manager → Additional Components → "Set Up LibreOffice" |
| Very slow, "CPU" in the system display | update the NVIDIA driver (≥ 570), reinstall the runtime |
| "Not enough graphics memory" | close other GPU programs, Settings → GPU & Advanced → reduce the batch size |
| Text in the wrong order (PDF) or handwriting misread | correct it in the text preview, then start |
| TTS process does not start | run `Advanced-TTS.exe --selftest-worker` (Linux: `advanced-tts --selftest-worker`); the result is in the debug log |

## User-interface language

On first start the app asks for the interface language: **English**, **German**, **Mandarin Chinese**, **Hindi**,
**Spanish**, **French**, **Arabic (Modern Standard)**, **Bengali**, **Portuguese**, **Russian** and **Urdu**.

Change it under *Tools → Settings → General → User-interface language*. The list is collapsed by
default and opens with a click on its heading. The new language applies after a restart, which the app
offers right away. Arabic and Urdu are shown right-to-left; for Chinese, Hindi and Bengali the app picks
suitable fonts of the system.

The **speech output** covers the same eleven languages and does not depend on the interface language. How to translate new texts: [`docs/UEBERSETZUNG.md`](docs/UEBERSETZUNG.md) (German).

## Privacy and debug log

- Documents and texts are processed locally only; no cloud TTS, no telemetry. Internet access happens
  only when you actively download components in the model manager.
- Each start writes `Advanced-TTS_YYYY-MM-DD_HH-MM-SS.txt` to `%LOCALAPPDATA%\Advanced TTS\logs` with app and
  Windows version, CPU, GPU, CUDA, VRAM, model, file names, extraction steps, character and segment
  counts, timings, warnings and full error traces.
- **No document contents.** The user folder, user name and computer name are replaced by
  `%USERPROFILE%`, `%USERNAME%` and `%COMPUTERNAME%`, so a log can be shared.
- Menu *Help → Debug Logs*: view, open, open folder, export, delete old ones.

## Technology

```
Advanced-TTS.exe (PySide6, PyInstaller)           TTS process (own Python 3.12 runtime)
├─ UI, queue, dialogs                             ├─ Qwen3-TTS 1.7B, bf16, SDPA, CUDA graphs
├─ Import: TXT · DOCX · DOC · PDF · SDOCX + OCR   │  (faster-qwen3-tts), voice cloning
├─ Cleanup → language detection → normalisation   ├─ Libra-TTS 0.3B (all 11 languages, GPU or CPU)
│                                                 └─ Piper (ONNX, CPU)
├─ Chunking → synthesis ── JSON lines over stdin/stdout ──┘
└─ Joining (RF64 WAV) → MP3 (FFmpeg/LAME)
```

- **Two processes:** the UI stays responsive during synthesis; a CUDA error or out-of-memory in the TTS
  process does not take the UI down, the segment is retried. PyTorch and CUDA (several GB) are not in
  the EXE but in a separately managed runtime.
- **Qwen3-TTS 1.7B** (Apache-2.0) with the CUDA graphs of `faster-qwen3-tts`; the model is loaded once
  per session. Duration plausibility check with retry; smaller batches on out-of-memory.
- **Libra-TTS** (Apache-2.0, 0.3B parameters) runs in the same runtime and reads what Qwen3-TTS does not know. In mixed
  documents each language goes to the model of its voice; with 10 GB VRAM or more both models stay loaded.
- **Language detection** by script (Cyrillic, Chinese, Devanagari, Bengali, Arabic/Urdu) and with py3langid plus stop-word
  matching for the Latin-script languages; **normalisation** with num2words and custom rules for each of the 11 languages.
- **Audio:** silence trimming, level matching (±9 dB, peak −1 dBFS), fades, defined pauses, lossless
  RF64 WAV intermediate, MP3 via FFmpeg/libmp3lame (44.1 kHz, CBR).
- **Translations:** `tr()` with German source strings and one JSON file per language; scripts check
  completeness, placeholders and forgotten strings.

In detail (German): [`docs/ARCHITEKTUR.md`](docs/ARCHITEKTUR.md) · model choice: [`docs/MODELLE.md`](docs/MODELLE.md) ·
tests: [`docs/TESTBERICHT.md`](docs/TESTBERICHT.md).

## Building from source

The Linux packages are built with the scripts in `packaging/linux`, see [`docs/LINUX.md`](docs/LINUX.md#building-from-source). For Windows:

Requirements: Windows 11, Python 3.12, [uv](https://docs.astral.sh/uv/), optionally Inno Setup 6.

```powershell
# 1. Build environment
uv venv build_env --python 3.12
uv pip install --python build_env\Scripts\python.exe -r requirements-build.txt uv

# 2. Put the release tools (FFmpeg, Tesseract with deu/eng, uv) into a cache
#    (install Tesseract first, e.g. winget install UB-Mannheim.TesseractOCR)
build_env\Scripts\python.exe packaging\ci\prepare_tools.py ..\toolcache ffmpeg uv tesseract

# 3. Build the release (translation check, PyInstaller, worker, voices, tools, ZIP)
powershell -ExecutionPolicy Bypass -File packaging\build_release.ps1 -BuildEnv build_env -ToolCache ..\toolcache -Out ..\release

# 4. Installer (optional)
powershell -ExecutionPolicy Bypass -File packaging\build_installer.ps1 -BuildEnv build_env -Out ..\release
```

Result: `release\dist\Advanced TTS\Advanced-TTS.exe`, `release\Advanced-TTS-v4.0.0-portable.zip`
and `release\Advanced-TTS-v4.0.0-Setup.exe`.

More scripts: `scripts/i18n_extract.py`, `scripts/i18n_check.py`, `scripts/i18n_lint.py`,
`scripts/i18n_ui_scan.py` (translations), `scripts/screenshots.py` (screenshots),
`packaging/ci/bench.py` (GPU measurement and Whisper check), `tests/` (test documents and test runs;
`tests/fetch_sdocx_samples.py` downloads the Samsung Notes samples).

## Project structure

```
src/main.py                    entry point (Advanced-TTS.exe)
src/advtts/
  i18n/                        UI translations (de as source, 10 JSON files)
  text/                        importers, OCR, cleanup, language detection, normalisation, chunking, dictionary
  tts/                         model catalogue, downloads, runtime management, worker client
  audio/                       joining, MP3 encoding
  jobs/                        queue and batch processing
  remote/                      remote access: HTTPS server, pairing, firewall and autostart (Windows and Linux)
  ui/                          PySide6 interface and dialogs
worker/ttsworker/              TTS process (runs in the TTS runtime), engines: qwen3, libra, piper
worker/libra_tts/              inference code of Libra-TTS (Apache-2.0)
assets/                        app icon, bundled voices (reference recordings)
packaging/                     PyInstaller spec, release script, installer, CI helpers
packaging/linux/               helper programs, AppImage and .deb package
scripts/                       translation tools, screenshots
docs/                          architecture, models, test report, translation, images
tests/                         test documents and test scripts
third_party_bin/               sdocx-cli.exe (GPL-3.0) for rendering handwritten Samsung notes
```

## License and third-party components

Advanced TTS is free software under the [GNU Affero General Public License 3.0](LICENSE) (AGPL-3.0): you may use, change and
share it, and whoever passes on a changed version has to publish its source code under the same license. The reason is
PyMuPDF, which is part of the program package and is itself AGPL-3.0. Version 2.0.0 was released under the MIT License.

Models, voices and bundled programs keep their own licenses – see [`THIRD_PARTY_LICENSES.md`](THIRD_PARTY_LICENSES.md). FFmpeg
and sdocx-cli are GPL-3.0. Only the optional Piper voice "Lessac" is limited to non-commercial use; it is not part of the
package. The bundled voices Lena, Jonas, Emma and Daniel were generated locally with Qwen3-TTS-VoiceDesign from text
descriptions and do not represent real people.

## Known limitations

- Hindi, Arabic, Bengali and Urdu are read by Libra-TTS only; own cloned voices work in the seven languages of Qwen3-TTS.
- Arabic and Urdu are normally written without short vowels – the model has to infer them and can be wrong for rare words
  and names. The pronunciation dictionary helps.
- Handwriting OCR (Samsung Notes) is error-prone by nature – check the text in the preview before converting.
- The reading order of very complex PDF layouts can differ from the visual order – correct it in the preview.
- Locked Samsung notes and password-protected PDFs cannot be read.
- A change of the interface language only takes effect after a restart.
