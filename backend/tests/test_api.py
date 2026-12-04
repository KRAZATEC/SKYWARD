"""Tests for initial health and monitoring-session API behavior."""

from datetime import datetime, timezone
from pathlib import Path
import re
import time

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


def _create_test_app(database_url: str):
    """Build an isolated demo-mode app independent of developer .env values."""
    return create_app(
        configured_settings=Settings(_env_file=None),
        database_url=database_url,
    )


def _create_session(client: TestClient) -> str:
    response = client.post(
        "/api/v1/sessions",
        json={"name": "Integration", "property_name": "North Estate"},
    )
    assert response.status_code == 201
    return response.json()["id"]


def _wait_for_count(client: TestClient, path: str, expected: int) -> list[dict]:
    deadline = time.monotonic() + 5
    result = []
    while time.monotonic() < deadline:
        response = client.get(path)
        assert response.status_code == 200
        result = response.json()
        if len(result) >= expected:
            return result
        time.sleep(0.02)
    raise AssertionError(f"Expected {expected} records at {path}, got {len(result)}")


def test_health_reports_deterministic_demo_mode(tmp_path) -> None:
    app = _create_test_app(f"sqlite:///{(tmp_path / 'health.db').as_posix()}")

    with TestClient(app) as client:
        response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "service": "SKYWARD",
        "ai_mode": "demo",
    }


def test_create_and_list_sessions(tmp_path) -> None:
    app = _create_test_app(f"sqlite:///{(tmp_path / 'sessions.db').as_posix()}")

    with TestClient(app) as client:
        created = client.post(
            "/api/v1/sessions",
            json={"name": "Night Watch", "property_name": "North Estate"},
        )
        listed = client.get("/api/v1/sessions")

    assert created.status_code == 201
    result = created.json()
    assert result["name"] == "Night Watch"
    assert result["property_name"] == "North Estate"
    assert result["status"] == "idle"
    assert result["id"]
    created_at = datetime.fromisoformat(result["created_at"].replace("Z", "+00:00"))
    assert created_at.utcoffset() == timezone.utc.utcoffset(created_at)
    assert listed.status_code == 200
    assert len(listed.json()) == 1
    assert listed.json()[0]["id"] == result["id"]


def test_session_name_is_validated(tmp_path) -> None:
    app = _create_test_app(f"sqlite:///{(tmp_path / 'invalid.db').as_posix()}")

    with TestClient(app) as client:
        response = client.post("/api/v1/sessions", json={"name": ""})

    assert response.status_code == 422


def test_blank_session_name_is_rejected_after_trimming(tmp_path) -> None:
    app = _create_test_app(f"sqlite:///{(tmp_path / 'blank.db').as_posix()}")

    with TestClient(app) as client:
        response = client.post(
            "/api/v1/sessions",
            json={"name": "   ", "property_name": "North Estate"},
        )

    assert response.status_code == 400
    assert response.json()["error"]["message"] == "Session and property names must not be blank."


def test_monitoring_read_endpoints_return_empty_data_for_new_database(tmp_path) -> None:
    app = _create_test_app(f"sqlite:///{(tmp_path / 'empty.db').as_posix()}")

    with TestClient(app) as client:
        assert client.get("/api/v1/frames").json() == []
        assert client.get("/api/v1/alerts").json() == []
        assert client.get("/api/v1/telemetry").json() == []
        overview = client.get("/api/v1/analytics/overview")

    assert overview.status_code == 200
    assert overview.json()["total_frames"] == 0
    assert overview.json()["open_alerts"] == 0
    assert overview.json()["ai_mode"] == "demo"


