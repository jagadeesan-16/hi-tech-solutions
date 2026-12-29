"""Non-blocking, HTML-safe email notifications via Google Apps Script Web App (₹0/month).

Security invariants:
- Strictly allows https://script.google.com/macros/s/.../exec webhooks (and Google's single
  https://script.googleusercontent.com/ redirect hop) to prevent SSRF.
- Sends shared secret in the HTTPS POST body (Apps Script doPost does not expose custom headers).
- Escapes all customer/dynamic values with html.escape() and strips CR/LF from subjects.
- Never raises into customer checkout/booking paths and never logs secrets or full webhook URLs.
"""

import html
import logging
import re
from urllib.parse import urlparse

import httpx

from app.core.config import Settings

logger = logging.getLogger(__name__)

_EMAIL_RE = re.compile(r"^[^\s@<>()[\]\\,;:\"\r\n]+@[^\s@<>()[\]\\,;:\"\r\n]+\.[^\s@<>()[\]\\,;:\"\r\n]+$")
_CTRL_RE = re.compile(r"[\r\n\0]+")
_ALLOWED_REDIRECT_HOST = "script.googleusercontent.com"


def is_valid_email(value: str | None) -> bool:
    if not value:
        return False
    cleaned = value.strip()
    return len(cleaned) <= 254 and bool(_EMAIL_RE.match(cleaned))


def sanitize_subject(value: str) -> str:
    return _CTRL_RE.sub(" ", value).strip()[:180]


def format_inr(price_paise: int) -> str:
    return f"Rs. {price_paise / 100:,.2f}"


def _is_safe_redirect(url: str) -> bool:
    parsed = urlparse(url)
    return parsed.scheme == "https" and parsed.netloc == _ALLOWED_REDIRECT_HOST


def _render_email_html(title: str, intro: str, rows: list[tuple[str, str]], footer_note: str) -> str:
    safe_title = html.escape(title)
    safe_intro = html.escape(intro)
    safe_footer = html.escape(footer_note)
    rows_html = "".join(
        f"<tr>"
        '<td style="padding:8px 12px;border-bottom:1px solid #e5e7eb;'
        'color:#6b7280;font-size:13px;white-space:nowrap;">'
        f"{html.escape(label)}</td>"
        f'<td style="padding:8px 12px;border-bottom:1px solid #e5e7eb;color:#111827;font-size:13px;font-weight:600;">'
        f"{html.escape(val)}</td>"
        f"</tr>"
        for label, val in rows
        if val
    )
    return (
        '<!DOCTYPE html><html><body style="margin:0;padding:16px;background:#f4f7f5;'
        'font-family:Arial,sans-serif;color:#111827;">'
        '<div style="max-width:560px;margin:0 auto;background:#ffffff;border:1px solid #dce6e0;'
        'border-radius:12px;overflow:hidden;">'
        '<div style="background:#0f5c41;padding:16px 20px;color:#ffffff;">'
        '<div style="font-size:18px;font-weight:700;">HI-Tech-IT-Solutions</div>'
        f'<div style="font-size:13px;opacity:0.9;margin-top:2px;">{safe_title}</div>'
        "</div>"
        '<div style="padding:20px;">'
        f'<p style="margin:0 0 14px;font-size:14px;line-height:1.5;color:#374151;">{safe_intro}</p>'
        f'<table style="width:100%;border-collapse:collapse;border:1px solid #e5e7eb;border-radius:8px;">'
        f"{rows_html}</table>"
        f'<p style="margin:16px 0 0;font-size:12px;line-height:1.5;color:#6b7280;">{safe_footer}</p>'
        "</div></div></body></html>"
    )


def _render_email_text(title: str, intro: str, rows: list[tuple[str, str]], footer_note: str) -> str:
    lines = [f"HI-Tech-IT-Solutions — {title}", "", intro, ""]
    for label, val in rows:
        if val:
            lines.append(f"{label}: {val}")
    lines.extend(["", footer_note])
    return "\n".join(lines)


