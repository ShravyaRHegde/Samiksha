# Project Setup

## Prerequisites (Already Installed on Host)

- Python `3.12.2` with packages listed in `requirements.txt` (no `pip install` needed).
- Node.js `v24.14.1` and npm `11.11.0`.
- Ollama `0.40.25` with:
  - `qwen2.5:1.5b` (~986 MB)
  - `hf.co/mradermacher/gte-large-GGUF:Q8_0` (~358 MB)

## Environment Variables

Copy `.env.example` to `.env`:

```powershell
Copy-Item .env.example .env
```

Key settings:
- `DATABASE_URL`: defaults to `sqlite:///./data/samiksha.db`.
- `OLLAMA_BASE_URL`: defaults to `http://127.0.0.1:11434`.
- `GEMINI_API_KEY`: optional, stored locally only (never committed or exposed to frontend).
- `MAX_TESTS_PER_RUN`, `MAX_RESPONSE_TOKENS`, `REQUEST_TIMEOUT_SECONDS`, `MAX_CONCURRENT_REQUESTS`, `MEMORY_MIN_FREE_MB`: safety limits.

## Running Locally

### Backend
```powershell
uvicorn samiksha.main:app --host 127.0.0.1 --port 8000
```

### Frontend
```powershell
cd frontend
npm run dev
```

### CLI Check
```powershell
python -m samiksha.cli --help
python -m samiksha.cli status
```

### Tests
```powershell
python -m pytest -v
```
