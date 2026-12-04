# SKYWARD

**Agentic Drone Security Intelligence Platform** — a simulation-first security monitoring prototype.

SKYWARD analyzes simulated video-frame observations and telemetry to detect anomalies, raise alerts, and support analyst decision-making. It is a prototype: it does **not** connect to, control, or ingest data from physical drones.

[![Python](https://img.shields.io/badge/Python-73%25-blue)](https://github.com/KRAZATEC/SKYWARD/search?l=python)
[![JavaScript](https://img.shields.io/badge/JavaScript-26%25-yellow)](https://github.com/KRAZATEC/SKYWARD/search?l=javascript)
[![Docker](https://img.shields.io/badge/Docker-ready-2496ED)](https://www.docker.com/)
[![Railway](https://img.shields.io/badge/Deploy-Railway-purple)](https://railway.app/)

---

## Table of Contents

- [Overview](#overview)
- [Key Features](#key-features)
- [Architecture](#architecture)
- [Tech Stack](#tech-stack)
- [Quick Start](#quick-start)
  - [Backend](#backend)
  - [Frontend](#frontend)
- [Configuration](#configuration)
- [API Overview](#api-overview)
- [Testing](#testing)
- [Docker & Railway Deployment](#docker--railway-deployment)
- [Project Structure](#project-structure)
- [Development Status & Limitations](#development-status--limitations)
- [Assignment Handoff](#assignment-handoff)
- [Documentation](#documentation)

---

## Overview

SKYWARD is a **command-center style security intelligence platform** built around simulated drone telemetry and video-frame observations. It combines deterministic simulation modules, a rule-based alerting engine, and an optional LLM-powered analyst chat (via Groq) into a single full-stack application.

> ⚠️ **Important:** All simulation data is synthetic. SKYWARD performs no computer-vision analysis on real video and has no physical drone integration. It is intended for demonstration, education, and prototyping purposes only.

## Key Features

- **Responsive command-center UI** — a Vite-powered frontend designed for real-time monitoring workflows.
- **Deterministic simulation engine** — reproducible synthetic frame observations and telemetry streams.
- **Rule-based alerting** — structured, explainable alert generation from frame and telemetry queries.
- **Analyst chat (optional)** — an optional Groq-backed LLM adapter for natural-language analyst assistance; the app remains fully usable in deterministic demo mode without an API key.
- **Structured frame queries** — query simulated frames and telemetry with a versioned REST API.
- **WebSocket support** — live streaming of simulation events to the frontend.
- **SQLAlchemy persistence** — SQLite-backed storage with configurable data directory.
- **Production-ready packaging** — Docker image and Railway deployment configuration included.

## Architecture

System boundaries, data flow, and design decisions are documented in the `docs/` directory:

| Document | Contents |
|---|---|
| [`docs/feature-spec.md`](docs/feature-spec.md) | Feature goals, requirements, scope, and acceptance evidence |
| [`docs/architecture.md`](docs/architecture.md) | System boundaries and data flow |
| [`docs/architecture.mmd`](docs/architecture.mmd) | Mermaid source for the architecture diagram |

## Tech Stack

| Layer | Technologies |
|---|---|
| Backend | Python, FastAPI (Uvicorn), SQLAlchemy, WebSocket |
| Frontend | JavaScript, Vite (port 5174) |
| Database | SQLite (configurable data directory) |
| AI (optional) | Groq API adapter |
| Deployment | Docker, Railway (`railway.json`) |
| Testing | Pytest (behavioral & API tests) |

## Quick Start

### Prerequisites

- Python 3.x with `pip`
- Node.js with npm

### Backend

From the repository root:

```bash
# 1. Install backend dependencies
python -m pip install -r backend/requirements.txt

# 2. Start the API server (with auto-reload)
python -m uvicorn app.main:app --app-dir backend --reload
```

- The versioned API is served under **`/api/v1`**.
- Health check: `GET /api/v1/health`

### Frontend

```bash
# 1. Install frontend dependencies (once)
npm --prefix frontend ci

# 2. Run the dev server from the repository root
npm run dev
```

Open the **`Local:` URL printed by Vite** (configured for port **5174**). The Vite dev server proxies API and WebSocket requests to `http://127.0.0.1:8000`.

## Configuration

1. Copy `.env.example` to `.env`:
   ```bash
   cp .env.example .env
   ```
2. Set values as needed. Key variables:

| Variable | Purpose | Default |
|---|---|---|
| `GROQ_API_KEY` | Optional — enables the LLM analyst chat adapter | Unset (deterministic demo mode) |
| `SKYWARD_DATA_DIR` | Data directory for SQLite storage | Repository `data/` directory (local); `/data` (Railway) |
| `DATABASE_URL` | Overrides the derived SQLite URL | Derived from `SKYWARD_DATA_DIR` |

> 🔒 **Security note:** Never put credentials in frontend environment variables. Keep `GROQ_API_KEY` out of frontend build variables.

## API Overview

The currently wired API exposes the following endpoint groups under `/api/v1`:

- **Health** — service health check
- **Sessions** — simulation session management
- **Frames** — structured frame queries
- **Alerts** — alert retrieval and management
- **Telemetry** — telemetry data queries
- **Analytics** — aggregated metrics
- **Simulation control** — start/stop/steer the simulation
- **WebSocket** — live event streaming
- **Analyst chat** — optional LLM-assisted analysis

## Testing

Run the backend test suite from the `backend/` directory:

```bash
cd backend
python -m pytest
```

The repository includes behavioral and API tests.

## Docker & Railway Deployment

### Local Docker

Build and run the combined application:

```bash
docker build -t skyward .
docker run --rm -p 8000:8000 -e SKYWARD_DATA_DIR=/data -v skyward-data:/data skyward
```

### Railway

1. Deploy from the repository root using the included `Dockerfile` and `railway.json`.
2. Attach a **persistent volume** mounted at `/data`.
3. Configure `GROQ_API_KEY` **only** if using the optional LLM provider.
4. The container respects Railway's `PORT` and exposes `/api/v1/health` for health checks.

## Project Structure

```
SKYWARD/
├── backend/        # FastAPI application, simulation & rule modules, tests
├── frontend/       # Vite-based command-center UI
├── data/           # Default local SQLite data directory
├── docs/           # Feature spec, architecture docs, Mermaid diagram
├── .env.example    # Environment variable template
├── Dockerfile      # Combined app container build
├── railway.json    # Railway deployment configuration
└── package.json    # Root scripts for frontend dev server
```

## Development Status & Limitations

**Implemented:** responsive command-center interface, deterministic simulation/context/rule modules, structured frame queries, optional Groq adapter, SQLAlchemy entities, Docker/Railway configuration, and a wired API covering health, session, frame, alert, telemetry, analytics, simulation-control, WebSocket, and analyst chat endpoints.

**Outstanding verification:** build verification, a mounted-volume container run, and a live Railway deployment still need to be completed in an environment with the relevant runtime and deployment access.

**Scope limitations:**

- All observations are **generated/synthetic** — no computer-vision analysis of real video.
- **No physical drone integration** — SKYWARD does not control aircraft.

## Assignment Handoff

The assignment additionally requires:

1. **A publicly accessible deployed link** — deploy the app to Railway (see [Docker & Railway Deployment](#docker--railway-deployment)).
2. **A short report** — prepare it using `docs/feature-spec.md` and `docs/architecture.md` as source material.
3. **A 5–8 minute voiceover walkthrough** — record this in your own voice.

These steps require your account, your review of the process, and your own narration, and must be completed before submission.

## Documentation

- [Feature Spec](docs/feature-spec.md)
- [Architecture](docs/architecture.md)
- [Architecture Diagram (Mermaid)](docs/architecture.mmd)

---

*SKYWARD is a prototype built with generated observations for demonstration and educational purposes. It is not a safety-critical system and must not be used for real drone operations.*
