"""payments members send by upi

Revision ID: 4ea151f342c2
Revises: c8561cfc1f5e
Create Date: 2026-12-27 16:46:15.753842

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '4ea151f342c2'
down_revision: Union[str, None] = 'c8561cfc1f5e'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table('payment_claims',
    sa.Column('id', sa.String(length=36), nullable=False),
    sa.Column('gym_id', sa.String(length=36), nullable=False),
    sa.Column('member_id', sa.String(length=36), nullable=False),
    sa.Column('invoice_id', sa.String(length=36), nullable=True),
    sa.Column('plan_id', sa.String(length=36), nullable=True),
    sa.Column('plan_price', sa.Numeric(precision=10, scale=2), nullable=True),
    sa.Column('amount', sa.Numeric(precision=10, scale=2), nullable=False),
    sa.Column('reference', sa.String(length=120), nullable=False),
    sa.Column('paid_on', sa.Date(), nullable=False),
    sa.Column('status', sa.String(length=20), server_default='pending', nullable=False),
    sa.Column('reject_reason', sa.String(length=255), nullable=True),
    sa.Column('payment_id', sa.String(length=36), nullable=True),
    sa.Column('decided_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('decided_by', sa.String(length=36), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    sa.CheckConstraint('(invoice_id IS NULL) <> (plan_id IS NULL)', name='ck_payment_claims_one_target'),
    sa.ForeignKeyConstraint(['decided_by'], ['users.id'], ),
    sa.ForeignKeyConstraint(['gym_id'], ['gyms.id'], ),
    sa.ForeignKeyConstraint(['invoice_id'], ['invoices.id'], ),
    sa.ForeignKeyConstraint(['member_id'], ['members.id'], ),
    sa.ForeignKeyConstraint(['payment_id'], ['payments.id'], ),
    sa.ForeignKeyConstraint(['plan_id'], ['membership_plans.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('payment_claims', schema=None) as batch_op:
        batch_op.create_index('ix_payment_claims_gym_status', ['gym_id', 'status', 'created_at'], unique=False)
        batch_op.create_index(batch_op.f('ix_payment_claims_member_id'), ['member_id'], unique=False)
        batch_op.create_index('ux_payment_claims_reference', ['gym_id', 'reference'], unique=True, sqlite_where=sa.text("status <> 'rejected'"), postgresql_where=sa.text("status <> 'rejected'"))



def downgrade() -> None:
    with op.batch_alter_table('payment_claims', schema=None) as batch_op:
        batch_op.drop_index('ux_payment_claims_reference', sqlite_where=sa.text("status <> 'rejected'"), postgresql_where=sa.text("status <> 'rejected'"))
        batch_op.drop_index(batch_op.f('ix_payment_claims_member_id'))
        batch_op.drop_index('ix_payment_claims_gym_status')

    op.drop_table('payment_claims')
