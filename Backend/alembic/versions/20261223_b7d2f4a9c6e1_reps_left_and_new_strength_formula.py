"""reps left and the new strength formula

Adds workout_sets.reps_left: the member's answer to "How many more could you do?"
after a set (0 to 3, 3 meaning 3 or more; empty = not asked, counted as 0).

Data change: e1rm_kg is stored, and it moves from Epley to the mean of Epley and
Brzycki:
    r    = reps + reps_left, at most 12
    e1RM = load x ((1 + r/30) + 36/(37 - r)) / 2        (load itself when r <= 1)
Every saved set is re-scored from load_kg and reps, so old and new weeks sit on one
scale; otherwise the progress graph would show a false drop on the day of the
change. The downgrade re-scores with Epley and drops the column.

The formulas are copied here on purpose: a migration must give the same result
later, whatever the app code becomes.

Revision ID: b7d2f4a9c6e1
Revises: a3c9e7f1d2b4
Create Date: 2026-12-23 10:00:00.000000

"""
from decimal import ROUND_HALF_UP, Decimal
from typing import Callable, Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b7d2f4a9c6e1'
down_revision: Union[str, None] = 'a3c9e7f1d2b4'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

MAX_COUNTED_REPS = 12
TWO_DP = Decimal("0.01")

sets = sa.table(
    'workout_sets',
    sa.column('id', sa.String),
    sa.column('reps', sa.Integer),
    sa.column('load_kg', sa.Numeric(6, 2)),
    sa.column('e1rm_kg', sa.Numeric(7, 2)),
)


def mean_of_epley_and_brzycki(load: Decimal, reps: int) -> Decimal:
    r = min(reps, MAX_COUNTED_REPS)
    if r <= 1:
        return load.quantize(TWO_DP, rounding=ROUND_HALF_UP)
    return (load * ((30 + r) * (37 - r) + 1080) / (60 * (37 - r))).quantize(TWO_DP, rounding=ROUND_HALF_UP)


def epley(load: Decimal, reps: int) -> Decimal:
    if reps <= 1:
        return load.quantize(TWO_DP, rounding=ROUND_HALF_UP)
    return (load * (1 + Decimal(min(reps, MAX_COUNTED_REPS)) / Decimal(30))).quantize(TWO_DP, rounding=ROUND_HALF_UP)


def _rescore(formula: Callable[[Decimal, int], Decimal]) -> None:
    bind = op.get_bind()
    rows = bind.execute(sa.select(sets.c.id, sets.c.load_kg, sets.c.reps)).all()
    updates = [{"row_id": set_id, "score": formula(Decimal(str(load)), reps)} for set_id, load, reps in rows]
    if updates:
        bind.execute(sets.update().where(sets.c.id == sa.bindparam("row_id")).values(e1rm_kg=sa.bindparam("score")), updates)


def upgrade() -> None:
    with op.batch_alter_table('workout_sets', schema=None) as batch_op:
        batch_op.add_column(sa.Column('reps_left', sa.Integer(), nullable=True))
    _rescore(mean_of_epley_and_brzycki)  # every saved set has reps_left empty, so reps alone


def downgrade() -> None:
    _rescore(epley)
    with op.batch_alter_table('workout_sets', schema=None) as batch_op:
        batch_op.drop_column('reps_left')
