import base64
import io
import sys
from dataclasses import dataclass, field
from pathlib import Path

import pdfplumber

MAX_PAGES = 15
MIN_PAGE_CHARS = 40
RENDER_DPI = 150


@dataclass
class Document:
    text: str
    images: list[str] = field(default_factory=list)
    scanned_pages: list[int] = field(default_factory=list)
    truncated: bool = False


def load(path: str) -> Document:
    if path == "-":
        return from_text(sys.stdin.buffer.read())
    data = Path(path).read_bytes()
    if data[:1024].lstrip().startswith(b"%PDF"):
        return from_pdf(data)
    return from_text(data)


def from_text(data: bytes) -> Document:
    if b"\x00" in data[:1024] and not data.startswith((b"\xff\xfe", b"\xfe\xff")):
        raise ValueError("unsupported file type, expected a PDF or plain text")
    text = decode(data).strip()
    if not text:
        raise ValueError("document is empty")
    return Document(text=text)


def decode(data: bytes) -> str:
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="replace")


def from_pdf(data: bytes) -> Document:
    texts, images, scanned = [], [], []
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        for index, page in enumerate(pdf.pages[:MAX_PAGES]):
            text = (page.extract_text(layout=True) or "").strip()
            if len("".join(text.split())) < MIN_PAGE_CHARS:
                scanned.append(index)
            texts.append(text)
            images.append(render(page))
        truncated = len(pdf.pages) > MAX_PAGES
    return Document("\n\n".join(texts), images, scanned, truncated)


def render(page) -> str:
    buffer = io.BytesIO()
    page.to_image(resolution=RENDER_DPI).original.convert("RGB").save(buffer, "JPEG", quality=85)
    return "data:image/jpeg;base64," + base64.b64encode(buffer.getvalue()).decode()
