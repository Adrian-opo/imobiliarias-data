"""
Scraper genérico para sites **Loft / Vista (Next.js)** — ex.: Sadeq Imóveis.

- Listagem: sitemap (`/sitemap.xml` -> `sitemaps/imoveis-N.xml`). O robots.txt
  bloqueia `/busca/`, então não usamos a busca.
- O slug já traz tipo, bairro, cidade, quartos, área e código:
  `/imovel/casa-sao-pedro-ji-parana-ro-3-quartos-230m2-890`.
- Detalhe: valores vêm do payload RSC (`valorVenda`, `valorLocacao`), o resto do
  HTML renderizado (título "Casa para aluguel em São Pedro, Ji-Paraná",
  descrição, "3 Banheiros", "2 Vagas", fotos w768 do CDN).
"""
from __future__ import annotations

import html as htmlmod
import logging
import re
from typing import Optional

from parsel import Selector

from app.scrapers.base import BaseScraper
from app.scrapers.platforms.sitemap import read_sitemap
from app.services.normalize import make_property, normalize_property_type

logger = logging.getLogger(__name__)

SLUG_RE = re.compile(
    r"^(?P<rest>.+?)-(?P<city>[a-z-]+?)-(?P<uf>ro|mt|ac|am)(?:-(?P<q>\d+)-quartos?)?(?:-(?P<area>[\d.]+)m2)?-(?P<id>\d+)$"
)
TITLE_RE = re.compile(r"^(?P<type>.+?)\s+(?:para|à|a)\s+(?P<biz>[^\s]+(?:\s+e\s+\S+)?)\s+(?:em|no|na|nos|nas)\s+(?P<hood>.+?),\s*(?P<city>.+)$", re.I)
IMG_RE = re.compile(r"https://cdn\.loftsites\.com\.br/images/([0-9a-f-]{36})/w768\.webp")


def _num(html: str, label: str) -> Optional[str]:
    m = re.search(r"(\d+)(?:<!-- -->)?\s*" + label, html)
    return m.group(1) if m else None


def _rsc_value(html: str, key: str) -> Optional[float]:
    m = re.search(key + r'\\?"\s*:\s*\\?"([\d.]+)', html)
    try:
        v = float(m.group(1)) if m else None
    except ValueError:
        return None
    return v if v and v > 0 else None


def parse_detail(html: str) -> dict:
    sel = Selector(text=html)
    title = htmlmod.unescape(sel.css("title::text").get() or "").strip()
    desc = sel.css('p[style*="pre-line"]::text').getall()
    body_start = html.find("<body")
    visible = html[body_start:] if body_start >= 0 else html
    images = list(dict.fromkeys(
        f"https://cdn.loftsites.com.br/images/{u}/w768.webp" for u in IMG_RE.findall(html)
    ))
    area = re.search(r">\s*([\d.,]+)(?:<!-- -->)?\s*m²\s*<", visible)
    status = re.search(r'status\\?"\s*:\s*\\?"([^"\\]+)', html)
    return {
        "title": title,
        "description": "\n".join(d.strip() for d in desc).strip() or None,
        "sale_price": _rsc_value(html, "valorVenda"),
        "rent_price": _rsc_value(html, "valorLocacao"),
        "iptu": _rsc_value(html, "valorIptu"),
        "condo": _rsc_value(html, "valorCondominio"),
        "status": status.group(1) if status else None,
        "bedrooms": _num(visible, r"(?:Dormit[óo]rio|Quarto)"),
        "suites": _num(visible, r"Su[íi]te"),
        "bathrooms": _num(visible, r"Banheiro"),
        "garage": _num(visible, r"Vaga"),
        "area": area.group(1) if area else None,
        "images": images,
    }


class LoftScraper(BaseScraper):
    platform = "Loft"
    listing_only = False

    async def scrape_listings(self, page_offset: int = 0) -> list[dict]:
        async with self.client() as http:
            entries = await read_sitemap(http, f"{self.base_url}/sitemap.xml",
                                         sub_filter=lambda u: "imoveis" in u)
        results = {}
        for e in entries:
            loc = e["loc"]
            if "/imovel/" not in loc:
                continue
            slug = loc.rstrip("/").rsplit("/", 1)[-1]
            m = SLUG_RE.match(slug)
            pid = m.group("id") if m else slug
            results[pid] = {
                "source_property_id": pid,
                "url": loc,
                "lastmod": e.get("lastmod"),
                "slug_bedrooms": m.group("q") if m else None,
                "slug_area": m.group("area") if m else None,
                "slug_city": m.group("city") if m else None,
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
        m = TITLE_RE.match(raw.get("title") or "")
        type_name = m.group("type") if m else ""
        hood = m.group("hood") if m else None
        city = m.group("city") if m else (raw.get("slug_city") or "").replace("-", " ").title()
        status = (raw.get("status") or "").lower()
        sale, rent = raw.get("sale_price"), raw.get("rent_price")
        if sale or ("venda" in status and not rent):
            business, price = "sale", sale
        else:
            business, price = "rent", rent
        return make_property(
            source_property_id=raw["id"],
            source_url=raw["url"],
            business_type=business,
            property_type=normalize_property_type(type_name or raw.get("title") or ""),
            title=raw.get("title"),
            description=raw.get("description"),
            price=price,
            iptu=raw.get("iptu"),
            condominium_fee=raw.get("condo"),
            city=city,
            neighborhood=hood,
            bedrooms=raw.get("bedrooms") or raw.get("slug_bedrooms"),
            suites=raw.get("suites"),
            bathrooms=raw.get("bathrooms"),
            garage_spaces=raw.get("garage"),
            total_area=raw.get("area") or raw.get("slug_area"),
            images=raw.get("images"),
        )
