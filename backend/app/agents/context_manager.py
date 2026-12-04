"""Per-entity temporal context accumulated across observation frames."""

from dataclasses import dataclass
from datetime import datetime
from math import asin, cos, radians, sin, sqrt
from types import MappingProxyType
from typing import Mapping

from ..simulation.observation import DetectedObject, Observation

_ALTITUDE_ANOMALY_LIMIT_M = 120.0
_ANOMALOUS_STATUSES = {"anomaly", "telemetry_anomaly", "fault", "invalid"}
_LOITER_SPEED_LIMIT_MPS = 1.5
_LOITER_DISTANCE_LIMIT_M = 8.0
_MAX_RETAINED_FRAME_IDS = 128


@dataclass(frozen=True)
class EntityContext:
    """Current and accumulated evidence for one stable entity ID."""

    entity_id: str
    object_type: str
    identity: str | None
    appearances: int
    consecutive_observations: int
    restricted_zone_observations: int
    loitering_observations: int
    altitude_anomaly_observations: int
    telemetry_anomaly_observations: int
    dwell_seconds: float
    total_dwell_seconds: float
    first_seen_at: datetime
    last_seen_at: datetime
    last_frame_id: str
    frame_ids: tuple[str, ...]
    zone: str | None
    speed_mps: float | None
    altitude_m: float | None
    is_present: bool


@dataclass(frozen=True)
class ContextSnapshot:
    """Immutable view of entity state after processing a single frame."""

    frame_id: str
    timestamp: datetime
    entities: Mapping[str, EntityContext]
    current_entity_ids: frozenset[str]

    def for_entity(self, entity_id: str) -> EntityContext | None:
        """Return the accumulated state for an entity, if it has been seen."""
        return self.entities.get(entity_id)


def _distance_meters(
    latitude_a: float,
    longitude_a: float,
    latitude_b: float,
    longitude_b: float,
) -> float:
    """Compute approximate great-circle distance for adjacent GPS samples."""
    lat_a, lat_b = radians(latitude_a), radians(latitude_b)
    delta_lat = lat_b - lat_a
    delta_lon = radians(longitude_b - longitude_a)
    haversine = (
        sin(delta_lat / 2) ** 2
        + cos(lat_a) * cos(lat_b) * sin(delta_lon / 2) ** 2
    )
    return 6_371_000 * 2 * asin(sqrt(min(1.0, haversine)))


