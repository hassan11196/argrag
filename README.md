# argrag

Container-first Retrieval-Augmented Generation stack tailored for Material_GreenHorizon artifacts. The service watches a configurable data directory, performs incremental ingestion into ChromaDB and PostgreSQL, and exposes a FastAPI surface for querying indexed context.

## Prerequisites

- Docker and Docker Compose
- Copy `.env.example` to `.env` and fill in secrets (PostgreSQL credentials, Chroma token, etc.)
- Ensure the data source path (`DATA_SOURCE_PATH`) points to the repository of documents (default `../Material_GreenHorizon`).

## Getting Started

```bash
cd argrag
cp .env.example .env
# edit .env as needed
docker compose up --build
```

The FastAPI server will be available at `http://localhost:8000`. A ChromaDB service runs on `8001`, and PostgreSQL on `5432`.

## Key Endpoints

- `GET /healthz` – readiness probe.
- `POST /ingest/run` – trigger a full rescan and re-index of the data source.
- `POST /query` – submit a retrieval query. Supports `top_k`, score thresholds, metadata filters, and MMR toggles.
- `GET /documents` – list indexed documents and their current digests.

## Configuration

Runtime knobs live in `config/settings.yaml` (chunk size, glob patterns, etc.). Secrets and environment overrides belong in `.env`. The application validates required environment variables at startup.

## Development Tips

- Source code is volume-mounted into the `app` container for live reload (`uvicorn --reload`).
- To install new Python dependencies, update `pyproject.toml` and re-run `docker compose up --build` once.
- pytest and ruff are included for future test and lint workflows.
