"""Utilitário para ler sitemaps XML (inclusive índices de sitemap)."""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET

from app.scrapers.fetcher import PoliteClient

NS = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9",
      "image": "http://www.google.com/schemas/sitemap-image/1.1"}


def parse_sitemap(xml: str) -> tuple[list[str], list[dict]]:
    """Retorna (sub-sitemaps, urls) — cada url é {loc, lastmod, image, caption}."""
    xml = re.sub(r"^\s+", "", xml)
    root = ET.fromstring(xml.encode("utf-8"))
    subs = [(e.text or "").strip() for e in root.findall("sm:sitemap/sm:loc", NS)]
    urls = []
    for u in root.findall("sm:url", NS):
        loc = (u.findtext("sm:loc", default="", namespaces=NS) or "").strip()
        if not loc:
            continue
        urls.append({
            "loc": loc,
            "lastmod": (u.findtext("sm:lastmod", default="", namespaces=NS) or "").strip() or None,
            "image": (u.findtext("image:image/image:loc", default="", namespaces=NS) or "").strip() or None,
            "caption": (u.findtext("image:image/image:caption", default="", namespaces=NS) or "").strip() or None,
        })
    return [s for s in subs if s], urls


async def read_sitemap(http: PoliteClient, url: str, *, sub_filter=None, max_depth: int = 2) -> list[dict]:
    subs, urls = parse_sitemap(await http.get_text(url))
    if max_depth > 0:
        for sub in subs:
            if sub_filter is None or sub_filter(sub):
                urls.extend(await read_sitemap(http, sub, sub_filter=sub_filter, max_depth=max_depth - 1))
    return urls
