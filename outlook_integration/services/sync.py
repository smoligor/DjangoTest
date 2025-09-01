from __future__ import annotations

import datetime as dt
from typing import Dict, Optional

from django.conf import settings
from django.db import transaction, IntegrityError
from django.utils import timezone

from ..utils.crypto import decrypt_blob
from ..utils.html import rewrite_cid_links, sanitize_html
from ..models import Attachment, EmailAddress, EmailMessage, MailboxAccount, Recipient
from . import graph_client as ms_graph
import requests


def _isoformat(dt_obj: dt.datetime) -> str:
    return dt_obj.replace(microsecond=0).isoformat()


def _parse_graph_dt(value: Optional[str]) -> Optional[dt.datetime]:
    if not value:
        return None
    s = str(value)
    # Normalize Z to +00:00; trim microseconds to 6 digits
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    # Split fraction
    try:
        date_part, tz_part = s.split("+", 1) if "+" in s else (s, None)
        if "." in date_part:
            head, frac = date_part.split(".", 1)
            # Keep up to 6 microseconds digits
            frac_only = ''.join([c for c in frac if c.isdigit()])
            frac_trim = frac_only[:6]
            date_part = f"{head}.{frac_trim}"
            s_norm = date_part + ("+" + tz_part if tz_part else "")
        else:
            s_norm = s
        dt_obj = dt.datetime.fromisoformat(s_norm)
        if dt_obj.tzinfo is None:
            dt_obj = dt_obj.replace(tzinfo=dt.timezone.utc)
        return dt_obj.astimezone(dt.timezone.utc)
    except Exception:
        # Fallback: naive parse
        try:
            return dt.datetime.fromisoformat(s)
        except Exception:
            return None


def ensure_mailbox(account: MailboxAccount) -> None:
    if not account.encrypted_refresh_token:
        raise RuntimeError("Mailbox has no refresh token")


def sync_mailbox(account: MailboxAccount) -> Dict[str, int]:
    ensure_mailbox(account)

    refresh_token = decrypt_blob(account.encrypted_refresh_token).decode()
    token = ms_graph.access_token_from_refresh(refresh_token)

    now = timezone.now()
    lookback_days = int(getattr(settings, "SYNC_LOOKBACK_DAYS", 90))
    since_default = now - dt.timedelta(days=lookback_days)

    stats = {"messages": 0, "attachments": 0}

    # Inbox
    slack = int(getattr(settings, "SYNC_SINCE_SLACK_SECONDS", 30))
    since_inbox_raw = account.last_synced_inbox_at or since_default
    since_inbox = max(since_default, since_inbox_raw - dt.timedelta(seconds=slack))
    stats_inbox = _sync_folder(account, token, folder="Inbox", since=since_inbox)
    # Sent
    since_sent_raw = account.last_synced_sent_at or since_default
    since_sent = max(since_default, since_sent_raw - dt.timedelta(seconds=slack))
    stats_sent = _sync_folder(account, token, folder="SentItems", since=since_sent)

    stats["messages"] = stats_inbox["messages"] + stats_sent["messages"]
    stats["attachments"] = stats_inbox["attachments"] + stats_sent["attachments"]

    # Update last_synced_* to current time
    account.last_synced_inbox_at = now
    account.last_synced_sent_at = now
    account.save(update_fields=["last_synced_inbox_at", "last_synced_sent_at", "updated_at"])

    return stats


def _sync_folder(account: MailboxAccount, token: str, folder: str, since: dt.datetime) -> Dict[str, int]:
    stats = {"messages": 0, "attachments": 0}
    since_iso = _isoformat(since)
    for msg in ms_graph.list_messages(folder=folder, token=token, since_iso=since_iso, top=25):
        with transaction.atomic():
            m, created = _upsert_message_from_graph(account, msg, folder)
            stats["messages"] += int(created)
            if m.has_attachments:
                stats["attachments"] += _handle_attachments(m, msg, token)
    return stats


def _get_or_create_address(addr_obj: Optional[dict]) -> Optional[EmailAddress]:
    if not addr_obj:
        return None
    email = (addr_obj.get("emailAddress", {}) or {}).get("address")
    name = (addr_obj.get("emailAddress", {}) or {}).get("name") or ""
    if not email:
        return None
    email = str(email).strip().lower()
    ea = EmailAddress.objects.filter(email=email).first()
    if not ea:
        try:
            ea = EmailAddress.objects.create(email=email, display_name=name)
        except IntegrityError:
            # Handle race where another transaction inserted the same email
            ea = EmailAddress.objects.get(email=email)
    if name and ea.display_name != name:
        ea.display_name = name
        ea.save(update_fields=["display_name"])
    return ea


