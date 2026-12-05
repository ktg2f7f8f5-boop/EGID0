"""Authenticated server-side API; decisions are recorded but never execute changes."""
import hmac
import os

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from egid_agents.audit import create_review_audit, get_review_audit, save_decision
from egid_agents.crew import provider_readiness
from egid_agents.flow import EGIDAdvisoryFlow
from egid_agents.github_reader import discover_repository
from egid_agents.safety import sanitize_text, sanitize_obj
from egid_agents.telegram import router as telegram_router

load_dotenv()
app = FastAPI(title="EGID0 Four-Model Review API", version="0.5.0")
app.include_router(telegram_router)
bearer = HTTPBearer(auto_error=False)


class ReviewRequest(BaseModel):
    request: str = Field(min_length=1, max_length=8000)
    repository_context: str = Field(default="", max_length=30000)


class GitHubReviewRequest(BaseModel):
    request: str = Field(min_length=1, max_length=8000)
    ref: str = Field(default="main", max_length=100)


class DecisionRequest(BaseModel):
    decision: str = Field(pattern="^(approve|modify|reject)$")
    reason: str = Field(min_length=3, max_length=2000)
    report_sha256: str = Field(pattern="^[a-fA-F0-9]{64}$")


async def _auth(credentials, variable):
    expected = os.getenv(variable, "")
    if not expected:
        raise HTTPException(503, "Credential is not configured.")
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(401, "Authentication required.")
    if not hmac.compare_digest(credentials.credentials, expected):
        raise HTTPException(401, "Invalid credentials.")


async def require_agent_token(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)):
    await _auth(credentials, "EGID_AGENT_API_TOKEN")


async def require_admin_token(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)):
    await _auth(credentials, "EGID_AGENT_ADMIN_TOKEN")


@app.get("/health")
async def health():
    readiness = provider_readiness()
    return {"service": "egid0-agent-runtime", "status": "ok",
            "providers": {k: v["configured"] for k, v in readiness.items()},
            "configured_count": sum(v["configured"] for v in readiness.values()),
            "required_count": 4}


async def _run_review(request: str, repository_context: str):
    flow = EGIDAdvisoryFlow()
    await run_in_threadpool(flow.kickoff, inputs={
        "request": sanitize_text(request),
        "repository_context": sanitize_text(repository_context),
    })
    safe_result = sanitize_obj(flow.state.result)
    review_id, digest = create_review_audit(safe_result)
    return review_id, digest, safe_result, flow.state.status


@app.post("/v1/agent/reviews", dependencies=[Depends(require_agent_token)])
async def create_review(payload: ReviewRequest):
    review_id, digest, result, status = await _run_review(
        payload.request, payload.repository_context
    )
    return {"review_id": review_id, "report_sha256": digest,
            "status": status, "review": result,
            "human_review_required": True, "execution_authorized": False}


@app.post("/v1/agent/reviews/github", dependencies=[Depends(require_agent_token)])
async def create_github_review(payload: GitHubReviewRequest):
    try:
        snapshot = await discover_repository(payload.ref)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from None
    except RuntimeError as exc:
        raise HTTPException(503, str(exc)) from None
    review_id, digest, result, status = await _run_review(
        payload.request, snapshot["context"]
    )
    return {
        "review_id": review_id,
        "report_sha256": digest,
        "status": status,
        "repository": snapshot["repository"],
        "ref": snapshot["ref"],
        "files_included": snapshot["files_included"],
        "files_skipped": snapshot["files_skipped"],
        "files_skipped_reasons": snapshot["files_skipped_reasons"],
        "complete_within_policy": snapshot["complete_within_policy"],
        "review": result,
        "human_review_required": True,
        "execution_authorized": False,
    }


@app.get("/v1/agent/reviews/{review_id}/audit", dependencies=[Depends(require_admin_token)])
async def review_audit(review_id: str):
    record = get_review_audit(review_id)
    if record is None:
        raise HTTPException(404, "Review not found.")
    return record


@app.post("/v1/agent/reviews/{review_id}/decision", dependencies=[Depends(require_admin_token)])
async def review_decision(review_id: str, payload: DecisionRequest):
    record = get_review_audit(review_id)
    if record is None:
        raise HTTPException(404, "Review not found.")
    if not hmac.compare_digest(record["report_sha256"], payload.report_sha256.lower()):
        raise HTTPException(409, "Report digest mismatch; review the exact report before deciding.")
    if not save_decision(
        review_id, payload.decision, sanitize_text(payload.reason),
        payload.report_sha256.lower(),
    ):
        raise HTTPException(409, "A decision is already recorded or the report changed.")
    return {"review_id": review_id, "decision": payload.decision,
            "report_sha256": payload.report_sha256.lower(),
            "execution_authorized": False,
            "message": "Decision recorded only. No code or platform action was executed."}
