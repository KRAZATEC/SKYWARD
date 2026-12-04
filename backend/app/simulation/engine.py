"""Deterministic generation of reproducible monitoring observations."""

import random
from datetime import datetime, timezone
from typing import Literal

from .observation import DetectedObject, GPSPosition, Observation

ScenarioName = Literal[
    "normal",
    "person_passing",
    "loitering",
    "repeated_vehicle",
    "restricted_entry",
    "telemetry_anomaly",
]

_SCENARIOS = {
    "normal",
    "person_passing",
    "loitering",
    "repeated_vehicle",
    "restricted_entry",
    "telemetry_anomaly",
}


class SimulationEngine:
    """Generate the same observation for a seed, scenario, tick, and timestamp.

    ``next_observation`` is stateless with respect to tick order: replaying a
    tick or requesting ticks out of order produces identical scenario data.
    Entity IDs are fixed per scenario so consumers can correlate frames.
    """

    def __init__(self, seed: int = 42) -> None:
        self.seed = seed

    def next_observation(
        self,
        scenario: ScenarioName | str,
        tick_index: int,
        timestamp: datetime,
    ) -> Observation:
        """Return one deterministic observation for a named scenario and tick."""
        if scenario not in _SCENARIOS:
            raise ValueError(f"unknown scenario: {scenario!r}")
        if tick_index < 0:
            raise ValueError("tick_index must not be negative")
        if timestamp.tzinfo is None or timestamp.utcoffset() is None:
            raise ValueError("timestamp must be timezone-aware")

        rng = random.Random(f"{self.seed}:{scenario}:{tick_index}")
        base_latitude, base_longitude = 37.4219, -122.0840
        jitter = rng.uniform(-0.000002, 0.000002)
        detected: DetectedObject | None
        zone: str
        altitude = 24.0 + rng.uniform(-0.5, 0.5)
        speed = 8.0 + rng.uniform(-0.4, 0.4)
        status = "operational"

        if scenario == "normal":
            entity_id, object_type, identity = "normal-vehicle-001", "vehicle", "CAR-104"
            zone, description = "perimeter", "Routine perimeter monitoring; no concerning activity."
            base_longitude += tick_index * 0.00008
            detected = None
        elif scenario == "person_passing":
            entity_id, object_type, identity = "passing-person-001", "person", None
            zone, description = "west_gate", "Person passing through the west gate area."
            base_longitude += tick_index * 0.00006
            detected = DetectedObject(
                entity_id=entity_id,
                object_type=object_type,
                identity=identity,
                confidence=0.88 + rng.uniform(0.0, 0.1),
                zone=zone,
                attributes={"scenario": scenario, "speed_mps": 2.2},
            )
        elif scenario == "loitering":
            entity_id, object_type, identity = "loitering-person-001", "person", None
            zone, description = "west_gate", "Person remaining near the west gate."
            base_latitude += jitter
            base_longitude -= jitter
            detected = DetectedObject(
                entity_id=entity_id,
                object_type=object_type,
                identity=identity,
                confidence=0.88 + rng.uniform(0.0, 0.1),
                zone=zone,
                attributes={"scenario": scenario, "speed_mps": 0.1 + rng.uniform(0.0, 0.2)},
            )
        elif scenario == "repeated_vehicle":
            entity_id, object_type, identity = "repeat-vehicle-001", "vehicle", "CAR-042"
            zone = "access_road"
            base_latitude += tick_index * 0.00003
            if tick_index % 4 == 0:
                description = "Previously observed vehicle seen again on the access road."
                detected = DetectedObject(
                    entity_id=entity_id,
                    object_type=object_type,
                    identity=identity,
                    confidence=0.88 + rng.uniform(0.0, 0.1),
                    zone=zone,
                    attributes={"scenario": scenario, "speed_mps": 4.0},
                )
            else:
                description = "Access road clear between vehicle appearances."
                detected = None
        elif scenario == "restricted_entry":
            entity_id, object_type, identity = "restricted-person-001", "person", None
            zone = "restricted_north"
            if tick_index >= 2:
                description = "Person detected inside the restricted north zone."
                detected = DetectedObject(
                    entity_id=entity_id,
                    object_type=object_type,
                    identity=identity,
                    confidence=0.88 + rng.uniform(0.0, 0.1),
                    zone=zone,
                    attributes={"scenario": scenario, "speed_mps": 1.0},
                )
            else:
                description = "Restricted north zone clear."
                detected = None
        else:
            entity_id, object_type, identity = "telemetry-drone-001", "drone", "DRONE-001"
            zone, description = "airspace", "Drone telemetry reports an anomalous altitude."
            altitude = 180.0 + rng.uniform(-1.0, 1.0)
            speed = 12.0 + rng.uniform(-0.5, 0.5)
            status = "telemetry_anomaly"
            detected = DetectedObject(
                entity_id=entity_id,
                object_type=object_type,
                identity=identity,
                confidence=0.88 + rng.uniform(0.0, 0.1),
                zone=zone,
                attributes={"scenario": scenario, "speed_mps": speed},
            )
        return Observation(
            timestamp=timestamp.astimezone(timezone.utc),
            gps=GPSPosition(
                latitude=base_latitude + (jitter if scenario == "normal" else 0.0),
                longitude=base_longitude + (jitter if scenario == "normal" else 0.0),
            ),
            altitude_m=altitude,
            speed_mps=speed,
            operational_status=status,
            detected_objects=(detected,) if detected is not None else (),
            zone=zone,
            description=description,
        )


__all__ = ["ScenarioName", "SimulationEngine"]
