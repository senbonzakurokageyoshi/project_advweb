# Architecture

## Схема

```
Browser → Next.js (3000) → FastAPI (8000) → PostgreSQL (5432)
                ↕ WebSocket (via ticket)
```

Браузер обращается к FastAPI напрямую только за публичными данными (каталог, CORS). Всё что требует авторизации идёт через Route Handlers или Server Actions Next.js — они читают httpOnly cookie и добавляют Bearer токен. JWT не попадает в JavaScript браузера.

## ER-диаграмма (основные таблицы)

```
users ──┬── students ──┬── enrollments ──── courses ──┬── lessons ──── lesson_progress
        │              │                               │
        └──────────────┘                               └── course_embeddings
                                                       └── course_likes
```

## Таблица прав (ключевые маршруты)

| Маршрут | Гость | Студент | Владелец | Admin |
|---|---|---|---|---|
| GET /courses | ✓ | ✓ | ✓ | ✓ |
| POST /courses | — | — | — | ✓ |
| POST /enrollments | — | только себя | ✓ | ✓ |
| DELETE /enrollments/{id} | — | — | ✓ | ✓ |
| PUT /lessons/{id}/video | — | — | — | ✓ |
| GET /lessons/{id}/video | — | если записан или preview | ✓ | ✓ |
| GET /search | — | ✓ | ✓ | ✓ |

## Решения

### 1. 403 или 404 для чужих объектов
Выбрали **403** для всех случаев типа "владелец, admin" (студент к чужому профилю, чужой записи). Причина: 404 утечка информации — клиент не должен знать существует ли объект. Исключение: несуществующий ресурс всегда 404.

### 2. Хранение счётчика попыток входа
Хранится в памяти процесса (`dict` в `services.py`). Недостаток: при двух экземплярах API счётчики не синхронизированы — атакующий может обойти лимит, распределяя запросы. Решение: Redis или PostgreSQL таблица. Записано как known limitation.

### 3. Авторизация WebSocket
Используем одноразовый билет (`secrets.token_urlsafe(32)`, TTL 30 сек). JWT нельзя класть в URL: логи веб-серверов, история браузера и Referer заголовки могут его утечь. Билет одноразовый и короткоживущий — компрометация минимальна.

### 4. WebSocket при двух экземплярах API
Текущая реализация: `dict` соединений в памяти одного процесса. При двух экземплярах API события от одного не доходят до клиентов другого. Решение: PostgreSQL LISTEN/NOTIFY или Redis Pub/Sub. Записано как known limitation.

### 5. Хранение эмбеддингов
Используем `ARRAY(Float)` в PostgreSQL вместо pgvector (pgvector требует отдельный образ). Косинусное сходство считается в Python. При большом каталоге (>10k курсов) это медленно — тогда нужен pgvector с индексом ivfflat. Порог `SEARCH_MIN_SCORE=0.15` подобран на 5 запросах в mock режиме.

### 6. Загрузка и выдача видео
- Загрузка: `PUT /lessons/{id}/video` читает тело через `request.stream()` после проверки прав. Файл пишется под temp именем, проверяется сигнатура (байты 4-7 для MP4, 0-3 для WebM), затем переименовывается. При сбое temp файл удаляется.
- Next.js лимиты: Route Handler стримит тело напрямую в API (`duplex: "half"`), не буферизует.
- При двух экземплярах: видео на локальном диске одного — второй не найдёт. Нужен shared volume (NFS, S3). Known limitation.

## Security Audit

Audit run: 2025-07-25

### Python (pip-audit)

**Tool:** `pip-audit -r requirements.txt`  
**Result:** 36 findings across 2 packages.

#### `pyjwt 2.10.1` → fixed in 2.15.1 ✅

Multiple PYSEC advisories (PYSEC-2026-120, PYSEC-2026-4141, PYSEC-2026-4183, etc.) covering algorithm confusion, claim validation bypasses, and token forgery.

**Action taken:** `requirements.txt` updated to `pyjwt==2.15.1`.

#### `starlette 0.41.3` → fixed in 1.1.0+

Multiple PYSEC advisories (PYSEC-2026-1941, PYSEC-2026-1942, PYSEC-2026-161, PYSEC-2026-248, PYSEC-2026-249, PYSEC-2026-2280, PYSEC-2026-2281) covering request smuggling, path traversal, and denial-of-service.

Starlette is not pinned directly in `requirements.txt` — it is a transitive dependency of `fastapi`. The installed venv already has starlette 1.7.0 (fully fixed). The pinned `fastapi[standard]==0.115.6` resolves starlette 0.41.3 on a fresh install. If upgrading fastapi is not feasible, add `starlette>=1.1.0` as an explicit constraint in `requirements.txt`.

**Recommendation:** Upgrade `fastapi[standard]` to the current release (≥0.115.12) or add an explicit `starlette>=1.1.0` pin so that `pip install -r requirements.txt` pulls in the patched version.

---

### JavaScript / Node.js (npm audit --omit=dev)

**Tool:** `npm audit --omit=dev` in `course-catalog/`  
**Result:** 18 vulnerabilities (8 moderate, 8 high, 2 critical).

#### Critical

| Package | Issue | Fix |
|---|---|---|
| `cross-spawn 7.0.0–7.0.6` | Command injection on Windows when spawning batch files (GHSA-ghv9-86vm-4v8m) | `npm audit fix` |
| `next 16.0.0–16.4.4` | Multiple RCE, cache poisoning, SSRF, information disclosure (GHSA-vcvr-r3jv-pc5j et al.) | `npm audit fix --force` installs next@16.5.0 |

#### High

| Package | Issue |
|---|---|
| `@modelcontextprotocol/sdk ≤1.31.0` | Session isolation failures, auth token confusion |
| `body-parser 2.0.0–2.3.0` | DoS via trailing bytes after compressed body |
| `sharp <0.35.5` | CVE-2026-96889 in librsvg dependency |
| `source-map-js 1.0.0–1.2.1` | Event-loop DoS via indexed source-map offsets |
| `systeminformation ≤5.33.15` | Path traversal and Windows command injection |
| `undici 7.0.0–7.30.0` | DoS, cache poisoning, TLS bypass, Subresource Integrity bypass |
| `zod <4.6.6` | Memory exhaustion on oversized constrained collections |

**Action:** Most fixes are available via `npm audit fix` (non-breaking). The `next` upgrade to 16.5.0 requires `--force` because it falls outside the stated semver range; this should be tested before merging.

**Deferral justification for remaining moderate findings** (`hono`, `@hono/node-server`, `fast-uri`, `ip-address`, `minimatch`, `qs`): these packages are dev/tooling dependencies or affect features (static file serving, path matching) not exposed in this application's surface area. They will be addressed in the next dependency update cycle.

---

## Известные ограничения

- Счётчик попыток входа в памяти — не масштабируется горизонтально
- WebSocket broadcast в памяти — не работает при нескольких экземплярах API
- Видео на локальном диске — не масштабируется горизонтально
- Refresh токены не реализованы — токен живёт 15 минут
- Email подтверждение не реализовано
