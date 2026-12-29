import json

import jsonschema
import pytest

from co_extract.document import Document
from co_extract.models import FIELDS, SCHEMA_PATH, json_schema
from co_extract.pipeline import READS, SCANNED_CEILING, combine, extract

from .helpers import TEXT, FakeClient, reading


def test_clean_document():
    result, issues = extract(Document(TEXT), FakeClient(reading()))
    assert issues == []
    assert not result.needs_review
    assert result.amount.value == 18450
    assert all(getattr(result, field).confidence > 0.9 for field in FIELDS)


def test_majority_wins_but_costs_confidence():
    readings = [reading(), reading(amount=(99, "Amount: $18,450.00")), reading()]
    result, _ = combine(readings, Document(TEXT))
    assert result.amount.value == 18450
    assert result.amount.confidence == 0.67
    assert result.needs_review


def test_hallucinated_value_is_flagged():
    made_up = reading(amount=(95000, "Amount: $95,000.00"))
    result, _ = combine([made_up] * 3, Document(TEXT))
    assert result.amount.confidence <= 0.2
    assert result.needs_review


def test_missing_field_stays_null():
    text = TEXT.replace("Contract No.: HV-118", "")
    result, _ = combine([reading(contract_number=(None, None))] * 3, Document(text))
    assert result.contract_number.value is None
    assert result.contract_number.confidence > 0.9
    assert not result.needs_review


def test_figure_skipped_by_one_read_still_reaches_the_rules():
    figures = {"contract_amount_before": 100_000, "contract_amount_after": 200_000}
    result, _ = combine([reading(), reading(**figures), reading()], Document(TEXT))
    assert result.amount.confidence == 0.5


def test_contradiction_caps_confidence():
    result, _ = combine([reading(conflicts=["amount"])] * 3, Document(TEXT))
    assert result.amount.confidence == 0.5
    assert result.needs_review


def test_scans_are_transcribed_and_capped():
    client = FakeClient(reading(), transcript=TEXT)
    result, _ = extract(Document("", images=["page"], scanned_pages=[0]), client)
    assert client.transcribed == READS
    assert result.amount.confidence == SCANNED_CEILING


def test_misread_digit_in_one_transcript_lowers_confidence():
    wrong = TEXT.replace("18,450", "13,450")
    readings = [reading(), reading(amount=(13450, "Amount: $13,450.00")), reading()]
    doc = Document("", scanned_pages=[0])
    result, _ = combine(readings, doc, [TEXT, wrong, TEXT])
    assert result.amount.value == 18450
    assert result.needs_review


def test_published_schema_is_current():
    assert json.loads(SCHEMA_PATH.read_text(encoding="utf-8")) == json_schema()


def test_output_matches_schema():
    result, _ = combine([reading(amount=(None, None))] * 3, Document(TEXT))
    output = json.loads(result.model_dump_json())
    validator = jsonschema.Draft202012Validator(json_schema())
    validator.validate(output)
    assert set(output) == {*FIELDS, "needs_review"}

    with pytest.raises(jsonschema.ValidationError):
        validator.validate({**output, "amount": {"value": "a lot", "confidence": 2}})


@pytest.mark.parametrize("path", sorted(SCHEMA_PATH.parent.parent.glob("outputs/*.json")), ids=lambda p: p.name)
def test_committed_outputs_match_schema(path):
    jsonschema.validate(json.loads(path.read_text(encoding="utf-8")), json_schema())
