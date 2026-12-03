"""FastAPI application entry point."""

import logging
import os
import uuid
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.responses import StreamingResponse
from fastapi.websockets import WebSocket, WebSocketDisconnect
from sqlalchemy import func, select
from sqlalchemy.orm import Session

import ai_service
import counter
import problem
import services
import ws_manager
from auth import (
    AdminUser,
    CurrentUser,
    OptionalUser,
    can_access_student,
    router as auth_router,
)
from config import settings
from db import get_db
from graphql_api import graphql_app
from models import Course, Enrollment, Lesson, LessonProgress, Student
from schemas import (
    AskIn,
    AskOut,
    CourseIn,
    CourseOut,
    CourseStats,
    CourseUpdate,
    EnrollmentDetail,
    EnrollmentIn,
    EnrollmentOut,
    HealthOut,
    LessonAdminOut,
    LessonDetailOut,
    LessonIn,
    LessonPublicOut,
    LessonUpdate,
    ProgressIn,
    ProgressOut,
    RecommendIn,
    RecommendOut,
    SearchItem,
    StudentIn,
    StudentOut,
    TicketOut,
    UserOut,
    VALID_LEVELS,
    VALID_SORTS,
)

log = logging.getLogger("api")
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)

app = FastAPI(
    title="Course Catalog API",
    docs_url=None if settings.env == "production" else "/docs",
    redoc_url=None if settings.env == "production" else "/redoc",
    openapi_url=None if settings.env == "production" else "/openapi.json",
)

problem.install(app)
counter.install(app)

from fastapi.middleware.cors import CORSMiddleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin],
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Range"],
    expose_headers=["X-Total-Count", "X-SQL-Queries", "Content-Range", "Accept-Ranges", "Retry-After"],
)

app.include_router(auth_router)
app.include_router(graphql_app, prefix="/graphql")

SessionDep = Annotated[Session, Depends(get_db)]

CHUNK = 1024 * 1024  # 1 MiB
MP4_SIG = b"ftyp"   # bytes 4-7
WEBM_SIG = bytes([0x1A, 0x45, 0xDF, 0xA3])


def pagination(page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100)):
    return {"offset": (page - 1) * page_size, "limit": page_size}


# ── Health ────────────────────────────────────────────────────────────────────

@app.get("/health", response_model=HealthOut)
def health(db: SessionDep):
    try:
        db.execute(select(func.now()))
        return {"status": "ok"}
    except Exception:
        raise HTTPException(503, "Database unavailable")


@app.get("/me", response_model=UserOut)
def get_me(user: CurrentUser):
    return user


# ── Courses ───────────────────────────────────────────────────────────────────

def _course_extras(db: Session, course_id: str) -> dict:
    lesson_count = db.scalar(
        select(func.count(Lesson.id)).where(
            Lesson.course_id == course_id, Lesson.video_key.is_not(None)
        )
    ) or 0
    duration = db.scalar(
        select(func.coalesce(func.sum(Lesson.duration_seconds), 0)).where(
            Lesson.course_id == course_id, Lesson.video_key.is_not(None)
        )
    ) or 0
    enrolled = db.scalar(
        select(func.count(Enrollment.id)).where(Enrollment.course_id == course_id)
    ) or 0
    return {"lesson_count": lesson_count, "duration_seconds": duration, "enrolled_count": enrolled}


def _course_out(c: Course, db: Session) -> CourseOut:
    return CourseOut(**c.__dict__, **_course_extras(db, c.id))


