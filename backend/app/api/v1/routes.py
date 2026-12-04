"""Initial health and monitoring-session endpoints."""

import logging
from datetime import datetime

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    Request,
    WebSocket,
    WebSocketDisconnect,
    status,
)
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ...agents.analyst import SecurityAnalystAgent
from ...database.models import (
    Alert,
    MonitoringSession,
    TelemetryRecord,
    VideoFrame,
)
from ...database.session import get_db
from ...errors import ApplicationError
from ...indexing.frames import FrameIndexer
from ...schemas import (
    AlertRead,
    AnalyticsOverview,
    ChatRequest,
    ChatResponse,
    FrameRead,
    HealthResponse,
    MonitoringSessionCreate,
    MonitoringSessionRead,
    SimulationStartRequest,
    SimulationStateResponse,
    SimulationStopRequest,
    TelemetryRead,
)
from ...services.ai_provider import AIProviderError
from ...services.simulation_manager import SimulationConflict, SimulationNotFound

router = APIRouter()
logger = logging.getLogger(__name__)


@router.get("/health", response_model=HealthResponse)
def health(request: Request) -> HealthResponse:
    """Report that the API process is responsive and indicate AI mode."""
    return HealthResponse(
        status="ok",
        service=request.app.title,
        ai_mode="groq" if request.app.state.settings.groq_api_key else "demo",
    )


