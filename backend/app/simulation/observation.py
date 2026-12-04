"""Typed, dependency-light observation values shared by domain components."""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


@dataclass(frozen=True)
class GPSPosition:
    """A WGS84 position in decimal degrees."""

    latitude: float
    longitude: float

    def __post_init__(self) -> None:
        if not -90 <= self.latitude <= 90:
            raise ValueError("latitude must be between -90 and 90 degrees")
        if not -180 <= self.longitude <= 180:
            raise ValueError("longitude must be between -180 and 180 degrees")


@dataclass(frozen=True)
class DetectedObject:
    """An object detection with a stable tracking ID across simulation ticks."""

    entity_id: str
    object_type: str
    identity: str | None = None
    confidence: float = 0.9
    zone: str | None = None
    attributes: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.entity_id:
            raise ValueError("entity_id must not be blank")
        if not self.object_type:
            raise ValueError("object_type must not be blank")
        if not 0 <= self.confidence <= 1:
            raise ValueError("confidence must be between 0 and 1")


@dataclass(frozen=True)
class Observation:
    """One timestamped frame, its telemetry, and zero or more detections."""

    timestamp: datetime
    gps: GPSPosition
    altitude_m: float | None
    speed_mps: float | None
    operational_status: str
    detected_objects: tuple[DetectedObject, ...] = ()
    zone: str | None = None
    description: str = ""

    def __post_init__(self) -> None:
        timestamp = self.timestamp
        if timestamp.tzinfo is None or timestamp.utcoffset() is None:
            raise ValueError("timestamp must be timezone-aware")
        object.__setattr__(self, "timestamp", timestamp.astimezone(timezone.utc))
        object.__setattr__(self, "detected_objects", tuple(self.detected_objects))
        if self.speed_mps is not None and self.speed_mps < 0:
            raise ValueError("speed_mps must not be negative")

    @property
    def latitude(self) -> float:
        """Return latitude directly for convenient ORM frame construction."""
        return self.gps.latitude

    @property
    def longitude(self) -> float:
        """Return longitude directly for convenient ORM frame construction."""
        return self.gps.longitude


__all__ = ["DetectedObject", "GPSPosition", "Observation"]
