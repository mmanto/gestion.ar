"""Cobros y abonos del tenant base a sus tenants derivados (ADR-046)."""

from datetime import date
from typing import List, Optional

from pydantic import BaseModel, Field


class BillingSettingsOut(BaseModel):
    grace_days: int
    soon_days: int
    auto_suspend: bool
    holder: Optional[str] = None
    cuit: Optional[str] = None
    alias: Optional[str] = None


class BillingSettingsUpdate(BaseModel):
    grace_days: Optional[int] = Field(None, ge=0, le=90)
    soon_days: Optional[int] = Field(None, ge=0, le=90)
    auto_suspend: Optional[bool] = None
    holder: Optional[str] = Field(None, max_length=200)
    cuit: Optional[str] = Field(None, max_length=40)
    alias: Optional[str] = Field(None, max_length=100)


class BillingPaymentCreate(BaseModel):
    payer_tenant_id: str = Field(..., min_length=1, max_length=100)
    amount: float = Field(..., ge=0, le=100_000_000)
    months: int = Field(1, ge=1, le=24)
    paid_at: date
    method: str = Field(..., min_length=1, max_length=40)
    note: Optional[str] = Field(None, max_length=500)
    #: Opcional para corregir el inicio del período; por defecto se toma el
    #: final del último período pago o la fecha de hoy.
    period_from: Optional[date] = None


class BillingPaymentOut(BaseModel):
    payment_id: str
    payer_tenant_id: str
    payer_name: str
    payer_slug: Optional[str] = None
    amount: float
    months: int
    paid_at: date
    period_from: date
    period_to: date
    method: str
    note: Optional[str] = None
    receipt_number: int
    created_by: Optional[str] = None
    created_at: str


class BillingDueOut(BaseModel):
    payer_tenant_id: str
    name: str
    slug: Optional[str] = None
    domain: Optional[str] = None
    phone: Optional[str] = None
    status: str
    plan_id: str
    plan_name: str
    plan_amount: float
    due_date: date
    left_days: int
    months_due: int
    amount_due: float


class BillingSummaryOut(BaseModel):
    month: str
    settings: BillingSettingsOut
    overdue_amount: float
    overdue_count: int
    pending_proofs: int
    collected_month: float
    collected_count: int
    mrr: float
    active_count: int
    due: List[BillingDueOut]


class BillingPaymentsOut(BaseModel):
    month: str
    payments: List[BillingPaymentOut]
    total: float
    count: int
