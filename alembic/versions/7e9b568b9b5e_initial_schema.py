"""initial schema: users, short_urls

Revision ID: 7e9b568b9b5e
Revises:
Create Date: 2026-07-17

No MERN equivalent — Mongoose/MongoDB is schemaless. This is the first
Alembic migration, hand-authored to match app/models/user.py and
app/models/short_url.py exactly.

NOTE FOR THE DEVELOPER: this file was written by hand (not generated via
`alembic revision --autogenerate`) because this migration sandbox has no
network access to install SQLAlchemy/Alembic or connect to a live
database. Before relying on this in a real environment, run:

    alembic revision --autogenerate -m "verify initial schema"

against a fresh empty database and confirm the diff is EMPTY (i.e. this
hand-written migration already matches the models exactly). If it's not
empty, that autogenerate diff is telling you something in this file
drifted from the models — trust the model definitions and adjust this
migration, not the other way around.
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "7e9b568b9b5e"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("hashed_password", sa.String(length=255), nullable=False),
        sa.Column("avatar", sa.String(length=500), nullable=False),
        sa.Column(
            "role",
            sa.Enum("USER", "ADMIN", name="userrole", native_enum=False, length=20),
            nullable=False,
        ),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("reset_password_token", sa.String(length=255), nullable=True),
        sa.Column("reset_password_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_users"),
        sa.UniqueConstraint("email", name="uq_users_email"),
        sa.UniqueConstraint("reset_password_token", name="uq_users_reset_password_token"),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=False)
    op.create_index(
        "ix_users_reset_password_token", "users", ["reset_password_token"], unique=False
    )

    op.create_table(
        "short_urls",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("full_url", sa.String(length=2048), nullable=False),
        sa.Column("short_code", sa.String(length=64), nullable=False),
        sa.Column("clicks", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_short_urls_user_id_users",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_short_urls"),
        sa.UniqueConstraint("short_code", name="uq_short_urls_short_code"),
    )
    op.create_index("ix_short_urls_short_code", "short_urls", ["short_code"], unique=False)
    op.create_index("ix_short_urls_user_id", "short_urls", ["user_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_short_urls_user_id", table_name="short_urls")
    op.drop_index("ix_short_urls_short_code", table_name="short_urls")
    op.drop_table("short_urls")

    op.drop_index("ix_users_reset_password_token", table_name="users")
    op.drop_index("ix_users_email", table_name="users")
    op.drop_table("users")
