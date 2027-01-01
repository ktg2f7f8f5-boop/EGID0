"""Authenticated server-side API; decisions are recorded but never execute changes."""
import hmac
import hashlib
import os
import time
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, Request, Header
from egid_agents.registry import _connect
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
    list_human_review_queue, review_task, IdempotencyConflictError)
from egid_agents.worker import worker_status, execution_results_for_task
from egid_agents import switch

load_dotenv()
app = FastAPI(title="EGID0 Four-Model Review API", version="0.4.0")
app.include_router(telegram_router)
bearer = HTTPBearer(auto_error=False)


class ReviewRequest(BaseModel):
    request: str = Field(min_length=1, max_length=8000)
    repository_context: str = Field(default="", max_length=30000)


class GitHubReviewRequest(BaseModel):
    request: str = Field(min_length=1, max_length=8000)
    ref: str = Field(default="EGID-UNIFIED-FRAPPE-CORE", max_length=100)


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
    idempotency_key: str = Field(default="", max_length=128)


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


class RuntimeSwitchRequest(BaseModel):
    enabled: bool
    switch_id: str = Field(min_length=8, max_length=64)
    agents: list[str] = Field(default_factory=list, max_length=200)
    reason: str = Field(min_length=3, max_length=2000)


def _require_open(operation, actor, agent_id=None):
    try:
        switch.require_open(operation, actor, agent_id)
    except switch.RuntimeStoppedError as exc:
        raise HTTPException(423, str(exc))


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



