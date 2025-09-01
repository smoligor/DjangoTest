# Outlook Integration (MVP)

Outlook (Microsoft Graph) email ingestion with OAuth and a small HTTP API.

Quick start
- Copy `.env.example` to `.env` and set:
  - `MS_CLIENT_ID`, `MS_CLIENT_SECRET` (Azure App Registration)
  - `FERNET_KEY` (generate with `from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())`)
  - Ensure `MS_SCOPES=openid,profile,offline_access,User.Read,Mail.Read`
- Azure portal: App Registration → Platform `Web` → Redirect URI `http://localhost:8000/api/oauth/callback` → Accounts: Personal (or switch `MS_TENANT`).
- Run: `docker compose up --build`

Flow
- Login: open `http://localhost:8000/api/oauth/login` and complete Microsoft consent.
- Trigger sync: `POST http://localhost:8000/api/sync` with header `X-Api-Key: my_new_key_1` → returns `202` + task id.
- Status: `GET http://localhost:8000/api/status` with header `X-Api-Key: my_new_key_1` → shows inbox/sent counters and last sync.

Notes
- Celery (worker+beat) must be running; beat interval is `POLL_INTERVAL_SECONDS` (default 10s).
- Retention: messages older than `EMAIL_RETENTION_DAYS` are removed daily (default 365).
- Attachments ≤ `ATTACHMENT_MAX_BYTES` are stored as BLOB; download endpoint is out of scope in this MVP.
