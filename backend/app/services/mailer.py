"""Envio de e-mail simples: Resend (RESEND_API_KEY) ou SMTP (SMTP_HOST...). Sem config = desligado."""
from __future__ import annotations

import logging
import smtplib
import ssl
from email.message import EmailMessage
from email.utils import make_msgid

import httpx

from app.config import settings

logger = logging.getLogger(__name__)


def mail_enabled() -> bool:
    return bool(settings.resend_api_key or settings.smtp_host)


def send_email(to: str, subject: str, html: str, text: str, *, unsubscribe_url: str | None = None) -> bool:
    headers = {}
    if unsubscribe_url:
        headers["List-Unsubscribe"] = f"<{unsubscribe_url}>"
    if settings.resend_api_key:
        try:
            r = httpx.post(
                "https://api.resend.com/emails",
                headers={"Authorization": f"Bearer {settings.resend_api_key}"},
                json={"from": settings.mail_from, "to": [to], "subject": subject,
                      "html": html, "text": text, "headers": headers},
                timeout=20,
            )
            if r.status_code >= 300:
                logger.error("[mail] Resend %s: %s", r.status_code, r.text[:300])
                return False
            return True
        except httpx.HTTPError as exc:
            logger.error("[mail] Resend falhou: %s", exc)
            return False
    if settings.smtp_host:
        msg = EmailMessage()
        msg["From"] = settings.mail_from
        msg["To"] = to
        msg["Subject"] = subject
        msg["Message-ID"] = make_msgid(domain=settings.mail_from.split("@")[-1].strip("> "))
        for k, v in headers.items():
            msg[k] = v
        msg.set_content(text)
        msg.add_alternative(html, subtype="html")
        try:
            if settings.smtp_ssl:
                with smtplib.SMTP_SSL(settings.smtp_host, settings.smtp_port, timeout=20,
                                      context=ssl.create_default_context()) as s:
                    if settings.smtp_user:
                        s.login(settings.smtp_user, settings.smtp_password)
                    s.send_message(msg)
            else:
                with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=20) as s:
                    s.starttls(context=ssl.create_default_context())
                    if settings.smtp_user:
                        s.login(settings.smtp_user, settings.smtp_password)
                    s.send_message(msg)
            return True
        except (smtplib.SMTPException, OSError) as exc:
            logger.error("[mail] SMTP falhou: %s", exc)
            return False
    logger.warning("[mail] nenhum provedor configurado; e-mail para %s não enviado: %s", to, subject)
    return False
