# course-catalog-api

Backend of the course catalog: FastAPI, SQLAlchemy, PostgreSQL, Alembic migrations,
GraphQL on Strawberry, and JWT login with roles (Labs 4–9, "Advanced Web Technologies").

## How to run

You need Python 3.11 or newer and PostgreSQL 16 or newer.

Once, as the `postgres` superuser, create the role and the database:

```sql
CREATE ROLE catalog_app LOGIN PASSWORD 'change-me';
CREATE DATABASE course_catalog OWNER catalog_app;
```

Then, from the project folder:

```bash
# Create and activate a virtual environment
python -m venv .venv
.venv\Scripts\activate        # Windows
# source .venv/bin/activate   # Linux / macOS

# Install dependencies
pip install -r requirements.txt

# Configure the environment
cp .env.example .env
# Edit .env: set DATABASE_URL and generate a SECRET_KEY:
#   python -c "import secrets; print(secrets.token_hex(32))"

# Run migrations
alembic upgrade head

# Load starting data
psql -h localhost -U catalog_app -d course_catalog -v ON_ERROR_STOP=1 -f seed.sql
python seed_users.py   # always run this after seed.sql

# Start the development server
fastapi dev main.py
```

REST docs: http://localhost:8000/docs. GraphiQL: http://localhost:8000/graphql.

> **Note:** `seed.sql` truncates the `users` table. After every run of `seed.sql`
> you must run `python seed_users.py` to restore the demo accounts.

Demo users (teaching passwords; a real project never publishes them):

| E-mail | Role | Password |
|--------|------|----------|
| admin@example.com | admin | admin-demo-password |
| aigerim@example.com | student (student 1) | aigerim-demo-pass |
| daniyar@example.com | student (student 2) | daniyar-demo-pass |
| asel@example.com | student (student 3) | asel-demo-password |

## Access matrix

The codes come from `python try_access.py` (14 of 14 as expected). The "—" cell: the
administrator has no student profile, so there is nobody to enroll "for yourself".

| Request | Anonymous | Student | Administrator |
|---------|-----------|---------|---------------|
| `GET /courses` | 200 | 200 | 200 |
| `GET /me` | 401 | 200 | 200 |
| `GET /enrollments` | 401 | 403 | 200 |
| `POST /enrollments`, for yourself | 401 | 201 | — |
| `POST /enrollments`, for another | 401 | 403 | 201 |

## Open spots

Found by `scan_routes.py` and `scan_graphql.py`; not closed in this lab.

| Route or field | Verdict | How to close it |
|----------------|---------|-----------------|
| `GET /` | by design: health-check endpoint | no need to close it |
| `GET /courses` | by design: the catalog is open to everyone | no need to close it |
| `GET /courses/{id}` | by design: individual course pages are public | no need to close it |
| `POST /courses/{id}/like` | hole: an anonymous caller inflates the counter | `CurrentUser`, one "like" per user |
| `POST /students` | hole: anyone can create student profiles | `AdminUser` dependency |
| `GET /students/{id}` | hole: exposes student name and email to everyone | `CurrentUser`, restrict to self or admin |
| `GET /students/{id}/enrollments` | hole: exposes a student's course history to everyone | `CurrentUser`, restrict to self or admin |
| `GET /stats/courses` | by design: aggregate statistics, no personal data | no need to close it |
| GraphQL `courses` | by design: the catalog is public | no need to close it |
| GraphQL `course` | by design: individual course data is public | no need to close it |
| GraphQL `student` | hole: any authenticated or anonymous user can look up any student by id | `IsAuthenticated`, then `IsSelfOrAdmin` |
| GraphQL `enrollments` | hole: returns all students' enrollments to anyone | `IsAuthenticated` on the query |
| GraphQL `Course.enrollments` | hole: enrollment list reachable through courses | `IsAuthenticated` on the field |
| GraphQL `Student.enrollments` | hole: enrollment list reachable through student | `IsSelfOrAdmin` or `IsAuthenticated` |
| GraphQL `enroll` | hole: anonymous caller can enroll any student | `IsAuthenticated` + owner check in resolver |
| GraphQL `likeCourse` | hole: anonymous caller can like courses | `IsAuthenticated` |

## Threat table

