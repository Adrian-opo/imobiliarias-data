"""
Orquestra a coleta de UMA fonte (usado pelo Celery e pela CLI).

Fluxo:
1. Resolve o scraper pela URL/nome da fonte (sem fallback "por plataforma").
2. scrape_listings() — dedupe por source_property_id.
3. Scrapers "listing_only" já trazem os dados completos; os demais buscam o detalhe
   priorizando imóveis inéditos e os coletados há mais tempo (teto por ciclo).
   Os que ficaram de fora mas apareceram na listagem são apenas "tocados" (last_seen_at).
4. Normaliza e faz upsert de cada imóvel dentro de um SAVEPOINT: um item ruim não
   derruba a coleta inteira (antes um bairro gigante abortava a transação toda).
5. Snapshot bruto (PropertyRaw) só quando o imóvel é novo ou mudou (content_hash).
6. Marca removidos (imediato se a cobertura foi completa; senão após 3 dias).
7. Registra tudo em ScrapeRun.
"""
from __future__ import annotations

import asyncio
import logging
import time
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy.orm import Session

from app.config import settings
from app.models.property import Property
from app.models.property_raw import PropertyRaw
from app.models.scrape_run import ScrapeRun, ScrapeRunStatus
from app.models.source import Source
from app.scrapers.base import BaseScraper
from app.scrapers.registry import find_scraper_for
from app.services.property_service import (
    canonicalize_neighborhoods,
    mark_removed_properties,
    touch_properties,
    upsert_property,
)

logger = logging.getLogger(__name__)


def resolve_scraper(source: Source) -> Optional[type[BaseScraper]]:
    return find_scraper_for(source.name, source.base_url)


async def _collect(scraper: BaseScraper, known: dict[str, tuple], max_details: int,
                   page_offset: int) -> tuple[list[dict], list[dict], set[str], list[dict]]:
    """known: {pid: (content_hash, last_scraped_at, status)}. Retorna (listings, raws, tocados, erros)."""
    errors: list[dict] = []
    listings_raw = await scraper.scrape_listings(page_offset=page_offset) or []
    listings: dict[str, dict] = {}
    for item in listings_raw:
        pid = str(item.get("source_property_id") or "").strip()
        url = item.get("url") or ""
        if not pid or not url or url.startswith("javascript"):
            continue
        listings.setdefault(pid, item)

    raws: list[dict] = []
    touched: set[str] = set()
    if scraper.listing_only:
        for pid, item in listings.items():
            if item.get("raw"):
                raws.append({"pid": pid, "url": item["url"], "raw": item["raw"]})
        return list(listings.values()), raws, touched, errors

    # Detalhe sob demanda: inéditos primeiro, depois os mais antigos.
    def priority(pid: str):
        k = known.get(pid)
        if k is None:
            return (0, 0.0)
        last = k[1]  # last_scraped_at
        return (1, last.timestamp() if last else 0.0)

    ordered = sorted(listings.keys(), key=priority)
    to_fetch, to_touch = ordered[:max_details], ordered[max_details:]
    touched = {pid for pid in to_touch if pid in known}
    for pid in to_fetch:
        item = listings[pid]
        extra = {k: v for k, v in item.items() if k not in ("source_property_id", "url")}
        try:
            raw = await scraper.scrape_detail(pid, item["url"], **extra)
        except Exception as exc:  # noqa: BLE001
            logger.warning("%s: detalhe falhou %s: %s", scraper.source_name, item["url"], exc)
            errors.append({"url": item["url"], "error": str(exc)[:300]})
            continue
        if raw:
            raws.append({"pid": pid, "url": item["url"], "raw": raw})
    return list(listings.values()), raws, touched, errors


