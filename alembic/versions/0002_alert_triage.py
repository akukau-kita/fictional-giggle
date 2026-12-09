from alembic import op
import sqlalchemy as sa

revision = "0002"
down_revision = "0001"


def upgrade():
    op.add_column("detection_findings", sa.Column("triage_status", sa.String(), server_default="NEW"))
    op.add_column("detection_findings", sa.Column("triage_by", sa.String(), nullable=True))
    op.add_column("detection_findings", sa.Column("triage_at", sa.DateTime(), nullable=True))
    op.add_column("detection_findings", sa.Column("triage_reason", sa.Text(), nullable=True))
    op.create_index("ix_findings_triage", "detection_findings", ["triage_status"])


def downgrade():
    op.drop_index("ix_findings_triage")
    for c in ("triage_status", "triage_by", "triage_at", "triage_reason"):
        op.drop_column("detection_findings", c)
