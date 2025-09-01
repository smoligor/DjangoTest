from __future__ import annotations

from typing import Dict, Iterable, List, Optional

import msal
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from django.conf import settings


GRAPH_BASE = "https://graph.microsoft.com/v1.0"

RESERVED_SCOPES = {"openid", "profile", "offline_access"}

class TokenExchangeError(RuntimeError):
    pass

class TokenRefreshError(RuntimeError):
    pass

def _effective_scopes(scopes):
    # MSAL >=1.31 forbids passing reserved scopes explicitly
    return [s for s in (scopes or []) if s not in RESERVED_SCOPES]


def _msal_app() -> msal.ConfidentialClientApplication:
    return msal.ConfidentialClientApplication(
        client_id=settings.MS_CLIENT_ID,
        client_credential=settings.MS_CLIENT_SECRET,
        authority=f"https://login.microsoftonline.com/{settings.MS_TENANT}",
    )


# Shared requests.Session with retry/backoff, including 429 Retry-After
_session = requests.Session()
_retry = Retry(
    total=3,
    status_forcelist=(429, 500, 502, 503, 504),
    allowed_methods=("GET",),
    backoff_factor=1,
    respect_retry_after_header=True,
)
_adapter = HTTPAdapter(max_retries=_retry)
_session.mount("https://", _adapter)
_session.mount("http://", _adapter)


def build_authorize_url(state: str, redirect_uri: Optional[str] = None) -> str:
    redirect = redirect_uri or settings.MS_REDIRECT_URI
    app = _msal_app()
    return app.get_authorization_request_url(
        scopes=_effective_scopes(settings.MS_SCOPES),
        state=state,
        redirect_uri=redirect,
    )


def exchange_code_for_tokens(code: str, redirect_uri: Optional[str] = None) -> Dict[str, str]:
    redirect = redirect_uri or settings.MS_REDIRECT_URI
    app = _msal_app()
    result = app.acquire_token_by_authorization_code(
        code,
        scopes=_effective_scopes(settings.MS_SCOPES),
        redirect_uri=redirect,
    )
    if "access_token" not in result:
        raise TokenExchangeError(f"Token exchange failed: {result}")
    return result


def access_token_from_refresh(refresh_token: str) -> str:
    app = _msal_app()
    result = app.acquire_token_by_refresh_token(refresh_token, scopes=_effective_scopes(settings.MS_SCOPES))
    if "access_token" not in result:
        raise TokenRefreshError(f"Refresh failed: {result}")
    return result["access_token"]


def _build_url(path_or_url: str) -> str:
    return path_or_url if path_or_url.startswith("http") else f"{GRAPH_BASE}{path_or_url}"


def graph_get(path_or_url: str, token: str, params: Optional[Dict[str, str]] = None) -> requests.Response:
    url = _build_url(path_or_url)
    headers = {"Authorization": f"Bearer {token}"}
    resp = _session.get(url, headers=headers, params=params, timeout=30)
    resp.raise_for_status()
    return resp


def list_messages(folder: str, token: str, since_iso: Optional[str], top: int = 25) -> Iterable[Dict]:
    path = f"/me/mailFolders/{folder}/messages"
    params: Dict[str, str] = {
        "$top": str(top),
        "$orderby": "sentDateTime desc" if folder.lower() == "sentitems" else "receivedDateTime desc",
        "$select": ",".join(
            [
                "id",
                "subject",
                "receivedDateTime",
                "sentDateTime",
                "from",
                "toRecipients",
                "ccRecipients",
                "bccRecipients",
                "hasAttachments",
                "internetMessageId",
                "conversationId",
                "isRead",
                "body",
                "bodyPreview",
            ]
        ),
    }
    if since_iso:
        # Use receivedDateTime for Inbox, sentDateTime for Sent
        if folder.lower() == "sentitems":
            params["$filter"] = f"sentDateTime ge {since_iso}"
        else:
            params["$filter"] = f"receivedDateTime ge {since_iso}"

    next_url: Optional[str] = None
    while True:
        resp = graph_get(next_url or path, token, params if not next_url else None)
        data = resp.json()
        for item in data.get("value", []):
            yield item
        next_url = data.get("@odata.nextLink")
        if not next_url:
            break


def list_attachments(message_id: str, token: str) -> List[Dict]:
    path = f"/me/messages/{message_id}/attachments"
    resp = graph_get(path, token)
    return resp.json().get("value", [])


def download_attachment_content(message_id: str, attachment_id: str, token: str) -> bytes:
    url = f"{GRAPH_BASE}/me/messages/{message_id}/attachments/{attachment_id}/$value"
    resp = graph_get(url, token)
    return resp.content

