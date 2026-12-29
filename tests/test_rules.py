from datetime import date

import pytest

from co_extract.document import Document
from co_extract.models import FIELDS
from co_extract.rules import check

from .helpers import TEXT, reading


def messages(text=TEXT, **changes):
    r = reading(**changes)
    values = {f: getattr(r, f).value for f in FIELDS}
    quotes = {f: getattr(r, f).quote for f in FIELDS}
    return [i.message for i in check(values, quotes, r, Document(text), today=date(2026, 1, 1))]


def test_consistent_order_passes():
    assert messages(
        contract_amount_before=100_000,
        contract_amount_after=118_450,
        completion_before="2025-06-01",
        completion_after="2025-06-06",
        line_items=[20_000, -1_550],
    ) == []


@pytest.mark.parametrize(
    "changes, expected",
    [
        ({"contract_amount_before": 100_000, "contract_amount_after": 120_000}, "price before"),
        ({"line_items": [10_000, 5_000]}, "line items"),
        ({"completion_before": "2025-06-01", "completion_after": "2025-06-20"}, "completion dates"),
        ({"date": ("2031-01-01", "x")}, "future"),
        ({"amount": (5e8, "x")}, "implausibly large"),
        ({"schedule_impact_days": (4000, "x")}, "implausibly large"),
        ({"amount": (500, "credit of $500")}, "reads like a decrease"),
        ({"amount": (500, "($500.00)")}, "reads like a decrease"),
        ({"amount": (-18450, "Amount: $18,450.00")}, "nothing in the document says decrease"),
        ({"amount": (None, None)}, "amount is missing"),
        ({"contract_number": ("7", "x")}, "identical"),
        ({"date": (None, None)}, "has no date"),
        ({"contract_date": "2025-11-06"}, "before the contract"),
        ({"signature_missing": True}, "signature is blank"),
        ({"change_order_count": 2}, "more than one"),
        ({"change_order_count": 0}, "not look like"),
    ],
)
def test_problem_is_reported(changes, expected):
    assert any(expected in message for message in messages(**changes))


def test_amount_written_out_in_words_is_not_a_decrease():
    assert messages(amount=(500, "five hundred dollars\n($500.00)")) == []


def test_working_days_are_not_compared_with_calendar_dates():
    assert messages(
        schedule_impact_days=(5, "5 working days"),
        completion_before="2025-06-02",
        completion_after="2025-06-09",
    ) == []


def test_day_first_documents_make_short_dates_ambiguous():
    found = messages("Date: 05/03/2025, instructed 28/02/2025", date=("2025-05-03", "05/03/2025"))
    assert "date is ambiguous, other dates here are day first" in found
