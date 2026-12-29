"""Read-only checks of numeric translations and visual retrieval conditions."""
import re
import unicodedata
from collections import Counter
from decimal import Decimal


_NUMBER = r"(?<![\d.])(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?"
_PERCENT_UNIT = r"(?:%|per\s*cent\b)"
_PERCENT = re.compile(rf"({_NUMBER})\s*{_PERCENT_UNIT}")
_SHARED_PERCENT = re.compile(rf"({_NUMBER})\s*(?:to\b|至|到|[-–—])\s*{_NUMBER}\s*{_PERCENT_UNIT}")
_ZH_SCALE = {"万": 4, "百万": 6, "千万": 7, "亿": 8, "十亿": 9, "百亿": 10,
             "千亿": 11, "万亿": 12, "百万亿": 14, "千万亿": 15}
_EN_SCALE = {"thousand": 3, "million": 6, "billion": 9, "trillion": 12, "quadrillion": 15}
_ZH_AMOUNT = re.compile(rf"({_NUMBER})\s*({'|'.join(sorted(_ZH_SCALE, key=len, reverse=True))})")
# Attributive and suspended compounds include “2.7-billion-parameter”
# and “1.3-billion- and 2.7-billion-parameter”.
_EN_SCALE_SUFFIX = rf"(?:\s*|[-‐])({'|'.join(_EN_SCALE)})\b"
_EN_AMOUNT = re.compile(
    rf"({_NUMBER})(?:{_EN_SCALE_SUFFIX}|(?:e|\s*[×x*]\s*10\s*\^\s*)\+?(\d{{1,2}}))?"
)
_SHARED_UNIT = re.compile(
    rf"({_NUMBER})\s*(?:to|[-–—])\s*{_NUMBER}{_EN_SCALE_SUFFIX}"
)


def _number(value):
    return Decimal(value.replace(",", ""))


def _retrieval_errors(zh, en):
    # Exclude code links, titles and unrelated results on the same dataset.
    if "neuroplato" not in zh or "检索" not in zh or "脑电" not in zh:
        return []
    errors = []
    if re.search(r"\b(?:brain[ -]?wave|eeg)[ -]+images?\b", en):
        errors.append("NeuroPlato: EEG is the query signal, not the images being retrieved")
    if re.search(r"200\s*张候选", zh) and not re.search(
        r"\b(?:200|two hundred)[ -]+(?:way|(?:possible |candidate |test |different )?"
        r"(?:candidates?|images?|pictures?|photos?|choices?|options?))\b", en
    ):
        errors.append("NeuroPlato: missing 200 image candidates")
    if "单次" in zh and not (
        re.search(r"\b(?:eeg|electroencephal\w*|brain[ -]?wave\w*)\b", en)
        and re.search(r"\b(?:single|one)[ -]+(?:trial|eeg|recording|presentation|viewing|brain[ -]?wave)", en)
        and re.search(r"\b(?:retriev|identif|select|match|pick|choos|rank|search|find|chose|found)\w*", en)
    ):
        errors.append("NeuroPlato: missing single-trial EEG image retrieval")
    if "平均" in zh and "多次" in zh and not (
        re.search(r"\b(?:averag\w*|mean)\b", en)
        and re.search(r"\b(?:repeat\w*|repetit\w*|multiple|several|many|across trials)\b", en)
        and re.search(r"\b(?:same|each|identical|per)[ -]+(?:image|picture|photo|stimulus)\b", en)
    ):
        errors.append("NeuroPlato: missing averaging across repetitions of the same image")
    # In this comparison the percentages refer to two distinct protocols.
    if [_number(n) for n in _PERCENT.findall(en)] == [Decimal("96.3"), Decimal("34")]:
        single = re.search(r"\b(?:single|one)[ -]", en)
        average = re.search(r"\b(?:averag\w*|mean)\b", en)
        if single and average and single.start() < average.start() and zh.find("34") < zh.find("96.3"):
            errors.append("NeuroPlato: single-trial and repetition-averaged rates reversed")
    return errors


def validate_pair(zh: str, en: str) -> list[str]:
    """Return review reasons. Never change the source or generate a translation."""
    zh, en = (unicodedata.normalize("NFKC", s).casefold() for s in (zh, en))
    errors = []
    expected = Counter(_number(n) for n in _PERCENT.findall(zh))
    actual = Counter(_number(n) for n in _PERCENT.findall(en))
    # A range such as “98–100%” uses the same unit at both endpoints.
    expected.update(_number(n) for n in _SHARED_PERCENT.findall(zh))
    actual.update(_number(n) for n in _SHARED_PERCENT.findall(en))
    # An idiom may be translated numerically or left in words.
    for digit in re.findall(r"([一二三四五六七八九])成半", zh):
        rate = Decimal("零一二三四五六七八九".index(digit) * 10 + 5)
        if actual[rate] > expected[rate]:
            expected[rate] += 1
        elif actual[rate / 10] > expected[rate / 10]:
            errors.append(f"Percentage scale changed: expected {rate}%")
    if expected and expected != actual and not errors:
        errors.append("Percentage values or counts changed")
    amounts = Counter(_number(n).scaleb(_ZH_SCALE[unit]) for n, unit in _ZH_AMOUNT.findall(zh))
    if amounts:
        converted = Counter(_number(n).scaleb(_EN_SCALE.get(unit, int(power or 0)))
                            for n, unit, power in _EN_AMOUNT.findall(en))
        # The first endpoint of “30 to 35 million” inherits the second unit.
        converted.update(_number(n).scaleb(_EN_SCALE[unit]) for n, unit in _SHARED_UNIT.findall(en))
        for missing in amounts - converted:
            errors.append(f"Missing or rescaled amount: {missing:f}")
    return errors + _retrieval_errors(zh, en)
