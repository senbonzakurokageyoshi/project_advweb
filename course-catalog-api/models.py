from datetime import datetime

from sqlalchemy import (
    ARRAY,
    BigInteger,
    Boolean,
    CheckConstraint,
    Float,
    ForeignKey,
    Identity,
    Integer,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from db import Base


class Course(Base):
    __tablename__ = "courses"
    __table_args__ = (
        CheckConstraint("credits > 0", name="credits"),
        CheckConstraint("likes >= 0", name="likes"),
    )

    id: Mapped[str] = mapped_column(primary_key=True)
    title: Mapped[str]
    description: Mapped[str]
    credits: Mapped[int]
    is_elective: Mapped[bool] = mapped_column(server_default=text("false"))
    likes: Mapped[int] = mapped_column(server_default=text("0"))
    level: Mapped[str]

    enrollments: Mapped[list["Enrollment"]] = relationship(
        back_populates="course", passive_deletes=True
    )
    lessons: Mapped[list["Lesson"]] = relationship(
        back_populates="course",
        passive_deletes=True,
        order_by="Lesson.position, Lesson.id",
    )
    embedding: Mapped["CourseEmbedding | None"] = relationship(
        back_populates="course", passive_deletes=True, uselist=False
    )


class Student(Base):
    __tablename__ = "students"
    __table_args__ = (CheckConstraint("length(name) >= 2", name="name"),)

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    name: Mapped[str]
    email: Mapped[str] = mapped_column(unique=True)

    enrollments: Mapped[list["Enrollment"]] = relationship(
        back_populates="student", passive_deletes=True
    )
    lesson_progress: Mapped[list["LessonProgress"]] = relationship(
        back_populates="student", passive_deletes=True
    )


class Enrollment(Base):
    __tablename__ = "enrollments"
    __table_args__ = (UniqueConstraint("course_id", "student_id"),)

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    course_id: Mapped[str] = mapped_column(
        ForeignKey("courses.id", ondelete="RESTRICT"), index=True
    )
    student_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("students.id", ondelete="CASCADE"), index=True
    )
    enrolled_at: Mapped[datetime] = mapped_column(server_default=func.now())

    course: Mapped["Course"] = relationship(back_populates="enrollments")
    student: Mapped["Student"] = relationship(back_populates="enrollments")


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("role IN ('student', 'admin')", name="role"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    email: Mapped[str] = mapped_column(unique=True)
    password_hash: Mapped[str]
    role: Mapped[str] = mapped_column(server_default=text("'student'"))
    student_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("students.id", ondelete="SET NULL"), unique=True
    )


class Lesson(Base):
    __tablename__ = "lessons"
    __table_args__ = (
        CheckConstraint("position >= 1", name="position"),
        CheckConstraint("length(title) >= 3 AND length(title) <= 120", name="title"),
        CheckConstraint("length(description) <= 2000", name="description"),
        CheckConstraint(
            "duration_seconds >= 1 AND duration_seconds <= 21600",
            name="duration_seconds",
        ),
        CheckConstraint("video_type IN ('mp4', 'webm')", name="video_type"),
        CheckConstraint("video_size > 0", name="video_size"),
        CheckConstraint(
            "(video_key IS NULL AND video_type IS NULL AND video_size IS NULL) OR "
            "(video_key IS NOT NULL AND video_type IS NOT NULL AND video_size IS NOT NULL)",
            name="video_fields_consistent",
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    course_id: Mapped[str] = mapped_column(
        ForeignKey("courses.id", ondelete="CASCADE"), index=True
    )
    position: Mapped[int] = mapped_column(Integer, server_default=text("1"))
    title: Mapped[str]
    description: Mapped[str] = mapped_column(server_default=text("''"))
    duration_seconds: Mapped[int] = mapped_column(Integer, server_default=text("60"))
    is_preview: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    video_key: Mapped[str | None] = mapped_column(Text, nullable=True)
    video_type: Mapped[str | None] = mapped_column(Text, nullable=True)
    video_size: Mapped[int | None] = mapped_column(BigInteger, nullable=True)

    course: Mapped["Course"] = relationship(back_populates="lessons")
    progress: Mapped[list["LessonProgress"]] = relationship(
        back_populates="lesson", passive_deletes=True
    )

    @property
    def has_video(self) -> bool:
        return self.video_key is not None


class LessonProgress(Base):
    __tablename__ = "lesson_progress"

    student_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("students.id", ondelete="CASCADE"), primary_key=True
    )
    lesson_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("lessons.id", ondelete="CASCADE"), primary_key=True
    )
    completed_at: Mapped[datetime] = mapped_column(server_default=func.now())

    student: Mapped["Student"] = relationship(back_populates="lesson_progress")
    lesson: Mapped["Lesson"] = relationship(back_populates="progress")


class CourseLike(Base):
    __tablename__ = "course_likes"

    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    course_id: Mapped[str] = mapped_column(
        ForeignKey("courses.id", ondelete="CASCADE"), primary_key=True
    )


class CourseEmbedding(Base):
    __tablename__ = "course_embeddings"

    course_id: Mapped[str] = mapped_column(
        ForeignKey("courses.id", ondelete="CASCADE"), primary_key=True
    )
    model: Mapped[str]
    content_hash: Mapped[str]
    embedding: Mapped[list[float]] = mapped_column(ARRAY(Float), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now())

    course: Mapped["Course"] = relationship(back_populates="embedding")


class Favorite(Base):
    __tablename__ = "favorites"

    student_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("students.id", ondelete="CASCADE"), primary_key=True
    )
    course_id: Mapped[str] = mapped_column(
        ForeignKey("courses.id", ondelete="CASCADE"), primary_key=True
    )
