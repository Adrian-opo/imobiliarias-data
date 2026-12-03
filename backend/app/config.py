from pydantic_settings import BaseSettings
from typing import List
import json


class Settings(BaseSettings):
    app_name: str = "Imobiliarias Data"
    debug: bool = True
    secret_key: str = "change-me-in-production"
    # Token exigido (header X-Admin-Token) nas rotas de escrita. Vazio = rotas desativadas.
    admin_token: str = ""

    # Database
    database_url: str = "postgresql://imobiliarias:imobiliarias_secret@postgres:5432/imobiliarias"

    # Redis / Celery
    redis_url: str = "redis://redis:6379/0"
    celery_broker_url: str = "redis://redis:6379/0"
    celery_result_backend: str = "redis://redis:6379/0"

    # CORS
    cors_origins: str = '["*"]'

    @property
    def cors_origins_list(self) -> List[str]:
        return json.loads(self.cors_origins)

    # Celery Beat schedule times (UTC)
    scrape_schedule_hour_1: int = 12
    scrape_schedule_minute_1: int = 0
    scrape_schedule_hour_2: int = 18
    scrape_schedule_minute_2: int = 0

    # Scraping
    request_timeout: int = 30
    max_retries: int = 2
    scrape_interval_days: int = 7  # how many days without seeing = removed
    scrape_page_limit: int = 3
    # Intervalo aleatório entre requisições ao MESMO host (rate limit educado).
    scrape_delay_min_seconds: float = 1.5
    scrape_delay_max_seconds: float = 3.5
    scrape_playwright_concurrency: int = 1
    # Scrapers que dependem da página de detalhe: teto de detalhes por ciclo
    # (inéditos primeiro, depois os coletados há mais tempo).
    scrape_max_detail_pages_per_cycle: int = 40
    # Scrapers de listagem completa: teto de páginas por finalidade (segurança).
    scrape_max_listing_pages: int = 40
    scrape_respect_robots: bool = True
    scrape_max_listing_routes_per_cycle: int = 4

    # Site público (links nos e-mails, URLs das fotos enviadas pelos donos)
    public_base_url: str = "https://imoveis.adrianx.dev"
    # Botão "Apoie o projeto" (LivePix). Vazio = botão escondido.
    livepix_url: str = ""
    # Fotos dos anúncios diretos
    upload_dir: str = "/data/uploads"
    owner_listing_max_photos: int = 8
    owner_listing_max_photo_mb: int = 6

    # E-mail dos alertas: RESEND_API_KEY tem prioridade; senão SMTP_*; sem nenhum = alertas desligados.
    mail_from: str = "Imóveis Ji-Paraná <alertas@adrianx.dev>"
    resend_api_key: str = ""
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_ssl: bool = False  # True = SMTPS (465); False = STARTTLS
    alerts_max_per_email: int = 5
    alerts_check_minute: int = 30  # verificação horária (além do gatilho pós-coleta)

    # Playwright
    playwright_headless: bool = True

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


settings = Settings()
