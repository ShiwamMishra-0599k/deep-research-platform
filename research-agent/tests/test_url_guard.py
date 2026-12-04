import httpx
import pytest

from research_agent.infrastructure import url_guard
from research_agent.infrastructure.url_guard import UnsafeURLError, resolve_public, safe_get

PUBLIC_IP = "93.184.216.34"


@pytest.fixture
def dns(monkeypatch):
    """Fake DNS: map hostname -> list of IPs; unknown names fail to resolve."""
    table: dict[str, list[str]] = {}

    async def lookup(host, port):
        import ipaddress, socket

        try:  # literal IPs (incl. decimal/hex forms) resolve to themselves like the OS would
            return [str(ipaddress.ip_address(int(host, 0) if host.isdigit() or host.startswith("0x") else host))]
        except ValueError:
            pass
        if host not in table:
            raise socket.gaierror("unknown")
        return table[host]

    monkeypatch.setattr(url_guard, "_lookup", lookup)
    return table


@pytest.mark.parametrize(
    "url",
    [
        "http://127.0.0.1/",
        "http://2130706433/",          # decimal 127.0.0.1
        "http://0x7f000001/",          # hex 127.0.0.1
        "http://[::1]/",
        "http://[::ffff:127.0.0.1]/",  # IPv4-mapped loopback
        "http://169.254.169.254/latest/meta-data/",  # cloud metadata
        "http://10.0.0.5/", "http://172.16.0.1/", "http://192.168.1.1/",
        "http://100.64.0.1/",          # carrier-grade NAT
        "http://0.0.0.0/",
        "http://[fd00::1]/",
        "http://[64:ff9b::7f00:1]/",   # NAT64 -> 127.0.0.1           # IPv6 unique-local
        "http://224.0.0.1/",           # multicast
        "file:///etc/passwd",
        "gopher://example.com/",
        "ftp://example.com/",
        "http://user:pw@example.com/",
        "http:///nohost",
        "http://unresolvable.invalid/",
    ],
)
async def test_rejects_unsafe(dns, url):
    with pytest.raises(UnsafeURLError):
        await resolve_public(url)


async def test_rejects_host_with_any_private_record(dns):
    dns["rebind.example"] = [PUBLIC_IP, "10.0.0.1"]
    with pytest.raises(UnsafeURLError):
        await resolve_public("https://rebind.example/")


async def test_accepts_public(dns):
    dns["example.com"] = [PUBLIC_IP]
    assert await resolve_public("https://example.com/a.pdf") == PUBLIC_IP


async def test_connects_to_pinned_ip_with_original_host(dns):
    dns["example.com"] = [PUBLIC_IP]
    seen = {}

    def handler(req: httpx.Request):
        seen["host"], seen["header"] = req.url.host, req.headers["host"]
        return httpx.Response(200, content=b"ok")

    assert await safe_get("https://example.com/x", transport=httpx.MockTransport(handler)) == b"ok"
    assert seen == {"host": PUBLIC_IP, "header": "example.com"}


async def test_redirect_to_private_is_blocked(dns):
    dns["example.com"] = [PUBLIC_IP]

    def handler(req):
        return httpx.Response(302, headers={"location": "http://169.254.169.254/latest/meta-data/"})

    with pytest.raises(UnsafeURLError):
        await safe_get("https://example.com/", transport=httpx.MockTransport(handler))


async def test_redirect_loop_is_capped(dns):
    dns["example.com"] = [PUBLIC_IP]
    handler = lambda req: httpx.Response(302, headers={"location": "/again"})
    with pytest.raises(UnsafeURLError, match="too many redirects"):
        await safe_get("https://example.com/", transport=httpx.MockTransport(handler))


async def test_size_cap(dns):
    dns["example.com"] = [PUBLIC_IP]
    handler = lambda req: httpx.Response(200, content=b"x" * 2048)
    with pytest.raises(UnsafeURLError, match="too large"):
        await safe_get("https://example.com/", max_bytes=1024, transport=httpx.MockTransport(handler))


async def test_read_webpage_refuses_private(dns):
    from research_agent.agent.tools import read_webpage

    out = await read_webpage.ainvoke({"url": "http://169.254.169.254/latest/meta-data/"})
    assert out.startswith("Refused")
