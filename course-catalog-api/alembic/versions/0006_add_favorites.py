"""add favorites table

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-01
"""
from typing import Sequence, Union
import sqlalchemy as sa
from alembic import op

revision: str = "0006"
down_revision: Union[str, None] = "0005"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "favorites",
        sa.Column("student_id", sa.BigInteger(), nullable=False),
        sa.Column("course_id", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(
            ["student_id"], ["students.id"],
            name=op.f("favorites_student_id_fkey"), ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["course_id"], ["courses.id"],
            name=op.f("favorites_course_id_fkey"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("student_id", "course_id", name=op.f("favorites_pkey")),
    )
    op.create_index(op.f("favorites_student_id_idx"), "favorites", ["student_id"])


def downgrade() -> None:
    op.drop_index(op.f("favorites_student_id_idx"), table_name="favorites")
    op.drop_table("favorites")
