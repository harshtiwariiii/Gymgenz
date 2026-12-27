"""voided payments free their reference

Revision ID: 7b1d9e3c5a42
Revises: 4ea151f342c2
Create Date: 2026-12-28 00:40:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '7b1d9e3c5a42'
down_revision: Union[str, None] = '4ea151f342c2'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

LIVE = sa.text("status <> 'void'")


def upgrade() -> None:
    op.drop_index('ix_payments_gym_reference', table_name='payments')
    op.create_index('ux_payments_gym_reference', 'payments', ['gym_id', 'reference'], unique=True, sqlite_where=LIVE, postgresql_where=LIVE)


def downgrade() -> None:
    # The old index covers voided payments too. Where one shares its reference with another
    # payment, the voided one gives it up; the number stays readable in its note.
    op.execute("""
        UPDATE payments SET note = COALESCE(note || ' ', '') || '(reference ' || reference || ')', reference = NULL
        WHERE status = 'void' AND reference IS NOT NULL AND EXISTS (
            SELECT 1 FROM payments other WHERE other.gym_id = payments.gym_id AND other.reference = payments.reference AND other.id <> payments.id)
    """)
    op.drop_index('ux_payments_gym_reference', table_name='payments')
    op.create_index('ix_payments_gym_reference', 'payments', ['gym_id', 'reference'], unique=True)
