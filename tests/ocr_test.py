"""Texterkennung in allen elf Sprachen: erzeugt je Sprache ein gescanntes PDF (nur Bild, 11 und 16 Punkt) und liest es über die App.

Aufruf: python tests/ocr_test.py [Pfad zu tesseract.exe]
Die Sprache wird nicht vorgegeben; geprüft werden die erkannte Sprache und die Übereinstimmung der Zeichen.
"""
import difflib
import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen" if sys.platform != "win32" else "windows")
os.environ["ADVTTS_HOME"] = tempfile.mkdtemp(prefix="advtts-ocr-")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import pymupdf  # noqa: E402
from PySide6.QtCore import QBuffer, QRectF, Qt  # noqa: E402
from PySide6.QtGui import QColor, QFont, QGuiApplication, QImage, QPainter  # noqa: E402

from advtts import langs  # noqa: E402
from advtts.settings import Settings  # noqa: E402
from advtts.text.extract import extract_document  # noqa: E402
from advtts.text.langdetect import detect_with_confidence  # noqa: E402
from advtts.text.ocr import available_languages, find_tesseract  # noqa: E402

TEXTS = {
    "de": "Der alte Leuchtturm stand seit vielen Jahren verlassen auf der Klippe. Am Morgen lag dichter Nebel über dem Hafen, und niemand war zu sehen. Sie öffnete vorsichtig die Tür und hörte eine leise Stimme. Die Bibliothek bleibt in den Ferien geschlossen, aber der Lesesaal ist geöffnet. Ohne Vertrauen kann keine gute Zusammenarbeit entstehen.",
    "en": "The old lighthouse had stood empty on the cliff for many years. In the morning thick fog lay over the harbour and nobody was to be seen. She carefully opened the door and heard a quiet voice. The library stays closed during the holidays, but the reading room is open. Without trust there can be no good cooperation.",
    "fr": "Le vieux phare était abandonné sur la falaise depuis de nombreuses années. Le matin, un épais brouillard couvrait le port et l'on ne voyait personne. Elle ouvrit prudemment la porte et entendit une voix douce. La bibliothèque reste fermée pendant les vacances, mais la salle de lecture est ouverte. Sans confiance, aucune bonne collaboration n'est possible.",
    "es": "El viejo faro llevaba muchos años abandonado en el acantilado. Por la mañana una niebla espesa cubría el puerto y no se veía a nadie. Ella abrió la puerta con cuidado y oyó una voz suave. La biblioteca permanece cerrada durante las vacaciones, pero la sala de lectura está abierta. Sin confianza no puede haber una buena colaboración.",
    "pt": "O velho farol estava abandonado na falésia há muitos anos. De manhã, um nevoeiro espesso cobria o porto e não se via ninguém. Ela abriu a porta com cuidado e ouviu uma voz baixa. A biblioteca fica fechada durante as férias, mas a sala de leitura está aberta. Sem confiança não pode haver uma boa colaboração.",
    "ru": "Старый маяк уже много лет стоял заброшенным на скале. Утром над гаванью лежал густой туман, и никого не было видно. Она осторожно открыла дверь и услышала тихий голос. Библиотека закрыта во время каникул, но читальный зал открыт. Без доверия не может быть хорошего сотрудничества.",
    "zh": "那座老灯塔已经在悬崖上荒废了很多年。早晨，港口上笼罩着浓雾，一个人也看不见。她小心地打开门，听到了一个轻轻的声音。图书馆在假期里关闭，但是阅览室仍然开放。没有信任，就不可能有良好的合作。",
    "hi": "पुराना प्रकाशस्तंभ कई वर्षों से चट्टान पर वीरान खड़ा था। सुबह बंदरगाह पर घना कोहरा छाया हुआ था और कोई दिखाई नहीं दे रहा था। उसने सावधानी से दरवाज़ा खोला और एक धीमी आवाज़ सुनी। छुट्टियों में पुस्तकालय बंद रहता है, लेकिन वाचनालय खुला है। विश्वास के बिना अच्छा सहयोग संभव नहीं है।",
    "ar": "كانت المنارة القديمة مهجورة على الجرف منذ سنوات طويلة. في الصباح غطى ضباب كثيف الميناء ولم يكن هناك أحد. فتحت الباب بحذر وسمعت صوتا هادئا. تبقى المكتبة مغلقة خلال العطلة، لكن قاعة القراءة مفتوحة. من دون الثقة لا يمكن أن ينشأ تعاون جيد.",
    "bn": "পুরোনো বাতিঘরটি বহু বছর ধরে পাহাড়ের ধারে পরিত্যক্ত ছিল। সকালে বন্দরের উপর ঘন কুয়াশা ছিল এবং কাউকে দেখা যাচ্ছিল না। সে সাবধানে দরজা খুলল এবং একটি মৃদু কণ্ঠস্বর শুনতে পেল। ছুটির সময় গ্রন্থাগার বন্ধ থাকে, কিন্তু পাঠকক্ষ খোলা আছে। বিশ্বাস ছাড়া ভালো সহযোগিতা সম্ভব নয়।",
    "ur": "پرانا مینار کئی برسوں سے چٹان پر ویران کھڑا تھا۔ صبح بندرگاہ پر گھنی دھند چھائی ہوئی تھی اور کوئی نظر نہیں آ رہا تھا۔ اس نے احتیاط سے دروازہ کھولا اور ایک دھیمی آواز سنی۔ چھٹیوں میں کتب خانہ بند رہتا ہے لیکن مطالعے کا کمرہ کھلا ہے۔ اعتماد کے بغیر اچھا تعاون ممکن نہیں ہے۔",
}
FONTS = {"zh": "Microsoft YaHei", "hi": "Nirmala UI", "bn": "Nirmala UI"} if sys.platform == "win32" else {"zh": "Noto Sans CJK SC"}

