"""body logs and weight goals

Adds body_logs (one weigh-in and tape measurements per member per day) and the
member's weight goal (gain, lose or maintain) with an optional target weight.

Data change: every member who already has a body weight gets one body log with
it, dated the day the member record last changed, so history starts from there.

Revision ID: d9f1a3b7c2e5
Revises: c4e8b2f61d90
Create Date: 2026-12-13 10:20:00.000000

"""
import uuid
from datetime import UTC, datetime
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'd9f1a3b7c2e5'
down_revision: Union[str, None] = 'c4e8b2f61d90'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _backfill() -> None:
    bind = op.get_bind()
    members = sa.table('members', sa.column('id', sa.String), sa.column('gym_id', sa.String), sa.column('body_weight_kg', sa.Numeric(5, 1)),
                       sa.column('updated_at', sa.DateTime(timezone=True)), sa.column('erased_at', sa.DateTime(timezone=True)))
    rows = bind.execute(sa.select(members.c.id, members.c.gym_id, members.c.body_weight_kg, members.c.updated_at)
                        .where(members.c.body_weight_kg.isnot(None), members.c.erased_at.is_(None))).all()
    if not rows:
        return
    logs = sa.table('body_logs', sa.column('id', sa.String), sa.column('gym_id', sa.String), sa.column('member_id', sa.String),
                    sa.column('logged_on', sa.Date), sa.column('weight_kg', sa.Numeric(5, 1)))
    today = datetime.now(UTC).date()
    op.bulk_insert(logs, [
        {"id": str(uuid.uuid4()), "gym_id": gym_id, "member_id": member_id, "logged_on": updated.date() if updated else today, "weight_kg": weight}
        for member_id, gym_id, weight, updated in rows
    ])


def upgrade() -> None:
    op.create_table('body_logs',
    sa.Column('id', sa.String(length=36), nullable=False),
    sa.Column('gym_id', sa.String(length=36), nullable=False),
    sa.Column('member_id', sa.String(length=36), nullable=False),
    sa.Column('logged_on', sa.Date(), nullable=False),
    sa.Column('weight_kg', sa.Numeric(precision=5, scale=1), nullable=True),
    sa.Column('waist_cm', sa.Numeric(precision=5, scale=1), nullable=True),
    sa.Column('chest_cm', sa.Numeric(precision=5, scale=1), nullable=True),
    sa.Column('arm_cm', sa.Numeric(precision=5, scale=1), nullable=True),
    sa.Column('thigh_cm', sa.Numeric(precision=5, scale=1), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    sa.ForeignKeyConstraint(['gym_id'], ['gyms.id'], ),
    sa.ForeignKeyConstraint(['member_id'], ['members.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('member_id', 'logged_on', name='uq_body_logs_member_day')
    )
    with op.batch_alter_table('body_logs', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_body_logs_gym_id'), ['gym_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_body_logs_member_id'), ['member_id'], unique=False)
        batch_op.create_index('ix_body_logs_gym_member_day', ['gym_id', 'member_id', 'logged_on'], unique=False)

    with op.batch_alter_table('members', schema=None) as batch_op:
        batch_op.add_column(sa.Column('weight_goal', sa.String(length=10), nullable=True))
        batch_op.add_column(sa.Column('target_weight_kg', sa.Numeric(precision=5, scale=1), nullable=True))

    _backfill()


def downgrade() -> None:
    with op.batch_alter_table('members', schema=None) as batch_op:
        batch_op.drop_column('target_weight_kg')
        batch_op.drop_column('weight_goal')

    with op.batch_alter_table('body_logs', schema=None) as batch_op:
        batch_op.drop_index('ix_body_logs_gym_member_day')
        batch_op.drop_index(batch_op.f('ix_body_logs_member_id'))
        batch_op.drop_index(batch_op.f('ix_body_logs_gym_id'))

    op.drop_table('body_logs')