@app.get("/courses", response_model=list[CourseOut])
def list_courses(
    response: Response,
    db: SessionDep,
    is_elective: bool | None = None,
    level: str | None = None,
    sort: str = "popular",
    p: dict = Depends(pagination),
):
    if level is not None and level not in VALID_LEVELS:
        raise HTTPException(422, f"level must be one of {VALID_LEVELS}")
    if sort not in VALID_SORTS:
        raise HTTPException(422, f"sort must be one of {VALID_SORTS}")

    stmt = select(Course)
    if is_elective is not None:
        stmt = stmt.where(Course.is_elective == is_elective)
    if level is not None:
        stmt = stmt.where(Course.level == level)
    stmt = stmt.order_by(Course.title) if sort == "title" else stmt.order_by(Course.likes.desc(), Course.id)

    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    response.headers["X-Total-Count"] = str(total)

    courses = db.scalars(stmt.limit(p["limit"]).offset(p["offset"])).all()
    return [_course_out(c, db) for c in courses]


@app.get("/courses/{course_id}", response_model=CourseOut)
def get_course(course_id: str, db: SessionDep, user: OptionalUser = None):
    c = db.get(Course, course_id)
    if c is None:
        raise services.ServiceError("COURSE_NOT_FOUND", "Course not found")
    out = _course_out(c, db)
    # Attach whether current user has liked this course
    if user is not None:
        from models import CourseLike
        liked = db.get(CourseLike, (user.id, course_id)) is not None
        out.model_fields_set  # touch to ensure it's a dict
        # Return as dict with extra field
        d = out.model_dump(by_alias=True)
        d["userLiked"] = liked
        from fastapi.responses import JSONResponse
        return JSONResponse(d)
    return out


@app.post("/courses", response_model=CourseOut, status_code=201)
def create_course(data: CourseIn, db: SessionDep, _: AdminUser):
    if data.level not in VALID_LEVELS:
        raise HTTPException(422, f"level must be one of {VALID_LEVELS}")
    c = services.create_course(db, id=data.id, title=data.title,
                                description=data.description, credits=data.credits,
                                is_elective=data.is_elective, level=data.level)
    _schedule_embedding(c.id, c.title, c.description, c.level)
    return _course_out(c, db)


@app.put("/courses/{course_id}", response_model=CourseOut)
def update_course(course_id: str, data: CourseUpdate, db: SessionDep, _: AdminUser):
    if data.level is not None and data.level not in VALID_LEVELS:
        raise HTTPException(422, f"level must be one of {VALID_LEVELS}")
    updates = data.model_dump(exclude_none=True)
    c = services.update_course(db, course_id, **updates)
    _schedule_embedding(c.id, c.title, c.description, c.level)
    return _course_out(c, db)


@app.delete("/courses/{course_id}", status_code=204)
async def delete_course(course_id: str, db: SessionDep, _: AdminUser):
    services.delete_course(db, course_id)
    await ws_manager.broadcast({"type": "course.deleted", "courseId": course_id})


@app.post("/courses/{course_id}/like", response_model=CourseOut)
async def like_course(course_id: str, db: SessionDep, user: CurrentUser):
    c = services.like_course(db, course_id, user.id)
    await ws_manager.broadcast({"type": "course.liked", "courseId": course_id, "likes": c.likes})
    return _course_out(c, db)


@app.get("/courses/{course_id}/similar")
async def similar_courses(
    course_id: str,
    db: SessionDep,
    limit: int = Query(default=4, ge=1, le=10),
):
    from models import CourseEmbedding
    from ai_service import cosine
    this_emb = db.get(CourseEmbedding, course_id)
    if this_emb is None:
        return []
    all_embs = db.scalars(
        select(CourseEmbedding).where(CourseEmbedding.course_id != course_id)
    ).all()
    scored = []
    for emb in all_embs:
        score = cosine(this_emb.embedding, emb.embedding)
        scored.append((score, emb.course_id))
    scored.sort(reverse=True)
    top = scored[:limit]
    result = []
    for score, cid in top:
        c = db.get(Course, cid)
        if c:
            result.append({
                "courseId": cid,
                "title": c.title,
                "level": c.level,
                "credits": c.credits,
                "score": round(score, 3),
            })
    return result


# ── Favorites ─────────────────────────────────────────────────────────────────

