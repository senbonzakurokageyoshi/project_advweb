from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field
from pydantic.alias_generators import to_camel


class CamelModel(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel,
        validate_by_name=True,
        validate_by_alias=True,
        from_attributes=True,
    )


# ── Auth ──────────────────────────────────────────────────────────────────────

class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserOut(CamelModel):
    id: int
    email: EmailStr
    role: str
    student_id: int | None


# ── Courses ───────────────────────────────────────────────────────────────────

VALID_LEVELS = {"beginner", "intermediate", "advanced"}
VALID_SORTS = {"popular", "title"}


class CourseIn(CamelModel):
    id: str = Field(pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$", max_length=64)
    title: str = Field(min_length=3, max_length=120)
    description: str = Field(default="", max_length=2000)
    credits: int = Field(gt=0)
    is_elective: bool = False
    level: str


class CourseUpdate(CamelModel):
    title: str | None = Field(default=None, min_length=3, max_length=120)
    description: str | None = Field(default=None, max_length=2000)
    credits: int | None = Field(default=None, gt=0)
    is_elective: bool | None = None
    level: str | None = None


class CourseOut(CamelModel):
    id: str
    title: str
    description: str
    credits: int
    is_elective: bool
    likes: int
    level: str
    lesson_count: int = 0
    duration_seconds: int = 0
    enrolled_count: int = 0


# ── Students ──────────────────────────────────────────────────────────────────

class StudentIn(CamelModel):
    name: str = Field(min_length=2)
    email: EmailStr


class StudentOut(CamelModel):
    id: int
    name: str
    email: str


# ── Enrollments ───────────────────────────────────────────────────────────────

class EnrollmentIn(CamelModel):
    course_id: str
    student_id: int


class EnrollmentOut(CamelModel):
    id: int
    course_id: str
    student_id: int
    enrolled_at: datetime


class EnrollmentDetail(EnrollmentOut):
    course_title: str
    student_name: str


# ── Lessons ───────────────────────────────────────────────────────────────────

class LessonIn(CamelModel):
    title: str = Field(min_length=3, max_length=120)
    description: str = Field(default="", max_length=2000)
    duration_seconds: int = Field(default=60, ge=1, le=21600)
    position: int | None = Field(default=None, ge=1)
    is_preview: bool = False


class LessonUpdate(CamelModel):
    title: str | None = Field(default=None, min_length=3, max_length=120)
    description: str | None = Field(default=None, max_length=2000)
    duration_seconds: int | None = Field(default=None, ge=1, le=21600)
    position: int | None = Field(default=None, ge=1)
    is_preview: bool | None = None


class LessonPublicOut(CamelModel):
    id: int
    position: int
    title: str
    duration_seconds: int
    is_preview: bool


class LessonAdminOut(LessonPublicOut):
    description: str
    has_video: bool
    video_type: str | None
    video_size: int | None
    course_id: str


class LessonDetailOut(CamelModel):
    id: int
    course_id: str
    position: int
    title: str
    description: str
    duration_seconds: int
    is_preview: bool
    has_video: bool


# ── Progress ──────────────────────────────────────────────────────────────────

class ProgressIn(CamelModel):
    completed: bool


class ProgressOut(CamelModel):
    completed_lesson_ids: list[int]
    completed_lessons: int
    total_lessons: int
    percent: int
    next_lesson_id: int | None


# ── Stats ─────────────────────────────────────────────────────────────────────

class CourseStats(CamelModel):
    course_id: str
    enrolled: int


# ── WebSocket ─────────────────────────────────────────────────────────────────

class TicketOut(BaseModel):
    ticket: str


# ── AI ────────────────────────────────────────────────────────────────────────

class RecommendIn(CamelModel):
    interests: str = Field(min_length=3, max_length=500)


class RecommendItem(CamelModel):
    course_id: str
    reason: str = Field(max_length=300)


class RecommendOut(CamelModel):
    recommendations: list[RecommendItem]
    mode: str
    model: str


class AskIn(CamelModel):
    question: str = Field(min_length=3, max_length=500)


class SourceItem(CamelModel):
    course_id: str
    title: str
    score: float


class AskOut(CamelModel):
    answer: str
    sources: list[SourceItem]


class SearchItem(CamelModel):
    course_id: str
    title: str
    score: float


class HealthOut(BaseModel):
    status: str
