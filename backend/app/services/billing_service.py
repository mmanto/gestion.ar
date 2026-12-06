"""Cobros del tenant base a sus tenants derivados (ADR-046).

El tenant base (el UrbanVoice del reseller) cobra a sus clientes, que en este
modelo son tenants hijos (`tenants.parent_tenant_id`). La deuda se calcula a
partir del último pago (`tenant_payments.period_to`) y de la fecha de alta del
hijo; no hay job de suspensión: esta fase expone datos y registra pagos.

Funciones puras (`add_months`, `billing_state`, `build_due`) para testear las
reglas sin base de datos.
"""

from __future__ import annotations

import calendar
import math
import uuid
from datetime import date, datetime, timezone
from typing import Dict, List, Optional, Tuple

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.db.database import AsyncSessionLocal
from app.db.models import Plan as PlanModel
from app.db.models import Tenant as TenantModel
from app.db.models import TenantBillingSettings as BillingSettingsModel
from app.db.models import TenantPayment as PaymentModel
from app.models.billing import (
    BillingDueOut,
    BillingPaymentCreate,
    BillingPaymentOut,
    BillingPaymentsOut,
    BillingSettingsOut,
    BillingSettingsUpdate,
    BillingSummaryOut,
)

#: Estados de cobro en el orden en que se muestran (más urgente primero).
STATE_ORDER = {"suspendido": 0, "atrasado": 1, "pronto": 2, "prueba": 3}

DEFAULT_GRACE_DAYS = 7
DEFAULT_SOON_DAYS = 7


def add_months(day: date, months: int) -> date:
    """Suma meses calendario conservando el día o el último del mes destino."""
    month_index = day.month - 1 + months
    year = day.year + month_index // 12
    month = month_index % 12 + 1
    max_day = calendar.monthrange(year, month)[1]
    return date(year, month, min(day.day, max_day))


def month_bounds(month: str) -> Tuple[date, date]:
    """`YYYY-MM` → [primer día, primer día del mes siguiente)."""
    year, mon = (int(part) for part in month.split("-"))
    start = date(year, mon, 1)
    end = date(year + (1 if mon == 12 else 0), 1 if mon == 12 else mon + 1, 1)
    return start, end


def current_month() -> str:
    today = date.today()
    return f"{today.year:04d}-{today.month:02d}"


def _to_date(value) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    raise TypeError(f"Se esperaba date, llegó {type(value)!r}")


def billing_state(
    tenant_status: str,
    due_date: date,
    today: date,
    *,
    grace_days: int = DEFAULT_GRACE_DAYS,
    soon_days: int = DEFAULT_SOON_DAYS,
    auto_suspend: bool = True,
) -> str:
    """Estado de cobro de un cliente a partir de su vencimiento.

    `suspended` del tenant gana sobre el cálculo: una suspensión manual no se
    confunde con deuda. `trial` se mantiene como prueba.
    """
    left = (due_date - today).days
    if tenant_status == "trial" and left >= 0:
        return "prueba"
    if left >= 0:
        return "pronto" if left <= soon_days else "activo"
    # Una suspensión manual sin deuda no es un problema de Cobros; si además
    # está vencido, se muestra suspendido. La suspensión efectiva no se toca.
    if tenant_status == "suspended" or (auto_suspend and -left > grace_days):
        return "suspendido"
    return "atrasado"


def months_due(state: str, due_date: date, today: date) -> int:
    if state not in ("atrasado", "suspendido"):
        return 1
    return max(1, math.ceil((today - due_date).days / 30))


def _settings_out(row: Optional[BillingSettingsModel]) -> BillingSettingsOut:
    if not row:
        return BillingSettingsOut(
            grace_days=DEFAULT_GRACE_DAYS,
            soon_days=DEFAULT_SOON_DAYS,
            auto_suspend=True,
            holder=None,
            cuit=None,
            alias=None,
        )
    return BillingSettingsOut(
        grace_days=row.grace_days,
        soon_days=row.soon_days,
        auto_suspend=row.auto_suspend,
        holder=row.holder,
        cuit=row.cuit,
        alias=row.alias,
    )


def _phone_of(tenant: TenantModel) -> Optional[str]:
    for source in (tenant.settings or {}, tenant.branding or {}):
        for key in ("billing_phone", "contact_phone", "phone", "whatsapp"):
            value = source.get(key) if isinstance(source, dict) else None
            if isinstance(value, str) and value.strip():
                return value.strip()
    return None