async def send_via_google_script(
    settings: Settings,
    *,
    to: str,
    subject: str,
    title: str,
    intro: str,
    rows: list[tuple[str, str]],
    footer_note: str,
    reply_to: str | None = None,
) -> bool:
    """Send one branded notification email via configured Google Apps Script Web App."""
    if not settings.email_notifications_enabled:
        return False
    if not settings.google_script_webhook_url or settings.google_script_webhook_secret is None:
        logger.warning("Email notifications enabled but webhook URL or secret is missing")
        return False
    if not is_valid_email(to):
        logger.warning("Skipping email notification due to invalid recipient format")
        return False

    clean_subject = sanitize_subject(subject)
    html_body = _render_email_html(title, intro, rows, footer_note)
    text_body = _render_email_text(title, intro, rows, footer_note)
    payload: dict[str, str] = {
        "secret": settings.google_script_webhook_secret.get_secret_value().strip(),
        "to": to.strip(),
        "subject": clean_subject,
        "textBody": text_body,
        "htmlBody": html_body,
    }
    if reply_to and is_valid_email(reply_to):
        payload["replyTo"] = reply_to.strip()

    try:
        async with httpx.AsyncClient(timeout=10.0, follow_redirects=False) as client:
            resp = await client.post(settings.google_script_webhook_url, json=payload)
            if resp.status_code in {301, 302, 303, 307, 308}:
                location = resp.headers.get("location", "")
                if not _is_safe_redirect(location):
                    logger.warning("Blocked unexpected redirect host from email webhook")
                    return False
                resp = await client.get(location)

        if resp.status_code >= 400:
            logger.warning("Email webhook returned HTTP error", extra={"webhookStatus": resp.status_code})
            return False

        try:
            body = resp.json()
        except ValueError:
            body = {}
        if isinstance(body, dict) and body.get("ok") is True:
            return True

        logger.warning("Email webhook reported failure")
        return False
    except httpx.HTTPError:
        logger.warning("Email webhook request failed")
        return False


def _track_footer(settings: Settings, reference_no: str) -> str:
    track_url = f"{settings.app_url.rstrip('/')}/track?ref={reference_no}"
    return f"Track status anytime with your reference number and phone at: {track_url}"


def resolve_owner_email(settings: Settings, fallback_shop_email: str | None) -> str | None:
    if settings.notification_owner_email and is_valid_email(settings.notification_owner_email):
        return settings.notification_owner_email.strip()
    if fallback_shop_email and is_valid_email(fallback_shop_email):
        return fallback_shop_email.strip()
    return None


async def notify_order_submitted(
    settings: Settings,
    *,
    owner_email: str | None,
    order_no: str,
    product_name: str,
    product_sku: str,
    quantity: int,
    total_paise: int,
    customer_name: str,
    customer_phone: str,
    customer_email: str | None,
    delivery_address: str,
    notes: str | None,
) -> None:
    rows = [
        ("Order Ref", order_no),
        ("Product", f"{product_name} ({product_sku})"),
        ("Quantity", str(quantity)),
        ("Total", format_inr(total_paise)),
        ("Payment", "Google Pay (GPay Only — Pending Verification)"),
        ("Customer", f"{customer_name} ({customer_phone})"),
        ("Customer Email", customer_email or "Not provided"),
        ("Address", delivery_address),
        ("Notes", notes or ""),
    ]
    if owner_email:
        await send_via_google_script(
            settings,
            to=owner_email,
            subject=f"Order Received: {order_no} — {format_inr(total_paise)}",
            title=f"Order Received — {order_no}",
            intro="A customer placed a confirmed order request on your store.",
            rows=rows,
            footer_note="Review and verify GPay payment inside Admin Console -> Operations.",
            reply_to=customer_email,
        )
    if customer_email:
        await send_via_google_script(
            settings,
            to=customer_email,
            subject=f"Order Placed: {order_no} | HI-Tech-IT-Solutions",
            title="Order Placed — Reference Details",
            intro="Thank you for your order! Save your reference number below to track your order anytime.",
            rows=[
                ("Order Ref", order_no),
                ("Product", f"{product_name} ({product_sku}) x{quantity}"),
                ("Total", format_inr(total_paise)),
                ("Delivery Address", delivery_address),
                ("Payment Status", "Pending GPay Verification"),
            ],
            footer_note=_track_footer(settings, order_no),
            reply_to=owner_email,
        )


