"""Alertas de busca: avisa por e-mail quando aparece imóvel novo que bate com a busca salva.

Gatilhos: fim de cada coleta (tarefa Celery run_scrape), aprovação de anúncio direto e uma
verificação horária (Celery Beat). A janela é first_seen_at > last_checked_at do alerta.
"""
from __future__ import annotations

import html
import logging
import secrets
from datetime import datetime, timezone
from urllib.parse import urlencode

from sqlalchemy.orm import Session, selectinload

from app.config import settings
from app.models.property import Property
from app.models.alert_subscriber import AlertSubscriber
from app.models.search_alert import SearchAlert
from app.schemas.property import PropertyFilterParams
from app.services.mailer import mail_enabled, send_email
from app.services.property_service import _active_query, apply_filters

logger = logging.getLogger(__name__)

# Só estes filtros podem ser salvos num alerta (os mesmos da listagem).
ALERT_FILTER_KEYS = (
    "business_type", "property_type", "neighborhood", "city", "min_price", "max_price",
    "min_area", "bedrooms", "bathrooms", "garage_spaces", "source_id", "search",
    "with_price", "with_photos",
)
MAX_ITEMS_PER_EMAIL = 12

TYPE_LABELS = {"casa": "Casa", "apartamento": "Apartamento", "terreno": "Terreno", "sobrado": "Sobrado",
               "comercial": "Comercial", "sala": "Sala", "barracao": "Barracão", "chacara": "Chácara",
               "sitio": "Sítio", "fazenda": "Fazenda", "outro": "Outro"}


def clean_filters(raw: dict) -> dict:
    out = {}
    for k in ALERT_FILTER_KEYS:
        v = raw.get(k)
        if v is None or (isinstance(v, str) and not v.strip()):
            continue
        out[k] = v.strip() if isinstance(v, str) else v
    PropertyFilterParams(**out)  # valida tipos (levanta ValidationError)
    return out


def describe_filters(f: dict) -> str:
    parts = []
    if f.get("business_type"):
        parts.append({"sale": "à venda", "rent": "para alugar"}.get(f["business_type"], f["business_type"]))
    if f.get("property_type"):
        parts.append(", ".join(TYPE_LABELS.get(t, t) for t in str(f["property_type"]).split(",")))
    if f.get("neighborhood"):
        parts.append("bairro " + ", ".join(str(f["neighborhood"]).split(",")))
    if f.get("city"):
        parts.append(str(f["city"]))
    if f.get("min_price") or f.get("max_price"):
        lo = f"R$ {float(f['min_price']):,.0f}".replace(",", ".") if f.get("min_price") else "R$ 0"
        hi = f"R$ {float(f['max_price']):,.0f}".replace(",", ".") if f.get("max_price") else "sem teto"
        parts.append(f"{lo} a {hi}")
    if f.get("bedrooms"):
        parts.append(f"{f['bedrooms']}+ quartos")
    if f.get("bathrooms"):
        parts.append(f"{f['bathrooms']}+ banheiros")
    if f.get("garage_spaces"):
        parts.append(f"{f['garage_spaces']}+ vagas")
    if f.get("min_area"):
        parts.append(f"{f['min_area']}+ m²")
    if f.get("search"):
        parts.append(f"“{f['search']}”")
    return " · ".join(parts) or "todos os imóveis"


def new_token() -> str:
    return secrets.token_urlsafe(32)


def _base() -> str:
    return settings.public_base_url.rstrip("/")


def unsubscribe_url(alert: SearchAlert) -> str:
    return f"{_base()}/alertas/cancelar?token={alert.token}"


def confirm_url(alert: SearchAlert) -> str:
    return f"{_base()}/alertas/confirmar?token={alert.token}"


def get_subscriber(db: Session, email: str) -> AlertSubscriber:
    """Dono dos alertas daquele e-mail (cria na primeira vez, com o token do link mágico)."""
    email = email.strip().lower()
    sub = db.query(AlertSubscriber).filter(AlertSubscriber.email == email).first()
    if not sub:
        sub = AlertSubscriber(email=email, manage_token=new_token())
        db.add(sub)
        db.flush()
    return sub


def manage_url(sub: AlertSubscriber) -> str:
    return f"{_base()}/alertas/gerenciar?token={sub.manage_token}"


def search_url(f: dict) -> str:
    return f"{_base()}/imoveis?{urlencode({**f, 'ordering': 'newest'})}"


def _layout(body: str, unsub: str | None, manage: str | None = None) -> str:
    links = []
    if manage:
        links.append(f'<a href="{manage}">Gerenciar meus alertas</a>')
    if unsub:
        links.append(f'<a href="{unsub}">Cancelar este alerta</a>')
    foot = (f'<p style="color:#64748b;font-size:12px;margin-top:24px">Você recebe este e-mail porque criou um alerta em '
            f'<a href="{_base()}">{html.escape(_base().split("//")[-1])}</a>. '
            + " · ".join(links) + ("." if links else "") + "</p>")
    return (f'<div style="font-family:Arial,Helvetica,sans-serif;max-width:600px;margin:auto;color:#0f172a">'
            f'<h2 style="color:#047857;margin-bottom:4px">Imóveis Ji-Paraná</h2>{body}{foot}</div>')


