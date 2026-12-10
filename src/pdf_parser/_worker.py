"""Read one PDF in a separate process.

The main program starts this module, sends the PDF on standard input and
reads one JSON reply. If the PDF makes this process stop or run for too
long, the main program ends this process and stays safe.

This module reads the PDF as data only. It does not run scripts, open
attached files or start programs that the PDF contains.
"""

import io
import json
import re
import sys

MAX_PAGES = 100
MAX_TEXT_CHARS = 200_000
# A page with less text than this is a scan (or a page with only a picture).
MIN_PAGE_CHARS = 20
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
    scan_pages: list[int] = []
    hybrid_pages: list[int] = []
    suspect_pages: list[int] = []
    total = 0
    cut = False
    for number, page in enumerate(reader.pages):
        try:
            text = (page.extract_text() or "").strip()
        except Exception:
            # A page that the library cannot read goes to Claude as an image.
            text = ""
        if total + len(text) > MAX_TEXT_CHARS:
            parts.append(text[: MAX_TEXT_CHARS - total])
            cut = True
            break
        # A scanned page has no text, or only a little text, or text that
        # is not real (a bad font map or a bad OCR layer).
        if len(text) < MIN_PAGE_CHARS or looks_garbled(text):
            scan_pages.append(number)
            text = ""
        elif is_hybrid(page):
            # A picture of the page with a hidden text layer from OCR.
            hybrid_pages.append(number)
            if ocr_looks_bad(text):
                suspect_pages.append(number)
        parts.append(text)
        total += len(text)
    return {
        "ok": True,
        "text": "\n\n".join(part for part in parts if part).strip(),
        "page_texts": parts,
        "scan_pages": scan_pages,
        "hybrid_pages": hybrid_pages,
        "suspect_pages": suspect_pages,
        "pages": page_count,
        "active": active,
        "cut": cut,
    }


# Text render mode 3 means "do not show". OCR programs use it for the hidden layer.
_HIDDEN_TEXT = re.compile(rb"(?<![\w.])3\s+Tr(?![\w])")
MAX_CONTENT_BYTES = 8 * 1024 * 1024


def _resources(page) -> dict:
    try:
        return page.get("/Resources") or {}
    except Exception:
        return {}


def _has_image(resources, depth: int = 0) -> bool:
    """Return True if the page resources hold a picture (also inside one form)."""
    try:
        xobjects = resources.get("/XObject") or {}
        for key in list(xobjects):
            item = xobjects[key].get_object()
            subtype = item.get("/Subtype")
            if subtype == "/Image":
                return True
            if subtype == "/Form" and depth < 1 and _has_image(item.get("/Resources") or {}, depth + 1):
                return True
    except Exception:
        pass
    return False


def _has_hidden_text(page, resources) -> bool:
    try:
        fonts = resources.get("/Font") or {}
        for key in list(fonts):
            name = str(fonts[key].get_object().get("/BaseFont", ""))
            if "GlyphLess" in name:  # The font that Tesseract and OCRmyPDF use.
                return True
        contents = page.get_contents()
        data = contents.get_data()[:MAX_CONTENT_BYTES] if contents is not None else b""
        return bool(_HIDDEN_TEXT.search(data))
    except Exception:
        return False


def is_hybrid(page) -> bool:
    """Return True if the page is a picture with a hidden text layer."""
    resources = _resources(page)
    return _has_image(resources) and _has_hidden_text(page, resources)


def ocr_looks_bad(text: str) -> bool:
    """Return True if the text has the typical mistakes of OCR.

    This is a quick check with no dictionary. It cannot prove that text is
    correct. It can only find text that is clearly wrong.
    """
    words = text.split()
    if len(words) < 5:
        return False
    count = len(words)
    single = sum(1 for w in words if len(w) == 1 and not w.isdigit() and w.lower() not in "ai&")
    mixed = sum(1 for w in words if re.search(r"[A-Za-z]\d+[A-Za-z]|\d[A-Za-z]+\d", w))
    case = sum(1 for w in words if re.search(r"[a-z][A-Z]", w))
    symbols = sum(1 for w in words if not any(c.isalnum() for c in w) and w not in {"-", "|", "&", "•", "–", "—", "*"})
    return any(part / count > 0.1 for part in (single, mixed, case, symbols))


def looks_garbled(text: str) -> bool:
    """Return True if the text of a page is probably not real text."""
    if text.count("(cid:") >= 3:
        return True
    visible = [char for char in text if not char.isspace()]
    if not visible:
        return True
    bad = sum(1 for char in visible if char == "�" or "" <= char <= "")
    if bad / len(visible) > 0.2:
        return True
    # Real text is mostly letters and digits.
    good = sum(1 for char in visible if char.isalnum())
    return good / len(visible) < 0.5


def split(data: bytes, groups: list[list[int]]) -> dict:
    """Make a small PDF for each group of page numbers (first page is 0).

    The new PDFs have only the page content. They have no annotations and no
    page actions, so no link or script goes to the next step.
    """
    import base64

    from pypdf import PdfReader, PdfWriter

    reader = PdfReader(io.BytesIO(data))
    if reader.is_encrypted and not reader.decrypt(""):
        return {"ok": False, "error": "The PDF needs a password."}
    count = len(reader.pages)
    chunks = []
    for group in groups:
        writer = PdfWriter()
        for number in group:
            if not isinstance(number, int) or not 0 <= number < count:
                return {"ok": False, "error": "A page number is not valid."}
            new = writer.add_page(reader.pages[number])
            for key in ("/Annots", "/AA"):
                if key in new:
                    del new[key]
        buffer = io.BytesIO()
        writer.write(buffer)
        chunks.append(base64.b64encode(buffer.getvalue()).decode("ascii"))
    return {"ok": True, "chunks": chunks}


def main() -> int:
    _limit_memory()
    data = sys.stdin.buffer.read()
    try:
        if len(sys.argv) > 2 and sys.argv[1] == "split":
            reply = split(data, json.loads(sys.argv[2]))
        else:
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
