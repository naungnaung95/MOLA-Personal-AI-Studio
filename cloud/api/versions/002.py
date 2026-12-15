from alembic import op

revision = "002"
down_revision = "001"


def upgrade():
    op.execute("ALTER TABLE users ADD COLUMN recovery_hash TEXT")


def downgrade():
    raise RuntimeError("Restore a verified pre-migration snapshot to preserve recovery codes")
