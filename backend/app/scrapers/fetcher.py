"""
Cliente HTTP compartilhado e "educado" para todos os scrapers.

Recursos:
- retries com backoff exponencial + jitter para timeouts, erros de rede, 429 e 5xx
- respeita o header Retry-After (limitado a 60s)
- rate limit por host (intervalo mínimo aleatório entre requisições ao mesmo host)
- checagem de robots.txt (cacheada por host); URLs bloqueadas não são buscadas
- logs estruturados com contagem de requisições/erros
"""
from __future__ import annotations

import asyncio
import logging
import random
import time
from typing import Optional
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser

import httpx

from app.config import settings

logger = logging.getLogger(__name__)

# UA de navegador comum: alguns sites (ex.: Investt/Union) devolvem página vazia para
# UAs com sufixo de bot. Compensamos sendo educados: rate limit por host + robots.txt.
USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
)

DEFAULT_HEADERS = {
    "User-Agent": USER_AGENT,
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "pt-BR,pt;q=0.9,en-US;q=0.8,en;q=0.7",
}

RETRY_STATUS = {408, 425, 429, 500, 502, 503, 504, 522, 524}


class FetchError(Exception):
    """Falha definitiva ao buscar uma URL (após retries)."""


class BlockedByRobots(FetchError):
    """URL proibida pelo robots.txt do site."""


class PoliteClient:
    """Wrapper assíncrono sobre httpx.AsyncClient com retries, rate limit e robots."""

    _robots_cache: dict[str, Optional[RobotFileParser]] = {}
    _crawl_delay: dict[str, float] = {}  # host -> Crawl-delay do robots.txt (máx. 10s)
    # Último acesso por host, compartilhado entre instâncias: scrapers que abrem um
    # cliente por página de detalhe continuam respeitando o intervalo mínimo.
    _last_hit: dict[str, float] = {}

    def __init__(
        self,
        *,
        min_delay: Optional[float] = None,
        max_delay: Optional[float] = None,
        max_retries: Optional[int] = None,
        timeout: Optional[float] = None,
        respect_robots: bool = True,
        headers: Optional[dict] = None,
    ):
        self.min_delay = settings.scrape_delay_min_seconds if min_delay is None else min_delay
        self.max_delay = settings.scrape_delay_max_seconds if max_delay is None else max_delay
        if self.max_delay < self.min_delay:
            self.max_delay = self.min_delay
        self.max_retries = settings.max_retries if max_retries is None else max_retries
        self.respect_robots = respect_robots and settings.scrape_respect_robots
        self._timeout = timeout or settings.request_timeout
        self._headers = {**DEFAULT_HEADERS, **(headers or {})}
        self._client: Optional[httpx.AsyncClient] = None
        self.stats = {"requests": 0, "errors": 0, "retries": 0, "bytes": 0}

    async def __aenter__(self) -> "PoliteClient":
        self._client = httpx.AsyncClient(
            timeout=httpx.Timeout(self._timeout, connect=min(15.0, self._timeout)),
            follow_redirects=True,
            headers=self._headers,
            http2=False,
        )
        return self

    async def __aexit__(self, *exc) -> None:
        if self._client:
            await self._client.aclose()
            self._client = None

    # ------------------------------------------------------------------ #
    async def _throttle(self, host: str) -> None:
        last = self._last_hit.get(host)
        if last is not None:
            floor = self._crawl_delay.get(host, 0.0)
            wait = max(floor, random.uniform(self.min_delay, self.max_delay)) - (time.monotonic() - last)
            if wait > 0:
                await asyncio.sleep(wait)
        self._last_hit[host] = time.monotonic()

    async def _allowed(self, url: str) -> bool:
        if not self.respect_robots:
            return True
        parts = urlsplit(url)
        origin = f"{parts.scheme}://{parts.netloc}"
        if origin not in self._robots_cache:
            rp: Optional[RobotFileParser] = RobotFileParser()
            try:
                assert self._client is not None
                resp = await self._client.get(f"{origin}/robots.txt", timeout=10)
                if resp.status_code == 200 and "html" not in resp.headers.get("content-type", ""):
                    rp.parse(resp.text.splitlines())
                    # RobotFileParser usa "primeira regra que casa"; Google/RFC 9309 usam
                    # a regra mais específica. Reordenar evita que um "Allow: /" no topo
                    # anule os Disallow seguintes.
                    for entry in list(rp.entries) + ([rp.default_entry] if rp.default_entry else []):
                        entry.rulelines.sort(key=lambda r: len(r.path), reverse=True)
                    delay = rp.crawl_delay(USER_AGENT)
                    if delay:
                        self._crawl_delay[parts.netloc] = min(float(delay), 10.0)
                else:
                    rp = None  # sem robots.txt => tudo permitido
            except Exception:  # noqa: BLE001 - robots indisponível não deve travar a coleta
                rp = None
            self._robots_cache[origin] = rp
        rp = self._robots_cache[origin]
        return True if rp is None else rp.can_fetch(USER_AGENT, url)

    async def get(self, url: str, **kwargs) -> httpx.Response:
        """GET com retries. Levanta FetchError em falha definitiva."""
        if self._client is None:
            raise RuntimeError("PoliteClient precisa ser usado com 'async with'")
        if not await self._allowed(url):
            raise BlockedByRobots(f"robots.txt bloqueia {url}")

        host = urlsplit(url).netloc
        last_exc: Optional[Exception] = None
        for attempt in range(self.max_retries + 1):
            await self._throttle(host)
            self.stats["requests"] += 1
            try:
                resp = await self._client.get(url, **kwargs)
            except (httpx.TimeoutException, httpx.TransportError) as exc:
                last_exc = exc
                logger.warning("GET %s falhou (%s) tentativa %d/%d", url, type(exc).__name__,
                               attempt + 1, self.max_retries + 1)
            else:
                if resp.status_code < 400:
                    self.stats["bytes"] += len(resp.content)
                    return resp
                if resp.status_code not in RETRY_STATUS:
                    self.stats["errors"] += 1
                    raise FetchError(f"HTTP {resp.status_code} em {url}")
                last_exc = FetchError(f"HTTP {resp.status_code} em {url}")
                logger.warning("GET %s -> HTTP %d tentativa %d/%d", url, resp.status_code,
                               attempt + 1, self.max_retries + 1)
                retry_after = resp.headers.get("retry-after", "")
                if retry_after.isdigit():
                    await asyncio.sleep(min(60, int(retry_after)))
            if attempt < self.max_retries:
                self.stats["retries"] += 1
                await asyncio.sleep(min(30.0, (2 ** attempt) + random.uniform(0, 1)))
        self.stats["errors"] += 1
        raise FetchError(f"Falha após {self.max_retries + 1} tentativas: {url}: {last_exc}")

    async def get_text(self, url: str, **kwargs) -> str:
        resp = await self.get(url, **kwargs)
        return decode_html(resp)


def decode_html(resp: httpx.Response) -> str:
    """Decodifica HTML respeitando charset declarado (vários sites usam ISO-8859-1)."""
    try:
        text = resp.text
    except Exception:  # noqa: BLE001
        text = resp.content.decode("utf-8", errors="replace")
    if "\ufffd" in text[:20000]:
        for enc in ("utf-8", "latin-1"):
            try:
                return resp.content.decode(enc)
            except UnicodeDecodeError:
                continue
    return text