def build_due(
    tenant: TenantModel,
    *,
    plan: Optional[PlanModel],
    last_period_to: Optional[date],
    settings: BillingSettingsOut,
    today: Optional[date] = None,
) -> BillingDueOut:
    """Arma la fila de vencimiento de un cliente (sin base de datos)."""
    today = today or date.today()
    created = _to_date(tenant.created_at)
    due_date = last_period_to or add_months(created, 1)
    state = billing_state(
        tenant.status,
        due_date,
        today,
        grace_days=settings.grace_days,
        soon_days=settings.soon_days,
        auto_suspend=settings.auto_suspend,
    )
    months = months_due(state, due_date, today)
    plan_amount = float(plan.amount) if plan and plan.amount is not None else 0.0
    return BillingDueOut(
        payer_tenant_id=tenant.tenant_id,
        name=tenant.name,
        slug=tenant.slug,
        domain=tenant.domain,
        phone=_phone_of(tenant),
        status=state,
        plan_id=tenant.plan_id,
        plan_name=plan.name if plan else tenant.plan_id,
        plan_amount=plan_amount,
        due_date=due_date,
        left_days=(due_date - today).days,
        months_due=months,
        amount_due=round(plan_amount * months, 2),
    )


def _in_due_list(row: BillingDueOut) -> bool:
    return row.status in ("atrasado", "suspendido", "pronto") or (
        row.status == "prueba" and row.left_days <= 5
    )


def _payment_out(row: PaymentModel, payer: Optional[TenantModel]) -> BillingPaymentOut:
    return BillingPaymentOut(
        payment_id=row.payment_id,
        payer_tenant_id=row.payer_tenant_id,
        payer_name=payer.name if payer else row.payer_tenant_id,
        payer_slug=payer.slug if payer else None,
        amount=float(row.amount),
        months=row.months,
        paid_at=row.paid_at,
        period_from=row.period_from,
        period_to=row.period_to,
        method=row.method,
        note=row.note,
        receipt_number=row.receipt_number,
        created_by=row.created_by,
        created_at=row.created_at.isoformat() if row.created_at else "",
    )


