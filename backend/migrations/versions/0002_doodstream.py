"""Track DoodStream folders for series imports."""

from alembic import op
import sqlalchemy as sa

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "settings",
        sa.Column("doodstream_enabled", sa.Boolean(), server_default=sa.true(), nullable=False),
    )
    op.create_table(
        "doodstream_bindings",
        sa.Column("media_id", sa.String(length=32), nullable=False),
        sa.Column("folder_id", sa.String(length=32), nullable=False),
        sa.Column("folder_name", sa.String(length=240), nullable=False),
        sa.Column("default_season", sa.Integer(), nullable=False),
        sa.Column("last_synced_at", sa.BigInteger(), nullable=True),
        sa.Column("sync_error", sa.String(length=180), nullable=True),
        sa.CheckConstraint("default_season BETWEEN 0 AND 999", name="valid_doodstream_season"),
        sa.ForeignKeyConstraint(["media_id"], ["media.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("media_id"),
        sa.UniqueConstraint("folder_id"),
    )


def downgrade():
    op.drop_table("doodstream_bindings")
    op.drop_column("settings", "doodstream_enabled")
