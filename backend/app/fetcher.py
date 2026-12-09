"""Safe downloader for website addresses typed in by users.

Anyone can type any address into AnswerReady, and our server then goes and
fetches it. So this module is careful:

- only http/https, only on the normal ports (80 and 443)
- looks up the site's IP address first and refuses private or internal
  addresses such as localhost, 192.168.x.x or the cloud metadata address
  (this attack is called SSRF: Server-Side Request Forgery)
- follows at most MAX_REDIRECTS redirects and re-checks every new address
- stops reading after MAX_BYTES, and gives up after TOTAL_TIMEOUT seconds
- connects to the exact IP address it checked ("pinning"). Otherwise the
  connection would look the name up a second time, and a malicious DNS server
  could answer with an internal address then ("DNS rebinding"). The site still
  gets its own name in the Host header and in HTTPS (SNI + certificate check).

It only downloads bytes. It never runs scripts from the page.
"""

from __future__ import annotations

import asyncio
import ipaddress
import socket
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from urllib.parse import urljoin, urlsplit, urlunsplit

import httpx

USER_AGENT = "AnswerReadyBot/0.1 (+https://github.com/Chuda-Mani/answerready)"
MAX_REDIRECTS = 5
MAX_BYTES = 2_000_000  # about 2 MB, far more than any normal web page
CONNECT_TIMEOUT = 5.0  # seconds to open the connection
READ_TIMEOUT = 10.0  # seconds to wait for the next piece of data
TOTAL_TIMEOUT = 20.0  # seconds for the whole download, redirects included
ALLOWED_PORTS = {None, 80, 443}  # None means "no port written", the normal case

# A resolver turns a host name into IP addresses. Tests pass in a fake one.
Resolver = Callable[[str], Awaitable[list[str]]]


class FetchError(Exception):
    """The page could not be fetched. The message is safe to show to users."""


class BlockedURLError(FetchError):
    """The address is not allowed (wrong scheme, private network, ...)."""


@dataclass
class FetchResult:
    url: str  # final address, after any redirects
    status_code: int  # 200 = OK, 404 = not found, ...
    content_type: str  # e.g. "text/html; charset=utf-8"
    body: bytes  # the raw downloaded bytes
    truncated: bool  # True if the page was bigger than MAX_BYTES and we cut it
    encoding: str = "utf-8"

    @property
    def text(self) -> str:
        """The body as text. Bad characters become '?' instead of crashing."""
        try:
            return self.body.decode(self.encoding, errors="replace")
        except LookupError:  # the site named an encoding Python doesn't know
            return self.body.decode("utf-8", errors="replace")


def normalize_url(raw: str) -> str:
    """Clean up what the user typed, or raise BlockedURLError if it's not allowed."""
    url = raw.strip()
    if not url:
        raise BlockedURLError("Enter a website address.")
    if "://" not in url:
        url = "https://" + url  # "example.com" -> "https://example.com"

    parts = urlsplit(url)
    if parts.scheme not in ("http", "https"):
        raise BlockedURLError("Only http and https addresses can be checked.")
    if not parts.hostname:
        raise BlockedURLError("That doesn't look like a website address.")
    if parts.username or parts.password:
        raise BlockedURLError("Addresses with a username or password can't be checked.")
    try:
        port = parts.port
    except ValueError as exc:
        raise BlockedURLError("That doesn't look like a website address.") from exc
    if port not in ALLOWED_PORTS:
        raise BlockedURLError("Only normal website ports (80 and 443) can be checked.")
    return url


def is_public_ip(address: str) -> bool:
    """True only for normal internet addresses, never private or internal ones."""
    ip = ipaddress.ip_address(address)
    # "::ffff:127.0.0.1" is an IPv4 address dressed up as IPv6. Check the IPv4 inside.
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
        ip = ip.ipv4_mapped
    return ip.is_global and not ip.is_multicast


