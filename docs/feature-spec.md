# SKYWARD Feature Spec

## Product value

SKYWARD gives a property operator a searchable record of simulated drone observations and a timely, explainable way to spot activity that may need review. It connects each finding to its timestamp, zone, telemetry, and source frames so an operator can check the evidence instead of relying on an unexplained model result.

## Key requirements

1. **Observe and retain:** Generate reproducible video-frame descriptions, detected-object records, and drone telemetry. Store timestamped observations so they remain available after an application restart.
2. **Build context and raise alerts:** Correlate entities across frames and apply documented rules for events such as loitering, repeated vehicle appearances, restricted-zone entry, night intrusion, and telemetry anomalies. Persist alert severity, evidence, linked frames, and a recommended review action.
3. **Explore and ask:** Provide a dashboard for sessions, live observations, telemetry, alerts, and frame history. Support structured frame filters by session, time, object type, identity, zone, and event. Analyst questions retrieve these records first; an optional language model may summarize the retrieved evidence.

## Scope and assumptions

- The prototype uses deterministic synthetic observations. It does not ingest real video, run a computer-vision detector, connect to a dock, or control a physical aircraft.
- The optional Groq provider is for analyst summaries, not object detection, database retrieval, or alert decisions. Demo mode works without a provider key.
- Alert conditions are prototype rules and need domain review and calibration before operational use.

## Acceptance evidence in this repository

- Simulation scenarios and context/rule behavior: `backend/app/simulation/`, `backend/app/agents/context_manager.py`, and `backend/app/alerts/`.
- Persistence and structured frame retrieval: `backend/app/database/` and `backend/app/indexing/frames.py`.
- API and dashboard: `backend/app/api/v1/routes.py` and `frontend/src/App.jsx`.
- Existing behavioral/API tests: `backend/tests/`.

