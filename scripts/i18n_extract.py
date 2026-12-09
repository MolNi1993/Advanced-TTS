"""Sammelt alle mit tr()/N_()/tr_for() markierten Oberflächentexte in src/advtts/i18n/catalog.json.

Aufruf: python scripts/i18n_extract.py
"""
from __future__ import annotations

import ast
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
OUT = SRC / "advtts" / "i18n" / "catalog.json"
FUNCS = {"tr": 0, "N_": 0, "tr_for": 1}


def _name(func: ast.expr) -> str | None:
    if isinstance(func, ast.Name):
        return func.id
    if isinstance(func, ast.Attribute):
        return func.attr
    return None


def collect() -> tuple[dict[str, list[str]], list[str]]:
    found: dict[str, list[str]] = {}
    problems: list[str] = []
    files = sorted((SRC / "advtts").rglob("*.py")) + [SRC / "main.py"]
    for f in files:
        rel = f.relative_to(ROOT).as_posix()
        tree = ast.parse(f.read_text(encoding="utf-8"), filename=rel)
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            name = _name(node.func)
            if name not in FUNCS:
                continue
            idx = FUNCS[name]
            if len(node.args) <= idx:
                continue
            arg = node.args[idx]
            if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                found.setdefault(arg.value, []).append(f"{rel}:{node.lineno}")
            elif name != "tr" or not isinstance(arg, (ast.Name, ast.Attribute, ast.Subscript, ast.Call, ast.IfExp)):
                problems.append(f"{rel}:{node.lineno}: {name}() ohne festen Text ({ast.dump(arg)[:60]})")
            if isinstance(arg, ast.JoinedStr):
                problems.append(f"{rel}:{node.lineno}: f-String in {name}() – Platzhalter verwenden")
    # Qt-Standardtexte (Tabelle QT_STRINGS) sind über N_() bereits enthalten
    return found, problems


def main() -> int:
    found, problems = collect()
    for p in problems:
        print("WARNUNG", p)
    data = {
        "@about": "Quelltexte (Deutsch) der Oberfläche mit Fundstellen. Erzeugt von scripts/i18n_extract.py.",
        "strings": [{"de": k, "where": v[:5]} for k, v in found.items()],
    }
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(found)} Texte → {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
