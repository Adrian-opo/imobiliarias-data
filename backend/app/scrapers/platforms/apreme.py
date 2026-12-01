"""
Scraper genérico para sites **Apre.me / apresenta.me**.

- Listagem: `sitemap/buildings.xml` (o robots.txt libera o sitemap e bloqueia
  `/busca`; a paginação da vitrine é feita via AJAX). Cada entrada traz URL, foto e
  legenda "TÍTULO - Tipo em Bairro, Cidade - à venda|para locação - Imobiliária".
- Detalhe: JSON-LD `RealEstateListing` (preço, descrição, fotos, endereço) + o
  quadro "Características do Imóvel" (Quartos/Banheiro/Vagas/Áreas). A página é
  cortada antes de "imóveis relacionados" para não misturar outros anúncios.
- Respeita o `Crawl-delay` declarado no robots.txt (5 s na Nova Opção).
"""
from __future__ import annotations

import html as htmlmod
import json
import logging
import re
from typing import Optional

from parsel import Selector

from app.scrapers.base import BaseScraper
from app.scrapers.platforms.sitemap import read_sitemap
from app.services.normalize import make_property, normalize_property_type, smart_title

logger = logging.getLogger(__name__)

CAPTION_RE = re.compile(
    r"^(?P<title>.*?)\s+-\s+(?P<type>.+?)\s+em\s+(?P<hood>.+?),\s*(?P<city>.+?)\s+-\s+(?P<biz>(?:à|a|para)\s+[^-]+?)(?:\s+-\s+.*)?$"
)
RELATED_RE = re.compile(r"im(?:ó|&oacute;)veis\s+relacionados", re.I)


def parse_caption(caption: Optional[str]) -> dict:
    m = CAPTION_RE.match(caption or "")
    if not m:
        return {}
    biz = m.group("biz").lower()
    return {
        "title": m.group("title").strip(),
        "type_name": m.group("type").strip(),
        "neighborhood": m.group("hood").strip(),
        "city": m.group("city").strip(),
        "business": "sale" if "venda" in biz else ("rent" if "loca" in biz or "alug" in biz else None),
    }


def _label(text: str, label: str) -> Optional[str]:
    m = re.search(label + r"\s*:\s*([\d.,]+)", text, re.I)
    return m.group(1) if m else None


def parse_detail(html: str) -> dict:
    sel = Selector(text=html)
    listing = {}
    for raw in sel.css('script[type="application/ld+json"]::text').getall():
        try:
            data = json.loads(raw)
        except ValueError:
            continue
        if isinstance(data, dict) and data.get("@type") == "RealEstateListing":
            listing = data
            break
    cut = RELATED_RE.search(html)
    main = Selector(text=html[: cut.start()] if cut else html)
    text = htmlmod.unescape(" ".join(
        t.strip() for t in main.xpath("//body//text()[not(ancestor::script) and not(ancestor::style)]").getall() if t.strip()
    ))
    m = re.search(r"Características do Imóvel(.*)", text, re.S)
    block = m.group(1)[:1500] if m else text
    q = re.search(r"Quartos?\s*:\s*(\d+)(?:\s*\(sendo\s+(\d+)\s+su[íi]te)?", block, re.I)
    offers = listing.get("offers") or {}
    address = listing.get("address") or {}
    images = listing.get("image") or []
    if isinstance(images, str):
        images = [images]
    ref = re.search(r"Refer[êe]ncia\s*:\s*(\d+)", block)
    return {
        "name": listing.get("name"),
        "description": listing.get("description"),
        "price": offers.get("price"),
        "city": address.get("addressLocality"),
        "address": address.get("streetAddress"),
        "bedrooms": q.group(1) if q else None,
        "suites": q.group(2) if q and q.group(2) else None,
        "bathrooms": _label(block, r"Banheiros?"),
        "garage": _label(block, r"Vagas?"),
        "total_area": _label(text, r"(?:Área\s+)?Total"),
        "built_area": _label(text, r"(?:Área\s+)?(?:Constru[íi]da|[ÚU]til|Privativa)"),
        "land_area": _label(text, r"(?:Área\s+(?:do\s+)?)?Terreno"),
        "reference": ref.group(1) if ref else None,
        "images": images,
    }




class ApremeScraper(BaseScraper):
    platform = "Apre.me"
    listing_only = False

    async def scrape_listings(self, page_offset: int = 0) -> list[dict]:
        async with self.client() as http:
            entries = await read_sitemap(http, f"{self.base_url}/sitemap/buildings.xml", max_depth=0)
        results = {}
        for e in entries:
            slug = e["loc"].rstrip("/").rsplit("/", 1)[-1]
            if not slug:
                continue
            results[slug] = {
                "source_property_id": slug,
                "url": e["loc"],
                "lastmod": e.get("lastmod"),
                "card_image": e.get("image"),
                **parse_caption(e.get("caption")),
            }
        self.full_coverage = bool(results)
        logger.info("%s: %d imóveis no sitemap", self.source_name, len(results))
        return list(results.values())

    async def scrape_detail(self, source_property_id: str, url: str, **listing) -> Optional[dict]:
        async with self.client() as http:
            html = await http.get_text(url)
        detail = {k: v for k, v in parse_detail(html).items() if v not in (None, "", [])}
        return {**listing, **detail, "id": source_property_id, "url": url}

    def normalize(self, raw: dict) -> Optional[dict]:
        if not raw:
            return None
        type_name = raw.get("type_name") or ""
        ptype = normalize_property_type(type_name)
        title = smart_title(raw.get("name") or raw.get("title"))
        if ptype == "outro":
            ptype = normalize_property_type(title or "")
        return make_property(
            source_property_id=raw["id"],
            source_url=raw["url"],
            business_type=raw.get("business") or "sale",
            property_type=ptype,
            title=title,
            description=raw.get("description"),
            price=raw.get("price"),
            city=raw.get("city") or raw.get("city_caption"),
            neighborhood=raw.get("neighborhood"),
            address_text=raw.get("address"),
            bedrooms=raw.get("bedrooms"),
            suites=raw.get("suites"),
            bathrooms=raw.get("bathrooms"),
            garage_spaces=raw.get("garage"),
            total_area=raw.get("total_area") or raw.get("built_area") or raw.get("land_area"),
            built_area=raw.get("built_area"),
            land_area=raw.get("land_area"),
            images=list(raw.get("images") or []) + [raw.get("card_image")],
        )
