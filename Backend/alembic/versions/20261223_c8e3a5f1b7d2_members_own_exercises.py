"""members' own exercises

Adds exercises.member_id. Three kinds of exercise:
    shared   gym_id NULL                     the catalogue
    gym      gym_id set, member_id NULL      the gym's list
    private  gym_id and member_id both set   one member's own

The gym-wide name rule (uq_exercises_gym_name) becomes two partial unique indexes:
    (gym_id, name)    WHERE member_id IS NULL       the gym's list (and the catalogue)
    (member_id, name) WHERE member_id IS NOT NULL   each member's own
so two members may both have a "Landmine Press", and so may the gym.

The downgrade can't keep that under the old rule, so private exercises keep their rows
(their logged sets point at them) and get part of their id added to the name first,
for example "Landmine Press (1f3a9c2e)". They then become part of the gym's list.

Revision ID: c8e3a5f1b7d2
Revises: b7d2f4a9c6e1
Create Date: 2026-12-23 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c8e3a5f1b7d2'
down_revision: Union[str, None] = 'b7d2f4a9c6e1'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

NAME_LENGTH = 120
GYM_LIST = sa.text('member_id IS NULL')
OWN = sa.text('member_id IS NOT NULL')

exercises = sa.table(
    'exercises',
    sa.column('id', sa.String),
    sa.column('member_id', sa.String),
    sa.column('name', sa.String),
)


def suffixed(name: str, row_id: str) -> str:
    suffix = f" ({row_id[:8]})"
    return name[:NAME_LENGTH - len(suffix)] + suffix


def upgrade() -> None:
    with op.batch_alter_table('exercises', schema=None) as batch_op:
        batch_op.add_column(sa.Column('member_id', sa.String(length=36), nullable=True))
        batch_op.create_index(batch_op.f('ix_exercises_member_id'), ['member_id'], unique=False)
        batch_op.create_foreign_key('fk_exercises_member_id_members', 'members', ['member_id'], ['id'])
        batch_op.drop_constraint('uq_exercises_gym_name', type_='unique')
    op.create_index('ux_exercises_gym_name', 'exercises', ['gym_id', 'name'], unique=True, sqlite_where=GYM_LIST, postgresql_where=GYM_LIST)
    op.create_index('ux_exercises_member_name', 'exercises', ['member_id', 'name'], unique=True, sqlite_where=OWN, postgresql_where=OWN)


def downgrade() -> None:
    bind = op.get_bind()
    rows = bind.execute(sa.select(exercises.c.id, exercises.c.name).where(exercises.c.member_id.is_not(None))).all()
    renames = [{"row_id": row_id, "new_name": suffixed(name, row_id)} for row_id, name in rows]
    if renames:
        bind.execute(exercises.update().where(exercises.c.id == sa.bindparam("row_id")).values(name=sa.bindparam("new_name")), renames)
    op.drop_index('ux_exercises_member_name', table_name='exercises', sqlite_where=OWN, postgresql_where=OWN)
    op.drop_index('ux_exercises_gym_name', table_name='exercises', sqlite_where=GYM_LIST, postgresql_where=GYM_LIST)
    with op.batch_alter_table('exercises', schema=None) as batch_op:
        batch_op.drop_constraint('fk_exercises_member_id_members', type_='foreignkey')
        batch_op.drop_index(batch_op.f('ix_exercises_member_id'))
        batch_op.drop_column('member_id')
        batch_op.create_unique_constraint('uq_exercises_gym_name', ['gym_id', 'name'])
