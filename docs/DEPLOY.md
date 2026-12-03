# Deployment Guide (Render.com)

## Prerequisites
- GitHub repository with the project
- Render.com account (free tier)

## Steps

### 1. Database (PostgreSQL)
- Render Dashboard → New → PostgreSQL
- Name: course-catalog-db
- Copy the Internal Database URL

### 2. API Service (Web Service)
- New → Web Service → connect GitHub repo
- Root Directory: `course-catalog-api`
- Runtime: Python 3
- Build Command: `pip install -r requirements.txt`  
- Start Command: `alembic upgrade head && python seed_users.py && uvicorn main:app --host 0.0.0.0 --port $PORT`
- Environment variables:
  - `DATABASE_URL` = internal DB URL from step 1
  - `SECRET_KEY` = generate with `python -c "import secrets; print(secrets.token_hex(32))"`
  - `ENV` = `production`
  - `FRONTEND_ORIGIN` = your frontend URL (set after creating frontend service)
  - `AI_MODE` = `mock`
  - `VIDEO_DIR` = `/data/videos`
- Add a Disk: mount path `/data/videos`, 1 GB

### 3. Frontend Service (Web Service)  
- New → Web Service → same repo
- Root Directory: `course-catalog`
- Runtime: Node
- Build Command: `npm ci --legacy-peer-deps && npm run build`
- Start Command: `node .next/standalone/server.js`
- Environment variables:
  - `API_URL` = internal URL of API service
  - `FRONTEND_ORIGIN` = this service's URL
  - `NEXT_PUBLIC_WS_URL` = `wss://your-api-url/ws`

### 4. After deployment
- Update `FRONTEND_ORIGIN` in API service with actual frontend URL
- Update `NEXT_PUBLIC_WS_URL` with actual API URL
- Verify: visit frontend URL, check /health endpoint

## Notes
- Free tier services spin down after 15 min inactivity (cold start ~30s)
- Video storage persists on the disk mount
- Production mode: /docs is disabled, demo passwords don't work
- Set ADMIN_EMAIL and ADMIN_PASSWORD env vars for first admin account
