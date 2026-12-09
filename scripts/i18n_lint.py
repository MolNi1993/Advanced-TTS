"""Findet Texte, die vermutlich in der Oberfläche erscheinen, aber nicht mit tr() markiert sind.

Heuristik: Zeichenketten mit deutschen Wörtern/Umlauten außerhalb von tr()/N_()/Log-Aufrufen,
Docstrings und Ausnahmen für das Debug-Protokoll. Aufruf: python scripts/i18n_lint.py [Datei …]
"""
from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GERMAN = re.compile(r"[äöüÄÖÜß]|\b(der|die|das|und|nicht|wird|werden|Datei|Dateien|bitte|Bitte|keine|kein|ist|mit|für|oder|wählen|Fehler|Stimme|Sprache|Ordner|Einstellungen|Abbrechen|Fertig|Wartend|Laufzeit|Modell|installiert|Installieren|Löschen|Öffnen|Hinzufügen|Speichern|Ausgabe)\b")
SKIP_CALLS = {"tr", "N_", "tr_for", "debug", "info", "warning", "error", "exception", "critical", "log", "getLogger"}


class V(ast.NodeVisitor):
    def __init__(self, rel: str):
        self.rel = rel
        self.stack: list[ast.AST] = []
        self.hits: list[str] = []

    def generic_visit(self, node):
        self.stack.append(node)
        super().generic_visit(node)
        self.stack.pop()

    def _skipped(self) -> bool:
        for n in reversed(self.stack):
            if isinstance(n, ast.Call):
                f = n.func
                name = f.id if isinstance(f, ast.Name) else (f.attr if isinstance(f, ast.Attribute) else "")
                if name in SKIP_CALLS:
                    return True
        return False

    def visit_Constant(self, node):
        if isinstance(node.value, str) and GERMAN.search(node.value) and not self._skipped():
            parent = self.stack[-1] if self.stack else None
            if isinstance(parent, ast.Expr):  # Docstring / freistehender Text
                return
            self.hits.append(f"{self.rel}:{node.lineno}: {node.value[:90]!r}")

    def visit_JoinedStr(self, node):
        if not self._skipped():
            txt = "".join(v.value for v in node.values if isinstance(v, ast.Constant) and isinstance(v.value, str))
            if GERMAN.search(txt):
                self.hits.append(f"{self.rel}:{node.lineno}: f{txt[:90]!r}")
                return
        self.generic_visit(node)


def main() -> int:
    files = [Path(a) for a in sys.argv[1:]] or sorted((ROOT / "src").rglob("*.py"))
    total = 0
    for f in files:
        f = f.resolve()
        v = V(f.relative_to(ROOT).as_posix())
        v.visit(ast.parse(f.read_text(encoding="utf-8")))
        for h in v.hits:
            print(h)
        total += len(v.hits)
    print(f"{total} Verdachtsfälle")
    return 0


if __name__ == "__main__":
    sys.exit(main())