app = QGuiApplication([])
exe = sys.argv[1] if len(sys.argv) > 1 else ""
installed = available_languages(str(find_tesseract(exe)))
settings = Settings()
settings.tesseract_path = exe
bad = 0
for lang, text in TEXTS.items():
    if langs.TESSERACT[lang] not in installed:
        print(f"{lang}  übersprungen (Sprachdaten {langs.TESSERACT[lang]} fehlen)")
        continue
    for pt in (11, 16):
        img = QImage(1654, 1100, QImage.Format_Grayscale8)
        img.fill(255)
        p = QPainter(img)
        f = QFont(FONTS.get(lang, "Segoe UI" if sys.platform == "win32" else "Noto Sans"))
        f.setPixelSize(round(pt * 200 / 72))
        p.setFont(f)
        p.setPen(QColor("black"))
        p.drawText(QRectF(100, 100, 1450, 900), Qt.TextWordWrap | (Qt.AlignRight if lang in ("ar", "ur") else Qt.AlignLeft), text)
        p.end()
        buf = QBuffer()
        buf.open(QBuffer.ReadWrite)
        img.save(buf, "PNG")
        pdf = Path(os.environ["ADVTTS_HOME"]) / f"scan_{lang}_{pt}.pdf"
        doc = pymupdf.open()
        doc.new_page(width=595, height=396).insert_image(pymupdf.Rect(0, 0, 595, 396), stream=bytes(buf.data()))
        doc.save(pdf)
        got = extract_document(pdf, settings).to_text()
        ratio = difflib.SequenceMatcher(None, "".join(text.split()), "".join(got.split()), autojunk=False).ratio()
        found = detect_with_confidence(got)[0] if got.strip() else "-"
        good = found == lang and ratio >= 0.93
        bad += not good
        print(f"{'ok ' if good else 'FEHLER'} {lang} {pt} pt  erkannt als {found}, Übereinstimmung {ratio:.3f}")
        if not good:
            print("   ", got[:200])
print("alles in Ordnung" if not bad else f"{bad} Seiten mit Fehlern")
sys.exit(bool(bad))
