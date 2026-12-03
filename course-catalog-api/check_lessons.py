from db import SessionLocal
from models import Lesson
from sqlalchemy import select
with SessionLocal() as db:
    lessons = db.scalars(select(Lesson).where(Lesson.video_key.is_not(None))).all()
    for l in lessons:
        print(f"id={l.id} course={l.course_id} pos={l.position} dur={l.duration_seconds}s title={l.title[:40]}")
