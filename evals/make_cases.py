"""Turns some of the text cases into PDFs, one with a text layer and two as crooked scans."""

import io
from pathlib import Path

import pdfplumber
from PIL import ImageFilter
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas

CASES = Path(__file__).parent / "cases"


def text_pdf(text: str) -> bytes:
    buffer = io.BytesIO()
    page = canvas.Canvas(buffer, pagesize=letter, invariant=1)
    page.setFont("Courier", 9)
    for row, line in enumerate(text.splitlines()):
        page.drawString(54, 740 - row * 13, line)
    page.save()
    return buffer.getvalue()


def scanned_pdf(text: str, angle: float) -> bytes:
    with pdfplumber.open(io.BytesIO(text_pdf(text))) as pdf:
        image = pdf.pages[0].to_image(resolution=110).original.convert("L")
    image = image.rotate(angle, fillcolor=245).filter(ImageFilter.GaussianBlur(0.6))
    buffer = io.BytesIO()
    image.save(buffer, "PDF", resolution=110)
    return buffer.getvalue()


def main():
    def source(name):
        return (CASES / f"{name}.txt").read_text(encoding="utf-8")

    (CASES / "21_text_layer.pdf").write_bytes(text_pdf(source("01_clean")))
    (CASES / "22_scan.pdf").write_bytes(scanned_pdf(source("02_credit"), 1.2))
    (CASES / "23_scan_table.pdf").write_bytes(scanned_pdf(source("05_table"), -1.8))


if __name__ == "__main__":
    main()
