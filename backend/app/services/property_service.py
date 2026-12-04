"""
Business logic for property CRUD and deduplication.
"""
import re
from datetime import datetime, timedelta, timezone
from typing import Optional
from uuid import UUID

from sqlalchemy import String, cast, func, or_, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.models.property import Property, PropertyStatus, BusinessType, PropertyType
from app.models.property_image import PropertyImage
from app.models.property_raw import PropertyRaw
from app.models.source import Source
from app.models.city import City
from app.schemas.property import PropertyFilterParams, PropertyListOut


def _enum_to_str(value) -> Optional[str]:
    """Safely convert a Python enum or other value to string."""
    if value is None:
        return None
    if hasattr(value, 'value'):
        return str(value.value)
    if isinstance(value, str):
        return value
    return str(value)


def _csv(value: Optional[str]) -> list[str]:
    return [v.strip() for v in (value or "").split(",") if v.strip()]


def _active_query(db: Session):
    return db.query(Property).filter(Property.status == PropertyStatus.ACTIVE)


def apply_filters(query, filters: PropertyFilterParams, *, skip: tuple[str, ...] = ()):
    """Aplica os filtros comuns (lista e facetas). `skip` permite ignorar um filtro
    — usado nas facetas para mostrar contagens das demais opções."""
    if filters.business_type and "business_type" not in skip:
        valid = [b for b in _csv(filters.business_type) if b in BusinessType._value2member_map_]
        if valid:
            query = query.filter(Property.business_type.in_(valid))
    if filters.property_type and "property_type" not in skip:
        valid = [t for t in _csv(filters.property_type) if t in PropertyType._value2member_map_]
        if valid:
            query = query.filter(Property.property_type.in_(valid))
    if filters.neighborhood and "neighborhood" not in skip:
        hoods = [h.lower() for h in _csv(filters.neighborhood)]
        if hoods:
            query = query.filter(func.lower(Property.neighborhood).in_(hoods))
    if filters.city and "city" not in skip:
        query = query.filter(func.lower(Property.city) == filters.city.strip().lower())
    if filters.city_slug and "city" not in skip:
        names = select(func.lower(City.name)).where(City.slug == filters.city_slug).scalar_subquery()
        query = query.filter(func.lower(Property.city) == names)
    if filters.city_id and "city" not in skip:
        names = select(func.lower(City.name)).where(City.id == filters.city_id).scalar_subquery()
        query = query.filter(func.lower(Property.city) == names)
    if filters.min_price is not None:
        query = query.filter(Property.price >= filters.min_price)
    if filters.max_price is not None:
        query = query.filter(Property.price <= filters.max_price)
    if filters.with_price:
        query = query.filter(Property.price > 0)
    area = func.coalesce(Property.built_area, Property.total_area, Property.land_area)
    if filters.min_area is not None:
        query = query.filter(area >= filters.min_area)
    if filters.max_area is not None:
        query = query.filter(area <= filters.max_area)
    if filters.bedrooms is not None:
        query = query.filter(Property.bedrooms >= filters.bedrooms)
    if filters.bathrooms is not None:
        query = query.filter(Property.bathrooms >= filters.bathrooms)
    if filters.garage_spaces is not None:
        query = query.filter(Property.garage_spaces >= filters.garage_spaces)
    if filters.is_new is not None:
        query = query.filter(Property.is_new == filters.is_new)
    if filters.source_id and "source" not in skip:
        query = query.filter(Property.source_id == filters.source_id)
    if filters.with_photos:
        query = query.filter(Property.images.any())
    if filters.search:
        term = f"%{filters.search.strip()}%"
        query = query.filter(
            or_(
                Property.title.ilike(term),
                Property.description.ilike(term),
                Property.neighborhood.ilike(term),
                Property.address_text.ilike(term),
                Property.source_property_id.ilike(term),
            )
        )
    return query


