"""Zahlen, Daten, Uhrzeiten, Beträge, Einheiten und Abkürzungen für Französisch, Spanisch,
Portugiesisch, Russisch, Chinesisch, Hindi, Arabisch, Bengalisch und Urdu.

Der Ablauf ist für alle Sprachen gleich; was sich unterscheidet, steht in den Tabellen darunter.
Deutsch und Englisch haben eigene, ausführlichere Regeln (siehe normalize.py).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from num2words import num2words

from .numwords import cardinal, digits, hundreds_year

_DIGIT_MAP = {ord(c): str(i % 10) for i, c in enumerate("०१२३४५६७८९০১২৩৪৫৬৭৮৯٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹０１２３４５６７８９")}
_DIGIT_MAP.update({ord("٫"): ".", ord("٬"): ",", ord("٪"): "%", ord("％"): "%"})

# Zahl mit Tausender- und Dezimaltrennzeichen; Leerzeichen als Tausendertrennung nur in Dreiergruppen
_SP = "\u00a0\u202f\u2009 "
_NUM = rf"\d{{1,3}}(?:[{_SP}]\d{{3}})+(?:[.,]\d+)?(?!\d)|\d+(?:[.,]\d+)*"


@dataclass(frozen=True)
class Rules:
    months: tuple[str, ...]
    point: str  # „Komma“ bzw. „Punkt“ in Zahlen
    percent: object  # Wort oder drei russische Formen
    to: str  # „bis“
    minus: str
    plus: str
    dot: str  # Punkt in Internetadressen
    at: str
    currency: dict  # Zeichen → (Einzahl, Mehrzahl[, 5+])
    units: dict
    symbols: tuple[tuple[str, str], ...]
    abbr: tuple[tuple[str, str], ...] = ()
    decimal: str = "."  # übliches Dezimalzeichen
    end: str = "."
    feminine: frozenset = field(default_factory=frozenset)  # Einheiten/Währungen mit weiblichem Zahlwort


def _u(names: str) -> dict:
    """„km:kilomètre|kilomètres; …“ → Tabelle"""
    out = {}
    for part in names.split(";"):
        k, v = part.strip().split(":")
        out[k] = tuple(v.split("|"))
    return out


R: dict[str, Rules] = {
    "fr": Rules(
        tuple("janvier février mars avril mai juin juillet août septembre octobre novembre décembre".split()),
        "virgule", "pour cent", "à", "moins", "plus", "point", "arobase",
        _u("€:euro|euros;EUR:euro|euros;$:dollar|dollars;USD:dollar|dollars;£:livre|livres;GBP:livre|livres;CHF:franc|francs;¥:yen|yens;₹:roupie|roupies;₽:rouble|roubles"),
        _u("km/h:kilomètre par heure|kilomètres par heure;m/s:mètre par seconde|mètres par seconde;km²:kilomètre carré|kilomètres carrés;m²:mètre carré|mètres carrés;m³:mètre cube|mètres cubes;"
           "kWh:kilowattheure|kilowattheures;kW:kilowatt|kilowatts;MW:mégawatt|mégawatts;W:watt|watts;V:volt|volts;km:kilomètre|kilomètres;cm:centimètre|centimètres;mm:millimètre|millimètres;m:mètre|mètres;"
           "kg:kilogramme|kilogrammes;mg:milligramme|milligrammes;g:gramme|grammes;ml:millilitre|millilitres;l:litre|litres;L:litre|litres;min:minute|minutes;ms:milliseconde|millisecondes;s:seconde|secondes;"
           "°C:degré Celsius|degrés Celsius;°F:degré Fahrenheit|degrés Fahrenheit;°:degré|degrés;Ko:kilo-octet|kilo-octets;Mo:mégaoctet|mégaoctets;Go:gigaoctet|gigaoctets;To:téraoctet|téraoctets;"
           "KB:kilo-octet|kilo-octets;MB:mégaoctet|mégaoctets;GB:gigaoctet|gigaoctets;TB:téraoctet|téraoctets;Hz:hertz|hertz;kHz:kilohertz|kilohertz;MHz:mégahertz|mégahertz;GHz:gigahertz|gigahertz"),
        (("&", "et"), ("§", "paragraphe"), ("±", "plus ou moins"), ("×", "fois"), ("÷", "divisé par"), ("≈", "environ"), ("≤", "inférieur ou égal à"), ("≥", "supérieur ou égal à"), ("=", "égale"), ("<", "inférieur à"), (">", "supérieur à"), ("°", "degrés")),
        ((r"\bM\.(?=\s+[A-ZÀ-Ý])", "Monsieur"), (r"\bMM\.", "Messieurs"), (r"\bMme\b\.?", "Madame"), (r"\bMlle\b\.?", "Mademoiselle"), (r"\bDr\b\.?(?=\s+[A-ZÀ-Ý])", "Docteur"), (r"\bPr\b\.?(?=\s+[A-ZÀ-Ý])", "Professeur"),
         (r"\bp\.\s?ex\.", "par exemple"), (r"\bc\.-à-d\.", "c'est-à-dire"), (r"\betc\.", "et cetera"), (r"\benv\.", "environ"), (r"\bcf\.", "voir"), (r"\bav\.\s?J\.-C\.", "avant Jésus-Christ"), (r"\bapr\.\s?J\.-C\.", "après Jésus-Christ"),
         (r"\b[Nn][°º]\s?(?=\d)", "numéro "), (r"\bart\.(?=\s*\d)", "article"), (r"\bchap\.", "chapitre"), (r"\bp\.(?=\s*\d)", "page"), (r"\btél\.", "téléphone"), (r"\bmax\.", "maximum"), (r"\bmin\.", "minimum")),
        ",", ".", frozenset({"£", "GBP", "₹", "min", "s", "ms"}),
    ),
    "es": Rules(
        tuple("enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split()),
        "coma", "por ciento", "a", "menos", "más", "punto", "arroba",
        _u("€:euro|euros;EUR:euro|euros;$:dólar|dólares;USD:dólar|dólares;£:libra|libras;GBP:libra|libras;CHF:franco|francos;¥:yen|yenes;₹:rupia|rupias;₽:rublo|rublos"),
        _u("km/h:kilómetro por hora|kilómetros por hora;m/s:metro por segundo|metros por segundo;km²:kilómetro cuadrado|kilómetros cuadrados;m²:metro cuadrado|metros cuadrados;m³:metro cúbico|metros cúbicos;"
           "kWh:kilovatio hora|kilovatios hora;kW:kilovatio|kilovatios;MW:megavatio|megavatios;W:vatio|vatios;V:voltio|voltios;km:kilómetro|kilómetros;cm:centímetro|centímetros;mm:milímetro|milímetros;m:metro|metros;"
           "kg:kilogramo|kilogramos;mg:miligramo|miligramos;g:gramo|gramos;ml:mililitro|mililitros;l:litro|litros;L:litro|litros;h:hora|horas;min:minuto|minutos;ms:milisegundo|milisegundos;s:segundo|segundos;"
           "°C:grado Celsius|grados Celsius;°F:grado Fahrenheit|grados Fahrenheit;°:grado|grados;KB:kilobyte|kilobytes;MB:megabyte|megabytes;GB:gigabyte|gigabytes;TB:terabyte|terabytes;Hz:hercio|hercios;kHz:kilohercio|kilohercios;MHz:megahercio|megahercios;GHz:gigahercio|gigahercios"),
        (("&", "y"), ("§", "párrafo"), ("±", "más menos"), ("×", "por"), ("÷", "dividido entre"), ("≈", "aproximadamente"), ("≤", "menor o igual que"), ("≥", "mayor o igual que"), ("=", "igual a"), ("<", "menor que"), (">", "mayor que"), ("°", "grados")),
        ((r"\bSr\.", "Señor"), (r"\bSra\.", "Señora"), (r"\bSrta\.", "Señorita"), (r"\bDr\.", "Doctor"), (r"\bDra\.", "Doctora"), (r"\bUds\.", "ustedes"), (r"\bUd\.", "usted"), (r"\bp\.\s?ej\.", "por ejemplo"), (r"\betc\.", "etcétera"),
         (r"\baprox\.", "aproximadamente"), (r"\ba\.\s?C\.", "antes de Cristo"), (r"\bd\.\s?C\.", "después de Cristo"), (r"\b[Nn][°º.]\s?(?=\d)", "número "), (r"\b[Nn]úm\.", "número"), (r"\bpágs?\.", "página"), (r"\bart\.(?=\s*\d)", "artículo"),
         (r"\bcap\.", "capítulo"), (r"\btel\.", "teléfono"), (r"\bEE\.\s?UU\.", "Estados Unidos"), (r"\bmáx\.", "máximo"), (r"\bmín\.", "mínimo")),
        ",", ".", frozenset({"£", "GBP", "₹", "h"}),
    ),
    "pt": Rules(
        tuple("janeiro fevereiro março abril maio junho julho agosto setembro outubro novembro dezembro".split()),
        "vírgula", "por cento", "a", "menos", "mais", "ponto", "arroba",
        _u("R$:real|reais;€:euro|euros;EUR:euro|euros;$:dólar|dólares;USD:dólar|dólares;£:libra|libras;GBP:libra|libras;CHF:franco|francos;¥:iene|ienes;₹:rupia|rupias;₽:rublo|rublos"),
        _u("km/h:quilómetro por hora|quilómetros por hora;m/s:metro por segundo|metros por segundo;km²:quilómetro quadrado|quilómetros quadrados;m²:metro quadrado|metros quadrados;m³:metro cúbico|metros cúbicos;"
           "kWh:quilowatt-hora|quilowatts-hora;kW:quilowatt|quilowatts;MW:megawatt|megawatts;W:watt|watts;V:volt|volts;km:quilómetro|quilómetros;cm:centímetro|centímetros;mm:milímetro|milímetros;m:metro|metros;"
           "kg:quilograma|quilogramas;mg:miligrama|miligramas;g:grama|gramas;ml:mililitro|mililitros;l:litro|litros;L:litro|litros;min:minuto|minutos;ms:milissegundo|milissegundos;s:segundo|segundos;"
           "°C:grau Celsius|graus Celsius;°F:grau Fahrenheit|graus Fahrenheit;°:grau|graus;KB:quilobyte|quilobytes;MB:megabyte|megabytes;GB:gigabyte|gigabytes;TB:terabyte|terabytes;Hz:hertz|hertz;kHz:quilohertz|quilohertz;MHz:megahertz|megahertz;GHz:gigahertz|gigahertz"),
        (("&", "e"), ("§", "parágrafo"), ("±", "mais ou menos"), ("×", "vezes"), ("÷", "dividido por"), ("≈", "aproximadamente"), ("≤", "menor ou igual a"), ("≥", "maior ou igual a"), ("=", "igual a"), ("<", "menor que"), (">", "maior que"), ("°", "graus")),
        ((r"\bSr\.", "Senhor"), (r"\bSr\.?ª|\bSra\.", "Senhora"), (r"\bDr\.?ª|\bDra\.", "Doutora"), (r"\bDr\.", "Doutor"), (r"\bProf\.", "Professor"), (r"\bp\.\s?ex\.", "por exemplo"), (r"\betc\.", "et cetera"), (r"\baprox\.", "aproximadamente"),
         (r"\ba\.\s?C\.", "antes de Cristo"), (r"\bd\.\s?C\.", "depois de Cristo"), (r"\b[Nn](?:\.º|[°º])\s?(?=\d)", "número "), (r"\bpágs?\.", "página"), (r"\bart\.(?=\s*\d)", "artigo"), (r"\bcap\.", "capítulo"), (r"\btel\.", "telefone"), (r"\bmáx\.", "máximo"), (r"\bmín\.", "mínimo")),
        ",", ".", frozenset({"£", "GBP", "₹"}),
    ),
    "ru": Rules(
        tuple("января февраля марта апреля мая июня июля августа сентября октября ноября декабря".split()),
        "запятая", ("процент", "процента", "процентов"), "—", "минус", "плюс", "точка", "собака",
        _u("€:евро|евро|евро;EUR:евро|евро|евро;$:доллар|доллара|долларов;USD:доллар|доллара|долларов;£:фунт|фунта|фунтов;GBP:фунт|фунта|фунтов;CHF:франк|франка|франков;¥:иена|иены|иен;₽:рубль|рубля|рублей;руб.:рубль|рубля|рублей;₹:рупия|рупии|рупий"),
        _u("км/ч:километр в час|километра в час|километров в час;м/с:метр в секунду|метра в секунду|метров в секунду;км²:квадратный километр|квадратных километра|квадратных километров;м²:квадратный метр|квадратных метра|квадратных метров;м³:кубический метр|кубических метра|кубических метров;"
           "кВт·ч:киловатт-час|киловатт-часа|киловатт-часов;кВт:киловатт|киловатта|киловатт;МВт:мегаватт|мегаватта|мегаватт;Вт:ватт|ватта|ватт;км:километр|километра|километров;см:сантиметр|сантиметра|сантиметров;мм:миллиметр|миллиметра|миллиметров;м:метр|метра|метров;"
           "кг:килограмм|килограмма|килограммов;мг:миллиграмм|миллиграмма|миллиграммов;г:грамм|грамма|граммов;мл:миллилитр|миллилитра|миллилитров;л:литр|литра|литров;мин:минута|минуты|минут;сек:секунда|секунды|секунд;"
           "°C:градус Цельсия|градуса Цельсия|градусов Цельсия;°С:градус Цельсия|градуса Цельсия|градусов Цельсия;°:градус|градуса|градусов;КБ:килобайт|килобайта|килобайт;МБ:мегабайт|мегабайта|мегабайт;ГБ:гигабайт|гигабайта|гигабайт;ТБ:терабайт|терабайта|терабайт;"
           "KB:килобайт|килобайта|килобайт;MB:мегабайт|мегабайта|мегабайт;GB:гигабайт|гигабайта|гигабайт;TB:терабайт|терабайта|терабайт;km:километр|километра|километров;kg:килограмм|килограмма|килограммов;Гц:герц|герца|герц;кГц:килогерц|килогерца|килогерц;МГц:мегагерц|мегагерца|мегагерц;ГГц:гигагерц|гигагерца|гигагерц;"
           "тыс.:тысяча|тысячи|тысяч;млн:миллион|миллиона|миллионов;млрд:миллиард|миллиарда|миллиардов"),
        (("&", "и"), ("§", "параграф"), ("№", "номер"), ("±", "плюс минус"), ("×", "умножить на"), ("÷", "разделить на"), ("≈", "примерно"), ("≤", "меньше или равно"), ("≥", "больше или равно"), ("=", "равно"), ("<", "меньше"), (">", "больше"), ("°", "градусов")),
        ((r"\bт\.\s?е\.", "то есть"), (r"\bт\.\s?к\.", "так как"), (r"\bт\.\s?д\.", "так далее"), (r"\bт\.\s?п\.", "тому подобное"), (r"\bи\s+др\.", "и другие"), (r"\bнапр\.", "например"), (r"\bг-н\b", "господин"), (r"\bг-жа\b", "госпожа"),
         (r"\bдо\s+н\.\s?э\.", "до нашей эры"), (r"\bн\.\s?э\.", "нашей эры"), (r"\bул\.", "улица"), (r"\bстр\.", "страница"), (r"\bрис\.", "рисунок"), (r"\bгл\.", "глава"), (r"\bпроф\.", "профессор"), (r"\bтел\.", "телефон"), (r"\bсм\.(?=\s+[а-яё])", "смотри"),
         (r"(?<=\d)\s?гг\.", " годов"), (r"(?<=\d{4})\s?г\.", " года")),
        ",", ".", frozenset({"¥", "₹", "мин", "сек", "тыс."}),
    ),
    "zh": Rules(
        tuple(f"{m}月" for m in "一 二 三 四 五 六 七 八 九 十 十一 十二".split()),
        "点", "百分之", "至", "负", "加", "点", "艾特",
        _u("€:欧元;EUR:欧元;$:美元;USD:美元;£:英镑;GBP:英镑;CHF:瑞士法郎;¥:元;￥:元;元:元;CNY:元;RMB:元;₹:卢比;₽:卢布"),
        _u("km/h:公里每小时;m/s:米每秒;km²:平方公里;m²:平方米;m³:立方米;㎡:平方米;kWh:千瓦时;kW:千瓦;MW:兆瓦;W:瓦;V:伏;km:公里;cm:厘米;mm:毫米;m:米;kg:公斤;mg:毫克;g:克;ml:毫升;mL:毫升;l:升;L:升;min:分钟;ms:毫秒;s:秒;h:小时;"
           "°C:摄氏度;℃:摄氏度;°F:华氏度;°:度;KB:KB;MB:兆;GB:G B;TB:T B;Hz:赫兹;kHz:千赫;MHz:兆赫;GHz:吉赫"),
        (("&", "和"), ("§", "第"), ("±", "正负"), ("×", "乘以"), ("÷", "除以"), ("≈", "约等于"), ("≤", "小于等于"), ("≥", "大于等于"), ("=", "等于"), ("<", "小于"), (">", "大于"), ("°", "度")),
        (), ".", "。",
    ),
    "hi": Rules(
        tuple("जनवरी फ़रवरी मार्च अप्रैल मई जून जुलाई अगस्त सितंबर अक्टूबर नवंबर दिसंबर".split()),
        "दशमलव", "प्रतिशत", "से", "माइनस", "प्लस", "डॉट", "ऐट",
        _u("₹:रुपया|रुपये;INR:रुपया|रुपये;€:यूरो;EUR:यूरो;$:डॉलर;USD:डॉलर;£:पाउंड;GBP:पाउंड;CHF:फ़्रैंक;¥:येन"),
        _u("km/h:किलोमीटर प्रति घंटा;m/s:मीटर प्रति सेकंड;km²:वर्ग किलोमीटर;m²:वर्ग मीटर;m³:घन मीटर;kWh:किलोवाट घंटा;kW:किलोवाट;MW:मेगावाट;W:वाट;V:वोल्ट;km:किलोमीटर;cm:सेंटीमीटर;mm:मिलीमीटर;m:मीटर;kg:किलोग्राम;mg:मिलीग्राम;g:ग्राम;ml:मिलीलीटर;l:लीटर;L:लीटर;"
           "min:मिनट;ms:मिलीसेकंड;s:सेकंड;h:घंटे;किमी:किलोमीटर;किग्रा:किलोग्राम;सेमी:सेंटीमीटर;°C:डिग्री सेल्सियस;°F:डिग्री फ़ारेनहाइट;°:डिग्री;KB:किलोबाइट;MB:मेगाबाइट;GB:गीगाबाइट;TB:टेराबाइट;Hz:हर्ट्ज़;kHz:किलोहर्ट्ज़;MHz:मेगाहर्ट्ज़;GHz:गीगाहर्ट्ज़"),
        (("&", "और"), ("±", "प्लस माइनस"), ("×", "गुणा"), ("÷", "भाग"), ("≈", "लगभग"), ("=", "बराबर"), ("<", "से कम"), (">", "से अधिक"), ("°", "डिग्री")),
        ((r"डॉ\.", "डॉक्टर"), (r"प्रो\.", "प्रोफ़ेसर"), (r"रु\.", "रुपये")), ".", "।",
    ),
    "ar": Rules(
        tuple("يناير فبراير مارس أبريل مايو يونيو يوليو أغسطس سبتمبر أكتوبر نوفمبر ديسمبر".split()),
        "فاصلة", "بالمئة", "إلى", "ناقص", "زائد", "نقطة", "آت",
        _u("€:يورو;EUR:يورو;$:دولار|دولار|دولارات;USD:دولار|دولار|دولارات;£:جنيه|جنيه|جنيهات;GBP:جنيه إسترليني;CHF:فرنك|فرنك|فرنكات;¥:ين;₹:روبية|روبية|روبيات"),
        _u("km/h:كيلومتر في الساعة;m/s:متر في الثانية;km²:كيلومتر مربع;m²:متر مربع;m³:متر مكعب;kWh:كيلوواط ساعة;kW:كيلوواط;MW:ميغاواط;W:واط;V:فولت;km:كيلومتر|كيلومتر|كيلومترات;cm:سنتيمتر|سنتيمتر|سنتيمترات;mm:مليمتر|مليمتر|مليمترات;m:متر|متر|أمتار;kg:كيلوغرام|كيلوغرام|كيلوغرامات;mg:مليغرام|مليغرام|مليغرامات;g:غرام|غرام|غرامات;ml:مليلتر;l:لتر;L:لتر;"
           "min:دقيقة|دقيقة|دقائق;ms:ملي ثانية;s:ثانية|ثانية|ثوان;h:ساعة|ساعة|ساعات;كم:كيلومتر|كيلومتر|كيلومترات;كغ:كيلوغرام|كيلوغرام|كيلوغرامات;سم:سنتيمتر|سنتيمتر|سنتيمترات;°C:درجة مئوية;°F:درجة فهرنهايت;°:درجة;KB:كيلوبايت;MB:ميغابايت;GB:غيغابايت;TB:تيرابايت;Hz:هرتز;kHz:كيلوهرتز;MHz:ميغاهرتز;GHz:غيغاهرتز"),
        (("&", "و"), ("±", "زائد أو ناقص"), ("×", "ضرب"), ("÷", "على"), ("≈", "تقريبا"), ("=", "يساوي"), ("<", "أصغر من"), (">", "أكبر من"), ("°", "درجة")),
        ((r"(?<!\w)د\.(?=\s)", "الدكتور"), (r"(?<!\w)أ\.د\.", "الأستاذ الدكتور"), (r"(?<=\d)\s?م(?!\w)", " ميلادية"), (r"(?<=\d)\s?هـ", " هجرية")), ".", ".",
    ),
    "bn": Rules(
        tuple("জানুয়ারি ফেব্রুয়ারি মার্চ এপ্রিল মে জুন জুলাই আগস্ট সেপ্টেম্বর অক্টোবর নভেম্বর ডিসেম্বর".split()),
        "দশমিক", "শতাংশ", "থেকে", "মাইনাস", "প্লাস", "ডট", "অ্যাট",
        _u("৳:টাকা;BDT:টাকা;₹:রুপি;€:ইউরো;EUR:ইউরো;$:ডলার;USD:ডলার;£:পাউন্ড;GBP:পাউন্ড;CHF:ফ্রাঁ;¥:ইয়েন"),
        _u("km/h:কিলোমিটার প্রতি ঘণ্টা;m/s:মিটার প্রতি সেকেন্ড;km²:বর্গকিলোমিটার;m²:বর্গমিটার;m³:ঘনমিটার;kWh:কিলোওয়াট ঘণ্টা;kW:কিলোওয়াট;MW:মেগাওয়াট;W:ওয়াট;V:ভোল্ট;km:কিলোমিটার;cm:সেন্টিমিটার;mm:মিলিমিটার;m:মিটার;kg:কিলোগ্রাম;mg:মিলিগ্রাম;g:গ্রাম;ml:মিলিলিটার;l:লিটার;L:লিটার;"
           "min:মিনিট;ms:মিলিসেকেন্ড;s:সেকেন্ড;h:ঘণ্টা;কিমি:কিলোমিটার;কেজি:কেজি;°C:ডিগ্রি সেলসিয়াস;°F:ডিগ্রি ফারেনহাইট;°:ডিগ্রি;KB:কিলোবাইট;MB:মেগাবাইট;GB:গিগাবাইট;TB:টেরাবাইট;Hz:হার্টজ;kHz:কিলোহার্টজ;MHz:মেগাহার্টজ;GHz:গিগাহার্টজ"),
        (("&", "এবং"), ("±", "প্লাস মাইনাস"), ("×", "গুণ"), ("÷", "ভাগ"), ("≈", "প্রায়"), ("=", "সমান"), ("<", "থেকে কম"), (">", "থেকে বেশি"), ("°", "ডিগ্রি")),
        ((r"ড\.(?=\s)", "ডক্টর"), (r"ডা\.(?=\s)", "ডাক্তার"), (r"মো\.(?=\s)", "মোহাম্মদ")), ".", "।",
    ),
    "ur": Rules(
        tuple("جنوری فروری مارچ اپریل مئی جون جولائی اگست ستمبر اکتوبر نومبر دسمبر".split()),
        "اعشاریہ", "فیصد", "سے", "منفی", "جمع", "ڈاٹ", "ایٹ",
        _u("₨:روپے;Rs.:روپے;Rs:روپے;PKR:روپے;₹:روپے;€:یورو;EUR:یورو;$:ڈالر;USD:ڈالر;£:پاؤنڈ;GBP:پاؤنڈ;CHF:فرانک;¥:ین"),
        _u("km/h:کلومیٹر فی گھنٹہ;m/s:میٹر فی سیکنڈ;km²:مربع کلومیٹر;m²:مربع میٹر;m³:مکعب میٹر;kWh:کلو واٹ گھنٹہ;kW:کلو واٹ;MW:میگا واٹ;W:واٹ;V:وولٹ;km:کلومیٹر;cm:سینٹی میٹر;mm:ملی میٹر;m:میٹر;kg:کلوگرام;mg:ملی گرام;g:گرام;ml:ملی لیٹر;l:لیٹر;L:لیٹر;"
           "min:منٹ;ms:ملی سیکنڈ;s:سیکنڈ;h:گھنٹے;°C:ڈگری سیلسیس;°F:ڈگری فارن ہائیٹ;°:ڈگری;KB:کلو بائٹ;MB:میگا بائٹ;GB:گیگا بائٹ;TB:ٹیرا بائٹ;Hz:ہرٹز;kHz:کلو ہرٹز;MHz:میگا ہرٹز;GHz:گیگا ہرٹز"),
        (("&", "اور"), ("±", "جمع منفی"), ("×", "ضرب"), ("÷", "تقسیم"), ("≈", "تقریباً"), ("=", "برابر"), ("<", "سے کم"), (">", "سے زیادہ"), ("°", "ڈگری")),
        ((r"(?<!\w)ڈاکٹر\.", "ڈاکٹر"), (r"(?<=\d)\s?ء", " عیسوی")), ".", "۔",
    ),
}
_COMMON_SYMBOLS = (("→", ", "), ("←", ", "), ("•", " "), ("…", "... "), ("©", " "), ("®", ""), ("™", ""), ("#", " "), ("*", " "), ("_", " "),
                   ("|", ", "), ("~", " "), ("^", " "), ("\\", " "))


def _parse(s: str, decimal: str) -> tuple[int, str | None]:
    """„1.234,5“ / „1,234.5“ / „1 234,5“ / „1,00,000“ → (ganzer Teil, Nachkommastellen)."""
    s = re.sub(rf"[{_SP}]", "", s)
    seps = [c for c in s if c in ".,"]
    dec = None
    if len(set(seps)) == 2:
        dec = seps[-1]
    elif len(seps) == 1:
        tail = len(s) - s.index(seps[0]) - 1
        if seps[0] == decimal or tail != 3:
            dec = seps[0]
    if dec and s.count(dec) == 1:
        a, b = s.split(dec)
        return int(re.sub(r"\D", "", a) or 0), b
    return int(re.sub(r"\D", "", s)), None


def _ru_form(n: int, forms: tuple[str, ...]) -> str:
    if len(forms) < 3:
        return forms[0]
    if n % 10 == 1 and n % 100 != 11:
        return forms[0]
    if n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14):
        return forms[1]
    return forms[2]


def _name(n: int, frac: str | None, forms: tuple[str, ...], lang: str) -> str:
    """Einheit bzw. Währung passend zur Zahl."""
    if lang == "ru":
        return forms[1] if frac else _ru_form(n, forms)
    if lang == "ar":
        return forms[-1] if not frac and 3 <= n % 100 <= 10 else forms[0]
    if lang == "fr":
        return forms[-1] if n >= 2 else forms[0]
    return forms[0] if n == 1 and not frac else forms[-1]


class _Normalizer:
    def __init__(self, lang: str):
        self.lang = lang
        self.r = r = R[lang]
        r.currency.setdefault("US$", r.currency["$"])
        self.abbr = [(re.compile(p), rep) for p, rep in r.abbr]
        self.cur = "|".join(re.escape(k) for k in sorted(r.currency, key=len, reverse=True))
        self.unit = "|".join(re.escape(k) for k in sorted(r.units, key=len, reverse=True))
        self.month_words = "|".join(r.months)

    # ---------------------------------------------------------------- Bausteine
    def number(self, s: str, gender: str = "m") -> str:
        ip, frac = _parse(s, self.r.decimal)
        if frac is None and len(s) > 1 and s.isdigit() and s[0] == "0":
            return digits(s, self.lang)  # führende Null: Kennziffer
        w = cardinal(ip, self.lang, gender)
        if frac:
            if self.lang == "ru" and len(frac) <= 3:
                f = int(frac)
                names = (("десятая", "десятых"), ("сотая", "сотых"), ("тысячная", "тысячных"))[len(frac) - 1]
                one = lambda n: n % 10 == 1 and n % 100 != 11  # noqa: E731
                return (f"{cardinal(ip, 'ru', 'f')} {'целая' if one(ip) else 'целых'} "
                        f"{cardinal(f, 'ru', 'f')} {names[0] if one(f) else names[1]}")
            # europäische Sprachen lesen kurze Nachkommastellen als Zahl, die übrigen Ziffer für Ziffer
            tail = cardinal(int(frac), self.lang) if self.lang in ("fr", "es", "pt") and len(frac) <= 2 and frac[0] != "0" else digits(frac, self.lang)
            j = "" if self.lang == "zh" else " "
            w = f"{w}{j}{self.r.point}{j}{tail}"
        return w

    def _gender(self, key: str) -> str:
        return "f" if key in self.r.feminine else "m"

    def _noun_gender(self, after: str) -> str:
        """Geschlecht des gezählten Wortes, soweit an der Form erkennbar („200 personas“, „2 минуты“)."""
        m = re.match(r"\s([^\W\d_]+)", after)
        if not m or self.lang not in ("es", "pt", "ru"):
            return "m"
        w = m[1].lower()
        if self.lang == "ru":
            return "f" if re.match(_RU_FEMININE, w) else "m"
        return "f" if w.endswith("as") and not re.search(_AS_MASCULINE, w) else "m"

    def measured(self, num: str, key: str, table: dict) -> str:
        ip, frac = _parse(num, self.r.decimal)
        name = _name(ip, frac, table[key], self.lang)
        w = self.number(num, self._gender(key))
        if self.lang == "zh":
            return ("两" if w == "二" else w) + name
        if self.lang == "es" and w.endswith("uno") and not frac:
            w = (w[:-3] + "ún") if w.endswith("veintiuno") else w[:-1]  # „un euro“, „veintiún euros“
        return f"{w} {name}"

    def money(self, num: str, key: str) -> str:
        ip, frac = _parse(num, self.r.decimal)
        if frac and len(frac) <= 2:
            cents = int((frac + "0")[:2])
            main = self.measured(str(ip), key, self.r.currency)
            if not cents:
                return main
            if self.lang in ("fr", "es", "pt"):
                j = {"fr": " ", "es": " con ", "pt": " e "}[self.lang]
                return main + j + cardinal(cents, self.lang)
            if self.lang == "ru":
                return main + " " + cardinal(cents, "ru")
            num = f"{ip}.{frac.rstrip('0')}"  # „1234.50“ → „… Punkt fünf“
        return self.measured(num, key, self.r.currency)

    def year(self, y: int) -> str:
        return digits(str(y), "zh") if self.lang == "zh" else hundreds_year(y, self.lang)

    def date(self, d: int, m: int, y: int | None, pre: str = "") -> str:
        lg, mon = self.lang, self.r.months[m - 1]
        if lg == "zh":
            return (self.year(y) + "年" if y else "") + mon + cardinal(d, "zh") + "日"
        if lg == "ru":
            out = f"{num2words(d, lang='ru', to='ordinal', case='g', gender='n')} {mon}"
            return out + (f" {num2words(y, lang='ru', to='ordinal', case='g')} года" if y else "")
        day = cardinal(d, lg)
        if d == 1 and lg in ("fr", "pt"):
            day = {"fr": "premier", "pt": "um"}[lg]
        of = " de " if lg in ("es", "pt") else " "
        return f"{day}{of}{mon}" + (f"{of}{self.year(y)}" if y else "")

    def time(self, h: int, mi: int, sec: int | None) -> str:
        lg = self.lang
        c = lambda n, g="m": cardinal(n, lg, g)  # noqa: E731
        if lg == "fr":
            return f"{c(h, 'f')} heure{'s' if h > 1 else ''}" + (f" {c(mi, 'f')}" if mi else "") + (f" et {c(sec, 'f')} seconde{'s' if sec > 1 else ''}" if sec else "")
        if lg == "es":
            return f"{c(h, 'f')}" + (f" y {c(mi)}" if mi else " en punto") + (f" y {c(sec)} segundos" if sec else "")
        if lg == "pt":
            return f"{c(h, 'f')}" + (f" e {c(mi)}" if mi else " hora" + ("s" if h > 1 else "")) + (f" e {c(sec)} segundos" if sec else "")
        if lg == "ru":
            out = f"{c(h)} {_ru_form(h, ('час', 'часа', 'часов'))}"
            out += f" {c(mi, 'f')} {_ru_form(mi, ('минута', 'минуты', 'минут'))}" if mi else ""
            return out + (f" {c(sec, 'f')} {_ru_form(sec, ('секунда', 'секунды', 'секунд'))}" if sec else "")
        if lg == "zh":
            return ("两" if h == 2 else c(h)) + "点" + (("零" if mi < 10 else "") + c(mi) + "分" if mi else "整") + (c(sec) + "秒" if sec else "")
        if lg == "ar":
            return c(h) + (f" و{c(mi)} دقيقة" if mi else "")
        if lg == "hi":
            return c(h) + (f" बजकर {c(mi)} मिनट" if mi else " बजे")
        if lg == "ur":
            return c(h) + (f" بج کر {c(mi)} منٹ" if mi else " بجے")
        return c(h) + ("টা" + (f" {c(mi)} মিনিট" if mi else ""))  # bn

    def phone(self, s: str) -> str:
        plus = self.r.plus + " " if s.strip().startswith("+") else ""
        comma = {"zh": "，", "ar": "، ", "ur": "، "}.get(self.lang, ", ")
        return plus + comma.join(digits(g, self.lang) for g in re.split(r"\D+", s) if g)

    # ---------------------------------------------------------------- Ablauf
    def __call__(self, text: str) -> str:
        r, lg = self.r, self.lang
        w = (lambda s: s) if lg == "zh" else (lambda s: f" {s} ")
        t = text.translate(_DIGIT_MAP)
        if lg == "ar":
            t = t.replace("ـ", "")  # Dehnungsstrich ohne Lautwert
        dot, at = w(r.dot), w(r.at)
        t = re.sub(r"\b([\w.+-]+)@([\w-]+(?:\.[\w-]+)+)\b", lambda m: m.group(1).replace(".", dot) + at + m.group(2).replace(".", dot), t)
        t = re.sub(r"\b(?:https?://)?(?:www\.)([\w-]+(?:\.[\w-]+)+)(?:/\S*)?|\bhttps?://([\w-]+(?:\.[\w-]+)+)(?:/\S*)?",
                   lambda m: (m.group(1) or m.group(2)).replace(".", dot), t, flags=re.A)
        for rx, rep in self.abbr:
            t = rx.sub(rep, t)

        ok = lambda d, m: 1 <= d <= 31 and 1 <= m <= 12  # noqa: E731
        t = re.sub(r"(?<!\d)(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})(?!\d)",
                   lambda m: self.date(int(m[3]), int(m[2]), int(m[1])) if ok(int(m[3]), int(m[2])) else m[0], t)

        def dmy(m):
            d, mo, y = int(m[1]), int(m[2]), int(m[3])
            if not ok(d, mo):
                return m[0]
            return self.date(d, mo, y + (2000 if y < 50 else 1900) if len(m[3]) == 2 else y)

        t = re.sub(r"(?<![\d.,/])(\d{1,2})([./-])(\d{1,2})\2(\d{4}|\d{2})(?![\d/])", lambda m: dmy((m[0], m[1], m[3], m[4])), t)
        t = self._language_dates(t)

        t = re.sub(r"(?<![A-Za-z\d,.])(\+\d{1,3}[\s\-.]?(?:\(\d+\)[\s\-.]?)?\d[\d\s\-.]{5,}\d|0\d{1,4}[\s\-/]\d[\d\s\-/]{4,}\d)(?!\d)", lambda m: self.phone(m.group(1)), t)

        def tm(m):
            h, mi, s = int(m[1]), int(m[2]), int(m[3]) if m[3] else None
            return self.time(h, mi, s) if h <= 24 and mi <= 59 and (s or 0) <= 59 else m[0]

        if lg in ("fr", "pt"):
            t = re.sub(r"(?<![\w:])(\d{1,2})\s?h\s?(\d{2})()(?!\w)", tm, t)
            t = re.sub(r"(?<![\w:])(\d{1,2})\s?h(?!\w)", lambda m: self.time(int(m[1]), 0, None) if int(m[1]) <= 24 else m[0], t)
        # Wort nach der Uhrzeit, das in der ausgeschriebenen Form schon enthalten ist, und sein Ersatz
        tail, after = {"hi": (r"बजे", " पर"), "ur": (r"بجے", " پر"), "bn": (r"মিনিটে|টায়", "ে"), "zh": (r"分", ""),
                       "es": (r"h(?:oras)?\b\.?", ""), "pt": (r"h(?:oras)?\b", "")}.get(lg, (r"(?!)", ""))
        t = re.sub(rf"(?<![\d:])(\d{{1,2}}):(\d{{2}})(?::(\d{{2}}))?(?![\d:])(?:\s*({tail}))?",
                   lambda m: tm(m) + (after if m[4] and m[2] != "00" and tm(m) != m[0] else ""), t)

        # Bereiche und Vorzeichen (vor Beträgen und Einheiten, damit „10–20 kg“ und „−5 °C“ stimmen)
        t = re.sub(r"(?<=\d)\s?[–—-]\s?(?=\d)", w(r.to), t)
        t = re.sub(r"(?<![\w\d])[-−](?=\d)|(?<=[\u3400-\u9fff])[-−](?=\d)", r.minus + ("" if lg == "zh" else " "), t)
        t = re.sub(r"(?<![\w\d])\+(?=\d)", r.plus + ("" if lg == "zh" else " "), t)

        # Geld, Prozent, Einheiten
        t = re.sub(rf"(?<![A-Za-z\d])({self.cur})\s?({_NUM})", lambda m: w(self.money(m[2], m[1])).lstrip(), t)
        t = re.sub(rf"({_NUM})\s?({self.cur})(?!\w)", lambda m: self.money(m[1], m[2]), t)
        if lg == "zh":
            t = re.sub(rf"({_NUM})\s?%", lambda m: r.percent + self.number(m[1]), t)
        elif lg == "ru":
            t = re.sub(rf"({_NUM})\s?%", lambda m: self.measured(m[1], "%", {"%": r.percent}), t)
        else:
            t = re.sub(rf"({_NUM})\s?%", lambda m: f"{self.number(m[1])} {r.percent}", t)
        t = re.sub(rf"({_NUM})\s?({self.unit})(?![\w²³/])", lambda m: self.measured(m[1], m[2], r.units), t)
        t = self._language_numbers(t)

        # Jahre und übrige Zahlen
        if lg in ("hi", "ur", "bn"):
            t = re.sub(r"(?<![\d.,])(1[1-9]\d\d)(?![\d%]|[.,]\d)", lambda m: self.year(int(m[1])), t)
        t = re.sub(_NUM, lambda m: self.number(m[0], self._noun_gender(t[m.end():m.end() + 24])), t)

        for a, b in r.symbols:
            t = t.replace(a, w(b))
        for a, b in _COMMON_SYMBOLS:
            t = t.replace(a, b)
        t = t.replace("/", " " if lg != "zh" else "，").replace("@", at)
        return t

    def _language_dates(self, t: str) -> str:
        lg = self.lang
        if lg == "fr":
            t = re.sub(rf"\b1er(?=\s+(?:{self.month_words})\b)", "premier", t)
        elif lg == "ru":
            def dm(m):
                return self.date(int(m[1]), self.r.months.index(m[2].lower()) + 1, int(m[3]) if m[3] else None) if 1 <= int(m[1]) <= 31 else m[0]

            t = re.sub(rf"(?<!\d)(\d{{1,2}})\s+({self.month_words})(?:\s+(\d{{4}})(?:\s+года)?)?(?!\w)", dm, t, flags=re.I)
            for word, case in (("году", "p"), ("года", "g"), ("годом", "i"), ("год", "n")):
                t = re.sub(rf"(?<!\d)(\d{{4}})[-\s]+{word}(?!\w)", lambda m, c=case, x=word: f"{num2words(int(m[1]), lang='ru', to='ordinal', case=c)} {x}", t)
        elif lg == "zh":
            t = re.sub(r"(\d{4})\s?年", lambda m: digits(m[1], "zh") + "年", t)
        return t

    def _language_numbers(self, t: str) -> str:
        """Ordnungszahlen und römische Jahrhunderte."""
        lg = self.lang
        if lg == "fr":
            t = re.sub(r"\b1(er|re|ère)\b", lambda m: "premier" if m[1] == "er" else "première", t)
            t = re.sub(r"\b(\d{1,4})(?:e|ème|eme)\b", lambda m: num2words(int(m[1]), lang="fr", to="ordinal"), t)
            t = re.sub(r"\b([IVX]+)(?:e|ème)\b", lambda m: _roman(m[1]) and num2words(_roman(m[1]), lang="fr", to="ordinal") or m[0], t)
        elif lg in ("es", "pt"):
            t = re.sub(r"\b(\d{1,3})\.?(º|ª|°(?!\w))", lambda m: _ordinal_ib(int(m[1]), lg, m[2] == "ª"), t)
            t = re.sub(r"\b([Ss](?:iglos?|éculos?))\s+([IVX]+)\b", lambda m: f"{m[1]} {cardinal(_roman(m[2]), lg)}" if _roman(m[2]) else m[0], t)
        elif lg == "ru":
            ends = {"й": ("n", "m"), "ый": ("n", "m"), "ий": ("n", "m"), "я": ("n", "f"), "ая": ("n", "f"), "е": ("n", "n"), "ое": ("n", "n"),
                    "го": ("g", "m"), "ого": ("g", "m"), "му": ("d", "m"), "ому": ("d", "m"), "м": ("p", "m"), "ом": ("p", "m"), "ю": ("a", "f"), "ую": ("a", "f")}
            alt = "|".join(sorted(ends, key=len, reverse=True))
            t = re.sub(rf"(?<!\d)(\d{{1,4}})-({alt})(?!\w)", lambda m: num2words(int(m[1]), lang="ru", to="ordinal", case=ends[m[2]][0], gender=ends[m[2]][1]), t)
            for word, case in (("веке", "p"), ("века", "g"), ("век", "n")):
                t = re.sub(rf"\b([IVX]+)\s+{word}(?!\w)", lambda m, c=case, x=word: f"{num2words(_roman(m[1]), lang='ru', to='ordinal', case=c)} {x}" if _roman(m[1]) else m[0], t)
        elif lg == "zh":
            t = re.sub(r"(?<!\d)2(?=[个位名次年天种本条件张])", "两", t)
        return t


_RU_FEMININE = (r"(?:минут|секунд|недел|тысяч|страниц|строк|книг|глав|част[ьи]|женщин|девочк|девушк|комнат|машин|стран|школ|групп|верси|"
                r"копе|песн|ноч[ьи]|статьи|статья|задач|точк|буква|буквы|строфы|сторон|семьи|семья|компани)")
_AS_MASCULINE = r"(?:^d[ií]as|(?:em|am|om|mm)as|mapas|planetas)$"  # días, problemas, programas, idiomas …
_ROMAN = {"I": 1, "V": 5, "X": 10}


def _roman(s: str) -> int:
    n = 0
    for a, b in zip(s, s[1:] + " "):
        v = _ROMAN[a]
        n += -v if _ROMAN.get(b, 0) > v else v
    return n if 0 < n <= 39 else 0


def _ordinal_ib(n: int, lang: str, fem: bool) -> str:
    w = num2words(n, lang=lang, to="ordinal")
    return " ".join(x[:-1] + "a" if x.endswith("o") else x for x in w.split()) if fem else w


_cache: dict[str, _Normalizer] = {}


def normalize_more(text: str, lang: str) -> str:
    n = _cache.get(lang)
    if n is None:
        n = _cache[lang] = _Normalizer(lang)
    return n(text)


def sentence_end(lang: str) -> str:
    """Satzschlusszeichen, das an Überschriften ohne Satzzeichen gehängt wird."""
    return R[lang].end if lang in R else "."
