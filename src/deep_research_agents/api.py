"""FastAPI REST + WebSocket server for deep-research-agents."""

from __future__ import annotations

import asyncio
import os
import secrets
import time
import uuid
from enum import Enum
from typing import Any

from fastapi import Depends, FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field

from deep_research_agents.config import ResearchConfig
from deep_research_agents.models import EventType, Report
from deep_research_agents.orchestrator import Orchestrator

app = FastAPI(
    title="deep-research-agents",
    description="Parallel multi-agent deep research engine API",
    version="0.1.0",
)

# CORS: restrict origins. Set DRA_CORS_ORIGINS env var for production.
_cors_origins = os.environ.get("DRA_CORS_ORIGINS", "http://localhost:3000").split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Authorization", "Content-Type"],
)


# --- Authentication ---

# Set DRA_API_KEY env var to enable bearer token auth.
# If not set, auth is disabled (development mode).
_api_key = os.environ.get("DRA_API_KEY", "")
_bearer_scheme = HTTPBearer(auto_error=False)


async def verify_auth(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
) -> None:
    """Verify bearer token if DRA_API_KEY is configured."""
    if not _api_key:
        return  # Auth disabled
    if not credentials or not secrets.compare_digest(credentials.credentials, _api_key):
        raise HTTPException(status_code=401, detail="Invalid or missing API key")


# --- Rate limiting (simple in-memory) ---

_MAX_CONCURRENT_JOBS = int(os.environ.get("DRA_MAX_CONCURRENT_JOBS", "10"))
_MAX_TOTAL_JOBS = int(os.environ.get("DRA_MAX_TOTAL_JOBS", "100"))
_JOB_TTL_SECONDS = 3600  # Clean up jobs older than 1 hour


# --- In-memory job store ---


class JobStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class JobState:
    def __init__(self) -> None:
        self.status: JobStatus = JobStatus.PENDING
        self.report: Report | None = None
        self.events: list[dict[str, Any]] = []
        self.error: str | None = None
        self.query: str = ""
        self.config: ResearchConfig = ResearchConfig()
        self.created_at: float = time.time()


_jobs: dict[str, JobState] = {}
_job_events: dict[str, asyncio.Queue[dict[str, Any] | None]] = {}


def _cleanup_expired_jobs() -> None:
    """Remove completed/failed jobs older than TTL."""
    now = time.time()
    expired = [
        jid
        for jid, state in _jobs.items()
        if (now - state.created_at > _JOB_TTL_SECONDS)
        and state.status in (JobStatus.COMPLETED, JobStatus.FAILED)
    ]
    for jid in expired:
        _jobs.pop(jid, None)
        _job_events.pop(jid, None)


# --- Request / Response models ---


class ResearchRequest(BaseModel):
    query: str
    depth: int = Field(default=2, ge=1, le=3)
    breadth: int = Field(default=4, ge=2, le=6)
    model: str | None = None
    search_backend: str = "tavily"
    output_format: str = "markdown"


class JobResponse(BaseModel):
    job_id: str
    status: str
    message: str = ""


class JobStatusResponse(BaseModel):
    job_id: str
    status: str
    query: str = ""
    report: dict[str, Any] | None = None
    events: list[dict[str, Any]] = Field(default_factory=list)
    error: str | None = None


class FollowUpRequest(BaseModel):
    question: str
    depth: int = Field(default=1, ge=1, le=3)


# --- Background job runner ---


async def _run_job(job_id: str) -> None:
    """Run a research job in the background."""
    state = _jobs[job_id]
    queue = _job_events[job_id]
    state.status = JobStatus.RUNNING

    try:
        orchestrator = Orchestrator(state.config)
        async for event in orchestrator.run_stream(state.query):
            event_dict = {
                "type": event.type.value,
                "agent": event.agent,
                "message": event.message,
                "data": event.data,
            }
            state.events.append(event_dict)
            await queue.put(event_dict)

            if event.type == EventType.REPORT:
                state.report = Report.model_validate(event.data["report"])

        state.status = JobStatus.COMPLETED
    except Exception as e:
        state.status = JobStatus.FAILED
        state.error = str(e)
        await queue.put({"type": "error", "message": str(e)})
    finally:
        await queue.put(None)  # Signal completion


# --- REST Endpoints ---


