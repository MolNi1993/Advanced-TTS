"""Prüft die elf Vorlesesprachen: Erkennung, Satztrennung, Zahlen, Stimmenwahl, Verarbeitung und Fernzugriff.

Aufruf: python tests/language_test.py  (ohne GPU und Modelle, mit Sprach-Attrappe)
"""
import json
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fake_tts  # noqa: E402

TMP = Path(tempfile.mkdtemp(prefix="advtts-lang-"))
fake_tts.env(TMP / "home")
# Einstellungen einer Version 3 mit zwei Stimmen
(TMP / "home").mkdir(parents=True)
(TMP / "home" / "settings.json").write_text(json.dumps({"voice_de": "qwen3/clone/preset/x", "voice_en": "y", "ocr_languages": "deu+eng"}), encoding="utf-8")
checks = []


def ok(name, cond, info=""):
    checks.append(bool(cond))
    print(("ok   " if cond else "FEHLER ") + name, info if not cond else "", flush=True)


from advtts.langs import CODES, PREVIEW  # noqa: E402
from advtts.settings import Settings  # noqa: E402
from advtts.text.cleanup import CleanupOptions, clean_text  # noqa: E402
from advtts.text.extract_txt import decode_bytes  # noqa: E402
from advtts.text.langdetect import detect_with_confidence  # noqa: E402
from advtts.text.model import parse_structured_text  # noqa: E402
from advtts.text.normalize import normalize  # noqa: E402
from advtts.text.segment import build_chunks, split_sentences  # noqa: E402

s = Settings.load()
ok("Stimmen aus Version 3 übernommen", s.voices == {"de": "qwen3/clone/preset/x", "en": "y"} and s.ocr_languages == "auto", s.voices)

TEXT = {
    "de": "Der alte Leuchtturm stand seit vielen Jahren verlassen auf der Klippe.",
    "en": "The old lighthouse had stood empty on the cliff for many years.",
    "fr": "Le vieux phare était abandonné sur la falaise depuis de nombreuses années.",
    "es": "El viejo faro llevaba muchos años abandonado en el acantilado.",
    "pt": "O velho farol estava abandonado na falésia há muitos anos.",
    "ru": "Старый маяк уже много лет стоял заброшенным на скале.",
    "zh": "那座老灯塔已经在悬崖上荒废了很多年。",
    "hi": "पुराना प्रकाशस्तंभ कई वर्षों से चट्टान पर वीरान खड़ा था।",
    "ar": "كانت المنارة القديمة مهجورة على الجرف منذ سنوات طويلة.",
    "bn": "পুরোনো বাতিঘরটি বহু বছর ধরে পাহাড়ের ধারে পরিত্যক্ত ছিল।",
    "ur": "پرانا مینار کئی برسوں سے چٹان پر ویران کھڑا تھا۔",
}
for lg in CODES:
    got = [detect_with_confidence(t)[0] for t in (TEXT[lg], PREVIEW[lg])]
    ok(f"Sprache erkannt: {lg}", got == [lg, lg], got)
    spoken = normalize(PREVIEW[lg], lg)
    ok(f"keine Ziffern übrig: {lg}", not any(c.isdigit() for c in spoken), spoken)

NUMBERS = {
    "fr": ("Le 1er mai 2026 à 14h30 : 21 €, −5 °C, 12,5 %", "Le premier mai deux mille vingt-six à quatorze heures trente: vingt et un euros, moins cinq degrés Celsius, douze virgule cinq pour cent"),
    "es": ("El 03/10/2026 pagó 1.234,50 €", "El tres de octubre de dos mil veintiséis pagó mil doscientos treinta y cuatro euros con cincuenta"),
    "pt": ("No século XX, 2 kg a R$ 2,50", "No século vinte, dois quilogramas a dois reais e cinquenta"),
    "ru": ("3 октября 2026 года: 21 ₽, 2 минуты, 5 км", "третьего октября две тысячи двадцать шестого года: двадцать один рубль, две минуты, пять километров"),
    "zh": ("2026年10月3日，1,234元，15%", "二零二六年十月三日，一千二百三十四元，百分之十五"),
    "hi": ("1947 में 1,00,000 लोग, 25.5 °C", "उन्नीस सौ सैंतालीस में एक लाख लोग, पच्चीस दशमलव पाँच डिग्री सेल्सियस"),
    "ar": ("٣ كتب و 5 كم", "ثلاثة كتب و خمسة كيلومترات"),
    "bn": ("১৯৭১ সালে ৳২৫", "উনিশশ একাত্তর সালে পঁচিশ টাকা"),
    "ur": ("۱۰۰ لوگ، 15%", "ایک سو لوگ، پندرہ فیصد"),
}
for lg, (a, b) in NUMBERS.items():
    ok(f"Zahlen und Einheiten: {lg}", normalize(a, lg) == b, normalize(a, lg))

