from alembic import op
import sqlalchemy as sa

revision = "0003"
down_revision = "0002"


def upgrade():
    op.create_table(
        "mule_indicators",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("account_id", sa.String(64), index=True),
        sa.Column("fan_in", sa.Integer),
        sa.Column("fan_out", sa.Integer),
        sa.Column("avg_hold_hours", sa.Float),
        sa.Column("txn_count_24h", sa.Integer),
        sa.Column("round_amount_ratio", sa.Float),
        sa.Column("mule_score", sa.Float),
        sa.Column("computed_at", sa.DateTime, server_default=sa.func.now()),
    )
    op.create_table(
        "structuring_events",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("account_id", sa.String(64), index=True),
        sa.Column("threshold", sa.Numeric(18, 2)),
        sa.Column("txn_count", sa.Integer),
        sa.Column("aggregate", sa.Numeric(18, 2)),
        sa.Column("window_start", sa.DateTime),
        sa.Column("window_end", sa.DateTime),
        sa.Column("evidence", sa.Text, server_default="{}"),
    )
    op.create_table(
        "str_filings",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("case_id", sa.String(64), index=True),
        sa.Column("filed_by", sa.String(128)),
        sa.Column("filed_at", sa.DateTime, server_default=sa.func.now()),
        sa.Column("regulator_ref", sa.String(128), nullable=True),
        sa.Column("narrative", sa.Text, server_default=""),
        sa.Column("status", sa.String(32), server_default="DRAFT"),
        sa.Column("outcome", sa.String(64), nullable=True),
        sa.Column("outcome_at", sa.DateTime, nullable=True),
        sa.Column("outcome_notes", sa.Text, server_default=""),
    )
    op.create_table(
        "edd_actions",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("account_id", sa.String(64), index=True),
        sa.Column("action", sa.String(32)),
        sa.Column("reason", sa.Text),
        sa.Column("requested_by", sa.String(128)),
        sa.Column("approved_by", sa.String(128), nullable=True),
        sa.Column("status", sa.String(32), server_default="PENDING"),
        sa.Column("created_at", sa.DateTime, server_default=sa.func.now()),
        sa.Column("effective_at", sa.DateTime, nullable=True),
    )
    op.create_table(
        "intelligence_entries",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("entity_id", sa.String(64), index=True),
        sa.Column("source", sa.String(64)),
        sa.Column("category", sa.String(64)),
        sa.Column("title", sa.String(255)),
        sa.Column("detail", sa.Text),
        sa.Column("severity", sa.String(16), server_default="MEDIUM"),
        sa.Column("external_ref", sa.String(128), nullable=True),
        sa.Column("received_at", sa.DateTime, server_default=sa.func.now()),
    )


def downgrade():
    for t in ("intelligence_entries", "edd_actions", "str_filings",
              "structuring_events", "mule_indicators"):
        op.drop_table(t)
