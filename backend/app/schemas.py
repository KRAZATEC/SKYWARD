"""Pydantic request and response schemas for the initial API."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from .simulation.engine import ScenarioName


class MonitoringSessionCreate(BaseModel):
    """Validated request body for creating a monitoring session."""

    name: str = Field(min_length=1, max_length=120)
    property_name: str = Field(default="Main Property", min_length=1, max_length=160)


class MonitoringSessionRead(BaseModel):
    """Serialized monitoring-session record."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    property_name: str
    status: Literal["idle", "active", "stopped", "error"]
    started_at: datetime | None
    ended_at: datetime | None
    created_at: datetime
    updated_at: datetime


class HealthResponse(BaseModel):
    """Application readiness status."""

    status: Literal["ok"]
    service: str
    ai_mode: Literal["groq", "demo"]


class DetectedObjectRead(BaseModel):
    """Object observed in a frame."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    object_type: str
    identity: str | None
    confidence: float | None
    zone: str | None


class FrameRead(BaseModel):
    """Frame observation with indexed context."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    session_id: str
    timestamp: datetime
    description: str
    zone: str | None
    latitude: float | None
    longitude: float | None
    telemetry_snapshot: dict[str, object] | None
    ai_summary: str | None
    detected_objects: list[DetectedObjectRead]
    event_references: list[str] = Field(default_factory=list)


class AlertRead(BaseModel):
    """Explainable alert record."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    session_id: str
    severity: str
    rule_triggered: str
    supporting_evidence: dict[str, object]
    timestamp: datetime
    related_frame_ids: list[str]
    confidence: float
    recommended_action: str
    status: str


class TelemetryRead(BaseModel):
    """Telemetry record attached to a simulated frame."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    session_id: str
    frame_id: str | None
    timestamp: datetime
    latitude: float | None
    longitude: float | None
    altitude_m: float | None
    speed_mps: float | None
    operational_status: str | None


class SimulationStartRequest(BaseModel):
    """Start a named reproducible scenario for an existing session."""

    session_id: str
    scenario: ScenarioName
    interval_seconds: float = Field(default=2.0, ge=0.1, le=60)
    tick_limit: int = Field(default=100, ge=1, le=1000)


class SimulationStateResponse(BaseModel):
    """Simulation lifecycle status."""

    session_id: str
    status: Literal["active", "stopped", "error"]
    scenario: ScenarioName | None = None
    ticks_processed: int = 0


class SimulationStopRequest(BaseModel):
    """Stop a simulation by its monitoring session ID."""

    session_id: str


class AnalyticsOverview(BaseModel):
    """Compact monitoring summary for the command-center dashboard."""

    active_sessions: int
    total_sessions: int
    total_frames: int
    open_alerts: int
    severity_counts: dict[str, int]
    latest_frames: list[FrameRead]
    latest_alerts: list[AlertRead]
    latest_telemetry: list[TelemetryRead]
    ai_mode: Literal["groq", "demo"]


class ChatRequest(BaseModel):
    """Natural-language analyst question, optionally scoped to a session."""

    question: str = Field(min_length=1, max_length=2000)
    session_id: str | None = None


class ChatResponse(BaseModel):
    """Analyst answer with explicit source references and operating mode."""

    answer: str
    source_frame_ids: list[str] = Field(default_factory=list)
    source_alert_ids: list[str] = Field(default_factory=list)
    ai_mode: Literal["groq", "demo"]
