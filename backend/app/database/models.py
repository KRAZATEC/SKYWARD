"""SQLAlchemy models for monitoring sessions and observed security data."""

from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from sqlalchemy import Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.dialects.sqlite import JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base
from .types import UTCDateTime


def utc_now() -> datetime:
    """Return a timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc)


def new_id() -> str:
    """Generate a URL-safe unique entity identifier."""
    return str(uuid4())


class MonitoringSession(Base):
    """A logical monitoring run for one property."""

    __tablename__ = "monitoring_sessions"
    __table_args__ = (Index("ix_monitoring_sessions_status_created", "status", "created_at"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    property_name: Mapped[str] = mapped_column(String(160), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="idle")
    started_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    ended_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    created_at: Mapped[datetime] = mapped_column(
        UTCDateTime(), nullable=False, default=utc_now
    )
    updated_at: Mapped[datetime] = mapped_column(
        UTCDateTime(), nullable=False, default=utc_now, onupdate=utc_now
    )

    frames: Mapped[list["VideoFrame"]] = relationship(back_populates="session")
    tracked_entities: Mapped[list["TrackedEntity"]] = relationship(back_populates="session")
    security_events: Mapped[list["SecurityEvent"]] = relationship(back_populates="session")
    alerts: Mapped[list["Alert"]] = relationship(back_populates="session")
    telemetry_records: Mapped[list["TelemetryRecord"]] = relationship(back_populates="session")


class VideoFrame(Base):
    """Timestamped observation and the telemetry captured with it."""

    __tablename__ = "video_frames"
    __table_args__ = (
        Index("ix_video_frames_session_timestamp", "session_id", "timestamp"),
        Index("ix_video_frames_location", "latitude", "longitude"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    session_id: Mapped[str] = mapped_column(
        ForeignKey("monitoring_sessions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    timestamp: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, index=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    zone: Mapped[str | None] = mapped_column(String(120), index=True)
    latitude: Mapped[float | None] = mapped_column(Float)
    longitude: Mapped[float | None] = mapped_column(Float)
    telemetry_snapshot: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    ai_summary: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utc_now)

    session: Mapped[MonitoringSession] = relationship(back_populates="frames")
    detected_objects: Mapped[list["DetectedObject"]] = relationship(back_populates="frame")
    security_events: Mapped[list["SecurityEvent"]] = relationship(back_populates="frame")
    telemetry_records: Mapped[list["TelemetryRecord"]] = relationship(back_populates="frame")


class TrackedEntity(Base):
    """An entity identity maintained across observations within a session."""

    __tablename__ = "tracked_entities"
    __table_args__ = (Index("ix_tracked_entities_session_type", "session_id", "entity_type"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    session_id: Mapped[str] = mapped_column(
        ForeignKey("monitoring_sessions.id", ondelete="CASCADE"), nullable=False
    )
    entity_type: Mapped[str] = mapped_column(String(48), nullable=False)
    identity: Mapped[str | None] = mapped_column(String(120))
    first_seen_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)
    last_seen_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)
    observation_count: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    attributes: Mapped[dict[str, Any] | None] = mapped_column(JSON)

    session: Mapped[MonitoringSession] = relationship(back_populates="tracked_entities")
    detected_objects: Mapped[list["DetectedObject"]] = relationship(back_populates="tracked_entity")


class DetectedObject(Base):
    """An object observation associated with a frame and optional track."""

    __tablename__ = "detected_objects"
    __table_args__ = (Index("ix_detected_objects_type_identity", "object_type", "identity"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    frame_id: Mapped[str] = mapped_column(
        ForeignKey("video_frames.id", ondelete="CASCADE"), nullable=False, index=True
    )
    tracked_entity_id: Mapped[str | None] = mapped_column(
        ForeignKey("tracked_entities.id", ondelete="SET NULL"), index=True
    )
    object_type: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    identity: Mapped[str | None] = mapped_column(String(120))
    confidence: Mapped[float | None] = mapped_column(Float)
    zone: Mapped[str | None] = mapped_column(String(120), index=True)
    attributes: Mapped[dict[str, Any] | None] = mapped_column(JSON)

    frame: Mapped[VideoFrame] = relationship(back_populates="detected_objects")
    tracked_entity: Mapped[TrackedEntity | None] = relationship(back_populates="detected_objects")


class SecurityEvent(Base):
    """A correlated security-relevant event with structured evidence."""

    __tablename__ = "security_events"
    __table_args__ = (
        Index("ix_security_events_session_type_timestamp", "session_id", "event_type", "timestamp"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    session_id: Mapped[str] = mapped_column(
        ForeignKey("monitoring_sessions.id", ondelete="CASCADE"), nullable=False
    )
    frame_id: Mapped[str | None] = mapped_column(
        ForeignKey("video_frames.id", ondelete="SET NULL"), index=True
    )
    event_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    severity: Mapped[str] = mapped_column(String(24), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    timestamp: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, index=True)
    evidence: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="open")

    session: Mapped[MonitoringSession] = relationship(back_populates="security_events")
    frame: Mapped[VideoFrame | None] = relationship(back_populates="security_events")
    alerts: Mapped[list["Alert"]] = relationship(back_populates="security_event")


class Alert(Base):
    """Explainable alert generated from deterministic evidence."""

    __tablename__ = "alerts"
    __table_args__ = (
        Index("ix_alerts_session_status_timestamp", "session_id", "status", "timestamp"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    session_id: Mapped[str] = mapped_column(
        ForeignKey("monitoring_sessions.id", ondelete="CASCADE"), nullable=False
    )
    security_event_id: Mapped[str | None] = mapped_column(
        ForeignKey("security_events.id", ondelete="SET NULL"), index=True
    )
    severity: Mapped[str] = mapped_column(String(24), nullable=False, index=True)
    rule_triggered: Mapped[str] = mapped_column(String(80), nullable=False)
    supporting_evidence: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    timestamp: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, index=True)
    related_frame_ids: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    recommended_action: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="open")

    session: Mapped[MonitoringSession] = relationship(back_populates="alerts")
    security_event: Mapped[SecurityEvent | None] = relationship(back_populates="alerts")


class TelemetryRecord(Base):
    """Timestamped drone telemetry associated with a monitoring session."""

    __tablename__ = "telemetry_records"
    __table_args__ = (Index("ix_telemetry_session_timestamp", "session_id", "timestamp"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    session_id: Mapped[str] = mapped_column(
        ForeignKey("monitoring_sessions.id", ondelete="CASCADE"), nullable=False
    )
    frame_id: Mapped[str | None] = mapped_column(
        ForeignKey("video_frames.id", ondelete="SET NULL"), index=True
    )
    timestamp: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, index=True)
    latitude: Mapped[float | None] = mapped_column(Float)
    longitude: Mapped[float | None] = mapped_column(Float)
    altitude_m: Mapped[float | None] = mapped_column(Float)
    speed_mps: Mapped[float | None] = mapped_column(Float)
    operational_status: Mapped[str | None] = mapped_column(String(32))
    extra_data: Mapped[dict[str, Any] | None] = mapped_column(JSON)

    session: Mapped[MonitoringSession] = relationship(back_populates="telemetry_records")
    frame: Mapped[VideoFrame | None] = relationship(back_populates="telemetry_records")
