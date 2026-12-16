from pathlib import Path
from alembic import op

revision = "003"
down_revision = "002"


def upgrade():
    op.execute((Path(__file__).resolve().parents[1] / "manual.sql").read_text())
    op.execute("CREATE INDEX manual_customer ON manual_transactions(owner,created)")
    op.execute("CREATE TRIGGER protect BEFORE UPDATE OR DELETE ON manual_transactions "
               "FOR EACH ROW EXECUTE FUNCTION protect_history()")


def downgrade():
    raise RuntimeError("Restore a verified backup to preserve manual transaction history")
