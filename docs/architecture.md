# SKYWARD Initial Architecture

## System boundaries

- **Frontend (`frontend/`)**: React/Vite command-center client. It communicates
  only with the versioned FastAPI API and monitoring WebSocket.
- **Backend (`backend/app/`)**: FastAPI transport layer, domain services, and
  persistence. API routes validate and translate requests; business rules live
  in services and domain modules rather than route handlers.
- **SQLite (`data/database/`)**: durable local state for development. Production
  storage is mounted at `/data` and selected through environment configuration.
- **Simulation (`backend/app/simulation/`)**: reproducible source of frame,
  object, and telemetry observations. It is not a physical drone adapter.
- **AI provider (`backend/app/services/`)**: provider-neutral interface boundary;
  Groq is an optional implementation. Structured database queries remain the
  source of retrieved monitoring history, and deterministic rules own alert
  decisions.

## Data flow

Simulation observations enter the backend as timestamped frames and telemetry.
Persistence and indexing make observations queryable; context and correlation
services build state across frames; deterministic alert rules emit explainable
alerts with evidence references. Optional AI services can interpret or
summarize validated context, but do not replace structured retrieval or alert
rules. REST and WebSocket APIs expose persisted state and monitoring updates to
the frontend.

## Module responsibilities

- `api/`: versioned HTTP and WebSocket interfaces.
- `agents/`: security analyst and context orchestration components.
- `detection/`, `telemetry/`, `alerts/`: observation, signal, and rule-domain
  logic.
- `indexing/`: structured frame and event retrieval.
- `simulation/`: deterministic scenario generation and lifecycle.
- `database/`: SQLAlchemy setup and persistence models.
- `services/`: replaceable external-provider and application service adapters.
- `tests/`: focused unit and API tests.

## Implementation status

The repository currently contains the FastAPI/SQLite foundation, a deterministic
scenario generator, temporal entity context, explainable rule findings,
structured frame query service, optional structured Groq adapter, React
command-center UI, dependency-light simulation tests, and Docker/Railway
configuration. Health, session, frame, alert, telemetry, overview, simulation
lifecycle, WebSocket, and analyst chat APIs are wired. Database-backed API and
domain tests are in place, including persistence across application restarts.
The Docker image builds; container smoke testing and an actual Railway volume
deployment remain to be verified.