async def notify_order_batch_submitted(
    settings: Settings,
    *,
    owner_email: str | None,
    group_reference_no: str,
    lines: list[tuple[str, str, int, int, str]],  # (order_no, product_name, qty, total_paise, sku)
    total_paise: int,
    customer_name: str,
    customer_phone: str,
    customer_email: str | None,
    delivery_address: str,
    notes: str | None,
) -> None:
    item_count = len(lines)
    summary_rows: list[tuple[str, str]] = [
        ("Batch Ref", group_reference_no),
        ("Items Count", str(item_count)),
        ("Combined Total", format_inr(total_paise)),
    ]
    for order_no, name, qty, line_paise, sku in lines:
        summary_rows.append((order_no, f"{name} ({sku}) x{qty} — {format_inr(line_paise)}"))

    if owner_email:
        admin_rows = [
            *summary_rows,
            ("Payment", "Google Pay (GPay Only — Awaiting Confirmation)"),
            ("Customer", f"{customer_name} ({customer_phone})"),
            ("Customer Email", customer_email or "Not provided"),
            ("Address", delivery_address),
            ("Notes", notes or ""),
        ]
        await send_via_google_script(
            settings,
            to=owner_email,
            subject=f"Order Received: {group_reference_no} ({item_count} items) — {format_inr(total_paise)}",
            title=f"Order Received — {group_reference_no}",
            intro="A customer placed a confirmed multi-product order on your store.",
            rows=admin_rows,
            footer_note="Review items and verify GPay payment inside Admin Console -> Operations.",
        )

    if customer_email:
        first_ref = lines[0][0] if lines else group_reference_no
        customer_rows = [
            *summary_rows,
            ("Delivery Address", delivery_address),
            ("Payment Status", "Awaiting GPay Confirmation"),
        ]
        await send_via_google_script(
            settings,
            to=customer_email,
            subject=f"Order Placed: {group_reference_no} ({item_count} items) | HI-Tech-IT-Solutions",
            title="Order Placed — Reference Details",
            intro="Thank you for your order! Save your item reference numbers below to track status anytime.",
            rows=customer_rows,
            footer_note=_track_footer(settings, first_ref),
        )


async def notify_repair_submitted(
    settings: Settings,
    *,
    owner_email: str | None,
    ticket_no: str,
    device_type: str,
    brand: str,
    model: str,
    issue_description: str,
    customer_name: str,
    customer_phone: str,
    customer_email: str | None,
) -> None:
    label = device_type.replace("_", " ")
    rows = [
        ("Ticket Ref", ticket_no),
        ("Service / Device", f"{label} — {brand} {model}"),
        ("Details", issue_description),
        ("Customer", f"{customer_name} ({customer_phone})"),
        ("Customer Email", customer_email or "Not provided"),
    ]
    if owner_email:
        await send_via_google_script(
            settings,
            to=owner_email,
            subject=f"New {label} Request {ticket_no}",
            title=f"New {label} Request",
            intro="A customer submitted a confirmed service request.",
            rows=rows,
            footer_note="Open Admin Console -> Operations to review and update status.",
            reply_to=customer_email,
        )
    if customer_email:
        await send_via_google_script(
            settings,
            to=customer_email,
            subject=f"Request Confirmed: {ticket_no} | HI-Tech-IT-Solutions",
            title="Service Request Confirmed",
            intro="We received your request. Final estimate and timeline are confirmed after inspection/review.",
            rows=[
                ("Ticket Ref", ticket_no),
                ("Service / Device", f"{label} — {brand} {model}"),
                ("Status", "SUBMITTED"),
            ],
            footer_note=_track_footer(settings, ticket_no),
            reply_to=owner_email,
        )


