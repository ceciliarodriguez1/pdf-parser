"""Open a PDF file or download a PDF from a URL."""

from dataclasses import dataclass
from pathlib import Path

import httpx

MAX_BYTES = 50 * 1024 * 1024
FILE_SOURCE = "pdf"


class LoadError(Exception):
    pass


@dataclass
class LoadedPdf:
    data: bytes
    source: str  # "pdf" for a local file, or the URL


def is_url(value: str) -> bool:
    return value.lower().startswith(("http://", "https://"))


def load(value: str) -> LoadedPdf:
    value = value.strip()
    if is_url(value):
        return LoadedPdf(data=_check(_download(value)), source=value)
    return LoadedPdf(data=_check(_read_file(value)), source=FILE_SOURCE)


def _read_file(value: str) -> bytes:
    path = Path(value).expanduser()
    if not path.is_file():
        raise LoadError(f"File not found: {value}")
    if path.stat().st_size > MAX_BYTES:
        raise LoadError("The file is larger than 50 MB.")
    return path.read_bytes()


def _download(url: str) -> bytes:
    chunks: list[bytes] = []
    size = 0
    try:
        with httpx.stream("GET", url, follow_redirects=True, timeout=60) as response:
            response.raise_for_status()
            for chunk in response.iter_bytes():
                size += len(chunk)
                if size > MAX_BYTES:
                    raise LoadError("The download is larger than 50 MB.")
                chunks.append(chunk)
    except httpx.HTTPError as error:
        raise LoadError(f"Download failed: {error}") from error
    return b"".join(chunks)


def _check(data: bytes) -> bytes:
    # A PDF starts with "%PDF". Some files have a few bytes before it.
    if b"%PDF" not in data[:1024]:
        raise LoadError("The input is not a PDF.")
    return data
