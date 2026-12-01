"""
Scraper genérico para sites da plataforma **Imobzi** (Angular SSR).

Como funciona:
- A página pública `/buscar?availability=<buy|rent>&page=N` é renderizada no
  servidor e embute em `<script id="ng-state">` a resposta da API
  `.../site2/search/properties?...`, com TODOS os campos de cada imóvel
  (preço, quartos, suítes, vagas, áreas, bairro, cidade, lat/lng, fotos...).
- Por isso não precisamos abrir a página de cada imóvel: 1 requisição traz 18 imóveis.
- Percorremos todas as páginas (com limite de segurança) => cobertura completa,
  o que permite marcar como removidos os anúncios que saíram do site.

Usado por: Jardins, Nogueira, Valentim, Dias Imóveis.
"""
from __future__ import annotations

import json
import logging
import math
import re
from typing import Optional

from app.config import settings
from app.scrapers.base import BaseScraper
from app.scrapers.fetcher import FetchError
from app.services.normalize import make_property, normalize_property_type

logger = logging.getLogger(__name__)

NG_STATE_RE = re.compile(r'<script id="ng-state"[^>]*>(.*?)</script>', re.S)
AVAILABILITY = (("buy", "sale"), ("rent", "rent"))


def extract_search_payload(html: str) -> Optional[dict]:
    """Retorna o dict {'count', 'properties': [...]} do ng-state, ou None."""
    m = NG_STATE_RE.search(html)
    if not m:
        return None
    try:
        state = json.loads(m.group(1))
    except json.JSONDecodeError:
        return None
    for key, value in state.items():
        if "/search/properties" in key and isinstance(value, dict):
            payload = value.get("properties", value)
            if isinstance(payload, dict) and isinstance(payload.get("properties"), list):
                return payload
    return None


class ImobziScraper(BaseScraper):
    platform = "Imobzi"
    listing_only = True
    page_size_hint = 18

    async def scrape_listings(self, page_offset: int = 0) -> list[dict]:
        results: dict[str, dict] = {}
        max_pages = settings.scrape_max_listing_pages
        complete = True
        async with self.client() as http:
            for availability, business in AVAILABILITY:
                page, total_pages = 1, 1
                while page <= total_pages:
                    if page > max_pages:
                        complete = False
                        logger.warning("%s: limite de %d páginas atingido (%s)",
                                       self.source_name, max_pages, availability)
                        break
                    url = f"{self.base_url}/buscar?availability={availability}&page={page}"
                    try:
                        html = await http.get_text(url)
                    except FetchError as exc:
                        logger.error("%s: falha na listagem %s: %s", self.source_name, url, exc)
                        complete = False
                        break
                    payload = extract_search_payload(html)
                    if payload is None:
                        logger.error("%s: ng-state sem resultados em %s (layout mudou?)",
                                     self.source_name, url)
                        complete = False
                        break
                    items = payload.get("properties") or []
                    count = int(payload.get("count") or 0)
                    total_pages = max(1, math.ceil(count / max(1, len(items) if page == 1 and items else self.page_size_hint)))
                    logger.info("%s: %s página %d/%d -> %d itens (total %d)",
                                self.source_name, availability, page, total_pages, len(items), count)
                    if not items:
                        break
                    for item in items:
                        code = str(item.get("code") or item.get("db_id") or "").strip()
                        if not code:
                            continue
                        key = f"{code}"
                        if key in results:
                            # mesmo imóvel anunciado para venda e aluguel: mantém a primeira finalidade
                            continue
                        site_url = item.get("site_url") or ""
                        results[key] = {
                            "source_property_id": key,
                            "url": f"{self.base_url}{site_url}" if site_url.startswith("/") else (site_url or f"{self.base_url}/buscar"),
                            "raw": {**item, "_business": business, "_base_url": self.base_url},
                        }
                    page += 1
        self.full_coverage = complete
        logger.info("%s: %d imóveis únicos (cobertura completa=%s)", self.source_name, len(results), complete)
        return list(results.values())

    def normalize(self, raw: dict) -> Optional[dict]:
        if not raw:
            return None
        business = raw.get("_business")
        tags = raw.get("tags") or []
        sale_value = raw.get("sale_value") or 0
        rental_value = raw.get("rental_value") or 0
        if business == "rent" or ("rent" in tags and "sale" not in tags):
            business, price = "rent", rental_value or raw.get("total_rental_value")
        else:
            business, price = "sale", sale_value
        if raw.get("site_publish_price") is False:
            price = None

        ptype_text = raw.get("property_type") or ""
        ptype = normalize_property_type(ptype_text)
        if ptype == "casa" and "sobrado" in ptype_text.lower():
            ptype = "sobrado"

        photos = raw.get("photos") or []
        images = [p.get("url") for p in photos if isinstance(p, dict)]
        cover = (raw.get("cover_photo") or {}).get("url")
        if cover and cover not in images:
            images.insert(0, cover)

        site_url = raw.get("site_url") or ""
        base = raw.get("_base_url") or self.base_url
        title = raw.get("site_title") or f"{ptype_text} em {raw.get('neighborhood') or ''}"
        title = re.sub(r"\s{2,}", " ", title).strip(" -")

        useful = raw.get("useful_area") or 0
        area = raw.get("area") or 0
        lot = raw.get("lot_area") or 0
        unit = (raw.get("measure_type") or "M²").strip().upper()
        factor = {"M²": 1, "M2": 1, "HA": 10_000}.get(unit)
        if factor is None:  # alqueire etc.: unidade ambígua na região -> não converte
            useful = area = lot = 0
        elif factor != 1:
            useful, area, lot = useful * factor, area * factor, lot * factor
        return make_property(
            source_property_id=str(raw.get("code") or raw.get("db_id")),
            source_url=f"{base}{site_url}" if site_url.startswith("/") else (site_url or base),
            business_type=business,
            property_type=ptype,
            title=title,
            description=raw.get("site_description"),
            price=price,
            city=raw.get("city"),
            state=raw.get("state") or "RO",
            neighborhood=raw.get("neighborhood"),
            bedrooms=raw.get("bedroom"),
            suites=raw.get("suite"),
            bathrooms=raw.get("bathroom"),
            garage_spaces=raw.get("garage"),
            total_area=lot or area or useful,
            built_area=useful or (area if area != lot else None),
            land_area=lot,
            latitude=raw.get("latitude"),
            longitude=raw.get("longitude"),
            images=images,
        )
