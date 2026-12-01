"""
Scraper genérico para sites da **Union Softwares** (uso.com.br / Tokko).

Listagem: `/comprar/quantidade-48/pagina-N/` e `/alugar/quantidade-48/pagina-N/`.
URLs de imóvel: `/{comprar|alugar}/{uf}/{cidade}/{bairro}/{tipo}/{id}` — a própria URL
já traz finalidade, cidade, bairro e tipo. O card (o <a> que envolve o imóvel) traz
preço, quartos/suítes/banheiros/vagas, áreas, referência e fotos. O RSS `/feed`
(1 requisição) complementa com a descrição completa.

Os templates variam entre sites (City x Investt), então o parser é baseado em
texto/regex dentro do card, não em classes CSS específicas.

Usado por: City Imóveis, Investt Imóveis.
"""
from __future__ import annotations

import logging
import math
import re
from typing import Optional

from parsel import Selector

from app.config import settings
from app.scrapers.base import BaseScraper
from app.scrapers.fetcher import FetchError
from app.services.normalize import (
    clean_text, make_property, normalize_city, normalize_property_type, smart_title,
)

logger = logging.getLogger(__name__)

PER_PAGE = 48
SECTIONS = (("comprar", "sale"), ("alugar", "rent"))
LINK_RE = re.compile(r"^/(comprar|alugar)/([a-z]{2})/([^/]+)/([^/]+)/([^/]+)/(\d+)/?$")
TOTAL_RE = re.compile(r"(\d[\d.]*)\s*(?:Im[óo]veis[^<]{0,30}encontrados|resultados?\s+encontrados)", re.I)


def _slug_to_name(slug: str) -> str:
    return " ".join(w.capitalize() for w in slug.replace("-", " ").split())


def _num_before(text: str, words: str) -> Optional[str]:
    m = re.search(r"(\d+)\s*(?:" + words + r")", text, re.I)
    return m.group(1) if m else None


def _area_before(text: str, words: str) -> Optional[str]:
    m = re.search(r"(\d[\d.,]*)\s*m²\s*(?:de\s*)?(?:área\s*)?(?:" + words + r")", text, re.I)
    return m.group(1) if m else None


def parse_cards(html: str, base_url: str) -> list[dict]:
    sel = Selector(text=html)
    cards: dict[str, dict] = {}
    for a in sel.css("a[href]"):
        href = (a.attrib.get("href") or "").split("?")[0]
        if href.startswith("http"):
            href = re.sub(r"^https?://[^/]+", "", href)
        m = LINK_RE.match(href)
        if not m:
            continue
        section, uf, city_slug, hood_slug, type_slug, pid = m.groups()
        text = clean_text(" ".join(a.css("::text").getall())) or ""
        if len(text) < 10:  # links "ver mais" etc.
            continue
        imgs = [s for s in a.css("img::attr(src), img::attr(data-src), img::attr(data-original)").getall()
                if s and s.startswith("http")]
        raw = cards.get(pid) or {
            "id": pid,
            "url": f"{base_url}{href}",
            "business": "rent" if section == "alugar" else "sale",
            "state": uf.upper(),
            "city_slug": city_slug,
            "hood_slug": hood_slug,
            "type_slug": type_slug,
        }
        raw["images"] = list(dict.fromkeys((raw.get("images") or []) + imgs))
        if len(text) > len(raw.get("text") or ""):
            raw["text"] = text
            raw["heading"] = clean_text(" ".join(a.css("h3 ::text, h2 ::text").getall()))
            raw["location"] = clean_text(" ".join(a.css("h4 ::text, .localizacao ::text").getall()))
            raw["description"] = clean_text(" ".join(a.css(".descricao ::text").getall()))
            raw["price_text"] = clean_text(" ".join(a.css(
                ".valor ::text, .valor_novo ::text, [class*=valor] ::text").getall()))
        cards[pid] = raw

    for raw in cards.values():
        text = raw.get("text") or ""
        desc = raw.get("description") or ""
        if desc and desc in text:
            text = text.replace(desc, " ")  # features só da parte estruturada do card
        price_txt = raw.get("price_text") or text
        pm = re.search(r"R\$\s*([\d.]+(?:,\d{2})?)", price_txt)
        raw["price"] = pm.group(1) if pm else None
        raw["bedrooms"] = _num_before(text, r"quartos?|dormit[óo]rios?")
        raw["suites"] = _num_before(text, r"su[íi]tes?")
        raw["bathrooms"] = _num_before(text, r"banheiros?")
        raw["garage"] = _num_before(text, r"vagas?")
        raw["built_area"] = _area_before(text, r"constru[íi]da|[úu]til|privativa")
        raw["land_area"] = _area_before(text, r"terreno")
        raw["area"] = _area_before(text, r"total") or (
            re.search(r"(\d[\d.,]*)\s*m²", text).group(1) if re.search(r"(\d[\d.,]*)\s*m²", text) else None)
        rm = re.search(r"Ref\.?:?\s*([A-Z0-9-]+)", text)
        raw["ref"] = rm.group(1) if rm else None
        loc = raw.get("location") or ""
        lm = re.match(r"(.+?)\s+-\s+(.+?)\s*/\s*[A-Z]{2}", loc)
        raw["neighborhood"] = lm.group(1) if lm else _slug_to_name(raw["hood_slug"])
        raw["city"] = lm.group(2) if lm else _slug_to_name(raw["city_slug"])
    return list(cards.values())


