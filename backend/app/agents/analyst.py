"""Structured-history retrieval and explainable analyst responses."""

import json
from typing import Literal

from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import Settings, settings
from ..database.models import Alert
from ..indexing.frames import FrameIndexer
from ..services.ai_provider import AIProviderError, GroqProvider


class AnalystAnswer(BaseModel):
    """Constrained answer returned by the optional language model."""

    answer: str = Field(min_length=1, max_length=4000)
    cited_frame_ids: list[str] = Field(default_factory=list)
    cited_alert_ids: list[str] = Field(default_factory=list)


class AnalystResult(BaseModel):
    """Validated answer and source references for the analyst API."""

    answer: str
    source_frame_ids: list[str]
    source_alert_ids: list[str]
    ai_mode: Literal["groq", "demo"]


class SecurityAnalystAgent:
    """Answer monitoring-history questions using structured records as evidence."""

    def __init__(self, app_settings: Settings = settings) -> None:
        self._settings = app_settings

    @staticmethod
    def _filters(question: str) -> dict[str, str | None]:
        normalized = question.casefold()
        object_type = None
        if "person" in normalized or "people" in normalized:
            object_type = "person"
        elif "vehicle" in normalized or "car" in normalized:
            object_type = "vehicle"
        location = next(
            (
                zone
                for zone in ("gate", "driveway", "restricted", "perimeter", "north")
                if zone in normalized
            ),
            None,
        )
        event_type = next(
            (
                event
                for event in ("intrusion", "loiter", "altitude", "telemetry")
                if event in normalized
            ),
            None,
        )
        return {
            "object_type": object_type,
            "location": location,
            "event_type": event_type,
        }

    def _retrieve(
        self,
        db: Session,
        question: str,
        session_id: str | None,
    ) -> tuple[list, list[Alert]]:
        filters = self._filters(question)
        frames = FrameIndexer.query(
            db,
            session_id=session_id,
            object_type=filters["object_type"],
            location=filters["location"],
            event_type=filters["event_type"],
            limit=25,
        )
        alert_statement = select(Alert).order_by(Alert.timestamp.desc()).limit(25)
        if session_id:
            alert_statement = alert_statement.where(Alert.session_id == session_id)
        event_type = filters["event_type"]
        if event_type:
            alert_statement = alert_statement.where(
                Alert.rule_triggered.ilike(f"%{event_type}%")
            )
        alerts = list(db.scalars(alert_statement).all())
        return frames, alerts

    @staticmethod
    def _demo_result(frames: list, alerts: list[Alert]) -> AnalystResult:
        frame_ids = [frame.id for frame in frames]
        alert_ids = [alert.id for alert in alerts]
        if not frames and not alerts:
            answer = "No matching monitoring observations or alerts were found in the selected history."
        else:
            parts = []
            if frames:
                latest = frames[0]
                parts.append(
                    f"Found {len(frames)} matching frame(s). The latest is "
                    f"{latest.timestamp.isoformat()} at {latest.zone or 'an unspecified zone'}: "
                    f"{latest.description}"
                )
            if alerts:
                latest_alert = alerts[0]
                parts.append(
                    f"Found {len(alerts)} matching alert(s). The latest is "
                    f"{latest_alert.severity} for {latest_alert.rule_triggered} "
                    f"({latest_alert.status})."
                )
            answer = " ".join(parts)
        return AnalystResult(
            answer=answer,
            source_frame_ids=frame_ids,
            source_alert_ids=alert_ids,
            ai_mode="demo",
        )

    async def answer(
        self,
        db: Session,
        question: str,
        session_id: str | None = None,
    ) -> AnalystResult:
        """Retrieve relevant SQL records, then optionally generate a cited explanation."""
        frames, alerts = self._retrieve(db, question, session_id)
        result = self._demo_result(frames, alerts)
        if not self._settings.groq_api_key:
            return result

        evidence = {
            "frames": [
                {
                    "id": frame.id,
                    "timestamp": frame.timestamp.isoformat(),
                    "zone": frame.zone,
                    "description": frame.description,
                    "objects": [
                        {
                            "type": obj.object_type,
                            "identity": obj.identity,
                            "zone": obj.zone,
                        }
                        for obj in frame.detected_objects
                    ],
                    "event_ids": [event.id for event in frame.security_events],
                }
                for frame in frames
            ],
            "alerts": [
                {
                    "id": alert.id,
                    "severity": alert.severity,
                    "rule": alert.rule_triggered,
                    "timestamp": alert.timestamp.isoformat(),
                    "evidence": alert.supporting_evidence,
                }
                for alert in alerts
            ],
        }
        provider = GroqProvider(self._settings)
        try:
            answer = await provider.generate(
                "Answer the question using only the supplied monitoring records. "
                "If evidence is insufficient, say so. Cite only supplied frame and alert IDs. "
                f"\nQuestion: {question}\nRecords: {json.dumps(evidence, default=str)}",
                AnalystAnswer,
            )
        finally:
            await provider.close()

        if not set(answer.cited_frame_ids).issubset(result.source_frame_ids):
            raise AIProviderError("The configured AI provider cited frames outside retrieved evidence.")
        if not set(answer.cited_alert_ids).issubset(result.source_alert_ids):
            raise AIProviderError("The configured AI provider cited alerts outside retrieved evidence.")
        return AnalystResult(
            answer=answer.answer,
            source_frame_ids=answer.cited_frame_ids,
            source_alert_ids=answer.cited_alert_ids,
            ai_mode="groq",
        )


__all__ = ["AnalystAnswer", "AnalystResult", "SecurityAnalystAgent"]
