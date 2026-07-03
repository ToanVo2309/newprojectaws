"""aws cognito + s3 file keys (Cách A)

Cộng thêm cột (nullable) để không phá schema cũ — local vẫn chạy song song.

Revision ID: 002_aws_cognito_s3
Revises: 001_init_schema
Create Date: 2026-07-03
"""

from alembic import op
import sqlalchemy as sa

revision = "002_aws_cognito_s3"
down_revision = "001_init_schema"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # users: Cognito subject + password_hash thành nullable (Cognito user không cần)
    op.add_column("users", sa.Column("cognito_id", sa.String(255), nullable=True))
    op.create_index("idx_users_cognito_id", "users", ["cognito_id"], unique=True)
    op.alter_column("users", "password_hash", existing_type=sa.String(), nullable=True)

    # analysis_jobs: file key inline (Cách A)
    op.add_column("analysis_jobs", sa.Column("cv_file_key", sa.Text(), nullable=True))
    op.add_column("analysis_jobs", sa.Column("jd_file_key", sa.Text(), nullable=True))
    op.add_column("analysis_jobs", sa.Column("storage_type", sa.String(20), nullable=True))

    # analysis_results: link report trên S3
    op.add_column("analysis_results", sa.Column("report_url", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("analysis_results", "report_url")

    op.drop_column("analysis_jobs", "storage_type")
    op.drop_column("analysis_jobs", "jd_file_key")
    op.drop_column("analysis_jobs", "cv_file_key")

    op.alter_column("users", "password_hash", existing_type=sa.String(), nullable=False)
    op.drop_index("idx_users_cognito_id", table_name="users")
    op.drop_column("users", "cognito_id")
