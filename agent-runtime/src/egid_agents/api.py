"""Authenticated, rate-limited API; decisions are recorded but never execute changes."""
import hmac
import os

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from egid_agents.audit import create_review_audit, get_review_audit, save_decision
from egid_agents.crew import provider_readiness
from egid_agents.flow import EGIDAdvisoryFlow, MAX_REPOSITORY_CONTEXT_CHARS
from egid_agents.github_reader import discover_repository

load_dotenv()
limiter = Limiter(key_func=get_remote_address, default_limits=["120/minute"])
app = FastAPI(title="EGID0 Four-Model Review API", version="0.3.2")
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
bearer = HTTPBearer(auto_error=False)


class ReviewRequest(BaseModel):
    request: str = Field(min_length=1, max_length=8000)
    repository_context: str = Field(default="", max_length=MAX_REPOSITORY_CONTEXT_CHARS)


class GitHubReviewRequest(BaseModel):
    request: str = Field(min_length=1, max_length=8000)
    ref: str = Field(default="main", max_length=100)


class DecisionRequest(BaseModel):
    decision: str = Field(pattern="^(approve|modify|reject)$")
    reason: str = Field(min_length=3, max_length=2000)


async def _auth(credentials, variable):
    expected = os.getenv(variable, "")
    other_variable = (
        "EGID_AGENT_ADMIN_TOKEN"
        if variable == "EGID_AGENT_API_TOKEN"
        else "EGID_AGENT_API_TOKEN"
    )
    other = os.getenv(other_variable, "")
    if not expected:
        raise HTTPException(503, "Credential is not configured.")
    if other and hmac.compare_digest(expected, other):
        raise HTTPException(503, "Agent and admin credentials must be distinct.")
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(401, "Authentication required.")
    if not hmac.compare_digest(credentials.credentials, expected):
        raise HTTPException(401, "Invalid credentials.")


async def require_agent_token(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
):
    await _auth(credentials, "EGID_AGENT_API_TOKEN")


async def require_admin_token(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
):
    await _auth(credentials, "EGID_AGENT_ADMIN_TOKEN")


@app.get("/health")
async def health():
    readiness = provider_readiness()
    return {
        "service": "egid0-agent-runtime",
        "status": "ok",
        "providers": {key: value["configured"] for key, value in readiness.items()},
        "configured_count": sum(value["configured"] for value in readiness.values()),
        "required_count": 4,
    }


@app.post("/v1/agent/reviews", dependencies=[Depends(require_agent_token)])
@limiter.limit("10/minute")
async def create_review(request: Request, payload: ReviewRequest):
    flow = EGIDAdvisoryFlow()
    await run_in_threadpool(
        flow.kickoff,
        inputs={
            "request": payload.request,
            "repository_context": payload.repository_context,
        },
    )
    review_id, digest = create_review_audit(flow.state.result)
    return {
        "review_id": review_id,
        "report_sha256": digest,
        "status": flow.state.status,
        "review": flow.state.result,
        "human_review_required": True,
        "execution_authorized": False,
    }


@app.post("/v1/agent/reviews/github", dependencies=[Depends(require_agent_token)])
@limiter.limit("5/minute")
async def create_github_review(request: Request, payload: GitHubReviewRequest):
    try:
        snapshot = await discover_repository(payload.ref)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(503, str(exc)) from exc
    flow = EGIDAdvisoryFlow()
    await run_in_threadpool(
        flow.kickoff,
        inputs={
            "request": payload.request,
            "repository_context": snapshot["context"],
        },
    )
    review_id, digest = create_review_audit(flow.state.result)
    return {
        "review_id": review_id,
        "report_sha256": digest,
        "status": flow.state.status,
        "repository": snapshot["repository"],
        "ref": snapshot["ref"],
        "files_included": snapshot["files_included"],
        "files_skipped": snapshot["files_skipped"],
        "review": flow.state.result,
        "human_review_required": True,
        "execution_authorized": False,
    }


@app.get(
    "/v1/agent/reviews/{review_id}/audit",
    dependencies=[Depends(require_admin_token)],
)
@limiter.limit("30/minute")
async def review_audit(request: Request, review_id: str):
    record = get_review_audit(review_id)
    if record is None:
        raise HTTPException(404, "Review not found.")
    return record


@app.post(
    "/v1/agent/reviews/{review_id}/decision",
    dependencies=[Depends(require_admin_token)],
)
@limiter.limit("10/minute")
async def review_decision(
    request: Request, review_id: str, payload: DecisionRequest
):
    if get_review_audit(review_id) is None:
        raise HTTPException(404, "Review not found.")
    if not save_decision(review_id, payload.decision, payload.reason):
        raise HTTPException(409, "A decision is already recorded for this review.")
    return {
        "review_id": review_id,
        "decision": payload.decision,
        "execution_authorized": False,
        "message": "Decision recorded only. No code or platform action was executed.",
    }
