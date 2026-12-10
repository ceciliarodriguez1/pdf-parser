"""Get the text from a PDF, with safety checks.

A separate process reads the PDF (see `_worker.py`). This program gives
that process a time limit. A damaged or harmful PDF cannot stop this
program or make it run for a long time.
"""

import base64
import json
import subprocess
import sys
from dataclasses import dataclass, field

# A PDF with less text than this has no readable content.
MIN_TEXT_CHARS = 80
TIMEOUT_SECONDS = 60
MAX_REPLY_BYTES = 4 * 1024 * 1024
# The small PDFs for the scan step can be as large as the PDF (base64 text).
MAX_SPLIT_REPLY_BYTES = 90 * 1024 * 1024


class ExtractError(Exception):
    pass


@dataclass
class Extracted:
    text: str
    pages: int
    warnings: list[str] = field(default_factory=list)
    # The text of each page that the program read. A scanned page has "".
    page_texts: list[str] = field(default_factory=list)
    # The numbers of the scanned pages (the first page is 0).
    scan_pages: list[int] = field(default_factory=list)
    # Pages that are a picture with a hidden OCR text layer. The text is in page_texts.
    hybrid_pages: list[int] = field(default_factory=list)
    # The hybrid pages whose hidden text has typical OCR mistakes.
    suspect_pages: list[int] = field(default_factory=list)


def _worker_command() -> list[str]:
    # -I: isolated mode. Python ignores the current folder and user settings.
    return [sys.executable, "-I", "-m", "pdf_parser._worker"]


def _call_worker(data: bytes, *args: str, max_reply: int = MAX_REPLY_BYTES) -> dict:
    try:
        done = subprocess.run(
            [*_worker_command(), *args],
            input=data,
            capture_output=True,
            timeout=TIMEOUT_SECONDS,
        )
    except subprocess.TimeoutExpired as error:
        raise ExtractError(
            f"The PDF took more than {TIMEOUT_SECONDS} seconds to read. "
            "It is possibly damaged or harmful. The program stopped."
        ) from error

    if done.returncode != 0 or len(done.stdout) > max_reply:
        raise ExtractError("The program could not read the PDF. It is possibly damaged or harmful.")
    try:
        reply = json.loads(done.stdout)
    except ValueError as error:
        raise ExtractError("The program could not read the PDF. It is possibly damaged.") from error
    if not reply.get("ok"):
        raise ExtractError(reply.get("error", "The program could not read the PDF."))
    return reply


def split_pages(data: bytes, groups: list[list[int]]) -> list[bytes]:
    """Make one small PDF for each group of page numbers (the first page is 0).

    The separate process makes the small PDFs. They keep only the page content.
    """
    reply = _call_worker(data, "split", json.dumps(groups), max_reply=MAX_SPLIT_REPLY_BYTES)
    try:
        chunks = [base64.b64decode(item, validate=True) for item in reply["chunks"]]
    except (KeyError, TypeError, ValueError) as error:
        raise ExtractError("The program could not split the PDF.") from error
    if len(chunks) != len(groups):
        raise ExtractError("The program could not split the PDF.")
    return chunks


def extract(data: bytes, allow_active_content: bool = False) -> Extracted:
    reply = _call_worker(data)

    warnings: list[str] = []
    active = reply.get("active") or []
    if active:
        found = ", ".join(active)
        if not allow_active_content:
            raise ExtractError(
                f"Refused: the PDF contains {found}. A recipe PDF does not need this. "
                "Do not open this PDF in a PDF viewer unless you trust its source. "
                "To read it anyway, add --allow-active-content. "
                "This program never runs the content."
            )
        warnings.append(f"The PDF contains {found}. The program did not run this content.")
    if reply.get("cut"):
        warnings.append("The PDF has a large quantity of text. The program used only the first part.")
    return Extracted(
        text=reply["text"],
        pages=reply["pages"],
        warnings=warnings,
        page_texts=list(reply.get("page_texts", [])),
        scan_pages=list(reply.get("scan_pages", [])),
        hybrid_pages=list(reply.get("hybrid_pages", [])),
        suspect_pages=list(reply.get("suspect_pages", [])),
    )


def has_enough_text(text: str) -> bool:
    return len(text) >= MIN_TEXT_CHARS
