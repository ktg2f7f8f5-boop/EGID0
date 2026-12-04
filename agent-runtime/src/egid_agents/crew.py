"""Independent four-provider advisory review. No write-capable tools are registered."""
import os
from concurrent.futures import ThreadPoolExecutor, as_completed

from crewai import Agent, Crew, LLM, Process, Task

PROVIDERS = {
    "gemini": ("EGID_GEMINI_MODEL", "GEMINI_API_KEY", "gemini/gemini-2.5-pro"),
    "claude": ("EGID_CLAUDE_MODEL", "ANTHROPIC_API_KEY", "anthropic/claude-sonnet-4-5"),
    "grok": ("EGID_GROK_MODEL", "XAI_API_KEY", "openai/grok-4.7"),
    "deepseek": ("EGID_DEEPSEEK_MODEL", "DEEPSEEK_API_KEY", "deepseek/deepseek-chat"),
}

PROVIDER_ENDPOINTS = {
    "grok": "https://api.x.ai/v1",
    "deepseek": "https://api.deepseek.com",
}
PROVIDER_TIMEOUT_SECONDS = 60

POLICY = """You are an independent EGID0 reviewer. Analyze only supplied context; never claim
to inspect files or run tests unless evidence is supplied. Separate evidence, assumptions,
unknowns, risks, proposed changes, affected paths, tests, rollback, and open questions.
Preserve disagreement. No voting or automatic consensus. EGID1 is forbidden scope.
Supabase RLS is authoritative. Never expose secrets or personal/customer data. No direct
writes, deployments, financial actions, approvals, booking confirmations, or publishing."""


def provider_readiness():
    return {
        name: {"configured": bool(os.getenv(key_env)), "model": os.getenv(model_env, default)}
        for name, (model_env, key_env, default) in PROVIDERS.items()
    }


def _review(provider, request, repository_context):
    model_env, key_env, default = PROVIDERS[provider]
    model, key = os.getenv(model_env, default), os.getenv(key_env)
    if not key:
        return {"provider": provider, "model": model, "status": "not_configured",
                "report": "", "error": "Provider key missing"}
    try:
        llm_options = {
            "api_key": key,
            "timeout": PROVIDER_TIMEOUT_SECONDS,
            "max_retries": 1,
        }
        endpoint = PROVIDER_ENDPOINTS.get(provider)
        if endpoint:
            llm_options["base_url"] = endpoint
        agent = Agent(
            role=f"EGID0 {provider.title()} Independent Reviewer",
            goal="Produce an evidence-based, critical engineering review.",
            backstory="Senior reviewer with no tools and no write permissions.",
            llm=LLM(model=model, **llm_options),
            allow_delegation=False, verbose=False,
        )
        task = Task(
            description=POLICY + "\\nREQUEST:\\n{request}\\nCONTEXT:\\n{repository_context}",
            expected_output="Findings, evidence, severity, recommendations, tests, risks, unknowns and dissent.",
            agent=agent,
        )
        result = Crew(agents=[agent], tasks=[task], process=Process.sequential,
                      verbose=False).kickoff(inputs={
                          "request": request, "repository_context": repository_context
                      })
        return {"provider": provider, "model": model, "status": "completed",
                "report": getattr(result, "raw", str(result)), "error": ""}
    except Exception as exc:
        return {"provider": provider, "model": model, "status": "failed",
                "report": "", "error": type(exc).__name__}


def run_four_model_review(request, repository_context=""):
    results = {}
    with ThreadPoolExecutor(max_workers=len(PROVIDERS)) as pool:
        jobs = {pool.submit(_review, name, request, repository_context): name
                for name in PROVIDERS}
        for job in as_completed(jobs):
            name = jobs[job]
            try:
                results[name] = job.result()
            except Exception as exc:
                model_env, _, default = PROVIDERS[name]
                results[name] = {"provider": name, "model": os.getenv(model_env, default),
                                 "status": "failed", "report": "",
                                 "error": type(exc).__name__}
    ordered = [results[name] for name in PROVIDERS]
    count = sum(x["status"] == "completed" for x in ordered)
    status = "awaiting_admin_review" if count == len(PROVIDERS) else (
        "partial_review" if count else "review_unavailable"
    )
    return {"status": status, "providers": ordered,
            "policy": "independent_reviews_no_vote_no_automatic_consensus",
            "human_review_required": True, "execution_authorized": False}
