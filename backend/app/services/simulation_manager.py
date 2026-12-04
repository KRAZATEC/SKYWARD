"""Lifecycle controller for persisted, reproducible simulation sessions."""

import asyncio
import logging
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from ..agents.context_manager import ContextManager
from ..alerts.engine import AlertRuleEngine
from ..database.models import (
    Alert,
    DetectedObject as DetectedObjectRecord,
    MonitoringSession,
    SecurityEvent,
    TelemetryRecord,
    TrackedEntity,
    VideoFrame,
)
from ..simulation.engine import ScenarioName, SimulationEngine
from ..simulation.observation import Observation
from .realtime import MonitoringConnectionManager


class SimulationNotFound(LookupError):
    """Raised when a requested monitoring session does not exist."""


class SimulationConflict(RuntimeError):
    """Raised when a session already has a running simulation."""


class SimulationManager:
    """Run bounded simulation tasks and persist every observation and alert."""

    def __init__(
        self,
        session_factory: sessionmaker[Session],
        connection_manager: MonitoringConnectionManager,
        seed: int,
    ) -> None:
        self._session_factory = session_factory
        self._connections = connection_manager
        self._seed = seed
        self._tasks: dict[str, asyncio.Task[None]] = {}
        self._state: dict[str, dict[str, Any]] = {}
        self._logger = logging.getLogger("skyward.simulation")

    async def start(
        self,
        *,
        session_id: str,
        scenario: ScenarioName,
        interval_seconds: float,
        tick_limit: int,
    ) -> dict[str, Any]:
        """Mark a session active and start its bounded asynchronous scenario."""
        existing_task = self._tasks.get(session_id)
        if existing_task is not None and not existing_task.done():
            raise SimulationConflict("A simulation is already active for this session.")
        with self._session_factory() as db:
            session = db.get(MonitoringSession, session_id)
            if session is None:
                raise SimulationNotFound("Monitoring session was not found.")
            if session.status == "active":
                raise SimulationConflict("A simulation is already active for this session.")
            session.status = "active"
            session.started_at = datetime.now(timezone.utc)
            session.ended_at = None
            db.commit()
        self._state[session_id] = {
            "session_id": session_id,
            "status": "active",
            "scenario": scenario,
            "ticks_processed": 0,
        }
        task = asyncio.create_task(
            self._run(
                session_id=session_id,
                scenario=scenario,
                interval_seconds=interval_seconds,
                tick_limit=tick_limit,
            ),
            name=f"skyward-simulation-{session_id}",
        )
        self._tasks[session_id] = task
        return dict(self._state[session_id])

    async def stop(self, session_id: str) -> dict[str, Any]:
        """Cancel an active session's simulation and return its final state."""
        task = self._tasks.get(session_id)
        if task is None:
            with self._session_factory() as db:
                if db.get(MonitoringSession, session_id) is None:
                    raise SimulationNotFound("Monitoring session was not found.")
            return self._state.setdefault(
                session_id,
                {
                    "session_id": session_id,
                    "status": "stopped",
                    "scenario": None,
                    "ticks_processed": 0,
                },
            )
        if not task.done():
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
        state = self._state.get(session_id)
        if state is not None and state["status"] == "active":
            state["status"] = "stopped"
            with self._session_factory() as db:
                session = db.get(MonitoringSession, session_id)
                if session is not None:
                    session.status = "stopped"
                    session.ended_at = datetime.now(timezone.utc)
                    db.commit()
        return dict(
            self._state.get(
                session_id,
                {
                    "session_id": session_id,
                    "status": "stopped",
                    "scenario": None,
                    "ticks_processed": 0,
                },
            )
        )

    async def shutdown(self) -> None:
        """Stop all running simulation tasks during application shutdown."""
        running = [task for task in self._tasks.values() if not task.done()]
        for task in running:
            task.cancel()
        if running:
            await asyncio.gather(*running, return_exceptions=True)

    async def _run(
        self,
        *,
        session_id: str,
        scenario: ScenarioName,
        interval_seconds: float,
        tick_limit: int,
    ) -> None:
        engine = SimulationEngine(self._seed)
        context = ContextManager()
        rules = AlertRuleEngine()
        tracked_ids: dict[str, str] = {}
        start_time = datetime.now(timezone.utc)
        try:
            for tick_index in range(tick_limit):
                timestamp = start_time + timedelta(seconds=tick_index * interval_seconds)
                observation = engine.next_observation(scenario, tick_index, timestamp)
                update = self._persist_observation(
                    session_id,
                    observation,
                    context,
                    rules,
                    tracked_ids,
                )
                self._state[session_id]["ticks_processed"] = tick_index + 1
                await self._connections.broadcast(update, session_id=session_id)
                if tick_index + 1 < tick_limit:
                    await asyncio.sleep(interval_seconds)
        except asyncio.CancelledError:
            raise
        except Exception:
            self._logger.exception(
                "Simulation failed for session %s", session_id
            )
            self._state[session_id]["status"] = "error"
        finally:
            final_status = self._state[session_id]["status"]
            if final_status == "active":
                final_status = "stopped"
                self._state[session_id]["status"] = final_status
            with self._session_factory() as db:
                session = db.get(MonitoringSession, session_id)
                if session is not None:
                    session.status = final_status
                    session.ended_at = datetime.now(timezone.utc)
                    db.commit()

    def _persist_observation(
        self,
        session_id: str,
        observation: Observation,
        context: ContextManager,
        rules: AlertRuleEngine,
        tracked_ids: dict[str, str],
    ) -> dict[str, Any]:
        with self._session_factory() as db:
            telemetry_snapshot = {
                "latitude": observation.latitude,
                "longitude": observation.longitude,
                "altitude_m": observation.altitude_m,
                "speed_mps": observation.speed_mps,
                "operational_status": observation.operational_status,
            }
            frame = VideoFrame(
                session_id=session_id,
                timestamp=observation.timestamp,
                description=observation.description,
                zone=observation.zone,
                latitude=observation.latitude,
                longitude=observation.longitude,
                telemetry_snapshot=telemetry_snapshot,
            )
            db.add(frame)
            db.flush()

            for detected in observation.detected_objects:
                tracked_id = tracked_ids.get(detected.entity_id)
                tracked = db.get(TrackedEntity, tracked_id) if tracked_id else None
                if tracked is None:
                    tracked = TrackedEntity(
                        session_id=session_id,
                        entity_type=detected.object_type,
                        identity=detected.identity,
                        first_seen_at=observation.timestamp,
                        last_seen_at=observation.timestamp,
                        observation_count=1,
                        attributes={"simulation_entity_id": detected.entity_id},
                    )
                    db.add(tracked)
                    db.flush()
                    tracked_ids[detected.entity_id] = tracked.id
                else:
                    tracked.last_seen_at = observation.timestamp
                    tracked.observation_count += 1
                db.add(
                    DetectedObjectRecord(
                        frame_id=frame.id,
                        tracked_entity_id=tracked.id,
                        object_type=detected.object_type,
                        identity=detected.identity,
                        confidence=detected.confidence,
                        zone=detected.zone,
                        attributes=detected.attributes,
                    )
                )
            telemetry = TelemetryRecord(
                session_id=session_id,
                frame_id=frame.id,
                timestamp=observation.timestamp,
                latitude=observation.latitude,
                longitude=observation.longitude,
                altitude_m=observation.altitude_m,
                speed_mps=observation.speed_mps,
                operational_status=observation.operational_status,
            )
            db.add(telemetry)
            snapshot = context.update(observation, frame.id)
            findings = rules.evaluate(observation, snapshot, frame.id)
            persisted_alerts = []
            for finding in findings:
                prior_alerts = db.scalars(
                    select(Alert).where(
                        Alert.session_id == session_id,
                        Alert.rule_triggered == finding.rule_triggered,
                        Alert.status == "open",
                    )
                ).all()
                if any(
                    alert.supporting_evidence.get("entity_id") == finding.entity_id
                    for alert in prior_alerts
                ):
                    continue
                event = SecurityEvent(
                    session_id=session_id,
                    frame_id=frame.id,
                    event_type=finding.event_type,
                    severity=finding.severity,
                    summary=finding.summary,
                    timestamp=finding.timestamp,
                    evidence=finding.supporting_evidence,
                )
                db.add(event)
                db.flush()
                alert = Alert(
                    session_id=session_id,
                    security_event_id=event.id,
                    severity=finding.severity,
                    rule_triggered=finding.rule_triggered,
                    supporting_evidence=finding.supporting_evidence,
                    timestamp=finding.timestamp,
                    related_frame_ids=list(finding.related_frame_ids),
                    confidence=finding.confidence,
                    recommended_action=finding.recommended_action,
                    status="open",
                )
                db.add(alert)
                persisted_alerts.append(alert)
            db.commit()
            db.refresh(frame)
            db.refresh(telemetry)
            for alert in persisted_alerts:
                db.refresh(alert)
            return {
                "type": "monitoring_update",
                "session_id": session_id,
                "frame": {
                    "id": frame.id,
                    "timestamp": observation.timestamp.isoformat(),
                    "description": observation.description,
                    "zone": observation.zone,
                    "latitude": observation.latitude,
                    "longitude": observation.longitude,
                    "telemetry": telemetry_snapshot,
                    "objects": [
                        {
                            "type": item.object_type,
                            "identity": item.identity,
                            "zone": item.zone,
                            "confidence": item.confidence,
                        }
                        for item in observation.detected_objects
                    ],
                },
                "alerts": [
                    {
                        "id": alert.id,
                        "severity": alert.severity,
                        "rule_triggered": alert.rule_triggered,
                        "timestamp": alert.timestamp.isoformat(),
                    }
                    for alert in persisted_alerts
                ],
            }
