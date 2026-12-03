"""add course_likes table

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-01
"""
from typing import Sequence, Union
import sqlalchemy as sa
from alembic import op

revision: str = "0005"
down_revision: Union[str, None] = "0004"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "course_likes",
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("course_id", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"],
            name=op.f("course_likes_user_id_fkey"), ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["course_id"], ["courses.id"],
            name=op.f("course_likes_course_id_fkey"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("user_id", "course_id",
            name=op.f("course_likes_pkey")),
    )


def downgrade() -> None:
    op.drop_table("course_likes")
