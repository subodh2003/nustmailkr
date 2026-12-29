"""Add account records and tenant ownership to personal data.

Earlier bootstrap migrations call Base.metadata.create_all(), so this revision
must also tolerate the account schema already being present on a fresh install.
"""

import sqlalchemy as sa
from alembic import op

revision = "0005_saas_accounts"
down_revision = "0004_gmail_resume_oauth"
branch_labels = None
depends_on = None


def _table_columns(bind, table: str) -> dict:
    return {column["name"]: column for column in sa.inspect(bind).get_columns(table)}


def _ensure_owner(table: str) -> None:
    bind = op.get_bind()
    columns = _table_columns(bind, table)
    if "owner_id" not in columns:
        with op.batch_alter_table(table) as batch:
            batch.add_column(sa.Column("owner_id", sa.String(length=128), nullable=True))
        op.execute(sa.text(f"UPDATE {table} SET owner_id = 'legacy' WHERE owner_id IS NULL"))
        with op.batch_alter_table(table) as batch:
            batch.alter_column(
                "owner_id", existing_type=sa.String(length=128), nullable=False
            )


def _ensure_unique(table: str, name: str, columns: list[str]) -> None:
    bind = op.get_bind()
    existing = {
        tuple(item.get("column_names") or ())
        for item in sa.inspect(bind).get_unique_constraints(table)
    }
    if tuple(columns) not in existing:
        with op.batch_alter_table(table) as batch:
            batch.create_unique_constraint(name, columns)


def _drop_legacy_unique(table: str, columns: list[str]) -> None:
    bind = op.get_bind()
    legacy = [
        item for item in sa.inspect(bind).get_unique_constraints(table)
        if tuple(item.get("column_names") or ()) == tuple(columns)
    ]
    for item in legacy:
        name = item.get("name") or f"uq_{table}_{columns[0]}"
        with op.batch_alter_table(table, naming_convention={
            "uq": "uq_%(table_name)s_%(column_0_name)s"
        }) as batch:
            batch.drop_constraint(name, type_="unique")


def _ensure_owner_index(table: str) -> None:
    bind = op.get_bind()
    indexes = {item["name"] for item in sa.inspect(bind).get_indexes(table)}
    name = f"ix_{table}_owner_id"
    if name not in indexes:
        op.create_index(name, table, ["owner_id"])


def upgrade() -> None:
    bind = op.get_bind()
    tables = set(sa.inspect(bind).get_table_names())
    if "user_accounts" not in tables:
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

    indexes = {item["name"] for item in sa.inspect(bind).get_indexes("user_accounts")}
    if "ix_user_accounts_email" not in indexes:
        op.create_index("ix_user_accounts_email", "user_accounts", ["email"])

    for table in (
        "candidate_profiles", "company_research", "recruiter_contacts", "email_drafts",
        "oauth_states", "job_sources", "applications", "integration_accounts",
    ):
        _ensure_owner(table)

    _drop_legacy_unique("job_sources", ["kind", "board_key"])
    _drop_legacy_unique("applications", ["job_id"])
    _ensure_unique("candidate_profiles", "uq_candidate_profiles_owner_id", ["owner_id"])
    _ensure_unique("job_sources", "uq_source_owner_kind_board", ["owner_id", "kind", "board_key"])
    _ensure_unique("applications", "uq_application_owner_job", ["owner_id", "job_id"])
    _ensure_unique("integration_accounts", "uq_integration_provider_account", ["provider", "account_email"])
    _ensure_unique(
        "integration_accounts", "uq_integration_owner_provider_account",
        ["owner_id", "provider", "account_email"],
    )
    for table in (
        "candidate_profiles", "company_research", "recruiter_contacts", "email_drafts",
        "oauth_states", "job_sources", "applications", "integration_accounts",
    ):
        _ensure_owner_index(table)


def downgrade() -> None:
    # Personal records are deliberately retained; removing tenant identifiers
    # would make a rollback unsafe for a multi-account database.
    pass
