"""Initial schema.

Revision ID: 001
Revises:
Create Date: 2026-12-06
"""

from alembic import op

from ara.models import Base

revision = "001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    Base.metadata.create_all(bind=op.get_bind())


def downgrade() -> None:
    Base.metadata.drop_all(bind=op.get_bind())
