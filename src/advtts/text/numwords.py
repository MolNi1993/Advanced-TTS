"""Zahlwörter für die Vorlesesprachen.

Deutsch, Englisch, Französisch, Spanisch, Portugiesisch und Russisch liefert num2words;
Chinesisch, Hindi, Arabisch, Bengalisch und Urdu stehen hier (num2words kennt sie nicht
oder nur in einer Form, die niemand so spricht).
"""
from __future__ import annotations

from num2words import num2words

_ZH = "零一二三四五六七八九"
_HI = (
    "शून्य एक दो तीन चार पाँच छह सात आठ नौ दस ग्यारह बारह तेरह चौदह पंद्रह सोलह सत्रह अठारह उन्नीस "
    "बीस इक्कीस बाईस तेईस चौबीस पच्चीस छब्बीस सत्ताईस अट्ठाईस उनतीस तीस इकतीस बत्तीस तैंतीस चौंतीस पैंतीस छत्तीस सैंतीस अड़तीस उनतालीस "
    "चालीस इकतालीस बयालीस तैंतालीस चौवालीस पैंतालीस छियालीस सैंतालीस अड़तालीस उनचास पचास इक्यावन बावन तिरपन चौवन पचपन छप्पन सत्तावन अट्ठावन उनसठ "
    "साठ इकसठ बासठ तिरसठ चौंसठ पैंसठ छियासठ सड़सठ अड़सठ उनहत्तर सत्तर इकहत्तर बहत्तर तिहत्तर चौहत्तर पचहत्तर छिहत्तर सतहत्तर अठहत्तर उनासी "
    "अस्सी इक्यासी बयासी तिरासी चौरासी पचासी छियासी सत्तासी अट्ठासी नवासी नब्बे इक्यानवे बानवे तिरानवे चौरानवे पचानवे छियानवे सत्तानवे अट्ठानवे निन्यानवे"
).split()
_UR = (
    "صفر ایک دو تین چار پانچ چھ سات آٹھ نو دس گیارہ بارہ تیرہ چودہ پندرہ سولہ سترہ اٹھارہ انیس "
    "بیس اکیس بائیس تئیس چوبیس پچیس چھبیس ستائیس اٹھائیس انتیس تیس اکتیس بتیس تینتیس چونتیس پینتیس چھتیس سینتیس اڑتیس انتالیس "
    "چالیس اکتالیس بیالیس تینتالیس چوالیس پینتالیس چھیالیس سینتالیس اڑتالیس انچاس پچاس اکیاون باون ترپن چون پچپن چھپن ستاون اٹھاون انسٹھ "
    "ساٹھ اکسٹھ باسٹھ تریسٹھ چونسٹھ پینسٹھ چھیاسٹھ سڑسٹھ اڑسٹھ انہتر ستر اکہتر بہتر تہتر چوہتر پچہتر چھہتر ستتر اٹھہتر اناسی "
    "اسی اکیاسی بیاسی تراسی چوراسی پچاسی چھیاسی ستاسی اٹھاسی نواسی نوے اکیانوے بانوے ترانوے چورانوے پچانوے چھیانوے ستانوے اٹھانوے ننانوے"
).split()
_BN = (
    "শূন্য এক দুই তিন চার পাঁচ ছয় সাত আট নয় দশ এগারো বারো তেরো চৌদ্দ পনেরো ষোলো সতেরো আঠারো উনিশ "
    "বিশ একুশ বাইশ তেইশ চব্বিশ পঁচিশ ছাব্বিশ সাতাশ আটাশ উনত্রিশ ত্রিশ একত্রিশ বত্রিশ তেত্রিশ চৌত্রিশ পঁয়ত্রিশ ছত্রিশ সাঁইত্রিশ আটত্রিশ উনচল্লিশ "
    "চল্লিশ একচল্লিশ বিয়াল্লিশ তেতাল্লিশ চুয়াল্লিশ পঁয়তাল্লিশ ছেচল্লিশ সাতচল্লিশ আটচল্লিশ উনপঞ্চাশ পঞ্চাশ একান্ন বাহান্ন তিপ্পান্ন চুয়ান্ন পঞ্চান্ন ছাপ্পান্ন সাতান্ন আটান্ন উনষাট "
    "ষাট একষট্টি বাষট্টি তেষট্টি চৌষট্টি পঁয়ষট্টি ছেষট্টি সাতষট্টি আটষট্টি উনসত্তর সত্তর একাত্তর বাহাত্তর তিয়াত্তর চুয়াত্তর পঁচাত্তর ছিয়াত্তর সাতাত্তর আটাত্তর উনআশি "
    "আশি একাশি বিরাশি তিরাশি চুরাশি পঁচাশি ছিয়াশি সাতাশি আটাশি উননব্বই নব্বই একানব্বই বিরানব্বই তিরানব্বই চুরানব্বই পঁচানব্বই ছিয়ানব্বই সাতানব্বই আটানব্বই নিরানব্বই"
).split()
assert len(_HI) == len(_UR) == len(_BN) == 100

_INDIC = {
    # 0–99, hundert, (tausend, hunderttausend, zehn Millionen)
    "hi": (_HI, "सौ", ("हज़ार", "लाख", "करोड़")),
    "ur": (_UR, "سو", ("ہزار", "لاکھ", "کروڑ")),
    "bn": (_BN, "শ", ("হাজার", "লাখ", "কোটি")),
}

