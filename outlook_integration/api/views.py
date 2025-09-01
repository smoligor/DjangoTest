from __future__ import annotations

import base64
import secrets

from django.conf import settings
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect
from django.views.decorators.csrf import csrf_exempt
from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status as drf_status

import requests

from ..utils.crypto import encrypt_blob
from ..models import MailboxAccount, EmailMessage
from ..services import graph_client
from .serializers import (
    MailboxAccountSerializer,
    StatusResponseSerializer,
    OAuthCallbackResponseSerializer,
)


def oauth_login(request: HttpRequest) -> HttpResponse:
    state = secrets.token_urlsafe(16)
    request.session["oauth_state"] = state
    url = graph_client.build_authorize_url(state=state, redirect_uri=settings.MS_REDIRECT_URI)
    return redirect(url)


@api_view(["GET"])
def oauth_callback(request: HttpRequest) -> Response:
    state = request.GET.get("state")
    code = request.GET.get("code")
    if not code or not state or state != request.session.get("oauth_state"):
        return Response({"detail": "Invalid state or code"}, status=drf_status.HTTP_400_BAD_REQUEST)

    try:
        tokens = graph_client.exchange_code_for_tokens(code, redirect_uri=settings.MS_REDIRECT_URI)
        access_token = tokens.get("access_token")
        refresh_token = tokens.get("refresh_token")
        if not access_token or not refresh_token:
            return Response({"detail": "Token exchange returned no tokens"}, status=drf_status.HTTP_502_BAD_GATEWAY)
        me = graph_client.graph_get("/me", access_token).json()
    except graph_client.TokenExchangeError as exc:
        return Response({"detail": "Token exchange failed", "error": str(exc)}, status=drf_status.HTTP_400_BAD_REQUEST)
    except requests.RequestException as exc:
        return Response({"detail": "Graph request failed", "error": str(exc)}, status=drf_status.HTTP_503_SERVICE_UNAVAILABLE)

    ms_user_id = me.get("id")
    email = me.get("mail") or me.get("userPrincipalName")
    display_name = me.get("displayName") or ""

    enc_refresh = encrypt_blob(refresh_token.encode("utf-8"))

    account, created = MailboxAccount.objects.get_or_create(
        ms_user_id=ms_user_id,
        defaults={
            "email": email,
            "display_name": display_name,
            "encrypted_refresh_token": enc_refresh,
        },
    )
    if not created:
        # Update stored account fields
        account.email = email
        account.display_name = display_name
        account.encrypted_refresh_token = enc_refresh
        account.save(update_fields=["email", "display_name", "encrypted_refresh_token", "updated_at"])

    data = {"status": "ok", "ms_user_id": ms_user_id, "email": email, "display_name": display_name}
    resp = OAuthCallbackResponseSerializer(data=data)
    resp.is_valid(raise_exception=True)
    return Response(resp.data)


@csrf_exempt
@api_view(["POST"])
def trigger_sync(request: HttpRequest) -> Response:
    from ..tasks import sync_mailbox_periodic

    acc = MailboxAccount.objects.order_by("id").first()
    if not acc:
        return Response({"detail": "No mailbox registered"}, status=drf_status.HTTP_400_BAD_REQUEST)

    # Queue Celery task to avoid blocking the request thread
    async_result = sync_mailbox_periodic.apply_async()
    return Response({"status": "queued", "task_id": async_result.id}, status=drf_status.HTTP_202_ACCEPTED)



@api_view(["GET"])
def status(request: HttpRequest) -> Response:
    acc = MailboxAccount.objects.order_by("id").first()
    if not acc:
        data = {"status": "no-account", "account": None, "messages": {"inbox": 0, "sent": 0}}
        s = StatusResponseSerializer(data=data)
        s.is_valid(raise_exception=True)
        return Response(s.data)
    inbox_count = EmailMessage.objects.filter(mailbox=acc, folder=EmailMessage.FOLDER_INBOX).count()
    sent_count = EmailMessage.objects.filter(mailbox=acc, folder=EmailMessage.FOLDER_SENT).count()
    acc_data = MailboxAccountSerializer(acc).data
    data = {"status": "ok", "account": acc_data, "messages": {"inbox": inbox_count, "sent": sent_count}}
    s = StatusResponseSerializer(data=data)
    s.is_valid(raise_exception=True)
    return Response(s.data)
