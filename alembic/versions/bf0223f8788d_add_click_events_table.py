"""add click_events table

Revision ID: bf0223f8788d
Revises: 7e9b568b9b5e
Create Date: 2026-07-18

New: backs real usage statistics (recent clicks, clicks-per-day) on top
of the existing `short_urls.clicks` running counter, which is unchanged.
See app/models/click_event.py for the full rationale.

Hand-authored for the same reason as the initial migration (see that
file's docstring) — no network access in this sandbox to run
`alembic revision --autogenerate` against a live database. Verify with
autogenerate before relying on this in a real environment.
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "bf0223f8788d"
down_revision: Union[str, None] = "7e9b568b9b5e"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "click_events",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("short_url_id", sa.Uuid(), nullable=False),
        sa.Column(
            "clicked_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("ip_address", sa.String(length=64), nullable=True),
        sa.Column("user_agent", sa.String(length=512), nullable=True),
        sa.Column("referrer", sa.String(length=2048), nullable=True),
        sa.ForeignKeyConstraint(
            ["short_url_id"],
            ["short_urls.id"],
            name="fk_click_events_short_url_id_short_urls",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_click_events"),
    )
    op.create_index(
        "ix_click_events_short_url_id", "click_events", ["short_url_id"], unique=False
    )
    op.create_index("ix_click_events_clicked_at", "click_events", ["clicked_at"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_click_events_clicked_at", table_name="click_events")
    op.drop_index("ix_click_events_short_url_id", table_name="click_events")
    op.drop_table("click_events")