def send_confirmation(alert: SearchAlert, sub: AlertSubscriber | None = None) -> bool:
    desc = html.escape(alert.label or describe_filters(alert.filters))
    body = (f"<p>Recebemos um pedido de alerta para: <strong>{desc}</strong>.</p>"
            f'<p><a href="{confirm_url(alert)}" style="background:#059669;color:#fff;padding:10px 18px;border-radius:8px;'
            f'text-decoration:none;display:inline-block">Confirmar alerta</a></p>'
            "<p>Se não foi você, ignore este e-mail: nada será enviado sem confirmação.</p>")
    manage = manage_url(sub) if sub else None
    if manage:
        body += f'<p style="font-size:14px">Para ver, editar ou pausar todos os seus alertas: <a href="{manage}">gerenciar meus alertas</a>.</p>'
    text = (f"Recebemos um pedido de alerta para: {alert.label or describe_filters(alert.filters)}.\n"
            f"Confirme aqui: {confirm_url(alert)}\nSe não foi você, ignore este e-mail."
            + (f"\nGerenciar meus alertas: {manage}" if manage else ""))
    return send_email(alert.email, "Confirme seu alerta de imóveis", _layout(body, None, manage), text)


def send_manage_link(sub: AlertSubscriber, count: int) -> bool:
    url = manage_url(sub)
    body = (f"<p>Aqui está o link para gerenciar {'o seu alerta' if count == 1 else f'os seus {count} alertas'} de imóveis: "
            "ver, editar os filtros, pausar, excluir ou criar outro.</p>"
            f'<p><a href="{url}" style="background:#059669;color:#fff;padding:10px 18px;border-radius:8px;'
            f'text-decoration:none;display:inline-block">Gerenciar meus alertas</a></p>'
            "<p>Não compartilhe este link: quem tiver ele consegue mexer nos seus alertas. "
            "Se não foi você que pediu, é só ignorar este e-mail.</p>")
    text = f"Gerencie seus alertas de imóveis aqui: {url}\nNão compartilhe este link. Se não foi você, ignore este e-mail."
    return send_email(sub.email, "Seu link para gerenciar os alertas de imóveis", _layout(body, None), text)


def _price(p: Property) -> str:
    if not p.price or float(p.price) <= 0:
        return "Preço sob consulta"
    s = f"R$ {float(p.price):,.0f}".replace(",", ".")
    return s + ("/mês" if getattr(p.business_type, "value", p.business_type) == "rent" else "")


def send_matches(alert: SearchAlert, props: list[Property], total: int, sub: AlertSubscriber | None = None) -> bool:
    desc = alert.label or describe_filters(alert.filters)
    rows = []
    for p in props:
        img = p.images[0].url if p.images else None
        url = f"{_base()}/imoveis/{p.id}"
        details = " · ".join(x for x in [
            TYPE_LABELS.get(getattr(p.property_type, "value", p.property_type), ""),
            p.neighborhood or "", f"{p.bedrooms} quartos" if p.bedrooms else "",
            p.source.name if p.source else ""] if x)
        rows.append(
            '<tr><td style="padding:8px 0;border-bottom:1px solid #e2e8f0">'
            + (f'<img src="{html.escape(img)}" width="120" style="border-radius:8px;float:left;margin-right:12px" alt="">' if img else "")
            + f'<a href="{url}" style="font-weight:bold;color:#0f172a">{html.escape(p.title or "Imóvel")}</a><br>'
            f'<span style="color:#047857;font-weight:bold">{_price(p)}</span><br>'
            f'<span style="color:#64748b;font-size:13px">{html.escape(details)}</span></td></tr>')
    more = (f'<p><a href="{search_url(alert.filters)}">Ver todos os {total} novos imóveis →</a></p>'
            if total > len(props) else f'<p><a href="{search_url(alert.filters)}">Ver a busca completa →</a></p>')
    body = (f"<p>{total} imóve{'is novos' if total > 1 else 'l novo'} para <strong>{html.escape(desc)}</strong>:</p>"
            f'<table width="100%" cellspacing="0">{"".join(rows)}</table>{more}')
    text = f"{total} imóvel(is) novo(s) para {desc}:\n\n" + "\n".join(
        f"- {p.title or 'Imóvel'} — {_price(p)} — {_base()}/imoveis/{p.id}" for p in props
    ) + f"\n\nVer tudo: {search_url(alert.filters)}\nCancelar alerta: {unsubscribe_url(alert)}" + (
        f"\nGerenciar meus alertas: {manage_url(sub)}" if sub else "")
    subject = f"{total} novo{'s' if total > 1 else ''} imóve{'is' if total > 1 else 'l'}: {desc}"[:150]
    return send_email(alert.email, subject, _layout(body, unsubscribe_url(alert), manage_url(sub) if sub else None), text,
                      unsubscribe_url=unsubscribe_url(alert))


def process_alerts(db: Session) -> dict:
    """Verifica todos os alertas confirmados. Idempotente (janela por alerta)."""
    if not mail_enabled():
        return {"status": "mail_disabled"}
    sent = checked = 0
    alerts = db.query(SearchAlert).filter(SearchAlert.active.is_(True), SearchAlert.confirmed.is_(True)).all()
    for alert in alerts:
        now = datetime.now(timezone.utc)
        since = alert.last_checked_at or alert.confirmed_at or now
        try:
            filters = PropertyFilterParams(**(alert.filters or {}))
        except Exception:  # noqa: BLE001
            logger.warning("[alerts] filtros inválidos no alerta %s", alert.id)
            continue
        q = apply_filters(_active_query(db), filters).filter(Property.first_seen_at > since)
        total = q.count()
        checked += 1
        if total:
            props = (q.options(selectinload(Property.images), selectinload(Property.source))
                     .order_by(Property.first_seen_at.desc()).limit(MAX_ITEMS_PER_EMAIL).all())
            if send_matches(alert, props, total, get_subscriber(db, alert.email)):
                alert.last_sent_at = now
                alert.sent_count += 1
                sent += 1
            else:
                continue  # tenta de novo na próxima rodada, sem avançar a janela
        alert.last_checked_at = now
        db.commit()
    logger.info("[alerts] %d alertas verificados, %d e-mails enviados", checked, sent)
    return {"checked": checked, "sent": sent}
