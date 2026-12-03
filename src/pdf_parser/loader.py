"""Open a PDF file or download a PDF from a URL."""

import ipaddress
import socket
import time
from dataclasses import dataclass
from pathlib import Path

import httpx

MAX_BYTES = 50 * 1024 * 1024
FILE_SOURCE = "pdf"
MAX_REDIRECTS = 5
DOWNLOAD_SECONDS = 120
REDIRECT_CODES = (301, 302, 303, 307, 308)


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


def _public_address(host: str, port: int) -> str:
    """Find the network address of the host. Refuse an address that is not public.

    This blocks URLs that point at this computer or at a private network.
    """
    try:
        found = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except (socket.gaierror, UnicodeError) as error:
        raise LoadError(f"Cannot find the address of {host}.") from error
    addresses = [ipaddress.ip_address(item[4][0].split("%")[0]) for item in found]
    if not addresses:
        raise LoadError(f"Cannot find the address of {host}.")
    for address in addresses:
        real = getattr(address, "ipv4_mapped", None) or address
        if not real.is_global:
            raise LoadError(
                f"Refused: {host} points at a private or local address ({address})."
            )
    return str(addresses[0])


def _download(url: str, transport: httpx.BaseTransport | None = None) -> bytes:
    """Download the URL. Check each redirect, and connect only to a checked address.

    The program finds the address of the host one time, checks it, and then
    connects to that same address. So the host cannot give a public address
    for the check and a private address for the connection (DNS rebinding).
    """
    try:
        current = httpx.URL(url)
        with httpx.Client(transport=transport, follow_redirects=False, timeout=60) as client:
            for _ in range(MAX_REDIRECTS + 1):
                if current.scheme not in ("http", "https") or not current.host:
                    raise LoadError(f"Refused: the URL {current} is not an http or https URL.")
                port = current.port or (443 if current.scheme == "https" else 80)
                address = _public_address(current.host, port)
                extensions = {"sni_hostname": current.host} if current.scheme == "https" else {}
                request = client.build_request(
                    "GET",
                    current.copy_with(host=address),
                    headers={"Host": current.netloc.decode("ascii")},
                    extensions=extensions,
                )
                response = client.send(request, stream=True)
                try:
                    if response.status_code in REDIRECT_CODES and "location" in response.headers:
                        current = current.join(response.headers["location"])
                        continue
                    response.raise_for_status()
                    return _read_body(response)
                finally:
                    response.close()
            raise LoadError("The URL has too many redirects.")
    except (httpx.HTTPError, httpx.InvalidURL) as error:
        raise LoadError(f"Download failed: {error}") from error


def _read_body(response: httpx.Response) -> bytes:
    chunks: list[bytes] = []
    size = 0
    deadline = time.monotonic() + DOWNLOAD_SECONDS
    for chunk in response.iter_bytes():
        if time.monotonic() > deadline:
            raise LoadError(f"The download took more than {DOWNLOAD_SECONDS} seconds.")
        size += len(chunk)
        if size > MAX_BYTES:
            raise LoadError("The download is larger than 50 MB.")
        chunks.append(chunk)
    return b"".join(chunks)


def _check(data: bytes) -> bytes:
    # A PDF starts with "%PDF". Some files have a few bytes before it.
    if b"%PDF" not in data[:1024]:
        raise LoadError("The input is not a PDF.")
    return data
