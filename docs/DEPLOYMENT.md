# InsightAI Web Deployment Guide (Render)

## Architecture
InsightAI deploys as a single Python Web Service on Render (`render.yaml`):
- **Build Command**: `pip install -r requirements.txt && npm install --prefix frontend && npm run build --prefix frontend`
- **Start Command**: `uvicorn backend.main:app --host 0.0.0.0 --port $PORT`
- **Health Check Path**: `/api/health`

## Environment Variables on Render
Configure these in the Render Dashboard → Environment:
- `JWT_SECRET`: Strong random secret for signing JWTs.
- `MONGODB_URI`: (Optional) MongoDB Atlas connection string for persistent user/chat/metadata storage.
- `MONGODB_DATABASE`: `insight_ai`
- `HF_TOKEN` / `GEMINI_API_KEY`: (Optional) LLM API keys for natural-language AI explanations.
- `CORS_ORIGINS`: `*` (or your custom domain).

## Persistent Storage Note (Render Free Tier)
On Render's free tier, the local filesystem is ephemeral across deploys/restarts.
- Sample datasets preload automatically on boot.
- For persistent user uploads across restarts, attach a Render Persistent Disk and set `INSIGHT_PERSIST_DIR=/var/data` (or your mount path) and/or configure `MONGODB_URI`.