def parse_feed(xml: str) -> dict[str, str]:
    """id -> descrição completa, a partir do RSS /feed."""
    out: dict[str, str] = {}
    for item in re.findall(r"<item>(.*?)</item>", xml, re.S):
        m = re.search(r'href="/(?:comprar|alugar)/[^"]*/(\d+)"', item)
        d = re.search(r"<description><!\[CDATA\[(.*?)\]\]></description>", item, re.S)
        if m and d:
            desc = re.sub(r"\n\s*\n+", "\n\n", d.group(1)).strip()
            desc = re.sub(r"\s*Informações podem ser alteradas sem aviso prévio.*$", "", desc, flags=re.S).strip()
            out[m.group(1)] = desc
    return out


class UnionScraper(BaseScraper):
    platform = "Union"
    listing_only = True
    only_cities: tuple[str, ...] = ()  # slugs de cidade para manter (vazio = todas)

    async def scrape_listings(self, page_offset: int = 0) -> list[dict]:
        results: dict[str, dict] = {}
        complete = True
        max_pages = settings.scrape_max_listing_pages
        async with self.client() as http:
            for section, _business in SECTIONS:
                page, total_pages = 1, 1
                while page <= total_pages:
                    if page > max_pages:
                        complete = False
                        break
                    url = f"{self.base_url}/{section}/quantidade-{PER_PAGE}/pagina-{page}/"
                    try:
                        html = await http.get_text(url)
                    except FetchError as exc:
                        logger.error("%s: falha em %s: %s", self.source_name, url, exc)
                        complete = False
                        break
                    cards = parse_cards(html, self.base_url)
                    if page == 1:
                        tm = TOTAL_RE.search(re.sub(r"<[^>]+>", " ", html))
                        total = int(tm.group(1).replace(".", "")) if tm else 0
                        total_pages = max(1, math.ceil(total / PER_PAGE)) if total else 1
                        # sem contador: continua enquanto vier página cheia
                        if not total and len(cards) >= PER_PAGE - 1:
                            total_pages = max_pages
                    logger.info("%s: %s página %d/%d -> %d cards", self.source_name, section,
                                page, total_pages, len(cards))
                    new = 0
                    for raw in cards:
                        if raw["id"] not in results:
                            new += 1
                            results[raw["id"]] = {"source_property_id": raw["id"], "url": raw["url"], "raw": raw}
                    if not cards or new == 0:
                        break
                    page += 1
            # descrições completas via RSS (1 requisição)
            try:
                feed = parse_feed(await http.get_text(f"{self.base_url}/feed"))
                for pid, desc in feed.items():
                    if pid in results and desc:
                        results[pid]["raw"]["full_description"] = desc
                logger.info("%s: feed com %d descrições", self.source_name, len(feed))
            except FetchError as exc:
                logger.warning("%s: feed indisponível: %s", self.source_name, exc)

        if self.only_cities:
            results = {k: v for k, v in results.items() if v["raw"].get("city_slug") in self.only_cities}
        self.full_coverage = complete
        logger.info("%s: %d imóveis únicos (cobertura completa=%s)", self.source_name, len(results), complete)
        return list(results.values())

    def normalize(self, raw: dict) -> Optional[dict]:
        if not raw:
            return None
        type_name = _slug_to_name(raw.get("type_slug") or "")
        ptype = normalize_property_type(type_name)
        heading = raw.get("heading") or ""
        action = "para alugar" if raw.get("business") == "rent" else "à venda"
        city = normalize_city(raw.get("city")) or "Ji-Paraná"
        if heading and len(heading) > 12 and " " in heading:
            title = smart_title(heading)
        else:
            title = f"{type_name} {action} – {raw.get('neighborhood')}, {city}"
        return make_property(
            source_property_id=raw["id"],
            source_url=raw["url"],
            business_type=raw.get("business"),
            property_type=ptype,
            title=title,
            description=raw.get("full_description") or raw.get("description"),
            price=raw.get("price"),
            city=raw.get("city"),
            state=raw.get("state") or "RO",
            neighborhood=raw.get("neighborhood"),
            bedrooms=raw.get("bedrooms"),
            suites=raw.get("suites"),
            bathrooms=raw.get("bathrooms"),
            garage_spaces=raw.get("garage"),
            total_area=raw.get("area") or raw.get("built_area") or raw.get("land_area"),
            built_area=raw.get("built_area"),
            land_area=raw.get("land_area"),
            images=raw.get("images"),
        )
