"""Add research, contact, outreach and application-history tables."""

import sqlalchemy as sa
from alembic import op

from app.db import Base
import app.models  # noqa: F401

revision = "0002_outreach"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    tables = set(sa.inspect(bind).get_table_names())

    if "recruiter_contacts" in tables:
        columns = {column["name"] for column in sa.inspect(bind).get_columns("recruiter_contacts")}
        if "created_at" not in columns:
            op.add_column(
                "recruiter_contacts",
                sa.Column("created_at", sa.DateTime(timezone=True), nullable=True, server_default=sa.func.now()),
            )
    if "email_drafts" in tables:
        columns = {column["name"] for column in sa.inspect(bind).get_columns("email_drafts")}
        if "resume_attachment_required" not in columns:
            op.add_column(
                "email_drafts",
                sa.Column("resume_attachment_required", sa.Boolean(), nullable=False, server_default=sa.true()),
            )

    Base.metadata.create_all(bind=bind)


def downgrade() -> None:
    bind = op.get_bind()
    tables = set(sa.inspect(bind).get_table_names())
    for table_name in (
        "integration_accounts", "email_history", "application_events", "follow_ups", "company_research",
    ):
        if table_name in tables:
            op.drop_table(table_name)
