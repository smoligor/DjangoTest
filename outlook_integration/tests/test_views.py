from __future__ import annotations

from unittest import mock

from django.test import TestCase, Client, override_settings
from django.urls import reverse

from outlook_integration.models import MailboxAccount


class ApiViewsTests(TestCase):
    def setUp(self):
        self.client = Client()

    @override_settings(API_KEY="secret-key")
    def test_api_key_middleware_blocks_without_header(self):
        resp = self.client.get("/api/status")
        self.assertEqual(resp.status_code, 401)
        resp = self.client.get("/api/status", HTTP_X_API_KEY="secret-key")
        self.assertEqual(resp.status_code, 200)

    def test_oauth_login_redirects(self):
        resp = self.client.get("/api/oauth/login")
        self.assertEqual(resp.status_code, 302)
        self.assertIn("login.microsoftonline.com", resp["Location"]) 

    @override_settings(FERNET_KEY=b"MDEyMzQ1Njc4OWFiY2RlZjAxMjM0NTY3ODlhYmNkZWY=")
    @mock.patch("outlook_integration.api.views.graph_client.graph_get")
    @mock.patch("outlook_integration.api.views.graph_client.exchange_code_for_tokens")
    def test_oauth_callback_creates_account(self, m_exchange, m_get):
        # Prepare session state
        session = self.client.session
        session["oauth_state"] = "st"
        session.save()

        m_exchange.return_value = {"access_token": "at", "refresh_token": "rt"}

        class DummyResp:
            def json(self):
                return {"id": "uid1", "mail": "user@example.com", "displayName": "User"}

        m_get.return_value = DummyResp()

        resp = self.client.get("/api/oauth/callback", {"state": "st", "code": "abc"})
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(MailboxAccount.objects.filter(ms_user_id="uid1").exists())

    @override_settings(API_KEY="secret-key")
    @mock.patch("outlook_integration.tasks.sync_mailbox_periodic.apply_async")
    def test_trigger_sync_queues_task(self, m_apply_async):
        # Need existing account
        MailboxAccount.objects.create(
            ms_user_id="u1",
            email="user@example.com",
            display_name="User",
            encrypted_refresh_token=b"x",
        )
        m_apply_async.return_value = mock.Mock(id="job-1")
        resp = self.client.post("/api/sync", HTTP_X_API_KEY="secret-key")
        self.assertEqual(resp.status_code, 202)
        self.assertIn("queued", resp.content.decode())
