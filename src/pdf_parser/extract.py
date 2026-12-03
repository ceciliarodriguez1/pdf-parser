"""Get the text from a PDF, with safety checks.

A separate process reads the PDF (see `_worker.py`). This program gives
that process a time limit. A damaged or harmful PDF cannot stop this
program or make it run for a long time.
"""

import json
import subprocess
import sys
from dataclasses import dataclass, field

# A PDF with less text than this is probably a scan (images of pages).
MIN_TEXT_CHARS = 80
TIMEOUT_SECONDS = 60
MAX_REPLY_BYTES = 4 * 1024 * 1024


class ExtractError(Exception):
    pass


@dataclass
class Extracted:
    text: str
    pages: int
    warnings: list[str] = field(default_factory=list)


def _worker_command() -> list[str]:
    # -I: isolated mode. Python ignores the current folder and user settings.
    return [sys.executable, "-I", "-m", "pdf_parser._worker"]


def extract(data: bytes, allow_active_content: bool = False) -> Extracted:
    try:
        done = subprocess.run(
            _worker_command(),
            input=data,
            capture_output=True,
            timeout=TIMEOUT_SECONDS,
        )
    except subprocess.TimeoutExpired as error:
        raise ExtractError(
            f"The PDF took more than {TIMEOUT_SECONDS} seconds to read. "
            "It is possibly damaged or harmful. The program stopped."
        ) from error

    if done.returncode != 0 or len(done.stdout) > MAX_REPLY_BYTES:
        raise ExtractError("The program could not read the PDF. It is possibly damaged or harmful.")
    try:
        reply = json.loads(done.stdout)
    except ValueError as error:
        raise ExtractError("The program could not read the PDF. It is possibly damaged.") from error
    if not reply.get("ok"):
        raise ExtractError(reply.get("error", "The program could not read the PDF."))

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
    return Extracted(text=reply["text"], pages=reply["pages"], warnings=warnings)


def has_enough_text(text: str) -> bool:
    return len(text) >= MIN_TEXT_CHARS