async def resolve_host(host: str) -> list[str]:
    """Look up a host name's IP addresses using the system's DNS."""
    loop = asyncio.get_running_loop()
    try:
        infos = await loop.getaddrinfo(host, None, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise FetchError(f"Could not find the website {host}.") from exc
    return sorted({info[4][0] for info in infos})


async def check_url_is_public(url: str, resolver: Resolver) -> list[str]:
    """The host's IP addresses, checked. Raises BlockedURLError unless every one is public."""
    host = urlsplit(url).hostname or ""
    addresses = await resolver(host)
    if not addresses:
        raise FetchError(f"Could not find the website {host}.")
    for address in addresses:
        if not is_public_ip(address):
            raise BlockedURLError(
                "That address points to a private or internal network, so it can't be checked."
            )
    return addresses


def pin_to_ip(url: str, addresses: list[str]) -> tuple[str, dict[str, str], dict[str, str]]:
    """The URL rewritten to connect to a checked IP, plus the Host header and the HTTPS name
    (SNI) that keep the request looking exactly like one to the original name.
    IPv4 is preferred: many servers (including some hosting plans) can't reach IPv6."""
    parts = urlsplit(url)
    ip = next((a for a in addresses if ipaddress.ip_address(a).version == 4), addresses[0])
    ip_host = f"[{ip}]" if ipaddress.ip_address(ip).version == 6 else ip
    port = f":{parts.port}" if parts.port else ""
    pinned = urlunsplit(parts._replace(netloc=f"{ip_host}{port}"))
    headers = {"Host": f"{parts.hostname}{port}"}
    extensions = {"sni_hostname": parts.hostname} if parts.scheme == "https" else {}
    return pinned, headers, extensions


def make_client() -> httpx.AsyncClient:
    """An httpx client with our time limits. One client can be shared for many pages."""
    return httpx.AsyncClient(
        timeout=httpx.Timeout(READ_TIMEOUT, connect=CONNECT_TIMEOUT),
        trust_env=False,  # ignore proxy settings from the environment
    )


async def fetch_url(
    url: str,
    *,
    client: httpx.AsyncClient | None = None,
    resolver: Resolver = resolve_host,
) -> FetchResult:
    """Download one page safely. Raises FetchError (or BlockedURLError) on problems."""
    url = normalize_url(url)
    own_client = client is None
    if client is None:
        client = make_client()
    try:
        async with asyncio.timeout(TOTAL_TIMEOUT):
            return await _fetch_following_redirects(url, client, resolver)
    except TimeoutError as exc:
        raise FetchError("The website took too long to respond.") from exc
    finally:
        if own_client:
            await client.aclose()


async def _fetch_following_redirects(
    url: str, client: httpx.AsyncClient, resolver: Resolver
) -> FetchResult:
    # We follow redirects ourselves (not httpx) so we can check each new address.
    for _ in range(MAX_REDIRECTS + 1):
        addresses = await check_url_is_public(url, resolver)
        pinned, host_header, extensions = pin_to_ip(url, addresses)
        try:
            async with client.stream(
                "GET",
                pinned,
                headers={"User-Agent": USER_AGENT, **host_header},
                extensions=extensions,
                follow_redirects=False,
            ) as response:
                if response.is_redirect:
                    location = response.headers.get("location")
                    if not location:
                        raise FetchError("The website sent a broken redirect.")
                    url = normalize_url(urljoin(url, location))
                    continue

                body, truncated = await _read_limited(response)
                return FetchResult(
                    url=url,
                    status_code=response.status_code,
                    content_type=response.headers.get("content-type", ""),
                    body=body,
                    truncated=truncated,
                    encoding=response.charset_encoding or "utf-8",
                )
        except httpx.TimeoutException as exc:
            raise FetchError("The website took too long to respond.") from exc
        except httpx.HTTPError as exc:
            raise FetchError("Could not connect to the website.") from exc

    raise FetchError("The website redirected too many times.")


async def _read_limited(response: httpx.Response) -> tuple[bytes, bool]:
    """Read the body piece by piece, stopping at MAX_BYTES."""
    chunks: list[bytes] = []
    size = 0
    async for chunk in response.aiter_bytes():
        remaining = MAX_BYTES - size
        if len(chunk) > remaining:
            chunks.append(chunk[:remaining])
            return b"".join(chunks), True
        chunks.append(chunk)
        size += len(chunk)
    return b"".join(chunks), False
