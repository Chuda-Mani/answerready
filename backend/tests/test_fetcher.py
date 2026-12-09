"""Tests for the safe downloader.

No real network is used: a fake DNS (FAKE_DNS) says which IP each host has,
and httpx.MockTransport plays the role of the websites.
"""

import httpx
import pytest

from app import fetcher
from app.fetcher import BlockedURLError, FetchError, fetch_url, is_public_ip, normalize_url

FAKE_DNS = {
    "example.com": ["93.184.216.34"],  # a public internet address
    "www.example.com": ["93.184.216.34"],
    "internal.test": ["10.0.0.5"],  # a private network address
    "sneaky.test": ["93.184.216.34", "127.0.0.1"],  # one public, one localhost
}


async def fake_resolver(host: str) -> list[str]:
    return FAKE_DNS.get(host, [])


def fake_web(handler) -> httpx.AsyncClient:
    """An httpx client whose 'internet' is the handler function."""
    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


# ---------- normalize_url: cleaning up what the user typed ----------


@pytest.mark.parametrize(
    ("typed", "expected"),
    [
        ("example.com", "https://example.com"),
        ("  example.com/about  ", "https://example.com/about"),
        ("http://example.com", "http://example.com"),
        ("https://example.com:443/", "https://example.com:443/"),
    ],
)
def test_normalize_url_accepts_normal_addresses(typed, expected):
    assert normalize_url(typed) == expected


@pytest.mark.parametrize(
    "typed",
    [
        "",
        "   ",
        "ftp://example.com",
        "file:///etc/passwd",
        "https://user:secret@example.com",
        "https://example.com:22",
        "javascript:alert(1)",
    ],
)
def test_normalize_url_rejects_bad_addresses(typed):
    with pytest.raises(BlockedURLError):
        normalize_url(typed)


# ---------- is_public_ip: public internet vs private/internal ----------


@pytest.mark.parametrize(
    "address",
    [
        "127.0.0.1",  # localhost
        "10.0.0.1",  # private network
        "172.16.0.1",  # private network
        "192.168.1.1",  # home router range
        "169.254.169.254",  # cloud metadata address (holds secrets on servers)
        "100.64.0.1",  # shared ISP range
        "0.0.0.0",
        "224.0.0.1",  # multicast
        "::1",  # IPv6 localhost
        "fe80::1",  # IPv6 link-local
        "fc00::1",  # IPv6 private
        "::ffff:127.0.0.1",  # localhost hidden inside IPv6
    ],
)
def test_private_and_internal_addresses_are_not_public(address):
    assert is_public_ip(address) is False


@pytest.mark.parametrize("address", ["93.184.216.34", "8.8.8.8", "2606:4700:4700::1111"])
def test_internet_addresses_are_public(address):
    assert is_public_ip(address) is True


# ---------- fetch_url: the full download ----------


@pytest.mark.anyio
async def test_fetch_returns_page():
    seen_user_agent = []

    def handler(request):
        seen_user_agent.append(request.headers["user-agent"])
        return httpx.Response(
            200, html="<h1>Hello</h1>", headers={"content-type": "text/html; charset=utf-8"}
        )

    async with fake_web(handler) as client:
        result = await fetch_url("example.com", client=client, resolver=fake_resolver)

    assert result.status_code == 200
    assert result.url == "https://example.com"
    assert result.text == "<h1>Hello</h1>"
    assert result.content_type.startswith("text/html")
    assert result.truncated is False
    assert seen_user_agent == [fetcher.USER_AGENT]


@pytest.mark.anyio
@pytest.mark.parametrize("host", ["internal.test", "sneaky.test"])
async def test_private_address_is_blocked_before_any_request(host):
    def handler(request):
        raise AssertionError("must not connect to a private address")

    async with fake_web(handler) as client:
        with pytest.raises(BlockedURLError):
            await fetch_url(f"https://{host}/", client=client, resolver=fake_resolver)


@pytest.mark.anyio
async def test_unknown_host_gives_friendly_error():
    async with fake_web(lambda request: httpx.Response(200)) as client:
        with pytest.raises(FetchError, match="Could not find"):
            await fetch_url("no-such-site.test", client=client, resolver=fake_resolver)


