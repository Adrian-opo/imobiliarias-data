"""
Tarefas Celery de coleta. A lógica fica em app.services.scrape_runner para poder
ser usada também pela CLI (`python -m app.cli scrape`), sem Redis/Celery.
"""
import logging
from uuid import UUID

from celery import shared_task

from app.database import SessionLocal
from app.models.source import Source
from app.services.alerts import process_alerts
from app.services.scrape_runner import run_source_scrape

logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=2, default_retry_delay=300)
def run_scrape(self, source_id: str):
    db = SessionLocal()
    try:
        source = db.query(Source).filter(Source.id == UUID(source_id)).first()
        if not source:
            return {"error": "Source not found"}
        if not source.is_active:
            return {"status": "skipped", "reason": "inactive", "source": source.name}
        result = run_source_scrape(db, source)
        if result.get("new"):
            process_search_alerts.delay()
        # Só re-tenta falhas totais de listagem (ex.: site fora do ar momentaneamente).
        if result.get("status") == "failed" and result.get("error"):
            raise self.retry(exc=RuntimeError(result["error"]))
        return result
    finally:
        db.close()


@shared_task
def run_all_scrapes():
    """Dispara a coleta de todas as fontes ativas (Celery Beat, 12:00 e 18:00 UTC)."""
    db = SessionLocal()
    try:
        sources = db.query(Source).filter(Source.is_active.is_(True)).order_by(Source.name).all()
        results = []
        for source in sources:
            task = run_scrape.delay(str(source.id))
            results.append({"source": source.name, "task_id": task.id})
        logger.info("[ScrapeCycle] %d tarefas disparadas", len(results))
        return {"dispatched": len(results), "results": results}
    finally:
        db.close()


@shared_task
def process_search_alerts():
    """Envia os alertas de busca (após cada coleta com imóveis novos e de hora em hora)."""
    db = SessionLocal()
    try:
        return process_alerts(db)
    finally:
        db.close()
