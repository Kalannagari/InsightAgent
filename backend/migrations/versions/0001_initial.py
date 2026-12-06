"""Adopt the initialized application schema or create it on a fresh app schema."""

from pathlib import Path
from alembic import op
import sqlalchemy as sa

revision = "0001"
down_revision = None


def upgrade():
    db = op.get_bind()
    if not db.scalar(sa.text("SELECT to_regclass('app.documents') IS NOT NULL")):
        root = Path(__file__).resolve().parents[2]
        for statement in (root / "app" / "db" / "schema.sql").read_text().split(";"):
            if statement.strip():
                op.execute(statement)


def downgrade():
    for t in [
        "eval_runs",
        "user_preferences",
        "sql_queries",
        "messages",
        "agent_steps",
        "agent_runs",
        "conversations",
        "chunks",
        "documents",
    ]:
        op.drop_table(t, schema="app")
