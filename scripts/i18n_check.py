"""Prüft die Übersetzungsdateien gegen den Textkatalog.

* jeder Katalogtext ist in jeder Sprache übersetzt (nicht leer)
* gleiche Platzhalter ({name}), gleiche Anzahl Zeilenumbrüche, Tastenkürzel-& erhalten
Aufruf: python scripts/i18n_check.py [--strict]   (Rückgabewert 1 bei Fehlern)
"""
from __future__ import annotations

import json
import re
import string
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
I18N = ROOT / "src" / "advtts" / "i18n"
sys.path.insert(0, str(ROOT / "src"))
from advtts.i18n import CODES, DEFAULT  # noqa: E402

FMT = string.Formatter()


def placeholders(s: str) -> set[str]:
    out = set()
    try:
        for _lit, field, _spec, _conv in FMT.parse(s):
            if field is not None:
                out.add(field)
    except ValueError:
        out.add("<ungültig>")
    return out


def has_accel(s: str) -> bool:
    return bool(re.search(r"&[^&\s]", s.replace("&&", "")))


def main() -> int:
    strict = "--strict" in sys.argv
    cat = json.loads((I18N / "catalog.json").read_text(encoding="utf-8"))
    keys = [e["de"] for e in cat["strings"]]
    errors = 0
    for code in CODES:
        if code == DEFAULT:
            continue
        f = I18N / f"{code}.json"
        if not f.exists():
            print(f"[{code}] Datei fehlt")
            errors += 1
            continue
        tr = json.loads(f.read_text(encoding="utf-8"))
        missing = [k for k in keys if not isinstance(tr.get(k), str) or not tr.get(k).strip()]
        bad = []
        for k in keys:
            v = tr.get(k)
            if not isinstance(v, str) or not v.strip():
                continue
            if placeholders(k) != placeholders(v):
                bad.append(f"Platzhalter {sorted(placeholders(k))} ≠ {sorted(placeholders(v))}: {k[:50]!r}")
            if has_accel(k) and not has_accel(v):
                bad.append(f"Tastenkürzel & fehlt: {k[:50]!r}")
            if k.count("\n") != v.count("\n") and strict:
                bad.append(f"Zeilenzahl {k.count(chr(10))}≠{v.count(chr(10))}: {k[:50]!r}")
        extra = [k for k in tr if not k.startswith("@") and k not in set(keys)]
        print(f"[{code}] {len(keys) - len(missing)}/{len(keys)} übersetzt, {len(bad)} Fehler, {len(extra)} veraltet")
        for m in missing[:10]:
            print("   fehlt:", repr(m[:70]))
        for b in bad[:20]:
            print("   ", b)
        errors += len(missing) + len(bad)
    print("OK" if not errors else f"{errors} Probleme")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