@app.post("/favorites", status_code=201)
def add_favorite(
    data: dict,
    db: SessionDep,
    user: CurrentUser,
):
    from models import Favorite
    if user.student_id is None:
        raise HTTPException(403, "No student profile")
    course_id = data.get("courseId") or data.get("course_id")
    if not course_id:
        raise HTTPException(422, "courseId required")
    if db.get(Course, course_id) is None:
        raise services.ServiceError("COURSE_NOT_FOUND", "Course not found")
    existing = db.get(Favorite, (user.student_id, course_id))
    if existing:
        raise services.ServiceError("ALREADY_FAVORITED", "Already in favorites")
    db.add(Favorite(student_id=user.student_id, course_id=course_id))
    services._commit(db)
    return {"studentId": user.student_id, "courseId": course_id}


@app.delete("/favorites/{course_id}", status_code=204)
def remove_favorite(course_id: str, db: SessionDep, user: CurrentUser):
    from models import Favorite
    if user.student_id is None:
        raise HTTPException(403, "No student profile")
    fav = db.get(Favorite, (user.student_id, course_id))
    if fav is None:
        raise services.ServiceError("FAVORITE_NOT_FOUND", "Not in favorites")
    db.delete(fav)
    services._commit(db)


@app.get("/favorites")
def list_favorites(db: SessionDep, user: CurrentUser):
    from models import Favorite
    if user.student_id is None:
        return []
    favs = db.scalars(
        select(Favorite).where(Favorite.student_id == user.student_id)
    ).all()
    result = []
    for f in favs:
        c = db.get(Course, f.course_id)
        if c:
            result.append({
                "courseId": c.id, "title": c.title, "level": c.level,
                "credits": c.credits, "likes": c.likes,
            })
    return result


# ── Lessons ───────────────────────────────────────────────────────────────────

@app.get("/courses/{course_id}/lessons")
def list_lessons(course_id: str, db: SessionDep, user: OptionalUser):
    if db.get(Course, course_id) is None:
        raise services.ServiceError("COURSE_NOT_FOUND", "Course not found")
    is_admin = user is not None and user.role == "admin"
    stmt = select(Lesson).where(Lesson.course_id == course_id).order_by(Lesson.position, Lesson.id)
    if not is_admin:
        stmt = stmt.where(Lesson.video_key.is_not(None))
    lessons = db.scalars(stmt).all()
    if is_admin:
        return [LessonAdminOut(
            id=l.id, position=l.position, title=l.title,
            duration_seconds=l.duration_seconds, is_preview=l.is_preview,
            description=l.description, has_video=l.has_video,
            video_type=l.video_type, video_size=l.video_size, course_id=l.course_id,
        ) for l in lessons]
    return [LessonPublicOut(
        id=l.id, position=l.position, title=l.title,
        duration_seconds=l.duration_seconds, is_preview=l.is_preview,
    ) for l in lessons]


@app.post("/courses/{course_id}/lessons", status_code=201)
def create_lesson(course_id: str, data: LessonIn, db: SessionDep, _: AdminUser):
    l = services.create_lesson(db, course_id, title=data.title, description=data.description,
                                duration_seconds=data.duration_seconds,
                                position=data.position, is_preview=data.is_preview)
    return LessonDetailOut(id=l.id, course_id=l.course_id, position=l.position,
                           title=l.title, description=l.description,
                           duration_seconds=l.duration_seconds,
                           is_preview=l.is_preview, has_video=l.has_video)


