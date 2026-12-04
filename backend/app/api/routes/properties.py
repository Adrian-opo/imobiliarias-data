from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.property import (
    PropertyFilterParams,
    PropertyOut,
    PropertyImageOut,
    PaginatedResponse,
    SourceOut,
    StatsOut,
    PropertyListOut,
    SourceSummaryOut,
    FacetsOut,
    NeighborhoodOut,
)
from app.services.property_service import (
    get_properties,
    get_property_by_id,
    get_sources,
    get_stats,
    get_facets,
)
from app.models.property import Property, PropertyStatus
from app.models.source import Source
from app.models.city import City

router = APIRouter()


def _val(v):
    return v.value if hasattr(v, "value") else v


def _num(v):
    return float(v) if v is not None and float(v) > 0 else None


def _to_list_item(prop: Property) -> PropertyListOut:
    images = sorted(prop.images or [], key=lambda i: i.position)
    city_slug_val = None
    if prop.source and prop.source.city and prop.source.city.name.lower() == (prop.city or "").lower():
        city_slug_val = prop.source.city.slug
    return PropertyListOut(
        id=prop.id,
        source_id=prop.source_id,
        source_property_id=prop.source_property_id,
        source_url=prop.source_url,
        business_type=_val(prop.business_type),
        property_type=_val(prop.property_type),
        title=prop.title,
        price=_num(prop.price),
        condominium_fee=_num(prop.condominium_fee),
        neighborhood=prop.neighborhood,
        bedrooms=prop.bedrooms,
        suites=prop.suites,
        bathrooms=prop.bathrooms,
        garage_spaces=prop.garage_spaces,
        total_area=prop.total_area,
        built_area=prop.built_area,
        land_area=prop.land_area,
        status=_val(prop.status),
        is_new=prop.is_new,
        # cidade real do imóvel (antes usava a cidade da imobiliária e imóveis de
        # Ariquemes/Ouro Preto apareciam como Ji-Paraná)
        city=prop.city or "",
        city_slug=city_slug_val,
        first_seen_at=prop.first_seen_at,
        last_seen_at=prop.last_seen_at,
        thumbnail_url=images[0].url if images else None,
        images_count=len(images),
        source=SourceSummaryOut.model_validate(prop.source) if prop.source else None,
    )


@router.get("/properties", response_model=PaginatedResponse)
def list_properties(
    business_type: Optional[str] = Query(None),
    property_type: Optional[str] = Query(None),
    purpose: Optional[str] = Query(None),
    type: Optional[str] = Query(None),
    neighborhood: Optional[str] = Query(None),
    min_price: Optional[float] = Query(None),
    max_price: Optional[float] = Query(None),
    min_area: Optional[float] = Query(None),
    max_area: Optional[float] = Query(None),
    bathrooms: Optional[int] = Query(None),
    city: Optional[str] = Query(None),
    with_price: Optional[bool] = Query(None),
    with_photos: Optional[bool] = Query(None),
    bedrooms: Optional[int] = Query(None),
    garage_spaces: Optional[int] = Query(None),
    min_bedrooms: Optional[int] = Query(None),
    min_parking: Optional[int] = Query(None),
    is_new: Optional[bool] = Query(None),
    source_id: Optional[UUID] = Query(None),
    city_id: Optional[UUID] = Query(None),
    city_slug: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    ordering: str = Query("relevance"),
    sort: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(30, ge=1, le=100),
    per_page: Optional[int] = Query(None, ge=1, le=100),
    db: Session = Depends(get_db),
):
    filters = PropertyFilterParams(
        business_type=business_type or purpose,
        property_type=property_type or type,
        neighborhood=neighborhood,
        min_price=min_price,
        max_price=max_price,
        min_area=min_area,
        max_area=max_area,
        bathrooms=bathrooms,
        city=city,
        with_price=with_price,
        with_photos=with_photos,
        bedrooms=bedrooms if bedrooms is not None else min_bedrooms,
        garage_spaces=garage_spaces if garage_spaces is not None else min_parking,
        is_new=is_new,
        source_id=source_id,
        city_id=city_id,
        city_slug=city_slug,
        search=search,
        # sort tem prioridade sobre ordering (era bug: `ordering or sort` ignorava sort)
        ordering=sort or ordering or "relevance",
        page=page,
        page_size=per_page or page_size or 30,
    )
    effective_page_size = filters.page_size

    items, total = get_properties(db, filters)

    results = [_to_list_item(prop) for prop in items]

    return PaginatedResponse(
        items=results,
        total=total,
        page=page,
        page_size=effective_page_size,
        total_pages=(total + effective_page_size - 1) // effective_page_size,
    )


