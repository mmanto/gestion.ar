"""
Modelos SQLAlchemy declarativos — esquema PostgreSQL (ADR-006).

Estos modelos conviven con los schemas Pydantic de app/models/, que siguen
siendo la fuente de verdad para las APIs (validación/serialización).
"""

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Column,
    Date,
    DateTime,
    Double,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB

from app.db.database import Base


class Plan(Base):
    """Plan de suscripción ofrecido a los tenants (ver estrategia de
    facturación, docs/dev/DECISIONS.md)."""

    __tablename__ = "plans"

    plan_id = Column(Text, primary_key=True)
    name = Column(Text, nullable=False)
    description = Column(Text, nullable=True)
    amount = Column(Numeric, nullable=False)
    periodicity = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    __table_args__ = (
        CheckConstraint("periodicity IN ('monthly', 'annual')", name="ck_plans_periodicity"),
    )


class Tenant(Base):
    __tablename__ = "tenants"

    tenant_id = Column(Text, primary_key=True)
    name = Column(Text, nullable=False)
    # Dominio propio del tenant (ej. "ius.com.mx") — no un subdominio de
    # gestion.ar, cada proyecto gestionado tiene su propio dominio (ver
    # docs/dev/DECISIONS.md, estrategia multi-tenant).
    domain = Column(Text, nullable=True)
    # Nombre interno del tenant: primer segmento de https://intellify.pro/<slug>/
    # (ver app/tenant_slug.py). Distinto de `domain`: el slug se resuelve por
    # path y no necesita DNS, router Traefik ni certificado propios. Nullable
    # porque los scripts históricos de alta (`backend/scripts/create_*_tenant.py`)
    # insertan tenants sin slug; toda alta desde la API lo completa.
    slug = Column(Text, nullable=True)
    status = Column(Text, nullable=False, default="active", server_default="active")
    branding = Column(JSONB, nullable=False, default=dict, server_default="{}")
    # Flags de runtime por tenant (p. ej. {"stats_two_cols_mobile": true}).
    # Antes se inyectaban por contenedor (TENANT_ID/STATS_TWO_COLS_MOBILE);
    # ahora viven en la BD para servir a un único contenedor frontend-tenant.
    settings = Column(JSONB, nullable=False, default=dict, server_default="{}")
    # SHA-256 de la API key del tenant (`tk_live_…`), nunca la key en claro.
    # La usa el cliente de voz (APK/PWA) para resolver tenant → canal de voz
    # sin JWT de usuario (ver ADR-035). Nullable: los tenants viejos no
    # tienen key hasta que el super_admin la emita.
    api_key_hash = Column(Text, nullable=True)
    # Todo tenant está suscripto a un plan específico (ver estrategia de
    # facturación) — FK a plans, no nullable (se backfillea en la migración
    # que introduce esta columna).
    plan_id = Column(Text, ForeignKey("plans.plan_id"), nullable=False)
    # Tenant base del que este tenant se derivó (NULL = tenant raíz). Sólo hay
    # un nivel: lo escribe el alta de un partner y no se propaga después — el
    # clon es una foto (ver ADR-041).
    parent_tenant_id = Column(Text, ForeignKey("tenants.tenant_id"), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    __table_args__ = (
        Index("ix_tenants_domain", "domain", unique=True, postgresql_where=text("domain IS NOT NULL")),
        # Un slug por tenant; los NULL (tenants viejos o creados por script)
        # no compiten, igual que `ix_tenants_domain`.
        Index("ix_tenants_slug", "slug", unique=True, postgresql_where=text("slug IS NOT NULL")),
        Index("ix_tenants_parent_tenant_id", "parent_tenant_id"),
        CheckConstraint(
            "parent_tenant_id IS NULL OR parent_tenant_id <> tenant_id",
            name="ck_tenants_parent_not_self",
        ),
        # Postgres permite múltiples NULL en un índice único: solo las keys
        # emitidas quedan restringidas a un tenant.
        Index("ix_tenants_api_key_hash", "api_key_hash", unique=True),
        Index("ix_tenants_status", "status"),
        Index("ix_tenants_plan_id", "plan_id"),
        CheckConstraint("status IN ('active', 'suspended', 'trial')", name="ck_tenants_status"),
    )


class TenantLLMConfig(Base):
    """Proveedor de IA del tenant (ADR-038): modelo + API key propia, cargados
    desde Ajustes › Proveedor de IA por un admin del tenant.

    Una fila por tenant (PK = tenant_id): OpenRouter/Claude/DeepSeek no son
    servicios de plataforma, así que sin fila el agente del tenant no responde
    (no hay fallback a las keys globales de `.env`). La key se guarda cifrada
    (`secrets_service.encrypt_secret`); en claro sólo existe en memoria y nunca
    se devuelve por la API — `api_key_hint` (últimos 4) es lo único visible.
    """

    __tablename__ = "tenant_llm_configs"

    tenant_id = Column(Text, ForeignKey("tenants.tenant_id", ondelete="CASCADE"), primary_key=True)
    provider = Column(Text, nullable=False)
    model = Column(Text, nullable=False)
    api_key_encrypted = Column(Text, nullable=False)
    api_key_hint = Column(Text, nullable=False)
    # Última validación exitosa contra el proveedor + último error (truncado a
    # 500 chars) de `POST /api/tenant/llm-config/validate`.
    last_validated_at = Column(DateTime(timezone=True), nullable=True)
    last_error = Column(Text, nullable=True)
    updated_by = Column(Text, ForeignKey("users.username", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    __table_args__ = (
        CheckConstraint(
            "provider IN ('claude', 'deepseek', 'openrouter')",
            name="ck_tenant_llm_configs_provider",
        ),
    )


class TenantBillingSettings(Base):
    """Configuración de cobro del tenant base que factura a sus derivados.

    Una fila por tenant base (PK = tenant_id). `receipt_seq` serializa la
    numeración de recibos por tenant; los pagos viven en `tenant_payments`.
    """

    __tablename__ = "tenant_billing_settings"

    tenant_id = Column(Text, ForeignKey("tenants.tenant_id", ondelete="CASCADE"), primary_key=True)
    grace_days = Column(Integer, nullable=False, default=7, server_default="7")
    soon_days = Column(Integer, nullable=False, default=7, server_default="7")
    auto_suspend = Column(Boolean, nullable=False, default=True, server_default="true")
    holder = Column(Text, nullable=True)
    cuit = Column(Text, nullable=True)
    alias = Column(Text, nullable=True)
    receipt_seq = Column(Integer, nullable=False, default=0, server_default="0")
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    __table_args__ = (
        CheckConstraint("grace_days >= 0 AND grace_days <= 90", name="ck_tenant_billing_grace_days"),
        CheckConstraint("soon_days >= 0 AND soon_days <= 90", name="ck_tenant_billing_soon_days"),
        CheckConstraint("receipt_seq >= 0", name="ck_tenant_billing_receipt_seq"),
    )


class TenantPayment(Base):
    """Pago de un tenant derivado al tenant base (Cobros y abonos, ADR-046).

    `tenant_id` es quien cobra (tenant base) y `payer_tenant_id` el cliente
    que paga. El número de recibo es secuencial por tenant base.
    """

    __tablename__ = "tenant_payments"

    payment_id = Column(Text, primary_key=True)
    tenant_id = Column(Text, ForeignKey("tenants.tenant_id", ondelete="CASCADE"), nullable=False)
    payer_tenant_id = Column(Text, ForeignKey("tenants.tenant_id", ondelete="CASCADE"), nullable=False)
    amount = Column(Numeric(12, 2), nullable=False)
    months = Column(Integer, nullable=False)
    paid_at = Column(Date, nullable=False)
    period_from = Column(Date, nullable=False)
    period_to = Column(Date, nullable=False)
    method = Column(Text, nullable=False)
    note = Column(Text, nullable=True)
    receipt_number = Column(Integer, nullable=False)
    created_by = Column(Text, ForeignKey("users.username", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    __table_args__ = (
        CheckConstraint("amount >= 0", name="ck_tenant_payments_amount"),
        CheckConstraint("months >= 1 AND months <= 24", name="ck_tenant_payments_months"),
        CheckConstraint("period_to > period_from", name="ck_tenant_payments_period"),
        Index("ix_tenant_payments_tenant_paid", "tenant_id", "paid_at"),
        Index("ix_tenant_payments_payer_period", "payer_tenant_id", "period_to"),
        Index("ux_tenant_payments_receipt", "tenant_id", "receipt_number", unique=True),
    )


class Module(Base):
    """Catálogo de módulos otorgables a un bot (ver bot_modules). Semilla vía
    migración — la modularización real del código sigue siendo trabajo
    futuro; hoy esto es sólo la capa de entitlement."""

    __tablename__ = "modules"

    module_key = Column(Text, primary_key=True)
    name = Column(Text, nullable=False)
    description = Column(Text, nullable=True)


class BotModule(Base):
    """Otorgamiento (super_admin) y habilitación (admin del tenant) de un
    módulo para un bot puntual. `enabled` sólo puede ser true si `granted` es
    true — reforzado también a nivel API."""

    __tablename__ = "bot_modules"

    bot_id = Column(Text, ForeignKey("bots.bot_id", ondelete="CASCADE"), primary_key=True)
    module_key = Column(Text, ForeignKey("modules.module_key"), primary_key=True)
    granted = Column(Boolean, nullable=False, default=False, server_default="false")
    enabled = Column(Boolean, nullable=False, default=False, server_default="false")
    granted_by = Column(Text, ForeignKey("users.username"), nullable=True)
    granted_at = Column(DateTime(timezone=True), nullable=True)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    __table_args__ = (
        CheckConstraint("NOT enabled OR granted", name="ck_bot_modules_enabled_requires_granted"),
        Index("ix_bot_modules_module_key", "module_key"),
    )


class TenantModule(Base):
    """Otorgamiento (super_admin) de un módulo a nivel tenant, espejo de
    `BotModule` para tenants sin agente (bot) que igual usan un módulo
    autónomo (p. ej. `appointments`).

    La **existencia de la fila = otorgado** — revocar es borrar la fila.
    `enabled` es lo que el tenant puede apagar sin perder el otorgamiento."""

    __tablename__ = "tenant_modules"

    tenant_id = Column(Text, ForeignKey("tenants.tenant_id", ondelete="CASCADE"), primary_key=True)
    module_key = Column(Text, ForeignKey("modules.module_key"), primary_key=True)
    enabled = Column(Boolean, nullable=False, default=True, server_default="true")
    granted_by = Column(Text, ForeignKey("users.username"), nullable=True)
    granted_at = Column(DateTime(timezone=True), nullable=True)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    __table_args__ = (
        Index("ix_tenant_modules_module_key", "module_key"),
    )


class PlanModule(Base):
    """Módulos que un plan incluye por defecto (ver ADR-008,
    docs/dev/DECISIONS.md). `BotModule.granted` sigue funcionando como
    override puntual por encima de esto — esta tabla no reemplaza el
    otorgamiento manual, sólo define el baseline por plan."""

    __tablename__ = "plan_modules"

    plan_id = Column(Text, ForeignKey("plans.plan_id", ondelete="CASCADE"), primary_key=True)
    module_key = Column(Text, ForeignKey("modules.module_key"), primary_key=True)

    __table_args__ = (
        Index("ix_plan_modules_module_key", "module_key"),
    )


class User(Base):
    __tablename__ = "users"

    username = Column(Text, primary_key=True)
    email = Column(Text, nullable=True)
    nombre = Column(Text, nullable=True)
    apellido = Column(Text, nullable=True)
    avatar_url = Column(Text, nullable=True)
    hashed_password = Column(Text, nullable=False)
    disabled = Column(Boolean, nullable=False, default=False)
    auth_provider = Column(Text, nullable=True)
    provider_user_id = Column(Text, nullable=True)
    google_id = Column(Text, nullable=True)
    nango_connection_id = Column(Text, nullable=True)
    gmail_sender_email = Column(Text, nullable=True)
    # tenant_id nullable: super_admin no pertenece a ningún tenant.
    tenant_id = Column(Text, ForeignKey("tenants.tenant_id"), nullable=True)
    role = Column(Text, nullable=False, default="admin", server_default="admin")
    # Plan al que el usuario quiere suscribirse al darse de alta
    # (autoregistro / gmail) y su estado de aprobación: cada usuario elige y
    # paga su propio plan (ver ADR-013). 'pending' al registrarse; el pase a
    # approved/active lo hace super_admin manualmente.
    requested_plan_id = Column(Text, ForeignKey("plans.plan_id"), nullable=True)
    subscription_status = Column(
        Text, nullable=False, default="active", server_default="active"
    )
    # Solo para role='operativo': el broker (firma legal) del que depende este
    # abogado — ve sus clientes/conversaciones además de los propios (ver
    # client_router.py). NULL = opera de forma independiente, sin firma.
    broker_username = Column(Text, ForeignKey("users.username", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    __table_args__ = (
        Index("ix_users_email", "email"),
        Index("ix_users_google_id", "google_id", unique=True, postgresql_where=text("google_id IS NOT NULL")),
        Index(
            "ix_users_auth_provider_user_id",
            "auth_provider",
            "provider_user_id",
        ),
        Index("ix_users_tenant_id", "tenant_id"),
        Index("ix_users_broker_username", "broker_username"),
        CheckConstraint(
            "role IN ('super_admin', 'admin', 'operativo', 'broker', 'partner')",
            name="ck_users_role",
        ),
        CheckConstraint(
            "(role = 'super_admin' AND tenant_id IS NULL) OR "
            "(role IN ('admin', 'operativo', 'broker', 'partner') AND tenant_id IS NOT NULL)",
            name="ck_users_role_tenant_consistency",
        ),
        CheckConstraint(
            "broker_username IS NULL OR role = 'operativo'",
            name="ck_users_broker_username_only_operativo",
        ),
        CheckConstraint(
            "subscription_status IN ('pending', 'approved', 'active')",
            name="ck_users_subscription_status",
        ),
    )


class Bot(Base):
    __tablename__ = "bots"

    bot_id = Column(Text, primary_key=True)
    # Quién de administración general configuró técnicamente este bot
    # (auditoría interna) — la autorización real es por tenant_id.
    owner_id = Column(Text, ForeignKey("users.username"), nullable=False)
    tenant_id = Column(Text, ForeignKey("tenants.tenant_id"), nullable=False)
    name = Column(Text, nullable=False)
    description = Column(Text, nullable=True)
    business_type = Column(Text, nullable=False)
    status = Column(Text, nullable=False, default="active")
    config = Column(JSONB, nullable=False, default=dict)
    metadata_ = Column("metadata", JSONB, nullable=True)
    # Lista simple de channel_ids (sin FK a channels: ese servicio aún no está
    # migrado y la tabla channels está vacía en Postgres — ver plan de Fase 2).
    channel_ids = Column(JSONB, nullable=False, default=list, server_default="[]")
    total_clients = Column(Integer, nullable=False, default=0)
    total_conversations = Column(Integer, nullable=False, default=0)
    total_messages = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    __table_args__ = (
        Index("ix_bots_owner_id", "owner_id"),
        Index("ix_bots_tenant_id", "tenant_id"),
        Index("ix_bots_status", "status"),
        Index("ix_bots_created_at", "created_at"),
    )


class Channel(Base):
    __tablename__ = "channels"

    channel_id = Column(Text, primary_key=True)
    bot_id = Column(Text, ForeignKey("bots.bot_id", ondelete="CASCADE"), nullable=False)
    tenant_id = Column(Text, ForeignKey("tenants.tenant_id"), nullable=False)
    # Abogado (operativo/broker) dueño de este canal/link — los clientes que
    # entran por acá heredan este owner (ver Client.owner_username). NULL =
    # canal general del tenant, sin abogado asignado.
    owner_username = Column(Text, ForeignKey("users.username", ondelete="SET NULL"), nullable=True)
    channel_type = Column(Text, nullable=False)
    name = Column(Text, nullable=False)
    status = Column(Text, nullable=False, default="pending")
    whatsapp_config = Column(JSONB, nullable=True)
    telegram_config = Column(JSONB, nullable=True)
    web_config = Column(JSONB, nullable=True)
    pwa_config = Column(JSONB, nullable=True)
    voice_config = Column(JSONB, nullable=True)
    webhook_url = Column(Text, nullable=True)
    total_messages_received = Column(Integer, nullable=False, default=0)
    total_messages_sent = Column(Integer, nullable=False, default=0)
    metadata_ = Column("metadata", JSONB, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
    last_activity_at = Column(DateTime(timezone=True), nullable=True)

    # Nota: no hay CHECK constraint que exija *_config según channel_type — la
    # lógica de negocio real (channel_router.py) no lo exige de forma
    # consistente (canales web/pwa no requieren config), y los datos reales lo
    # confirman.
    __table_args__ = (
        Index("ix_channels_bot_id", "bot_id"),
        Index("ix_channels_tenant_id", "tenant_id"),
        Index("ix_channels_owner_username", "owner_username"),
        Index("ix_channels_bot_id_channel_type", "bot_id", "channel_type"),
        Index("ix_channels_status", "status"),
        Index(
            "ix_channels_twilio_phone_number",
            text("(whatsapp_config -> 'twilio_config' ->> 'phone_number')"),
        ),
        # A lo sumo un canal web por (bot, owner) — ver
        # get_or_create_owner_web_channel en channel_service.py.
        Index(
            "uq_channels_bot_owner_web",
            "bot_id", "owner_username", "channel_type",
            unique=True,
            postgresql_where=text("owner_username IS NOT NULL AND channel_type = 'web'"),
        ),
    )


class Client(Base):
    __tablename__ = "clients"

    client_id = Column(Text, primary_key=True)
    bot_id = Column(Text, ForeignKey("bots.bot_id", ondelete="CASCADE"), nullable=False)
    tenant_id = Column(Text, ForeignKey("tenants.tenant_id"), nullable=False)
    # Abogado dueño de este cliente y canal/link por el que hizo el primer
    # contacto — copiados de Channel.owner_username al crear el cliente (ver
    # ClientService.get_or_create_client) y ya no cambian si el canal se
    # reasigna después. NULL en clientes de canales sin owner (o legacy).
    owner_username = Column(Text, ForeignKey("users.username", ondelete="SET NULL"), nullable=True)
    channel_id = Column(Text, ForeignKey("channels.channel_id", ondelete="SET NULL"), nullable=True)
    external_id = Column(Text, nullable=False)
    source = Column(Text, nullable=False)
    name = Column(Text, nullable=True)
    email = Column(Text, nullable=True)
    phone = Column(Text, nullable=True)
    dni = Column(Text, nullable=True)
    status = Column(Text, nullable=False, default="active")
    score = Column(Numeric, nullable=False, default=0)
    total_conversations = Column(Integer, nullable=False, default=0)
    total_messages = Column(Integer, nullable=False, default=0)
    total_tokens_used = Column(Integer, nullable=False, default=0)
    first_contact_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    last_contact_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    metadata_ = Column("metadata", JSONB, nullable=True)
    # Embudo de ventas (ex-Prospect, ver docs/dev/DECISIONS.md) — solo se
    # completan cuando el agente califica automáticamente el caso (tool
    # calling, ver prospect_auto_qualify_service.py) o alguien lo carga a
    # mano. El "estado" del embudo (Viable/Potencial/Exploración) no se
    # guarda: se deriva siempre de color_semaforo (ver
    # app/models/client.py::estado_from_color) para que nunca queden
    # desincronizados.
    color_semaforo = Column(Text, nullable=True)
    notas = Column(Text, nullable=True)
    destacado = Column(Boolean, nullable=False, default=False, server_default="false")

    __table_args__ = (
        Index("ix_clients_bot_id_external_id", "bot_id", "external_id", unique=True),
        Index("ix_clients_tenant_id", "tenant_id"),
        Index("ix_clients_owner_username", "owner_username"),
        Index("ix_clients_bot_id_status", "bot_id", "status"),
        Index("ix_clients_last_contact_at", "last_contact_at"),
        Index("ix_clients_score", "score"),
        CheckConstraint(
            "color_semaforo IS NULL OR color_semaforo IN ('verde', 'amarillo', 'rojo')",
            name="ck_clients_color_semaforo",
        ),
    )


class Conversation(Base):
    __tablename__ = "conversations"

    conversation_id = Column(Text, primary_key=True)
    bot_id = Column(Text, ForeignKey("bots.bot_id"), nullable=True)
    tenant_id = Column(Text, ForeignKey("tenants.tenant_id"), nullable=True)
    client_id = Column(Text, ForeignKey("clients.client_id"), nullable=True)
    user_id = Column(Text, nullable=False)
    channel = Column(Text, nullable=True)
    # Promovidos desde metadata.source / metadata.channel_id — se consultan con
    # filtros WHERE reales en conversation_service.py (get_conversation_stats,
    # get_all_conversations, get_latest_conversation_by_user).
    source = Column(Text, nullable=True)
    channel_id = Column(Text, ForeignKey("channels.channel_id"), nullable=True)
    total_tokens_used = Column(Integer, nullable=False, default=0)
    total_cost_usd = Column(Numeric, nullable=False, default=0)
    metadata_ = Column("metadata", JSONB, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    __table_args__ = (
        Index("ix_conversations_bot_id", "bot_id"),
        Index("ix_conversations_tenant_id", "tenant_id"),
        Index("ix_conversations_client_id", "client_id"),
        Index("ix_conversations_user_id", "user_id"),
        Index("ix_conversations_source", "source"),
        Index("ix_conversations_created_at", "created_at"),
    )


class Message(Base):
    """Tabla hija normalizada — reemplaza el array embebido conversations.messages."""

    __tablename__ = "messages"

    message_id = Column(BigInteger, primary_key=True, autoincrement=True)
    conversation_id = Column(
        Text, ForeignKey("conversations.conversation_id", ondelete="CASCADE"), nullable=False
    )
    role = Column(Text, nullable=False)
    content = Column(Text, nullable=False)
    timestamp = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    metadata_ = Column("metadata", JSONB, nullable=True)

    __table_args__ = (
        CheckConstraint("role IN ('user', 'assistant')", name="ck_messages_role"),
        Index("ix_messages_conversation_id_timestamp", "conversation_id", "timestamp"),
    )



class DeviceCredential(Base):
    """Credencial biométrica de un dispositivo (login con huella).

    El dispositivo genera un `secret` aleatorio de alta entropía; acá solo se
    guarda su hash SHA-256 (nunca el secreto en claro). El `secret` vive
    cifrado en el Keystore de Android y solo se expone al autenticar con la
    huella (plugin nativo BiometricAuth). Al hacer login biométrico, el
    cliente presenta el `secret` y el backend lo verifica contra este hash.
    `revoked` permite eliminar/revocar un dispositivo (ver GET/DELETE
    /api/auth/biometric/devices) sin borrar físicamente el registro.
    """

    __tablename__ = "device_credentials"

    device_id = Column(Text, primary_key=True)
    username = Column(Text, ForeignKey("users.username", ondelete="CASCADE"), nullable=False)
    secret_hash = Column(Text, nullable=False)
    device_name = Column(Text, nullable=True)
    platform = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    last_used_at = Column(DateTime(timezone=True), nullable=True)
    revoked = Column(Boolean, nullable=False, default=False, server_default="false")

    __table_args__ = (
        Index("ix_device_credentials_username", "username"),
    )


class PasskeyCredential(Base):
    """Credencial WebAuthn (passkey) de un usuario — login con Face ID, huella,
    Windows Hello o llave de seguridad (ver `PasskeyStorage` en devbout-oauth).

    Solo se guarda la clave PÚBLICA del autenticador y su contador de firmas:
    la privada nunca sale del dispositivo. `credential_id`/`public_key` son
    base64url (formato de WebAuthn) y `sign_count` se actualiza en cada login —
    devbout-oauth rechaza una aserción cuyo contador no avance (posible clon).
    """

    __tablename__ = "passkey_credentials"

    credential_id = Column(Text, primary_key=True)
    username = Column(Text, ForeignKey("users.username", ondelete="CASCADE"), nullable=False)
    public_key = Column(Text, nullable=False)
    sign_count = Column(Integer, nullable=False, default=0, server_default="0")
    transports = Column(JSONB, nullable=False, default=list, server_default="[]")
    name = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    __table_args__ = (
        Index("ix_passkey_credentials_username", "username"),
    )


class PushSubscription(Base):
    __tablename__ = "push_subscriptions"

    subscription_id = Column(Text, primary_key=True)
    bot_id = Column(Text, ForeignKey("bots.bot_id", ondelete="CASCADE"), nullable=False)
    tenant_id = Column(Text, ForeignKey("tenants.tenant_id"), nullable=False)
    channel_id = Column(Text, ForeignKey("channels.channel_id"), nullable=True)
    client_id = Column(Text, ForeignKey("clients.client_id"), nullable=True)
    # Staff member (apps nativas) — mutuamente excluyente con client_id
    user_id = Column(Text, ForeignKey("users.username", ondelete="CASCADE"), nullable=True)
    # Transporte de push: vapid (web/PWA), fcm (Android nativo), apns (iOS nativo)
    platform = Column(Text, nullable=False, default="vapid", server_default="vapid")
    # VAPID-specific (nullable para FCM/APNs)
    endpoint = Column(Text, nullable=True)
    p256dh = Column(Text, nullable=True)
    auth = Column(Text, nullable=True)
    # FCM/APNs-specific (nullable para VAPID)
    device_token = Column(Text, nullable=True)
    user_agent = Column(Text, nullable=True)
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    last_used_at = Column(DateTime(timezone=True), nullable=True)
    expiration_time = Column(BigInteger, nullable=True)

    __table_args__ = (
        Index("ix_push_subscriptions_bot_id", "bot_id"),
        Index("ix_push_subscriptions_tenant_id", "tenant_id"),
        Index("ix_push_subscriptions_bot_id_channel_id", "bot_id", "channel_id"),
        Index("ix_push_subscriptions_bot_id_is_active", "bot_id", "is_active"),
        Index(
            "ix_push_subscriptions_client_id",
            "client_id",
            postgresql_where=text("client_id IS NOT NULL"),
        ),
        Index(
            "ix_push_subscriptions_user_id",
            "user_id",
            postgresql_where=text("user_id IS NOT NULL"),
        ),
        Index(
            "ix_push_subscriptions_device_token",
            "device_token",
            unique=True,
            postgresql_where=text("device_token IS NOT NULL"),
        ),
        Index(
            "ix_push_subscriptions_endpoint_unique",
            "endpoint",
            unique=True,
            postgresql_where=text("endpoint IS NOT NULL"),
        ),
    )


class Reclamo(Base):
    """Reclamo de un vecino, georreferenciado (mapa de `/reclamos/` de la
    landing de pachoteayuda).

    Lo carga un usuario con sesión del tenant: la landing es estática y manda
    el mismo JWT que el SPA (sites/pachoteayuda-landing/reclamos/index.html).
    El listado en cambio es **público** —es el mapa de reclamos de los vecinos,
    sin sesión— así que `created_by` queda para auditoría y no se expone.
    """

    __tablename__ = "reclamos"

    reclamo_id = Column(BigInteger, primary_key=True, autoincrement=True)
    tenant_id = Column(Text, ForeignKey("tenants.tenant_id", ondelete="CASCADE"), nullable=False)
    # Tipos que declara la landing (TIPOS en reclamos/index.html).
    tipo = Column(Text, nullable=False)
    descripcion = Column(Text, nullable=False)
    # Referencia en palabras del lugar ("frente a la plaza", "Zona norte"); el
    # punto exacto es lat/lon.
    lugar = Column(Text, nullable=True)
    lat = Column(Double, nullable=False)
    lon = Column(Double, nullable=False)
    estado = Column(Text, nullable=False, default="pendiente", server_default="pendiente")
    created_by = Column(Text, ForeignKey("users.username", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    __table_args__ = (
        Index("ix_reclamos_tenant_id", "tenant_id"),
        Index("ix_reclamos_tenant_id_created_at", "tenant_id", "created_at"),
        CheckConstraint("tipo IN ('basura', 'agua')", name="ck_reclamos_tipo"),
        CheckConstraint(
            "estado IN ('pendiente', 'en curso', 'resuelto')", name="ck_reclamos_estado"
        ),
        CheckConstraint(
            "lat BETWEEN -90 AND 90 AND lon BETWEEN -180 AND 180", name="ck_reclamos_coords"
        ),
    )
