"""Autorización de `/api/partner/billing/*`: mismo alcance que Clientes."""

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.auth_service import User
from app.dependencies.auth import get_current_user
from app.models.billing import BillingSettingsOut
from app.routers import billing_router


class _FakePartnerService:
    @staticmethod
    def base_tenant_id(user):
        return user.tenant_id


class _FakeBillingService:
    async def get_settings(self, base_tenant_id):
        return BillingSettingsOut(
            grace_days=7, soon_days=7, auto_suspend=True,
            holder="UrbanVoice", cuit=None, alias=None,
        )


def _client_for(monkeypatch, role: str) -> TestClient:
    monkeypatch.setattr(billing_router, "get_partner_service", lambda: _FakePartnerService())
    monkeypatch.setattr(billing_router, "get_billing_service", lambda: _FakeBillingService())
    app = FastAPI()
    app.include_router(billing_router.router)
    app.dependency_overrides[get_current_user] = lambda: User(
        username=f"{role}_user", role=role, tenant_id="tenant_base"
    )
    return TestClient(app)


@pytest.mark.parametrize("role", ["partner", "admin"])
def test_billing_admits_partner_and_base_admin(monkeypatch, role):
    response = _client_for(monkeypatch, role).get("/api/partner/billing/settings")
    assert response.status_code == 200
    assert response.json()["settings"]["grace_days"] == 7


def test_billing_rejects_operativo(monkeypatch):
    response = _client_for(monkeypatch, "operativo").get("/api/partner/billing/settings")
    assert response.status_code == 403
