"""Add license seniority conditions to user groups

Revision ID: a3d5f7c9e1b2
Revises: 4f6c2a9d1e73
Create Date: 2026-12-02 12:00:00.000000

"""

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision = "a3d5f7c9e1b2"
down_revision = "4f6c2a9d1e73"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "group_license_seniority_conditions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("group_id", sa.Integer(), nullable=False),
        sa.Column("invert", sa.Boolean(), nullable=False),
        sa.Column("max_seniority", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["group_id"],
            ["user_groups.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_group_license_seniority_conditions_group_id"),
        "group_license_seniority_conditions",
        ["group_id"],
        unique=False,
    )


def downgrade():
    op.drop_index(
        op.f("ix_group_license_seniority_conditions_group_id"),
        table_name="group_license_seniority_conditions",
    )
    op.drop_table("group_license_seniority_conditions")
