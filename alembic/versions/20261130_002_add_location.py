"""add optional location to devices

Revision ID: 20261130_002
Revises: 20261130_001
"""
from alembic import op
import sqlalchemy as sa

revision = "20261130_002"
down_revision = "20261130_001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("devices", sa.Column("location", sa.String(length=255), nullable=True))


def downgrade() -> None:
    op.drop_column("devices", "location")
