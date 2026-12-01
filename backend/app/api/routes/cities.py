from typing import Optional

from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models.city import City
from app.models.property import Property, PropertyStatus
from app.schemas.city import CityCreate, CityOut

router = APIRouter()


# Antes a rota era "/cities" dentro de um router com prefixo "/cities", o que
# publicava /api/v1/cities/cities e quebrava o seletor de cidades do frontend.
@router.get("", response_model=list[CityOut])
def list_cities(db: Session = Depends(get_db)):
    cities = db.query(City).order_by(City.name).all()
    counts = dict(
        db.query(func.lower(Property.city), func.count(Property.id))
        .filter(Property.status == PropertyStatus.ACTIVE)
        .group_by(func.lower(Property.city))
        .all()
    )
    out = []
    for c in cities:
        item = CityOut.model_validate(c)
        item.property_count = counts.get(c.name.lower(), 0)
        out.append(item)
    return out


@router.post("", response_model=CityOut, status_code=201)
def create_city(
    data: CityCreate,
    db: Session = Depends(get_db),
    x_admin_token: Optional[str] = Header(default=None),
):
    # Rota de escrita era pública; agora exige ADMIN_TOKEN configurado no .env.
    if not settings.admin_token or x_admin_token != settings.admin_token:
        raise HTTPException(status_code=403, detail="Forbidden")
    existing = db.query(City).filter(City.slug == data.slug).first()
    if existing:
        raise HTTPException(status_code=409, detail="City with this slug already exists")
    city = City(name=data.name, state=data.state, slug=data.slug)
    db.add(city)
    db.commit()
    db.refresh(city)
    return city
