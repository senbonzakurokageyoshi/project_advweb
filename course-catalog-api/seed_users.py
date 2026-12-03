"""Demo data: users, courses, lessons with video, enrollments, progress.

Idempotent: safe to run multiple times — duplicates are skipped.
"""

import asyncio
import os
import shutil
from pathlib import Path

from sqlalchemy import select, text

from ai_service import content_hash, get_embedding
from config import settings
from db import SessionLocal
from models import (
    Course, CourseEmbedding, Enrollment, Lesson,
    LessonProgress, Student, User,
)
from security import password_hash

SAMPLE_MP4 = Path(__file__).parent / "seed" / "sample.mp4"
VIDEO_DIR = Path(settings.video_dir)

USERS = [
    # (email, role, student_email, password)
    ("admin@example.com",   "admin",   None,              "admin-demo-password-123"),
    ("aigerim@example.com", "student", "aigerim@example.com", "aigerim-demo-pass-123"),
    ("daniyar@example.com", "student", "daniyar@example.com", "daniyar-demo-pass-123"),
    ("asel@example.com",    "student", "asel@example.com",    "asel-demo-password-123"),
]

COURSES = [
    ("modern-frontend",      "Modern Frontend: React & Next.js",        "React 19, Server Components, App Router and SSR.",                         5, False, 24, "intermediate"),
    ("backend-fastapi",      "Backend Foundations: FastAPI",            "Async REST APIs in Python with FastAPI and Pydantic.",                     5, False, 19, "intermediate"),
    ("databases-postgresql", "Relational Databases: PostgreSQL",        "Schemas, SQLAlchemy ORM and migrations with Alembic.",                     5, False, 15, "intermediate"),
    ("api-design",           "API Design: REST vs GraphQL",             "Comparing REST and GraphQL in one hands-on project.",                      4, True,  11, "beginner"),
    ("web-security",         "Web Security Essentials",                 "JWT, XSS, CSRF, SQL injection defense and secure headers.",                4, False, 21, "intermediate"),
    ("ai-integration",       "AI/LLM Integration",                      "LLM features in a real app via the OpenAI API.",                           5, True,  32, "beginner"),
    ("devops-docker",        "DevOps with Docker & Compose",            "Containers, multi-stage builds, volumes and health checks.",               3, False,  8, "intermediate"),
    ("typescript-deep",      "TypeScript Deep Dive",                    "Generics, utility types and strict mode patterns.",                        4, False, 14, "advanced"),
    ("ux-design",            "UX Design for Developers",                "Accessibility, design systems and Figma basics.",                          3, True,   6, "beginner"),
    ("testing-web",          "Testing Web Applications",                "Unit, integration and E2E tests with Vitest and Playwright.",              4, False, 10, "intermediate"),
    ("cloud-aws",            "Cloud Basics: AWS",                       "S3, EC2, Lambda and IAM for web developers.",                              5, False,  5, "advanced"),
    ("data-python",          "Data Analysis with Python",               "Pandas, NumPy, Matplotlib and Jupyter for data exploration.",              4, True,   9, "beginner"),
]

# Courses that get lessons with video
LESSON_COURSES = [
    ("modern-frontend", [
        (1, "Introduction to React 19",        "Overview of React 19 features and setup.",             300, True),
        (2, "Server Components in depth",       "Understanding RSC and the data fetch model.",          480, False),
        (3, "Building the App Router",          "File-based routing, layouts and loading states.",      420, False),
    ]),
    ("backend-fastapi", [
        (1, "FastAPI basics",                  "Routes, Pydantic models and dependency injection.",    360, True),
        (2, "Database with SQLAlchemy",        "ORM models, sessions and Alembic migrations.",         540, False),
        (3, "Authentication with JWT",         "Login endpoint, hashing passwords and JWT tokens.",    480, False),
        (4, "GraphQL with Strawberry",         "Schema first GraphQL, DataLoaders and permissions.",   600, False),
    ]),
    ("web-security", [
        (1, "OWASP Top 10 overview",           "The most critical web security risks explained.",      420, True),
        (2, "JWT and session security",        "Secure token design, storage and expiry.",             390, False),
        (3, "XSS and CSRF defence",            "Input escaping, CSP headers and SameSite cookies.",    450, False),
    ]),
]


