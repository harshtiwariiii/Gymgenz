"""member photos: the front desk can add a member's photo

A photo can now belong to a member record instead of a login, so members without a
login can have one too. profile_photos gets member_id (exactly one of user_id and
member_id is set) and members get photo_id, the id of their current photo.

Data change: photos that members added to their own login move to their member
record, so the member and the front desk see and change the same photo. Staff
keep theirs on the login.

Revision ID: f2a6d8c4b1e9
Revises: e5b8c1f0a7d3
Create Date: 2026-12-13 21:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'f2a6d8c4b1e9'
down_revision: Union[str, None] = 'e5b8c1f0a7d3'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

ONE_OWNER = '(user_id IS NULL) <> (member_id IS NULL)'

users = sa.table('users', sa.column('id', sa.String), sa.column('role_id', sa.String), sa.column('photo_id', sa.String))
roles = sa.table('roles', sa.column('id', sa.String), sa.column('name', sa.String))
members = sa.table('members', sa.column('id', sa.String), sa.column('user_id', sa.String), sa.column('photo_id', sa.String))
photos = sa.table('profile_photos', sa.column('id', sa.String), sa.column('user_id', sa.String), sa.column('member_id', sa.String))


def upgrade() -> None:
    with op.batch_alter_table('profile_photos', schema=None) as batch_op:
        batch_op.add_column(sa.Column('member_id', sa.String(length=36), nullable=True))
        batch_op.alter_column('user_id', existing_type=sa.String(length=36), nullable=True)
        batch_op.create_unique_constraint('uq_profile_photos_member_id', ['member_id'])
        batch_op.create_foreign_key('fk_profile_photos_member_id_members', 'members', ['member_id'], ['id'])
    with op.batch_alter_table('members', schema=None) as batch_op:
        batch_op.add_column(sa.Column('photo_id', sa.String(length=36), nullable=True))

    bind = op.get_bind()
    rows = bind.execute(
        sa.select(members.c.id, users.c.id, users.c.photo_id)
        .select_from(members.join(users, users.c.id == members.c.user_id).join(roles, roles.c.id == users.c.role_id))
        .where(roles.c.name == 'member', users.c.photo_id.isnot(None))
    ).all()
    for member_id, user_id, photo_id in rows:
        bind.execute(photos.update().where(photos.c.user_id == user_id).values(user_id=None, member_id=member_id))
        bind.execute(members.update().where(members.c.id == member_id).values(photo_id=photo_id))
        bind.execute(users.update().where(users.c.id == user_id).values(photo_id=None))

    with op.batch_alter_table('profile_photos', schema=None) as batch_op:
        batch_op.create_check_constraint('ck_profile_photos_one_owner', ONE_OWNER)


def downgrade() -> None:
    """Photos on member records go back to the member's login when it has none of its
    own; photos of members without a login are deleted (the old schema can't hold them)."""
    bind = op.get_bind()
    rows = bind.execute(
        sa.select(members.c.id, users.c.id, members.c.photo_id)
        .select_from(members.join(users, users.c.id == members.c.user_id))
        .where(members.c.photo_id.isnot(None), users.c.photo_id.is_(None))
    ).all()
    for member_id, user_id, photo_id in rows:
        bind.execute(photos.update().where(photos.c.member_id == member_id).values(user_id=user_id, member_id=None))
        bind.execute(users.update().where(users.c.id == user_id).values(photo_id=photo_id))
    bind.execute(photos.delete().where(photos.c.member_id.isnot(None)))

    with op.batch_alter_table('members', schema=None) as batch_op:
        batch_op.drop_column('photo_id')
    with op.batch_alter_table('profile_photos', schema=None) as batch_op:
        batch_op.drop_constraint('ck_profile_photos_one_owner', type_='check')
        batch_op.drop_constraint('fk_profile_photos_member_id_members', type_='foreignkey')
        batch_op.drop_constraint('uq_profile_photos_member_id', type_='unique')
        batch_op.drop_column('member_id')
        batch_op.alter_column('user_id', existing_type=sa.String(length=36), nullable=False)
