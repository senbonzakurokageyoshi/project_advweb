"""create users

Revision ID: 0003
Revises: 0002
Create Date: 2026-11-20 18:00:00.000000

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = '0003'
down_revision: Union[str, None] = '0002'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table('users',
        sa.Column('id', sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column('email', sa.Text(), nullable=False),
        sa.Column('password_hash', sa.Text(), nullable=False),
        sa.Column('role', sa.Text(), server_default=sa.text("'student'"), nullable=False),
        sa.Column('student_id', sa.BigInteger(), nullable=True),
        sa.CheckConstraint("role IN ('student', 'admin')", name=op.f('users_role_check')),
        sa.ForeignKeyConstraint(['student_id'], ['students.id'],
            name=op.f('users_student_id_fkey'), ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id', name=op.f('users_pkey')),
        sa.UniqueConstraint('email', name=op.f('users_email_key')),
        sa.UniqueConstraint('student_id', name=op.f('users_student_id_key'))
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table('users')
