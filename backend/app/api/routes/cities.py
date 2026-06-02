from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.city import City
from app.schemas.city import CityCreate, CityOut

router = APIRouter()


@router.get("/cities", response_model=list[CityOut])
def list_cities(db: Session = Depends(get_db)):
    return db.query(City).order_by(City.name).all()


@router.post("/cities", response_model=CityOut, status_code=201)
def create_city(data: CityCreate, db: Session = Depends(get_db)):
    existing = db.query(City).filter(City.slug == data.slug).first()
    if existing:
        raise HTTPException(status_code=409, detail="City with this slug already exists")
    city = City(name=data.name, state=data.state, slug=data.slug)
    db.add(city)
    db.commit()
    db.refresh(city)
    return city