@app.get("/lessons/{lesson_id}")
def get_lesson(lesson_id: int, db: SessionDep, user: OptionalUser):
    lesson = db.get(Lesson, lesson_id)
    # Draft (no video) is invisible to non-admins
    if lesson is None or (not lesson.has_video and (user is None or user.role != "admin")):
        raise services.ServiceError("LESSON_NOT_FOUND", "Lesson not found")
    if user is None:
        raise HTTPException(401, "Not authenticated")
    if user.role != "admin":
        if not lesson.is_preview:
            enrolled = db.scalar(select(Enrollment).where(
                Enrollment.course_id == lesson.course_id,
                Enrollment.student_id == user.student_id,
            ))
            if enrolled is None:
                raise HTTPException(403, "Not enrolled in this course")
    return LessonDetailOut(id=lesson.id, course_id=lesson.course_id, position=lesson.position,
                           title=lesson.title, description=lesson.description,
                           duration_seconds=lesson.duration_seconds,
                           is_preview=lesson.is_preview, has_video=lesson.has_video)


@app.put("/lessons/{lesson_id}")
def update_lesson(lesson_id: int, data: LessonUpdate, db: SessionDep, _: AdminUser):
    updates = data.model_dump(exclude_none=True)
    l = services.update_lesson(db, lesson_id, **updates)
    return LessonDetailOut(id=l.id, course_id=l.course_id, position=l.position,
                           title=l.title, description=l.description,
                           duration_seconds=l.duration_seconds,
                           is_preview=l.is_preview, has_video=l.has_video)


@app.delete("/lessons/{lesson_id}", status_code=204)
def delete_lesson(lesson_id: int, db: SessionDep, _: AdminUser):
    services.delete_lesson(db, lesson_id)


@app.put("/lessons/{lesson_id}/video")
async def upload_video(lesson_id: int, request: Request, db: SessionDep, user: CurrentUser):
    if user.role != "admin":
        raise HTTPException(403, "Admin role required")
    lesson = db.get(Lesson, lesson_id)
    if lesson is None:
        raise services.ServiceError("LESSON_NOT_FOUND", "Lesson not found")

    max_bytes = settings.max_video_mb * 1024 * 1024
    os.makedirs(settings.video_dir, exist_ok=True)
    tmp_key = f"tmp_{uuid.uuid4()}"
    tmp_path = os.path.join(settings.video_dir, tmp_key)

    sig_buf = b""
    total = 0
    detected: str | None = None
    try:
        with open(tmp_path, "wb") as f:
            async for chunk in request.stream():
                total += len(chunk)
                if total > max_bytes:
                    raise services.ServiceError("VIDEO_TOO_LARGE",
                                                f"Max {settings.max_video_mb} MB")
                f.write(chunk)
                if len(sig_buf) < 12:
                    sig_buf += chunk

        if len(sig_buf) >= 8 and sig_buf[4:8] == MP4_SIG:
            detected = "mp4"
        elif sig_buf[:4] == WEBM_SIG:
            detected = "webm"
        else:
            raise services.ServiceError("UNSUPPORTED_VIDEO_TYPE", "File is not MP4 or WebM")

        final_key = f"{uuid.uuid4()}.{detected}"
        final_path = os.path.join(settings.video_dir, final_key)
        os.rename(tmp_path, final_path)
        lesson = services.save_video(db, lesson_id, final_key, detected, total)
        return LessonDetailOut(id=lesson.id, course_id=lesson.course_id,
                               position=lesson.position, title=lesson.title,
                               description=lesson.description,
                               duration_seconds=lesson.duration_seconds,
                               is_preview=lesson.is_preview, has_video=True)
    except Exception:
        if os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass
        raise


