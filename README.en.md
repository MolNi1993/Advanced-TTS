<p align="center">
  <img src="docs/images/symbol.png" width="112" alt="ADV TTS (W01 V2)">
</p>

<h1 align="center">ADV TTS (W01 V2)</h1>

<p align="center">
  <b>Turn text and documents into natural speech as MP3 – locally on Windows 11, on your own GPU</b><br>
  Qwen3-TTS 1.7B with CUDA graphs · TXT, PDF (with OCR), DOC, DOCX, Samsung Notes · German and English speech · fully offline
</p>

<p align="center">
  <a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/License-MIT-blue"></a>
  <img alt="Windows 11 x64" src="https://img.shields.io/badge/Windows-11%20x64-0078D4">
  <img alt="Version 2.0.0" src="https://img.shields.io/badge/Version-2.0.0-success">
  <img alt="GPU: NVIDIA CUDA" src="https://img.shields.io/badge/GPU-NVIDIA%20CUDA-76B900">
  <img alt="UI: 11 languages" src="https://img.shields.io/badge/UI-11%20languages-orange">
</p>

<p align="center"><a href="README.md">Deutsche Version</a></p>

---

ADV TTS reads texts and whole documents aloud with an AI speech model and saves the result as an MP3
file. Everything runs **locally**: speech synthesis is computed on the NVIDIA graphics card, there are
no cloud services and no telemetry. Internet access is only needed once, to download the TTS runtime
and the models.

The app is built for **long texts**: it splits documents into sensible segments, detects per paragraph
(and per sentence where needed) whether German or English must be spoken, spells out numbers, dates and
abbreviations, and joins the segments into one MP3 without clicks, gaps or volume jumps.

![Main window during a conversion (English UI)](docs/images/oberflaeche-englisch.png)

## Features

**Input**
- Large text field for direct input with a freely chosen file name
- Single files, multiple selection, whole folders (optionally recursive), drag and drop
- **TXT** with automatic detection of UTF-8 (with/without BOM), UTF-16 and Windows code pages
- **DOCX** in reading order: headings, paragraphs, lists, tables, text boxes
- **DOC** via LibreOffice in the background (no Microsoft Word needed; the app can set LibreOffice up
  itself without admin rights)
- **PDF** with PyMuPDF: column detection, removal of headers/footers and page numbers, headings by font
  size; pages without text are read with **offline OCR** (Tesseract, German + English)
- **Samsung Notes (SDOCX)** with its own parser for typed text, tables and code blocks; handwriting is
  rendered locally and recognised with OCR; locked or broken notes are rejected with a clear message

**Text**
- Preview and editing before conversion; lines starting with `# ` are headings
- Optional cleanup (spaces, blank lines, PDF hyphenation, line breaks inside sentences); original files are never changed
- Speech language **Auto / German / English** – automatic per paragraph, per sentence in mixed paragraphs
- Language-specific normalisation of numbers, years, dates, times, percentages, currencies and abbreviations
- **Pronunciation dictionary** with rules for German, English or both and a live test (e.g. `ADV` → "A De Fau")

**Voices and output**
- Four bundled voices (Lena and Jonas for German, Emma and Daniel for English), built-in speakers of the
  CustomVoice model, Piper as a fast CPU alternative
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
- Light, dark or Windows theme; adapts to narrow and portrait screens
- **User interface in 11 languages** (German by default); Arabic and Urdu right-to-left
- Model manager with guided download, progress, location, deleting and switching models
- Detailed **debug log** per start – without document contents and without personal paths

## Screenshots

| Main window (German, light) | Main window (German, dark) |
|---|---|
| ![Main window light](docs/images/hauptfenster-hell.png) | ![Main window dark](docs/images/hauptfenster-dunkel.png) |

| Settings: user-interface language (expanded) | Model manager |
|---|---|
| ![Settings](docs/images/einstellungen-sprache.png) | ![Model manager](docs/images/modellverwaltung.png) |

| Arabic (right-to-left) | Chinese (Mandarin) |
|---|---|
| ![Arabic](docs/images/oberflaeche-arabisch.png) | ![Chinese](docs/images/oberflaeche-chinesisch.png) |

> The screenshots are produced on Windows 11 by `scripts/screenshots.py` straight from the UI, with
> invented sample files, sample paths and sample progress – no real data.

## Performance

Measured on Windows 11 with an NVIDIA GeForce RTX 3090 (24 GB):

| | Value |
|---|---|
| Speed Qwen3-TTS 1.7B (bf16, CUDA graphs) | about 2.5–3× faster than real time (14,133 characters → 851 s audio in 283 s) |
| VRAM | about 4.3 GB (Base) or 8.5 GB (Base + CustomVoice) |
| Model loading | 6–16 s, once per session |
| Completeness (checked with Whisper) | word error rate 4.5–6.3 %, no missing segments, 0 clicks, 0 unwanted pauses |

Details (German): [`docs/TESTBERICHT.md`](docs/TESTBERICHT.md).

## Installation

[Releases](../../releases) offers two variants:

