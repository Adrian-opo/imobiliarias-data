"""
CLI de operação (não precisa de Redis/Celery):

    python -m app.cli sources                 # lista fontes e qual scraper atende cada uma
    python -m app.cli sync-sources            # cadastra fontes de scrapers registrados que faltam no banco
    python -m app.cli scrape                  # coleta todas as fontes ativas, em sequência
    python -m app.cli scrape -s valentim -s g3  # só algumas (por chave do registro ou parte do nome)
    python -m app.cli scrape --json           # imprime o resumo em JSON
"""
from __future__ import annotations

import argparse
import json
import logging
import sys

from app.database import SessionLocal
from app.models.city import City
from app.models.source import Source
from app.scrapers.registry import get_all_scrapers
from app.services.scrape_runner import resolve_scraper, run_source_scrape


def _setup_logging(verbose: bool) -> None:
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        format="%(asctime)s %(levelname)-7s %(name)s: %(message)s",
    )
    logging.getLogger("httpx").setLevel(logging.WARNING)


def cmd_sources(_args) -> int:
    db = SessionLocal()
    try:
        for s in db.query(Source).order_by(Source.name).all():
            cls = resolve_scraper(s)
            print(f"{'✔' if s.is_active else '✘'} {s.name:<28} {s.base_url:<42} "
                  f"{cls.__name__ if cls else '— sem scraper —'}")
    finally:
        db.close()
    return 0


def cmd_sync_sources(_args) -> int:
    db = SessionLocal()
    try:
        city = db.query(City).filter(City.slug == "ji-parana").first()
        known = {(s.base_url or "").rstrip("/") for s in db.query(Source).all()}
        added = 0
        for key, cls in sorted(get_all_scrapers().items()):
            url = getattr(cls, "default_url", "")
            if not url or url.rstrip("/") in known:
                continue
            if any(resolve_scraper(s) is cls for s in db.query(Source).all()):
                continue
            db.add(Source(name=cls.source_name, base_url=url, platform=cls.platform,
                          city_id=city.id if city else None, is_active=True))
            added += 1
            print(f"+ {cls.source_name} ({url})")
        db.commit()
        print(f"{added} fonte(s) adicionada(s)")
    finally:
        db.close()
    return 0


def _match(source: Source, wanted: list[str]) -> bool:
    if not wanted:
        return True
    cls = resolve_scraper(source)
    keys = {k for k, v in get_all_scrapers().items() if v is cls}
    name = source.name.lower()
    return any(w.lower() in keys or w.lower() in name for w in wanted)


def cmd_fix_neighborhoods(args) -> int:
    from app.services.property_service import canonicalize_neighborhoods
    db = SessionLocal()
    try:
        print(f"{canonicalize_neighborhoods(db)} imóveis ajustados")
    finally:
        db.close()
    return 0


def cmd_scrape(args) -> int:
    db = SessionLocal()
    results = []
    try:
        sources = db.query(Source).filter(Source.is_active.is_(True)).order_by(Source.name).all()
        for source in sources:
            if not _match(source, args.source or []):
                continue
            try:
                results.append(run_source_scrape(db, source, max_details=args.max_details))
            except Exception as exc:  # noqa: BLE001
                logging.exception("Falha inesperada em %s", source.name)
                db.rollback()
                results.append({"source": source.name, "status": "crashed", "error": str(exc)[:300]})
    finally:
        db.close()

    if args.json:
        print(json.dumps(results, ensure_ascii=False, indent=2, default=str))
    else:
        print(f"\n{'Fonte':<28} {'status':<9} {'achados':>7} {'novos':>6} {'atualiz.':>8} {'remov.':>6} {'erros':>5} {'seg':>6}")
        for r in results:
            print(f"{r['source']:<28} {r.get('status',''):<9} {r.get('found',0):>7} {r.get('new',0):>6} "
                  f"{r.get('updated',0):>8} {r.get('removed',0):>6} {r.get('errors',0):>5} {r.get('seconds',0):>6}")
    return 0 if all(r.get("status") in ("success", "partial") for r in results) else 1


def cmd_alerts(_args) -> int:
    from app.services.alerts import process_alerts
    db = SessionLocal()
    try:
        print(process_alerts(db))
    finally:
        db.close()
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.cli", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("-v", "--verbose", action="store_true")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("sources").set_defaults(func=cmd_sources)
    sub.add_parser("fix-neighborhoods", help="unifica grafias de bairros").set_defaults(func=cmd_fix_neighborhoods)
    sub.add_parser("sync-sources").set_defaults(func=cmd_sync_sources)
    sub.add_parser("alerts", help="envia os alertas de busca pendentes").set_defaults(func=cmd_alerts)
    p = sub.add_parser("scrape")
    p.add_argument("-s", "--source", action="append", help="chave do scraper ou parte do nome (repetível)")
    p.add_argument("--max-details", type=int, default=None, help="teto de páginas de detalhe por fonte")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_scrape)
    args = parser.parse_args(argv)
    _setup_logging(args.verbose)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