@app.get("/lessons/{lesson_id}/video")
async def stream_video(lesson_id: int, request: Request, db: SessionDep, user: OptionalUser):
    if user is None:
        raise HTTPException(401, "Not authenticated")
    lesson = db.get(Lesson, lesson_id)
    if lesson is None:
        raise services.ServiceError("LESSON_NOT_FOUND", "Lesson not found")
    if not lesson.has_video:
        raise services.ServiceError("VIDEO_NOT_FOUND", "Video not found")
    if user.role != "admin":
        if not lesson.is_preview:
            enrolled = db.scalar(select(Enrollment).where(
                Enrollment.course_id == lesson.course_id,
                Enrollment.student_id == user.student_id,
            ))
            if enrolled is None:
                raise HTTPException(403, "Not enrolled")

    path = os.path.join(settings.video_dir, lesson.video_key)
    if not os.path.exists(path):
        log.error("Video file missing: %s (lesson %d)", path, lesson_id)
        raise services.ServiceError("VIDEO_NOT_FOUND", "Video not found")

    file_size = os.path.getsize(path)
    ctype = f"video/{lesson.video_type}"
    hdrs = {
        "Accept-Ranges": "bytes",
        "X-Content-Type-Options": "nosniff",
        "Cache-Control": "private",
    }
    range_hdr = request.headers.get("range")

    def _iter(start: int, end: int):
        with open(path, "rb") as f:
            f.seek(start)
            remaining = end - start + 1
            while remaining > 0:
                chunk = f.read(min(CHUNK, remaining))
                if not chunk:
                    break
                remaining -= len(chunk)
                yield chunk

    if range_hdr:
        try:
            unit, rng = range_hdr.split("=", 1)
            assert unit == "bytes"
            s_str, e_str = rng.split("-", 1)
            if s_str == "" and e_str:
                start = max(0, file_size - int(e_str))
                end = file_size - 1
            elif e_str == "":
                start, end = int(s_str), file_size - 1
            else:
                start, end = int(s_str), int(e_str)
        except Exception:
            return Response(status_code=416,
                            headers={"Content-Range": f"bytes */{file_size}"})
        if start > end or start >= file_size or end >= file_size:
            return Response(status_code=416,
                            headers={"Content-Range": f"bytes */{file_size}"})
        hdrs["Content-Range"] = f"bytes {start}-{end}/{file_size}"
        hdrs["Content-Length"] = str(end - start + 1)
        return StreamingResponse(_iter(start, end), status_code=206,
                                 headers=hdrs, media_type=ctype)

    hdrs["Content-Length"] = str(file_size)
    return StreamingResponse(_iter(0, file_size - 1), status_code=200,
                             headers=hdrs, media_type=ctype)


# ── Progress ──────────────────────────────────────────────────────────────────

@app.put("/lessons/{lesson_id}/progress")
def set_progress(lesson_id: int, data: ProgressIn, db: SessionDep, user: CurrentUser):
    lesson = db.get(Lesson, lesson_id)
    if lesson is None:
        raise services.ServiceError("LESSON_NOT_FOUND", "Lesson not found")
    if user.role == "admin" or user.student_id is None:
        raise HTTPException(403, "Only enrolled students can set progress")
    enrolled = db.scalar(select(Enrollment).where(
        Enrollment.course_id == lesson.course_id,
        Enrollment.student_id == user.student_id,
    ))
    if enrolled is None:
        raise HTTPException(403, "Not enrolled in this course")
    services.set_lesson_progress(db, lesson_id, user.student_id, data.completed)
    return {"lessonId": lesson_id, "completed": data.completed}


@app.get("/courses/{course_id}/progress", response_model=ProgressOut)
def get_progress(course_id: str, db: SessionDep, user: CurrentUser):
    if db.get(Course, course_id) is None:
        raise services.ServiceError("COURSE_NOT_FOUND", "Course not found")
    if user.student_id is None:
        return ProgressOut(completed_lesson_ids=[], completed_lessons=0,
                           total_lessons=0, percent=0, next_lesson_id=None)
    r = services.get_course_progress(db, course_id, user.student_id)
    return ProgressOut(completed_lesson_ids=r["completedLessonIds"],
                       completed_lessons=r["completedLessons"],
                       total_lessons=r["totalLessons"],
                       percent=r["percent"],
                       next_lesson_id=r["nextLessonId"])


# ── Enrollments ───────────────────────────────────────────────────────────────

