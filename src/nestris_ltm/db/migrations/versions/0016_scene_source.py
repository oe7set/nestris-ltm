"""player views: a scene may follow one player of another scene

Revision ID: 0016
Revises: 0015
Create Date: 2026-12-22
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0016"
down_revision: str | None = "0015"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("scenes", sa.Column("source_scene_id", sa.Integer(), nullable=True))
    op.add_column("scenes", sa.Column("source_slot", sa.SmallInteger(), nullable=True))
    op.create_foreign_key(
        op.f("fk_scenes_source_scene_id_scenes"),
        "scenes",
        "scenes",
        ["source_scene_id"],
        ["id"],
        ondelete="SET NULL",
    )


def downgrade() -> None:
    op.drop_constraint(op.f("fk_scenes_source_scene_id_scenes"), "scenes", type_="foreignkey")
    op.drop_column("scenes", "source_slot")
    op.drop_column("scenes", "source_scene_id")
