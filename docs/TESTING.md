# InsightAI Testing Guide

## Backend Test Suite
Run all unit and integration tests using the virtual environment:
```powershell
.venv\Scripts\python -m pytest tests/ -v
```

### Covered Scenarios
- `tests/test_auth_and_security.py`: JWT auth, API key hashing/masking, security deps.
- `tests/test_mvp_completeness.py`: Email/password register & login, empty/single-col/duplicate-col uploads, non-destructive cleaning & reset, dataset rename, PDF/XLSX/CSV/MD report exports, SQLite persistence roundtrip.
- `tests/test_pipeline.py`: End-to-end ingestion, profiling, dashboard, insights, and story generation.
- `tests/test_business_intelligence.py`, `tests/test_enterprise_features.py`, `tests/test_mongodb_integration.py`, `tests/test_performance.py`, `tests/test_whatif_and_forecasting.py`.

## Frontend Type-Check & Build
```powershell
cd frontend
npx tsc --noEmit
npm run build
```