@app.post("/enrollments", response_model=EnrollmentOut, status_code=201)
async def create_enrollment(data: EnrollmentIn, db: SessionDep, user: CurrentUser):
    if not can_access_student(user, data.student_id):
        raise HTTPException(403, "Cannot enroll another student")
    enrollment = services.enroll(db, data.course_id, data.student_id)
    enrolled_count = db.scalar(select(func.count(Enrollment.id)).where(
        Enrollment.course_id == data.course_id)) or 0
    await ws_manager.broadcast({"type": "enrollment.created",
                                 "courseId": data.course_id, "enrolled": enrolled_count})
    return enrollment


@app.delete("/enrollments/{enrollment_id}", status_code=204)
async def delete_enrollment(enrollment_id: int, db: SessionDep, user: CurrentUser):
    enrollment = db.get(Enrollment, enrollment_id)
    if enrollment is None:
        raise services.ServiceError("ENROLLMENT_NOT_FOUND", "Enrollment not found")
    course_id = enrollment.course_id
    services.unenroll(db, enrollment_id, user)
    enrolled_count = db.scalar(select(func.count(Enrollment.id)).where(
        Enrollment.course_id == course_id)) or 0
    await ws_manager.broadcast({"type": "enrollment.deleted",
                                 "courseId": course_id, "enrolled": enrolled_count})


@app.get("/enrollments", response_model=list[EnrollmentDetail])
def list_enrollments(db: SessionDep, _: AdminUser):
    rows = db.execute(
        select(Enrollment.id, Enrollment.course_id, Course.title.label("course_title"),
               Enrollment.student_id, Student.name.label("student_name"), Enrollment.enrolled_at)
        .join(Enrollment.course).join(Enrollment.student).order_by(Enrollment.id)
    ).all()
    return [EnrollmentDetail(id=r.id, course_id=r.course_id, course_title=r.course_title,
                             student_id=r.student_id, student_name=r.student_name,
                             enrolled_at=r.enrolled_at) for r in rows]


# ── Students ──────────────────────────────────────────────────────────────────

@app.get("/students/{student_id}", response_model=StudentOut)
def get_student(student_id: int, db: SessionDep, user: CurrentUser):
    if not can_access_student(user, student_id):
        raise HTTPException(403, "Access denied")
    s = db.get(Student, student_id)
    if s is None:
        raise services.ServiceError("STUDENT_NOT_FOUND", "Student not found")
    return s


@app.get("/students/{student_id}/enrollments", response_model=list[EnrollmentDetail])
def list_student_enrollments(student_id: int, db: SessionDep, user: CurrentUser):
    if not can_access_student(user, student_id):
        raise HTTPException(403, "Access denied")
    if db.get(Student, student_id) is None:
        raise services.ServiceError("STUDENT_NOT_FOUND", "Student not found")
    rows = db.execute(
        select(Enrollment.id, Enrollment.course_id, Course.title.label("course_title"),
               Enrollment.student_id, Student.name.label("student_name"), Enrollment.enrolled_at)
        .join(Enrollment.course).join(Enrollment.student)
        .where(Enrollment.student_id == student_id).order_by(Enrollment.id)
    ).all()
    return [EnrollmentDetail(id=r.id, course_id=r.course_id, course_title=r.course_title,
                             student_id=r.student_id, student_name=r.student_name,
                             enrolled_at=r.enrolled_at) for r in rows]


@app.post("/students", response_model=StudentOut, status_code=201)
def create_student(data: StudentIn, db: SessionDep, _: AdminUser):
    return services.create_student(db, data.name, data.email)


# ── Stats ─────────────────────────────────────────────────────────────────────

@app.get("/stats/courses", response_model=list[CourseStats])
def course_stats(db: SessionDep):
    rows = db.execute(
        select(Course.id.label("course_id"), func.count(Enrollment.id).label("enrolled"))
        .outerjoin(Course.enrollments).group_by(Course.id)
        .order_by(func.count(Enrollment.id).desc(), Course.id)
    ).all()
    return [CourseStats(course_id=r.course_id, enrolled=r.enrolled) for r in rows]


# ── WebSocket ─────────────────────────────────────────────────────────────────

