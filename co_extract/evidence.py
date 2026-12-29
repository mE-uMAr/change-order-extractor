"""Checks whether an extracted value is backed by the document text."""

import re
from datetime import date, datetime

SUPPORTED = 1.0
QUOTE_ONLY = 0.5
UNSUPPORTED = 0.2
MAYBE_MISSED = 0.4

NUMBER_WORDS = {
    word: number
    for number, word in enumerate(
        "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen "
        "fifteen sixteen seventeen eighteen nineteen twenty".split()
    )
} | {"thirty": 30, "forty": 40, "sixty": 60, "ninety": 90}

STATUS_WORDS = {
    "approved": r"(?<!not )(?<!not yet )\b(approved|accepted|executed|authorized|signed|ok|okay)\b|/s/|\[x\]",
    "pending": r"\b(pending|awaiting|waiting|draft|submitted|under review|proposed|not valid until|not (yet )?approved)\b",
    "rejected": r"\b(rejected|denied|declined|disapproved|not approved)\b",
    "void": r"\b(void|voided|cancell?ed|withdrawn|superseded)\b",
}

# signs that a field reported as missing may be there after all
HINTS = {
    "project_name": r"\bproject( name| title)?[ \t]*:[ \t]*[a-z0-9]",
    "contract_number": r"\bcontract[ \t]*(no\b\.?|number|num\b\.?|#)?[ \t]*[:#]?[ \t]*[a-z-]*\d",
    "change_order_number": r"\bchange order[ \t]*(no\b\.?|number|#)?[ \t]*[:#]?[ \t]*[a-z-]*\d",
    "date": r"\bdate[ \t]*:[ \t]*[a-z]*[ \t]*\d",
    "approval_status": r"\bstatus[ \t]*:[ \t]*[a-z]",
    "requested_by": r"\b(requested|initiated|submitted) by[ \t]*:?[ \t]*[a-z]",
    "amount": r"\$[ \t]*\d",
    "schedule_impact_days": r"\b\d+[ \t]*(calendar |working |business )?days?\b",
}

NO_CHANGE = r"\b(no|none|zero|not|without|unchanged|n/c|nil)\b"
MONTHS = "jan feb mar apr may jun jul aug sep oct nov dec".split()


def squash(text: str) -> str:
    return re.sub(r"[\W_]+", "", text.lower())


def words(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", text.lower()))


def coverage(part: str, whole: str) -> float:
    needed = words(part)
    return len(needed & words(whole)) / len(needed) if needed else 0.0


def support(field: str, value, quote: str | None, text: str) -> float:
    if value is None:
        hint = HINTS.get(field)
        return MAYBE_MISSED if hint and re.search(hint, text, re.I) else SUPPORTED
    if not quote or not quote_in_text(quote, text):
        return UNSUPPORTED
    return SUPPORTED if proves(field, value, quote, text) else QUOTE_ONLY


def quote_in_text(quote: str, text: str) -> bool:
    squashed = squash(quote)
    # columns can be interleaved in PDF text, so fall back to word coverage
    return bool(squashed) and (squashed in squash(text) or coverage(quote, text) >= 0.9)


def proves(field: str, value, quote: str, text: str) -> bool:
    if field == "amount":
        if value == 0 and re.search(NO_CHANGE, quote, re.I):
            return True
        return any(abs(abs(value) - number) < 0.01 for number in money_in(quote))
    if field == "schedule_impact_days":
        if value == 0 and re.search(NO_CHANGE, quote, re.I):
            return True
        return abs(value) in days_in(quote)
    if field == "date":
        return value in dates_in(quote)
    if field == "approval_status":
        return bool(re.search(STATUS_WORDS[value], quote, re.I))
    if field == "description":
        return coverage(value, text) >= 0.6
    return squash(value) in squash(quote)


def money_in(text: str) -> list[float]:
    found = []
    for digits, suffix in re.findall(r"(\d[\d,]*(?:\.\d+)?)\s?([km]\b)?", text, re.I):
        scale = {"k": 1_000, "m": 1_000_000}.get(suffix.lower(), 1)
        found.append(float(digits.replace(",", "")) * scale)
    return found


def days_in(text: str) -> set[int]:
    lowered = text.lower()
    numbers = {int(n) for n in re.findall(r"\d+", lowered)}
    numbers |= {NUMBER_WORDS[w] for w in re.findall(r"[a-z]+", lowered) if w in NUMBER_WORDS}
    if re.search(r"\b(weeks?|wks?)\b", lowered):
        numbers |= {n * 7 for n in numbers}
    return numbers


def dates_in(text: str) -> set[date]:
    found = set()
    text = re.sub(r"(?<=[\d/.-])[ \t]+(?=[/.-])|(?<=[/.-])[ \t]+(?=\d)", "", text)
    for y, m, d in re.findall(r"\b(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})\b", text):
        found.add(make_date(y, m, d))
    for a, b, y in re.findall(r"\b(\d{1,2})[-/.](\d{1,2})[-/.](\d{4}|\d{2})\b", text):
        found |= {make_date(y, a, b), make_date(y, b, a)}
    month = r"([a-z]{3})[a-z]*\.?"
    for m, d, y in re.findall(rf"\b{month}\s*(\d{{1,2}})(?:st|nd|rd|th)?,?\s+(\d{{4}})", text, re.I):
        found.add(make_date(y, month_number(m), d))
    for d, m, y in re.findall(rf"\b(\d{{1,2}})(?:st|nd|rd|th)?[\s-]+(?:day of )?{month},?[\s-]+(\d{{4}})", text, re.I):
        found.add(make_date(y, month_number(m), d))
    return found - {None}


def month_number(name: str) -> int:
    return MONTHS.index(name.lower()) + 1 if name.lower() in MONTHS else 0


def make_date(year, month, day) -> date | None:
    year = int(year) + (2000 if len(str(year)) == 2 else 0)
    try:
        return datetime(year, int(month), int(day)).date()
    except ValueError:
        return None
