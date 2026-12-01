"""
Scraper genérico para sites da plataforma **Imobibrasil** (PHP SSR).

Listagem: `/imovel/venda/?pag=N` e `/imovel/locacao/?pag=N` (15 cards por página).
Cada card `div.imovelcard` traz: finalidade, "Bairro, Cidade / UF", tipo e ref,
quartos/banheiros/vagas/suítes/áreas, preço, resumo da descrição, foto de capa
e um JSON-LD com nome, URL e imagem. Isso basta para o agregador, então não
abrimos a página de detalhe de cada imóvel (1 requisição = 15 imóveis).

Usado por: Achou Imóveis, Imobiliária Calixto, G3 Imóveis.
"""
from __future__ import annotations

import html as htmlmod
import json
import logging
import math
import re
import unicodedata
from typing import Optional

from parsel import Selector

from app.config import settings
from app.scrapers.base import BaseScraper
from app.scrapers.fetcher import FetchError
from app.services.normalize import clean_text, make_property, normalize_property_type

logger = logging.getLogger(__name__)

SECTIONS = (("venda", "sale"), ("locacao", "rent"))
TOTAL_RE = re.compile(r"(\d+)(?:\s|</?strong>)*im(?:&oacute;|ó)veis\s+encontrados", re.I)


def _plain(text: str) -> str:
    t = unicodedata.normalize("NFD", text.lower())
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


def parse_cards(html: str, base_url: str, business: str) -> list[dict]:
    sel = Selector(text=html)
    out = []
    for card in sel.css("div.imovelcard"):
        href = card.attrib.get("data-link") or card.css("a::attr(href)").get() or ""
        m = re.search(r"/imovel/(\d+)", href)
        if not m:
            continue
        pid = m.group(1)
        url = href if href.startswith("http") else f"{base_url}{href}"
        raw: dict = {"id": pid, "url": url, "business": business}

        tag = clean_text(" ".join(card.css(".imovelcard__info__tag ::text").getall())) or ""
        if "loca" in _plain(tag) or "alug" in _plain(tag):
            raw["business"] = "rent"
        elif "venda" in _plain(tag):
            raw["business"] = "sale"

        local = clean_text(" ".join(card.css(".imovelcard__info__local ::text").getall())) or ""
        # "Bairro, Cidade / UF"
        lm = re.match(r"\s*(.*?),\s*([^,/]+?)\s*/\s*([A-Z]{2})\s*$", local)
        if lm:
            raw["neighborhood"] = lm.group(1).strip() or None
            raw["city"] = lm.group(2).strip()
            raw["state"] = lm.group(3)
        ref_text = clean_text(" ".join(card.css(".imovelcard__info__ref ::text").getall())) or ""
        rm = re.search(r"Ref:?\s*([\w.-]+)", ref_text, re.I)
        raw["ref"] = rm.group(1) if rm else None
        raw["type_text"] = re.sub(r"^.*?-\s*", "", ref_text) if rm else ref_text

        for feat in card.css(".imovelcard__info__feature"):
            value = clean_text(" ".join(feat.css("b ::text").getall())) or ""
            label = _plain(clean_text(" ".join(feat.css("p ::text").getall())) or "")
            label = label.replace(_plain(value), "").strip()
            if "dormit" in label or "quarto" in label:
                raw["bedrooms"] = value
            elif "suite" in label:
                raw["suites"] = value
            elif "banheiro" in label:
                raw["bathrooms"] = value
            elif "vaga" in label or "garag" in label:
                raw["garage"] = value
            elif "valor m" in label:
                continue
            elif "constru" in label or "util" in label:
                raw["built_area"] = value
            elif "terreno" in label:
                raw["land_area"] = value
            elif "area" in label:
                raw["area"] = value

        price = clean_text(" ".join(card.css(".imovelcard__valor__valor ::text").getall()))
        raw["price"] = price
        desc = " ".join(card.css(".imovelcard__info__tab__content__descricao ::text").getall())
        raw["description"] = htmlmod.unescape(desc).strip() or None
        raw["image"] = card.css(".imovelcard__img img::attr(src)").get()

        # JSON-LD logo após o card (nome descritivo + imagem em alta)
        for ld_text in card.xpath("following-sibling::script[@type='application/ld+json'][1]/text()").getall():
            try:
                ld = json.loads(ld_text)
                obj = ld.get("object") or {}
                raw["title"] = obj.get("name")
                raw["image_hd"] = obj.get("image")
                if not raw.get("price") and ld.get("price"):
                    raw["price"] = ld["price"]
            except (ValueError, AttributeError):
                pass
        out.append(raw)
    return out


