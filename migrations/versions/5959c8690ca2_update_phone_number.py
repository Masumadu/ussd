"""update phone number

Revision ID: 5959c8690ca2
Revises: 62f034785080
Create Date: 2025-06-13 12:58:00.191722

"""
from alembic import op

# revision identifiers, used by Alembic.
revision = "5959c8690ca2"
down_revision = "62f034785080"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "UPDATE users SET phone = REPLACE(phone, '+', '') WHERE phone LIKE '+%';"
    )


def downgrade() -> None:
    op.execute(
        "UPDATE users SET phone = '+' || phone WHERE phone NOT LIKE '+%' AND phone ~ '^[0-9]+$';"  # noqa
    )
