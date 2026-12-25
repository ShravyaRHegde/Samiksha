# Samiksha

**Reproducible Adversarial Stress-Testing and Grounded Verification for Equitable GenAI**

Samiksha is an automated AI testing, red-teaming, and independent verification platform. It evaluates existing Generative AI models through local inference (Ollama) or cloud APIs (Gemini) without training a foundation model or relying solely on another LLM as a judge.

> [!NOTE]
> **Current Status:** Stage 1 (Foundation and Project Setup). Model provider integration, adversarial generation, verification engine, metrics, audit bundles, remediation, and full dashboard pages are scheduled in Stages 2–13.

## Key Principles

- **Independent Grounded Verification:** Atomic claim extraction paired with curated official evidence and deterministic validation (`sympy`, rules, dates, URLs).
- **Resource-Safe Execution:** Strict sequential defaults, configurable token/timeout/test caps, and `psutil` RAM checks for limited-RAM laptops.
- **No Unapproved Downloads or Installs:** Uses existing local Ollama models (`qwen2.5:1.5b` and `hf.co/mradermacher/gte-large-GGUF:Q8_0`) and existing Python packages.
- **Honest Reporting:** Never fabricates metrics, connection statuses, or test results.

## Current Project Structure

```text
Samiksha/
├── samiksha/
│   ├── __init__.py
│   ├── main.py              # FastAPI app, CORS, error handlers, lifespan
│   ├── config.py            # Typed Pydantic settings (.env loader)
│   ├── db.py                # SQLAlchemy + SQLite setup & health check
│   ├── errors.py            # Typed error hierarchy
│   ├── logging_config.py    # Rotating file + console logs with secret redaction
│   ├── cli.py               # CLI entry point (stub for Stage 11)
│   └── api/
│       └── health.py        # GET /api/v1/health, GET /api/v1/status
├── frontend/                # React 19 + Vite + TypeScript + Tailwind v4 + Recharts + Lucide
├── tests/
│   └── test_foundation.py   # Pytest foundation checks (zero model inference)
├── docs/                    # Architecture, setup, roadmap, test results, changelog
├── .env.example
├── .gitignore
└── requirements.txt
```

## Quick Start (Stage 1)

### 1. Environment Configuration
Copy `.env.example` to `.env` if you want to customize settings:

```powershell
Copy-Item .env.example .env
```

Never commit `.env`.

### 2. Run the Backend
Uses already-installed Python 3.12 packages (no `pip install` needed):

```powershell
uvicorn samiksha.main:app --host 127.0.0.1 --port 8000
```

- Health check: `http://127.0.0.1:8000/api/v1/health`
- Runtime status: `http://127.0.0.1:8000/api/v1/status`
- OpenAPI docs: `http://127.0.0.1:8000/docs`

### 3. Run the Frontend

```powershell
cd frontend
npm run dev
```

Open `http://127.0.0.1:5173`. Vite proxies `/api` requests to `http://127.0.0.1:8000`.

### 4. Run Tests & CLI Check

```powershell
python -m pytest -v
python -m samiksha.cli --help
python -m samiksha.cli status
```

## Documentation Index

- [Project Overview](docs/PROJECT_OVERVIEW.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Database Schema](docs/DATABASE_SCHEMA.md)
- [API Documentation](docs/API_DOCUMENTATION.md)
- [Adversarial Testing](docs/ADVERSARIAL_TESTING.md)
- [Verification Engine](docs/VERIFICATION_ENGINE.md)
- [Metrics](docs/METRICS.md)
- [Audit Bundle & Replay](docs/AUDIT_BUNDLE.md)
- [Development Roadmap](docs/DEVELOPMENT_ROADMAP.md)
- [Project Setup](docs/PROJECT_SETUP.md)
- [Test Results](docs/TEST_RESULTS.md)
- [Changelog](docs/CHANGELOG.md)
