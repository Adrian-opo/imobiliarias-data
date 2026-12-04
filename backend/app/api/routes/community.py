"""Rotas de comunidade: config pública do site, anúncio direto (com moderação) e alertas."""
from __future__ import annotations

import hmac
import re
import time
from collections import defaultdict, deque
from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, Request, UploadFile
from pydantic import BaseModel, EmailStr, ValidationError
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models.owner_listing import OwnerListing, OwnerListingStatus
from app.models.property import BusinessType, PropertyType
from app.models.alert_subscriber import AlertSubscriber
from app.models.search_alert import SearchAlert
from app.services import alerts as alert_svc
from app.services import owner_listings as ol
from app.services.mailer import mail_enabled

router = APIRouter()

# ---------------------------------------------------------------- utilidades
_hits: dict[str, deque] = defaultdict(deque)


def _rate_limit(key: str, limit: int, window_s: int) -> None:
    now = time.monotonic()
    q = _hits[key]
    while q and now - q[0] > window_s:
        q.popleft()
    if len(q) >= limit:
        raise HTTPException(429, "Muitas tentativas. Tente de novo mais tarde.")
    q.append(now)


def _ip(request: Request) -> str:
    # X-Client-IP só chega preenchido pelo Worker (o Caddy exige o segredo de origem).
    return (request.headers.get("x-client-ip")
            or request.headers.get("cf-connecting-ip")
            or request.headers.get("x-forwarded-for", "").split(",")[0].strip()
            or (request.client.host if request.client else "?"))


def require_admin(x_admin_token: Optional[str] = Header(default=None)) -> None:
    if not settings.admin_token or not x_admin_token or not hmac.compare_digest(x_admin_token, settings.admin_token):
        raise HTTPException(401, "Token de admin inválido")


# ---------------------------------------------------------------- config pública
@router.get("/site-config")
def site_config():
    return {"livepix_url": settings.livepix_url or None, "alerts_enabled": mail_enabled()}


# ---------------------------------------------------------------- anúncio direto
class OwnerListingOut(BaseModel):
    id: UUID
    status: str
    business_type: str
    property_type: str
    title: str
    description: Optional[str]
    price: Optional[float]
    city: str
    neighborhood: Optional[str]
    address_text: Optional[str]
    bedrooms: Optional[int]
    suites: Optional[int]
    bathrooms: Optional[int]
    garage_spaces: Optional[int]
    built_area: Optional[float]
    land_area: Optional[float]
    contact_name: str
    contact_phone: str
    contact_email: Optional[str]
    images: list[str]
    review_note: Optional[str]
    property_id: Optional[UUID]
    created_at: datetime
    reviewed_at: Optional[datetime]

    model_config = {"from_attributes": True}


def _opt_int(v: Optional[str], lo=0, hi=50) -> Optional[int]:
    if v is None or str(v).strip() == "":
        return None
    try:
        n = int(float(str(v).replace(",", ".")))
    except ValueError:
        raise HTTPException(422, f"Número inválido: {v}")
    if not lo <= n <= hi:
        raise HTTPException(422, f"Valor fora do limite: {v}")
    return n


def _opt_float(v: Optional[str], hi=1e9) -> Optional[float]:
    if v is None or str(v).strip() == "":
        return None
    s = str(v).strip().replace("R$", "").replace(" ", "")
    if "," in s:  # formato brasileiro 350.000,00
        s = s.replace(".", "").replace(",", ".")
    elif re.fullmatch(r"\d{1,3}(\.\d{3})+", s):  # 350.000 = trezentos e cinquenta mil
        s = s.replace(".", "")
    try:
        n = float(s)
    except ValueError:
        raise HTTPException(422, f"Número inválido: {v}")
    if not 0 <= n <= hi:
        raise HTTPException(422, f"Valor fora do limite: {v}")
    return n