- **`ADV-TTS-W01-V2-Setup.exe`** – installer without admin rights, installs to
  `%LOCALAPPDATA%\Programs\ADV TTS (W01 V2)` with a Start-menu and optional desktop shortcut.
- **`ADV-TTS-W01-V2-win64-portable.zip`** – unzip and start `ADV-TTS.exe`.

On first start the **model manager** opens. "Install recommended components" downloads the TTS runtime
(Python 3.12 + PyTorch 2.8 with CUDA 12.8, about 3.5 GB), Qwen3-TTS 1.7B Base (about 4.3 GB) and the
Piper voices Thorsten (German) and Lessac (English). Everything is stored in `%LOCALAPPDATA%\ADV TTS (W01)`;
afterwards the app works **fully offline**. The models are not part of the EXE.

**Requirements:** Windows 11 (or 10) 64-bit; recommended an NVIDIA GPU with at least 8 GB VRAM and
driver ≥ 570; 16 GB RAM (32–64 GB recommended); about 15–20 GB free disk space. Without a CUDA GPU the
synthesis runs on the CPU (much slower); Piper is meant for that case.

**Upgrading from V1 ("TextToMP3"):** the installer removes the old program. On first start V2 takes over
the old data folder `%LOCALAPPDATA%\TextToMP3` with runtime, models, custom voices, settings and
pronunciation dictionary – nothing has to be downloaded again.

## User-interface language

German (default after installation), English, Mandarin Chinese, Hindi, Spanish, French, Arabic (Modern
Standard), Bengali, Portuguese, Russian and Urdu. Change it under *Tools → Settings → General →
User-interface language*; the list is collapsed by default and opens with a click on its heading.
The new language applies after a restart, which the app offers right away. The **speech output** stays
German and English – the UI language only changes menus, buttons and messages.
How to translate new texts: [`docs/UEBERSETZUNG.md`](docs/UEBERSETZUNG.md) (German).

## Privacy and debug log

- Documents and texts are processed locally only; no cloud TTS, no telemetry. Internet access happens
  only when you actively download components in the model manager.
- Each start writes `ADV-TTS_YYYY-MM-DD_HH-MM-SS.txt` to `%LOCALAPPDATA%\ADV TTS (W01)\logs` with app and
  Windows version, CPU, GPU, CUDA, VRAM, model, file names, extraction steps, character and segment
  counts, timings, warnings and full error traces – **no document contents**; the user folder, user name
  and computer name are replaced by `%USERPROFILE%`, `%USERNAME%` and `%COMPUTERNAME%`.

## Technology

- **Two processes:** the PySide6 UI (frozen with PyInstaller) and a TTS process in its own Python 3.12
  runtime with PyTorch/CUDA, connected by JSON lines over stdin/stdout. The UI stays responsive; a CUDA
  error in the TTS process does not take the UI down, the segment is retried.
- **Qwen3-TTS 1.7B** (Apache-2.0) in bf16 with SDPA attention and the CUDA graphs of `faster-qwen3-tts`;
  duration plausibility check with retry; smaller batches on out-of-memory.
- **Language detection** with py3langid restricted to German/English plus stop-word matching on document,
  paragraph and sentence level; **normalisation** with num2words and custom rules per language.
- **Audio:** silence trimming, level matching (±9 dB, peak −1 dBFS), fades, defined pauses, RF64 WAV
  intermediate, MP3 via FFmpeg/libmp3lame (44.1 kHz, CBR).
- **Translations:** `tr()` with German source strings and one JSON file per language; scripts check
  completeness, placeholders and forgotten strings.

Architecture (German): [`docs/ARCHITEKTUR.md`](docs/ARCHITEKTUR.md) · model choice: [`docs/MODELLE.md`](docs/MODELLE.md).

## Building from source

Windows 11, Python 3.12, [uv](https://docs.astral.sh/uv/), optionally Inno Setup 6:

```powershell
uv venv build_env --python 3.12
uv pip install --python build_env\Scripts\python.exe -r requirements-build.txt uv
build_env\Scripts\python.exe build\ci\prepare_tools.py ..\toolcache ffmpeg uv tesseract
powershell -ExecutionPolicy Bypass -File build\build_release.ps1 -BuildEnv build_env -ToolCache ..\toolcache -Out ..\release
ISCC.exe "/DSourceDir=..\release\dist\ADV TTS (W01 V2)" /DOutDir=..\release build\installer.iss
```

## License

The source code is under the [MIT License](LICENSE). Models, voices and bundled programs keep their own
licenses – see [`THIRD_PARTY_LICENSES.md`](THIRD_PARTY_LICENSES.md). PyMuPDF (in the program package) is
AGPL-3.0, FFmpeg and sdocx-cli are GPL-3.0, and the Piper voice "Lessac" is non-commercial only; the
finished program package is therefore meant for private, non-commercial use. The bundled voices Lena,
Jonas, Emma and Daniel were generated locally with Qwen3-TTS-VoiceDesign from text descriptions and do
not represent real people.