def run_source_scrape(db: Session, source: Source, *, max_details: Optional[int] = None) -> dict:
    started = time.monotonic()
    run = ScrapeRun(source_id=source.id, started_at=datetime.now(timezone.utc),
                    status=ScrapeRunStatus.RUNNING)
    db.add(run)
    db.commit()

    scraper_cls = resolve_scraper(source)
    if not scraper_cls:
        run.status = ScrapeRunStatus.FAILED
        run.error_log = {"error": f"Nenhum scraper para {source.name} ({source.base_url})"}
        run.finished_at = datetime.now(timezone.utc)
        db.commit()
        logger.error("[Scrape] sem scraper para '%s' (%s)", source.name, source.base_url)
        return {"source": source.name, "status": "no_scraper"}

    scraper = scraper_cls(source.id, source.base_url)
    logger.info("[Scrape] '%s' -> %s", source.name, scraper_cls.__name__)

    known = {
        row[0]: (row[1], row[2], row[3])
        for row in db.query(Property.source_property_id, Property.content_hash,
                            Property.last_scraped_at, Property.status)
        .filter(Property.source_id == source.id).all()
    }
    page_offset = db.query(ScrapeRun).filter(
        ScrapeRun.source_id == source.id, ScrapeRun.status == ScrapeRunStatus.SUCCESS).count()

    try:
        listings, raws, touched, errors = asyncio.run(_collect(
            scraper, known, max_details or settings.scrape_max_detail_pages_per_cycle, page_offset))
    except Exception as exc:  # noqa: BLE001
        logger.exception("[Scrape] '%s': falha na listagem", source.name)
        run.status = ScrapeRunStatus.FAILED
        run.error_log = {"error": f"Listing failed: {exc}"[:2000]}
        run.finished_at = datetime.now(timezone.utc)
        db.commit()
        return {"source": source.name, "status": "failed", "error": str(exc)[:300]}

    new = updated = unchanged = skipped = 0
    seen: set[str] = set(touched)
    for entry in raws:
        try:
            normalized = scraper.normalize(entry["raw"])
        except Exception as exc:  # noqa: BLE001
            normalized = None
            errors.append({"url": entry["url"], "error": f"normalize: {exc}"[:300]})
        if not normalized:
            skipped += 1
            continue
        pid = normalized["source_property_id"]
        prev_hash = known.get(pid, (None,))[0]
        try:
            with db.begin_nested():
                fields = {k: v for k, v in normalized.items()
                          if k not in ("source_property_id", "source_url", "business_type",
                                       "property_type", "content_hash", "images")}
                prop, is_new = upsert_property(
                    db,
                    source_id=source.id,
                    source_property_id=pid,
                    source_url=normalized["source_url"],
                    business_type=normalized["business_type"],
                    property_type=normalized["property_type"],
                    content_hash=normalized.get("content_hash", ""),
                    images=normalized.get("images"),
                    **fields,
                )
                if is_new or prev_hash != normalized.get("content_hash"):
                    db.add(PropertyRaw(source_id=source.id, property_id=prop.id,
                                       raw_json=_jsonable(entry["raw"])))
        except Exception as exc:  # noqa: BLE001
            logger.warning("[Scrape] '%s': erro salvando %s: %s", source.name, pid, exc)
            errors.append({"url": entry["url"], "error": str(exc)[:300]})
            continue
        seen.add(pid)
        if is_new:
            new += 1
        elif prev_hash != normalized.get("content_hash"):
            updated += 1
        else:
            unchanged += 1

    touch_properties(db, source.id, touched)
    removed = 0
    listing_ids = {str(item.get("source_property_id")) for item in listings}
    if listings:  # nunca remove nada se a listagem veio vazia (site fora do ar / layout mudou)
        removed = mark_removed_properties(db, source.id, listing_ids | seen,
                                          full_coverage=scraper.full_coverage)

    saved = new + updated + unchanged
    if not listings:
        status = ScrapeRunStatus.FAILED
        errors.append({"error": "Nenhum imóvel encontrado na listagem (site mudou ou está fora do ar?)"})
    elif errors and saved:
        status = ScrapeRunStatus.PARTIAL
    elif errors:
        status = ScrapeRunStatus.FAILED
    else:
        status = ScrapeRunStatus.SUCCESS

    run.status = status
    run.finished_at = datetime.now(timezone.utc)
    run.properties_found = len(listings)
    run.properties_new = new
    run.properties_updated = updated
    run.properties_removed = removed
    if errors:
        run.error_log = {"errors": errors[:50]}
    db.commit()

    try:
        unified = canonicalize_neighborhoods(db)
        if unified:
            logger.info("[Scrape] %d imóveis tiveram o bairro unificado", unified)
    except Exception:  # noqa: BLE001 - etapa cosmética, não derruba a coleta
        db.rollback()
        logger.exception("Falha ao unificar bairros")

    result = {
        "source": source.name,
        "scraper": scraper_cls.__name__,
        "platform": scraper_cls.platform,
        "found": len(listings),
        "saved": saved,
        "new": new,
        "updated": updated,
        "unchanged": unchanged,
        "touched": len(touched),
        "skipped": skipped,
        "removed": removed,
        "errors": len(errors),
        "full_coverage": scraper.full_coverage,
        "status": status.value,
        "seconds": round(time.monotonic() - started, 1),
    }
    logger.info("[Scrape] %s", result)
    return result


def _jsonable(value):
    """Garante que o snapshot bruto é serializável em JSON."""
    import json
    try:
        json.dumps(value)
        return value
    except (TypeError, ValueError):
        return json.loads(json.dumps(value, default=str))
