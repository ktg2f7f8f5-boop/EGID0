"""Authenticated API wrapper. Keep this service server-side; never expose its token in Vite."""

import hmac
import os

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from egid_agents.flow import EGIDAdvisoryFlow

load_dotenv()
app = FastAPI(title="EGID0 Agent API", version="0.1.0")
bearer = HTTPBearer(auto_error=False)


class PlanRequest(BaseModel):
    request: str = Field(min_length=1, max_length=8000)


class PlanResponse(BaseModel):
    status: str
    result: str


async def require_agent_token(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
) -> None:
    expected = os.getenv("EGID_AGENT_API_TOKEN", "")
    if not expected:
        raise HTTPException(status_code=503, detail="Agent API is not configured.")
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(status_code=401, detail="Authentication required.")
    if not hmac.compare_digest(credentials.credentials, expected):
        raise HTTPException(status_code=401, detail="Invalid credentials.")


@app.get("/health")
async def health() -> dict[str, str]:
    return {"service": "egid0-agent-runtime", "status": "ok"}


@app.post(
    "/v1/agent/plan",
    response_model=PlanResponse,
    dependencies=[Depends(require_agent_token)],
)
async def create_advisory_plan(payload: PlanRequest) -> PlanResponse:
    flow = EGIDAdvisoryFlow()
    await run_in_threadpool(flow.kickoff, inputs={"request": payload.request})
    return PlanResponse(status=flow.state.status, result=flow.state.result)
