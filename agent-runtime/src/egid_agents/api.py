"""Authenticated server-side API; no browser secrets and no execution endpoint."""
import hmac
import os
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool
from egid_agents.crew import provider_readiness
from egid_agents.flow import EGIDAdvisoryFlow

load_dotenv()
app = FastAPI(title="EGID0 Four-Model Review API", version="0.2.0")
bearer = HTTPBearer(auto_error=False)


class ReviewRequest(BaseModel):
    request: str = Field(min_length=1, max_length=8000)
    repository_context: str = Field(default="", max_length=30000)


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


@app.get("/health")
async def health():
    readiness = provider_readiness()
    return {"service": "egid0-agent-runtime", "status": "ok",
            "providers": {k: v["configured"] for k, v in readiness.items()},
            "configured_count": sum(v["configured"] for v in readiness.values()),
            "required_count": 4}


@app.post("/v1/agent/reviews", dependencies=[Depends(require_agent_token)])
async def create_review(payload: ReviewRequest):
    flow = EGIDAdvisoryFlow()
    await run_in_threadpool(flow.kickoff, inputs={
        "request": payload.request, "repository_context": payload.repository_context
    })
    return {"status": flow.state.status, "review": flow.state.result,
            "human_review_required": True, "execution_authorized": False}
