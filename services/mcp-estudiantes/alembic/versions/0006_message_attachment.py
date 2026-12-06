"""adjuntos en el historial de chat

Revision ID: 0006
Revises: 0005
"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    attachment_type = sa.JSON(none_as_null=True).with_variant(JSONB(none_as_null=True), "postgresql")
    op.add_column("messages", sa.Column("attachment", attachment_type, nullable=True))


def downgrade() -> None:
    op.drop_column("messages", "attachment")
