from alembic import op
from db import schema

revision = "001"
down_revision = None


def upgrade():
    for statement in schema().split(";"):
        if statement.strip():
            op.execute(statement)
    op.execute("""CREATE FUNCTION protect_history() RETURNS trigger LANGUAGE plpgsql AS $$
    BEGIN RAISE EXCEPTION 'append only'; END; $$""")
    for table in ("wallet_transactions", "audit_logs", "provider_usage"):
        op.execute(f"CREATE TRIGGER protect BEFORE UPDATE OR DELETE ON {table} "
                   "FOR EACH ROW EXECUTE FUNCTION protect_history()")


def downgrade():
    raise RuntimeError("Restore a verified pre-migration backup into a fresh database")
