from co_extract.models import FIELDS, Reading

TEXT = """CHANGE ORDER NO. 7
Project: Harbor View    Contract No.: HV-118
Date: 03/14/2025
Requested by: Dana Whitfield
Add two fire-rated doors at the stair lobby.
Amount: $18,450.00
Time: 5 days
Status: Approved
"""

GOOD = {
    "project_name": ("Harbor View", "Project: Harbor View"),
    "contract_number": ("HV-118", "Contract No.: HV-118"),
    "change_order_number": ("7", "CHANGE ORDER NO. 7"),
    "date": ("2025-03-14", "Date: 03/14/2025"),
    "requested_by": ("Dana Whitfield", "Requested by: Dana Whitfield"),
    "description": ("Add two fire-rated doors at the stair lobby", "Add two fire-rated doors"),
    "amount": (18450, "Amount: $18,450.00"),
    "schedule_impact_days": (5, "Time: 5 days"),
    "approval_status": ("approved", "Status: Approved"),
}


def reading(**changes) -> Reading:
    fields = {**GOOD, **{k: v for k, v in changes.items() if k in FIELDS}}
    extras = {k: v for k, v in changes.items() if k not in FIELDS}
    data = {name: {"value": value, "quote": quote} for name, (value, quote) in fields.items()}
    return Reading.model_validate({**data, **extras})


class FakeClient:
    def __init__(self, reading, transcript=""):
        self.reading = reading
        self.transcript = transcript
        self.transcribed = 0

    def read(self, text, images):
        return self.reading

    def transcribe(self, image):
        self.transcribed += 1
        return self.transcript
