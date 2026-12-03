"""Recompute embeddings for courses that are missing or stale.

Usage:
    python reindex.py
"""

import asyncio
import logging

from sqlalchemy import select

from ai_service import content_hash, get_embedding
from config import settings
from db import SessionLocal
from models import Course, CourseEmbedding

log = logging.getLogger("reindex")
logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")


async def main() -> None:
    model_name = settings.openai_embedding_model if settings.ai_mode == "live" else "mock"
    updated = 0
    with SessionLocal() as db:
        courses = db.scalars(select(Course)).all()
        for c in courses:
            text = f"{c.title} {c.description} {c.level}"
            chash = content_hash(text)
            existing = db.get(CourseEmbedding, c.id)
            if existing and existing.content_hash == chash and existing.model == model_name:
                continue
            vec = await get_embedding(text)
            if existing is None:
                db.add(CourseEmbedding(course_id=c.id, model=model_name,
                                       content_hash=chash, embedding=vec))
            else:
                existing.model = model_name
                existing.content_hash = chash
                existing.embedding = vec
            updated += 1
            log.info("Updated embedding for %s", c.id)
        db.commit()
    log.info("Done. %d course(s) updated.", updated)


if __name__ == "__main__":
    asyncio.run(main())