# Formen wie in der gesprochenen Hochsprache üblich (عشرين, ألفين – nicht عشرون, ألفان)
_AR_ONES = ["صفر", "واحد", "اثنين", "ثلاثة", "أربعة", "خمسة", "ستة", "سبعة", "ثمانية", "تسعة", "عشرة", "أحد عشر", "اثني عشر"]
_AR_TENS = ["", "", "عشرين", "ثلاثين", "أربعين", "خمسين", "ستين", "سبعين", "ثمانين", "تسعين"]
_AR_HUNDREDS = ["", "مئة", "مئتين", "ثلاثمئة", "أربعمئة", "خمسمئة", "ستمئة", "سبعمئة", "ثمانمئة", "تسعمئة"]
_AR_SCALES = ((10**9, "مليار", "مليارين", "مليارات"), (10**6, "مليون", "مليونين", "ملايين"), (1000, "ألف", "ألفين", "آلاف"))

LIMIT = 10**12  # größere Zahlen werden ziffernweise gelesen


def _zh_below_10000(n: int) -> str:
    out, zero = "", False
    for size, unit in ((1000, "千"), (100, "百"), (10, "十"), (1, "")):
        d, n = divmod(n, size)
        if d:
            out += ("零" if zero and out else "") + _ZH[d] + unit
            zero = False
        elif out:
            zero = True
    return out


def _zh(n: int) -> str:
    if n == 0:
        return "零"
    parts, units, i = [], ["", "万", "亿"], 0
    while n:
        n, low = divmod(n, 10000)
        parts.append((low, units[i]))
        i += 1
    out = ""
    for low, unit in reversed(parts):
        if not low:
            continue
        out += ("零" if out and low < 1000 else "") + _zh_below_10000(low) + unit
    return out[1:] if out.startswith("一十") else out


def _indic(n: int, lang: str) -> str:
    words, hundred, (thousand, lakh, crore) = _INDIC[lang]
    if n < 100:
        return words[n]
    out = []
    for size, name in ((10**7, crore), (10**5, lakh), (1000, thousand)):
        m, n = divmod(n, size)
        if m:
            out.append(f"{_indic(m, lang)} {name}")
    h, r = divmod(n, 100)
    if h:
        out.append(f"{words[h]}{'' if lang == 'bn' else ' '}{hundred}")
    if r:
        out.append(words[r])
    return " ".join(out)


def _ar_below_1000(n: int) -> list[str]:
    h, r = divmod(n, 100)
    out = [_AR_HUNDREDS[h]] if h else []
    if 0 < r <= 12:
        out.append(_AR_ONES[r])
    elif 13 <= r <= 19:
        out.append(_AR_ONES[r - 10] + " عشر")
    elif r:
        t, u = divmod(r, 10)
        out += ([_AR_ONES[u]] if u else []) + [_AR_TENS[t]]
    return out


def _ar(n: int) -> str:
    if n == 0:
        return _AR_ONES[0]
    out = []
    for size, one, two, few in _AR_SCALES:
        m, n = divmod(n, size)
        if m == 1:
            out.append(one)
        elif m == 2:
            out.append(two)
        elif m:
            out.append(" و".join(_ar_below_1000(m)) + " " + (few if 3 <= m % 100 <= 10 else one))
    return " و".join(out + _ar_below_1000(n))


def cardinal(n: int, lang: str, gender: str = "m") -> str:
    """Grundzahl in Worten; gender (m, f, n) wirkt nur im Russischen, Spanischen, Portugiesischen und Französischen."""
    if n < 0 or n >= LIMIT:
        return digits(str(abs(n)), lang)
    if lang == "zh":
        return _zh(n)
    if lang == "ar":
        return _ar(n)
    if lang in _INDIC:
        return _indic(n, lang)
    if lang == "ru":
        w = num2words(n, lang="ru", **({"gender": gender} if gender != "m" else {}))
        return w[5:] if w.startswith("одна тысяча") else w  # „тысяча двести“ statt „одна тысяча двести“
    w = num2words(n, lang=lang)
    if gender == "f" and lang == "fr" and w.endswith("un"):
        w += "e"
    if gender == "f" and lang == "es":
        w = w.replace("cientos", "cientas").replace("quinientos", "quinientas")
        w = w[:-1] + "a" if w.endswith("uno") else w
    if gender == "f" and lang == "pt":
        w = w.replace("entos", "entas")
        if w.endswith("um"):
            w = w[:-2] + "uma"
        elif w.endswith("dois"):
            w = w[:-4] + "duas"
    return w


def digits(s: str, lang: str) -> str:
    """Ziffernfolge einzeln (Telefonnummern, Nachkommastellen, chinesische Jahreszahlen)."""
    sep = "" if lang == "zh" else " "
    return sep.join(cardinal(int(c), lang) for c in s if c.isdigit())


def hundreds_year(y: int, lang: str) -> str:
    """Jahreszahl; 1100–1999 auf Hindi, Urdu und Bengalisch in Hunderten (1947 → „neunzehnhundert…“)."""
    if lang in _INDIC and 1100 <= y <= 1999:
        words, hundred, _ = _INDIC[lang]
        h, r = divmod(y, 100)
        head = f"{words[h]}{'' if lang == 'bn' else ' '}{hundred}"
        return f"{head} {words[r]}" if r else head
    return cardinal(y, lang)
