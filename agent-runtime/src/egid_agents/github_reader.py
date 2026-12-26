"""Read-only, EGID0-only GitHub source discovery with conservative file filtering."""
import os
import re
from urllib.parse import quote

import httpx

OWNER = "ktg2f7f8f5-boop"
REPOSITORY = "EGID0"
ALLOWED_REFS = {"EGID-UNIFIED-FRAPPE-CORE", "chore/frappe-only-repository-cleanup"}
MAX_FILES = 35
MAX_FILE_BYTES = 12000
MAX_TOTAL_CHARS = 30000
SKIP_PARTS = {".git", "node_modules", "dist", "build", ".venv",
              "__pycache__", "coverage", "vendor"}
SKIP_NAMES = {".env", ".env.local", ".env.production", "secrets.json",
              "credentials.json", "service-account.json"}
ALLOWED_SUFFIXES = {".py", ".js", ".mjs", ".json", ".yaml", ".yml", ".toml",
                    ".md", ".html", ".css", ".txt", ".in"}
SECRET_PATTERNS = [
    re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b"),
    re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b"),
    re.compile(r"\bAIza[0-9A-Za-z_-]{30,}\b"),
    re.compile(r"\beyJ[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b"),
    re.compile(r"(?i)\b(?:api[_-]?key|client[_-]?secret|access[_-]?token|auth[_-]?token|private[_-]?key)\b\s*[:=]\s*['\\\"]?([A-Za-z0-9_./+=:-]{24,})"),
]


def _safe_path(path: str) -> bool:
    parts = path.split("/")
    lower = path.lower()
    if any(part.lower() in SKIP_PARTS for part in parts):
        return False
    if parts[-1].lower() in SKIP_NAMES or parts[-1].startswith(".env"):
        return False
    if parts[-1].lower().endswith((".lock", ".map", ".min.js", ".pem", ".key", ".crt")):
        return False
    # Permit only GitHub Actions workflow definitions, not arbitrary .github files.
    if parts[0].lower() == ".github":
        return (len(parts) == 3 and parts[1].lower() == "workflows"
                and parts[-1].lower().endswith((".yml", ".yaml")))
    suffix = "." + parts[-1].rsplit(".", 1)[-1].lower() if "." in parts[-1] else ""
    return suffix in ALLOWED_SUFFIXES


def _contains_secret(content: str) -> bool:
    """Return true only for recognizable credential/token material."""
    return any(pattern.search(content) for pattern in SECRET_PATTERNS)


def _file_priority(path: str) -> tuple[int, str]:
    """Prioritize workflows, runtime/security code, tests, then supporting files."""
    lower = path.lower()
    name = lower.rsplit("/", 1)[-1]
    if lower.startswith(".github/workflows/"):
        priority = 0
    elif name in {"api.py", "flow.py", "github_reader.py", "crew.py", "audit.py"}:
        priority = 1
    elif "/tests/" in f"/{lower}/" or name.startswith("test_"):
        priority = 2
    elif name in {"pyproject.toml", "requirements.txt", "dockerfile"}:
        priority = 3
    elif lower.endswith((".py", ".js", ".mjs", ".html", ".css", ".json")):
        priority = 4
    else:
        priority = 5
    return priority, lower


async def discover_repository(ref: str = "EGID-UNIFIED-FRAPPE-CORE") -> dict:
    if ref not in ALLOWED_REFS:
        raise ValueError("Requested Git ref is not allowed.")
    token = os.getenv("EGID_GITHUB_READ_TOKEN", "")
    if not token:
        raise RuntimeError("Read-only GitHub token is not configured.")
    headers = {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
               "X-GitHub-Api-Version": "2022-11-28"}
    base = f"https://api.github.com/repos/{OWNER}/{REPOSITORY}"
    async with httpx.AsyncClient(timeout=20.0, follow_redirects=False) as client:
        tree_response = await client.get(
            f"{base}/git/trees/{quote(ref, safe='/')}",
            params={"recursive": "1"}, headers=headers
        )
        tree_response.raise_for_status()
        tree = tree_response.json()
        if tree.get("truncated"):
            raise RuntimeError("Git tree was truncated; refusing an incomplete repository review.")
        selected = [item for item in tree.get("tree", [])
                    if item.get("type") == "blob" and _safe_path(item.get("path", ""))]
        selected.sort(key=lambda item: _file_priority(item.get("path", "")))
        selected = selected[:MAX_FILES]
        chunks, included, skipped = [], [], 0
        total = 0
        for item in selected:
            if item.get("size", MAX_FILE_BYTES + 1) > MAX_FILE_BYTES:
                skipped += 1
                continue
            response = await client.get(item["url"], headers=headers)
            if response.status_code != 200:
                skipped += 1
                continue
            payload = response.json()
            import base64
            try:
                raw = base64.b64decode(payload.get("content", ""), validate=False)
                content = raw.decode("utf-8")
            except (ValueError, UnicodeDecodeError):
                skipped += 1
                continue
            if _contains_secret(content):
                skipped += 1
                continue
            remaining = MAX_TOTAL_CHARS - total
            if remaining <= 0:
                skipped += 1
                continue
            content = content[:remaining]
            total += len(content)
            chunks.append(f"\n--- FILE: {item['path']} ---\n{content}")
            included.append(item["path"])
        return {
            "repository": f"{OWNER}/{REPOSITORY}",
            "ref": ref,
            "files_included": included,
            "files_skipped": skipped,
            "context": "\n".join(chunks),
            "read_only": True,
        }
