"""Four-provider independent review crew for EGID0.

Each provider receives the same bounded, sanitized task independently. No tools are
registered, and no agent can write to GitHub, Supabase, Storage, or deployment systems.
"""
from __future__ import annotations

import os
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass

from crewai import Agent, Crew, LLM, Process, Task

PROVIDERS = {
    "gemini": {
        "model_env": "EGID_GEMINI_MODEL",
        "key_env": "GEMINI_API_KEY",
        "default_model": "gemini/gemini-2.5-pro",
        "role": "Repository and architecture analyst",
    },
    "claude": {
        "model_env": "EGID_CLAUDE_MODEL",
        "key_env": "ANTHROPIC_API_KEY",
        "default_model": "anthropic/claude-sonnet-4-5",
        "role": "Code quality and architecture reviewer",
    },
    "grok": {
        "model_env": "EGID_GROK_MODEL",
        "key_env": "XAI_API_KEY",
        "default_model": "xai/grok-4",
        "role": "Independent critical reviewer",
    },
    "deepseek": {
        "model_env": "EGID_DEEPSEEK_MODEL",
        "key_env": "DEEPSEEK_API_KEY",
        "default_model": "deepseek/deepseek-chat",
        "role": "Technical analysis and remediation reviewer",
    },
}

REVIEW_INSTRUCTIONS = """
You are one independent reviewer in the EGID0 engineering review process.
Analyze only the supplied request/context. Do not claim to have inspected GitHub files
unless their contents are explicitly included. Distinguish evidence, assumptions, and
unknowns. Identify defects, security implications, dependencies, proposed changes,
affected files (only when known), test cases, rollback considerations, and open questions.
Do not execute changes or recommend bypassing human approval. Do not infer that another
reviewer's agreement proves correctness. State disagreements and uncertainty explicitly.
EGID0 constraints: EGID1 must never be modified; Supabase RLS is authoritative; secrets
must never enter browser bundles or Git; client image/video/document uploads are out of
scope; voice evidence remains private; no automatic expert approval, booking confirmation,
financial action, or listing publication.
"""


@dataclass
class ProviderResult:
    provider: str
    model: str
    status: str
    report: str = ""
    error: str = ""


def provider_readiness() -> dict[str, dict[str, str | bool]]:
    """Expose configuration presence only; never return secret values."""
    result = {}
    for name, config in PROVIDERS.items():
        key_present = bool(os.getenv(config["key_env"]))
        model = os.getenv(config["model_env"], config["default_model"])
        result[name] = {
            "configured": key_present,
            "model": model,
            "key_env": config["key_env"],
        }
    return result


def _review_one(provider: str, request: str, repository_context: str) -> ProviderResult:
    config = PROVIDERS[provider]
    api_key = os.getenv(config["key_env"])
    model = os.getenv(config["model_env"], config["default_model"])
    if not api_key:
        return ProviderResult(provider, model, "not_configured", error="Provider key missing")
    try:
        reviewer = Agent(
            role=f"EGID0 {config['role']}",
            goal="Produce an evidence-based independent engineering review and remediation proposal.",
            backstory=(
                "You are a cautious senior reviewer. You do not have write permissions and "
                "must never invent repository inspection or test results."
            ),
            llm=LLM(model=model, api_key=api_key),
            allow_delegation=False,
            verbose=False,
        )
        task = Task(
            description=(
                REVIEW_INSTRUCTIONS
                + "\nUSER REQUEST:\n{request}\n\nSUPPLIED REPOSITORY CONTEXT:\n{repository_context}"
            ),
            expected_output=(
                "Structured review: findings with severity and evidence; recommendations; "
                "affected paths if known; tests; risks; assumptions; dissent and open questions."
            ),
            agent=reviewer,
        )
        output = Crew(
            agents=[reviewer], tasks=[task], process=Process.sequential, verbose=False
        ).kickoff(inputs={"request": request, "repository_context": repository_context})
        return ProviderResult(provider, model, "completed", report=getattr(output, "raw", str(output)))
    except Exception as exc:  # Provider-specific failures must not erase other reviews.
        return ProviderResult(provider, model, "failed", error=type(exc).__name__)


def run_four_model_review(request: str, repository_context: str = "") -> dict:
    """Run all configured providers independently and preserve every dissenting result."""
    results: dict[str, ProviderResult] = {}
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = {
            pool.submit(_review_one, provider, request, repository_context): provider
            for provider in PROVIDERS
        }
        for future in as_completed(futures):
            provider = futures[future]
            try:
                results[provider] = future.result()
            except Exception as exc:
                config = PROVIDERS[provider]
                results[provider] = ProviderResult(
                    provider,
                    os.getenv(config["model_env"], config["default_model"]),
                    "failed",
                    error=type(exc).__name__,
                )

    ordered = [results[name] for name in PROVIDERS]
    completed = sum(item.status == "completed" for item in ordered)
    status = "awaiting_admin_review" if completed == 4 else (
        "partial_review" if completed else "review_unavailable"
    )
    return {
        "status": status,
        "review_policy": "independent_reviews_no_automatic_vote_or_consensus",
        "providers": [
            {
                "provider": item.provider,
                "model": item.model,
                "status": item.status,
                "report": item.report,
                "error": item.error,
            }
            for item in ordered
        ],
        "human_review_required": True,
        "execution_authorized": False,
    }
