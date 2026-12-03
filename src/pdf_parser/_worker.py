"""Read one PDF in a separate process.

The main program starts this module, sends the PDF on standard input and
reads one JSON reply. If the PDF makes this process stop or run for too
long, the main program ends this process and stays safe.

This module reads the PDF as data only. It does not run scripts, open
attached files or start programs that the PDF contains.
"""

import io
import json
import sys

MAX_PAGES = 100
MAX_TEXT_CHARS = 200_000
MAX_OBJECTS = 200_000
MAX_DEPTH = 25
MEMORY_LIMIT_BYTES = 2 * 1024**3

# Parts of a PDF that can run code or carry other files.
ACTIVE_KEYS = {
    "/JS": "a script (JavaScript)",
    "/JavaScript": "a script (JavaScript)",
    "/EmbeddedFiles": "an attached file",
    "/EF": "an attached file",
    "/RichMedia": "rich media (for example Flash)",
    "/Launch": "an action that starts a program",
}
ACTIVE_ACTIONS = {
    "/JavaScript": "a script (JavaScript)",
    "/Launch": "an action that starts a program",
    "/ImportData": "an action that imports data",
    "/SubmitForm": "an action that sends data to a website",
}
RAW_TOKENS = {
    b"/JavaScript": "a script (JavaScript)",
    b"/Launch": "an action that starts a program",
    b"/EmbeddedFile": "an attached file",
}


def _limit_memory() -> None:
    """Set a memory limit. Some systems (for example macOS) ignore this limit."""
    try:
        import resource

        resource.setrlimit(resource.RLIMIT_AS, (MEMORY_LIMIT_BYTES, MEMORY_LIMIT_BYTES))
    except Exception:
        pass


def _scan(value, found: set[str], depth: int = 0) -> None:
    """Look for active content in one object. Do not follow references."""
    if depth > MAX_DEPTH:
        return
    if isinstance(value, dict):
        for key, child in dict.items(value):
            if key in ACTIVE_KEYS:
                found.add(ACTIVE_KEYS[key])
            if key == "/S" and str(child) in ACTIVE_ACTIONS:
                found.add(ACTIVE_ACTIONS[str(child)])
            if key == "/Type" and str(child) == "/EmbeddedFile":
                found.add("an attached file")
            _scan(child, found, depth + 1)
    elif isinstance(value, (list, tuple)):
        for child in list.__iter__(value) if isinstance(value, list) else value:
            _scan(child, found, depth + 1)


def find_active_content(reader, data: bytes) -> list[str]:
    from pypdf.generic import IndirectObject

    found = {label for token, label in RAW_TOKENS.items() if token in data}
    try:
        size = int(reader.trailer.get("/Size", 0))
    except Exception:
        size = 0
    for number in range(1, min(size, MAX_OBJECTS)):
        try:
            _scan(reader.get_object(IndirectObject(number, 0, reader)), found)
        except Exception:
            continue
    return sorted(found)


def read(data: bytes) -> dict:
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(data))
    if reader.is_encrypted and not reader.decrypt(""):
        return {
            "ok": False,
            "error": "Refused: the PDF is encrypted and needs a password. "
            "The program cannot read or check its content.",
        }

    page_count = len(reader.pages)
    if page_count == 0:
        return {"ok": False, "error": "The PDF has no pages."}
    if page_count > MAX_PAGES:
        return {
            "ok": False,
            "error": f"The PDF has {page_count} pages. The limit is {MAX_PAGES} pages.",
        }

    active = find_active_content(reader, data)

    parts: list[str] = []
    total = 0
    cut = False
    for page in reader.pages:
        text = (page.extract_text() or "").strip()
        if total + len(text) > MAX_TEXT_CHARS:
            parts.append(text[: MAX_TEXT_CHARS - total])
            cut = True
            break
        parts.append(text)
        total += len(text)
    return {
        "ok": True,
        "text": "\n\n".join(parts).strip(),
        "pages": page_count,
        "active": active,
        "cut": cut,
    }


def main() -> int:
    _limit_memory()
    data = sys.stdin.buffer.read()
    try:
        reply = read(data)
    except MemoryError:
        reply = {"ok": False, "error": "The PDF needs too much memory."}
    except RecursionError:
        reply = {"ok": False, "error": "The PDF is damaged: its structure is too deep."}
    except Exception as error:  # A damaged PDF can cause many types of error.
        reply = {"ok": False, "error": f"The PDF is damaged or not valid ({type(error).__name__})."}
    sys.stdout.write(json.dumps(reply))
    return 0


if __name__ == "__main__":
    sys.exit(main())