SENT = {
    "de": ("Am 3. Oktober kam Dr. Meier z. B. um 8 Uhr. Er ging.", 2), "en": ("He said no. See No. 5 today. OK?", 3),
    "es": ("Dijo que no. ¿Qué pasó? Vino el Sr. García.", 3), "ru": ("В 2020 г. он уехал. Потом вернулся.", 2),
    "zh": ("他来了。你好吗？“好！”他说。", 4), "hi": ("वह आया। डॉ. शर्मा नहीं आए। क्या हुआ?", 3),
    "ar": ("هل جاء؟ نعم. ذهب د. أحمد إلى البيت.", 3), "bn": ("সে এল। ড. রহমান আসেননি।", 2), "ur": ("وہ آیا۔ کیا ہوا؟ کچھ نہیں۔", 3),
}
for lg, (t, n) in SENT.items():
    ok(f"Satztrennung: {lg}", len(split_sentences(t, lg)) == n, split_sentences(t, lg))

zh = build_chunks(parse_structured_text("那座老灯塔已经在悬崖上荒废了很多年，" * 20 + "。"), "zh").chunks
ok("lange chinesische Sätze werden geteilt", len(zh) >= 4 and all(len(c.text) <= 100 for c in zh), [len(c.text) for c in zh])
ok("Binder in Hindi und Bengalisch bleiben erhalten", clean_text("क्‍या र‍্যা", CleanupOptions()).strip() == "क्‍या র‍্যা" or "\u200d" in clean_text("क\u094d\u200dष", CleanupOptions()))
ok("arabische Darstellungsformen aus PDF", clean_text("\ufee3\ufeae\ufea3\ufe92\ufe8e", CleanupOptions()).strip() == "مرحبا")
for enc, lg in (("cp1251", "ru"), ("koi8_r", "ru"), ("gb18030", "zh"), ("cp1256", "ar")):
    ok(f"Textdatei in {enc}", decode_bytes(TEXT[lg].encode(enc))[0] == TEXT[lg], decode_bytes(TEXT[lg].encode(enc)))
ok("Textdatei in cp1252 unverändert", decode_bytes(("Größe, Übung, Maß. " + TEXT["de"]).encode("cp1252"))[0].startswith("Größe, Übung"))

OUT = TMP / "mp3"
app, w = fake_tts.make_window(OUT, delay=0.0)
from advtts.jobs import model as M  # noqa: E402
from advtts.tts import catalog  # noqa: E402

for lg in CODES:
    vs = catalog.voices_for("qwen3", lg)
    engines = {v.engine for v in vs}
    ok(f"Stimmen für {lg}", engines == ({"libra"} if lg in ("hi", "ar", "bn", "ur") else {"qwen3", "libra"}) and catalog.default_voice("qwen3", lg).native(lg), engines)


def run(text, **settings):
    for k, v in settings.items():
        setattr(w.s, k, v)
    w.client.spoken.clear()
    it = w.add_text_item("Probe", text)
    w.start_processing(only=[it], interactive=False)
    t = time.time()
    while (w.ctrl.running or it.status not in M.FINAL_STATES) and time.time() - t < 60:
        app.processEvents()
        time.sleep(0.01)
    return it, list(w.client.spoken)


it, spoken = run("\n\n".join(TEXT[lg] for lg in CODES))
ok("Dokument mit elf Sprachen", it.status == M.DONE and {x[1] for x in spoken} == set(CODES) and len(it.outputs) == 1, (it.status, it.error, spoken))
ok("Hindi, Arabisch, Bengalisch, Urdu mit Libra-TTS", all(x[0] == "libra" for x in spoken if x[1] in ("hi", "ar", "bn", "ur")))
ok("Deutsch und Englisch mit Qwen3-TTS", all(x[0] == "qwen3" for x in spoken if x[1] in ("de", "en")))
ok("Modell nur einmal gewechselt", [x[0] for x in spoken] == sorted((x[0] for x in spoken), reverse=spoken[0][0] == "qwen3"))
w.set_voice("hi", "libra/omar")
it, spoken = run(TEXT["hi"])
ok("gewählte Stimme wird verwendet", spoken and spoken[0][:3] == ("libra", "hi", "omar"), spoken)
w._set_combo(w.cmb_lang, "ur")
ok("feste Sprache zeigt ihre Stimme", w.s.language == "ur" and w.cmb_voice_lang.currentData() == "ur" and not w.cmb_voice_lang.isEnabled())
it, spoken = run(TEXT["ar"])
ok("feste Sprache gilt für den ganzen Text", spoken and {x[1] for x in spoken} == {"ur"}, spoken)
w._set_combo(w.cmb_lang, "auto")
catalog.is_installed = lambda m: m.engine == "qwen3"
it, spoken = run(TEXT["hi"])
ok("ohne Libra-TTS verständliche Meldung", it.status == M.ERROR and "Libra-TTS" in it.error and "Hindi" in it.error, it.error)
it, spoken = run(TEXT["fr"])
ok("Französisch auch ohne Libra-TTS", it.status == M.DONE and spoken[0][0] == "qwen3", it.error)

print(f"\n{sum(checks)} von {len(checks)} Prüfungen bestanden")
w.remote.stop()
sys.exit(0 if all(checks) else 1)
