"""Reading a public web page's text, safely: for the organiser's email printed on an event's or podcast's own site.

- Public addresses only (SSRF): every host, redirects included, must resolve only to public IPs; http(s) on the
  standard ports; no credentials in the URL.
- Small and quick: at most MAX_BYTES of HTML or text, PAGE_TIMEOUT seconds, 3 redirects.
- A steady stream at an event: CONCURRENCY pages at once per process, however many practices are searching.
- Never raises: a page that can't be read is "" (the caller simply finds no email there).
In QA mode nothing goes to the network: FAKE_PAGES (url -> html) stands in, for tests.
"""
import asyncio
import ipaddress
import logging
import socket
from urllib.parse import urljoin, urlparse

import httpx

from app.core import settings

log = logging.getLogger("app.webpage")
MAX_BYTES = 600_000
PAGE_TIMEOUT = 8
CONCURRENCY = 24
FAKE_PAGES: dict = {}
_sem = asyncio.Semaphore(CONCURRENCY)
UA = "Mozilla/5.0 (compatible; ConsultantsOffice/1.0; reads public contact pages)"


async def _public(url: str) -> bool:
    u = urlparse(url)
    host = (u.hostname or "").lower()
    if u.scheme not in ("http", "https") or u.username or u.password or u.port not in (None, 80, 443):
        return False
    if not host or host == "localhost" or host.endswith((".local", ".internal", ".localhost")):
        return False
    try:
        infos = await asyncio.get_running_loop().getaddrinfo(host, u.port or (443 if u.scheme == "https" else 80), proto=socket.IPPROTO_TCP)
    except OSError:
        return False
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if not ip.is_global or ip.is_multicast:
            return False
    return bool(infos)


async def fetch_text(url: str) -> str:
    """The page's HTML (or text), "" when it can't be read."""
    if settings.QA_MODE:
        return FAKE_PAGES.get(url, "")
    try:
        async with _sem, httpx.AsyncClient(timeout=httpx.Timeout(PAGE_TIMEOUT, connect=5), follow_redirects=False,
                                           headers={"User-Agent": UA, "Accept": "text/html,text/plain;q=0.9"}) as c:
            for _ in range(4):
                if not await _public(url):
                    return ""
                async with c.stream("GET", url) as r:
                    if r.status_code in (301, 302, 303, 307, 308) and r.headers.get("location"):
                        url = urljoin(url, r.headers["location"])
                        continue
                    if r.status_code != 200 or not any(t in r.headers.get("content-type", "") for t in ("html", "text/plain")):
                        return ""
                    body = b""
                    async for chunk in r.aiter_bytes():
                        body += chunk
                        if len(body) >= MAX_BYTES:
                            break
                    return body[:MAX_BYTES].decode(r.encoding or "utf-8", errors="replace")
    except Exception:            # unreachable, too slow, refused: no email from this page
        log.info("page not read", extra={"fields": {"host": urlparse(url).hostname}})
    return ""
