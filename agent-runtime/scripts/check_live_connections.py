#!/usr/bin/env python3
"""Live, low-payload connectivity checks for EGID0 providers and GitHub.

Run only in the private runtime environment after configuring server-side secrets.
The script sends a minimal "Reply with OK" prompt and never prints keys or response bodies.
"""
import os
import sys
from urllib.parse import quote

import httpx
from dotenv import load_dotenv

load_dotenv()

TIMEOUT = httpx.Timeout(20.0, connect=8.0)
PROMPT = "Connectivity check. Reply with OK."


def _post_json(name, url, headers, payload):
    try:
        response = httpx.post(url, headers=headers, json=payload, timeout=TIMEOUT)
        if response.is_success:
            print(f"{name}: PASS (HTTP {response.status_code})")
            return True
        print(f"{name}: FAIL (HTTP {response.status_code})")
    except httpx.HTTPError as exc:
        print(f"{name}: FAIL ({type(exc).__name__})")
    return False


def check_gemini():
    key = os.getenv("GEMINI_API_KEY", "")
    if not key:
        print("Gemini: NOT_CONFIGURED")
        return False
    model = os.getenv("EGID_GEMINI_MODEL", "gemini/gemini-3.8-flash").removeprefix("gemini/")
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{quote(model, safe='')}:generateContent"
    return _post_json(
        "Gemini", url, {"x-goog-api-key": key},
        {"contents": [{"parts": [{"text": PROMPT}]}], "generationConfig": {"maxOutputTokens": 8}},
    )


def check_anthropic():
    key = os.getenv("ANTHROPIC_API_KEY", "")
    if not key:
        print("Anthropic: NOT_CONFIGURED")
        return False
    model = os.getenv("EGID_CLAUDE_MODEL", "anthropic/claude-sonnet-4-5").removeprefix("anthropic/")
    return _post_json(
        "Anthropic", "https://api.anthropic.com/v1/messages",
        {"x-api-key": key, "anthropic-version": "2023-06-01"},
        {"model": model, "max_tokens": 8, "messages": [{"role": "user", "content": PROMPT}]},
    )


def check_xai():
    key = os.getenv("XAI_API_KEY", "")
    if not key:
        print("xAI: NOT_CONFIGURED")
        return False
    model = os.getenv("EGID_GROK_MODEL", "openai/grok-4.7").removeprefix("openai/")
    return _post_json(
        "xAI", "https://api.x.ai/v1/chat/completions",
        {"Authorization": f"Bearer {key}"},
        {"model": model, "messages": [{"role": "user", "content": PROMPT}], "max_tokens": 8},
    )


def check_deepseek():
    key = os.getenv("DEEPSEEK_API_KEY", "")
    if not key:
        print("DeepSeek: NOT_CONFIGURED")
        return False
    model = os.getenv("EGID_DEEPSEEK_MODEL", "deepseek/deepseek-chat").removeprefix("deepseek/")
    return _post_json(
        "DeepSeek", "https://api.deepseek.com/chat/completions",
        {"Authorization": f"Bearer {key}"},
        {"model": model, "messages": [{"role": "user", "content": PROMPT}], "max_tokens": 8},
    )


def check_github():
    token = os.getenv("EGID_GITHUB_READ_TOKEN", "")
    if not token:
        print("GitHub EGID0: NOT_CONFIGURED")
        return False
    url = "https://api.github.com/repos/ktg2f7f8f5-boop/EGID0/git/trees/main"
    try:
        response = httpx.get(
            url, params={"recursive": "1"},
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
            },
            timeout=TIMEOUT,
        )
        if response.is_success and isinstance(response.json().get("tree"), list):
            print(f"GitHub EGID0: PASS (HTTP {response.status_code}; read-only tree)")
            return True
        print(f"GitHub EGID0: FAIL (HTTP {response.status_code})")
    except (httpx.HTTPError, ValueError) as exc:
        print(f"GitHub EGID0: FAIL ({type(exc).__name__})")
    return False


def main():
    checks = [check_gemini(), check_anthropic(), check_xai(), check_deepseek(), check_github()]
    passed = sum(checks)
    print(f"\nConnectivity result: {passed}/{len(checks)} checks passed.")
    print("This verifies credentials and endpoint reachability only; it is not a production security sign-off.")
    return 0 if all(checks) else 1


if __name__ == "__main__":
    sys.exit(main())
