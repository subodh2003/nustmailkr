"""Add candidate work history, contact phone and resume recommendation metadata."""

import sqlalchemy as sa
from alembic import op

revision = "0006_personalized_workflow"
down_revision = "0005_saas_accounts"
branch_labels = None
depends_on = None


def _columns(table: str) -> set[str]:
    return {column["name"] for column in sa.inspect(op.get_bind()).get_columns(table)}


def upgrade() -> None:
    profile_columns = _columns("candidate_profiles")
    if "phone" not in profile_columns:
        op.add_column("candidate_profiles", sa.Column("phone", sa.String(length=40), nullable=False, server_default=""))
    if "total_experience_years" not in profile_columns:
        op.add_column("candidate_profiles", sa.Column("total_experience_years", sa.Float(), nullable=False, server_default="0"))
    if "work_experience" not in profile_columns:
        op.add_column("candidate_profiles", sa.Column("work_experience", sa.JSON(), nullable=False, server_default="[]"))

    draft_columns = _columns("email_drafts")
    if "recommended_resume" not in draft_columns:
        op.add_column("email_drafts", sa.Column("recommended_resume", sa.String(length=120), nullable=True))


def downgrade() -> None:
    draft_columns = _columns("email_drafts")
    if "recommended_resume" in draft_columns:
        op.drop_column("email_drafts", "recommended_resume")
    profile_columns = _columns("candidate_profiles")
    for column in ("work_experience", "total_experience_years", "phone"):
        if column in profile_columns:
            op.drop_column("candidate_profiles", column)
