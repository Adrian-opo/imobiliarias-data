"""
Scraper registry: maps source names/platforms to scraper classes.

Scrapers register themselves via the @register_scraper decorator.
"""
from typing import Optional

from app.scrapers.base import BaseScraper

_registry: dict[str, type[BaseScraper]] = {}


def register_scraper(name: str):
    """Decorator to register a scraper class."""
    def decorator(cls):
        _registry[name.lower()] = cls
        return cls
    return decorator


def get_scraper(name: str) -> Optional[type[BaseScraper]]:
    """Get scraper class by name."""
    return _registry.get(name.lower())


def get_all_scrapers() -> dict[str, type[BaseScraper]]:
    """Get all registered scraper classes."""
    return dict(_registry)


def _domain(url: str) -> str:
    from urllib.parse import urlsplit
    host = urlsplit(url if "://" in url else f"https://{url}").netloc.lower()
    return host[4:] if host.startswith("www.") else host


def find_scraper_for(name: str, base_url: str) -> Optional[type[BaseScraper]]:
    """
    Resolve o scraper de uma Source de forma EXPLÍCITA:
    1) pelo domínio do base_url (atributo `domains` do scraper);
    2) pela chave do registro igual ao nome normalizado.
    Não há mais fallback por "plataforma": antes, fontes sem scraper próprio
    (ex.: Bruno Silvério, de Ouro Preto) caíam no scraper de outra imobiliária
    e duplicavam os imóveis dela.
    """
    import app.scrapers  # noqa: F401  garante que todos os scrapers foram registrados
    dom = _domain(base_url or "")
    for cls in _registry.values():
        if any(dom == d or dom.endswith("." + d) for d in getattr(cls, "domains", ())):
            return cls
    key = (name or "").lower().replace(" ", "_")
    return _registry.get(key)