def get_properties(
    db: Session,
    filters: PropertyFilterParams,
) -> tuple[list[Property], int]:
    """Lista paginada com filtros. Retorna (itens, total)."""
    query = apply_filters(_active_query(db), filters)
    total = query.order_by(None).count()

    ordering_map = {
        "price_asc": (Property.price.asc().nulls_last(),),
        "price_desc": (Property.price.desc().nulls_last(),),
        "date_asc": (Property.last_seen_at.asc(),),
        "date_desc": (Property.last_seen_at.desc(),),
        "area_asc": (func.coalesce(Property.built_area, Property.total_area, Property.land_area).asc().nulls_last(),),
        "area_desc": (func.coalesce(Property.built_area, Property.total_area, Property.land_area).desc().nulls_last(),),
        # padrão: novidades primeiro e, dentro delas, anúncios com preço e foto
        "last_seen_at": (Property.first_seen_at.desc(),),
        # relevância: com preço e foto primeiro, mais recentes (por dia) e, dentro do
        # mesmo dia, ordem pseudo-aleatória estável — assim as imobiliárias se misturam
        # em vez de aparecer em blocos na ordem em que foram coletadas.
        "relevance": (
            (Property.price > 0).desc().nulls_last(),
            Property.images.any().desc(),
            func.date_trunc("day", Property.first_seen_at).desc(),
            func.md5(cast(Property.id, String)),
        ),
        "newest": (
            func.date_trunc("hour", Property.first_seen_at).desc(),
            func.md5(cast(Property.id, String)),
        ),
    }
    order = ordering_map.get(filters.ordering or "", ordering_map["relevance"])
    query = query.order_by(*order, Property.id)

    offset = (filters.page - 1) * filters.page_size
    items = (
        query.options(selectinload(Property.images), joinedload(Property.source))
        .offset(offset)
        .limit(filters.page_size)
        .all()
    )
    return items, total


def get_facets(db: Session, filters: PropertyFilterParams) -> dict:
    """Contagens para os filtros do frontend (tipos, finalidades, bairros, cidades)."""
    def grouped(column, skip, limit=None):
        q = apply_filters(db.query(column, func.count(Property.id)).filter(
            Property.status == PropertyStatus.ACTIVE), filters, skip=skip)
        q = q.filter(column.isnot(None)).group_by(column).order_by(func.count(Property.id).desc())
        if limit:
            q = q.limit(limit)
        return [(_enum_to_str(k), c) for k, c in q.all() if k]

    price = apply_filters(
        db.query(func.min(Property.price), func.max(Property.price))
        .filter(Property.status == PropertyStatus.ACTIVE, Property.price > 0), filters
    ).one()
    return {
        "types": dict(grouped(Property.property_type, ("property_type",))),
        "business_types": dict(grouped(Property.business_type, ("business_type",))),
        "cities": dict(grouped(Property.city, ("city",))),
        "neighborhoods": [{"name": k, "count": c} for k, c in grouped(Property.neighborhood, ("neighborhood",), 300)],
        "price_min": float(price[0]) if price[0] is not None else None,
        "price_max": float(price[1]) if price[1] is not None else None,
    }


def get_property_by_id(db: Session, property_id: UUID) -> Optional[Property]:
    return (
        db.query(Property)
        .options(selectinload(Property.images), joinedload(Property.source))
        .filter(Property.id == property_id)
        .first()
    )


def get_sources(db: Session) -> list[dict]:
    from app.models.scrape_run import ScrapeRun

    counts = dict(
        db.query(Property.source_id, func.count(Property.id))
        .filter(Property.status == PropertyStatus.ACTIVE)
        .group_by(Property.source_id)
        .all()
    )
    out = []
    for src in db.query(Source).order_by(Source.name).all():
        last = (
            db.query(ScrapeRun)
            .filter(ScrapeRun.source_id == src.id)
            .order_by(ScrapeRun.started_at.desc())
            .first()
        )
        out.append({
            "id": src.id, "name": src.name, "base_url": src.base_url, "platform": src.platform,
            "is_active": src.is_active, "created_at": src.created_at,
            "property_count": counts.get(src.id, 0),
            "last_scraped_at": getattr(last, "finished_at", None) or getattr(last, "started_at", None),
            "last_run_status": _enum_to_str(getattr(last, "status", None)),
        })
    return out