@router.get("/sessions", response_model=list[MonitoringSessionRead])
def list_sessions(
    db: Session = Depends(get_db),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> list[MonitoringSession]:
    """Return monitoring sessions in most-recently-created order."""
    statement = (
        select(MonitoringSession)
        .order_by(MonitoringSession.created_at.desc(), MonitoringSession.id)
        .offset(offset)
        .limit(limit)
    )
    return list(db.scalars(statement).all())


@router.post(
    "/sessions",
    response_model=MonitoringSessionRead,
    status_code=status.HTTP_201_CREATED,
)
def create_session(
    payload: MonitoringSessionCreate,
    db: Session = Depends(get_db),
) -> MonitoringSession:
    """Create an idle monitoring session."""
    session = MonitoringSession(
        name=payload.name.strip(),
        property_name=payload.property_name.strip(),
        status="idle",
    )
    if not session.name or not session.property_name:
        raise ApplicationError("Session and property names must not be blank.")
    db.add(session)
    db.commit()
    db.refresh(session)
    logger.info("Created monitoring session %s", session.id)
    return session


def _frame_response(frame: VideoFrame) -> FrameRead:
    """Serialize a frame with its indexed detections and linked event IDs."""
    return FrameRead(
        id=frame.id,
        session_id=frame.session_id,
        timestamp=frame.timestamp,
        description=frame.description,
        zone=frame.zone,
        latitude=frame.latitude,
        longitude=frame.longitude,
        telemetry_snapshot=frame.telemetry_snapshot,
        ai_summary=frame.ai_summary,
        detected_objects=frame.detected_objects,
        event_references=[event.id for event in frame.security_events],
    )


@router.get("/frames", response_model=list[FrameRead])
def list_frames(
    db: Session = Depends(get_db),
    session_id: str | None = None,
    start_time: datetime | None = None,
    end_time: datetime | None = None,
    object_type: str | None = None,
    identity: str | None = None,
    location: str | None = None,
    event_type: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> list[FrameRead]:
    """Query frame history using structured timestamp/object/location/event filters."""
    if start_time and end_time and start_time > end_time:
        raise HTTPException(
            status_code=422,
            detail="start_time must not be after end_time",
        )
    frames = FrameIndexer.query(
        db,
        session_id=session_id,
        start_time=start_time,
        end_time=end_time,
        object_type=object_type,
        identity=identity,
        location=location,
        event_type=event_type,
        limit=limit,
        offset=offset,
    )
    return [_frame_response(frame) for frame in frames]


@router.get("/alerts", response_model=list[AlertRead])
def list_alerts(
    db: Session = Depends(get_db),
    session_id: str | None = None,
    severity: str | None = None,
    alert_status: str | None = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> list[Alert]:
    """Return alert evidence in reverse chronological order."""
    statement = (
        select(Alert)
        .order_by(Alert.timestamp.desc(), Alert.id)
        .offset(offset)
        .limit(limit)
    )
    if session_id:
        statement = statement.where(Alert.session_id == session_id)
    if severity:
        statement = statement.where(Alert.severity == severity)
    if alert_status:
        statement = statement.where(Alert.status == alert_status)
    return list(db.scalars(statement).all())


@router.get("/telemetry", response_model=list[TelemetryRead])
def list_telemetry(
    db: Session = Depends(get_db),
    session_id: str | None = None,
    start_time: datetime | None = None,
    end_time: datetime | None = None,
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
) -> list[TelemetryRecord]:
    """Return timestamped telemetry for monitoring history."""
    statement = (
        select(TelemetryRecord)
        .order_by(TelemetryRecord.timestamp.desc(), TelemetryRecord.id)
        .offset(offset)
        .limit(limit)
    )
    if session_id:
        statement = statement.where(TelemetryRecord.session_id == session_id)
    if start_time:
        statement = statement.where(TelemetryRecord.timestamp >= start_time)
    if end_time:
        statement = statement.where(TelemetryRecord.timestamp <= end_time)
    if start_time and end_time and start_time > end_time:
        raise HTTPException(
            status_code=422,
            detail="start_time must not be after end_time",
        )
    return list(db.scalars(statement).all())


@router.get("/analytics/overview", response_model=AnalyticsOverview)
def analytics_overview(
    request: Request,
    db: Session = Depends(get_db),
) -> AnalyticsOverview:
    """Aggregate current monitoring counts and recent evidence for the dashboard."""
    active_sessions = db.scalar(
        select(func.count())
        .select_from(MonitoringSession)
        .where(MonitoringSession.status == "active")
    ) or 0
    total_sessions = db.scalar(
        select(func.count()).select_from(MonitoringSession)
    ) or 0
    total_frames = db.scalar(select(func.count()).select_from(VideoFrame)) or 0
    open_alerts = db.scalar(
        select(func.count())
        .select_from(Alert)
        .where(Alert.status == "open")
    ) or 0
    severity_rows = db.execute(
        select(Alert.severity, func.count())
        .where(Alert.status == "open")
        .group_by(Alert.severity)
    ).all()
    latest_frames = FrameIndexer.query(db, limit=5)
    latest_alerts = list(
        db.scalars(
            select(Alert)
            .where(Alert.status == "open")
            .order_by(Alert.timestamp.desc())
            .limit(5)
        ).all()
    )
    latest_telemetry = list(
        db.scalars(
            select(TelemetryRecord)
            .order_by(TelemetryRecord.timestamp.desc())
            .limit(12)
        ).all()
    )
    return AnalyticsOverview(
        active_sessions=active_sessions,
        total_sessions=total_sessions,
        total_frames=total_frames,
        open_alerts=open_alerts,
        severity_counts={severity: count for severity, count in severity_rows},
        latest_frames=[_frame_response(frame) for frame in latest_frames],
        latest_alerts=latest_alerts,
        latest_telemetry=latest_telemetry,
        ai_mode="groq" if request.app.state.settings.groq_api_key else "demo",
    )


@router.post(
    "/simulation/start",
    response_model=SimulationStateResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def start_simulation(
    payload: SimulationStartRequest,
    request: Request,
) -> SimulationStateResponse:
    """Start a bounded simulation scenario for an existing session."""
    try:
        state = await request.app.state.simulation_manager.start(
            session_id=payload.session_id,
            scenario=payload.scenario,
            interval_seconds=payload.interval_seconds,
            tick_limit=payload.tick_limit,
        )
    except SimulationNotFound as exc:
        raise ApplicationError(str(exc), status_code=404) from exc
    except SimulationConflict as exc:
        raise ApplicationError(str(exc), status_code=409) from exc
    return SimulationStateResponse(**state)


@router.post("/simulation/stop", response_model=SimulationStateResponse)
async def stop_simulation(
    payload: SimulationStopRequest,
    request: Request,
) -> SimulationStateResponse:
    """Stop a running simulation while retaining already persisted observations."""
    try:
        state = await request.app.state.simulation_manager.stop(payload.session_id)
    except SimulationNotFound as exc:
        raise ApplicationError(str(exc), status_code=404) from exc
    return SimulationStateResponse(**state)


@router.post("/chat", response_model=ChatResponse)
async def analyst_chat(
    payload: ChatRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> ChatResponse:
    """Answer history questions from structured records, optionally with Groq."""
    question = payload.question.strip()
    if not question:
        raise ApplicationError("Question must not be blank.")
    try:
        result = await SecurityAnalystAgent(request.app.state.settings).answer(
            db,
            question,
            payload.session_id,
        )
    except AIProviderError as exc:
        logger.exception("Analyst provider failed")
        raise ApplicationError(
            "The analyst provider could not produce a validated answer.",
            status_code=503,
        ) from exc
    return ChatResponse(**result.model_dump())


@router.websocket("/ws/monitoring")
async def monitoring_updates(
    websocket: WebSocket,
    session_id: str | None = None,
) -> None:
    """Stream persisted monitoring updates to all or one session's subscribers."""
    manager = websocket.app.state.connection_manager
    await manager.connect(websocket, session_id)
    try:
        await websocket.send_json({"type": "connected", "session_id": session_id})
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        manager.disconnect(websocket)
