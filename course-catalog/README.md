# Course Catalog

Семестровый проект по дисциплине **Advanced Web Technologies** (Лабораторная работа №5).

## How to run

Start the backend first, then the frontend.

**Backend** (in `course-catalog-api/`):
```bash
source .venv/bin/activate   # Windows: .venv\Scripts\Activate.ps1
fastapi dev main.py
```

**Frontend** (in `course-catalog/`):
```bash
npm run dev
```

Open [http://localhost:3000](http://localhost:3000).

## Environment variables

Create a `.env.local` file in the root of `course-catalog/` (next to `package.json`):

```
API_URL=http://localhost:8000
NEXT_PUBLIC_API_URL=http://localhost:8000
```

- `API_URL` — used by Server Components (`getCourses`, `getCourse`). Never exposed to the browser.
- `NEXT_PUBLIC_API_URL` — bundled into client JavaScript. Used by `ElectiveFilter`, `LikeButton`, and `EnrollForm`.

## Decisions

**Why `generateStaticParams` was removed:** When data lives in the backend, Next.js would call `getCourses()` at build time to pre-build course pages. With the backend off, the build fails with `ECONNREFUSED`. Since course data can change without a frontend rebuild, it's better to render these pages on demand (`ƒ` in the build table) rather than freeze them at build time.

**Why the like has no preflight but the enrollment does:** The like is a `POST` with no request body and no custom headers — it counts as a "simple request" under the CORS spec, so the browser sends it directly. The enrollment sends `Content-Type: application/json`, which takes the request beyond the "simple" kind and triggers a preflight `OPTIONS` request first.

## Breakage journal

### Breakage 1: CORS middleware removed entirely

- What I did: commented out the entire `app.add_middleware(CORSMiddleware, ...)` block
- Console: `Access to fetch at 'http://localhost:8000/courses' from origin 'http://localhost:3000' has been blocked by CORS policy: No 'Access-Control-Allow-Origin' header is present on the requested resource`
- Network: `GET /courses` — red, "CORS error" (backend log still shows `200 OK`); `POST /like` — red, same message (backend log shows `200 OK`, counter incremented server-side); `OPTIONS /enrollments` — `405`, POST never sent
- Cause: No `access-control-allow-origin` header in responses — the middleware was not attached
- How I found it: Step 3 of the algorithm — checked Response Headers, the header was absent; step 4 — OPTIONS returned 405, confirming the middleware is missing entirely
- Note: `/courses` page (Server Component) continued to work because its request is made by the Next.js server, not the browser — CORS doesn't apply to server-to-server requests

### Breakage 2: Trailing slash in allow_origins

- What I did: changed `allow_origins=["http://localhost:3000"]` to `allow_origins=["http://localhost:3000/"]`
- Console: same "No 'Access-Control-Allow-Origin' header is present" message for `/filter` and the like
- Network: `GET /courses` — red; `OPTIONS /enrollments` — `400` (not 405 as in breakage 1), POST never sent; Console for the form: `Response to preflight request doesn't pass access control check: No 'Access-Control-Allow-Origin' header is present on the requested resource`
- Cause: `"http://localhost:3000/"` with a trailing slash does not match any real origin — origins have no path component
- How I found it: Step 4 — OPTIONS returned 400 (not 405), meaning the middleware is present but is rejecting the origin. Running `curl -X OPTIONS` showed `Disallowed CORS origin` in the body. Compared `allow_origins` value character-by-character with the browser's Origin header

### Breakage 3: allow_methods removed

- What I did: deleted the `allow_methods=["*"]` line entirely
- Console: `/filter` and `GET /like` worked fine; for the form: `Response to preflight request doesn't pass access control check: It does not have HTTP ok status`
- Network: `GET /courses` — green (200); `POST /like` — green (200, it's a simple request); `OPTIONS /enrollments` — `400`, POST never sent
- Cause: Without `allow_methods`, only GET is allowed by default. POST is rejected in the preflight
- How I found it: Step 3 — `access-control-allow-origin` was present, so the origin was fine. Step 4 — OPTIONS returned 400. The `curl` preflight showed `Disallowed CORS method` and `access-control-allow-methods: GET` in the response

### Breakage 4: Frontend opened at 127.0.0.1 instead of localhost

- What I did: opened `http://127.0.0.1:3000/filter` instead of `http://localhost:3000/filter`; added `allowedDevOrigins: ["127.0.0.1"]` to `next.config.ts` so Next.js served the page
- Console: `Access to fetch at 'http://localhost:8000/courses' from origin 'http://127.0.0.1:3000' has been blocked by CORS policy: No 'Access-Control-Allow-Origin' header is present…`
- Network: `GET /courses` — red; backend log shows `200 OK`
- Cause: `localhost` and `127.0.0.1` are different hostnames — different origins. Only `http://localhost:3000` is in `allow_origins`
- How I found it: Step 3 — no `access-control-allow-origin` in the response. The Console message showed `origin 'http://127.0.0.1:3000'`, which didn't match `allow_origins`. Fixed by opening the page at `http://localhost:3000`

### Breakage 5: Python KeyError pretending to be CORS

- What I did: changed `p["offset"]` to `p["ofset"]` in `list_courses`
- Console: `Access to fetch at 'http://localhost:8000/courses' from origin 'http://localhost:3000' has been blocked by CORS policy: No 'Access-Control-Allow-Origin' header is present on the requested resource`
- Network: `GET /courses` — red; backend log shows `500 Internal Server Error` and a Python traceback `KeyError: 'ofset'`
- Cause: Unhandled Python exception → 500 response generated outside CORSMiddleware → no `access-control-*` headers → browser shows the same CORS error. It was NOT a CORS problem
- How I found it: Step 2 — status was 500, not a CORS error in the strict sense. Step 5 — FastAPI terminal showed a Python traceback. The `/courses` page (Server Component) also showed `error.tsx`, which would not happen for a pure CORS issue. Fixed by correcting the typo; CORS config was untouched