def get_stats(db: Session) -> dict:
    """Compute aggregate statistics."""
    total = db.query(func.count(Property.id)).filter(
        Property.status == PropertyStatus.ACTIVE
    ).scalar() or 0
    total_sources = db.query(func.count(Source.id)).filter(Source.is_active.is_(True)).scalar() or 0

    # By property type
    by_type_rows = (
        db.query(Property.property_type, func.count(Property.id))
        .filter(Property.status == PropertyStatus.ACTIVE)
        .group_by(Property.property_type)
        .all()
    )
    by_type: dict[str, int] = {}
    for row in by_type_rows:
        key = _enum_to_str(row[0])
        if key is not None:
            by_type[key] = row[1]

    # By neighborhood
    by_neighborhood_rows = (
        db.query(Property.neighborhood, func.count(Property.id))
        .filter(
            Property.status == PropertyStatus.ACTIVE,
            Property.neighborhood.isnot(None),
        )
        .group_by(Property.neighborhood)
        .order_by(func.count(Property.id).desc())
        .limit(20)
        .all()
    )
    by_neighborhood = {row[0]: row[1] for row in by_neighborhood_rows if row[0]}

    # By business type
    by_business_rows = (
        db.query(Property.business_type, func.count(Property.id))
        .filter(Property.status == PropertyStatus.ACTIVE)
        .group_by(Property.business_type)
        .all()
    )
    by_business_type: dict[str, int] = {}
    for row in by_business_rows:
        key = _enum_to_str(row[0])
        if key is not None:
            by_business_type[key] = row[1]

    # New in last 7 days
    one_day_ago = datetime.now(timezone.utc) - timedelta(days=1)
    three_days_ago = datetime.now(timezone.utc) - timedelta(days=3)
    seven_days_ago = datetime.now(timezone.utc) - timedelta(days=7)
    new_last_24h = (
        db.query(func.count(Property.id))
        .filter(
            Property.status == PropertyStatus.ACTIVE,
            Property.first_seen_at >= one_day_ago,
        )
        .scalar()
    ) or 0
    new_last_3 = (
        db.query(func.count(Property.id))
        .filter(
            Property.status == PropertyStatus.ACTIVE,
            Property.first_seen_at >= three_days_ago,
        )
        .scalar()
    ) or 0
    new_last_7 = (
        db.query(func.count(Property.id))
        .filter(
            Property.status == PropertyStatus.ACTIVE,
            Property.first_seen_at >= seven_days_ago,
        )
        .scalar()
    ) or 0

    by_source = {
        name: count for name, count in (
            db.query(Source.name, func.count(Property.id))
            .join(Property.source)
            .filter(Property.status == PropertyStatus.ACTIVE)
            .group_by(Source.name)
            .order_by(func.count(Property.id).desc())
            .all()
        )
    }
    with_price = db.query(func.count(Property.id)).filter(
        Property.status == PropertyStatus.ACTIVE, Property.price > 0).scalar() or 0
    with_photos = db.query(func.count(Property.id)).filter(
        Property.status == PropertyStatus.ACTIVE, Property.images.any()).scalar() or 0

    return {
        "by_source": by_source,
        "with_price": with_price,
        "with_photos": with_photos,
        "total_properties": total,
        "total_sources": total_sources,
        "by_type": by_type,
        "by_neighborhood": by_neighborhood,
        "by_business_type": by_business_type,
        "new_last_24h": new_last_24h,
        "new_last_3d": new_last_3,
        "new_last_7_days": new_last_7,
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }


# Campos descritivos: se a coleta atual não trouxe o valor (None), mantemos o que já
# tínhamos (ex.: descrição completa obtida numa coleta anterior).
_MERGE_FIELDS = (
    "title", "description", "price", "condominium_fee", "iptu", "city", "state",
    "neighborhood", "address_text", "bedrooms", "suites", "bathrooms", "garage_spaces",
    "total_area", "built_area", "land_area", "published_at_source", "latitude", "longitude",
)
_MAX_LEN = {"title": 500, "neighborhood": 255, "address_text": 500, "city": 100, "source_url": 1024}


def _clip(field: str, value):
    limit = _MAX_LEN.get(field)
    if limit and isinstance(value, str) and len(value) > limit:
        return value[: limit - 1] + "…"
    return value


def upsert_property(
    db: Session,
    source_id: UUID,
    source_property_id: str,
    source_url: str,
    business_type: str,
    property_type: str,
    content_hash: str,
    images: Optional[list[dict]] = None,
    **fields,
) -> tuple[Property, bool]:
    """
    Create or update a property based on identity key (source_id, source_property_id).
    Returns (property, is_new).

    - Campos ausentes (None) não apagam valores já conhecidos (merge).
    - Strings são truncadas ao tamanho da coluna (evita abortar a coleta inteira).
    - Imagens só são reescritas quando a lista de URLs mudou.
    """
    now = datetime.now(timezone.utc)
    fields = {k: _clip(k, v) for k, v in fields.items() if k in _MERGE_FIELDS}
    source_url = _clip("source_url", source_url)
    existing = (
        db.query(Property)
        .filter(
            Property.source_id == source_id,
            Property.source_property_id == source_property_id,
        )
        .first()
    )

    if existing:
        existing.source_url = source_url
        existing.business_type = business_type
        existing.property_type = property_type
        for key, value in fields.items():
            if value is not None:
                setattr(existing, key, value)
        if content_hash:
            existing.content_hash = content_hash
        existing.last_seen_at = now
        existing.last_scraped_at = now
        if existing.status != PropertyStatus.ACTIVE:
            existing.status = PropertyStatus.ACTIVE  # reapareceu; mantém first_seen_at
        first_seen = existing.first_seen_at
        if first_seen is not None and first_seen.tzinfo is None:
            first_seen = first_seen.replace(tzinfo=timezone.utc)
        existing.is_new = first_seen is not None and (now - first_seen) < timedelta(days=7)
        if images:
            current = [img.url for img in (existing.images or [])] if hasattr(existing, "images") else []
            if [i["url"] for i in images] != current:
                _sync_images(db, existing, images)
        db.flush()
        return existing, False

    prop = Property(
        source_id=source_id,
        source_property_id=source_property_id,
        source_url=source_url,
        business_type=business_type,
        property_type=property_type,
        first_seen_at=now,
        last_seen_at=now,
        last_scraped_at=now,
        content_hash=content_hash,
        is_new=True,
        status=PropertyStatus.ACTIVE,
        **{k: v for k, v in fields.items() if v is not None},
    )
    db.add(prop)
    db.flush()
    if images:
        _sync_images(db, prop, images)
    return prop, True


