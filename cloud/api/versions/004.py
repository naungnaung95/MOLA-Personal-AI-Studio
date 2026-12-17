from alembic import op

revision = "004"
down_revision = "003"


def upgrade():
    # Fresh installs already read the current schema in revision 001.
    op.execute("ALTER TABLE jobs ADD COLUMN IF NOT EXISTS "
               "progress INTEGER NOT NULL DEFAULT 0 CHECK (progress BETWEEN 0 AND 100)")
    op.execute("UPDATE jobs SET progress=100 WHERE status='complete'")


def downgrade():
    op.execute("ALTER TABLE jobs DROP COLUMN progress")