@router.post("/owner-listings", status_code=201)
async def create_owner_listing(
    request: Request,
    business_type: str = Form(...),
    property_type: str = Form(...),
    title: str = Form(..., min_length=5, max_length=200),
    description: Optional[str] = Form(None, max_length=5000),
    price: Optional[str] = Form(None),
    city: str = Form("Ji-Paraná", max_length=100),
    neighborhood: Optional[str] = Form(None, max_length=255),
    address_text: Optional[str] = Form(None, max_length=500),
    bedrooms: Optional[str] = Form(None),
    suites: Optional[str] = Form(None),
    bathrooms: Optional[str] = Form(None),
    garage_spaces: Optional[str] = Form(None),
    built_area: Optional[str] = Form(None),
    land_area: Optional[str] = Form(None),
    contact_name: str = Form(..., min_length=2, max_length=120),
    contact_phone: str = Form(..., max_length=30),
    contact_email: Optional[str] = Form(None, max_length=255),
    accept_terms: bool = Form(False),
    website: Optional[str] = Form(None),  # honeypot: humanos deixam vazio
    photos: list[UploadFile] = File(default=[]),
    db: Session = Depends(get_db),
):
    ip = _ip(request)
    _rate_limit(f"ol:{ip}", 5, 3600)
    if website:
        return {"status": "pending"}  # bot: finge sucesso
    if not accept_terms:
        raise HTTPException(422, "É preciso confirmar que você é o proprietário/responsável pelo imóvel")
    if business_type not in BusinessType._value2member_map_:
        raise HTTPException(422, "Finalidade inválida")
    if property_type not in PropertyType._value2member_map_:
        raise HTTPException(422, "Tipo de imóvel inválido")
    phone = ol.digits(contact_phone)
    if len(phone) not in (10, 11):
        raise HTTPException(422, "Informe o WhatsApp com DDD, ex.: (69) 99999-9999")
    if contact_email:
        try:
            class _E(BaseModel):
                e: EmailStr
            _E(e=contact_email)
        except ValidationError:
            raise HTTPException(422, "E-mail inválido")
    pending_same_phone = db.query(func.count(OwnerListing.id)).filter(
        OwnerListing.contact_phone == phone, OwnerListing.status == OwnerListingStatus.PENDING.value).scalar()
    if pending_same_phone >= 3:
        raise HTTPException(429, "Já há anúncios deste telefone aguardando aprovação")

    photos = [p for p in photos if p and p.filename]
    if len(photos) > settings.owner_listing_max_photos:
        raise HTTPException(422, f"Máximo de {settings.owner_listing_max_photos} fotos")
    urls = []
    max_bytes = settings.owner_listing_max_photo_mb * 1024 * 1024
    for p in photos:
        data = await p.read(max_bytes + 1)
        if len(data) > max_bytes:
            raise HTTPException(413, f"Cada foto pode ter no máximo {settings.owner_listing_max_photo_mb} MB")
        try:
            urls.append(ol.save_photo(data))
        except ValueError as exc:
            raise HTTPException(422, str(exc))

    listing = OwnerListing(
        business_type=business_type, property_type=property_type, title=title.strip(),
        description=(description or "").strip() or None, price=_opt_float(price),
        city=(city or "Ji-Paraná").strip(), neighborhood=(neighborhood or "").strip() or None,
        address_text=(address_text or "").strip() or None,
        bedrooms=_opt_int(bedrooms), suites=_opt_int(suites), bathrooms=_opt_int(bathrooms),
        garage_spaces=_opt_int(garage_spaces), built_area=_opt_float(built_area, 1e7),
        land_area=_opt_float(land_area, 1e9), contact_name=contact_name.strip(), contact_phone=phone,
        contact_email=(contact_email or "").strip() or None, images=urls, submitter_ip=ip,
    )
    db.add(listing)
    db.commit()
    return {"status": "pending", "id": str(listing.id)}


@router.get("/admin/owner-listings", response_model=list[OwnerListingOut], dependencies=[Depends(require_admin)])
def admin_list_owner_listings(status: Optional[str] = "pending", db: Session = Depends(get_db)):
    q = db.query(OwnerListing)
    if status and status != "all":
        q = q.filter(OwnerListing.status == status)
    return q.order_by(OwnerListing.created_at.desc()).limit(200).all()


class ReviewIn(BaseModel):
    note: Optional[str] = None


def _get_listing(db: Session, listing_id: UUID) -> OwnerListing:
    listing = db.get(OwnerListing, listing_id)
    if not listing:
        raise HTTPException(404, "Anúncio não encontrado")
    return listing


@router.post("/admin/owner-listings/{listing_id}/approve", dependencies=[Depends(require_admin)])
def admin_approve(listing_id: UUID, db: Session = Depends(get_db)):
    listing = _get_listing(db, listing_id)
    prop = ol.approve(db, listing)
    try:
        alert_svc.process_alerts(db)
    except Exception:  # noqa: BLE001
        pass
    return {"status": listing.status, "property_id": str(prop.id)}


@router.post("/admin/owner-listings/{listing_id}/reject", dependencies=[Depends(require_admin)])
def admin_reject(listing_id: UUID, body: ReviewIn = ReviewIn(), db: Session = Depends(get_db)):
    listing = _get_listing(db, listing_id)
    if listing.property_id:
        ol.unpublish(db, listing)
    listing.status = OwnerListingStatus.REJECTED.value
    listing.review_note = (body.note or "")[:500] or None
    listing.reviewed_at = datetime.now(timezone.utc)
    db.commit()
    return {"status": listing.status}