| Where | What can break | How it is covered | How I checked |
|-------|----------------|-------------------|---------------|
| The login form | Timing side-channel: a faster response for an unknown email reveals which addresses are registered | `DUMMY_HASH` is verified on every attempt whether the user exists or not, keeping response time ~100 ms in both cases | `python try_timing.py`: medians within a few ms of each other (~99 ms vs ~99 ms) |
| Passwords and the key | Password leak from a stolen DB; server start with a weak or missing key | Argon2id hashes (64 MiB, 3 passes, 4 threads); `SECRET_KEY` requires ≥32 chars via Pydantic `Field(min_length=32)` and has no default; key excluded from git via `.gitignore` | `python check_users.py`: 4 of 4; `python -c "import config"` with no key → `ValidationError` |
| Token and role | Forged, expired, or unsigned tokens; stale role in a live token | Signature verified with `algorithms=["HS256"]`; `require: [exp, sub, iss]`; `issuer` checked; role read from DB on every request, not from token | `python try_tokens.py`: 9 of 9; experiment 4: role downgrade takes effect immediately without a new token |
| Permissions on objects | BOLA (broken object-level auth): a student enrolling others; forgotten checks on new routes | `can_access_student` in `POST /enrollments`; `AdminUser` on `GET /enrollments`; scanner reads `/openapi.json` and finds new routes automatically | `python try_access.py`: 14 of 14; experiment 5: removing the check → 1 cell fails; `scan_routes.py` lists all open spots |
| Cookie and Next.js | Token theft via XSS or CSRF; forged cookie bypassing proxy | Cookie flags: `httpOnly=true` (JS can't read it), `secure=true`, `sameSite=lax`, `path=/`, `maxAge=900`; two-level check: proxy checks cookie existence, `verifySession()` verifies with the API | Experiment 7: `curl` with forged cookie → proxy passes it, API returns 401, page redirects to `/login` |
| Logout and lifetime | Token stays valid after the browser cookie is deleted | Cookie is deleted; token lifetime is 15 minutes (acceptable window) | Experiment 8: copied token value still accepted by `/me` after logout |

**Deliberately not closed:**

- **Login brute-force limit:** No attempt counter exists. A counter per IP stored in-process doesn't survive restarts and doesn't work across multiple server processes; a database table adds a write on every attempt; a Redis store adds infrastructure. A per-email limit alone is dangerous: an attacker could lock out any user by hammering their address. A proper solution combines an IP-based leaky-bucket counter in a shared store (Redis) with exponential back-off and CAPTCHA after N failures.

- **Token revocation after logout:** The token is valid for up to 15 minutes after the browser cookie is deleted. To reduce this window the options are: (a) shorten `ACCESS_TOKEN_MINUTES` to 1–2 min and add a long-lived refresh token stored in the DB; (b) add a `token_version` integer column to `users`, increment it on logout, and check it in `get_optional_user`—costs one extra `SELECT` per request; (c) keep a `jti` blacklist in Redis—costs one `GET` per request and needs TTL management. For this project `token_version` is the best balance: one column, one query, instant revocation on demand.

## Experiment log

| No. | Experiment | What I saw | Cause | How I fixed it |
|-----|------------|------------|-------|----------------|
| 1 | No key / short key; two hashes of one password | `ValidationError: Field required` without key; `String should have at least 32 characters` with "short"; two hashes of the same password differ, both verify correctly | `Field(min_length=32)` with no default forces the app to refuse startup; Argon2id uses a random salt per hash | Restored the real key in `.env` |
| 2 | Login time with and without `DUMMY_HASH` | With protection: unknown email ~99 ms, known email ~99 ms; without: unknown ~4 ms, known ~97 ms (≈25× difference) | Without `DUMMY_HASH` the hash computation is skipped on a miss, leaking registration status via timing | Restored `DUMMY_HASH` verification in `authenticate` |
| 3 | Nine forged tokens; signature check turned off | All 9 cases pass with protection; with `verify_signature: False`: expired, wrong key, wrong issuer, no exp, edited payload, alg:none all pass (200 admin@example.com) | Each `jwt.decode` argument blocks a specific attack class; disabling verification removes all checks at once | Restored `jwt.decode` with `algorithms`, `issuer`, and `require` |
| 4 | Role changed in DB while token stays the same | `UPDATE role='student'` → next request returns 403; restore to `'admin'` → 200 again, same token throughout | Role is read from the DB on every request via `db.get(User, user_id)`, not cached in the token | No code change needed; this is the correct behavior |
| 5 | Owner check removed from `POST /enrollments` | `try_access.py` shows `201 (want 403)` for "POST /enrollments, for another" with student role | `can_access_student` check missing → server accepted any `studentId` from the request body | Restored the `if not can_access_student(...)` block in `create_enrollment` |
| 6a | Only `students` query closed, not the `email` field | `student(2).email` and `enrollments→student.email` return Daniyar's email to Aigerim | Closing a root query doesn't protect the same data reached via other paths (`student(id)`, `enrollments`) | Moved the check to `StudentType.email` with `permission_classes=[IsSelfOrAdmin]` |
| 6b | Field closed but `email: str` (not `str \| None`) | `{"data": {"student": null}, "errors": [...]}` — the whole student object nulled | A non-nullable field propagates errors up to the nearest nullable parent, wiping the whole object | Changed type to `str \| None` |
| 7 | Forged cookie; protection only in `proxy.ts` | Forged cookie → proxy passes it → `verifySession()` calls API → 401 → redirect to `/login`; with `verifySession` removed, forged cookie opens the page | `proxy.ts` checks only cookie existence; actual verification happens in `verifySession()` next to the data | Restored `verifySession()` in `AccountPage` |
| 8 | Token after "Log out" | Copied token still accepted by `GET /me` after logout; valid for up to 15 minutes | Logging out deletes the browser cookie but the server holds no revocation list; the JWT is stateless | No code change; documented in threat table with two mitigation options |

## Decisions

- **Role from the database, not the token.** `get_optional_user` calls `db.get(User, user_id)` on every authenticated request, reading the current role from the row. The cost is one extra `SELECT` per request. The benefit is instant effect: demoting or deleting a user takes effect on the very next request without waiting for the token to expire (demonstrated in experiment 4). For a service with millions of requests per second you would put the role in the token and shorten its lifetime; for a university catalog the DB hit is acceptable.

- **Permission on the field, not the root query.** `Student.email` carries `permission_classes=[IsSelfOrAdmin]` and has type `str | None`. Putting the check only on `students` leaves two other paths open: `student(id)` and the `enrollments → student` traversal (experiment 6a). A type-level field check fires on every path that reaches that field. The `| None` type is mandatory: when the permission denies, Strawberry returns `null` for the field; without it the error propagates to the nearest nullable ancestor and can null an entire object or list (experiment 6b).

- **Two-level check in the frontend.** `proxy.ts` intercepts requests before the page renders and redirects immediately if there is no cookie — avoiding a full server-side render and API call for obviously anonymous visitors. It cannot verify the token's validity without calling the API, so it is not a security boundary. `verifySession()` is the real check: it presents the token to `/me`, and only if the API confirms the identity does the page receive its data. Experiment 7 shows that removing `verifySession()` lets a forged cookie open the page.
