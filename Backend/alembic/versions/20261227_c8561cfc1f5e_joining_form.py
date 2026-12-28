"""joining form

Revision ID: c8561cfc1f5e
Revises: c3c79bc47f9a
Create Date: 2026-12-27 16:45:00.798009

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c8561cfc1f5e'
down_revision: Union[str, None] = 'c3c79bc47f9a'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table('join_requests',
    sa.Column('id', sa.String(length=36), nullable=False),
    sa.Column('gym_id', sa.String(length=36), nullable=False),
    sa.Column('name', sa.String(length=140), nullable=False),
    sa.Column('mobile_number', sa.String(length=30), nullable=False),
    sa.Column('address', sa.String(length=300), nullable=True),
    sa.Column('emergency_contact', sa.String(length=80), nullable=True),
    sa.Column('weight_goal', sa.String(length=10), nullable=True),
    sa.Column('plan_id', sa.String(length=36), nullable=True),
    sa.Column('whatsapp_consent', sa.Boolean(), server_default=sa.false(), nullable=False),
    sa.Column('email', sa.String(length=180), nullable=True),
    sa.Column('password_hash', sa.String(length=220), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['gym_id'], ['gyms.id'], ),
    sa.ForeignKeyConstraint(['plan_id'], ['membership_plans.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('join_requests', schema=None) as batch_op:
        batch_op.create_index('ix_join_requests_gym_created', ['gym_id', 'created_at'], unique=False)

    with op.batch_alter_table('gyms', schema=None) as batch_op:
        batch_op.add_column(sa.Column('join_code', sa.String(length=12), nullable=True))
        batch_op.add_column(sa.Column('join_enabled', sa.Boolean(), server_default=sa.false(), nullable=False))
        batch_op.create_index('ux_gyms_join_code', ['join_code'], unique=True)



def downgrade() -> None:
    with op.batch_alter_table('gyms', schema=None) as batch_op:
        batch_op.drop_index('ux_gyms_join_code')
        batch_op.drop_column('join_enabled')
        batch_op.drop_column('join_code')

    with op.batch_alter_table('join_requests', schema=None) as batch_op:
        batch_op.drop_index('ix_join_requests_gym_created')

    op.drop_table('join_requests')
