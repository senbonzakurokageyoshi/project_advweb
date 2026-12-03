"""add lessons, lesson_progress, course_embeddings

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-01

"""
from typing import Sequence, Union

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql
from alembic import op

revision: str = "0004"
down_revision: Union[str, None] = "0003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ── lessons ──────────────────────────────────────────────────────────────
    op.create_table(
        "lessons",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("course_id", sa.Text(), nullable=False),
        sa.Column("position", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), server_default=sa.text("''"), nullable=False),
        sa.Column("duration_seconds", sa.Integer(), server_default=sa.text("60"), nullable=False),
        sa.Column("is_preview", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("video_key", sa.Text(), nullable=True),
        sa.Column("video_type", sa.Text(), nullable=True),
        sa.Column("video_size", sa.BigInteger(), nullable=True),
        sa.CheckConstraint("position >= 1", name=op.f("lessons_position_check")),
        sa.CheckConstraint(
            "length(title) >= 3 AND length(title) <= 120",
            name=op.f("lessons_title_check"),
        ),
        sa.CheckConstraint(
            "length(description) <= 2000",
            name=op.f("lessons_description_check"),
        ),
        sa.CheckConstraint(
            "duration_seconds >= 1 AND duration_seconds <= 21600",
            name=op.f("lessons_duration_seconds_check"),
        ),
        sa.CheckConstraint(
            "video_type IN ('mp4', 'webm')",
            name=op.f("lessons_video_type_check"),
        ),
        sa.CheckConstraint("video_size > 0", name=op.f("lessons_video_size_check")),
        sa.CheckConstraint(
            "(video_key IS NULL AND video_type IS NULL AND video_size IS NULL) OR "
            "(video_key IS NOT NULL AND video_type IS NOT NULL AND video_size IS NOT NULL)",
            name=op.f("lessons_video_fields_consistent_check"),
        ),
        sa.ForeignKeyConstraint(
            ["course_id"], ["courses.id"],
            name=op.f("lessons_course_id_fkey"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("lessons_pkey")),
    )
    op.create_index(op.f("lessons_course_id_idx"), "lessons", ["course_id"])

    # ── lesson_progress ───────────────────────────────────────────────────────
    op.create_table(
        "lesson_progress",
        sa.Column("student_id", sa.BigInteger(), nullable=False),
        sa.Column("lesson_id", sa.BigInteger(), nullable=False),
        sa.Column(
            "completed_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["student_id"], ["students.id"],
            name=op.f("lesson_progress_student_id_fkey"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["lesson_id"], ["lessons.id"],
            name=op.f("lesson_progress_lesson_id_fkey"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("student_id", "lesson_id", name=op.f("lesson_progress_pkey")),
    )

    # ── course_embeddings ─────────────────────────────────────────────────────
    op.create_table(
        "course_embeddings",
        sa.Column("course_id", sa.Text(), nullable=False),
        sa.Column("model", sa.Text(), nullable=False),
        sa.Column("content_hash", sa.Text(), nullable=False),
        sa.Column("embedding", postgresql.ARRAY(sa.Float()), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["course_id"], ["courses.id"],
            name=op.f("course_embeddings_course_id_fkey"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("course_id", name=op.f("course_embeddings_pkey")),
    )


def downgrade() -> None:
    op.drop_table("course_embeddings")
    op.drop_table("lesson_progress")
    op.drop_index(op.f("lessons_course_id_idx"), table_name="lessons")
    op.drop_table("lessons")
