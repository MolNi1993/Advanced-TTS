"""Build-Hilfsskript: installiert die TTS-Laufzeit über denselben Code wie die App."""
import logging
import sys

logging.basicConfig(level=logging.INFO, stream=sys.stdout)
from advtts.tts import runtime  # noqa: E402

print("Variante:", runtime.cuda_index_for_driver(), flush=True)
p = runtime.install_runtime(lambda line: None)
print("RUNTIME OK", p, flush=True)
