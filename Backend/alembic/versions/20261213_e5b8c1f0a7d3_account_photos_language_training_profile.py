"""account: photos, language, training profile

Adds profile_photos (one optional photo per login, stored re-encoded), the login's
own language and current photo id, and the member's training profile (height,
birth year, sex, experience, training days a week). All new columns are nullable,
so existing rows need no data change.

Revision ID: e5b8c1f0a7d3
Revises: d9f1a3b7c2e5
Create Date: 2026-12-13 18:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'e5b8c1f0a7d3'
down_revision: Union[str, None] = 'd9f1a3b7c2e5'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'profile_photos',
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('user_id', sa.String(length=36), nullable=False),
        sa.Column('image', sa.LargeBinary(), nullable=False),
        sa.Column('thumb', sa.LargeBinary(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('user_id'),
    )
    with op.batch_alter_table('users', schema=None) as batch_op:
        batch_op.add_column(sa.Column('language', sa.String(length=5), nullable=True))
        batch_op.add_column(sa.Column('photo_id', sa.String(length=36), nullable=True))
    with op.batch_alter_table('members', schema=None) as batch_op:
        batch_op.add_column(sa.Column('height_cm', sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column('birth_year', sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column('sex', sa.String(length=10), nullable=True))
        batch_op.add_column(sa.Column('experience', sa.String(length=15), nullable=True))
        batch_op.add_column(sa.Column('training_days_per_week', sa.Integer(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table('members', schema=None) as batch_op:
        batch_op.drop_column('training_days_per_week')
        batch_op.drop_column('experience')
        batch_op.drop_column('sex')
        batch_op.drop_column('birth_year')
        batch_op.drop_column('height_cm')
    with op.batch_alter_table('users', schema=None) as batch_op:
        batch_op.drop_column('photo_id')
        batch_op.drop_column('language')
    op.drop_table('profile_photos')
