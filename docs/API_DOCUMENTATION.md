# InsightAI API Documentation

## Health
- `GET /api/health` — Returns service health, active dataset ID, and dataset count.

## Authentication (`/api/auth/*`)
- `POST /api/auth/register` — Register with `name`, `email`, `password` (min 6 chars), `role`. Returns JWT.
- `POST /api/auth/login` — Authenticate with `email` and `password`. Returns JWT.
- `GET /api/auth/me` — Return authenticated user profile (`Authorization: Bearer <token>`).
- `POST /api/auth/demo-google` — 1-click demo login.
- `POST /api/auth/logout` — Close session.

## Datasets (`/api/datasets/*`)
- `GET /api/datasets` — List datasets visible to the current user/session.
- `POST /api/datasets/upload` — Upload CSV, TSV, TXT, XLSX, XLS, Parquet, JSON, SQLite (max 50 MB).
- `GET /api/datasets/{id}` — Dataset schema, quality score, and preview rows.
- `PATCH /api/datasets/{id}` — Rename dataset (`{"name": "..."}`).
- `POST /api/datasets/{id}/reset` — Revert cleaned dataset back to original uploaded data.
- `GET /api/datasets/{id}/export?version=original|cleaned&format=csv|xlsx` — Download original or cleaned dataset.
- `DELETE /api/datasets/{id}` — Delete dataset.

## Data Cleaning (`/api/clean/*`)
- `GET /api/clean/{id}/preview` — Missing values, duplicates, and IQR outlier audit.
- `POST /api/clean/{id}/transform` — Apply deduplication, column drops, imputations, and outlier winsorization (non-destructive; `original_df` is preserved).

## Analytics & Visualizations
- `GET /api/dashboard/{id}` — Auto-recommended KPIs, dimensions, measures, and ECharts specs.
- `POST /api/dashboard/{id}/filter` — Filter dashboard charts via slicers.
- `GET /api/statistics/{id}` — Descriptive statistics for numerical and categorical columns.
- `GET /api/relationships/{id}` — Correlation matrix and feature drivers.
- `GET /api/analytics/{id}/anomalies` — Outlier & anomaly auditing.
- `POST /api/analytics/{id}/what_if` & `POST /api/analytics/{id}/forecast` — Simulation & forecasting.
- `POST /api/sql/execute` — Execute read-only ANSI SQL queries via DuckDB.
- `POST /api/chat` — Natural language AI Business Analyst with DuckDB-backed calculations.

## Reports (`/api/stories/*`)
- `POST /api/stories/{id}` — Generate 8-chapter executive intelligence story.
- `GET /api/stories/{id}/export?format=pdf|xlsx|csv|md` — Export report in PDF, Excel, CSV, or Markdown.