def touch_properties(db: Session, source_id: UUID, source_property_ids: set[str]) -> int:
    """Marca como vistos (sem re-coletar) imóveis que apareceram na listagem."""
    if not source_property_ids:
        return 0
    now = datetime.now(timezone.utc)
    return (
        db.query(Property)
        .filter(
            Property.source_id == source_id,
            Property.source_property_id.in_(source_property_ids),
        )
        .update({"last_seen_at": now, "status": PropertyStatus.ACTIVE}, synchronize_session=False)
    )


def _sync_images(db: Session, property: Property, images_data: list[dict]):
    """Sync images for a property: delete old, add new."""
    db.query(PropertyImage).filter(
        PropertyImage.property_id == property.id
    ).delete(synchronize_session=False)
    for idx, img_data in enumerate(images_data):
        url = img_data["url"] if isinstance(img_data, dict) else img_data
        db.add(PropertyImage(
            property_id=property.id,
            url=_clip("source_url", url),
            position=img_data.get("position", idx) if isinstance(img_data, dict) else idx,
        ))


def mark_removed_properties(
    db: Session,
    source_id: UUID,
    active_ids: set[str],
    *,
    full_coverage: bool = False,
    grace: timedelta = timedelta(days=3),
) -> int:
    """
    Marca como 'removed' imóveis da fonte que não apareceram na coleta.

    - full_coverage=True (o scraper percorreu TODAS as páginas): remove já o que sumiu
      (com folga de 6h para evitar oscilação entre coletas próximas).
    - Caso contrário (coleta parcial/rotativa): só remove o que não é visto há `grace`.
    """
    now = datetime.now(timezone.utc)
    cutoff = now - (timedelta(hours=6) if full_coverage else grace)
    query = db.query(Property).filter(
        Property.source_id == source_id,
        Property.status == PropertyStatus.ACTIVE,
        Property.last_seen_at < cutoff,
    )
    if active_ids:
        query = query.filter(Property.source_property_id.notin_(active_ids))
    return query.update({"status": PropertyStatus.REMOVED, "is_new": False}, synchronize_session=False)


def canonicalize_neighborhoods(db: Session) -> int:
    """
    Unifica grafias diferentes do mesmo bairro vindas de imobiliárias diferentes
    ("Nova Brasilia" x "Nova Brasília", "JARDIM AURELIO BERNARDI" x "Jardim Aurélio
    Bernardi"). Escolhe a variante com acentos mais frequente e atualiza as demais.
    Também padroniza o nome das cidades. Retorna quantos imóveis foram ajustados.
    """
    from app.services.normalize import neighborhood_key, normalize_city

    changed = 0
    # 1) cidades: aplica a grafia oficial (ex.: "Alvorada D'oeste" -> "Alvorada d'Oeste")
    for (city,) in db.query(Property.city).distinct().all():
        fixed = normalize_city(city) if city else None
        if fixed and fixed != city:
            changed += (
                db.query(Property).filter(Property.city == city)
                .update({Property.city: fixed}, synchronize_session=False)
            )

    rows = (
        db.query(Property.city, Property.neighborhood, func.count(Property.id))
        .filter(Property.neighborhood.isnot(None))
        .group_by(Property.city, Property.neighborhood)
        .all()
    )
    groups: dict[tuple, list[tuple[str, int]]] = {}
    for city, hood, count in rows:
        key = ((city or "").lower(), neighborhood_key(hood))
        if key[1]:
            groups.setdefault(key, []).append((hood, count))
    for (city_l, _), variants in groups.items():
        if len(variants) < 2:
            continue
        # preferência: sem prefixo "Bairro", sem dígito ("Dois de Abril" > "02 de Abril"),
        # com acentos, mais frequente, menos maiúsculas
        best = max(variants, key=lambda v: (
            not re.match(r"(?i)bairro\b", v[0]),
            not re.match(r"\d", v[0]),
            sum(ord(c) > 127 for c in v[0]) > 0,
            v[1],
            -sum(c.isupper() for c in v[0]),
        ))[0]
        for hood, _count in variants:
            if hood != best:
                changed += (
                    db.query(Property)
                    .filter(func.lower(Property.city) == city_l, Property.neighborhood == hood)
                    .update({Property.neighborhood: best}, synchronize_session=False)
                )
    db.commit()
    return changed
