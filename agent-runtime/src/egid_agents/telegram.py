"""Minimal Telegram transport adapter for the EGID0 executive runtime.

This adapter authenticates Telegram webhooks, pairs exactly one admin account
with a one-time server-side code, and deliberately does not execute agent tasks.
"""
import hmac
import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone

import httpx
from fastapi import APIRouter, HTTPException, Request

router = APIRouter()


@contextmanager
def _db():
    path = os.getenv("EGID_AGENT_AUDIT_DB", "/data/egid0-agent-audit.sqlite3")
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    conn = sqlite3.connect(path, timeout=10)
    try:
        conn.execute("PRAGMA busy_timeout = 10000")
        conn.execute("PRAGMA journal_mode = WAL")
        conn.execute(
            """CREATE TABLE IF NOT EXISTS telegram_admins (
                user_id INTEGER PRIMARY KEY,
                paired_at TEXT NOT NULL
            )"""
        )
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _paired_admin(user_id: int) -> bool:
    with _db() as db:
        row = db.execute(
            "SELECT 1 FROM telegram_admins WHERE user_id = ?", (user_id,)
        ).fetchone()
    return row is not None


def _pair_first_admin(user_id: int) -> bool:
    with _db() as db:
        db.execute("BEGIN IMMEDIATE")
        exists = db.execute("SELECT 1 FROM telegram_admins LIMIT 1").fetchone()
        if exists:
            return False
        db.execute(
            "INSERT INTO telegram_admins(user_id, paired_at) VALUES(?, ?)",
            (user_id, datetime.now(timezone.utc).isoformat()),
        )
    return True


async def _send_message(chat_id: int, text: str) -> None:
    token = os.getenv("EGID_TELEGRAM_BOT_TOKEN", "")
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.post(
                url, json={"chat_id": chat_id, "text": text}
            )
            response.raise_for_status()
            payload = response.json()
            if not payload.get("ok"):
                raise ValueError("Telegram rejected the message.")
    except Exception:
        # Do not expose the Bot Token or provider response in logs/API errors.
        raise HTTPException(502, "Telegram message delivery failed.") from None


@router.post("/v1/channels/telegram/webhook")
async def telegram_webhook(request: Request):
    bot_token = os.getenv("EGID_TELEGRAM_BOT_TOKEN", "")
    webhook_secret = os.getenv("EGID_TELEGRAM_WEBHOOK_SECRET", "")
    pairing_code = os.getenv("EGID_TELEGRAM_PAIRING_CODE", "")
    if not bot_token or not webhook_secret:
        raise HTTPException(503, "Telegram channel is not configured.")

    supplied_secret = request.headers.get("X-Telegram-Bot-Api-Secret-Token", "")
    if not hmac.compare_digest(supplied_secret, webhook_secret):
        raise HTTPException(403, "Invalid webhook authentication.")

    body = await request.body()
    if len(body) > 65536:
        raise HTTPException(413, "Telegram update is too large.")
    try:
        update = json.loads(body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        raise HTTPException(400, "Invalid Telegram update.") from None

    message = update.get("message") or update.get("edited_message") or {}
    chat = message.get("chat") or {}
    sender = message.get("from") or {}
    if chat.get("type") != "private" or not isinstance(sender.get("id"), int):
        return {"ok": True}

    user_id = sender["id"]
    chat_id = chat.get("id")
    if not isinstance(chat_id, int):
        return {"ok": True}
    text = (message.get("text") or "").strip()

    if not _paired_admin(user_id):
        if not pairing_code:
            raise HTTPException(503, "Telegram admin pairing is not configured.")
        if text.startswith("/pair "):
            supplied_code = text.partition(" ")[2].strip()
            if hmac.compare_digest(supplied_code, pairing_code):
                if _pair_first_admin(user_id):
                    await _send_message(
                        chat_id,
                        "تم ربط حساب المشرف بقناة EGID0 بنجاح. "
                        "القناة متصلة تقنياً، لكن تنفيذ مهام الوكيل لم يُفعّل بعد.",
                    )
                else:
                    await _send_message(
                        chat_id,
                        "تم إغلاق الاقتران؛ يوجد حساب مشرف مرتبط بالفعل.",
                    )
        return {"ok": True}

    if text in {"/start", "/help"}:
        reply = (
            "قناة EGID0 متصلة بحساب المشرف.\n"
            "الأوامر المتاحة حالياً: /status و /help.\n"
            "تنفيذ المهام والردود الذكية لم يُفعّلا بعد."
        )
    elif text == "/status":
        reply = (
            "حالة Telegram: متصل ومقيد بحساب المشرف. "
            "حالة العقل التنفيذي: غير مفعّل. لا توجد أوامر تُنفّذ حالياً."
        )
    else:
        reply = (
            "وصلت رسالتك إلى قناة EGID0. "
            "العقل التنفيذي لم يُفعّل بعد، لذلك لم يتم تنفيذ أي إجراء."
        )
    await _send_message(chat_id, reply)
    return {"ok": True}
