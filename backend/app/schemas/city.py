from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel


class CityCreate(BaseModel):
    name: str
    state: str = "RO"
    slug: str


class CityOut(BaseModel):
    id: UUID
    name: str
    state: str
    slug: str
    created_at: datetime

    model_config = {"from_attributes": True}
