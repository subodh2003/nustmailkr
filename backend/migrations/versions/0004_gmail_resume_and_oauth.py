"""Add Gmail resume storage and one-time OAuth state records."""

import sqlalchemy as sa
from alembic import op

revision = "0004_gmail_resume_oauth"
down_revision = "0003_source_board"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    columns = {column["name"] for column in sa.inspect(bind).get_columns("email_drafts")}
    if "resume_filename" not in columns:
        op.add_column("email_drafts", sa.Column("resume_filename", sa.String(length=255), nullable=True))
    if "resume_data" not in columns:
        op.add_column("email_drafts", sa.Column("resume_data", sa.LargeBinary(), nullable=True))
    if "oauth_states" not in sa.inspect(bind).get_table_names():
        op.create_table(
            "oauth_states",
            sa.Column("state_nonce", sa.String(length=96), primary_key=True),
            sa.Column("expires_at_epoch", sa.Float(), nullable=False),
        )


def downgrade() -> None:
    bind = op.get_bind()
    if "oauth_states" in sa.inspect(bind).get_table_names():
        op.drop_table("oauth_states")
    columns = {column["name"] for column in sa.inspect(bind).get_columns("email_drafts")}
    if "resume_data" in columns:
        op.drop_column("email_drafts", "resume_data")
    if "resume_filename" in columns:
        op.drop_column("email_drafts", "resume_filename")