@router.post("/admin/owner-listings/{listing_id}/unpublish", dependencies=[Depends(require_admin)])
def admin_unpublish(listing_id: UUID, db: Session = Depends(get_db)):
    listing = _get_listing(db, listing_id)
    ol.unpublish(db, listing)
    return {"status": listing.status}


# ---------------------------------------------------------------- alertas
class AlertIn(BaseModel):
    email: EmailStr
    filters: dict = {}
    website: Optional[str] = None  # honeypot


@router.post("/alerts", status_code=201)
def create_alert(body: AlertIn, request: Request, db: Session = Depends(get_db)):
    if not mail_enabled():
        raise HTTPException(503, "Alertas por e-mail ainda não estão disponíveis")
    _rate_limit(f"al:{_ip(request)}", 10, 3600)
    if body.website:
        return {"status": "pending_confirmation"}
    try:
        filters = alert_svc.clean_filters(body.filters or {})
    except ValidationError:
        raise HTTPException(422, "Filtros inválidos")
    email = body.email.lower()
    active = db.query(func.count(SearchAlert.id)).filter(
        SearchAlert.email == email, SearchAlert.active.is_(True)).scalar()
    if active >= settings.alerts_max_per_email:
        raise HTTPException(429, f"Limite de {settings.alerts_max_per_email} alertas por e-mail")
    alert = SearchAlert(email=email, filters=filters, label=alert_svc.describe_filters(filters)[:300],
                        token=alert_svc.new_token(), confirmed=False, active=True)
    db.add(alert)
    sub = alert_svc.get_subscriber(db, email)
    db.commit()
    sent = alert_svc.send_confirmation(alert, sub)
    if not sent:
        raise HTTPException(502, "Não conseguimos enviar o e-mail de confirmação. Tente mais tarde.")
    return {"status": "pending_confirmation"}


class TokenIn(BaseModel):
    token: str


def _alert_by_token(db: Session, token: str) -> SearchAlert:
    alert = db.query(SearchAlert).filter(SearchAlert.token == token).first() if token else None
    if not alert:
        raise HTTPException(404, "Link inválido ou expirado")
    return alert


@router.post("/alerts/confirm")
def confirm_alert(body: TokenIn, db: Session = Depends(get_db)):
    alert = _alert_by_token(db, body.token)
    if not alert.confirmed:
        now = datetime.now(timezone.utc)
        alert.confirmed = True
        alert.confirmed_at = now
        alert.last_checked_at = now
        alert.active = True
        db.commit()
    sub = alert_svc.get_subscriber(db, alert.email)
    db.commit()
    return {"status": "confirmed", "label": alert.label, "email": alert.email, "manage_token": sub.manage_token}


@router.post("/alerts/unsubscribe")
def unsubscribe_alert(request: Request, token: Optional[str] = None, body: Optional[TokenIn] = None,
                      db: Session = Depends(get_db)):
    # Aceita JSON {token} (página) ou ?token= (List-Unsubscribe one-click).
    alert = _alert_by_token(db, (body.token if body else None) or token or "")
    alert.active = False
    sub = alert_svc.get_subscriber(db, alert.email)
    db.commit()
    return {"status": "unsubscribed", "label": alert.label, "manage_token": sub.manage_token}


# ---------------------------------------------------------------- gerenciar alertas (link mágico)
class ManageLinkIn(BaseModel):
    email: EmailStr
    website: Optional[str] = None  # honeypot


class AlertEditIn(BaseModel):
    filters: Optional[dict] = None
    active: Optional[bool] = None


def _subscriber(db: Session, x_manage_token: Optional[str]) -> AlertSubscriber:
    sub = (db.query(AlertSubscriber).filter(AlertSubscriber.manage_token == x_manage_token).first()
           if x_manage_token else None)
    if not sub:
        raise HTTPException(401, "Link inválido ou expirado. Peça um novo link de gerenciar.")
    return sub


def _alert_out(a: SearchAlert) -> dict:
    return {
        "id": str(a.id), "label": a.label or alert_svc.describe_filters(a.filters or {}),
        "filters": a.filters or {}, "confirmed": a.confirmed, "active": a.active,
        "created_at": a.created_at.isoformat() if a.created_at else None,
        "last_sent_at": a.last_sent_at.isoformat() if a.last_sent_at else None,
        "sent_count": a.sent_count,
    }