class BillingService:
    """Cobros del tenant base: settings, vencimientos, pagos y resumen."""

    async def get_settings(self, base_tenant_id: str) -> BillingSettingsOut:
        async with AsyncSessionLocal() as session:
            return _settings_out(await session.get(BillingSettingsModel, base_tenant_id))

    async def update_settings(
        self, base_tenant_id: str, data: BillingSettingsUpdate
    ) -> BillingSettingsOut:
        async with AsyncSessionLocal() as session:
            row = await session.get(BillingSettingsModel, base_tenant_id)
            if not row:
                row = BillingSettingsModel(tenant_id=base_tenant_id)
                session.add(row)
            for key, value in data.model_dump(exclude_unset=True).items():
                setattr(row, key, value)
            await session.commit()
            await session.refresh(row)
            return _settings_out(row)

    async def summary(
        self, base_tenant_id: str, month: Optional[str] = None
    ) -> BillingSummaryOut:
        month = month or current_month()
        start, end = month_bounds(month)
        today = date.today()

        async with AsyncSessionLocal() as session:
            settings_row = await session.get(BillingSettingsModel, base_tenant_id)
            settings = _settings_out(settings_row)

            children = (await session.execute(
                select(TenantModel)
                .where(TenantModel.parent_tenant_id == base_tenant_id)
                .order_by(TenantModel.created_at)
            )).scalars().all()
            plans = {
                row.plan_id: row
                for row in (await session.execute(select(PlanModel))).scalars().all()
            }
            last_paid = {
                payer: period_to
                for payer, period_to in (await session.execute(
                    select(PaymentModel.payer_tenant_id, func.max(PaymentModel.period_to))
                    .where(PaymentModel.tenant_id == base_tenant_id)
                    .group_by(PaymentModel.payer_tenant_id)
                )).all()
            }
            collected, collected_count = (await session.execute(
                select(func.coalesce(func.sum(PaymentModel.amount), 0), func.count())
                .where(
                    PaymentModel.tenant_id == base_tenant_id,
                    PaymentModel.paid_at >= start,
                    PaymentModel.paid_at < end,
                )
            )).one()

        due: List[BillingDueOut] = []
        for child in children:
            row = build_due(
                child,
                plan=plans.get(child.plan_id),
                last_period_to=last_paid.get(child.tenant_id),
                settings=settings,
                today=today,
            )
            if _in_due_list(row):
                due.append(row)
        due.sort(key=lambda row: (STATE_ORDER.get(row.status, 9), row.left_days, row.name.lower()))

        overdue = [row for row in due if row.status in ("atrasado", "suspendido")]
        paying = [
            row for row in due
            if row.status in ("activo", "pronto", "atrasado") or (
                row.status == "prueba" and row.left_days > 5
            )
        ]
        # Los que no entraron en `due` porque están al día también cuentan para
        # el abono mensual; se reconstruyen desde los hijos sin volver a consultar.
        due_ids = {row.payer_tenant_id for row in due}
        for child in children:
            if child.tenant_id in due_ids:
                continue
            row = build_due(
                child,
                plan=plans.get(child.plan_id),
                last_period_to=last_paid.get(child.tenant_id),
                settings=settings,
                today=today,
            )
            if row.status in ("activo", "pronto", "atrasado"):
                paying.append(row)

        return BillingSummaryOut(
            month=month,
            settings=settings,
            overdue_amount=round(sum(row.amount_due for row in overdue), 2),
            overdue_count=len(overdue),
            pending_proofs=0,
            collected_month=float(collected or 0),
            collected_count=int(collected_count or 0),
            mrr=round(sum(row.plan_amount for row in paying), 2),
            active_count=len(paying),
            due=due,
        )

    async def list_payments(
        self, base_tenant_id: str, month: Optional[str] = None
    ) -> BillingPaymentsOut:
        month = month or current_month()
        start, end = month_bounds(month)
        async with AsyncSessionLocal() as session:
            rows = (await session.execute(
                select(PaymentModel)
                .where(
                    PaymentModel.tenant_id == base_tenant_id,
                    PaymentModel.paid_at >= start,
                    PaymentModel.paid_at < end,
                )
                .order_by(PaymentModel.paid_at.desc(), PaymentModel.created_at.desc())
            )).scalars().all()
            payers = {
                row.tenant_id: row
                for row in (await session.execute(
                    select(TenantModel).where(
                        TenantModel.tenant_id.in_({p.payer_tenant_id for p in rows})
                    )
                )).scalars().all()
            } if rows else {}

        payments = [_payment_out(row, payers.get(row.payer_tenant_id)) for row in rows]
        return BillingPaymentsOut(
            month=month,
            payments=payments,
            total=round(sum(p.amount for p in payments), 2),
            count=len(payments),
        )

    async def create_payment(
        self,
        base_tenant_id: str,
        data: BillingPaymentCreate,
        actor: Optional[str],
    ) -> BillingPaymentOut:
        async with AsyncSessionLocal() as session:
            payer = await session.get(TenantModel, data.payer_tenant_id)
            if (
                not payer
                or payer.parent_tenant_id != base_tenant_id
                or payer.tenant_id == base_tenant_id
            ):
                raise LookupError(data.payer_tenant_id)

            # Serializa la numeración de recibos por tenant base. Si todavía no
            # hay fila de settings, el INSERT ... ON CONFLICT la crea sin carrera.
            await session.execute(
                pg_insert(BillingSettingsModel)
                .values(tenant_id=base_tenant_id)
                .on_conflict_do_nothing(index_elements=["tenant_id"])
            )
            settings_row = (await session.execute(
                select(BillingSettingsModel)
                .where(BillingSettingsModel.tenant_id == base_tenant_id)
                .with_for_update()
            )).scalar_one()

            last_to = (await session.execute(
                select(func.max(PaymentModel.period_to)).where(
                    PaymentModel.tenant_id == base_tenant_id,
                    PaymentModel.payer_tenant_id == payer.tenant_id,
                )
            )).scalar_one()

            period_from = data.period_from or last_to or data.paid_at
            period_to = add_months(period_from, data.months)
            receipt_number = int(settings_row.receipt_seq or 0) + 1
            settings_row.receipt_seq = receipt_number

            payment = PaymentModel(
                payment_id=f"pay_{uuid.uuid4().hex[:12]}",
                tenant_id=base_tenant_id,
                payer_tenant_id=payer.tenant_id,
                amount=data.amount,
                months=data.months,
                paid_at=data.paid_at,
                period_from=period_from,
                period_to=period_to,
                method=data.method,
                note=data.note,
                receipt_number=receipt_number,
                created_by=actor,
            )
            session.add(payment)
            await session.commit()
            await session.refresh(payment)
            return _payment_out(payment, payer)


_service = BillingService()


def get_billing_service() -> BillingService:
    return _service