class ContextManager:
    """Track dwell, appearances, and frame-to-frame evidence per entity.

    Call ``update(observation, frame_id)`` exactly once per persisted frame.
    The returned snapshot is a stable read-only input for deterministic alert
    rules; a missing entity breaks consecutive streaks but preserves history.
    """

    def __init__(self) -> None:
        self._entities: dict[str, EntityContext] = {}
        self._snapshot: ContextSnapshot | None = None
        self._positions: dict[str, tuple[float, float]] = {}

    @property
    def snapshot(self) -> ContextSnapshot | None:
        """Return the latest context snapshot, or ``None`` before first update."""
        return self._snapshot

    def update(self, observation: Observation, frame_id: str) -> ContextSnapshot:
        """Accumulate one frame and return an immutable snapshot of all entities."""
        if not frame_id:
            raise ValueError("frame_id must not be blank")
        if self._snapshot is not None:
            if observation.timestamp < self._snapshot.timestamp:
                raise ValueError("observations must be supplied in timestamp order")
            if frame_id == self._snapshot.frame_id:
                return self._snapshot

        detections = {item.entity_id: item for item in observation.detected_objects}
        current_ids = frozenset(detections)
        for entity_id, previous in tuple(self._entities.items()):
            if entity_id not in current_ids and previous.is_present:
                self._entities[entity_id] = EntityContext(
                    **{
                        **previous.__dict__,
                        "consecutive_observations": 0,
                        "restricted_zone_observations": 0,
                        "loitering_observations": 0,
                        "altitude_anomaly_observations": 0,
                        "telemetry_anomaly_observations": 0,
                        "dwell_seconds": 0.0,
                        "is_present": False,
                    }
                )

        for detection in detections.values():
            previous = self._entities.get(detection.entity_id)
            delta = (
                max(0.0, (observation.timestamp - previous.last_seen_at).total_seconds())
                if previous is not None and previous.is_present
                else 0.0
            )
            contiguous = (
                previous is not None
                and previous.is_present
                and delta <= 60.0
            )
            consecutive = previous.consecutive_observations + 1 if contiguous else 1
            dwell = previous.dwell_seconds + delta if contiguous and previous else 0.0
            total_dwell = (previous.total_dwell_seconds if previous else 0.0) + delta
            restricted = bool(
                detection.zone and "restricted" in detection.zone.casefold()
            )
            previous_restricted = bool(
                previous
                and previous.zone
                and "restricted" in previous.zone.casefold()
                and previous.zone == detection.zone
            )
            restricted_streak = (
                previous.restricted_zone_observations + 1
                if contiguous and restricted and previous_restricted and previous
                else (1 if restricted else 0)
            )
            last_position = self._positions.get(detection.entity_id)
            near_previous = (
                _distance_meters(
                    observation.latitude,
                    observation.longitude,
                    last_position[0],
                    last_position[1],
                )
                <= _LOITER_DISTANCE_LIMIT_M
                if last_position is not None
                else True
            )
            object_speed = detection.attributes.get("speed_mps")
            is_slow = isinstance(object_speed, (int, float)) and (
                object_speed <= _LOITER_SPEED_LIMIT_MPS
            )
            loitering_streak = (
                previous.loitering_observations + 1
                if contiguous and is_slow and near_previous and previous
                else (1 if is_slow else 0)
            )
            altitude_anomaly = (
                observation.altitude_m is not None
                and (observation.altitude_m < 0 or observation.altitude_m > _ALTITUDE_ANOMALY_LIMIT_M)
            )
            altitude_streak = (
                previous.altitude_anomaly_observations + 1
                if contiguous and altitude_anomaly and previous
                else (1 if altitude_anomaly else 0)
            )
            status_anomaly = observation.operational_status.casefold() in _ANOMALOUS_STATUSES
            telemetry_streak = (
                previous.telemetry_anomaly_observations + 1
                if contiguous and (altitude_anomaly or status_anomaly) and previous
                else (1 if altitude_anomaly or status_anomaly else 0)
            )
            frame_ids = (previous.frame_ids if previous else ()) + (frame_id,)
            self._entities[detection.entity_id] = EntityContext(
                entity_id=detection.entity_id,
                object_type=detection.object_type,
                identity=detection.identity,
                appearances=(previous.appearances if previous else 0) + 1,
                consecutive_observations=consecutive,
                restricted_zone_observations=restricted_streak,
                loitering_observations=loitering_streak,
                altitude_anomaly_observations=altitude_streak,
                telemetry_anomaly_observations=telemetry_streak,
                dwell_seconds=dwell,
                total_dwell_seconds=total_dwell,
                first_seen_at=previous.first_seen_at if previous else observation.timestamp,
                last_seen_at=observation.timestamp,
                last_frame_id=frame_id,
                frame_ids=frame_ids[-_MAX_RETAINED_FRAME_IDS:],
                zone=detection.zone or observation.zone,
                speed_mps=(
                    float(object_speed)
                    if isinstance(object_speed, (int, float))
                    else observation.speed_mps
                ),
                altitude_m=observation.altitude_m,
                is_present=True,
            )
            self._positions[detection.entity_id] = (
                observation.latitude,
                observation.longitude,
            )

        self._snapshot = ContextSnapshot(
            frame_id=frame_id,
            timestamp=observation.timestamp,
            entities=MappingProxyType(dict(self._entities)),
            current_entity_ids=current_ids,
        )
        return self._snapshot

__all__ = ["ContextManager", "ContextSnapshot", "EntityContext"]