def _owned_alert(db: Session, sub: AlertSubscriber, alert_id: UUID) -> SearchAlert:
    alert = db.query(SearchAlert).filter(SearchAlert.id == alert_id, SearchAlert.email == sub.email).first()
    if not alert:
        raise HTTPException(404, "Alerta não encontrado")
    return alert


@router.post("/alerts/manage/link")
def request_manage_link(body: ManageLinkIn, request: Request, db: Session = Depends(get_db)):
    """Manda o link de gerenciar para o e-mail. A resposta é sempre a mesma (não revela se o e-mail tem alertas)."""
    if not mail_enabled():
        raise HTTPException(503, "Alertas por e-mail ainda não estão disponíveis")
    _rate_limit(f"ml:{_ip(request)}", 5, 3600)
    email = body.email.lower()
    _rate_limit(f"ml-mail:{email}", 3, 3600)
    ok = {"status": "sent_if_exists"}
    if body.website:
        return ok
    count = db.query(func.count(SearchAlert.id)).filter(SearchAlert.email == email).scalar()
    if count:
        sub = alert_svc.get_subscriber(db, email)
        db.commit()
        alert_svc.send_manage_link(sub, count)
    return ok


@router.get("/alerts/manage")
def manage_alerts(x_manage_token: Optional[str] = Header(default=None), db: Session = Depends(get_db)):
    sub = _subscriber(db, x_manage_token)
    alerts = (db.query(SearchAlert).filter(SearchAlert.email == sub.email)
              .order_by(SearchAlert.created_at.desc()).all())
    return {"email": sub.email, "max_alerts": settings.alerts_max_per_email, "alerts": [_alert_out(a) for a in alerts]}


@router.post("/alerts/manage/alerts", status_code=201)
def manage_create_alert(body: AlertEditIn, x_manage_token: Optional[str] = Header(default=None),
                        db: Session = Depends(get_db)):
    sub = _subscriber(db, x_manage_token)
    try:
        filters = alert_svc.clean_filters(body.filters or {})
    except ValidationError:
        raise HTTPException(422, "Filtros inválidos")
    active = db.query(func.count(SearchAlert.id)).filter(
        SearchAlert.email == sub.email, SearchAlert.active.is_(True)).scalar()
    if active >= settings.alerts_max_per_email:
        raise HTTPException(429, f"Limite de {settings.alerts_max_per_email} alertas ativos por e-mail")
    now = datetime.now(timezone.utc)
    # o link mágico veio do próprio e-mail: o alerta já nasce confirmado
    alert = SearchAlert(email=sub.email, filters=filters, label=alert_svc.describe_filters(filters)[:300],
                        token=alert_svc.new_token(), confirmed=True, confirmed_at=now, last_checked_at=now, active=True)
    db.add(alert)
    db.commit()
    return _alert_out(alert)


@router.patch("/alerts/manage/alerts/{alert_id}")
def manage_edit_alert(alert_id: UUID, body: AlertEditIn, x_manage_token: Optional[str] = Header(default=None),
                      db: Session = Depends(get_db)):
    sub = _subscriber(db, x_manage_token)
    alert = _owned_alert(db, sub, alert_id)
    now = datetime.now(timezone.utc)
    if body.filters is not None:
        try:
            filters = alert_svc.clean_filters(body.filters)
        except ValidationError:
            raise HTTPException(422, "Filtros inválidos")
        alert.filters = filters
        alert.label = alert_svc.describe_filters(filters)[:300]
    if body.active is not None and (body.active != alert.active or (body.active and not alert.confirmed)):
        if body.active:
            others = db.query(func.count(SearchAlert.id)).filter(
                SearchAlert.email == sub.email, SearchAlert.active.is_(True), SearchAlert.id != alert.id).scalar()
            if others >= settings.alerts_max_per_email:
                raise HTTPException(429, f"Limite de {settings.alerts_max_per_email} alertas ativos por e-mail")
            if not alert.confirmed:  # o link mágico comprova o e-mail
                alert.confirmed = True
                alert.confirmed_at = now
            alert.last_checked_at = now  # ao reativar, não manda o acumulado do período pausado
        alert.active = bool(body.active)
    db.commit()
    return _alert_out(alert)


@router.delete("/alerts/manage/alerts/{alert_id}", status_code=204)
def manage_delete_alert(alert_id: UUID, x_manage_token: Optional[str] = Header(default=None),
                        db: Session = Depends(get_db)):
    sub = _subscriber(db, x_manage_token)
    db.delete(_owned_alert(db, sub, alert_id))
    db.commit()