@app.post("/ws/ticket", response_model=TicketOut)
def get_ws_ticket(user: CurrentUser):
    return {"ticket": ws_manager.create_ticket(user.id)}


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    origin = websocket.headers.get("origin", "")
    if origin and origin != settings.frontend_origin:
        await websocket.close(code=4403)
        return

    ticket = websocket.query_params.get("ticket")
    if not ticket:
        await websocket.close(code=4401)
        return

    user_id = ws_manager.consume_ticket(ticket)
    if user_id is None:
        await websocket.close(code=4401)
        return

    await websocket.accept()
    if not await ws_manager.add_connection(user_id, websocket):
        await websocket.close(code=4429)
        return

    try:
        while True:
            try:
                data = await websocket.receive_json()
            except Exception:
                break
            if len(str(data)) > 1024:
                await websocket.close(code=1008)
                break
            if data.get("type") == "ping":
                await websocket.send_json({"type": "pong"})
            else:
                await websocket.close(code=1008)
                break
    except WebSocketDisconnect:
        pass
    finally:
        await ws_manager.remove_connection(user_id, websocket)


# ── AI ────────────────────────────────────────────────────────────────────────

@app.post("/ai/recommend", response_model=RecommendOut)
async def ai_recommend(data: RecommendIn, db: SessionDep, user: CurrentUser):
    ai_service.check_ai_rate(user.id)
    enrolled_ids: list[str] = []
    if user.student_id:
        enrolled_ids = list(db.scalars(
            select(Enrollment.course_id).where(Enrollment.student_id == user.student_id)
        ).all())
    result = await ai_service.recommend(db, data.interests, enrolled_ids)
    from schemas import RecommendItem
    recs = [RecommendItem(course_id=r["course_id"], reason=r["reason"])
            for r in result["recommendations"]]
    return RecommendOut(recommendations=recs, mode=result["mode"], model=result["model"])


@app.post("/ai/ask", response_model=AskOut)
async def ai_ask(data: AskIn, db: SessionDep, user: CurrentUser):
    ai_service.check_ai_rate(user.id)
    result = await ai_service.ask(db, data.question)
    from schemas import SourceItem
    sources = [SourceItem(course_id=s["course_id"], title=s["title"], score=s["score"])
               for s in result["sources"]]
    return AskOut(answer=result["answer"], sources=sources)


@app.get("/search", response_model=list[SearchItem])
async def search(
    db: SessionDep,
    user: CurrentUser,
    q: str = Query(min_length=2, max_length=200),
    limit: int = Query(default=5, ge=1, le=10),
):
    ai_service.check_ai_rate(user.id)
    results = await ai_service.search_courses(db, q, limit)
    return [SearchItem(course_id=r["course_id"], title=r["title"], score=r["score"])
            for r in results]


# ── Embedding background helper ────────────────────────────────────────────────

def _schedule_embedding(course_id: str, title: str, description: str, level: str) -> None:
    import asyncio
    try:
        loop = asyncio.get_event_loop()
        loop.create_task(_update_embedding(course_id, title, description, level))
    except RuntimeError:
        pass


async def _update_embedding(course_id: str, title: str, description: str, level: str) -> None:
    try:
        from db import SessionLocal
        from models import CourseEmbedding
        from ai_service import content_hash, get_embedding
        text = f"{title} {description} {level}"
        chash = content_hash(text)
        vec = await get_embedding(text)
        model_name = settings.openai_embedding_model if settings.ai_mode == "live" else "mock"
        with SessionLocal() as db:
            existing = db.get(CourseEmbedding, course_id)
            if existing is None:
                db.add(CourseEmbedding(course_id=course_id, model=model_name,
                                       content_hash=chash, embedding=vec))
            else:
                existing.model = model_name
                existing.content_hash = chash
                existing.embedding = vec
            db.commit()
    except Exception as e:
        log.warning("Embedding update failed for %s: %s", course_id, e)
