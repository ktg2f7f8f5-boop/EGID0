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
from egid_agents.telegram import router as telegram_router
from egid_agents.registry import (list_agents, transition_agent, lifecycle_history,
    get_agent_supervision, list_agent_supervision, assign_human_manager, human_supervision_history)
from egid_agents.delegation import (role_catalog, eligible_agents, create_task, assign_task,
    update_task_status, get_task, list_tasks, task_performance_report,
    list_human_review_queue, review_task)

load_dotenv()
app = FastAPI(title="EGID0 Four-Model Review API", version="0.4.0")
app.include_router(telegram_router)
bearer = HTTPBearer(auto_error=False)


class ReviewRequest(BaseModel):
    request: str = Field(min_length=1, max_length=8000)
    repository_context: str = Field(default="", max_length=30000)


class GitHubReviewRequest(BaseModel):
    request: str = Field(min_length=1, max_length=8000)
    ref: str = Field(default="main", max_length=100)


class AgentLifecycleRequest(BaseModel):
    status: str = Field(pattern="^(draft|testing|approved|active|paused|maintenance|retired)$")
    reason: str = Field(min_length=3, max_length=2000)
    evidence_ref: str = Field(default="", max_length=500)


class AgentManagerAssignmentRequest(BaseModel):
    manager_id: str = Field(min_length=8, max_length=200)
    backup_manager_id: str = Field(default="", max_length=200)
    scope: str = Field(default="full_agent_workflow_review", min_length=3, max_length=500)
    reason: str = Field(min_length=3, max_length=2000)


class TaskCreateRequest(BaseModel):
    task_type: str = Field(min_length=2, max_length=80)
    title: str = Field(min_length=3, max_length=200)
    description: str = Field(default="", max_length=8000)
    preferred_agent_id: str = Field(default="", max_length=100)


class TaskAssignmentRequest(BaseModel):
    agent_id: str = Field(min_length=2, max_length=100)
    reason: str = Field(min_length=3, max_length=2000)
    substitute_for_agent_id: str = Field(default="", max_length=100)


class TaskStatusRequest(BaseModel):
    status: str = Field(pattern="^(in_progress|completed|failed|needs_human_review)$")
    reason: str = Field(min_length=3, max_length=2000)
    result_summary: str = Field(default="", max_length=8000)


class DecisionRequest(BaseModel):
    decision: str = Field(pattern="^(approve|modify|reject)$")
    reason: str = Field(min_length=3, max_length=2000)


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


@app.post("/v1/agent/reviews", dependencies=[Depends(require_agent_token)])
async def create_review(payload: ReviewRequest):
    flow = EGIDAdvisoryFlow()
    await run_in_threadpool(flow.kickoff, inputs={
        "request": payload.request, "repository_context": payload.repository_context
    })
    review_id, digest = create_review_audit(flow.state.result)
    return {"review_id": review_id, "report_sha256": digest,
            "status": flow.state.status, "review": flow.state.result,
            "human_review_required": True, "execution_authorized": False}


@app.post("/v1/agent/reviews/github", dependencies=[Depends(require_agent_token)])
async def create_github_review(payload: GitHubReviewRequest):
    try:
        snapshot = await discover_repository(payload.ref)
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    except RuntimeError as exc:
        raise HTTPException(503, str(exc))
    flow = EGIDAdvisoryFlow()
    await run_in_threadpool(flow.kickoff, inputs={
        "request": payload.request,
        "repository_context": snapshot["context"],
    })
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


@app.get("/v1/agent/reviews/{review_id}/audit", dependencies=[Depends(require_admin_token)])
async def review_audit(review_id: str):
    record = get_review_audit(review_id)
    if record is None:
        raise HTTPException(404, "Review not found.")
    return record


@app.post("/v1/agent/reviews/{review_id}/decision", dependencies=[Depends(require_admin_token)])
async def review_decision(review_id: str, payload: DecisionRequest):
    if get_review_audit(review_id) is None:
        raise HTTPException(404, "Review not found.")
    if not save_decision(review_id, payload.decision, payload.reason):
        raise HTTPException(409, "A decision is already recorded for this review.")
    return {"review_id": review_id, "decision": payload.decision,
            "execution_authorized": False,
            "message": "Decision recorded only. No code or platform action was executed."}