class ImobibrasilScraper(BaseScraper):
    platform = "Imobibrasil"
    listing_only = True
    per_page_hint = 15

    async def scrape_listings(self, page_offset: int = 0) -> list[dict]:
        results: dict[str, dict] = {}
        complete = True
        max_pages = settings.scrape_max_listing_pages
        async with self.client() as http:
            for section, business in SECTIONS:
                page, total_pages = 1, 1
                while page <= total_pages:
                    if page > max_pages:
                        complete = False
                        break
                    url = f"{self.base_url}/imovel/{section}/?pag={page}"
                    try:
                        html = await http.get_text(url)
                    except FetchError as exc:
                        logger.error("%s: falha em %s: %s", self.source_name, url, exc)
                        complete = False
                        break
                    tm = TOTAL_RE.search(html)
                    total = int(tm.group(1)) if tm else 0
                    cards = parse_cards(html, self.base_url, business)
                    if page == 1:
                        total_pages = max(1, math.ceil(total / max(len(cards), 1))) if total else 1
                    logger.info("%s: %s página %d/%d -> %d cards (total %d)",
                                self.source_name, section, page, total_pages, len(cards), total)
                    if not cards:
                        break
                    for raw in cards:
                        results.setdefault(raw["id"], {"source_property_id": raw["id"], "url": raw["url"], "raw": raw})
                    page += 1
        self.full_coverage = complete
        logger.info("%s: %d imóveis únicos (cobertura completa=%s)", self.source_name, len(results), complete)
        return list(results.values())

    def normalize(self, raw: dict) -> Optional[dict]:
        if not raw:
            return None
        type_text = (raw.get("type_text") or "").strip()
        ld_title = raw.get("title") or ""
        ptype = normalize_property_type(type_text or ld_title.split(",")[0])
        if ptype == "outro" and ld_title:
            ptype = normalize_property_type(ld_title.split(",")[0])
        neighborhood = raw.get("neighborhood")
        if not neighborhood:
            m = re.search(r"bairro\s+([^,]+)", ld_title, re.I)
            neighborhood = m.group(1).strip() if m else None
        city = raw.get("city")
        if not city:
            m = re.search(r",\s*em\s+([^,]+),", ld_title)
            city = m.group(1).strip() if m else None
        label = type_text or (ld_title.split(" para ")[0] if ld_title else "Imóvel")
        action = "para alugar" if raw.get("business") == "rent" else "à venda"
        where = ", ".join(x for x in [neighborhood, city or "Ji-Paraná"] if x)
        title = f"{label} {action} – {where}"
        images = [raw.get("image_hd"), raw.get("image")]
        desc = raw.get("description")
        if desc and desc.endswith("..."):
            desc = desc  # resumo do card; o link leva ao anúncio completo
        return make_property(
            source_property_id=raw["id"],
            source_url=raw["url"],
            business_type=raw.get("business"),
            property_type=ptype,
            title=title,
            description=desc,
            price=raw.get("price"),
            city=city,
            state=raw.get("state") or "RO",
            neighborhood=neighborhood,
            bedrooms=raw.get("bedrooms"),
            suites=raw.get("suites"),
            bathrooms=raw.get("bathrooms"),
            garage_spaces=raw.get("garage"),
            total_area=raw.get("area") or raw.get("built_area") or raw.get("land_area"),
            built_area=raw.get("built_area"),
            land_area=raw.get("land_area"),
            images=[i for i in images if i],
        )
