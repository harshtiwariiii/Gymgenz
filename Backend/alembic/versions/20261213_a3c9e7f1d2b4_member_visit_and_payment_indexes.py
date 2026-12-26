"""member visit and payment indexes

attendance_records (member_id, check_in_time) and payments (member_id,
payment_date). Without them, finding one member's visits walked the whole gym's
visits by time: with 120,000 visits a check-in took about 600 ms and grew with
every visit; with the index it takes about 15 ms.

Revision ID: a3c9e7f1d2b4
Revises: f2a6d8c4b1e9
Create Date: 2026-12-13 22:30:00.000000

"""
from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = 'a3c9e7f1d2b4'
down_revision: Union[str, None] = 'f2a6d8c4b1e9'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_index('ix_attendance_member_checkin', 'attendance_records', ['member_id', 'check_in_time'], unique=False)
    op.create_index('ix_payments_member_date', 'payments', ['member_id', 'payment_date'], unique=False)


def downgrade() -> None:
    op.drop_index('ix_payments_member_date', table_name='payments')
    op.drop_index('ix_attendance_member_checkin', table_name='attendance_records')
