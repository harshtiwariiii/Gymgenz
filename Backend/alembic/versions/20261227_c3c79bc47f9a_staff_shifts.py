"""staff shifts

Revision ID: c3c79bc47f9a
Revises: c8e3a5f1b7d2
Create Date: 2026-12-27 16:42:46.579442

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c3c79bc47f9a'
down_revision: Union[str, None] = 'c8e3a5f1b7d2'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table('staff_shifts',
    sa.Column('id', sa.String(length=36), nullable=False),
    sa.Column('gym_id', sa.String(length=36), nullable=False),
    sa.Column('user_id', sa.String(length=36), nullable=False),
    sa.Column('started_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('ended_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('minutes', sa.Integer(), nullable=True),
    sa.Column('missed_out', sa.Boolean(), server_default=sa.false(), nullable=False),
    sa.Column('source', sa.String(length=10), server_default='self', nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    sa.ForeignKeyConstraint(['gym_id'], ['gyms.id'], ),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('staff_shifts', schema=None) as batch_op:
        batch_op.create_index('ix_staff_shifts_gym_started', ['gym_id', 'started_at'], unique=False)
        batch_op.create_index(batch_op.f('ix_staff_shifts_user_id'), ['user_id'], unique=False)
        batch_op.create_index('ux_staff_shifts_one_open', ['user_id'], unique=True, sqlite_where=sa.text('ended_at IS NULL'), postgresql_where=sa.text('ended_at IS NULL'))



def downgrade() -> None:
    with op.batch_alter_table('staff_shifts', schema=None) as batch_op:
        batch_op.drop_index('ux_staff_shifts_one_open', sqlite_where=sa.text('ended_at IS NULL'), postgresql_where=sa.text('ended_at IS NULL'))
        batch_op.drop_index(batch_op.f('ix_staff_shifts_user_id'))
        batch_op.drop_index('ix_staff_shifts_gym_started')

    op.drop_table('staff_shifts')
