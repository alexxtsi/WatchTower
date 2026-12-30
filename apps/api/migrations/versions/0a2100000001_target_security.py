"""Instance approvals and explicit review of monitors predating WT-210."""
from alembic import op
import sqlalchemy as sa

revision = "0a2100000001"
down_revision = "f91a273dc650"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "approved_targets",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("host", sa.String(253), nullable=False),
        sa.Column("protocol", sa.String(5), nullable=False),
        sa.Column("port", sa.Integer, nullable=False),
        sa.Column("description", sa.String(1000), nullable=False, server_default=""),
        sa.Column("enabled", sa.Boolean, nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("protocol IN ('http','https') AND port BETWEEN 1 AND 65535 AND host = lower(host)",
                           name="approval_origin"),
        sa.UniqueConstraint("protocol", "host", "port", name="approval_unique"),
    )
    op.add_column("monitors", sa.Column("requires_review", sa.Boolean, nullable=False, server_default=sa.true()))
    op.alter_column("monitors", "requires_review", server_default=sa.false())


def downgrade():
    op.drop_column("monitors", "requires_review")
    op.drop_table("approved_targets")
