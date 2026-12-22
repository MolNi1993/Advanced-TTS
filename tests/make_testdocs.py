"""Erzeugt die Testdokumente für die Funktionstests (tests/data).

Benötigt: python-docx, pymupdf, pillow; für .doc zusätzlich LibreOffice.
"""
from __future__ import annotations

import random
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "data"
OUT.mkdir(parents=True, exist_ok=True)

DE_SHORT = (
    "Willkommen bei Advanced TTS. Dieses kurze Dokument prüft die deutsche Aussprache. "
    "Am 3.10.2026 um 14:30 Uhr kostet ein Ticket 12,50 €, also etwa 87,5 % weniger als im Jahr 1999. "
    "Die ADV-Software ist z. B. ein Vorleseprogramm für Windows."
)

DE_LONG_PARAS = [
    "Luxemburg ist eines der kleinsten Länder Europas und zugleich eines der vielfältigsten. Auf einer Fläche von rund 2.586 Quadratkilometern leben Menschen aus mehr als 170 Nationen zusammen. Drei Sprachen prägen den Alltag: Luxemburgisch, Französisch und Deutsch.",
    "Die Geschichte des Landes reicht weit zurück. Im Jahr 963 erwarb Graf Siegfried einen Felsen über dem Tal der Alzette und ließ dort eine kleine Burg errichten. Aus dieser Befestigung entwickelte sich im Laufe der Jahrhunderte eine der stärksten Festungen Europas, die man auch das Gibraltar des Nordens nannte.",
    "Im 19. Jahrhundert veränderte sich die Lage grundlegend. Nach dem Londoner Vertrag von 1867 wurde die Festung geschleift, und Luxemburg erklärte sich für dauerhaft neutral. Die Entdeckung von Eisenerz im Süden des Landes führte wenig später zu einem raschen industriellen Aufschwung.",
    "Die Stahlindustrie prägte über Jahrzehnte das Leben vieler Familien. Arbeiterinnen und Arbeiter kamen aus Italien, Portugal und anderen Ländern, um in den Hütten von Esch-sur-Alzette und Differdingen zu arbeiten. Mit ihnen kamen neue Traditionen, neue Speisen und neue Geschichten.",
    "Nach dem Zweiten Weltkrieg gehörte Luxemburg zu den Gründungsmitgliedern zahlreicher internationaler Organisationen. Heute sind wichtige europäische Institutionen in der Hauptstadt angesiedelt, darunter der Gerichtshof der Europäischen Union und die Europäische Investitionsbank.",
    "Auch die Wirtschaft hat sich gewandelt. Wo früher Hochöfen standen, entstehen heute Wohnviertel, Forschungszentren und Universitätsgebäude. Der Finanzplatz zählt zu den bedeutendsten der Welt, doch zunehmend gewinnen auch Logistik, Raumfahrt und Informationstechnologie an Bedeutung.",
    "Für Besucherinnen und Besucher bietet das Land eine erstaunliche Vielfalt. Im Norden laden die Hügel der Ardennen zu langen Wanderungen ein, im Osten wachsen an den Hängen der Mosel Weinreben, und im Müllerthal führen schmale Pfade durch Felsen und Schluchten.",
    "Die Bildung spielt eine zentrale Rolle. Schülerinnen und Schüler lernen schon früh mehrere Sprachen, was den Wechsel zwischen Kulturen erleichtert. Gleichzeitig stellt diese Mehrsprachigkeit das Schulsystem vor besondere Herausforderungen, über die regelmäßig diskutiert wird.",
    "Ein typischer Tag in der Hauptstadt beginnt oft mit einem Kaffee in einem der kleinen Cafés der Altstadt. Um 8:15 Uhr füllen sich die Straßenbahnen, und auf den Plätzen hört man ein Gemisch aus Sprachen. Seit dem 29. Februar 2020 ist der öffentliche Nahverkehr im ganzen Land kostenlos.",
    "Wer genauer hinsieht, entdeckt überall Spuren der Vergangenheit: Kasematten im Felsen, alte Stadttore, Denkmäler und Inschriften. Sie erinnern daran, dass ein kleines Land oft eine große Geschichte hat, und dass Offenheit und Zusammenarbeit seit jeher zu seinen Stärken zählen.",
]

