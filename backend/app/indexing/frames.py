"""Structured SQLAlchemy retrieval for indexed monitoring frames."""

from datetime import datetime

from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from ..database.models import DetectedObject, SecurityEvent, VideoFrame


class FrameIndexer:
    """Query persisted frames using explicit time, object, location, and event filters."""

    @staticmethod
    def query(
        db: Session,
        *,
        session_id: str | None = None,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
        object_type: str | None = None,
        identity: str | None = None,
        location: str | None = None,
        event_type: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[VideoFrame]:
        """Return matching frames without using a language model for retrieval."""
        statement = (
            select(VideoFrame)
            .options(
                selectinload(VideoFrame.detected_objects),
                selectinload(VideoFrame.security_events),
            )
            .order_by(VideoFrame.timestamp.desc(), VideoFrame.id)
            .offset(offset)
            .limit(limit)
        )
        if session_id:
            statement = statement.where(VideoFrame.session_id == session_id)
        if start_time:
            statement = statement.where(VideoFrame.timestamp >= start_time)
        if end_time:
            statement = statement.where(VideoFrame.timestamp <= end_time)
        if object_type or identity:
            object_filters = []
            if object_type:
                object_filters.append(DetectedObject.object_type == object_type)
            if identity:
                object_filters.append(DetectedObject.identity.ilike(f"%{identity}%"))
            matching_ids = select(DetectedObject.frame_id).where(*object_filters)
            statement = statement.where(VideoFrame.id.in_(matching_ids))
        if location:
            location_pattern = f"%{location}%"
            matching_object_ids = select(DetectedObject.frame_id).where(
                DetectedObject.zone.ilike(location_pattern)
            )
            statement = statement.where(
                or_(
                    VideoFrame.zone.ilike(location_pattern),
                    VideoFrame.id.in_(matching_object_ids),
                )
            )
        if event_type:
            matching_event_ids = select(SecurityEvent.frame_id).where(
                SecurityEvent.event_type.ilike(f"%{event_type}%")
            )
            statement = statement.where(VideoFrame.id.in_(matching_event_ids))
        return list(db.scalars(statement).all())


__all__ = ["FrameIndexer"]
