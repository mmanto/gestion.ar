"""
Guarda de roles de `/api/partner/*` (ADR-046).

La sección Clientes del tema UrbanVoice está disponible para el `admin` del
tenant base y para el `partner` (permissions.ts les da `isAdmin`), pero
`operativo` no administra clientes. Este test fija esa frontera sin base de
datos: override de `get_current_user` y un servicio de partner falso.
"""

import pytest
from app.auth_service import User
from app.dependencies.auth import get_current_user
from app.routers import partner_router
from fastapi import FastAPI
from fastapi.testclient import TestClient


class _FakePartnerService:
    @staticmethod
    def base_tenant_id(user):
        return user.tenant_id

    @staticmethod
    async def list_tenants(base_tenant_id, skip=0, limit=20):
        return {"tenants": [], "total": 0, "page": 1, "pages": 0, "limit": limit}


def _client_for(monkeypatch, role: str) -> TestClient:
    monkeypatch.setattr(partner_router, "get_partner_service", lambda: _FakePartnerService())
    app = FastAPI()
    app.include_router(partner_router.router)
    app.dependency_overrides[get_current_user] = lambda: User(
        username=f"{role}_user", role=role, tenant_id="tenant_base"
    )
    return TestClient(app)


@pytest.mark.parametrize("role", ["partner", "admin"])
def test_partner_surface_admits_partner_and_base_admin(monkeypatch, role):
    client = _client_for(monkeypatch, role)
    response = client.get("/api/partner/tenants")
    assert response.status_code == 200


def test_partner_surface_still_rejects_operativo(monkeypatch):
    client = _client_for(monkeypatch, "operativo")
    response = client.get("/api/partner/tenants")
    assert response.status_code == 403
