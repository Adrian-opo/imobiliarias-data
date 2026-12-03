"""Anúncio direto do proprietário: upload de fotos, aprovação (vira Property) e despublicação."""
from __future__ import annotations

import os
import re
import uuid
from datetime import datetime, timezone
from urllib.parse import quote

from sqlalchemy.orm import Session

from app.config import settings
from app.models.owner_listing import OwnerListing, OwnerListingStatus
from app.models.property import Property, PropertyStatus
from app.services.normalize import normalize_neighborhood
from app.services.property_service import upsert_property

DIRECT_SOURCE_ID = uuid.UUID("d1ec7000-0000-4000-8000-000000000001")


def sniff_image(data: bytes) -> str | None:
    if data.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return ".webp"
    return None


def save_photo(data: bytes) -> str:
    ext = sniff_image(data)
    if not ext:
        raise ValueError("Formato de foto não suportado (use JPG, PNG ou WEBP)")
    folder = os.path.join(settings.upload_dir, "anuncios")
    os.makedirs(folder, exist_ok=True)
    name = f"{uuid.uuid4().hex}{ext}"
    with open(os.path.join(folder, name), "wb") as fh:
        fh.write(data)
    return f"{settings.public_base_url.rstrip('/')}/api/v1/uploads/anuncios/{name}"


def digits(phone: str) -> str:
    d = re.sub(r"\D", "", phone or "")
    if d.startswith("55") and len(d) >= 12:
        d = d[2:]
    return d


def whatsapp_url(listing: OwnerListing) -> str:
    msg = f"Olá! Vi seu anúncio \"{listing.title}\" no Imóveis Ji-Paraná ({settings.public_base_url})."
    return f"https://wa.me/55{digits(listing.contact_phone)}?text={quote(msg)}"


def approve(db: Session, listing: OwnerListing) -> Property:
    description = (listing.description or "").strip()
    description += (f"\n\nAnúncio direto do proprietário — contato: {listing.contact_name}, "
                    f"WhatsApp ({digits(listing.contact_phone)[:2]}) {digits(listing.contact_phone)[2:]}")
    hood = normalize_neighborhood(listing.neighborhood) if listing.neighborhood else None
    prop, _ = upsert_property(
        db,
        source_id=DIRECT_SOURCE_ID,
        source_property_id=f"direto-{listing.id}",
        source_url=whatsapp_url(listing),
        business_type=listing.business_type,
        property_type=listing.property_type,
        content_hash=f"direto-{listing.id}-{int(datetime.now(timezone.utc).timestamp())}",
        images=[{"url": u, "position": i} for i, u in enumerate(listing.images or [])],
        title=listing.title,
        description=description,
        price=float(listing.price) if listing.price else None,
        city=listing.city or "Ji-Paraná",
        neighborhood=hood or listing.neighborhood,
        address_text=listing.address_text,
        bedrooms=listing.bedrooms,
        suites=listing.suites,
        bathrooms=listing.bathrooms,
        garage_spaces=listing.garage_spaces,
        built_area=listing.built_area,
        land_area=listing.land_area,
    )
    listing.status = OwnerListingStatus.APPROVED.value
    listing.reviewed_at = datetime.now(timezone.utc)
    listing.property_id = prop.id
    db.commit()
    return prop


def unpublish(db: Session, listing: OwnerListing) -> None:
    if listing.property_id:
        prop = db.get(Property, listing.property_id)
        if prop:
            prop.status = PropertyStatus.REMOVED
            prop.is_new = False
    listing.status = OwnerListingStatus.UNPUBLISHED.value
    listing.reviewed_at = datetime.now(timezone.utc)
    db.commit()
