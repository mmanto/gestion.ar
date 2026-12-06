"""Cobros y abonos del tenant base a sus tenants derivados (ADR-046).

Superficie del `admin` del tenant base y del `partner`: misma autorización que
`/api/partner/tenants`. No expone datos de otros tenants.
"""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.auth_service import User
from app.dependencies.auth import get_current_user, require_role
from app.models.billing import BillingPaymentCreate, BillingSettingsUpdate
from app.services.billing_service import get_billing_service
from app.services.partner_service import get_partner_service

router = APIRouter(
    prefix="/api/partner/billing",
    tags=["partner-billing"],
    dependencies=[Depends(require_role("admin", "partner"))],
)

MONTH_PATTERN = r"^\d{4}-(0[1-9]|1[0-2])$"


def _base(current_user: User) -> str:
    return get_partner_service().base_tenant_id(current_user)


def _serialize(model) -> dict:
    return model.model_dump(mode="json")


@router.get("/settings", response_model=dict)
async def get_settings(current_user: User = Depends(get_current_user)):
    """Configuración de cobro del tenant base (defaults si nunca se guardó)."""
    settings = await get_billing_service().get_settings(_base(current_user))
    return {"success": True, "settings": _serialize(settings)}


@router.put("/settings", response_model=dict)
async def update_settings(
    data: BillingSettingsUpdate,
    current_user: User = Depends(get_current_user),
):
    settings = await get_billing_service().update_settings(_base(current_user), data)
    return {"success": True, "settings": _serialize(settings)}


@router.get("/summary", response_model=dict)
async def get_summary(
    month: Optional[str] = Query(None, pattern=MONTH_PATTERN),
    current_user: User = Depends(get_current_user),
):
    """KPIs, vencimientos y configuración del mes pedido (default: el actual)."""
    summary = await get_billing_service().summary(_base(current_user), month)
    return {"success": True, **_serialize(summary)}


@router.get("/payments", response_model=dict)
async def list_payments(
    month: Optional[str] = Query(None, pattern=MONTH_PATTERN),
    current_user: User = Depends(get_current_user),
):
    """Pagos recibidos en el mes (default: el actual)."""
    result = await get_billing_service().list_payments(_base(current_user), month)
    return {"success": True, **_serialize(result)}


@router.post("/payments", response_model=dict, status_code=status.HTTP_201_CREATED)
async def create_payment(
    data: BillingPaymentCreate,
    current_user: User = Depends(get_current_user),
):
    """Registra un pago manual de un cliente (tenant derivado)."""
    try:
        payment = await get_billing_service().create_payment(
            _base(current_user), data, current_user.username
        )
    except LookupError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Cliente no encontrado")
    except ValueError as e:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(e))
    return {"success": True, "payment": _serialize(payment)}
