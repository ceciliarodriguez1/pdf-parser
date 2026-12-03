"""Get the text from a PDF."""

import io

from pypdf import PdfReader
from pypdf.errors import PyPdfError

# A PDF with less text than this is probably a scan (images of pages).
MIN_TEXT_CHARS = 80


class ExtractError(Exception):
    pass


def extract_text(data: bytes) -> str:
    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted and not reader.decrypt(""):
            raise ExtractError("The PDF has a password.")
        pages = [page.extract_text() or "" for page in reader.pages]
    except PyPdfError as error:
        raise ExtractError(f"Cannot read the PDF: {error}") from error
    return "\n\n".join(page.strip() for page in pages).strip()


def has_enough_text(text: str) -> bool:
    return len(text) >= MIN_TEXT_CHARS
