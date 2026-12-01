"""
Scraper para Imobiliária Porto Real.

Em 2026 o site migrou de porto-real.com (Kenlo) para **portorealapp.com.br**
(Next.js App Router). A vitrine `/vitrine?finalidade=<venda|locacao>&pagina=N`
é renderizada no servidor e o payload RSC (`self.__next_f.push(...)`) traz cada
imóvel como objeto JSON `{"imovel": {codigo, caminho, tipo, preco, local, quartos,
banheiros, garagens, areaUtil, areaTotal, foto, ...}}`. Lemos esse JSON direto,
sem abrir a página de cada imóvel.
"""
from __future__ import annotations

import json
import logging
import re
from typing import Optional

from app.config import settings
from app.scrapers.base import BaseScraper
from app.scrapers.fetcher import FetchError
from app.scrapers.registry import register_scraper
from app.services.normalize import make_property, normalize_property_type

logger = logging.getLogger(__name__)

APP_URL = "https://www.portorealapp.com.br"
PUSH_RE = re.compile(r'self\.__next_f\.push\(\[1,\s*("(?:[^"\\]|\\.)*")\]\)', re.S)


def extract_imoveis(html: str) -> list[dict]:
    chunks = []
    for m in PUSH_RE.finditer(html):
        try:
            chunks.append(json.loads(m.group(1)))
        except json.JSONDecodeError:
            continue
    payload = "".join(chunks)
    out, seen = [], set()
    decoder = json.JSONDecoder()
    for m in re.finditer(r'"imovel":\{', payload):
        try:
            obj, _ = decoder.raw_decode(payload, m.end() - 1)
        except json.JSONDecodeError:
            continue
        code = obj.get("codigo")
        if code and code not in seen and obj.get("caminho"):
            seen.add(code)
            out.append(obj)
    return out


@register_scraper("porto_real")
class PortoRealScraper(BaseScraper):
    source_name = "Porto Real Imoveis"
    platform = "Proprio"
    domains = ("porto-real.com", "portorealapp.com.br")
    listing_only = True

    def __init__(self, source_id, base_url: str = APP_URL):
        super().__init__(source_id, APP_URL)  # domínio antigo redireciona (lento) p/ o novo

    async def scrape_listings(self, page_offset: int = 0) -> list[dict]:
        results: dict[str, dict] = {}
        complete = True
        async with self.client() as http:
            for finalidade, business in (("venda", "sale"), ("locacao", "rent")):
                for page in range(1, settings.scrape_max_listing_pages + 1):
                    url = f"{self.base_url}/vitrine?finalidade={finalidade}&pagina={page}"
                    try:
                        html = await http.get_text(url)
                    except FetchError as exc:
                        logger.error("Porto Real: falha em %s: %s", url, exc)
                        complete = False
                        break
                    items = extract_imoveis(html)
                    new = 0
                    for it in items:
                        code = it["codigo"]
                        if code not in results:
                            new += 1
                            results[code] = {
                                "source_property_id": code,
                                "url": f"{self.base_url}{it['caminho']}",
                                "raw": {**it, "_business": business},
                            }
                    logger.info("Porto Real: %s página %d -> %d imóveis (%d novos)", finalidade, page, len(items), new)
                    if not items or new == 0:
                        break
                    if f"pagina={page + 1}" not in html:
                        break
                else:
                    complete = False
        self.full_coverage = complete
        logger.info("Porto Real: %d imóveis únicos (cobertura completa=%s)", len(results), complete)
        return list(results.values())

    def normalize(self, raw: dict) -> Optional[dict]:
        if not raw:
            return None
        local = raw.get("local") or ""
        m = re.match(r"\s*(.*?),\s*(.+?)/([A-Z]{2})", local)
        hood, city, uf = (m.group(1), m.group(2), m.group(3)) if m else (None, None, "RO")
        tipo = raw.get("tipo") or ""
        business = raw.get("_business") or "sale"
        if "/mês" in (raw.get("preco") or "") or "/mes" in (raw.get("preco") or ""):
            business = "rent"
        action = "para alugar" if business == "rent" else "à venda"
        beds = raw.get("quartos")
        title = f"{tipo}{f' com {beds} quartos' if beds else ''} {action} – {hood or ''}, {city or 'Ji-Paraná'}"
        preco = raw.get("preco") or ""
        price = None if re.search(r"consult", preco, re.I) else preco.split("/")[0]
        return make_property(
            source_property_id=raw["codigo"],
            source_url=f"{self.base_url}{raw['caminho']}",
            business_type=business,
            property_type=normalize_property_type(raw.get("tipoSlug") or tipo),
            title=title,
            price=price,
            city=city,
            state=uf,
            neighborhood=hood,
            bedrooms=raw.get("quartos"),
            bathrooms=raw.get("banheiros"),
            garage_spaces=raw.get("garagens"),
            total_area=raw.get("areaTotal") or raw.get("areaUtil"),
            built_area=raw.get("areaUtil"),
            land_area=raw.get("areaTotal"),
            images=[raw.get("foto")],
        )