@app.get("/v1/ops/agents", dependencies=[Depends(require_admin_token)])
async def get_agent_registry():
    """List internal agent definitions and lifecycle state; admin-only."""
    return {"agents": list_agents(), "execution_authorized": False}


@app.post("/v1/ops/agents/{agent_id}/lifecycle", dependencies=[Depends(require_admin_token)])
async def update_agent_lifecycle(agent_id: str, payload: AgentLifecycleRequest):
    """Record a human-controlled lifecycle transition; does not launch or stop workers."""
    actor = os.getenv("EGID_AGENT_ADMIN_ACTOR", "configured_egid_admin")
    try:
        event = transition_agent(
            agent_id, payload.status, actor, payload.reason, payload.evidence_ref
        )
    except KeyError as exc:
        raise HTTPException(404, str(exc).strip("'"))
    except ValueError as exc:
        raise HTTPException(409, str(exc))
    return {"event": event, "execution_authorized": False,
            "message": "Lifecycle state recorded. No worker, external channel, or business action was started."}


@app.get("/v1/ops/agents/{agent_id}/history", dependencies=[Depends(require_admin_token)])
async def get_agent_lifecycle_history(agent_id: str):
    try:
        return {"events": lifecycle_history(agent_id)}
    except KeyError as exc:
        raise HTTPException(404, str(exc).strip("'"))


@app.get("/v1/ops/agents/role-catalog", dependencies=[Depends(require_admin_token)])
async def get_agent_role_catalog():
    return {"roles": role_catalog(), "self_grant_allowed": False}


@app.get("/v1/ops/tasks/eligible-agents", dependencies=[Depends(require_admin_token)])
async def get_eligible_task_agents(task_type: str, exclude_agent_id: str = ""):
    try:
        return {"task_type": task_type,
                "eligible_agents": eligible_agents(task_type, exclude_agent_id)}
    except ValueError as exc:
        raise HTTPException(400, str(exc))


@app.post("/v1/ops/tasks", dependencies=[Depends(require_admin_token)])
async def register_delegated_task(payload: TaskCreateRequest):
    actor = os.getenv("EGID_AGENT_ADMIN_ACTOR", "configured_egid_admin")
    try:
        task = create_task(payload.task_type, payload.title, payload.description,
                           actor, payload.preferred_agent_id)
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    return {"task": task, "worker_execution_enabled": False}


@app.post("/v1/ops/tasks/{task_id}/assign", dependencies=[Depends(require_admin_token)])
async def assign_delegated_task(task_id: str, payload: TaskAssignmentRequest):
    actor = os.getenv("EGID_AGENT_ADMIN_ACTOR", "configured_egid_admin")
    try:
        task = assign_task(task_id, payload.agent_id, actor, payload.reason,
                           payload.substitute_for_agent_id)
    except KeyError as exc:
        raise HTTPException(404, str(exc).strip("'"))
    except ValueError as exc:
        raise HTTPException(409, str(exc))
    return {"task": task, "worker_execution_enabled": False,
            "message": "Assignment recorded only; no agent worker was started."}


@app.post("/v1/ops/tasks/{task_id}/status", dependencies=[Depends(require_admin_token)])
async def update_delegated_task_status(task_id: str, payload: TaskStatusRequest):
    actor = os.getenv("EGID_AGENT_ADMIN_ACTOR", "configured_egid_admin")
    try:
        task = update_task_status(task_id, payload.status, actor, payload.reason,
                                  payload.result_summary)
    except KeyError as exc:
        raise HTTPException(404, str(exc).strip("'"))
    except ValueError as exc:
        raise HTTPException(409, str(exc))
    return {"task": task, "worker_execution_enabled": False}