def test_simulation_persists_frames_telemetry_and_explainable_alert(tmp_path) -> None:
    app = _create_test_app(f"sqlite:///{(tmp_path / 'simulation.db').as_posix()}")

    with TestClient(app) as client:
        session_id = _create_session(client)
        started = client.post(
            "/api/v1/simulation/start",
            json={
                "session_id": session_id,
                "scenario": "repeated_vehicle",
                "interval_seconds": 0.1,
                "tick_limit": 9,
            },
        )
        assert started.status_code == 202, started.text
        frames = _wait_for_count(
            client,
            f"/api/v1/frames?session_id={session_id}",
            9,
        )
        telemetry = client.get(f"/api/v1/telemetry?session_id={session_id}")
        alerts = client.get(f"/api/v1/alerts?session_id={session_id}")
        indexed_vehicle_frames = client.get(
            f"/api/v1/frames?session_id={session_id}&object_type=vehicle&identity=CAR-042"
        )
        indexed_event_frames = client.get(
            f"/api/v1/frames?session_id={session_id}"
            "&location=access_road&event_type=repeated_vehicle_appearances"
        )
        analyst = client.post(
            "/api/v1/chat",
            json={
                "question": "Summarize vehicle observations on the access road",
                "session_id": session_id,
            },
        )
        overview = client.get("/api/v1/analytics/overview")

    assert len(frames) == 9
    assert telemetry.status_code == 200
    assert len(telemetry.json()) == 9
    assert alerts.status_code == 200
    assert len(alerts.json()) == 1
    assert alerts.json()[0]["rule_triggered"] == "repeated_vehicle_appearances"
    assert alerts.json()[0]["related_frame_ids"]
    assert len(indexed_vehicle_frames.json()) == 3
    assert len(indexed_event_frames.json()) == 1
    assert analyst.status_code == 200
    assert analyst.json()["ai_mode"] == "demo"
    assert len(analyst.json()["source_frame_ids"]) == 3
    assert overview.json()["total_frames"] == 9
    assert overview.json()["open_alerts"] == 1


def test_analyst_chat_uses_deterministic_history_retrieval(tmp_path) -> None:
    app = _create_test_app(f"sqlite:///{(tmp_path / 'chat.db').as_posix()}")

    with TestClient(app) as client:
        session_id = _create_session(client)
        response = client.post(
            "/api/v1/chat",
            json={"question": "What happened in this session?", "session_id": session_id},
        )

    assert response.status_code == 200
    assert response.json()["ai_mode"] == "demo"
    assert "No matching" in response.json()["answer"]
    assert response.json()["source_frame_ids"] == []


def test_monitoring_websocket_accepts_session_subscription(tmp_path) -> None:
    app = _create_test_app(f"sqlite:///{(tmp_path / 'websocket.db').as_posix()}")

    with TestClient(app) as client:
        session_id = _create_session(client)
        with client.websocket_connect(
            f"/api/v1/ws/monitoring?session_id={session_id}"
        ) as websocket:
            connected = websocket.receive_json()
            started = client.post(
                "/api/v1/simulation/start",
                json={
                    "session_id": session_id,
                    "scenario": "normal",
                    "interval_seconds": 0.1,
                    "tick_limit": 1,
                },
            )
            update = websocket.receive_json()

    assert connected == {"type": "connected", "session_id": session_id}
    assert started.status_code == 202
    assert update["type"] == "monitoring_update"
    assert update["session_id"] == session_id
    assert update["frame"]["description"]


def test_fastapi_serves_compiled_frontend_when_present(tmp_path) -> None:
    project_root = Path(__file__).resolve().parents[2]
    frontend_index = project_root / "frontend" / "dist" / "index.html"
    if not frontend_index.exists():
        pytest.skip("Build the frontend before testing static-file serving.")

    app = _create_test_app(f"sqlite:///{(tmp_path / 'frontend.db').as_posix()}")

    with TestClient(app) as client:
        page = client.get("/")
        script_path = re.search(r'<script[^>]+src="([^"]+)"', page.text)
        assert script_path is not None
        asset = client.get(script_path.group(1))

    assert page.status_code == 200
    assert asset.status_code == 200


def test_sqlite_records_persist_across_application_restarts(tmp_path) -> None:
    database_url = f"sqlite:///{(tmp_path / 'persistent.db').as_posix()}"
    first_app = _create_test_app(database_url)

    with TestClient(first_app) as first_client:
        session_id = _create_session(first_client)

    second_app = _create_test_app(database_url)
    with TestClient(second_app) as second_client:
        sessions = second_client.get("/api/v1/sessions")

    assert sessions.status_code == 200
    assert sessions.json()[0]["id"] == session_id


def test_simulation_stop_marks_session_stopped(tmp_path) -> None:
    app = _create_test_app(f"sqlite:///{(tmp_path / 'stop.db').as_posix()}")

    with TestClient(app) as client:
        session_id = _create_session(client)
        started = client.post(
            "/api/v1/simulation/start",
            json={
                "session_id": session_id,
                "scenario": "normal",
                "interval_seconds": 1,
                "tick_limit": 100,
            },
        )
        stopped = client.post(
            "/api/v1/simulation/stop",
            json={"session_id": session_id},
        )
        listed = client.get("/api/v1/sessions")

    assert started.status_code == 202
    assert stopped.status_code == 200
    assert stopped.json()["status"] == "stopped"
    assert listed.json()[0]["status"] == "stopped"
