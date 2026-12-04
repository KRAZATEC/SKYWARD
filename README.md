# SKYWARD

Agentic Drone Security Intelligence Platform — a simulation-first security
monitoring prototype. SKYWARD analyzes simulated video-frame observations and
telemetry; it does not connect to or control physical drones.

## Architecture

See [docs/feature-spec.md](docs/feature-spec.md) for the feature goals,
requirements, scope, and acceptance evidence. [docs/architecture.md](docs/architecture.md)
describes system boundaries and data flow; [docs/architecture.mmd](docs/architecture.mmd)
contains the Mermaid diagram source.

## Configuration

Copy `.env.example` to `.env` and set values as needed. `GROQ_API_KEY` is
optional; the application is intended to remain usable in deterministic demo
mode. Do not put credentials in frontend environment variables.

SQLite data defaults to the repository's `data` directory for local development.
Set `SKYWARD_DATA_DIR=/data` and configure a persistent volume mounted there for
Railway; `DATABASE_URL` can override the derived SQLite URL.

## Development status

The prototype has a responsive command-center interface, deterministic
simulation/context/rule modules, structured frame queries, an optional Groq
adapter, SQLAlchemy entities, and Docker/Railway configuration. The currently
wired API exposes health, session, frame, alert, telemetry, analytics,
simulation-control, WebSocket, and analyst chat endpoints. Simulation data is
synthetic and there is no physical drone integration.

Install frontend dependencies once with `npm --prefix frontend ci`. Run the
frontend from the repository root with `npm run dev`; use the `Local:` URL
printed by Vite (configured to use port 5174). The Vite server proxies API and
WebSocket requests to `http://127.0.0.1:8000`.

## Backend quick start

From the repository root, install backend requirements into an available Python
environment with `python -m pip install -r backend/requirements.txt`, then run:

```powershell
python -m uvicorn app.main:app --app-dir backend --reload
```

The versioned API is available under `/api/v1`; the health check is
`GET /api/v1/health`. Run backend tests from `backend/` with
`python -m pytest`.

## Docker and Railway

Build and run the combined application locally:

```powershell
docker build -t skyward .
docker run --rm -p 8000:8000 -e SKYWARD_DATA_DIR=/data -v skyward-data:/data skyward
```

For Railway, deploy from the repository root using the included `Dockerfile`
and `railway.json`. Attach a persistent volume mounted at `/data`, configure
`GROQ_API_KEY` only when using the optional provider, and keep the API key out of
frontend build variables. The container uses Railway's `PORT` and exposes
`/api/v1/health` for health checks.

The repository includes behavioral/API tests, a Docker build, and Railway
configuration. Build verification, a mounted-volume container run, and a live
Railway deployment must be completed in an environment with the relevant
runtime and deployment access. This prototype uses generated observations; it
does not perform computer-vision analysis on real video or control aircraft.

## Assignment handoff

The assignment also requests a publicly accessible deployed link, a short report,
and a 5–8 minute voiceover walkthrough. These require your account, review of
your process, and your own narration. Before submission, deploy the app, prepare
the report using the feature spec and architecture docs as source material, and
record a walkthrough in your own voice.
