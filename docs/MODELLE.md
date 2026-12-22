# Modellauswahl und verwendete Modelle

## Geprüfte Kandidaten (Stand Oktober 2026)

| Modell | Deutsch | Englisch | Windows/CUDA | VRAM | Lange Texte | Lizenz | Ergebnis |
|---|---|---|---|---|---|---|---|
| **Qwen3-TTS 12Hz 1.7B** | sehr gut (offiziell unterstützt) | sehr gut | nativ, SDPA, ohne flash-attn | ~5–8 GB (bf16) | mit Satz-Chunking stabil | Apache-2.0 | **Standard-Engine** |
| Chatterbox Multilingual V3 | gut | sehr gut | läuft, aber strikte Torch/Transformers-Pins (unverträglich mit Qwen3 in einer Umgebung) | ~7 GB | gut | MIT (Wasserzeichen) | als künftiges zweites Backend vorgesehen |
| XTTS-v2 (coqui-tts) | gut, „Vorlese-Ton“ | gut | erprobt | 4–6 GB | 250-Zeichen-Grenze, Satzende-Artefakte | CPML (nicht kommerziell) | nicht Standard |
| Fish Audio S2 Pro | sehr gut | exzellent | offiziell Linux/WSL; nativ auf 3090 ~5× langsamer als Echtzeit | 21–23 GB | gut | Research License | für Windows-Standardbetrieb ungeeignet |
| OpenAudio S1-mini | gut | gut | Windows möglich | ~4 GB | ordentlich | CC-BY-NC-SA | von Qwen3 übertroffen |
| F5-TTS (DE-Fine-Tunes) | gut | gut | läuft | 3–6 GB | eigenes Chunking | CC-BY-NC | nur Klonen, keine Fertigstimmen |
| Kokoro-82M | **kein Deutsch** | sehr gut | sehr gut | < 1 GB | gut | Apache-2.0 | scheidet aus |
| **Piper** | ordentlich (Thorsten) | ordentlich | CPU, sehr schnell | – | unproblematisch | GPL-3.0 / Stimmen je Datensatz | **schneller Fallback** |

Ausschlaggebend für Qwen3-TTS: beste Kombination aus deutscher und englischer Qualität, permissiver Lizenz,
nativer Windows-Lauffähigkeit und vertretbarem VRAM-Bedarf. Die Geschwindigkeit des Standard-Pakets unter
Windows ist der Schwachpunkt; deshalb nutzt Advanced TTS die CUDA-Graph-Beschleunigung von
`faster-qwen3-tts` (MIT), die die Python-Overhead-Last der autoregressiven Schleife beseitigt. Ist sie nicht
verfügbar, fällt die Engine automatisch auf die Standard-Inferenz mit Stapelverarbeitung zurück.

## Verwendete Modelle

| Modell-ID in der App | Hugging-Face-Repository | Größe | Lizenz |
|---|---|---|---|
| qwen3-base-1.7b | Qwen/Qwen3-TTS-12Hz-1.7B-Base | 4,3 GB | Apache-2.0 |
| qwen3-custom-1.7b (optional) | Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice | 4,3 GB | Apache-2.0 |
| piper-de-thorsten-high | rhasspy/piper-voices (de_DE-thorsten-high) | 109 MB | CC0-1.0 |
| piper-de-kerstin-low (optional) | rhasspy/piper-voices (de_DE-kerstin-low) | 61 MB | CC0-1.0 |
| piper-en-lessac-high | rhasspy/piper-voices (en_US-lessac-high) | 109 MB | Blizzard-2013 (nicht kommerziell) |

Speicherort: `%LOCALAPPDATA%\Advanced TTS\models\<Modell-ID>`. Nach dem Download wird nur noch lokal gelesen
(`HF_HUB_OFFLINE=1`).

## Mitgelieferte Stimmen

Die Stimmen **Lena, Jonas (Deutsch)** sowie **Emma, Daniel (Englisch)** wurden beim Build lokal mit
`Qwen3-TTS-12Hz-1.7B-VoiceDesign` aus Textbeschreibungen erzeugt (je 4 Kandidaten, Auswahl nach
Whisper-Wortfehlerrate). Sie liegen als kurze Referenzaufnahmen im Ordner `voices` und werden über das
Base-Modell geklont. Sie stellen keine realen Personen dar.

## Präzision und Optimierungen

* bf16 auf Ampere/Ada-GPUs (RTX 30xx/40xx), sonst fp16; CPU: fp32
* SDPA-Attention (kein flash-attn nötig), TF32 für Matrixoperationen
* CUDA-Graphen (faster-qwen3-tts) für Talker und Code-Predictor
* max_new_tokens pro Abschnitt proportional zur Textlänge begrenzt; Dauer-Plausibilitätsprüfung mit Neuversuch