@app.post("/api/research", response_model=JobResponse)
async def start_research(
    request: ResearchRequest,
    _auth: None = Depends(verify_auth),
) -> JobResponse:
    """Start a new research job. Returns a job_id for polling or WebSocket."""
    # Rate limiting: clean up old jobs and check limits
    _cleanup_expired_jobs()
    active = sum(1 for j in _jobs.values() if j.status in (JobStatus.PENDING, JobStatus.RUNNING))
    if active >= _MAX_CONCURRENT_JOBS:
        raise HTTPException(429, "Too many concurrent research jobs. Try again later.")
    if len(_jobs) >= _MAX_TOTAL_JOBS:
        raise HTTPException(429, "Job queue full. Try again later.")

    # Validate query length
    if len(request.query) > 10_000:
        raise HTTPException(400, "Query too long (max 10,000 characters)")
    if not request.query.strip():
        raise HTTPException(400, "Query cannot be empty")

    job_id = uuid.uuid4().hex[:12]
    state = JobState()
    state.query = request.query
    state.config = ResearchConfig(
        search_backend=request.search_backend,
        max_depth=request.depth,
        default_breadth=request.breadth,
        max_breadth=request.breadth,
        output_format=request.output_format,
    )
    if request.model:
        state.config.models.strong = request.model

    _jobs[job_id] = state
    _job_events[job_id] = asyncio.Queue()

    asyncio.create_task(_run_job(job_id))

    return JobResponse(
        job_id=job_id,
        status="pending",
        message="Research job started",
    )


@app.get("/api/research/{job_id}", response_model=JobStatusResponse)
async def get_research_status(
    job_id: str,
    _auth: None = Depends(verify_auth),
) -> JobStatusResponse:
    """Poll the status of a research job."""
    if job_id not in _jobs:
        return JobStatusResponse(
            job_id=job_id,
            status="not_found",
            error="Job not found",
        )

    state = _jobs[job_id]
    return JobStatusResponse(
        job_id=job_id,
        status=state.status.value,
        query=state.query,
        report=state.report.model_dump() if state.report else None,
        events=state.events,
        error=state.error,
    )


@app.post("/api/research/{job_id}/followup", response_model=JobResponse)
async def follow_up_research(
    job_id: str,
    request: FollowUpRequest,
    _auth: None = Depends(verify_auth),
) -> JobResponse:
    """Start a follow-up research job building on a previous session."""
    if job_id not in _jobs:
        return JobResponse(job_id=job_id, status="error", message="Original job not found")

    original = _jobs[job_id]
    new_query = f"Follow-up on '{original.query}': {request.question}"

    new_job_id = uuid.uuid4().hex[:12]
    state = JobState()
    state.query = new_query
    state.config = ResearchConfig(
        search_backend=original.config.search_backend,
        max_depth=request.depth,
        default_breadth=original.config.default_breadth,
        max_breadth=original.config.max_breadth,
    )
    state.config.models = original.config.models

    _jobs[new_job_id] = state
    _job_events[new_job_id] = asyncio.Queue()

    asyncio.create_task(_run_job(new_job_id))

    return JobResponse(
        job_id=new_job_id,
        status="pending",
        message=f"Follow-up research started (parent: {job_id})",
    )


# --- WebSocket Endpoint ---


@app.websocket("/ws/research/{job_id}")
async def websocket_research(websocket: WebSocket, job_id: str) -> None:
    """Stream research events in real-time via WebSocket."""
    # Verify auth via query param token if DRA_API_KEY is set
    if _api_key:
        token = websocket.query_params.get("token", "")
        if not secrets.compare_digest(token, _api_key):
            await websocket.close(code=4001, reason="Unauthorized")
            return

    await websocket.accept()

    if job_id not in _jobs:
        await websocket.send_json({"type": "error", "message": "Job not found"})
        await websocket.close()
        return

    queue = _job_events[job_id]

    try:
        while True:
            event = await queue.get()
            if event is None:
                await websocket.send_json({"type": "done", "message": "Research complete"})
                break
            await websocket.send_json(event)
    except WebSocketDisconnect:
        pass
    finally:
        await websocket.close()


# --- Health check ---


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "service": "deep-research-agents"}


def create_app() -> FastAPI:
    """Factory function for the FastAPI app."""
    return app
