import io

import pytest
from reportlab.pdfgen import canvas

from co_extract.document import from_pdf, from_text
from co_extract.llm import strip_fence
from evals.make_cases import scanned_pdf, text_pdf

from .helpers import TEXT


def test_pdf_with_text_layer():
    doc = from_pdf(text_pdf(TEXT))
    assert "$18,450.00" in doc.text
    assert doc.scanned_pages == []
    assert len(doc.images) == 1


def test_filled_form_fields_are_read():
    buffer = io.BytesIO()
    page = canvas.Canvas(buffer)
    page.drawString(50, 700, "Change order form with one text field for the amount:")
    page.acroForm.textfield(value="$1,097.27", x=50, y=650, width=150, height=20)
    page.save()
    assert "$1,097.27" in from_pdf(buffer.getvalue()).text


def test_scanned_pdf():
    doc = from_pdf(scanned_pdf(TEXT, 1.5))
    assert doc.scanned_pages == [0]
    assert doc.images[0].startswith("data:image/jpeg;base64,")


def test_text_encodings():
    assert from_text("Café – $5".encode("cp1252")).text == "Café – $5"
    assert from_text("Café".encode("utf-16")).text == "Café"


@pytest.mark.parametrize("data", [b"  \n ", b"PK\x03\x04\x00\x00"])
def test_unusable_input(data):
    with pytest.raises(ValueError):
        from_text(data)


def test_strip_fence():
    assert strip_fence('```json\n{"a": 1}\n```') == '{"a": 1}'
