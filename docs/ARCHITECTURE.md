# InsightAI Architecture

## Overview
InsightAI uses a unified single-service web architecture:
- **Frontend**: React 18, TypeScript, Vite, Tailwind CSS, and Apache ECharts, compiled into `backend/static/`.
- **Backend**: Python FastAPI serving REST APIs under `/api/*` and static SPA assets at `/` and `/assets/*`.
- **Analytics Engine**: DuckDB (in-process SQL & aggregations), Pandas (profiling, cleaning, data I/O), and NumPy (statistical & forecasting calculations).
- **Persistence**:
  - `DatasetStore` maintains in-memory DataFrames for fast DuckDB execution, preserves an immutable `original_df` alongside the cleaned `df`, and persists uploaded datasets to SQLite (`INSIGHT_PERSIST_DIR/persisted_datasets.db` or `backend/data/storage/persisted_datasets.db`).
  - `MongoManager` syncs metadata, users, and chat history to MongoDB Atlas when `MONGODB_URI` is set, with automatic in-memory fallback.
- **Security**: Salted PBKDF2-HMAC-SHA256 password hashing, HS256 JWT sessions, SHA-256 API keys, security headers (CSP, HSTS, X-Frame-Options), upload size/type validation, and per-IP rate limiting.