EN_TEXT = [
    "This document checks the English pronunciation. It was written on October 3, 2026, and the ticket costs $42.50, which is about 12% less than last year.",
    "Dr. Smith arrived at 9:05 am. The meeting covered three topics: the budget, the new office in London, and the schedule for the 2nd quarter.",
    "In the 1990s, very few people imagined that computers could read texts aloud in such a natural voice. Today, this is possible on an ordinary desktop PC.",
]

MIXED = (
    "Dies ist ein deutscher Absatz über das Wetter. Heute scheint die Sonne, und es ist angenehm warm.\n\n"
    "This paragraph is written in English. It should be read with an English voice and English pronunciation.\n\n"
    "Und hier geht es wieder auf Deutsch weiter, damit der Wechsel zwischen den Sprachen geprüft wird."
)


def write_txt():
    (OUT / "de_kurz.txt").write_text(DE_SHORT + "\n", encoding="utf-8")
    long_text = "# Luxemburg – ein kleines Land mit großer Geschichte\n\n" + "\n\n".join(DE_LONG_PARAS * 5)
    (OUT / "de_lang_cp1252.txt").write_bytes(long_text.encode("cp1252"))
    (OUT / "en_utf16.txt").write_text("\n\n".join(EN_TEXT), encoding="utf-16")
    (OUT / "de_utf8bom.txt").write_text(DE_SHORT, encoding="utf-8-sig")
    (OUT / "gemischt_de_en.txt").write_text(MIXED, encoding="utf-8")
    (OUT / "leer.txt").write_bytes(b"")


def write_docx():
    import docx

    d = docx.Document()
    d.add_heading("Testdokument DOCX", level=1)
    d.add_paragraph("Dieses Dokument enthält mehrere Absätze, Überschriften, eine Liste und eine Tabelle.")
    d.add_heading("Erster Abschnitt", level=2)
    d.add_paragraph(DE_LONG_PARAS[0])
    d.add_paragraph(DE_LONG_PARAS[1])
    d.add_paragraph("Einkaufsliste", style=None)
    for item in ("Brot", "Milch", "Äpfel aus Luxemburg"):
        d.add_paragraph(item, style="List Bullet")
    d.add_heading("Tabelle", level=2)
    t = d.add_table(rows=3, cols=3)
    for r, row in enumerate([("Name", "Ort", "Jahr"), ("Anna", "Esch", "1999"), ("Paul", "Diekirch", "2024")]):
        for c, val in enumerate(row):
            t.cell(r, c).text = val
    d.add_heading("Zweiter Abschnitt", level=2)
    d.add_paragraph(DE_LONG_PARAS[2])
    d.save(OUT / "test_dokument.docx")
    # Altes Word-Format über LibreOffice
    soffice = shutil.which("soffice") or shutil.which("soffice.exe")
    if soffice:
        tmp = OUT / "_lo"
        tmp.mkdir(exist_ok=True)
        subprocess.run([soffice, "--headless", "--convert-to", "doc", "--outdir", str(tmp), str(OUT / "test_dokument.docx")], capture_output=True, timeout=180)
        if (tmp / "test_dokument.doc").exists():
            shutil.move(tmp / "test_dokument.doc", OUT / "alte_word_datei.doc")
        shutil.rmtree(tmp, ignore_errors=True)
    # Kaputte „DOCX“
    (OUT / "kaputt.docx").write_bytes(b"Das ist keine echte DOCX-Datei.")


def _font():
    for p in ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "C:/Windows/Fonts/arial.ttf"):
        if Path(p).exists():
            return p
    return None