def _upsert_message_from_graph(account: MailboxAccount, g: dict, folder: str) -> tuple[EmailMessage, bool]:
    graph_id = g.get("id")
    subject = g.get("subject") or ""
    internet_message_id = g.get("internetMessageId") or ""
    conversation_id = g.get("conversationId") or ""

    received_at = _parse_graph_dt(g.get("receivedDateTime"))
    sent_at = _parse_graph_dt(g.get("sentDateTime"))

    body = g.get("body") or {}
    body_content = body.get("content") or ""
    body_sanitized = sanitize_html(body_content)
    body_preview = g.get("bodyPreview") or ""

    is_read = bool(g.get("isRead"))
    has_attachments = bool(g.get("hasAttachments"))

    from_addr = _get_or_create_address(g.get("from"))
    m, created = EmailMessage.objects.get_or_create(
        graph_id=graph_id,
        defaults={
            "mailbox": account,
            "folder": EmailMessage.FOLDER_SENT if folder.lower() == "sentitems" else EmailMessage.FOLDER_INBOX,
            "subject": subject,
            "from_address": from_addr,
            "internet_message_id": internet_message_id,
            "conversation_id": conversation_id,
            "received_at": received_at,
            "sent_at": sent_at,
            "body_html_original": body_content,
            "body_html_sanitized": body_sanitized,
            "body_text": body_preview,
            "is_read": is_read,
            "has_attachments": has_attachments,
        },
    )

    if not created:
        changed = False
        fields = []
        for f, v in [
            ("subject", subject),
            ("from_address", from_addr),
            ("internet_message_id", internet_message_id),
            ("conversation_id", conversation_id),
            ("received_at", received_at),
            ("sent_at", sent_at),
            ("body_html_original", body_content),
            ("body_html_sanitized", body_sanitized),
            ("body_text", body_preview),
            ("is_read", is_read),
            ("has_attachments", has_attachments),
        ]:
            if getattr(m, f) != v:
                setattr(m, f, v)
                changed = True
                fields.append(f)
        if changed:
            m.save(update_fields=fields + ["updated_at"])

    # Recipients: to/cc/bcc
    for r in g.get("toRecipients") or []:
        _maybe_add_recipient(m, _get_or_create_address(r), Recipient.TYPE_TO)
    for r in g.get("ccRecipients") or []:
        _maybe_add_recipient(m, _get_or_create_address(r), Recipient.TYPE_CC)
    for r in g.get("bccRecipients") or []:
        _maybe_add_recipient(m, _get_or_create_address(r), Recipient.TYPE_BCC)

    return m, created


def _maybe_add_recipient(message: EmailMessage, address: Optional[EmailAddress], rtype: str) -> None:
    if not address:
        return
    Recipient.objects.get_or_create(message=message, address=address, type=rtype)


def _handle_attachments(message: EmailMessage, g: dict, token: str) -> int:
    count = 0
    attachments = ms_graph.list_attachments(g["id"], token)
    max_bytes = int(getattr(settings, "ATTACHMENT_MAX_BYTES", 20 * 1024 * 1024))
    for a in attachments:
        if a.get("@odata.type") != "#microsoft.graph.fileAttachment":
            # Skip item/reference attachments in MVP
            continue
        size = int(a.get("size") or 0)
        content_id = a.get("contentId") or ""
        is_inline = bool(a.get("isInline"))
        att, _ = Attachment.objects.get_or_create(
            message=message,
            graph_id=a.get("id"),
            defaults={
                "name": a.get("name") or "",
                "content_type": a.get("contentType") or "",
                "size": size,
                "is_inline": is_inline,
                "content_id": content_id,
            },
        )
        # Re-download if needed (size within limit)
        content: Optional[bytes] = None
        if size <= max_bytes:
            try:
                content = ms_graph.download_attachment_content(g["id"], a.get("id"), token)
            except requests.RequestException:
                content = None
        if content is not None:
            att.content = content
            att.size = len(content)
            att.save(update_fields=["content", "size", "updated_at"])
            count += 1

    return count
