"""
Scraper genérico para sites da plataforma **Imonov / Si9** (ASP clássico).

- Listagem: páginas de filtro (padrão de URL varia por site, configurável em
  `listing_patterns`) com links `/imovel/{venda|locacao}/{tipo}/{cidade-uf}/{bairro}/{slug}/{id}`.
  A própria URL já traz finalidade, tipo, cidade e bairro.
- Detalhe: necessário para preço/quartos/descrição/galeria (o card nem sempre tem
  preço). O parser corta a página antes de "Imóveis relacionados/similares" para não
  misturar dados de outros imóveis (bug do scraper antigo da Habitare, que gravava a
  descrição inteira no campo bairro e derrubava a coleta).

Usado por: Arrimo Imóveis, Habitare.
"""
from __future__ import annotations

import html as htmlmod
import logging
import re
from typing import Optional

from parsel import Selector

from app.config import settings
from app.scrapers.base import BaseScraper
from app.scrapers.fetcher import FetchError
from app.services.normalize import clean_text, make_property, normalize_property_type, smart_title

logger = logging.getLogger(__name__)

LINK_RE = re.compile(r"/imovel/(venda|locacao)/([^/]+)/([^/]+)/([^/]*)/([^/]+)/(\d+)/?$")
RELATED_RE = re.compile(r"Im(?:&oacute;|&#243;|ó)veis\s+(?:relacionados|similares)", re.I)


def _slug_name(slug: str) -> str:
    return " ".join(w.capitalize() for w in slug.strip("-").replace("-", " ").split())


def _label_number(text: str, labels: str) -> Optional[str]:
    m = re.search(r"(?:" + labels + r")\s*:?\s*\n?\s*(\d+)", text, re.I)
    if m:
        return m.group(1)
    m = re.search(r"(\d+)\s*\n?\s*(?:" + labels + r")", text, re.I)
    return m.group(1) if m else None


def parse_detail(html: str, url: str) -> dict:
    cut = RELATED_RE.search(html)
    main = html[: cut.start()] if cut else html
    sel = Selector(text=main)
    full = Selector(text=html)
    text = "\n".join(t.strip() for t in sel.xpath("//body//text()[not(ancestor::script) and not(ancestor::style) and not(ancestor::option)]").getall() if t.strip())
    text = htmlmod.unescape(text)

    og_title = full.css('meta[property="og:title"]::attr(content)').get() or ""
    title = re.sub(r"\s+-\s+[^-]*(imobili|im[óo]veis)[^-]*$", "", htmlmod.unescape(og_title), flags=re.I).strip()
    desc = full.css('meta[name="description"]::attr(content)').get() or ""
    desc = htmlmod.unescape(re.sub(r"<br\s*/?>", "\n", desc, flags=re.I))
    desc = re.sub(r"<[^>]+>", "", desc)
    desc = re.sub(r"\n\s*\n+", "\n\n", desc).strip()

    pm = re.search(r"R\$\s*([\d.]+,\d{2})", text)
    images = []
    for src in sel.css("img::attr(src), img::attr(data-src), a::attr(href)").getall():
        if src and re.search(r"/fotos/.+\.(?:jpe?g|png|webp)$", src, re.I) and "_thumb" not in src:
            images.append(src)
    og_img = full.css('meta[property="og:image"]::attr(content)').get()
    if og_img:
        images.insert(0, og_img.replace("_thumb", ""))

    area_land = re.search(r"[ÁA]rea\s+(?:do\s+)?Terreno\s*:?\s*([\d.,]+)", text, re.I)
    area_built = re.search(r"[ÁA]rea\s+(?:Constru[íi]da|[ÚU]til|Privativa)\s*:?\s*([\d.,]+)", text, re.I)
    area_total = re.search(r"[ÁA]rea\s+Total\s*:?\s*([\d.,]+)", text, re.I)
    return {
        "title": title or None,
        "description": desc or None,
        "price": pm.group(1) if pm else None,
        "bedrooms": _label_number(text, r"Quartos?|Quarto\(s\)|Dormit[óo]rios?"),
        "suites": _label_number(text, r"Su[íi]tes?|Su[íi]te\(s\)"),
        "bathrooms": _label_number(text, r"Banheiros?|Banheiro\(s\)"),
        "garage": _label_number(text, r"Vagas?(?:\s+Garagem)?|Garage(?:m|ns)|Vaga\(s\)|Garagem\(s\)"),
        "land_area": area_land.group(1) if area_land else None,
        "built_area": area_built.group(1) if area_built else None,
        "area": area_total.group(1) if area_total else None,
        "images": list(dict.fromkeys(images)),
    }


