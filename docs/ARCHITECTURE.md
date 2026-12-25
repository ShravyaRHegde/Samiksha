# Architecture

## High-Level Design

```mermaid
flowchart LR
  UI["React + Vite Frontend"] -->|"/api/v1/*"| API["FastAPI Backend"]
  CLI["python -m samiksha.cli"] --> CORE["Core Services"]
  API --> CORE
  CORE --> GEN["Adversarial Generator<br/>(Stage 4)"]
  CORE --> RUN["Sequential Execution Runner<br/>(Stage 5)"]
  CORE --> VER["Independent Verifier<br/>(Stage 6)"]
  CORE --> MET["Metrics & Audit Bundle<br/>(Stages 7-8)"]
  CORE --> REM["Remediation Engine<br/>(Stage 10)"]
  RUN --> OLL["Ollama REST Adapter<br/>(qwen2.5:1.5b via httpx)"]
  RUN --> GEM["Gemini REST Adapter<br/>(via httpx)"]
  VER --> KB["SQLite Evidence KB"]
  VER --> GTE["GTE-Large Embeddings<br/>(Optional / English)"]
  API --> DB[("SQLite (WAL mode)")]
```

## Foundation Layer (Stage 1)

- **Configuration (`samiksha/config.py`):** Pydantic `BaseSettings` reading `.env`, wrapping secrets in `SecretStr`, exposing `safe_public_summary()`.
- **Database (`samiksha/db.py`):** SQLAlchemy 2.0 with SQLite pragmas (`foreign_keys=ON`, `journal_mode=WAL`, `busy_timeout=5000`).
- **Logging (`samiksha/logging_config.py`):** Console + rotating file handler (`logs/samiksha.log`, 2 MB × 3 backups) with `SecretRedactionFilter`.
- **Errors (`samiksha/errors.py`):** Typed exception hierarchy (`ProviderError`, `ModelUnavailableError`, `ExecutionTimeoutError`, `ResourceLimitError`, `VerificationFailureError`, `NotFoundError`, `InputValidationError`).
- **Frontend (`frontend/`):** React 19 + Vite + TypeScript + Tailwind CSS v4 + Recharts + Lucide React. Proxies `/api` to FastAPI during dev.

## Model Notes (From Stage 0 Audit)

- `qwen2.5:1.5b` (986 MB, `Q4_K_M`, `completion`/`tools`) — cap `num_ctx` (default `2048`) to protect RAM.
- `hf.co/mradermacher/gte-large-GGUF:Q8_0` (358 MB, `Q8_0`, `embedding` only, `512` max context, `1024` dim, `en` metadata) — English evidence retrieval only unless empirically verified otherwise; runtime `/api/embed` compatibility pending Stage 3/6 approval.