async def require_human_admin(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    principal: str = Header(default="", alias="X-EGID-Principal"),
    timestamp: str = Header(default="", alias="X-EGID-Timestamp"),
    signature: str = Header(default="", alias="X-EGID-Signature"),
    nonce: str = Header(default="", alias="X-EGID-Nonce"),
):
    """Authenticate service token and a short-lived HMAC-signed human principal from trusted Frappe."""
    await _auth(credentials, "EGID_AGENT_ADMIN_TOKEN")
    secret = os.getenv("EGID_TRUSTED_PROXY_SECRET", "")
    if not secret or not principal.startswith("human:") or len(principal) <= 6:
        raise HTTPException(503, "Trusted human identity proxy is not configured.")
    try:
        issued = int(timestamp)
    except (TypeError, ValueError):
        raise HTTPException(401, "Missing or invalid human identity timestamp.")
    if abs(int(time.time()) - issued) > 60:
        raise HTTPException(401, "Human identity assertion expired.")
    if len(nonce) < 20 or len(nonce) > 128:
        raise HTTPException(401, "Missing or invalid one-time identity nonce.")
    raw_path = request.scope.get("raw_path", request.url.path.encode("ascii")).decode("ascii")
    raw_query = request.scope.get("query_string", b"").decode("ascii")
    request_target = raw_path + (("?" + raw_query) if raw_query else "")
    body = await request.body()
    body_digest = hashlib.sha256(body).hexdigest()
    message = f"{timestamp}:{nonce}:{principal}:{request.method}:{request_target}:{body_digest}"
    expected = hmac.new(secret.encode(), message.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(signature, expected):
        raise HTTPException(401, "Invalid trusted human identity assertion.")
    try:
        with _connect() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS trusted_proxy_nonces (
                nonce TEXT PRIMARY KEY, expires_at INTEGER NOT NULL
            )""")
            db.execute("DELETE FROM trusted_proxy_nonces WHERE expires_at < ?", (int(time.time()),))
            db.execute("INSERT INTO trusted_proxy_nonces(nonce,expires_at) VALUES(?,?)",
                       (nonce, issued + 120))
    except Exception:
        raise HTTPException(401, "Human identity assertion was already used or could not be verified.")
    return principal


@app.get("/v1/ops/workers", dependencies=[Depends(require_admin_token)])
async def get_worker_operations_status():
    return worker_status()


@app.get("/health")
async def health():
    readiness = provider_readiness()
    configured = sum(v["configured"] for v in readiness.values())
    try:
        worker_state = worker_status()
    except Exception:
        raise HTTPException(503, "Runtime storage is unavailable or not writable.")
    worker_enabled = worker_state["worker_enabled"]
    worker_blocked = worker_enabled and configured == 0
    return {"service": "egid0-agent-runtime",
            "status": "degraded" if worker_blocked else "ok",
            "storage": "ready",
            "worker_enabled": worker_enabled,
            "runtime_open": bool((worker_state.get("runtime_switch") or {}).get("open")),
            "worker_ready": not worker_blocked,
            "providers": {k: v["configured"] for k, v in readiness.items()},
            "configured_count": configured,
            "required_count": 4,
            "human_review_required": True,
            "external_actions_enabled": False}


@app.post("/v1/agent/reviews", dependencies=[Depends(require_agent_token)])
async def create_review(payload: ReviewRequest):
    _require_open("advisory_review", "service:agent-token")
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
    _require_open("repository_review", "service:agent-token")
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


@app.post("/v1/agent/reviews/{review_id}/decision")
async def review_decision(review_id: str, payload: DecisionRequest,
                          actor: str = Depends(require_human_admin)):
    if get_review_audit(review_id) is None:
        raise HTTPException(404, "Review not found.")
    if not save_decision(review_id, payload.decision, payload.reason, actor):
        raise HTTPException(409, "A decision is already recorded for this review.")
    return {"review_id": review_id, "decision": payload.decision,
            "decided_by": actor, "execution_authorized": False,
            "message": "Decision recorded only. No code or platform action was executed."}



@app.post("/v1/ops/runtime-switch")
async def set_runtime_switch(payload: RuntimeSwitchRequest, actor: str = Depends(require_human_admin)):
    """EGID's site says whether the agents may work. It repeats it, because an old word does not count here."""
    try:
        state = switch.set_switch(payload.enabled, payload.switch_id, payload.agents, actor, payload.reason,
                                  _configured_principals("EGID_AGENT_OWNER_PRINCIPALS"))
    except PermissionError as exc:
        raise HTTPException(403, str(exc))
    except ValueError as exc:
        raise HTTPException(409, str(exc))
    return {"open": state["open"], "switch_id": state["switch_id"], "agents": state["agents"], "valid_until": state["valid_until"]}


@app.get("/v1/ops/agents", dependencies=[Depends(require_admin_token)])
async def get_agent_registry():
    """List internal agent definitions and lifecycle state; admin-only."""
    return {"agents": list_agents(), "execution_authorized": False}


@app.post("/v1/ops/agents/{agent_id}/lifecycle")
async def update_agent_lifecycle(agent_id: str, payload: AgentLifecycleRequest, actor: str = Depends(require_human_admin)):
    """Record a human-controlled lifecycle transition; does not launch or stop workers."""
    try:
        supervision = get_agent_supervision(agent_id)
        if not _can_manage_agent(actor, supervision):
            raise HTTPException(403, "Lifecycle changes are restricted to the assigned direct/backup manager or configured EGID owner.")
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


@app.post("/v1/ops/tasks")
async def register_delegated_task(payload: TaskCreateRequest, actor: str = Depends(require_human_admin)):
    try:
        task = create_task(payload.task_type, payload.title, payload.description,
                           actor, payload.preferred_agent_id, payload.idempotency_key)
    except IdempotencyConflictError as exc:
        raise HTTPException(409, str(exc))
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    return {"task": task, "task_state": "queued_for_human_assignment",
            "worker_dispatch": "not_dispatched"}


@app.post("/v1/ops/tasks/{task_id}/assign")
async def assign_delegated_task(task_id: str, payload: TaskAssignmentRequest, actor: str = Depends(require_human_admin)):
    owner_ids = [x.strip() for x in os.getenv("EGID_AGENT_OWNER_PRINCIPALS", "").split(",") if x.strip()]
    _require_open("assign_task", actor, payload.agent_id)
    try:
        task = assign_task(task_id, payload.agent_id, actor, payload.reason,
                           payload.substitute_for_agent_id, owner_ids)
    except PermissionError as exc:
        raise HTTPException(403, str(exc))
    except KeyError as exc:
        raise HTTPException(404, str(exc).strip("'"))
    except ValueError as exc:
        raise HTTPException(409, str(exc))
    return {"task": task, "task_state": "assigned",
            "worker_dispatch": "eligible_if_worker_enabled",
            "message": "Assignment recorded. A running worker may claim it when enabled; human review remains mandatory."}


@app.post("/v1/ops/tasks/{task_id}/status")
async def update_delegated_task_status(task_id: str, payload: TaskStatusRequest, actor: str = Depends(require_human_admin)):
    try:
        current_task = get_task(task_id)
        if not _can_manage_task(actor, current_task):
            raise HTTPException(403, "Task status changes are restricted to its assigned manager, backup manager, or configured EGID owner.")
        task = update_task_status(task_id, payload.status, actor, payload.reason,
                                  payload.result_summary)
    except KeyError as exc:
        raise HTTPException(404, str(exc).strip("'"))
    except ValueError as exc:
        raise HTTPException(409, str(exc))
    return {"task": task, "human_review_required": True}


def _configured_principals(variable: str):
    return {x.strip() for x in os.getenv(variable, "").split(",") if x.strip()}


def _can_manage_agent(principal: str, supervision: dict) -> bool:
    return principal in _configured_principals("EGID_AGENT_OWNER_PRINCIPALS") or principal in {
        supervision.get("manager_id"), supervision.get("backup_manager_id")
    }


def _can_manage_task(principal: str, task: dict) -> bool:
    if principal in _configured_principals("EGID_AGENT_OWNER_PRINCIPALS"):
        return True
    review = task.get("human_review") or {}
    return principal in {review.get("manager_id"), review.get("backup_manager_id")}


def _task_view_authority(principal: str):
    owners = {x.strip() for x in os.getenv("EGID_AGENT_OWNER_PRINCIPALS", "").split(",") if x.strip()}
    supervisors = {x.strip() for x in os.getenv("EGID_AGENT_SUPERVISION_ADMIN_PRINCIPALS", "").split(",") if x.strip()}
    return "owner" if principal in owners else ("oversight" if principal in supervisors else "manager")


def _can_view_task(principal: str, task: dict) -> bool:
    authority = _task_view_authority(principal)
    if authority in {"owner", "oversight"}:
        return True
    review = task.get("human_review") or {}
    return principal in {review.get("manager_id"), review.get("backup_manager_id")}


@app.get("/v1/ops/tasks")
async def get_delegated_tasks(status: str = "", limit: int = 100,
                              reviewer: str = Depends(require_human_admin)):
    tasks = list_tasks(status, limit)
    visible = tasks if _task_view_authority(reviewer) in {"owner", "oversight"} else [
        task for task in tasks if _can_view_task(reviewer, task)
    ]
    return {"tasks": visible, "view_scope": "all_tasks" if len(visible) == len(tasks) and
            _task_view_authority(reviewer) in {"owner", "oversight"} else "assigned_tasks_only",
            "worker_status": worker_status()}


@app.get("/v1/ops/tasks/{task_id}")
async def get_delegated_task(task_id: str, reviewer: str = Depends(require_human_admin)):
    try:
        task = get_task(task_id)
        if not _can_view_task(reviewer, task):
            raise HTTPException(403, "Task details are restricted to its assigned manager, backup manager, or authorized EGID oversight.")
        return {"task": task, "worker_status": worker_status()}
    except KeyError as exc:
        raise HTTPException(404, str(exc).strip("'"))


@app.get("/v1/ops/tasks/{task_id}/execution-results")
async def get_task_execution_results(task_id: str, reviewer: str = Depends(require_human_admin)):
    try:
        task = get_task(task_id)
    except KeyError as exc:
        raise HTTPException(404, str(exc).strip("'"))
    if not _can_view_task(reviewer, task):
        raise HTTPException(403, "Execution evidence is restricted to the assigned manager, backup manager, or authorized EGID oversight.")
    try:
        evidence = execution_results_for_task(task_id)
    except KeyError as exc:
        raise HTTPException(404, str(exc).strip("'"))
    return {**evidence, "human_review_required": True, "external_actions_enabled": False}


@app.get("/v1/ops/reports/task-performance")
async def get_task_performance_report(start_utc: str = "", end_utc: str = "",
                                      reviewer: str = Depends(require_human_admin)):
    if _task_view_authority(reviewer) not in {"owner", "oversight"}:
        raise HTTPException(403, "Cross-agent performance reports are restricted to EGID owner and authorized oversight.")
    if start_utc and end_utc and start_utc > end_utc:
        raise HTTPException(400, "start_utc must be earlier than or equal to end_utc.")
    return task_performance_report(start_utc, end_utc)



@app.get("/v1/ops/agents/supervision")
async def get_all_agent_supervision(principal: str = Depends(require_human_admin)):
    owners = {x.strip() for x in os.getenv("EGID_AGENT_OWNER_PRINCIPALS", "").split(",") if x.strip()}
    supervisors = {x.strip() for x in os.getenv("EGID_AGENT_SUPERVISION_ADMIN_PRINCIPALS", "").split(",") if x.strip()}
    if principal in owners:
        items = list_agent_supervision()
        view_scope = "all_agents"
        authority = "owner"
    elif principal in supervisors:
        items = list_agent_supervision()
        view_scope = "all_agents"
        authority = "operations_admin"
    else:
        items = [x for x in list_agent_supervision()
                 if x.get("manager_id") == principal or x.get("backup_manager_id") == principal]
        view_scope = "assigned_agents_only"
        authority = "manager"
    return {"supervision": items, "view_scope": view_scope, "authority": authority,
            "default_escalation": "egid_owner_and_senior_management"}


@app.get("/v1/ops/agents/{agent_id}/supervision")
async def get_one_agent_supervision(agent_id: str, principal: str = Depends(require_human_admin)):
    owners = {x.strip() for x in os.getenv("EGID_AGENT_OWNER_PRINCIPALS", "").split(",") if x.strip()}
    supervisors = {x.strip() for x in os.getenv("EGID_AGENT_SUPERVISION_ADMIN_PRINCIPALS", "").split(",") if x.strip()}
    try:
        item = get_agent_supervision(agent_id)
    except KeyError as exc:
        raise HTTPException(404, str(exc).strip("'"))
    if principal not in owners and principal not in supervisors and principal not in {
        item.get("manager_id"), item.get("backup_manager_id")
    }:
        raise HTTPException(403, "Agent supervision details are restricted to its assigned manager, backup manager, or authorized EGID oversight.")
    return {"supervision": item}


@app.post("/v1/ops/agents/{agent_id}/supervision")
async def set_agent_human_manager(agent_id: str, payload: AgentManagerAssignmentRequest, actor: str = Depends(require_human_admin)):
    owners = {x.strip() for x in os.getenv("EGID_AGENT_OWNER_PRINCIPALS", "").split(",") if x.strip()}
    supervisors = {x.strip() for x in os.getenv("EGID_AGENT_SUPERVISION_ADMIN_PRINCIPALS", "").split(",") if x.strip()}
    if actor not in owners and actor not in supervisors:
        raise HTTPException(403, "Only the configured EGID owner or authorized oversight may change agent supervision assignments.")
    try:
        assignment = assign_human_manager(agent_id, payload.manager_id, actor,
            payload.reason, payload.scope, payload.backup_manager_id)
    except KeyError as exc:
        raise HTTPException(404, str(exc).strip("'"))
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    return {"supervision": assignment, "worker_execution_enabled": False}


@app.get("/v1/ops/agents/{agent_id}/supervision/history")
async def get_agent_supervision_history(agent_id: str, principal: str = Depends(require_human_admin)):
    owners = {x.strip() for x in os.getenv("EGID_AGENT_OWNER_PRINCIPALS", "").split(",") if x.strip()}
    supervisors = {x.strip() for x in os.getenv("EGID_AGENT_SUPERVISION_ADMIN_PRINCIPALS", "").split(",") if x.strip()}
    try:
        item = get_agent_supervision(agent_id)
        if principal not in owners and principal not in supervisors and principal not in {
            item.get("manager_id"), item.get("backup_manager_id")
        }:
            raise HTTPException(403, "Agent supervision history is restricted to its assigned manager, backup manager, or authorized EGID oversight.")
        return {"events": human_supervision_history(agent_id)}
    except KeyError as exc:
        raise HTTPException(404, str(exc).strip("'"))



@app.get("/v1/ops/reviews/human-queue")
async def get_human_review_queue(limit: int = 100, reviewer: str = Depends(require_human_admin)):
    owners = {x.strip() for x in os.getenv("EGID_AGENT_OWNER_PRINCIPALS", "").split(",") if x.strip()}
    supervisors = {x.strip() for x in os.getenv("EGID_AGENT_SUPERVISION_ADMIN_PRINCIPALS", "").split(",") if x.strip()}
    include_all = reviewer in owners or reviewer in supervisors
    return {"items": list_human_review_queue(limit, reviewer, include_all),
            "view_scope": "all_reviews" if include_all else "assigned_reviews_only",
            "review_required": True, "automated_approval": False}


class HumanTaskReviewRequest(BaseModel):
    decision: str = Field(pattern="^(confirm|return|escalate)$")
    reason: str = Field(min_length=3, max_length=2000)
    expected_updated_at: str = Field(default="", max_length=64)


@app.post("/v1/ops/tasks/{task_id}/human-review")
async def decide_human_task_review(task_id: str, payload: HumanTaskReviewRequest, reviewer: str = Depends(require_human_admin)):
    owner_ids = [x.strip() for x in os.getenv("EGID_AGENT_OWNER_PRINCIPALS", "").split(",") if x.strip()]
    admin_ids = [x.strip() for x in os.getenv("EGID_AGENT_SUPERVISION_ADMIN_PRINCIPALS", "").split(",") if x.strip()]
    try:
        task = review_task(task_id, reviewer, payload.decision, payload.reason, owner_ids, admin_ids,
                           payload.expected_updated_at)
    except KeyError as exc:
        raise HTTPException(404, str(exc).strip("'"))
    except PermissionError as exc:
        raise HTTPException(403, str(exc))
    except ValueError as exc:
        raise HTTPException(409, str(exc))
    return {"task": task, "decision_recorded": True,
            "external_actions_enabled": False, "human_decision_required_for_next_step": True}
