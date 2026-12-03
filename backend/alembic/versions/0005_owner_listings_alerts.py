"""Anúncio direto do proprietário (com moderação) e alertas de busca por e-mail

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-03
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0005"
down_revision: Union[str, None] = "0004"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

DIRECT_SOURCE_ID = "d1ec7000-0000-4000-8000-000000000001"
JIPA = "a0eebc99-9c0b-4ef8-bb6d-6bb9bd380a11"


def upgrade() -> None:
    op.create_table(
        "owner_listings",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="pending"),
        sa.Column("business_type", sa.String(10), nullable=False),
        sa.Column("property_type", sa.String(20), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("price", sa.Numeric(12, 2), nullable=True),
        sa.Column("city", sa.String(100), nullable=False, server_default="Ji-Paraná"),
        sa.Column("neighborhood", sa.String(255), nullable=True),
        sa.Column("address_text", sa.String(500), nullable=True),
        sa.Column("bedrooms", sa.Integer(), nullable=True),
        sa.Column("suites", sa.Integer(), nullable=True),
        sa.Column("bathrooms", sa.Integer(), nullable=True),
        sa.Column("garage_spaces", sa.Integer(), nullable=True),
        sa.Column("built_area", sa.Float(), nullable=True),
        sa.Column("land_area", sa.Float(), nullable=True),
        sa.Column("contact_name", sa.String(120), nullable=False),
        sa.Column("contact_phone", sa.String(20), nullable=False),
        sa.Column("contact_email", sa.String(255), nullable=True),
        sa.Column("images", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("submitter_ip", sa.String(64), nullable=True),
        sa.Column("review_note", sa.String(500), nullable=True),
        sa.Column("property_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("properties.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_owner_listings_status", "owner_listings", ["status"])

    op.create_table(
        "search_alerts",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("filters", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("label", sa.String(300), nullable=True),
        sa.Column("token", sa.String(64), nullable=False),
        sa.Column("confirmed", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("last_checked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("sent_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("confirmed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_search_alerts_email", "search_alerts", ["email"])
    op.create_index("ix_search_alerts_token", "search_alerts", ["token"], unique=True)

    # Fonte "virtual" dos anúncios diretos. is_active=false => nunca entra na coleta.
    op.execute(f"""
        INSERT INTO sources (id, name, base_url, platform, city_id, is_active, created_at)
        SELECT '{DIRECT_SOURCE_ID}', 'Anúncio direto (proprietário)', 'https://imoveis.adrianx.dev/anunciar',
               'Direto', (SELECT id FROM cities WHERE id = '{JIPA}'), false, now()
        WHERE NOT EXISTS (SELECT 1 FROM sources WHERE id = '{DIRECT_SOURCE_ID}')
    """)


def downgrade() -> None:
    op.drop_table("search_alerts")
    op.drop_table("owner_listings")
    op.execute(f"DELETE FROM property_images WHERE property_id IN (SELECT id FROM properties WHERE source_id = '{DIRECT_SOURCE_ID}')")
    op.execute(f"DELETE FROM properties WHERE source_id = '{DIRECT_SOURCE_ID}'")
    op.execute(f"DELETE FROM sources WHERE id = '{DIRECT_SOURCE_ID}'")
