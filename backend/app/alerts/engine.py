"""Deterministic, evidence-based security alert rules."""

from dataclasses import dataclass
from datetime import datetime
from typing import Any

from ..agents.context_manager import ContextSnapshot, EntityContext
from ..simulation.observation import Observation


@dataclass(frozen=True)
class AlertFinding:
    """Validated rule finding ready for persistence as an explainable alert."""

    entity_id: str
    event_type: str
    severity: str
    rule_triggered: str
    summary: str
    timestamp: datetime
    supporting_evidence: dict[str, Any]
    related_frame_ids: tuple[str, ...]
    confidence: float
    recommended_action: str


class AlertRuleEngine:
    """Evaluate temporal rules and emit only one finding per continuing incident."""

    def __init__(self) -> None:
        self._raised: set[tuple[str, str]] = set()

    def reset(self) -> None:
        """Clear incident de-duplication state when a new simulation starts."""
        self._raised.clear()

    def _finding(
        self,
        rule: str,
        entity: EntityContext,
        observation: Observation,
        evidence: dict[str, Any],
        *,
        severity: str,
        summary: str,
        action: str,
        confidence: float,
    ) -> AlertFinding | None:
        key = (rule, entity.entity_id)
        if key in self._raised:
            return None
        self._raised.add(key)
        return AlertFinding(
            entity_id=entity.entity_id,
            event_type=rule,
            severity=severity,
            rule_triggered=rule,
            summary=summary,
            timestamp=observation.timestamp,
            supporting_evidence=evidence,
            related_frame_ids=entity.frame_ids[-5:],
            confidence=confidence,
            recommended_action=action,
        )

    def evaluate(
        self,
        observation: Observation,
        context_snapshot: ContextSnapshot,
        frame_id: str,
    ) -> list[AlertFinding]:
        """Evaluate confirmed temporal evidence from one persisted frame."""
        findings: list[AlertFinding] = []
        is_night = observation.timestamp.hour >= 20 or observation.timestamp.hour < 6
        for entity_id in context_snapshot.current_entity_ids:
            entity = context_snapshot.for_entity(entity_id)
            if entity is None:
                continue
            latest_frame_ids = tuple(dict.fromkeys((*entity.frame_ids[-4:], frame_id)))
            if (
                entity.object_type == "person"
                and entity.loitering_observations >= 3
                and entity.dwell_seconds >= 4
                and entity.zone
                and ("gate" in entity.zone.casefold() or "perimeter" in entity.zone.casefold())
            ):
                finding = self._finding(
                    "person_loitering",
                    entity,
                    observation,
                    {
                        "entity_id": entity_id,
                        "zone": entity.zone,
                        "consecutive_observations": entity.loitering_observations,
                        "dwell_seconds": round(entity.dwell_seconds, 2),
                        "speed_mps": entity.speed_mps,
                    },
                    severity="medium",
                    summary=f"Person remained near {entity.zone} with repeated low-movement observations.",
                    action="Review the linked frames and verify the person's authorization.",
                    confidence=0.82,
                )
                if finding:
                    findings.append(finding)

            if (
                entity.object_type == "person"
                and entity.restricted_zone_observations >= 2
                and entity.zone
            ):
                rule = "night_time_intrusion" if is_night else "restricted_zone_entry"
                finding = self._finding(
                    rule,
                    entity,
                    observation,
                    {
                        "entity_id": entity_id,
                        "zone": entity.zone,
                        "consecutive_observations": entity.restricted_zone_observations,
                        "night_time_utc": is_night,
                    },
                    severity="critical" if is_night else "high",
                    summary=f"Person presence in {entity.zone} was confirmed across consecutive frames.",
                    action="Verify authorization and follow the site's restricted-area response procedure.",
                    confidence=0.91 if is_night else 0.88,
                )
                if finding:
                    findings.append(finding)

            if (
                entity.object_type == "vehicle"
                and entity.identity
                and entity.appearances >= 3
                and entity.consecutive_observations <= 2
            ):
                finding = self._finding(
                    "repeated_vehicle_appearances",
                    entity,
                    observation,
                    {
                        "entity_id": entity_id,
                        "identity": entity.identity,
                        "zone": entity.zone,
                        "appearance_count": entity.appearances,
                    },
                    severity="medium",
                    summary=f"Vehicle {entity.identity} appeared repeatedly during this session.",
                    action="Review the appearance frames and confirm whether the vehicle is expected.",
                    confidence=0.84,
                )
                if finding:
                    findings.append(finding)

            if (
                entity.object_type == "drone"
                and (
                    entity.altitude_anomaly_observations >= 2
                    or entity.telemetry_anomaly_observations >= 2
                )
            ):
                finding = self._finding(
                    "unexpected_drone_altitude",
                    entity,
                    observation,
                    {
                        "entity_id": entity_id,
                        "altitude_m": entity.altitude_m,
                        "operational_status": observation.operational_status,
                        "consecutive_anomalous_observations": max(
                            entity.altitude_anomaly_observations,
                            entity.telemetry_anomaly_observations,
                        ),
                    },
                    severity="high",
                    summary="Drone altitude or operational telemetry was anomalous across consecutive samples.",
                    action="Inspect the simulated telemetry and verify operating limits.",
                    confidence=0.9,
                )
                if finding:
                    findings.append(finding)

        return findings


__all__ = ["AlertFinding", "AlertRuleEngine"]
