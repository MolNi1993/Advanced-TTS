"""Sprachen, die vorgelesen werden können – dieselben elf wie die der Oberfläche."""
from __future__ import annotations

from .i18n import N_, tr

# (Code, deutscher Name, Kürzel, Tesseract-Sprachdaten, Zeichen je Sekunde beim Vorlesen)
_TABLE = (
    ("de", N_("Deutsch"), "deu", 14.0),
    ("en", N_("Englisch"), "eng", 15.0),
    ("fr", N_("Französisch"), "fra", 15.0),
    ("es", N_("Spanisch"), "spa", 13.5),
    ("pt", N_("Portugiesisch"), "por", 13.5),
    ("ru", N_("Russisch"), "rus", 13.0),
    ("zh", N_("Chinesisch"), "chi_sim", 4.3),
    ("hi", N_("Hindi"), "hin", 11.7),
    ("ar", N_("Arabisch"), "ara", 9.8),
    ("bn", N_("Bengalisch"), "ben", 12.8),
    ("ur", N_("Urdu"), "urd", 12.4),
)

CODES: tuple[str, ...] = tuple(r[0] for r in _TABLE)
NAMES: dict[str, str] = {r[0]: r[1] for r in _TABLE}
TESSERACT: dict[str, str] = {r[0]: r[2] for r in _TABLE}
CHARS_PER_SECOND: dict[str, float] = {r[0]: r[3] for r in _TABLE}

# Weitere Muttersprachen eingebauter Sprecher
_OTHER = {"ja": N_("Japanisch"), "ko": N_("Koreanisch")}

# Hörprobe je Sprache
PREVIEW = {
    "de": "Hallo! So klinge ich, wenn ich Ihre Dokumente vorlese. Am 3. Oktober um 14:30 Uhr geht es los.",
    "en": "Hello! This is how I sound when I read your documents aloud. We start on October 3rd at 2:30 PM.",
    "fr": "Bonjour ! Voici ma voix lorsque je lis vos documents. Nous commençons le 3 octobre à 14h30.",
    "es": "¡Hola! Así sueno cuando leo sus documentos en voz alta. Empezamos el 3 de octubre a las 14:30.",
    "pt": "Olá! É assim que soo quando leio os seus documentos em voz alta. Começamos no dia 3 de outubro às 14h30.",
    "ru": "Здравствуйте! Так я звучу, когда читаю ваши документы вслух. Мы начинаем 3 октября в 14:30.",
    "zh": "您好！我朗读您的文档时就是这样的声音。我们10月3日14:30开始。",
    "hi": "नमस्ते! आपके दस्तावेज़ पढ़ते समय मेरी आवाज़ ऐसी सुनाई देती है। हम 3 अक्टूबर को 14:30 बजे शुरू करेंगे।",
    "ar": "مرحبا! هكذا يبدو صوتي عندما أقرأ مستنداتكم بصوت عال. نبدأ في 3 أكتوبر الساعة 14:30.",
    "bn": "নমস্কার! আপনার নথি পড়ে শোনানোর সময় আমার কণ্ঠ এমন শোনায়। আমরা ৩ অক্টোবর ১৪:৩০ মিনিটে শুরু করব।",
    "ur": "السلام علیکم! آپ کی دستاویزات پڑھتے وقت میری آواز ایسی ہوتی ہے۔ ہم 3 اکتوبر کو 14:30 بجے شروع کریں گے۔",
}


def name(code: str) -> str:
    """Name der Sprache in der Sprache der Oberfläche."""
    n = NAMES.get(code) or _OTHER.get(code)
    return tr(n) if n else code


def sorted_codes() -> list[str]:
    """Für Auswahllisten: Sprache der Oberfläche zuerst, danach nach angezeigtem Namen."""
    from . import i18n

    ui = i18n.language()
    return sorted(CODES, key=lambda c: (c != ui, name(c).casefold()))


def label(codes: str) -> str:
    """Beschriftung für „de“ oder „de/hi“ (Warteschlange)."""
    parts = [c for c in codes.split("/") if c]
    if len(parts) == 1:
        return name(parts[0])
    return " + ".join(p.upper() for p in parts)