async def run() -> None:
    VIDEO_DIR.mkdir(parents=True, exist_ok=True)

    with SessionLocal() as db:
        # ── Students ─────────────────────────────────────────────────────────
        student_map: dict[str, int] = {}
        for email, role, student_email, _ in USERS:
            if student_email:
                existing = db.scalar(select(Student).where(Student.email == student_email))
                if existing is None:
                    name = student_email.split("@")[0].capitalize()
                    s = Student(name=name, email=student_email)
                    db.add(s)
                    db.flush()
                    student_map[student_email] = s.id
                else:
                    student_map[student_email] = existing.id

        # ── Users ─────────────────────────────────────────────────────────────
        for email, role, student_email, pwd in USERS:
            if db.scalar(select(User).where(User.email == email)) is None:
                s_id = student_map.get(student_email) if student_email else None
                db.add(User(email=email, password_hash=password_hash.hash(pwd),
                            role=role, student_id=s_id))
        db.flush()

        # ── Courses ───────────────────────────────────────────────────────────
        for cid, title, desc, credits, elective, likes, level in COURSES:
            if db.get(Course, cid) is None:
                db.add(Course(id=cid, title=title, description=desc, credits=credits,
                              is_elective=elective, likes=likes, level=level))
        db.flush()

        # ── Lessons + video ───────────────────────────────────────────────────
        lesson_ids: dict[str, list[int]] = {}
        for course_id, lessons_data in LESSON_COURSES:
            lesson_ids[course_id] = []
            for pos, title, desc, duration, is_preview in lessons_data:
                existing = db.scalar(select(Lesson).where(
                    Lesson.course_id == course_id, Lesson.position == pos
                ))
                if existing is not None:
                    lesson_ids[course_id].append(existing.id)
                    continue

                # Copy sample video
                if SAMPLE_MP4.exists():
                    vkey = f"seed_{course_id}_{pos}.mp4"
                    vpath = VIDEO_DIR / vkey
                    if not vpath.exists():
                        shutil.copy(SAMPLE_MP4, vpath)
                    vsize = vpath.stat().st_size
                    lesson = Lesson(course_id=course_id, position=pos, title=title,
                                    description=desc, duration_seconds=duration,
                                    is_preview=is_preview, video_key=vkey,
                                    video_type="mp4", video_size=vsize)
                else:
                    # Draft lesson if no sample video
                    lesson = Lesson(course_id=course_id, position=pos, title=title,
                                    description=desc, duration_seconds=duration,
                                    is_preview=is_preview)
                db.add(lesson)
                db.flush()
                lesson_ids[course_id].append(lesson.id)

        # ── Enrollments ───────────────────────────────────────────────────────
        ENROLLMENTS = [
            ("modern-frontend",  "aigerim@example.com"),
            ("ai-integration",   "aigerim@example.com"),
            ("modern-frontend",  "daniyar@example.com"),
            ("backend-fastapi",  "daniyar@example.com"),
            ("ai-integration",   "daniyar@example.com"),
            ("ai-integration",   "asel@example.com"),
            ("web-security",     "aigerim@example.com"),
        ]
        enroll_map: dict[tuple, int] = {}
        for course_id, student_email in ENROLLMENTS:
            sid = student_map.get(student_email)
            if sid is None:
                continue
            existing = db.scalar(select(Enrollment).where(
                Enrollment.course_id == course_id, Enrollment.student_id == sid
            ))
            if existing is None:
                e = Enrollment(course_id=course_id, student_id=sid)
                db.add(e)
                db.flush()
                enroll_map[(course_id, student_email)] = e.id
            else:
                enroll_map[(course_id, student_email)] = existing.id

        # ── Partial progress for aigerim on modern-frontend ───────────────────
        aigerim_id = student_map.get("aigerim@example.com")
        mf_lessons = lesson_ids.get("modern-frontend", [])
        if aigerim_id and mf_lessons:
            # Mark first lesson completed
            if db.get(LessonProgress, (aigerim_id, mf_lessons[0])) is None:
                db.add(LessonProgress(student_id=aigerim_id, lesson_id=mf_lessons[0]))

        db.commit()

        # ── Embeddings ────────────────────────────────────────────────────────
        model_name = settings.openai_embedding_model if settings.ai_mode == "live" else "mock"
        courses = db.scalars(select(Course)).all()
        for c in courses:
            existing = db.get(CourseEmbedding, c.id)
            text = f"{c.title} {c.description} {c.level}"
            chash = content_hash(text)
            if existing and existing.content_hash == chash:
                continue
            vec = await get_embedding(text)
            if existing is None:
                db.add(CourseEmbedding(course_id=c.id, model=model_name,
                                       content_hash=chash, embedding=vec))
            else:
                existing.model = model_name
                existing.content_hash = chash
                existing.embedding = vec
        db.commit()

    print("Seed complete.")


if __name__ == "__main__":
    asyncio.run(run())
