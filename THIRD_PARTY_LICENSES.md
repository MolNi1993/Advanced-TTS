# Drittanbieter-Komponenten und Lizenzen

Advanced TTS steht ab Version 3.0.0 unter der **GNU Affero General Public License 3.0** (siehe `LICENSE`), weil das Programmpaket PyMuPDF (AGPL-3.0) enthält. Version 2.0.0 wurde unter der MIT-Lizenz veröffentlicht.

Die unten genannten Komponenten behalten ihre eigenen Lizenzen. Nur nicht-kommerziell nutzbar ist die Piper-Stimme „Lessac“ (Englisch); sie wird erst in der Modellverwaltung heruntergeladen, ist nicht Teil des Pakets und wird für die Sprachausgabe mit Qwen3-TTS nicht gebraucht.

## KI-Modelle (werden beim ersten Start heruntergeladen, nicht in der EXE enthalten)

| Komponente | Verwendung | Lizenz |
|---|---|---|
| Qwen3-TTS-12Hz-1.7B-Base (Alibaba Qwen) | Standard-TTS, Stimmklonen | Apache-2.0 |
| Qwen3-TTS-12Hz-1.7B-CustomVoice (Alibaba Qwen) | eingebaute Sprecher | Apache-2.0 |
| Qwen3-TTS-12Hz-1.7B-VoiceDesign (Alibaba Qwen) | nur beim Build zur Erzeugung der mitgelieferten Stimmen (Lena, Jonas, Emma, Daniel) | Apache-2.0 |
| Libra-TTS (Ekam) | Sprachausgabe in allen elf Sprachen, nötig für Hindi, Arabisch, Bengalisch und Urdu | Apache-2.0 |
| Piper-Stimme de_DE-thorsten-high | Fallback Deutsch | Datensatz CC0-1.0 (Thorsten-Voice) |
| Piper-Stimme de_DE-kerstin-low | Fallback Deutsch | CC0-1.0 |
| Piper-Stimme en_US-lessac-high | Fallback Englisch | Blizzard-2013-Lizenz (nur nicht-kommerziell) |
| RapidOCR / PP-OCR-Modelle (in rapidocr_onnxruntime) | Handschrift-OCR | Apache-2.0 |
| Tesseract tessdata_best (deu, eng), tessdata_fast (fra, spa, por, rus, chi_sim, hin, ara, ben, urd) | OCR gescannter PDFs | Apache-2.0 |

Die mitgelieferten Stimmen (Ordner `voices`) wurden lokal mit Qwen3-TTS-VoiceDesign aus Textbeschreibungen erzeugt; sie basieren auf keiner realen Person.

## Software im Release-Ordner

| Komponente | Lizenz | Hinweis |
|---|---|---|
| Python 3.12 (im Programm eingebettet) | PSF License | |
| PySide6 / Qt 6 | LGPL-3.0 | dynamisch gelinkt (Qt-Bibliotheken im Ordner `_internal`) |
| PyMuPDF / MuPDF | AGPL-3.0 | Quellcode: https://github.com/pymupdf/PyMuPDF |
| python-docx, lxml | MIT, BSD | |
| charset-normalizer | MIT | |
| py3langid | BSD-3 | |
| num2words | LGPL-2.1 | |
| soundfile / libsndfile | BSD-3, LGPL-2.1 | |
| NumPy | BSD-3 | |
| cryptography (Zertifikat für den Fernzugriff) | Apache-2.0 / BSD-3 | enthält OpenSSL (Apache-2.0) |
| segno (QR-Code) | BSD-3 | |
| onnxruntime, rapidocr_onnxruntime, OpenCV | MIT, Apache-2.0 | |
| FFmpeg (tools\ffmpeg, Build von gyan.dev) | GPL-3.0 | eigenständiges Programm, Aufruf per Prozess |
| Tesseract OCR (tools\tesseract, Build UB Mannheim) | Apache-2.0 | eigenständiges Programm |
| Inferenzcode von Libra-TTS (worker\libra_tts, https://github.com/ekambrar100/Libra-TTS) | Apache-2.0 | gekürzt um nicht benötigte Teile, Decoder für CPUs angepasst; Lizenztext liegt bei |
| sdocx-cli (tools\sdocx, https://github.com/twangodev/sdocx) | GPL-3.0 | eigenständiges Programm, nur zum Rendern handschriftlicher Samsung-Notizen |
| uv (tools\uv, Astral) | MIT / Apache-2.0 | installiert die TTS-Laufzeit |

### Abweichend in den Linux-Paketen

Die Hilfsprogramme sind hier aus den Originalquellen gebaut (`packaging/linux/prepare_tools.sh`, dort stehen alle Optionen).

| Komponente | Lizenz | Hinweis |
|---|---|---|
| FFmpeg 9.1 (tools/ffmpeg) | LGPL-2.1 | nur Audio, ohne GPL-Teile gebaut; Quellcode: https://ffmpeg.org/releases/ffmpeg-9.1.tar.xz |
| LAME 3.100 (in FFmpeg enthalten) | LGPL-2.0 | Quellcode: https://lame.sourceforge.io |
| Tesseract OCR 5.5.6, Leptonica 1.87.0 (tools/tesseract) | Apache-2.0, BSD-2 | mit libpng (libpng-Lizenz) und zlib (zlib-Lizenz) |
| sdocx-cli 0.7.0 (tools/sdocx) | GPL-3.0 | Quellcode: https://github.com/twangodev/sdocx/tree/sdocx-cli-v0.7.0 |
| uv 0.11.32 (tools/uv) | MIT / Apache-2.0 | unverändertes Programm von Astral |
| OpenCV 4.14.0 statt opencv-python | Apache-2.0 | selbst gebaut, nur Bildfunktionen; mit libjpeg-turbo (BSD-3/IJG), libpng, zlib |
| libxcb-Hilfsbibliotheken, libxkbcommon (aus Ubuntu 20.04) | MIT | von Qt für X11 gebraucht |
| AppImage-Laufzeit (nur im AppImage) | MIT | https://github.com/AppImage/type2-runtime |

## TTS-Laufzeit (wird beim ersten Start installiert)

| Komponente | Lizenz |
|---|---|
| PyTorch 2.8 (CUDA 12.8) inkl. NVIDIA-CUDA-Bibliotheken | BSD-3 / NVIDIA-EULA |
| qwen-tts | Apache-2.0 |
| faster-qwen3-tts | MIT |
| transformers, accelerate | Apache-2.0 |
| piper-tts | GPL-3.0 |
| librosa | ISC |

## Optional bereitgestellte Komponente

| Komponente | Lizenz |
|---|---|
| LibreOffice (für alte .doc-Dateien, wird bei Bedarf ohne Installation entpackt) | MPL-2.0 |
