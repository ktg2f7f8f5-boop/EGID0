"""Keeps AI crawlers, automated agents and request floods away from the site and its data.

A program can hide its name, so the name list only turns away the ones that identify themselves.
The request limits, the closed API keys and the server permissions stand behind it.
Site settings (site_config.json):
  egid_allow_ai_crawlers  1 lets AI crawlers read the public pages after launch, never the API
  egid_api_users          accounts that may connect programs with an API key or token (none by default)
  egid_requests_per_minute  limit for one signed-in account; visitors of one address get half
"""
import base64
import hashlib
import re

import frappe
from frappe import _
from frappe.utils import cint
from frappe.website.page_renderers.base_renderer import BaseRenderer
from werkzeug.wrappers import Response

from egid_core.api.v1 import live_sessions
from egid_core.logs import security_log

AI_AGENTS = (
    "GPTBot", "ChatGPT-User", "OAI-SearchBot", "ClaudeBot", "Claude-User", "Claude-SearchBot", "Claude-Web", "anthropic-ai",
    "CCBot", "PerplexityBot", "Perplexity-User", "Bytespider", "Amazonbot", "meta-externalagent", "meta-externalfetcher",
    "FacebookBot", "cohere-ai", "Diffbot", "MistralAI-User", "DuckAssistBot", "YouBot", "PetalBot", "Timpibot", "ImagesiftBot",
    "omgili", "AI2Bot", "Scrapy", "FirecrawlAgent",
)
# These two only tell the crawler what it may do with a page; no request carries the name.
ROBOTS_ONLY = ("Google-Extended", "Applebot-Extended")
AI_PATTERN = re.compile("|".join(map(re.escape, AI_AGENTS)), re.IGNORECASE)
REQUESTS_PER_MINUTE = 600


def _log(reason, detail=""):
    # The log is for staff on the server. The detail is a program or account name, never what it sent.
    security_log("egid_shield").warning(
        f"{reason} | {getattr(frappe.local, 'request_ip', None)} | {str(detail)[:120]!r}")


def _count(key):
    """Add one to a counter that restarts every minute."""
    cache = frappe.cache
    return cint(cache.eval(
        "local n = redis.call('INCR', KEYS[1]) if redis.call('TTL', KEYS[1]) < 0 then redis.call('EXPIRE', KEYS[1], 60) end return n",
        1, cache.make_key("egid:shield:" + key)))


def guard_request():
    """Runs before every request."""
    request = getattr(frappe.local, "request", None)
    if not request:
        return
    path = request.path
    agent = request.headers.get("User-Agent") or ""
    if path != "/robots.txt" and AI_PATTERN.search(agent):
        reading_page = request.method in ("GET", "HEAD") and not path.startswith(("/api", "/app", "/desk", "/login", "/private"))
        if not (reading_page and cint(frappe.conf.get("egid_allow_ai_crawlers"))):
            _log("ai_agent_refused", agent)
            frappe.throw(_("Automated AI programs may not use this site."), frappe.PermissionError)
    if path == live_sessions.PATH and live_sessions.from_live_server():
        return  # the live-updates server on this machine, not a visitor
    if path.startswith("/api") or path == "/login":
        limit = cint(frappe.conf.get("egid_requests_per_minute")) or REQUESTS_PER_MINUTE
        user = getattr(getattr(frappe.local, "session", None), "user", None) or "Guest"
        if user == "Guest":
            limit = max(limit // 2, 1)
            key = "ip:" + hashlib.sha256(str(getattr(frappe.local, "request_ip", "")).encode()).hexdigest()
        else:
            key = "user:" + hashlib.sha256(user.encode()).hexdigest()
        count = _count(key)
        if count > limit:
            if count == limit + 1:
                _log("too_many_requests", user)
            headers = getattr(frappe.local, "response_headers", None)
            if headers is not None:
                headers["Retry-After"] = str(max(frappe.cache.ttl(frappe.cache.make_key("egid:shield:" + key)), 1))
            frappe.throw(_("Too many requests. Wait a minute, then try again."), frappe.TooManyRequestsError)


def guard_api_keys():
    """Runs after Frappe accepts an API key or token. A program may act for an account only when the server allows that account."""
    if len((frappe.get_request_header("Authorization") or "").split(" ")) != 2:
        return
    user = frappe.session.user
    if user in ("", "Guest") or user in (frappe.conf.get("egid_api_users") or []):
        return
    frappe.set_user("Guest")
    raise frappe.AuthenticationError(_("API keys are closed on this site."))


def record_key_use(response=None, request=None):
    """after_request: who used an API key or token and with what result. Only the public half of a key is looked up, and none of it is written."""
    parts = (frappe.get_request_header("Authorization") or "").split(" ")
    if len(parts) != 2:
        return
    user = frappe.session.user if getattr(frappe.local, "session", None) else None
    accepted = user not in (None, "", "Guest")
    if not accepted:
        user = _owner_of_key(*parts)
    _log("api_key_accepted" if accepted else "api_key_refused", f"{user or 'unknown'} {request.method} {request.path} {response.status_code}")


def _owner_of_key(kind, value):
    if kind.lower() not in ("token", "basic"):
        return None
    try:
        key = (base64.b64decode(value).decode() if kind.lower() == "basic" else value).split(":")[0]
        return key and frappe.db.get_value("User", {"api_key": key})
    except Exception:
        return None  # the answer is ready; a header that cannot be read names nobody


def robots_text():
    from egid_core.seo import indexing_enabled

    if not indexing_enabled():
        return "User-agent: *\nDisallow: /\n"
    closed = ["/api/", "/app/", "/desk/", "/login", "/private/"]
    rules = "User-agent: *\n" + "".join(f"Disallow: {path}\n" for path in closed)
    if not cint(frappe.conf.get("egid_allow_ai_crawlers")):
        rules += "\n" + "".join(f"User-agent: {name}\n" for name in (*AI_AGENTS, *ROBOTS_ONLY)) + "Disallow: /\n"
    return rules + f"\nSitemap: {frappe.utils.get_url('/sitemap.xml')}\n"


class RobotsRenderer(BaseRenderer):
    def can_render(self):
        return self.path.strip("/") == "robots.txt"

    def render(self):
        return Response(robots_text(), status=200, mimetype="text/plain")
