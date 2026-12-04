"""SSRF guard: fetch URLs chosen by the LLM (i.e. by untrusted web content) without
ever reaching loopback, private, link-local, metadata or other non-public addresses.

The connection is pinned to the IP we validated (Host header + TLS SNI keep the
original hostname), so DNS rebinding between check and connect cannot redirect it.
Every redirect hop is re-validated.
"""
from __future__ import annotations

import asyncio
import ipaddress
import socket
from urllib.parse import urljoin, urlsplit, urlunsplit

import httpx

MAX_REDIRECTS = 3
MAX_BYTES = 20 * 1024 * 1024
TIMEOUT_SECONDS = 15.0
_NAT64 = ipaddress.IPv6Network("64:ff9b::/96")


class UnsafeURLError(ValueError):
    pass


async def _lookup(host: str, port: int) -> list[str]:
    infos = await asyncio.get_running_loop().getaddrinfo(host, port, type=socket.SOCK_STREAM)
    return [info[4][0] for info in infos]


def _is_public(ip: str) -> bool:
    addr = ipaddress.ip_address(ip.split("%", 1)[0])
    if isinstance(addr, ipaddress.IPv6Address):
        if addr.ipv4_mapped:
            addr = addr.ipv4_mapped
        elif addr in _NAT64:  # 64:ff9b::7f00:1 reaches 127.0.0.1 on NAT64 networks
            addr = ipaddress.IPv4Address(int(addr) & 0xFFFFFFFF)
    return addr.is_global and not addr.is_multicast


async def resolve_public(url: str) -> str:
    """Validate `url` and return one public IP it resolves to. Raises UnsafeURLError."""
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise UnsafeURLError("only http(s) URLs with a host are allowed")
    if parts.username or parts.password:
        raise UnsafeURLError("credentials in URLs are not allowed")
    try:
        port = parts.port or (443 if parts.scheme == "https" else 80)
        ips = await _lookup(parts.hostname, port)
    except (socket.gaierror, ValueError) as e:
        raise UnsafeURLError("host could not be resolved") from e
    # Reject if ANY address is non-public: the OS may pick any of them.
    if not ips or not all(_is_public(ip) for ip in ips):
        raise UnsafeURLError("host resolves to a non-public address")
    return ips[0]


async def safe_get(
    url: str,
    *,
    max_bytes: int = MAX_BYTES,
    transport: httpx.AsyncBaseTransport | None = None,  # tests only
) -> bytes:
    """GET a public URL and return the body. Raises UnsafeURLError or httpx errors."""
    async with asyncio.timeout(TIMEOUT_SECONDS * 2), httpx.AsyncClient(
        timeout=TIMEOUT_SECONDS, follow_redirects=False, trust_env=False, transport=transport
    ) as client:
        for _ in range(MAX_REDIRECTS + 1):
            ip = await resolve_public(url)
            parts = urlsplit(url)
            port = f":{parts.port}" if parts.port else ""
            ip_host = f"[{ip}]" if ":" in ip else ip
            pinned = urlunsplit((parts.scheme, ip_host + port, parts.path or "/", parts.query, ""))
            async with client.stream(
                "GET",
                pinned,
                headers={"Host": parts.hostname + port},
                extensions={"sni_hostname": parts.hostname},
            ) as resp:
                if resp.is_redirect:
                    location = resp.headers.get("location")
                    if not location:
                        raise UnsafeURLError("redirect without location")
                    url = urljoin(url, location)
                    continue
                resp.raise_for_status()
                body = bytearray()
                async for chunk in resp.aiter_bytes():
                    body += chunk
                    if len(body) > max_bytes:
                        raise UnsafeURLError("response too large")
                return bytes(body)
    raise UnsafeURLError("too many redirects")
