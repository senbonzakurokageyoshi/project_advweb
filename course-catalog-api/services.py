"""Services layer: application rules without HTTP and without GraphQL."""

import logging
import os
from collections import defaultdict
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from models import Course, Enrollment, Lesson, LessonProgress, Student, User

log = logging.getLogger("api")

CONSTRAINT_ERRORS: dict[str, tuple[str, str]] = {
    "students_email_key": ("EMAIL_TAKEN", "Email already in use"),
    "users_email_key": ("EMAIL_TAKEN", "Email already in use"),
    "enrollments_course_id_student_id_key": ("ALREADY_ENROLLED", "Already enrolled"),
    "courses_pkey": ("COURSE_ID_TAKEN", "Course ID already in use"),
    "enrollments_course_id_fkey": ("COURSE_NOT_FOUND", "Course not found"),
    "enrollments_student_id_fkey": ("STUDENT_NOT_FOUND", "Student not found"),
}

# In-memory login attempt store: email -> [datetime, ...]
_login_attempts: dict[str, list[datetime]] = defaultdict(list)
LOGIN_MAX = 5
LOGIN_WINDOW = 15 * 60  # seconds


class ServiceError(Exception):
    def __init__(self, code: str, message: str, retry_after: int | None = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.retry_after = retry_after


def _commit(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        name = exc.orig.diag.constraint_name  # type: ignore[union-attr]
        known = CONSTRAINT_ERRORS.get(name)
        if known is None:
            raise
        raise ServiceError(*known) from exc


# ── Login rate limiting ───────────────────────────────────────────────────────

def check_login_rate(email: str) -> None:
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(seconds=LOGIN_WINDOW)
    attempts = [t for t in _login_attempts[email] if t > cutoff]
    _login_attempts[email] = attempts
    if len(attempts) >= LOGIN_MAX:
        raise ServiceError("RATE_LIMITED", "Too many login attempts", retry_after=LOGIN_WINDOW)


def record_failed_login(email: str) -> None:
    _login_attempts[email].append(datetime.now(timezone.utc))


def clear_login_attempts(email: str) -> None:
    _login_attempts.pop(email, None)


# ── Registration ──────────────────────────────────────────────────────────────

def register(db: Session, email: str, name: str, password: str) -> User:
    from security import password_hash as ph
    from sqlalchemy.exc import IntegrityError

    email = email.lower()
    student = Student(name=name, email=email)
    db.add(student)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise ServiceError("EMAIL_TAKEN", "Email already in use")

    user = User(
        email=email,
        password_hash=ph.hash(password),
        role="student",
        student_id=student.id,
    )
    db.add(user)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise ServiceError("EMAIL_TAKEN", "Email already in use")

    _commit(db)
    return user


# ── Students ──────────────────────────────────────────────────────────────────

def create_student(db: Session, name: str, email: str) -> Student:
    student = Student(name=name, email=email)
    db.add(student)
    _commit(db)
    return student


# ── Courses ───────────────────────────────────────────────────────────────────

def create_course(db: Session, **kwargs) -> Course:
    # Remove any 'likes' field the client might have sent
    kwargs.pop("likes", None)
    course = Course(**kwargs)
    db.add(course)
    _commit(db)
    return course


def update_course(db: Session, course_id: str, **kwargs) -> Course:
    kwargs.pop("likes", None)
    course = db.get(Course, course_id)
    if course is None:
        raise ServiceError("COURSE_NOT_FOUND", "Course not found")
    for k, v in kwargs.items():
        setattr(course, k, v)
    _commit(db)
    return course


def delete_course(db: Session, course_id: str) -> None:
    from config import settings as cfg
    course = db.get(Course, course_id)
    if course is None:
        raise ServiceError("COURSE_NOT_FOUND", "Course not found")
    count = db.scalar(select(func.count()).where(Enrollment.course_id == course_id))
    if count:
        raise ServiceError("COURSE_HAS_ENROLLMENTS", "Course has active enrollments")
    # Delete video files
    for lesson in course.lessons:
        if lesson.video_key:
            try:
                os.remove(os.path.join(cfg.video_dir, lesson.video_key))
            except FileNotFoundError:
                pass
    db.delete(course)
    _commit(db)


def like_course(db: Session, course_id: str, user_id: int) -> Course:
    from models import CourseLike
    # Check if already liked
    existing = db.get(CourseLike, (user_id, course_id))
    if existing:
        raise ServiceError("ALREADY_LIKED", "You already liked this course")

    course = db.get(Course, course_id)
    if course is None:
        raise ServiceError("COURSE_NOT_FOUND", "Course not found")

    db.add(CourseLike(user_id=user_id, course_id=course_id))
    course.likes += 1
    _commit(db)
    return course


# ── Enrollments ───────────────────────────────────────────────────────────────

def enroll(db: Session, course_id: str, student_id: int) -> Enrollment:
    enrollment = Enrollment(course_id=course_id, student_id=student_id)
    db.add(enrollment)
    _commit(db)
    return enrollment


def unenroll(db: Session, enrollment_id: int, user: User) -> str:
    """Returns course_id of the deleted enrollment."""
    enrollment = db.get(Enrollment, enrollment_id)
    if enrollment is None:
        raise ServiceError("ENROLLMENT_NOT_FOUND", "Enrollment not found")
    # 403 for wrong owner (we use 403 uniformly for owned resources)
    from fastapi import HTTPException
    if user.role != "admin" and user.student_id != enrollment.student_id:
        raise HTTPException(403, "Cannot cancel another student's enrollment")
    course_id = enrollment.course_id
    db.delete(enrollment)
    _commit(db)
    return course_id


# ── Lessons ───────────────────────────────────────────────────────────────────

def create_lesson(db: Session, course_id: str, **kwargs) -> Lesson:
    course = db.get(Course, course_id)
    if course is None:
        raise ServiceError("COURSE_NOT_FOUND", "Course not found")
    if kwargs.get("position") is None:
        max_pos = db.scalar(
            select(func.max(Lesson.position)).where(Lesson.course_id == course_id)
        )
        kwargs["position"] = (max_pos or 0) + 1
    lesson = Lesson(course_id=course_id, **kwargs)
    db.add(lesson)
    _commit(db)
    return lesson


def update_lesson(db: Session, lesson_id: int, **kwargs) -> Lesson:
    lesson = db.get(Lesson, lesson_id)
    if lesson is None:
        raise ServiceError("LESSON_NOT_FOUND", "Lesson not found")
    for k, v in kwargs.items():
        setattr(lesson, k, v)
    _commit(db)
    return lesson


def delete_lesson(db: Session, lesson_id: int) -> None:
    from config import settings as cfg
    lesson = db.get(Lesson, lesson_id)
    if lesson is None:
        raise ServiceError("LESSON_NOT_FOUND", "Lesson not found")
    if lesson.video_key:
        try:
            os.remove(os.path.join(cfg.video_dir, lesson.video_key))
        except FileNotFoundError:
            log.warning("Video file missing on lesson delete: lesson_id=%d", lesson_id)
    db.delete(lesson)
    _commit(db)


def save_video(db: Session, lesson_id: int, video_key: str, video_type: str, video_size: int) -> Lesson:
    from config import settings as cfg
    lesson = db.get(Lesson, lesson_id)
    if lesson is None:
        raise ServiceError("LESSON_NOT_FOUND", "Lesson not found")
    # Remove old file if replacing
    if lesson.video_key and lesson.video_key != video_key:
        try:
            os.remove(os.path.join(cfg.video_dir, lesson.video_key))
        except FileNotFoundError:
            pass
    lesson.video_key = video_key
    lesson.video_type = video_type
    lesson.video_size = video_size
    _commit(db)
    return lesson


# ── Progress ──────────────────────────────────────────────────────────────────

def set_lesson_progress(db: Session, lesson_id: int, student_id: int, completed: bool) -> None:
    existing = db.get(LessonProgress, (student_id, lesson_id))
    if completed:
        if existing is None:
            db.add(LessonProgress(student_id=student_id, lesson_id=lesson_id))
            _commit(db)
    else:
        if existing is not None:
            db.delete(existing)
            _commit(db)


def get_course_progress(db: Session, course_id: str, student_id: int) -> dict:
    lessons = db.scalars(
        select(Lesson)
        .where(Lesson.course_id == course_id, Lesson.video_key.is_not(None))
        .order_by(Lesson.position, Lesson.id)
    ).all()
    total = len(lessons)
    if total == 0:
        return {"completedLessonIds": [], "completedLessons": 0,
                "totalLessons": 0, "percent": 0, "nextLessonId": None}

    lesson_ids = [l.id for l in lessons]
    completed_set = set(
        db.scalars(
            select(LessonProgress.lesson_id).where(
                LessonProgress.student_id == student_id,
                LessonProgress.lesson_id.in_(lesson_ids),
            )
        ).all()
    )
    completed_ids = [lid for lid in lesson_ids if lid in completed_set]
    count = len(completed_ids)
    percent = round(count / total * 100)
    next_id = next((lid for lid in lesson_ids if lid not in completed_set), None)
    return {
        "completedLessonIds": completed_ids,
        "completedLessons": count,
        "totalLessons": total,
        "percent": percent,
        "nextLessonId": next_id,
    }
