"""Lädt Samsung-Notes-Beispieldateien (.sdocx) für die Tests herunter.

Die Dateien stammen aus dem öffentlichen Projekt twangodev/sdocx (GPL-3.0) und liegen deshalb
nicht in diesem Repository. Aufruf: python tests/fetch_sdocx_samples.py [Zielordner]
(Standard: tests/sdocx). Danach: python tests/make_testdocs.py <testdaten> tests/sdocx
"""
from __future__ import annotations

import sys
import urllib.request
from pathlib import Path

COMMIT = "558df60927557698e514f574a87b2c5845a2dc15"
BASE = f"https://raw.githubusercontent.com/twangodev/sdocx/{COMMIT}/"
FILES = {
    "tabelle.sdocx": "crates/sdocx/tests/fixtures/native_body_table.sdocx",
    "zellen.sdocx": "crates/sdocx/tests/fixtures/native_cell_consecutive.sdocx",
    "handschrift-marker.sdocx": "crates/sdocx-cli/tests/fixtures/marker2-scale.sdocx",
    "handschrift-fueller.sdocx": "crates/sdocx/tests/fixtures/native/itest_pens/fountain-v14.sdocx",
}


def main() -> int:
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "sdocx"
    out.mkdir(parents=True, exist_ok=True)
    for name, path in FILES.items():
        dst = out / name
        with urllib.request.urlopen(BASE + path, timeout=60) as r:
            dst.write_bytes(r.read())
        print(f"{name:28s} {dst.stat().st_size:>9,d} Bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
