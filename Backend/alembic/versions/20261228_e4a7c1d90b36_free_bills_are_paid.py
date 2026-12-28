"""bills of Rs 0 are paid, not pending

Revision ID: e4a7c1d90b36
Revises: 7b1d9e3c5a42
Create Date: 2026-12-28 13:30:00

"""
from typing import Sequence, Union

from alembic import op


revision: str = 'e4a7c1d90b36'
down_revision: Union[str, None] = '7b1d9e3c5a42'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # A free plan's bill had nothing to pay but stayed "pending" for ever.
    op.execute("UPDATE invoices SET status = 'paid' WHERE status = 'pending' AND amount = 0 AND due_amount = 0")


def downgrade() -> None:
    pass  # the old status was wrong, and the older code reads "paid" just as well
