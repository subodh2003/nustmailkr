"""Track the source board for reliable re-verification."""

import sqlalchemy as sa
from alembic import op

revision = "0003_source_board"
down_revision = "0002_outreach"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    columns = {column["name"] for column in sa.inspect(bind).get_columns("job_listings")}
    if "source_board" not in columns:
        op.add_column(
            "job_listings",
            sa.Column("source_board", sa.String(length=180), nullable=False, server_default=""),
        )


def downgrade() -> None:
    bind = op.get_bind()
    columns = {column["name"] for column in sa.inspect(bind).get_columns("job_listings")}
    if "source_board" in columns:
        op.drop_column("job_listings", "source_board")
