"""Bricht den Release ab, wenn Dateien im Programmordner persönliche Pfade des Build-Rechners enthalten.

Aufruf: python packaging/ci/check_paths.py <programmordner> [weitere Pfade des Build-Rechners …]
"""
import re
import sys
import zlib
from pathlib import Path

root = Path(sys.argv[1])
home = Path.home()
# C:\Users\<name> in den üblichen Schreibweisen, als UTF-8 und UTF-16
places = [p for p in (str(home), *sys.argv[2:]) if p != "/root"]  # „/root“ steht in vielen fertigen Linux-Paketen
variants = {v for p in places for v in (p, p.replace("\\", "/"), p.replace("\\", "\\\\"))}
if not variants:
    sys.exit("Pfadprüfung: kein Pfad angegeben")
pattern = re.compile(b"|".join(re.escape(v.encode(e)) for v in variants for e in ("utf-8", "utf-16-le")), re.IGNORECASE)
bad = 0
for f in root.rglob("*"):
    if f.is_symlink() or not f.is_file():
        continue
    data = f.read_bytes()
    found = pattern.search(data) is not None
    if (f.suffix == ".exe" or f.parent == root) and b"PYZ" in data[-200_000:]:  # Python-Archiv in der EXE: gepackte Teile prüfen
        pos = data.find(b"\x78\xda")
        while pos >= 0 and not found:
            try:
                found = pattern.search(zlib.decompressobj().decompress(data[pos:pos + 4_000_000])) is not None
            except zlib.error:
                pass
            pos = data.find(b"\x78\xda", pos + 2)
    if found:
        bad += 1
        print("FEHLER: persönlicher Pfad in", f.relative_to(root))
print("Pfadprüfung:", f"{bad} Datei(en) mit persönlichen Pfaden" if bad else "keine persönlichen Pfade im Programmordner")
sys.exit(bool(bad))
