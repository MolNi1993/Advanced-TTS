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

### Zweites Modell für Hindi, Arabisch, Bengalisch und Urdu (Dezember 2026)

Qwen3-TTS kennt zehn Sprachen, darunter sieben der elf Oberflächensprachen. Für die übrigen vier wurden verglichen:

| Modell | hi / ar / bn / ur | Windows | Größe | Lizenz | Ergebnis |
|---|---|---|---|---|---|
| **Libra-TTS** (0,3 Mrd. Parameter) | alle vier, insgesamt 16 Sprachen | PyTorch, ohne Zusatzpakete zur vorhandenen Laufzeit | 1 GB | Apache-2.0 | **gewählt** |
| ZONOS3-Mini | alle vier, 43 Sprachen, Klonen | Server nur für Linux/macOS, sonst über transformers | ~9 GB | Apache-2.0 / MIT | deutlich größer, keine arabischen, bengalischen und Urdu-Stimmen dabei |
| OmniVoice | über 600 Sprachen | ja | ~3 GB | CC-BY-NC (Gewichte) | nicht frei nutzbar |
| VoxCPM2, dots.tts | ohne Bengalisch und Urdu | teils | – | Apache-2.0 | scheidet aus |

Verständlichkeit, gemessen durch Rückerkennung auf dem Testsystem (je fünf Sätze, Zeichenfehler einschließlich der Fehler der
Erkennung; Libra-TTS mit den Stimmen Nina und Omar, Qwen3-TTS mit den geklonten Stimmen Lena und Emma):

| Sprache | Libra-TTS, Whisper large-v3-turbo | Libra-TTS, MMS-1B | Qwen3-TTS, Whisper |
|---|---|---|---|
| Deutsch | 0 % | – | 0–1,4 % |
| Englisch | 0,4 % | – | 0,4 % |
| Französisch | 0 % | – | 0,3–5,5 % |
| Spanisch | 0 % | – | 0 % |
| Portugiesisch | 0 % | – | 0,4–2,8 % |
| Russisch | 0 % | – | 0 % |
| Chinesisch | 3,6 % | – | 1,2–8,4 % |
| Hindi | 5,6 % | 1,4–2,8 % | – |
| Arabisch | 0 % | 2,1–5,3 % | – |
| Bengalisch | 30–33 % (siehe unten) | 2,8–5,2 % | – |
| Urdu | 1,4–5,2 % | 4,8–5,7 % | – |

Whisper large-v3-turbo beherrscht Bengalisch nur schlecht (es mischt sogar Devanagari in den Text), deshalb zählt dort die
Messung mit MMS. Für Französisch, Spanisch, Portugiesisch und Russisch ist Libra-TTS voreingestellt, weil es diese Sprachen
ohne den Akzent einer deutschen oder englischen Referenzaufnahme spricht; Qwen3-TTS bleibt wählbar. Ob eine Stimme angenehm
klingt, sagen diese Zahlen nicht.

## Verwendete Modelle

| Modell-ID in der App | Hugging-Face-Repository | Größe | Lizenz |
|---|---|---|---|
| qwen3-base-1.7b | Qwen/Qwen3-TTS-12Hz-1.7B-Base | 4,3 GB | Apache-2.0 |
| qwen3-custom-1.7b (optional) | Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice | 4,3 GB | Apache-2.0 |
| libra-tts | Ekam/Libra-TTS (fester Stand a29b9e6) | 1 GB | Apache-2.0 |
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

Libra-TTS bringt acht feste Stimmen mit (Nina, Sofia, Aliya, Maya, Omar, Jon, Bob, Sam). Jede spricht alle elf Sprachen;
eigene Stimmen lassen sich damit nicht klonen.

## Präzision und Optimierungen

* bf16 auf Ampere/Ada-GPUs (RTX 30xx/40xx), sonst fp16; CPU: fp32
* SDPA-Attention (kein flash-attn nötig), TF32 für Matrixoperationen
* CUDA-Graphen (faster-qwen3-tts) für Talker und Code-Predictor
* max_new_tokens pro Abschnitt proportional zur Textlänge begrenzt; Dauer-Plausibilitätsprüfung mit Neuversuch
