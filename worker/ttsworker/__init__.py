"""TTS-Worker-Prozess für ADV TTS (W01 V2).

Läuft in der separaten Python-Laufzeit (PyTorch/CUDA) und kommuniziert mit der
GUI über JSON-Zeilen auf stdin/stdout. Dadurch blockieren sich GUI und
Inferenz nie gegenseitig, und ein Absturz/OOM im Worker reißt die GUI nicht mit.
"""

PROTOCOL_VERSION = 1
