"""Checks on the extracted values that go beyond their types."""

import re
from dataclasses import dataclass
from datetime import date, timedelta

from .document import Document
from .models import Reading

MAX_AMOUNT = 100_000_000
MAX_DAYS = 730
KEY_FIELDS = ("project_name", "change_order_number", "amount")

DECREASE = r"\b(credit|deduct\w*|decrease\w*|reduc\w+|savings?|less)\b|(?<!dollars\s)(?<!dollars)\(\s*\$?\s*\d[\d,.]*\s*\)|(?<!\w)[-\u2212]\s?\$?\d"


@dataclass(frozen=True)
class Issue:
    message: str
    fields: tuple[str, ...] = ()


def check(values: dict, quotes: dict, reading: Reading, doc: Document, today: date | None = None) -> list[Issue]:
    today = today or date.today()
    return [
        *check_document(reading, doc),
        *check_missing(values),
        *check_ranges(values, today),
        *check_sign(values, quotes, doc),
        *check_price(values, reading),
        *check_schedule(values, quotes, reading),
        *check_identity(values),
        *check_date_order(values, quotes, doc),
        *check_contract_date(values, reading),
        *check_signatures(values, reading),
    ]


def check_document(reading, doc):
    if doc.truncated:
        yield Issue("document is longer than the page limit, the rest was not read")
    if reading.change_order_count == 0:
        yield Issue("document does not look like a change order")
    if reading.change_order_count > 1:
        yield Issue("document contains more than one change order")


def check_missing(values):
    for field in KEY_FIELDS:
        if values[field] is None:
            yield Issue(f"{field} is missing")


def check_ranges(values, today):
    signed_on, amount, days = values["date"], values["amount"], values["schedule_impact_days"]
    if signed_on and not date(1990, 1, 1) <= signed_on <= today + timedelta(days=1):
        yield Issue("date is in the future or implausibly old", ("date",))
    if amount is not None and abs(amount) > MAX_AMOUNT:
        yield Issue("amount is implausibly large", ("amount",))
    if days is not None and abs(days) > MAX_DAYS:
        yield Issue("schedule impact is implausibly large", ("schedule_impact_days",))


def check_sign(values, quotes, doc):
    amount = values["amount"]
    if not amount:
        return
    if amount > 0 and re.search(DECREASE, quotes["amount"] or "", re.I):
        yield Issue("amount is positive but its quote reads like a decrease", ("amount",))
    if amount < 0 and not re.search(DECREASE, doc.text, re.I):
        yield Issue("amount is negative but nothing in the document says decrease", ("amount",))


def check_price(values, reading):
    amount = values["amount"]
    if amount is None:
        return
    before, after = reading.contract_amount_before, reading.contract_amount_after
    if before is not None and after is not None and abs(before + amount - after) > 1:
        yield Issue("contract price before + amount does not equal price after", ("amount",))
    if before and amount < -before:
        yield Issue("decrease is larger than the contract price", ("amount",))
    if len(reading.line_items) > 1 and abs(sum(reading.line_items) - amount) > 1:
        yield Issue("line items do not add up to the amount", ("amount",))


def check_schedule(values, quotes, reading):
    days = values["schedule_impact_days"]
    before, after = reading.completion_before, reading.completion_after
    if days is None or not before or not after:
        return
    # completion dates move in calendar days, so working days cannot be compared
    if re.search(r"\b(working|business)\b", quotes["schedule_impact_days"] or "", re.I):
        return
    if (after - before).days != days:
        yield Issue("completion dates do not match the schedule impact", ("schedule_impact_days",))


def check_identity(values):
    contract, number = values["contract_number"], values["change_order_number"]
    if contract and contract == number:
        yield Issue(
            "contract and change order numbers are identical",
            ("contract_number", "change_order_number"),
        )
    if values["approval_status"] == "approved" and values["date"] is None:
        yield Issue("approved change order has no date")
    if not values["amount"] and not values["schedule_impact_days"] and not values["description"]:
        yield Issue("no change to price, schedule or scope was found")


def check_date_order(values, quotes, doc):
    numeric = r"\b(\d{1,2})[/.](\d{1,2})[/.]\d{2,4}\b"
    quoted = re.search(numeric, quotes["date"] or "")
    if not values["date"] or not quoted or max(map(int, quoted.groups())) > 12:
        return
    if any(int(first) > 12 for first, _ in re.findall(numeric, doc.text)):
        yield Issue("date is ambiguous, other dates here are day first", ("date",))


def check_contract_date(values, reading):
    if values["date"] and reading.contract_date and values["date"] < reading.contract_date:
        yield Issue("change order is dated before the contract", ("date",))


def check_signatures(values, reading):
    if values["approval_status"] == "approved" and reading.signature_missing:
        yield Issue("marked approved but a required signature is blank", ("approval_status",))
