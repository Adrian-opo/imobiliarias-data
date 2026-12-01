"""Scraper overhaul: lat/lng, índices, novas imobiliárias de Ji-Paraná, limpeza de fontes sem scraper

Revision ID: 0004
Revises: 0003
Create Date: 2026-11-30
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0004"
down_revision: Union[str, None] = "0003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

JIPA = "a0eebc99-9c0b-4ef8-bb6d-6bb9bd380a11"

NEW_SOURCES = [
    # (name, base_url, platform)
    ("Valentim Imoveis", "https://www.valentimimoveis.com", "Imobzi"),
    ("Dias Imoveis", "https://www.imoveisdias.com.br", "Imobzi"),
    ("Imobiliaria Calixto", "https://www.imobiliariacalixto.com.br", "Imobibrasil"),
    ("G3 Imoveis", "https://www.g3imoveisltda.com.br", "Imobibrasil"),
    ("Investt Imoveis", "https://investtimoveis.com", "Union"),
]

# Fontes de Ouro Preto do Oeste cadastradas na 0003 sem scraper próprio. Elas caíam
# (via fallback por plataforma) no scraper de OUTRA imobiliária e duplicavam imóveis.
NO_SCRAPER = ("Ouro Preto Imobiliária", "Terra Brasil Imobiliária", "Bruno Silvério Corretor")


def upgrade() -> None:
    op.add_column("properties", sa.Column("latitude", sa.Float(), nullable=True))
    op.add_column("properties", sa.Column("longitude", sa.Float(), nullable=True))
    op.create_index("idx_property_city", "properties", ["city"])
    op.create_index("idx_property_price", "properties", ["price"])
    op.add_column("scrape_runs", sa.Column("properties_removed", sa.Integer(),
                                           nullable=False, server_default="0"))

    conn = op.get_bind()
    for name, url, platform in NEW_SOURCES:
        conn.execute(sa.text("""
            INSERT INTO sources (id, name, base_url, platform, city_id, is_active, created_at)
            SELECT gen_random_uuid(), :name, :url, :platform, :city, true, now()
            WHERE NOT EXISTS (SELECT 1 FROM sources WHERE base_url = :url OR name = :name)
        """), {"name": name, "url": url, "platform": platform, "city": JIPA})

    # Plataformas corretas / domínio novo da Porto Real
    conn.execute(sa.text("UPDATE sources SET platform='Imobzi' WHERE name IN ('Imobiliaria Nogueira','Jardins Imobiliaria')"))
    conn.execute(sa.text("UPDATE sources SET platform='Imobibrasil' WHERE name = 'Achou Imoveis Ji-Parana'"))
    conn.execute(sa.text("UPDATE sources SET platform='Imonov' WHERE name IN ('Habitare Ji-Parana','Arrimo Imoveis')"))
    conn.execute(sa.text("UPDATE sources SET platform='Loft' WHERE name = 'Sadeq Imoveis'"))
    conn.execute(sa.text("""
        UPDATE sources SET base_url='https://www.portorealapp.com.br', platform='Proprio'
        WHERE base_url LIKE '%porto-real.com%'
    """))

    # Desativa fontes sem scraper e tira do ar os imóveis atribuídos a elas por engano
    for name in NO_SCRAPER:
        conn.execute(sa.text("UPDATE sources SET is_active=false WHERE name=:n"), {"n": name})
        conn.execute(sa.text("""
            UPDATE properties SET status='removed', is_new=false
            WHERE source_id IN (SELECT id FROM sources WHERE name=:n)
        """), {"n": name})


def downgrade() -> None:
    conn = op.get_bind()
    for name in NO_SCRAPER:
        conn.execute(sa.text("UPDATE sources SET is_active=true WHERE name=:n"), {"n": name})
    conn.execute(sa.text("UPDATE sources SET base_url='https://porto-real.com', platform='Kenlo' WHERE base_url LIKE '%portorealapp%'"))
    for name, url, _ in NEW_SOURCES:
        conn.execute(sa.text("""
            DELETE FROM property_images WHERE property_id IN (
              SELECT p.id FROM properties p JOIN sources s ON s.id=p.source_id WHERE s.base_url=:url)
        """), {"url": url})
        conn.execute(sa.text("DELETE FROM property_raws WHERE source_id IN (SELECT id FROM sources WHERE base_url=:url)"), {"url": url})
        conn.execute(sa.text("DELETE FROM properties WHERE source_id IN (SELECT id FROM sources WHERE base_url=:url)"), {"url": url})
        conn.execute(sa.text("DELETE FROM scrape_runs WHERE source_id IN (SELECT id FROM sources WHERE base_url=:url)"), {"url": url})
        conn.execute(sa.text("DELETE FROM sources WHERE base_url=:url"), {"url": url})
    op.drop_column("scrape_runs", "properties_removed")
    op.drop_index("idx_property_price", table_name="properties")
    op.drop_index("idx_property_city", table_name="properties")
    op.drop_column("properties", "longitude")
    op.drop_column("properties", "latitude")
