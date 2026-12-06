"""Reglas puras de Cobros: meses, vencimiento y estado (sin base de datos)."""

from datetime import date, datetime, timezone
from types import SimpleNamespace

from app.models.billing import BillingSettingsOut
from app.services.billing_service import (
    add_months,
    billing_state,
    build_due,
    month_bounds,
    months_due,
)


def _tenant(**overrides):
    values = {
        "tenant_id": "tenant_child",
        "name": "Cliente Uno",
        "slug": "cliente-uno",
        "domain": "cliente.test",
        "status": "active",
        "plan_id": "pro",
        "settings": {},
        "branding": {},
        "parent_tenant_id": "tenant_base",
        "created_at": datetime(2026, 1, 15, tzinfo=timezone.utc),
    }
    values.update(overrides)
    return SimpleNamespace(**values)


SETTINGS = BillingSettingsOut(grace_days=7, soon_days=7, auto_suspend=True)
PLAN = SimpleNamespace(plan_id="pro", name="Pro", amount=40000)


def test_add_months_clamps_to_last_day():
    assert add_months(date(2026, 1, 31), 1) == date(2026, 2, 28)
    assert add_months(date(2026, 12, 15), 1) == date(2027, 1, 15)
    assert add_months(date(2026, 3, 31), 2) == date(2026, 5, 31)


def test_month_bounds():
    assert month_bounds("2026-12") == (date(2026, 12, 1), date(2027, 1, 1))
    assert month_bounds("2026-01") == (date(2026, 1, 1), date(2026, 2, 1))


def test_billing_state_respects_manual_status_and_grace():
    today = date(2026, 3, 1)
    assert billing_state("suspended", date(2026, 2, 1), today, auto_suspend=True) == "suspendido"
    assert billing_state("suspended", date(2026, 3, 15), today, auto_suspend=True) == "activo"
    assert billing_state("trial", today, today, auto_suspend=True) == "prueba"
    assert billing_state("trial", date(2026, 2, 1), today, auto_suspend=True) == "suspendido"
    assert billing_state("active", today, today, soon_days=7, auto_suspend=True) == "pronto"
    assert billing_state("active", date(2026, 2, 25), today, grace_days=7, auto_suspend=True) == "atrasado"
    assert billing_state("active", date(2026, 2, 1), today, grace_days=7, auto_suspend=True) == "suspendido"


def test_build_due_uses_last_period_and_plan_amount():
    row = build_due(
        _tenant(),
        plan=PLAN,
        last_period_to=None,
        settings=SETTINGS,
        today=date(2026, 2, 10),
    )
    assert row.due_date == date(2026, 2, 15)
    assert row.status == "pronto"
    assert row.amount_due == 40000

    overdue = build_due(
        _tenant(),
        plan=PLAN,
        last_period_to=date(2026, 1, 1),
        settings=SETTINGS,
        today=date(2026, 2, 20),
    )
    assert overdue.status == "suspendido"
    assert overdue.months_due == 2
    assert overdue.amount_due == 80000


def test_months_due_only_for_overdue():
    today = date(2026, 3, 1)
    assert months_due("atrasado", date(2026, 2, 1), today) == 1
    assert months_due("atrasado", date(2026, 1, 1), today) == 2
    assert months_due("pronto", date(2026, 3, 5), today) == 1
