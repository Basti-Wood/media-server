"""Add automatic title sources and custom covers."""

from alembic import op
import sqlalchemy as sa

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "settings",
        sa.Column("tvmaze_enabled", sa.Boolean(), server_default=sa.true(), nullable=False),
    )
    op.create_table(
        "media_covers",
        sa.Column("media_id", sa.String(length=32), nullable=False),
        sa.Column("storage_key", sa.String(length=80), nullable=False),
        sa.ForeignKeyConstraint(["media_id"], ["media.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("media_id"),
        sa.UniqueConstraint("storage_key"),
    )
    op.create_table(
        "tvmaze_bindings",
        sa.Column("media_id", sa.String(length=32), nullable=False),
        sa.Column("show_id", sa.Integer(), nullable=False),
        sa.Column("last_synced_at", sa.BigInteger(), nullable=True),
        sa.Column("sync_error", sa.String(length=180), nullable=True),
        sa.ForeignKeyConstraint(["media_id"], ["media.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("media_id"),
    )
    op.create_index("ix_tvmaze_bindings_show_id", "tvmaze_bindings", ["show_id"])
    op.create_table(
        "release_templates",
        sa.Column("media_id", sa.String(length=32), nullable=False),
        sa.Column("pattern", sa.String(length=1800), nullable=False),
        sa.Column("daily_minute", sa.Integer(), nullable=False),
        sa.Column("start_season", sa.Integer(), nullable=False),
        sa.Column("start_number", sa.Integer(), nullable=False),
        sa.Column("next_season", sa.Integer(), nullable=False),
        sa.Column("next_number", sa.Integer(), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("initial_complete", sa.Boolean(), nullable=False),
        sa.Column("probe_day", sa.String(length=10), nullable=True),
        sa.Column("probe_count", sa.Integer(), nullable=False),
        sa.Column("next_check_at", sa.BigInteger(), nullable=False),
        sa.Column("last_checked_at", sa.BigInteger(), nullable=True),
        sa.Column("sync_error", sa.String(length=180), nullable=True),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["media_id"], ["media.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("media_id"),
    )
    op.create_index("ix_release_templates_next_check_at", "release_templates", ["next_check_at"])


def downgrade():
    op.drop_index("ix_release_templates_next_check_at", table_name="release_templates")
    op.drop_table("release_templates")
    op.drop_index("ix_tvmaze_bindings_show_id", table_name="tvmaze_bindings")
    op.drop_table("tvmaze_bindings")
    op.drop_table("media_covers")
    op.drop_column("settings", "tvmaze_enabled")
