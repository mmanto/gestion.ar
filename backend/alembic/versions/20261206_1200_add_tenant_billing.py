"""add tenant billing settings and payments

Cobros y abonos del backoffice UrbanVoice (ADR-046): el tenant base factura a
sus tenants derivados. Los comprobantes y su revisión quedan para una segunda
migración.

Revision ID: d9f2b4c6a381
Revises: c8e1a3f5b270
Create Date: 2026-12-06 12:00:00.000000+00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "d9f2b4c6a381"
down_revision: Union[str, None] = "c8e1a3f5b270"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "tenant_billing_settings",
        sa.Column("tenant_id", sa.Text(), nullable=False),
        sa.Column("grace_days", sa.Integer(), server_default="7", nullable=False),
        sa.Column("soon_days", sa.Integer(), server_default="7", nullable=False),
        sa.Column("auto_suspend", sa.Boolean(), server_default="true", nullable=False),
        sa.Column("holder", sa.Text(), nullable=True),
        sa.Column("cuit", sa.Text(), nullable=True),
        sa.Column("alias", sa.Text(), nullable=True),
        sa.Column("receipt_seq", sa.Integer(), server_default="0", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.tenant_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("tenant_id"),
        sa.CheckConstraint("grace_days >= 0 AND grace_days <= 90", name="ck_tenant_billing_grace_days"),
        sa.CheckConstraint("soon_days >= 0 AND soon_days <= 90", name="ck_tenant_billing_soon_days"),
        sa.CheckConstraint("receipt_seq >= 0", name="ck_tenant_billing_receipt_seq"),
    )

    op.create_table(
        "tenant_payments",
        sa.Column("payment_id", sa.Text(), nullable=False),
        sa.Column("tenant_id", sa.Text(), nullable=False),
        sa.Column("payer_tenant_id", sa.Text(), nullable=False),
        sa.Column("amount", sa.Numeric(12, 2), nullable=False),
        sa.Column("months", sa.Integer(), nullable=False),
        sa.Column("paid_at", sa.Date(), nullable=False),
        sa.Column("period_from", sa.Date(), nullable=False),
        sa.Column("period_to", sa.Date(), nullable=False),
        sa.Column("method", sa.Text(), nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("receipt_number", sa.Integer(), nullable=False),
        sa.Column("created_by", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.tenant_id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["payer_tenant_id"], ["tenants.tenant_id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by"], ["users.username"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("payment_id"),
        sa.CheckConstraint("amount >= 0", name="ck_tenant_payments_amount"),
        sa.CheckConstraint("months >= 1 AND months <= 24", name="ck_tenant_payments_months"),
        sa.CheckConstraint("period_to > period_from", name="ck_tenant_payments_period"),
    )
    op.create_index("ix_tenant_payments_tenant_paid", "tenant_payments", ["tenant_id", "paid_at"])
    op.create_index("ix_tenant_payments_payer_period", "tenant_payments", ["payer_tenant_id", "period_to"])
    op.create_index("ux_tenant_payments_receipt", "tenant_payments", ["tenant_id", "receipt_number"], unique=True)


def downgrade() -> None:
    op.drop_index("ux_tenant_payments_receipt", table_name="tenant_payments")
    op.drop_index("ix_tenant_payments_payer_period", table_name="tenant_payments")
    op.drop_index("ix_tenant_payments_tenant_paid", table_name="tenant_payments")
    op.drop_table("tenant_payments")
    op.drop_table("tenant_billing_settings")