@pytest.mark.anyio
async def test_redirect_is_followed():
    def handler(request):
        if request.headers["host"] == "example.com":
            return httpx.Response(301, headers={"location": "https://www.example.com/home"})
        return httpx.Response(200, text="welcome")

    async with fake_web(handler) as client:
        result = await fetch_url("example.com", client=client, resolver=fake_resolver)

    assert result.url == "https://www.example.com/home"
    assert result.text == "welcome"


@pytest.mark.anyio
async def test_redirect_to_private_address_is_blocked():
    def handler(request):
        if request.headers["host"] == "example.com":
            return httpx.Response(302, headers={"location": "http://internal.test/admin"})
        raise AssertionError("must not follow a redirect into a private network")

    async with fake_web(handler) as client:
        with pytest.raises(BlockedURLError):
            await fetch_url("example.com", client=client, resolver=fake_resolver)


@pytest.mark.anyio
async def test_redirect_to_other_scheme_is_blocked():
    def handler(request):
        return httpx.Response(302, headers={"location": "file:///etc/passwd"})

    async with fake_web(handler) as client:
        with pytest.raises(BlockedURLError):
            await fetch_url("example.com", client=client, resolver=fake_resolver)


@pytest.mark.anyio
async def test_endless_redirects_stop():
    calls = []

    def handler(request):
        calls.append(request.url)
        return httpx.Response(302, headers={"location": "/again"})

    async with fake_web(handler) as client:
        with pytest.raises(FetchError, match="too many times"):
            await fetch_url("example.com", client=client, resolver=fake_resolver)

    assert len(calls) == fetcher.MAX_REDIRECTS + 1


@pytest.mark.anyio
async def test_big_page_is_cut_at_size_limit(monkeypatch):
    monkeypatch.setattr(fetcher, "MAX_BYTES", 100)

    async with fake_web(lambda request: httpx.Response(200, content=b"x" * 500)) as client:
        result = await fetch_url("example.com", client=client, resolver=fake_resolver)

    assert result.truncated is True
    assert len(result.body) == 100


@pytest.mark.anyio
async def test_slow_site_gives_friendly_error():
    def handler(request):
        raise httpx.ReadTimeout("too slow", request=request)

    async with fake_web(handler) as client:
        with pytest.raises(FetchError, match="too long"):
            await fetch_url("example.com", client=client, resolver=fake_resolver)


@pytest.mark.anyio
async def test_connection_failure_gives_friendly_error():
    def handler(request):
        raise httpx.ConnectError("refused", request=request)

    async with fake_web(handler) as client:
        with pytest.raises(FetchError, match="Could not connect"):
            await fetch_url("example.com", client=client, resolver=fake_resolver)


# ---------- DNS rebinding: connect to the address we checked ----------


@pytest.mark.anyio
async def test_connection_goes_to_the_checked_ip_not_a_second_lookup():
    seen = []
    lookups = []

    async def rebinding_resolver(host):
        # A malicious DNS server: public the first time, internal every time after.
        lookups.append(host)
        return ["93.184.216.34"] if len(lookups) == 1 else ["127.0.0.1"]

    def handler(request):
        seen.append(
            (request.url.host, request.headers["host"], request.extensions.get("sni_hostname"))
        )
        return httpx.Response(200, text="hello")

    async with fake_web(handler) as client:
        result = await fetch_url(
            "https://example.com/page", client=client, resolver=rebinding_resolver
        )

    assert result.text == "hello"
    assert result.url == "https://example.com/page"  # reports still show the real name
    assert seen == [("93.184.216.34", "example.com", "example.com")]
    assert lookups == ["example.com"]  # looked up once; nothing asks DNS a second time


def test_pinning_keeps_port_path_and_query_and_prefers_ipv4():
    url, headers, extensions = fetcher.pin_to_ip(
        "https://shop.example:443/a/b?x=1", ["2606:2800:220:1::1", "93.184.216.34"]
    )
    assert url == "https://93.184.216.34:443/a/b?x=1"
    assert headers == {"Host": "shop.example:443"}
    assert extensions == {"sni_hostname": "shop.example"}


def test_pinning_ipv6_only_and_plain_http():
    url, headers, extensions = fetcher.pin_to_ip("http://shop.example/", ["2606:2800:220:1::1"])
    assert url == "http://[2606:2800:220:1::1]/"
    assert headers == {"Host": "shop.example"}
    assert extensions == {}  # no HTTPS name for plain http
