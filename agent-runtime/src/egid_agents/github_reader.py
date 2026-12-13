"""Read-only, EGID0-only GitHub source discovery with strict path and content boundaries."""
import base64
import os
import re
from urllib.parse import quote, urlparse

import httpx

from egid_agents.safety import sanitize_text

OWNER = "ktg2f7f8f5-boop"
REPOSITORY = "EGID0"
ALLOWED_REFS = {"main", "crewai/egid0-agent-bootstrap"}
MAX_FILES = 35
MAX_FILE_BYTES = 12000
MAX_TOTAL_CHARS = 60000
SKIP_PARTS = {
    ".git", ".github", "node_modules", "dist", "build", ".venv", "__pycache__",
    "coverage", "vendor", "data", "uploads", "exports", "storage", "fixtures",
    "media", "voice", "audio", "evidence", "backups", "logs",
}
SKIP_NAMES = {
    ".env", ".env.local", ".env.production", "secrets.json", "credentials.json",
    "service-account.json",
}
ALLOWED_SUFFIXES = {
    ".py", ".ts", ".tsx", ".js", ".jsx", ".toml", ".md", ".sql", ".html", ".css",
}
SECRET_PATTERNS = [
    re.compile(r"(?i)(api[_-]?key|secret|password|token)\s*[:=]\s*['\"][^'\"]{8,}"),
    re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    re.compile(r"(?i)service_role"),
    re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})\b"),
    re.compile(r"\b(?:sk-ant-|AIza|xai-)[A-Za-z0-9_-]{20,}\b"),
]


def _safe_path(path: str) -> bool:
    if not path or path.startswith("/") or "\\" in path:
        return False
    parts = path.split("/")
    if any(part in {"", ".", ".."} for part in parts):
        return False
    lower_parts = [part.lower() for part in parts]
    if any(part in SKIP_PARTS for part in lower_parts):
        return False
    if any(any(term in part for term in (
        "customer", "client-data", "private", "credential", "secret", "backup",
        "upload", "export", "payment", "invoice", "voice", "audio", "evidence",
    )) for part in lower_parts):
        return False
    name = lower_parts[-1]
    if name in SKIP_NAMES or name.startswith(".env"):
        return False
    if name.endswith((".lock", ".map", ".min.js", ".pem", ".key", ".crt", ".sqlite", ".db")):
        return False
    suffix = "." + name.rsplit(".", 1)[-1] if "." in name else ""
    return suffix in ALLOWED_SUFFIXES


def _is_expected_blob_url(url: str) -> bool:
    parsed = urlparse(url)
    return (
        parsed.scheme == "https"
        and parsed.hostname == "api.github.com"
        and parsed.path.startswith(f"/repos/{OWNER}/{REPOSITORY}/git/blobs/")
        and not parsed.username and not parsed.password
    )


async def discover_repository(ref: str = "main") -> dict:
    if ref not in ALLOWED_REFS:
        raise ValueError("Requested Git ref is not allowed.")
    token = os.getenv("EGID_GITHUB_READ_TOKEN", "")
    if not token:
        raise RuntimeError("Read-only GitHub token is not configured.")
    headers = {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
               "X-GitHub-Api-Version": "2022-11-28"}
    base = f"https://api.github.com/repos/{OWNER}/{REPOSITORY}"
    async with httpx.AsyncClient(timeout=20.0, follow_redirects=False) as client:
        try:
            tree_response = await client.get(
                f"{base}/git/trees/{quote(ref, safe='/')}",
                params={"recursive": "1"}, headers=headers
            )
            tree_response.raise_for_status()
            tree = tree_response.json()
        except (httpx.HTTPError, ValueError):
            raise RuntimeError("GitHub source discovery failed; no repository content was returned.") from None
        if tree.get("truncated"):
            raise RuntimeError("Git tree was truncated; refusing an incomplete repository review.")
        candidates = [item for item in tree.get("tree", [])
                      if item.get("type") == "blob" and _safe_path(item.get("path", ""))]
        selected = candidates[:MAX_FILES]
        skipped = max(0, len(candidates) - len(selected))
        skip_reasons = {"over_file_limit": skipped, "oversized": 0, "fetch_failed": 0,
                        "secret_detected": 0, "total_context_limit": 0, "invalid_blob_url": 0}
        chunks, included = [], []
        total = 0
        for item in selected:
            if item.get("size", MAX_FILE_BYTES + 1) > MAX_FILE_BYTES:
                skip_reasons["oversized"] += 1
                continue
            blob_url = item.get("url", "")
            if not _is_expected_blob_url(blob_url):
                skip_reasons["invalid_blob_url"] += 1
                continue
            try:
                response = await client.get(blob_url, headers=headers)
            except httpx.HTTPError:
                skip_reasons["fetch_failed"] += 1
                continue
            if response.status_code != 200:
                skip_reasons["fetch_failed"] += 1
                continue
            try:
                payload = response.json()
                raw = base64.b64decode(payload.get("content", ""), validate=False)
                content = raw.decode("utf-8")
            except (ValueError, UnicodeDecodeError, TypeError):
                skip_reasons["fetch_failed"] += 1
                continue
            if len(raw) > MAX_FILE_BYTES:
                skip_reasons["oversized"] += 1
                continue
            if any(pattern.search(content) for pattern in SECRET_PATTERNS):
                skip_reasons["secret_detected"] += 1
                continue
            remaining = MAX_TOTAL_CHARS - total
            block = f"\n--- FILE: {item['path']} ---\n{sanitize_text(content)}"
            if len(block) > remaining:
                skip_reasons["total_context_limit"] += 1
                continue
            total += len(block)
            chunks.append(block)
            included.append(item["path"])
        skipped_total = sum(skip_reasons.values())
        return {
            "repository": f"{OWNER}/{REPOSITORY}",
            "ref": ref,
            "files_included": included,
            "files_skipped": skipped_total,
            "files_skipped_reasons": skip_reasons,
            "context": "\n".join(chunks),
            "read_only": True,
            "complete_within_policy": skipped_total == 0,
        }