def write_pdfs():
    import pymupdf

    font = _font()
    doc = pymupdf.open()
    paras = DE_LONG_PARAS[:]
    page_no = 0
    i = 0
    while i < len(paras):
        page = doc.new_page(width=595, height=842)
        page_no += 1
        if font:
            page.insert_font(fontname="dv", fontfile=font)
        fn = "dv" if font else "helv"
        page.insert_text((50, 40), "Testbericht Advanced TTS – vertraulich", fontsize=8, fontname=fn)
        page.insert_text((280, 815), f"Seite {page_no}", fontsize=8, fontname=fn)
        y = 70
        if page_no == 1:
            page.insert_textbox(pymupdf.Rect(50, y, 545, y + 40), "Mehrseitiges PDF mit eingebettetem Text", fontsize=20, fontname=fn)
            y += 50
        for _ in range(3):
            if i >= len(paras):
                break
            if i % 3 == 0:
                page.insert_textbox(pymupdf.Rect(50, y, 545, y + 24), f"Kapitel {i // 3 + 1}", fontsize=15, fontname=fn)
                y += 30
            r = pymupdf.Rect(50, y, 545, y + 200)
            rc = page.insert_textbox(r, paras[i], fontsize=11, fontname=fn, align=0)
            used = 200 + rc if rc < 0 else 200 - rc
            y += min(200, max(60, used)) + 12
            i += 1
    # zweispaltige Seite
    page = doc.new_page(width=595, height=842)
    page_no += 1
    if font:
        page.insert_font(fontname="dv", fontfile=font)
    fn = "dv" if font else "helv"
    page.insert_text((50, 40), "Testbericht Advanced TTS – vertraulich", fontsize=8, fontname=fn)
    page.insert_text((280, 815), f"Seite {page_no}", fontsize=8, fontname=fn)
    page.insert_textbox(pymupdf.Rect(50, 60, 545, 90), "Zweispaltiges Layout", fontsize=15, fontname=fn)
    page.insert_textbox(pymupdf.Rect(50, 100, 290, 780), "LINKE SPALTE. " + DE_LONG_PARAS[3] + " " + DE_LONG_PARAS[4], fontsize=10, fontname=fn)
    page.insert_textbox(pymupdf.Rect(305, 100, 545, 780), "RECHTE SPALTE. " + DE_LONG_PARAS[5] + " " + DE_LONG_PARAS[6], fontsize=10, fontname=fn)
    doc.save(OUT / "mehrseitig.pdf")
    doc.close()

    # Einfache englische PDF
    d2 = pymupdf.open()
    p = d2.new_page()
    p.insert_textbox(pymupdf.Rect(50, 50, 545, 800), "\n\n".join(EN_TEXT), fontsize=11)
    d2.save(OUT / "english.pdf")
    d2.close()

    # Gescanntes PDF: Text als Bild
    from PIL import Image, ImageDraw, ImageFilter, ImageFont

    W, H = 1654, 2339  # A4 @ 200 dpi
    img = Image.new("L", (W, H), 255)
    dr = ImageDraw.Draw(img)
    f_big = ImageFont.truetype(font, 46) if font else ImageFont.load_default()
    f = ImageFont.truetype(font, 34) if font else ImageFont.load_default()
    dr.text((140, 150), "Gescanntes Dokument", font=f_big, fill=0)
    y = 260
    import textwrap

    for para in DE_LONG_PARAS[6:9]:
        for line in textwrap.wrap(para, 70):
            dr.text((140, y), line, font=f, fill=20)
            y += 50
        y += 40
    img = img.rotate(0.6, fillcolor=255, resample=Image.BICUBIC)
    rnd = random.Random(1)
    px = img.load()
    for _ in range(25000):
        x, yy = rnd.randrange(W), rnd.randrange(H)
        px[x, yy] = rnd.choice((150, 200, 230))
    img = img.filter(ImageFilter.GaussianBlur(0.6))
    tmp_png = OUT / "_scan.png"
    img.save(tmp_png)
    d3 = pymupdf.open()
    pg = d3.new_page(width=595, height=842)
    pg.insert_image(pg.rect, filename=str(tmp_png))
    d3.save(OUT / "gescannt_ocr.pdf")
    d3.close()
    tmp_png.unlink()

    # Verschlüsseltes PDF
    d4 = pymupdf.open()
    p4 = d4.new_page()
    p4.insert_text((72, 72), "Geheimer Inhalt")
    d4.save(OUT / "verschluesselt.pdf", encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="geheim", owner_pw="geheim2")
    d4.close()
    # Beschädigtes PDF
    (OUT / "beschaedigt.pdf").write_bytes(b"%PDF-1.7\n1 0 obj << /Type /Catalog >>\ngarbage garbage\n")


def copy_sdocx():
    src = Path(sys.argv[2]) if len(sys.argv) > 2 else None
    if src and src.exists():
        for f in src.glob("*.sdocx"):
            shutil.copy2(f, OUT / f.name)


if __name__ == "__main__":
    write_txt()
    write_docx()
    write_pdfs()
    copy_sdocx()
    for f in sorted(OUT.iterdir()):
        print(f"{f.name:40s} {f.stat().st_size:>10,d}")
