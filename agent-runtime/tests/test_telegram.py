import json

import httpx
import pytest
from fastapi import FastAPI

from egid_agents import telegram


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setenv("EGID_AGENT_AUDIT_DB", str(tmp_path / "audit.sqlite3"))
    monkeypatch.setenv("EGID_TELEGRAM_BOT_TOKEN", "test-token")
    monkeypatch.setenv("EGID_TELEGRAM_WEBHOOK_SECRET", "test-webhook-secret")
    monkeypatch.setenv("EGID_TELEGRAM_PAIRING_CODE", "one-time-test-code")
    test_app = FastAPI()
    test_app.include_router(telegram.router)
    return test_app


@pytest.mark.asyncio
async def test_rejects_invalid_webhook_secret(app):
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/v1/channels/telegram/webhook",
            headers={"X-Telegram-Bot-Api-Secret-Token": "wrong"},
            json={},
        )
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_ignores_group_messages(app):
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/v1/channels/telegram/webhook",
            headers={"X-Telegram-Bot-Api-Secret-Token": "test-webhook-secret"},
            json={"message": {"chat": {"id": -100, "type": "group"}, "from": {"id": 5}, "text": "/pair one-time-test-code"}},
        )
    assert response.status_code == 200
    assert not telegram._paired_admin(5)


@pytest.mark.asyncio
async def test_pairs_only_first_admin_and_status_is_read_only(app, monkeypatch):
    sent = []

    async def fake_send(chat_id, text):
        sent.append((chat_id, text))

    monkeypatch.setattr(telegram, "_send_message", fake_send)
    transport = httpx.ASGITransport(app=app)
    headers = {"X-Telegram-Bot-Api-Secret-Token": "test-webhook-secret"}
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        pair = await client.post(
            "/v1/channels/telegram/webhook",
            headers=headers,
            json={"message": {"chat": {"id": 10, "type": "private"}, "from": {"id": 101}, "text": "/pair one-time-test-code"}},
        )
        status = await client.post(
            "/v1/channels/telegram/webhook",
            headers=headers,
            json={"message": {"chat": {"id": 10, "type": "private"}, "from": {"id": 101}, "text": "/status"}},
        )
        second = await client.post(
            "/v1/channels/telegram/webhook",
            headers=headers,
            json={"message": {"chat": {"id": 20, "type": "private"}, "from": {"id": 202}, "text": "/pair one-time-test-code"}},
        )

    assert pair.status_code == status.status_code == second.status_code == 200
    assert telegram._paired_admin(101)
    assert not telegram._paired_admin(202)
    assert any("لم يُفعّل بعد" in message for _, message in sent)
    assert len(sent) == 3
    assert any("تم إغلاق الاقتران" in message for _, message in sent)


@pytest.mark.asyncio
async def test_rejects_oversized_update(app):
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/v1/channels/telegram/webhook",
            headers={"X-Telegram-Bot-Api-Secret-Token": "test-webhook-secret"},
            content=json.dumps({"padding": "x" * 70000}),
        )
    assert response.status_code == 413
