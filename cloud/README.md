# SentinelAI Cloud

This workspace contains a Next.js dashboard and a FastAPI adapter to the
existing Random Forest inference pipeline. No model training is needed.

## Local verification

From the SentinelAI project root, use two terminals:

```sh
.venv/bin/python -m pip install -r cloud/api/requirements.txt
SENTINELAI_CORS_ORIGINS=http://127.0.0.1:3000 PYTHONPATH=src:. \
  .venv/bin/python -m uvicorn cloud.api.main:app --host 127.0.0.1 --port 8000
```

```sh
cd cloud/web
npm ci
npm run dev -- --hostname 127.0.0.1
```

Open http://127.0.0.1:3000 and run the built-in fictional sample intake.
The API provides interactive documentation at http://127.0.0.1:8000/docs.
CSV inputs are limited to 500 incidents and 1 MiB per request.

Administrative endpoints fail closed unless an administrator bearer token is
configured. Feedback writes additionally require a durable writable
`SENTINELAI_STATE_DIR`. Prepare that directory out of band and place the
trusted champion in its `models/` subdirectory before enabling writes. The
public dashboard never receives the administrator token. The native app
remains the supported candidate training interface while cloud workers are
not configured.

## Hosting

The frontend expects `NEXT_PUBLIC_SENTINELAI_API_URL` at build time. A remotely
hosted frontend needs an HTTPS backend and its exact origin in
`SENTINELAI_CORS_ORIGINS`. Set `SENTINELAI_MODEL_SHA256` from the trusted
model when preparing the runtime so the API verifies the artifact before
loading it. Never deploy raw datasets, development pools, or local reviews
as public assets.

[Vercel's FastAPI documentation](https://vercel.com/docs/frameworks/backend/fastapi)
sets a 500 MB Python bundle limit. Validate the function build before selecting
this runtime for inference. Durable analyst state requires separate persistent
storage. Do not use the serverless working directory for feedback or model
promotion.

No production deployment URL is verified.

For a local frontend/API run, set
`NEXT_PUBLIC_SENTINELAI_API_URL=http://127.0.0.1:8000` before starting or
building the frontend. When no API URL is configured, the browser enters
an explicitly labeled historical demonstration mode. It shows aggregate
measured results and disables upload and live scoring.

## Persistent reviewer storage

Set `SENTINELAI_DATABASE_URL` on the API server to a private PostgreSQL
connection string. Apply the versioned review migration with
`PYTHONPATH=src:. .venv/bin/python -m cloud.api.migrate` using a database
role permitted to initialize the schema. The runtime role only needs to
insert and read review rows. Use TLS for remote connections and keep the
database URL and `SENTINELAI_ADMIN_TOKEN` on the API server.

The API uses PostgreSQL for review writes and reads when configured. If
neither PostgreSQL nor a separately configured durable SQLite directory is
available, writes fail closed. The database integration and a physical
restart were verified against an isolated local PostgreSQL 14 instance.
This does not establish persistence on a hosted provider.
