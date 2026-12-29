from datetime import date

import pytest

from co_extract.evidence import MAYBE_MISSED, QUOTE_ONLY, SUPPORTED, UNSUPPORTED, support

from .helpers import TEXT


@pytest.mark.parametrize(
    "field, value, quote",
    [
        ("amount", -32175.0, "NET CHANGE: ($32,175.00)"),
        ("amount", 61500.0, "goes up by $61.5k"),
        ("amount", 0.0, "at no cost to the owner"),
        ("schedule_impact_days", 14, "moves out two weeks"),
        ("schedule_impact_days", -3, "decreased by 3 days"),
        ("schedule_impact_days", 0, "Time: unchanged"),
        ("date", date(2025, 3, 14), "March 14th, 2025"),
        ("date", date(2025, 3, 14), "14 Mar 2025"),
        ("date", date(2025, 3, 14), "3/14/25"),
        ("date", date(2025, 3, 14), "3 / 14/ 2025"),
        ("approval_status", "approved", "/s/ R. Okafor"),
        ("approval_status", "pending", "not yet approved"),
        ("approval_status", "pending", "NOT VALID UNTIL SIGNED BY THE OWNER"),
        ("change_order_number", "CO-014", "CHANGE ORDER CO 014"),
    ],
)
def test_value_backed_by_quote(field, value, quote):
    assert support(field, value, quote, quote) == SUPPORTED


@pytest.mark.parametrize(
    "field, value, quote",
    [
        ("amount", 18540.0, "Amount: $18,450.00"),
        ("date", date(2025, 3, 15), "Date: 03/14/2025"),
        ("approval_status", "rejected", "Status: Approved"),
        ("project_name", "Harbor View Tower", "Project: Harbor View"),
    ],
)
def test_real_quote_that_does_not_prove_the_value(field, value, quote):
    assert support(field, value, quote, TEXT) == QUOTE_ONLY


def test_not_approved_is_not_approval():
    assert support("approval_status", "approved", "not yet approved", "not yet approved") == QUOTE_ONLY


def test_invented_quote():
    assert support("amount", 99000.0, "Total due $99,000.00", TEXT) == UNSUPPORTED


def test_null_is_trusted_only_when_nothing_looks_missed():
    assert support("contract_number", None, None, TEXT) == MAYBE_MISSED
    assert support("contract_number", None, None, "Contract Number: ________") == SUPPORTED
