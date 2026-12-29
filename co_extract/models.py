import json
from datetime import date
from enum import Enum
from pathlib import Path
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

SCHEMA_PATH = Path(__file__).parent.parent / "schema" / "change_order.schema.json"


Confidence = Annotated[float, Field(ge=0, le=1)]


class ApprovalStatus(str, Enum):
    approved = "approved"
    pending = "pending"
    rejected = "rejected"
    void = "void"


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class TextField(Strict):
    value: str | None
    confidence: Confidence


class DateField(Strict):
    value: date | None
    confidence: Confidence


class AmountField(Strict):
    value: float | None = Field(description="Increase is positive, decrease is negative")
    confidence: Confidence


class DaysField(Strict):
    value: int | None = Field(description="Days added are positive, days removed are negative")
    confidence: Confidence


class StatusField(Strict):
    value: ApprovalStatus | None
    confidence: Confidence


class ChangeOrder(Strict):
    project_name: TextField
    contract_number: TextField
    change_order_number: TextField
    date: DateField
    requested_by: TextField
    description: TextField
    amount: AmountField
    schedule_impact_days: DaysField
    approval_status: StatusField
    needs_review: bool


FIELDS = [name for name in ChangeOrder.model_fields if name != "needs_review"]


class TextCandidate(BaseModel):
    value: str | None = None
    quote: str | None = None


class DateCandidate(BaseModel):
    value: date | None = None
    quote: str | None = None


class AmountCandidate(BaseModel):
    value: float | None = Field(default=None, allow_inf_nan=False)
    quote: str | None = None


class DaysCandidate(BaseModel):
    value: int | None = None
    quote: str | None = None


class StatusCandidate(BaseModel):
    value: ApprovalStatus | None = None
    quote: str | None = None


class Reading(BaseModel):
    """One pass of the model over a document."""

    project_name: TextCandidate
    contract_number: TextCandidate
    change_order_number: TextCandidate
    date: DateCandidate
    requested_by: TextCandidate
    description: TextCandidate
    amount: AmountCandidate
    schedule_impact_days: DaysCandidate
    approval_status: StatusCandidate

    contract_amount_before: float | None = None
    contract_amount_after: float | None = None
    completion_before: date | None = None
    completion_after: date | None = None
    contract_date: date | None = None
    signature_missing: bool = False
    line_items: list[float] = []
    conflicts: list[str] = []
    change_order_count: int = 1


def json_schema() -> dict:
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        **ChangeOrder.model_json_schema(),
    }


if __name__ == "__main__":
    SCHEMA_PATH.write_text(json.dumps(json_schema(), indent=2) + "\n", encoding="utf-8")
