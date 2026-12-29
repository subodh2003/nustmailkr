"""Add account records and tenant ownership to personal data."""

from alembic import op
import sqlalchemy as sa

revision = "0005_saas_accounts"
down_revision = "0004_gmail_resume_and_oauth"
branch_labels = None
depends_on = None


def _add_owner(table: str) -> None:
    with op.batch_alter_table(table) as batch:
        batch.add_column(sa.Column("owner_id", sa.String(length=128), nullable=True))
    op.execute(sa.text(f"UPDATE {table} SET owner_id = 'legacy' WHERE owner_id IS NULL"))
    with op.batch_alter_table(table) as batch:
        batch.alter_column("owner_id", existing_type=sa.String(length=128), nullable=False)


def upgrade() -> None:
    op.create_table(
        "user_accounts",
        sa.Column("uid", sa.String(length=128), primary_key=True),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("email_verified", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("plan", sa.String(length=24), nullable=False, server_default="free"),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="active"),
        sa.Column("terms_version", sa.String(length=32), nullable=True),
        sa.Column("terms_accepted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("privacy_version", sa.String(length=32), nullable=True),
        sa.Column("privacy_accepted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_user_accounts_email", "user_accounts", ["email"])

    _add_owner("company_research")
    _add_owner("recruiter_contacts")
    _add_owner("email_drafts")
    _add_owner("oauth_states")

    with op.batch_alter_table("job_sources") as batch:
        batch.add_column(sa.Column("owner_id", sa.String(length=128), nullable=True))
        batch.drop_constraint("uq_source_kind_board", type_="unique")
        batch.create_unique_constraint(
            "uq_source_owner_kind_board", ["owner_id", "kind", "board_key"]
        )
    op.execute(sa.text("UPDATE job_sources SET owner_id = 'legacy' WHERE owner_id IS NULL"))
    with op.batch_alter_table("job_sources") as batch:
        batch.alter_column("owner_id", existing_type=sa.String(length=128), nullable=False)

    with op.batch_alter_table("applications", naming_convention={
        "uq": "uq_%(table_name)s_%(column_0_name)s"
    }) as batch:
        batch.add_column(sa.Column("owner_id", sa.String(length=128), nullable=True))
        batch.drop_constraint("uq_applications_job_id", type_="unique")
        batch.create_unique_constraint("uq_application_owner_job", ["owner_id", "job_id"])
    op.execute(sa.text("UPDATE applications SET owner_id = 'legacy' WHERE owner_id IS NULL"))
    with op.batch_alter_table("applications") as batch:
        batch.alter_column("owner_id", existing_type=sa.String(length=128), nullable=False)

    with op.batch_alter_table("integration_accounts") as batch:
        batch.add_column(sa.Column("owner_id", sa.String(length=128), nullable=True))
        batch.drop_constraint("uq_integration_provider_account", type_="unique")
        batch.create_unique_constraint(
            "uq_integration_owner_provider_account", ["owner_id", "provider", "account_email"]
        )
    op.execute(sa.text("UPDATE integration_accounts SET owner_id = 'legacy' WHERE owner_id IS NULL"))
    with op.batch_alter_table("integration_accounts") as batch:
        batch.alter_column("owner_id", existing_type=sa.String(length=128), nullable=False)


def downgrade() -> None:
    with op.batch_alter_table("integration_accounts") as batch:
        batch.drop_constraint("uq_integration_owner_provider_account", type_="unique")
        batch.drop_column("owner_id")
        batch.create_unique_constraint(
            "uq_integration_provider_account", ["provider", "account_email"]
        )
    with op.batch_alter_table("applications", naming_convention={
        "uq": "uq_%(table_name)s_%(column_0_name)s"
    }) as batch:
        batch.drop_constraint("uq_application_owner_job", type_="unique")
        batch.drop_column("owner_id")
        batch.create_unique_constraint("uq_applications_job_id", ["job_id"])
    with op.batch_alter_table("job_sources") as batch:
        batch.drop_constraint("uq_source_owner_kind_board", type_="unique")
        batch.drop_column("owner_id")
        batch.create_unique_constraint("uq_source_kind_board", ["kind", "board_key"])
    for table in ("company_research", "recruiter_contacts", "email_drafts", "oauth_states"):
        with op.batch_alter_table(table) as batch:
            batch.drop_column("owner_id")
    op.drop_index("ix_user_accounts_email", table_name="user_accounts")
    op.drop_table("user_accounts")
