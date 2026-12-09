"""DOCX-Import: Überschriften, Absätze, Listen und Tabellen in Lesereihenfolge."""
from __future__ import annotations

import logging
import re
import zipfile
from pathlib import Path

from ..i18n import tr
from .model import ExtractedDocument, ExtractionError

log = logging.getLogger(__name__)

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
MC = "{http://schemas.openxmlformats.org/markup-compatibility/2006}"

_HEADING_STYLE_RE = re.compile(r"^(heading|überschrift|ueberschrift|titre|título|titolo|kop)\s*(\d)?$", re.I)
_TITLE_STYLE_RE = re.compile(r"^(title|titel|subtitle|untertitel)$", re.I)


def _style_map(docx_zip: zipfile.ZipFile) -> dict[str, tuple[str, int | None]]:
    """styleId -> (Name, Gliederungsebene)."""
    from lxml import etree

    result: dict[str, tuple[str, int | None]] = {}
    try:
        root = etree.fromstring(docx_zip.read("word/styles.xml"))
    except KeyError:
        return result
    for st in root.iter(W + "style"):
        sid = st.get(W + "styleId") or ""
        name_el = st.find(W + "name")
        name = name_el.get(W + "val") if name_el is not None else sid
        lvl = None
        ol = st.find(f"{W}pPr/{W}outlineLvl")
        if ol is not None:
            try:
                lvl = int(ol.get(W + "val"))
            except (TypeError, ValueError):
                lvl = None
        result[sid] = (name or sid, lvl)
    return result


def _run_text(el) -> str:
    """Sammelt sichtbaren Text eines Elements (ohne mc:Fallback-Duplikate)."""
    parts: list[str] = []

    def walk(node):
        tag = node.tag
        if not isinstance(tag, str):
            return
        if tag == MC + "Fallback":
            return
        if tag in (W + "del", W + "moveFrom"):
            return  # gelöschter Text (Änderungsverfolgung)
        if tag == W + "t":
            parts.append(node.text or "")
            return
        if tag == W + "tab":
            parts.append(" ")
            return
        if tag in (W + "br", W + "cr"):
            parts.append("\n")
            return
        if tag == W + "noBreakHyphen":
            parts.append("-")
            return
        if tag == W + "sym":
            return
        if tag == W + "txbxContent":
            # Textfeld: eigener Absatz
            inner = []
            for p in node.iter(W + "p"):
                t = _run_text_flat(p)
                if t.strip():
                    inner.append(t)
            if inner:
                parts.append("\n" + "\n".join(inner) + "\n")
            return
        for ch in node:
            walk(ch)

    walk(el)
    return "".join(parts)


def _run_text_flat(p) -> str:
    out = []
    for node in p.iter(W + "t", W + "tab", W + "br"):
        if node.tag == W + "t":
            out.append(node.text or "")
        elif node.tag == W + "tab":
            out.append(" ")
        else:
            out.append("\n")
    return "".join(out)


def _paragraph_info(p, styles) -> tuple[str, int, bool]:
    """(Art, Ebene, ist_Listenpunkt)."""
    ppr = p.find(W + "pPr")
    style_id = None
    outline = None
    is_list = False
    if ppr is not None:
        ps = ppr.find(W + "pStyle")
        if ps is not None:
            style_id = ps.get(W + "val")
        ol = ppr.find(W + "outlineLvl")
        if ol is not None:
            try:
                outline = int(ol.get(W + "val"))
            except (TypeError, ValueError):
                pass
        if ppr.find(W + "numPr") is not None:
            is_list = True
    name, style_lvl = styles.get(style_id or "", (style_id or "", None))
    if outline is None:
        outline = style_lvl
    m = _HEADING_STYLE_RE.match((name or "").strip())
    if m:
        lvl = int(m.group(2)) if m.group(2) else 1
        return "heading", lvl, False
    if _TITLE_STYLE_RE.match((name or "").strip()):
        return "heading", 1, False
    if outline is not None and 0 <= outline <= 8:
        return "heading", outline + 1, False
    if "list" in (name or "").lower() or "aufzählung" in (name or "").lower():
        is_list = True
    return "paragraph", 0, is_list


def _table_text(tbl, styles) -> list[str]:
    rows_out: list[str] = []
    for tr in tbl.findall(W + "tr"):
        cells = []
        for tc in tr.findall(W + "tc"):
            cell_parts = []
            for child in tc:
                if child.tag == W + "p":
                    t = _run_text(child).strip()
                    if t:
                        cell_parts.append(t)
                elif child.tag == W + "tbl":
                    cell_parts.extend(_table_text(child, styles))
            cell = " ".join(" ".join(cell_parts).split())
            if cell:
                cells.append(cell)
        if cells:
            row = "; ".join(cells)
            if not row.endswith((".", "!", "?", ":")):
                row += "."
            rows_out.append(row)
    return rows_out


def extract_docx(path: Path) -> ExtractedDocument:
    from lxml import etree

    try:
        zf = zipfile.ZipFile(path)
    except zipfile.BadZipFile as e:
        raise ExtractionError(
            tr("„{name}“ ist keine gültige DOCX-Datei (beschädigt oder verschlüsselt).", name=path.name), repr(e)
        ) from e
    except OSError as e:
        raise ExtractionError(tr("„{name}“ konnte nicht geöffnet werden.", name=path.name), repr(e)) from e
    with zf:
        try:
            xml = zf.read("word/document.xml")
        except KeyError as e:
            raise ExtractionError(
                tr("„{name}“ enthält kein Word-Dokument (word/document.xml fehlt).", name=path.name)
            ) from e
        styles = _style_map(zf)
    try:
        root = etree.fromstring(xml, parser=etree.XMLParser(huge_tree=True, recover=True))
    except etree.XMLSyntaxError as e:
        raise ExtractionError(tr("„{name}“ ist beschädigt (XML-Fehler).", name=path.name), repr(e)) from e

    body = root.find(W + "body")
    doc = ExtractedDocument(path, "docx")
    if body is None:
        return doc

    list_buf: list[str] = []

    def flush_list():
        if list_buf:
            items = []
            for it in list_buf:
                it = it.strip()
                if it and not it.endswith((".", "!", "?", ":", ";")):
                    it += "."
                items.append(it)
            doc.add_paragraph("\n".join(items))
            list_buf.clear()

    def handle(el):
        tag = el.tag
        if tag == W + "p":
            text = _run_text(el)
            kind, lvl, is_list = _paragraph_info(el, styles)
            if not text.strip():
                flush_list()
                return
            if kind == "heading":
                flush_list()
                doc.add_heading(text, lvl)
            elif is_list:
                list_buf.append(" ".join(text.split()))
            else:
                flush_list()
                doc.add_paragraph(text)
        elif tag == W + "tbl":
            flush_list()
            rows = _table_text(el, styles)
            if rows:
                doc.add_paragraph("\n".join(rows))
        elif tag in (W + "sdt",):
            content = el.find(W + "sdtContent")
            if content is not None:
                for ch in content:
                    handle(ch)
        elif tag in (W + "customXml", W + "smartTag"):
            for ch in el:
                handle(ch)

    for el in body:
        handle(el)
    flush_list()
    doc.steps.append(f"DOCX analysiert: {len(doc.blocks)} Blöcke")
    return doc