async def notify_cctv_submitted(
    settings: Settings,
    *,
    owner_email: str | None,
    reference_no: str,
    property_type: str,
    camera_count: int,
    site_city_area: str,
    site_address: str,
    customer_name: str,
    customer_phone: str,
    customer_email: str | None,
    notes: str | None,
) -> None:
    rows = [
        ("Reference", reference_no),
        ("Property", property_type),
        ("Cameras", str(camera_count)),
        ("Area", site_city_area),
        ("Address", site_address),
        ("Customer", f"{customer_name} ({customer_phone})"),
        ("Customer Email", customer_email or "Not provided"),
        ("Notes", notes or ""),
    ]
    if owner_email:
        await send_via_google_script(
            settings,
            to=owner_email,
            subject=f"New CCTV Inquiry {reference_no} ({camera_count} cams)",
            title="New CCTV Quotation Inquiry",
            intro="A customer requested a CCTV installation inquiry and quote.",
            rows=rows,
            footer_note="Open Admin Console -> Operations to schedule site review or send quotation.",
            reply_to=customer_email,
        )
    if customer_email:
        await send_via_google_script(
            settings,
            to=customer_email,
            subject=f"CCTV Inquiry Received: {reference_no} | HI-Tech-IT-Solutions",
            title="CCTV Inquiry Confirmed",
            intro="Thank you for reaching out. Our team will review your site requirements and share a quotation.",
            rows=[
                ("Reference", reference_no),
                ("Property", property_type),
                ("Cameras", str(camera_count)),
                ("Area", site_city_area),
            ],
            footer_note=_track_footer(settings, reference_no),
            reply_to=owner_email,
        )


async def notify_repair_status_updated(
    settings: Settings,
    *,
    owner_email: str | None,
    ticket_no: str,
    device_label: str,
    new_status: str,
    note: str | None,
    customer_email: str | None,
) -> None:
    if not customer_email:
        return
    status_label = new_status.replace("_", " ")
    await send_via_google_script(
        settings,
        to=customer_email,
        subject=f"Update on {ticket_no}: {status_label} | HI-Tech-IT-Solutions",
        title="Service Status Updated",
        intro=f"Your service request status has been updated to {status_label}.",
        rows=[
            ("Ticket Ref", ticket_no),
            ("Device", device_label),
            ("Status", status_label),
            ("Note", note or ""),
        ],
        footer_note=_track_footer(settings, ticket_no),
        reply_to=owner_email,
    )


async def notify_quotation_sent(
    settings: Settings,
    *,
    owner_email: str | None,
    reference_no: str,
    quote_no: str,
    total_paise: int,
    customer_email: str | None,
) -> None:
    if not customer_email:
        return
    await send_via_google_script(
        settings,
        to=customer_email,
        subject=f"CCTV Quotation {quote_no} Ready | HI-Tech-IT-Solutions",
        title="Quotation Ready for Review",
        intro="Your CCTV installation quotation is ready to review and accept online.",
        rows=[
            ("Inquiry Ref", reference_no),
            ("Quotation No", quote_no),
            ("Total", format_inr(total_paise)),
        ],
        footer_note=_track_footer(settings, reference_no),
        reply_to=owner_email,
    )


async def notify_quotation_accepted(
    settings: Settings,
    *,
    owner_email: str | None,
    reference_no: str,
    quote_no: str,
    total_paise: int,
) -> None:
    if not owner_email:
        return
    await send_via_google_script(
        settings,
        to=owner_email,
        subject=f"Quotation Accepted: {quote_no} ({format_inr(total_paise)})",
        title="CCTV Quotation Accepted",
        intro="A customer accepted their CCTV quotation online.",
        rows=[
            ("Inquiry Ref", reference_no),
            ("Quotation No", quote_no),
            ("Total", format_inr(total_paise)),
        ],
        footer_note="Open Admin Console -> Operations to schedule installation.",
    )


async def notify_order_updated(
    settings: Settings,
    *,
    owner_email: str | None,
    order_no: str,
    product_name: str,
    order_status: str,
    payment_status: str,
    customer_email: str | None,
) -> None:
    if not customer_email:
        return
    await send_via_google_script(
        settings,
        to=customer_email,
        subject=f"Order Update {order_no}: {order_status.replace('_', ' ')} | HI-Tech-IT-Solutions",
        title="Order Updated",
        intro="There is an update on your order request.",
        rows=[
            ("Order Ref", order_no),
            ("Product", product_name),
            ("Order Status", order_status.replace("_", " ")),
            ("Payment Status", payment_status.replace("_", " ")),
        ],
        footer_note=_track_footer(settings, order_no),
        reply_to=owner_email,
    )
