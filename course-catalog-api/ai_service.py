"""AI service: mock mode (no network) and live mode (OpenAI API)."""

import hashlib
import logging
import math
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from config import settings
from models import Course, CourseEmbedding

log = logging.getLogger("api")

_ai_requests: dict[int, list[datetime]] = defaultdict(list)
AI_RATE_LIMIT = 10
AI_RATE_WINDOW = 60


def check_ai_rate(user_id: int) -> None:
    from services import ServiceError
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(seconds=AI_RATE_WINDOW)
    reqs = [t for t in _ai_requests[user_id] if t > cutoff]
    _ai_requests[user_id] = reqs
    if len(reqs) >= AI_RATE_LIMIT:
        raise ServiceError("RATE_LIMITED", "Too many AI requests", retry_after=AI_RATE_WINDOW)
    _ai_requests[user_id].append(now)


# ── Embeddings ────────────────────────────────────────────────────────────────

def _mock_embed(text: str) -> list[float]:
    dim = settings.embedding_dimensions
    vec = [0.0] * dim
    for word in text.lower().split():
        h = int(hashlib.md5(word.encode()).hexdigest(), 16)
        vec[h % dim] += 1.0
    norm = math.sqrt(sum(x * x for x in vec)) or 1.0
    return [x / norm for x in vec]


async def get_embedding(text: str) -> list[float]:
    if settings.ai_mode == "live" and settings.openai_api_key:
        try:
            from openai import AsyncOpenAI
            client = AsyncOpenAI(api_key=settings.openai_api_key)
            resp = await client.embeddings.create(
                model=settings.openai_embedding_model,
                input=text,
                dimensions=settings.embedding_dimensions,
            )
            return resp.data[0].embedding
        except Exception as e:
            log.error("OpenAI embedding error: %s", e)
            raise
    return _mock_embed(text)


def content_hash(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a)) or 1.0
    nb = math.sqrt(sum(x * x for x in b)) or 1.0
    return dot / (na * nb)


# ── Semantic search ───────────────────────────────────────────────────────────

async def search_courses(db: Session, query: str, limit: int = 5) -> list[dict]:
    q_vec = await get_embedding(query)
    embeddings = db.scalars(select(CourseEmbedding)).all()
    results = []
    for emb in embeddings:
        score = cosine(q_vec, emb.embedding)
        if score >= settings.search_min_score:
            results.append({"course_id": emb.course_id, "score": score})
    results.sort(key=lambda x: x["score"], reverse=True)
    results = results[:limit]
    course_ids = [r["course_id"] for r in results]
    courses = {c.id: c for c in db.scalars(select(Course).where(Course.id.in_(course_ids))).all()}
    for r in results:
        r["title"] = courses[r["course_id"]].title if r["course_id"] in courses else ""
    return results


# ── Recommendations ───────────────────────────────────────────────────────────

async def recommend(db: Session, interests: str, enrolled_ids: list[str]) -> dict:
    courses = db.scalars(select(Course)).all()
    catalog = [
        {"id": c.id, "title": c.title, "description": c.description,
         "credits": c.credits, "level": c.level}
        for c in courses if c.id not in enrolled_ids
    ]
    if settings.ai_mode == "live" and settings.openai_api_key:
        return await _live_recommend(interests, catalog)
    return _mock_recommend(interests, catalog)


def _mock_recommend(interests: str, catalog: list[dict]) -> dict:
    keywords = set(interests.lower().split())
    scored = sorted(
        catalog,
        key=lambda c: sum(1 for w in keywords if w in f"{c['title']} {c['description']}".lower()),
        reverse=True,
    )
    recs = [
        {"course_id": c["id"], "reason": f"Matches your interest in {interests[:60]}."}
        for c in scored[:5]
    ]
    return {"recommendations": recs, "mode": "mock", "model": "mock"}


async def _live_recommend(interests: str, catalog: list[dict]) -> dict:
    import json
    from services import ServiceError
    from openai import AsyncOpenAI

    prompt_file = Path(__file__).parent / "prompts" / "advisor.md"
    system = prompt_file.read_text() if prompt_file.exists() else "You are a course advisor."
    catalog_str = json.dumps(catalog[:30], ensure_ascii=False)
    user_msg = f"Interests: {interests}\nCatalog (JSON): {catalog_str}"

    client = AsyncOpenAI(api_key=settings.openai_api_key)
    for attempt in range(2):
        try:
            resp = await client.chat.completions.create(
                model=settings.openai_model,
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": user_msg},
                ],
                max_tokens=512,
                timeout=20,
                response_format={"type": "json_object"},
            )
            data = json.loads(resp.choices[0].message.content or "{}")
            recs, seen = [], set()
            for item in data.get("recommendations", [])[:5]:
                cid = item.get("courseId") or item.get("course_id")
                reason = str(item.get("reason", ""))[:300]
                if cid and cid not in seen and any(c["id"] == cid for c in catalog):
                    recs.append({"course_id": cid, "reason": reason})
                    seen.add(cid)
            if recs:
                return {"recommendations": recs, "mode": "live", "model": settings.openai_model}
        except Exception as e:
            log.warning("AI recommend attempt %d failed: %s", attempt + 1, e)
    raise ServiceError("AI_BAD_RESPONSE", "AI returned an invalid response")


# ── RAG Ask ───────────────────────────────────────────────────────────────────

NO_COURSES = "В каталоге нет подходящих курсов"


async def ask(db: Session, question: str) -> dict:
    results = await search_courses(db, question, limit=4)
    if not results:
        return {"answer": NO_COURSES, "sources": []}

    sources = [{"course_id": r["course_id"], "title": r["title"], "score": r["score"]}
               for r in results]

    if settings.ai_mode != "live" or not settings.openai_api_key:
        answer = "Based on your question, I recommend: " + ", ".join(r["title"] for r in results[:3]) + "."
        return {"answer": answer, "sources": sources}

    return await _live_ask(question, results, sources)


async def _live_ask(question: str, results: list[dict], sources: list[dict]) -> dict:
    from services import ServiceError
    from openai import AsyncOpenAI

    context = "\n".join(f"- {r['title']} (id={r['course_id']})" for r in results)
    client = AsyncOpenAI(api_key=settings.openai_api_key)
    for attempt in range(2):
        try:
            resp = await client.chat.completions.create(
                model=settings.openai_model,
                messages=[
                    {"role": "system",
                     "content": "Answer based ONLY on the courses listed. Be concise."},
                    {"role": "user",
                     "content": f"Courses:\n{context}\n\nQuestion: {question}"},
                ],
                max_tokens=256, timeout=20,
            )
            return {"answer": resp.choices[0].message.content or NO_COURSES, "sources": sources}
        except Exception as e:
            log.warning("AI ask attempt %d failed: %s", attempt + 1, e)
    raise ServiceError("AI_UNAVAILABLE", "AI service unavailable")
