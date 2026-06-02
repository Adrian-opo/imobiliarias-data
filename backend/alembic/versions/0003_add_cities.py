"""Add cities table, city_id to sources, seed cities + Ouro Preto sources

Revision ID: 0003
Revises: 0002
Create Date: 2026-06-02
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0003"
down_revision: Union[str, None] = "0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Create cities table
    op.create_table(
        "cities",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("state", sa.String(2), nullable=False, server_default="RO"),
        sa.Column("slug", sa.String(100), nullable=False, unique=True),
        sa.Column("created_at", sa.DateTime(timezone=True),
                   server_default=sa.func.now(), nullable=False),
    )

    # Add city_id to sources (nullable for backward compat)
    op.add_column(
        "sources",
        sa.Column("city_id", postgresql.UUID(as_uuid=True),
                   sa.ForeignKey("cities.id"), nullable=True),
    )
    op.create_index("idx_sources_city_id", "sources", ["city_id"])

    # Seed cities with deterministic UUIDs
    op.execute("""
        INSERT INTO cities (id, name, state, slug, created_at)
        VALUES
            ('a0eebc99-9c0b-4ef8-bb6d-6bb9bd380a11', 'Ji-Paraná', 'RO', 'ji-parana', now()),
            ('b0eebc99-9c0b-4ef8-bb6d-6bb9bd380a22', 'Ouro Preto do Oeste', 'RO', 'ouro-preto-do-oeste', now())
    """)

    # Associate existing sources with Ji-Paraná
    op.execute("""
        UPDATE sources
        SET city_id = 'a0eebc99-9c0b-4ef8-bb6d-6bb9bd380a11'
        WHERE city_id IS NULL
    """)

    # Seed Ouro Preto do Oeste sources
    op.execute("""
        INSERT INTO sources (id, name, base_url, platform, city_id, is_active, created_at)
        VALUES
            (gen_random_uuid(), 'Ouro Preto Imobiliária', 'https://ouropretoimobiliaria.com.br', 'Proprio', 'b0eebc99-9c0b-4ef8-bb6d-6bb9bd380a22', true, now()),
            (gen_random_uuid(), 'Terra Brasil Imobiliária', 'https://terrabrasilimob.com.br', 'Imonov', 'b0eebc99-9c0b-4ef8-bb6d-6bb9bd380a22', true, now()),
            (gen_random_uuid(), 'Bruno Silvério Corretor', 'https://brunosilveriocorretor.com.br', 'Proprio', 'b0eebc99-9c0b-4ef8-bb6d-6bb9bd380a22', true, now())
    """)


def downgrade() -> None:
    op.drop_index("idx_sources_city_id", table_name="sources")
    op.drop_column("sources", "city_id")
    op.drop_table("cities")