class ImonovScraper(BaseScraper):
    platform = "Imonov"
    listing_only = False
    # Padrões de URL de listagem: {fin} = venda|locacao, {page} = número da página.
    listing_patterns: tuple[str, ...] = ()

    async def scrape_listings(self, page_offset: int = 0) -> list[dict]:
        results: dict[str, dict] = {}
        complete = True
        async with self.client() as http:
            for fin in ("venda", "locacao"):
                for pattern in self.listing_patterns:
                    for page in range(1, settings.scrape_max_listing_pages + 1):
                        url = self.base_url + pattern.format(fin=fin, page=page)
                        try:
                            html = await http.get_text(url)
                        except FetchError as exc:
                            logger.error("%s: falha em %s: %s", self.source_name, url, exc)
                            complete = False
                            break
                        sel = Selector(text=html)
                        new = 0
                        for a in sel.css("a[href*='/imovel/']"):
                            href = (a.attrib.get("href") or "").split("?")[0]
                            path = re.sub(r"^https?://[^/]+", "", href)
                            m = LINK_RE.search(path)
                            if not m:
                                continue
                            business, type_slug, city_slug, hood_slug, _slug, pid = m.groups()
                            if pid in results:
                                continue
                            card_text = clean_text(" ".join(a.css("::text").getall())) or ""
                            pm = re.search(r"R\$\s*([\d.]+,\d{2})", card_text)
                            results[pid] = {
                                "source_property_id": pid,
                                "url": f"{self.base_url}{path}",
                                "business": "rent" if business == "locacao" else "sale",
                                "type_slug": type_slug,
                                "city_slug": city_slug,
                                "hood_slug": hood_slug,
                                "card_price": pm.group(1) if pm else None,
                                "card_image": a.css("img::attr(src)").get(),
                            }
                            new += 1
                        logger.info("%s: %s p%d -> %d novos", self.source_name, fin, page, new)
                        if new == 0:
                            break
                    else:
                        complete = False
        self.full_coverage = complete
        logger.info("%s: %d imóveis únicos na listagem", self.source_name, len(results))
        return list(results.values())

    async def scrape_detail(self, source_property_id: str, url: str, **listing) -> Optional[dict]:
        async with self.client() as http:
            html = await http.get_text(url)
        data = {k: v for k, v in parse_detail(html, url).items() if v not in (None, "", [])}
        return {**listing, **data, "id": source_property_id, "url": url}

    def normalize(self, raw: dict) -> Optional[dict]:
        if not raw:
            return None
        type_name = _slug_name(raw.get("type_slug") or "")
        city = _slug_name(re.sub(r"-[a-z]{2}$", "", raw.get("city_slug") or ""))
        hood = _slug_name(raw.get("hood_slug") or "") or None
        title = smart_title(raw.get("title")) or f"{type_name} – {hood or city}"
        ptype = normalize_property_type(type_name)
        if ptype == "outro":
            ptype = normalize_property_type(title)
        return make_property(
            source_property_id=raw["id"],
            source_url=raw["url"],
            business_type=raw.get("business"),
            property_type=ptype,
            title=title,
            description=raw.get("description"),
            price=raw.get("price") or raw.get("card_price"),
            city=city,
            neighborhood=hood,
            bedrooms=raw.get("bedrooms"),
            suites=raw.get("suites"),
            bathrooms=raw.get("bathrooms"),
            garage_spaces=raw.get("garage"),
            total_area=raw.get("area") or raw.get("built_area") or raw.get("land_area"),
            built_area=raw.get("built_area"),
            land_area=raw.get("land_area"),
            images=(raw.get("images") or []) + [raw.get("card_image")],
        )
