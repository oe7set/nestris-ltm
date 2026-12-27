"""scene addresses can change: former addresses and a fixed key for OBS

Revision ID: 0018
Revises: 0017
Create Date: 2026-12-27
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0018"
down_revision: str | None = "0017"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "scene_aliases",
        sa.Column("slug", sa.String(length=64), nullable=False),
        sa.Column("scene_id", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["scene_id"],
            ["scenes.id"],
            name=op.f("fk_scene_aliases_scene_id_scenes"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("slug", name=op.f("pk_scene_aliases")),
    )
    op.create_index(op.f("ix_scene_aliases_scene_id"), "scene_aliases", ["scene_id"])
    # OBS stores "scene:<slug>" in its scene collections: keep today's value.
    op.add_column("scenes", sa.Column("obs_key", sa.String(length=64), nullable=True))
    op.execute("UPDATE scenes SET obs_key = slug")
    op.alter_column("scenes", "obs_key", nullable=False)
    op.create_unique_constraint(op.f("uq_scenes_obs_key"), "scenes", ["obs_key"])


def downgrade() -> None:
    op.drop_constraint(op.f("uq_scenes_obs_key"), "scenes", type_="unique")
    op.drop_column("scenes", "obs_key")
    op.drop_table("scene_aliases")