@app.get("/v1/ops/tasks", dependencies=[Depends(require_admin_token)])
async def get_delegated_tasks(status: str = "", limit: int = 100):
    return {"tasks": list_tasks(status, limit), "worker_execution_enabled": False}


@app.get("/v1/ops/tasks/{task_id}", dependencies=[Depends(require_admin_token)])
async def get_delegated_task(task_id: str):
    try:
        return {"task": get_task(task_id), "worker_execution_enabled": False}
    except KeyError as exc:
        raise HTTPException(404, str(exc).strip("'"))


@app.get("/v1/ops/reports/task-performance", dependencies=[Depends(require_admin_token)])
async def get_task_performance_report(start_utc: str = "", end_utc: str = ""):
    if start_utc and end_utc and start_utc > end_utc:
        raise HTTPException(400, "start_utc must be earlier than or equal to end_utc.")
    return task_performance_report(start_utc, end_utc)



@app.get("/v1/ops/agents/supervision", dependencies=[Depends(require_admin_token)])
async def get_all_agent_supervision():
    return {"supervision": list_agent_supervision(),
            "default_escalation": "egid_owner_and_senior_management"}


@app.get("/v1/ops/agents/{agent_id}/supervision", dependencies=[Depends(require_admin_token)])
async def get_one_agent_supervision(agent_id: str):
    try:
        return {"supervision": get_agent_supervision(agent_id)}
    except KeyError as exc:
        raise HTTPException(404, str(exc).strip("'"))


@app.post("/v1/ops/agents/{agent_id}/supervision", dependencies=[Depends(require_admin_token)])
async def set_agent_human_manager(agent_id: str, payload: AgentManagerAssignmentRequest):
    actor = os.getenv("EGID_AGENT_ADMIN_ACTOR", "").strip()
    if not actor.startswith("human:"):
        raise HTTPException(503, "Human admin identity is not configured. Set EGID_AGENT_ADMIN_ACTOR to the authenticated human principal after SSO/JWT integration.")
    try:
        assignment = assign_human_manager(agent_id, payload.manager_id, actor,
            payload.reason, payload.scope, payload.backup_manager_id)
    except KeyError as exc:
        raise HTTPException(404, str(exc).strip("'"))
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    return {"supervision": assignment, "worker_execution_enabled": False}


@app.get("/v1/ops/agents/{agent_id}/supervision/history", dependencies=[Depends(require_admin_token)])
async def get_agent_supervision_history(agent_id: str):
    try:
        return {"events": human_supervision_history(agent_id)}
    except KeyError as exc:
        raise HTTPException(404, str(exc).strip("'"))



@app.get("/v1/ops/reviews/human-queue", dependencies=[Depends(require_admin_token)])
async def get_human_review_queue(limit: int = 100):
    return {"items": list_human_review_queue(limit),
            "review_required": True, "automated_approval": False}


class HumanTaskReviewRequest(BaseModel):
    decision: str = Field(pattern="^(confirm|return|escalate)$")
    reason: str = Field(min_length=3, max_length=2000)


@app.post("/v1/ops/tasks/{task_id}/human-review", dependencies=[Depends(require_admin_token)])
async def decide_human_task_review(task_id: str, payload: HumanTaskReviewRequest):
    reviewer = os.getenv("EGID_AGENT_ADMIN_ACTOR", "").strip()
    if not reviewer.startswith("human:"):
        raise HTTPException(503, "Authenticated human reviewer identity is not configured. SSO/JWT principal integration is required.")
    owner_ids = [x.strip() for x in os.getenv("EGID_AGENT_OWNER_PRINCIPALS", "").split(",") if x.strip()]
    try:
        task = review_task(task_id, reviewer, payload.decision, payload.reason, owner_ids)
    except KeyError as exc:
        raise HTTPException(404, str(exc).strip("'"))
    except PermissionError as exc:
        raise HTTPException(403, str(exc))
    except ValueError as exc:
        raise HTTPException(409, str(exc))
    return {"task": task, "decision_recorded": True,
            "worker_execution_enabled": False, "external_actions_enabled": False}