@router.get("/properties/{property_id}", response_model=PropertyOut)
def get_property(property_id: UUID, db: Session = Depends(get_db)):
    prop = get_property_by_id(db, property_id)
    if not prop:
        raise HTTPException(status_code=404, detail="Imóvel não encontrado")

    # Build explicitly to avoid Pydantic from_attributes enum coercion issues
    return PropertyOut(
        id=prop.id,
        source_id=prop.source_id,
        source_property_id=prop.source_property_id,
        source_url=prop.source_url,
        business_type=prop.business_type.value if hasattr(prop.business_type, 'value') else prop.business_type,
        property_type=prop.property_type.value if hasattr(prop.property_type, 'value') else prop.property_type,
        title=prop.title,
        description=prop.description,
        price=_num(prop.price),
        condominium_fee=float(prop.condominium_fee) if prop.condominium_fee is not None else None,
        iptu=float(prop.iptu) if prop.iptu is not None else None,
        city=prop.city,
        state=prop.state,
        neighborhood=prop.neighborhood,
        address_text=prop.address_text,
        bedrooms=prop.bedrooms,
        suites=prop.suites,
        bathrooms=prop.bathrooms,
        garage_spaces=prop.garage_spaces,
        total_area=prop.total_area,
        built_area=prop.built_area,
        land_area=prop.land_area,
        status=prop.status.value if hasattr(prop.status, 'value') else prop.status,
        is_new=prop.is_new,
        published_at_source=prop.published_at_source,
        first_seen_at=prop.first_seen_at,
        last_seen_at=prop.last_seen_at,
        last_scraped_at=prop.last_scraped_at,
        created_at=prop.created_at,
        updated_at=prop.updated_at,
        images=[
            PropertyImageOut(
                id=img.id,
                url=img.url,
                position=img.position,
            )
            for img in sorted(prop.images or [], key=lambda i: i.position)
        ],
        source=SourceSummaryOut(
            id=prop.source.id,
            name=prop.source.name,
            base_url=prop.source.base_url,
            platform=prop.source.platform,
            is_active=prop.source.is_active,
        ) if prop.source else None,
    )


@router.get("/sitemap/properties")
def sitemap_properties(db: Session = Depends(get_db)):
    """IDs e data da última atualização dos imóveis ativos (para o sitemap.xml)."""
    rows = (
        db.query(Property.id, Property.updated_at, Property.last_seen_at)
        .filter(Property.status == PropertyStatus.ACTIVE)
        .order_by(Property.last_seen_at.desc())
        .all()
    )
    return [
        {"id": str(pid), "lastmod": max(d for d in (upd, seen) if d is not None).isoformat() if (upd or seen) else None}
        for pid, upd, seen in rows
    ]


@router.get("/facets", response_model=FacetsOut)
def facets(
    business_type: Optional[str] = Query(None),
    property_type: Optional[str] = Query(None),
    neighborhood: Optional[str] = Query(None),
    city: Optional[str] = Query(None),
    min_price: Optional[float] = Query(None),
    max_price: Optional[float] = Query(None),
    bedrooms: Optional[int] = Query(None),
    source_id: Optional[UUID] = Query(None),
    search: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    """Contagens por tipo/finalidade/bairro/cidade para montar os filtros."""
    filters = PropertyFilterParams(
        business_type=business_type, property_type=property_type, neighborhood=neighborhood,
        city=city, min_price=min_price, max_price=max_price, bedrooms=bedrooms,
        source_id=source_id, search=search,
    )
    return get_facets(db, filters)


@router.get("/neighborhoods", response_model=list[NeighborhoodOut])
def neighborhoods(
    city: Optional[str] = Query(None),
    business_type: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    filters = PropertyFilterParams(city=city, business_type=business_type)
    return get_facets(db, filters)["neighborhoods"]


@router.get("/sources", response_model=list[SourceOut])
def list_sources(db: Session = Depends(get_db)):
    return get_sources(db)


@router.get("/stats", response_model=StatsOut)
def get_statistics(db: Session = Depends(get_db)):
    return get_stats(db)
