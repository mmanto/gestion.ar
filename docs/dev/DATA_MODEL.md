# DATA_MODEL.md — Modelo de Datos

El proyecto usa PostgreSQL como base de datos principal (relacional), vía SQLAlchemy
async + Alembic (ver ADR-006 en `DECISIONS.md`). Los modelos ORM viven en
`backend/app/db/models.py`; los schemas Pydantic de `backend/app/models/` siguen
siendo la fuente de verdad para la validación/serialización de las APIs.

---

## Convenciones

- **IDs:** prefijados por tipo (`bot_`, `client_`, `channel_`, `sub_`) + hex corto, como `TEXT PRIMARY KEY` (no son `SERIAL`/`UUID` nativos — se generan en código Python, igual que antes). La excepción es `messages.message_id`, `BIGSERIAL` autoincremental (tabla nueva, sin IDs previos que preservar).
- **Timestamps:** `TIMESTAMPTZ` nativos (`created_at`, `updated_at`, con `server_default=now()` y `onupdate=now()` donde corresponde) — ya no son strings ISO como en Mongo; las APIs siguen serializando a ISO 8601 en la capa de servicio.
- **Driver:** `asyncpg` en runtime (SQLAlchemy async engine, `backend/app/db/database.py`), `psycopg2` sólo para que Alembic corra las migraciones.
- **Migraciones:** Alembic versionado (`backend/alembic/versions/`) — ya no hay `ensure_indexes()` al boot, los índices se crean vía migración.
- **Tablas:** snake_case plural (`bots`, `clients`, `channels`, `conversations`, `messages`, `users`, `push_subscriptions`), con Foreign Keys nativas entre ellas (a diferencia de Mongo, donde la consistencia referencial vivía sólo en la capa de servicio).
- **JSONB:** los campos de configuración que siguen siendo esquemas semi-estructurados y en evolución activa (`bots.config`, `channels.*_config`, `metadata` en varias tablas) se mantienen como `JSONB`, no se normalizan a columnas — ver ADR-006 para el razonamiento.

---

## Entidades

### `users`

Usuarios del dashboard (propietarios de bots).

| Campo | Tipo | Descripción |
|---|---|---|
| `username` | `TEXT PK` | Identificador único |
| `email` | `TEXT` (opt) | Email del usuario |
| `hashed_password` | `TEXT` | Hash bcrypt del password |
| `disabled` | `BOOLEAN` | Cuenta deshabilitada |
| `auth_provider` / `provider_user_id` | `TEXT` (opt) | Identidad de login social (Nango) |
| `google_id` | `TEXT` (opt) | Legacy, login Google directo |
| `nango_connection_id` / `gmail_sender_email` | `TEXT` (opt) | Conexión de email vía Nango (envío, no login) |
| `tenant_id` | `TEXT` (opt) → FK `tenants.tenant_id` | Tenant del usuario. `NULL` sólo para `super_admin`; un `partner` lo tiene siempre (es su **tenant base**) |
| `role` | `TEXT NOT NULL` | `super_admin` / `admin` / `operativo` / `broker` / **`partner`** (responsable de tenants derivados, ADR-041) |
| `requested_plan_id` | `TEXT` (opt) → FK `plans.plan_id` | Plan que el usuario eligió al darse de alta (autoregistro/gmail); su plan de suscripción |
| `subscription_status` | `TEXT NOT NULL` | `pending` / `approved` / `active` — estado del plan del usuario; `pending` al registrarse, el pase es manual (ADR-013) |
| `created_at` | `TIMESTAMPTZ` | Fecha de creación |

Índices: `google_id` único parcial (`WHERE google_id IS NOT NULL`), `email`, `(auth_provider, provider_user_id)`, `tenant_id`.

CHECKs de rol: `ck_users_role` (enum de roles) y `ck_users_role_tenant_consistency`
(`super_admin` sin tenant; cualquier otro rol con tenant).

Cada usuario suscribe su propio plan. `PATCH /api/admin/users/{username}/plan-request`
(super_admin) aprueba la solicitud pendiente → `approved`/`active` (ver ADR-013).

---

### `bots`

Un bot es la entidad central: agrupa la configuración del LLM, sus canales y sus clientes.

| Campo | Tipo | Descripción |
|---|---|---|
| `bot_id` | `TEXT PK` | ID único (`bot_xxxx`) |
| `owner_id` | `TEXT` → FK `users.username` | Propietario |
| `name` / `description` / `business_type` | `TEXT` | |
| `status` | `TEXT` | `active` / `inactive` / `maintenance` |
| `config` | `JSONB` | Configuración del LLM y RAG (ver `BotConfig` abajo) |
| `channel_ids` | `JSONB` (lista de strings) | IDs de canales asociados — no es FK ni se deriva de `channels` (evita acoplamiento circular con ese servicio) |
| `metadata` | `JSONB` (opt) | Libre |
| `total_clients` / `total_conversations` / `total_messages` | `INT` | Contadores (hoy sin lógica productiva que los incremente — ver nota en `bot_service.py`) |
| `created_at` / `updated_at` | `TIMESTAMPTZ` | |

Índices: `owner_id`, `status`, `created_at`.

**Nota:** el campo legacy `channels` (config de canales embebida, deprecated) existía en Mongo pero estaba vacío en el 100% de los bots reales — no se migró, no tiene columna.

#### BotConfig (dentro de `config`, JSONB)

| Campo | Tipo | Default | Descripción |
|---|---|---|---|
| `system_prompt` | string | "Eres un asistente..." | Prompt del sistema para el LLM |
| `ius_config` | dict (opt) | null | JSON del agente IUS. Si presente, reemplaza system_prompt |
| `welcome_message` | string | "¡Hola!..." | Mensaje de bienvenida a nuevos clientes |
| `fallback_message` | string | "Lo siento..." | Respuesta cuando no se puede procesar |
| `max_tokens` | int | 1024 | Máximo de tokens de respuesta |
| `temperature` | float | 0.7 | Temperatura del LLM (0.0 - 1.0) |
| `use_rag` | bool | true | Activar/desactivar RAG |
| `rag_results_count` | int | 3 | Número de chunks RAG a recuperar |
| `rate_limit_messages` | int | 10 | Mensajes por ventana |
| `rate_limit_window` | int | 60 | Ventana en segundos |
| `flow` | FlowConfig (opt) | null | Flujo conversacional progresivo (LeadTrackers) |
| `blank_chat_on_load` | bool | false | Si `true`, cada carga de página del chat del cliente usa una identidad de sesión NUEVA (no reutiliza el `device_id` persistido): la conversación arranca en blanco y el flujo vuelve a pedir los datos del paciente/ciudadano. Pensado para bots de alta de pacientes/ciudadanos (ERMA, pachoteayuda). |

#### FlowConfig / FlowStep

Igual que antes (sin cambios de esquema) — permite al bot guiar al usuario por preguntas secuenciales. `FlowConfig`: `enabled`, `steps: [FlowStep]`, `completion_message`, `skip_if_known`. `FlowStep`: `field`, `question`, `field_type`, `choices`, `required`, `score_weight`.

---

### `channels`

Un canal es la configuración de una plataforma de mensajería asociada a un bot.

| Campo | Tipo | Descripción |
|---|---|---|
| `channel_id` | `TEXT PK` | ID único (`channel_xxxx`) |
| `bot_id` | `TEXT` → FK `bots.bot_id` `ON DELETE CASCADE` | |
| `channel_type` | `TEXT` | `whatsapp` / `telegram` / `web` / `pwa` / `voice` |
| `name` / `status` / `webhook_url` | `TEXT` | |
| `whatsapp_config` / `telegram_config` / `web_config` / `pwa_config` / `voice_config` | `JSONB` (opt, una columna por tipo) | Sólo la correspondiente al `channel_type` suele estar poblada, pero **no hay CHECK constraint** que lo exija — ver nota abajo |
| `total_messages_received` / `total_messages_sent` | `INT` | |
| `metadata` | `JSONB` (opt) | |
| `created_at` / `updated_at` / `last_activity_at` | `TIMESTAMPTZ` | |

Índices: `bot_id`, `(bot_id, channel_type)`, `status`, índice de expresión sobre `(whatsapp_config->'twilio_config'->>'phone_number')` (usado por `get_channel_by_twilio_phone`).

**Nota histórica:** el esquema inicial (Fase 1 de la migración) tenía 4 `CHECK constraints` que exigían `*_config IS NOT NULL` según `channel_type`. Se eliminaron: la lógica real (`channel_router.py`) sólo valida `whatsapp_config`/`telegram_config` al crear, nunca `web_config`/`pwa_config` — y los canales reales de esos dos tipos existen sin config poblada.

#### VoiceConfig (canal de voz, ADR-034)

`{"listen_model": "nova-3", "language": "es", "voice_model": "aura-2-celeste-es"}`.
Migración `20261028_1200_add_channel_voice_config.py`. El prompt, las tools y la
API key de Deepgram no viven acá: se arman por request en
`app/services/voice_session_service.py`.

#### WhatsAppConfig (proveedores)

Soporta dos proveedores: `meta` (Meta Cloud API directo) y `twilio`. Para `provider=meta`: requiere `meta_config.phone_number_id/access_token/verify_token`. Para `provider=twilio`: requiere `twilio_config.account_sid/auth_token/phone_number`.

---

### `clients`

Personas que interactúan con un bot a través de algún canal.

| Campo | Tipo | Descripción |
|---|---|---|
| `client_id` | `TEXT PK` | ID único (`client_xxxx`) |
| `bot_id` | `TEXT` → FK `bots.bot_id` `ON DELETE CASCADE` | |
| `external_id` | `TEXT` | ID externo: número de teléfono, chat_id, session_id |
| `source` | `TEXT` | `whatsapp` / `telegram` / `web` / `voice` / `manual` |
| `name` / `email` / `phone` | `TEXT` (opt) | |
| `status` | `TEXT` | `active` / `blocked` / `archived` |
| `score` | `NUMERIC` | Lead score (0-100), calculado por `calculate_score()` en `client_service.py` |
| `total_conversations` / `total_messages` / `total_tokens_used` | `INT` | |
| `first_contact_at` / `last_contact_at` | `TIMESTAMPTZ` | |
| `metadata` | `JSONB` (opt) | Respuestas capturadas por el flujo conversacional |

Índices: `(bot_id, external_id)` único, `(bot_id, status)`, `last_contact_at`, `score`.

---

### `conversations`

Cada conversación agrupa los mensajes de un cliente con un bot en una sesión.

| Campo | Tipo | Descripción |
|---|---|---|
| `conversation_id` | `TEXT PK` | |
| `bot_id` | `TEXT` (opt) → FK `bots.bot_id` | Nullable: conversaciones legacy pre-multi-tenant podían no tener bot |
| `tenant_id` | `TEXT` (opt) → FK `tenants.tenant_id` | Se deriva del bot al crear (`create_conversation`); las conversaciones legacy pueden tener `NULL` |
| `client_id` | `TEXT` (opt) → FK `clients.client_id` | |
| `user_id` | `TEXT` | Identificador del usuario final (teléfono, session_id, etc.) |
| `channel` | `TEXT` (opt) | `whatsapp` / `telegram` / `web` / `pwa` / `voice` |
| `source` | `TEXT` (opt) | Promovido desde `metadata.source` — columna propia porque se filtra con `WHERE` real en stats/búsqueda |
| `channel_id` | `TEXT` (opt) → FK `channels.channel_id` | Promovido desde `metadata.channel_id`, mismo motivo |
| `total_tokens_used` | `INT` | |
| `total_cost_usd` | `NUMERIC` | |
| `metadata` | `JSONB` (opt) | Dict completo tal cual se recibió (incluye `source`/`channel_id`/`session_id`, aunque los dos primeros también vivan en columnas propias) |
| `created_at` / `updated_at` | `TIMESTAMPTZ` | |

Índices: `bot_id`, `client_id`, `user_id`, `source`, `created_at`.

### `messages`

Tabla hija de `conversations` — reemplaza el array embebido `conversations.messages` que usaba Mongo (creado vía `$push`, sin límite ni índice propio).

| Campo | Tipo | Descripción |
|---|---|---|
| `message_id` | `BIGSERIAL PK` | No existía en Mongo (vivía embebido); autoincremental |
| `conversation_id` | `TEXT NOT NULL` → FK `conversations.conversation_id` `ON DELETE CASCADE` | |
| `role` | `TEXT` | `user` / `assistant` (`CHECK` constraint) |
| `content` | `TEXT` | |
| `timestamp` | `TIMESTAMPTZ` | |
| `metadata` | `JSONB` (opt) | Heterogéneo: a veces trae `tokens_used`/`estimated_cost_usd`/`model`/`rag_used`, a veces está vacío (flows, booking, subida de documentos) |

Índice: `(conversation_id, timestamp)` — permite reconstruir el orden de la conversación eficientemente (`ConversationService._messages_for`).

`ConversationService.get_conversation`/`get_all_conversations`/`get_user_conversations`/`get_latest_conversation_by_user` reconstruyen el array `messages` completo por conversación (join/subconsulta ordenada por `timestamp`) porque el contrato de API/frontend actual espera los mensajes embebidos en una sola respuesta — no hay paginación de mensajes hoy.

---


### `push_subscriptions`

Suscripciones push de clientes (PWA) y staff (app nativa). La misma tabla
soporta tres transportes: VAPID (web/PWA), FCM (Android), APNs (iOS).

| Campo | Tipo | Descripción |
|---|---|---|
| `subscription_id` | `TEXT PK` | |
| `bot_id` | `TEXT` → FK `bots.bot_id` `ON DELETE CASCADE` | |
| `channel_id` | `TEXT` (opt) → FK `channels.channel_id` | |
| `client_id` | `TEXT` (opt) → FK `clients.client_id` | Se completa cuando se vincula la suscripción a un cliente identificado |
| `user_id` | `TEXT` (opt) → FK `users.username` | **Nuevo.** Staff member dueño de esta suscripción (apps nativas staff). Mutuamente excluyente con `client_id`. |
| `platform` | `TEXT` | **Nuevo.** `vapid` (default, PWA web), `fcm` (Android nativo), `apns` (iOS nativo) |
| `endpoint` | `TEXT` (opt) | Endpoint push del navegador (solo VAPID). Unique donde no es null. |
| `p256dh` / `auth` | `TEXT` (opt) | Claves criptográficas (solo VAPID) |
| `device_token` | `TEXT` (opt) | **Nuevo.** Token de dispositivo para FCM o APNs. Unique parcial. |
| `user_agent` | `TEXT` (opt) | |
| `is_active` | `BOOLEAN` | |
| `created_at` / `last_used_at` | `TIMESTAMPTZ` (opt en `last_used_at`) | |
| `expiration_time` | `BIGINT` (opt) | Timestamp epoch ms de expiración, si aplica |

Índices: `bot_id`, `(bot_id, channel_id)`, `(bot_id, is_active)`, `client_id` parcial (`WHERE client_id IS NOT NULL`),
`user_id` parcial (`WHERE user_id IS NOT NULL`), `device_token` único parcial (`WHERE device_token IS NOT NULL`),
`endpoint` único parcial (`WHERE endpoint IS NOT NULL`).

**Routing de push:** `push_service.py` selecciona el transporte por `platform`:
- `vapid` → `pywebpush` con claves VAPID existentes
- `fcm` → Firebase Admin SDK (HTTP v1)
- `apns` → HTTP/2 a `api.push.apple.com` con JWT `apns-key`

**Registro desde la app nativa:** `POST /api/push/subscribe` acepta `platform: "fcm"|"apns"` +
`device_token` (en vez de `endpoint`+`keys`), más `user_id` para staff o `client_id` para clientes.
Si `user_id` viene poblado, `client_id` debe ser null y viceversa.

### `device_credentials`

Credencial biométrica de dispositivos para el **login con huella** de la app
nativa (ADR-014). El dispositivo genera un `secret` aleatorio de alta entropía
que vive cifrado en el Keystore de Android (solo desbloqueable con la huella);
el backend **solo guarda su hash SHA-256** — nunca el secreto en claro.

| Campo | Tipo | Descripción |
|---|---|---|
| `device_id` | `TEXT PK` | UUID persistente del dispositivo (generado en el cliente) |
| `username` | `TEXT NOT NULL` → FK `users.username` `ON DELETE CASCADE` | Usuario dueño del dispositivo |
| `secret_hash` | `TEXT NOT NULL` | `sha256 hex` del secreto del dispositivo (64 chars) |
| `device_name` | `TEXT` (opt) | Nombre descriptivo (ej. "Motorola G73 de Juan") |
| `platform` | `TEXT` (opt) | `android` / `ios` / `web` |
| `created_at` | `TIMESTAMPTZ NOT NULL` | Fecha de alta |
| `last_used_at` | `TIMESTAMPTZ` (opt) | Último login biométrico |
| `revoked` | `BOOLEAN NOT NULL DEFAULT false` | Revocado (no se borra la fila) |

Índices: `username`.

**Registro/uso:** `POST /api/auth/biometric/enroll` (requiere JWT) crea/actualiza el hash con el
`device_id` del cliente. `POST /api/auth/biometric/login` (sin JWT) verifica el `secret`
presentado contra el hash y, si coincide y no está revocado, emite un JWT nuevo.
`GET /api/auth/biometric/devices` lista y `DELETE /api/auth/biometric/devices/{device_id}` revoca.

Migración: `20260807_0000_add_device_credentials.py`.

### `reclamos`

Reclamos de vecinos georreferenciados — el mapa de `/reclamos/` de la landing de
pachoteayuda (ADR-033). El reclamo es del **tenant**, no del usuario: lo carga un
usuario con sesión (`created_by`, para auditoría) y el listado público no expone
quién lo cargó. El estado lo mueve el municipio (hoy no hay pantalla: todo nace
`pendiente`).

| Campo | Tipo | Descripción |
|---|---|---|
| `reclamo_id` | `BIGSERIAL PK` | Número del reclamo (el que se muestra en el mapa: `#12`) |
| `tenant_id` | `TEXT NOT NULL` → FK `tenants.tenant_id` `ON DELETE CASCADE` | Tenant dueño del mapa |
| `tipo` | `TEXT NOT NULL` | `basura` / `agua` (`CHECK`): los tipos que declara la landing |
| `descripcion` | `TEXT NOT NULL` | Qué pasa (1–600 caracteres, recortada) |
| `lugar` | `TEXT` (opt) | Referencia en palabras ("frente a la plaza") |
| `lat` / `lon` | `DOUBLE PRECISION NOT NULL` | Punto marcado en el mapa (`CHECK` de rango) |
| `estado` | `TEXT NOT NULL DEFAULT 'pendiente'` | `pendiente` / `en curso` / `resuelto` (`CHECK`) |
| `created_by` | `TEXT` → FK `users.username` `ON DELETE SET NULL` | Quién lo cargó (auditoría; no se expone) |
| `created_at` | `TIMESTAMPTZ NOT NULL` | Fecha del reclamo: la `fecha` que devuelve la API es esta, en hora de Argentina |

Índices: `tenant_id`, `(tenant_id, created_at)`.

Migración: `20261014_1200_add_reclamos.py`.

### `tenants`

Contenedor multi-tenant (una cuenta de cliente / organización de nuestro
negocio). El tenant tiene un **plan de suscripción** (`plan_id`) que gestiona
administración general. Las suscripciones de los clientes que se dan de alta
por autoregistro/gmail viven por **usuario** en `users` (ver `users` y ADR-013),
no en el tenant.

| Campo | Tipo | Descripción |
|---|---|---|
| `tenant_id` | `TEXT PK` | |
| `name` | `TEXT NOT NULL` | Nombre del tenant |
| `domain` | `TEXT (opt)` | Dominio propio, único cuando no es null |
| `slug` | `TEXT` UNIQUE (opt) | **Nombre interno** del tenant: primer segmento de la URL interna `https://intellify.pro/<slug>/…`. Se genera del `name` al dar de alta (con sufijo `-2`, `-3`… si está tomado) y se puede editar; la migración `20261112_1200_add_tenant_slug.py` lo backfillea para las filas existentes. Único por índice parcial (`ix_tenants_slug`), así los `NULL` —tenants creados por los scripts históricos de alta— no compiten. Formato y reservados: `backend/app/tenant_slug.py` |
| `status` | `TEXT NOT NULL` | `active` / `suspended` / `trial` |
| `branding` | `JSONB` | Marca (logo, color, tagline, `template_id` del tema del panel). El alta de un derivado hereda la marca del base salvo `template_id` (ADR-046) |
| `settings` | `JSONB` | Flags de runtime por tenant (p. ej. `{"stats_two_cols_mobile": true}`). Antes se inyectaban por contenedor (`STATS_TWO_COLS_MOBILE`); ahora viajan en el response de `/api/public/tenants/current` |
| `api_key_hash` | `TEXT` UNIQUE (opt) | **SHA-256** de la API key del tenant (`tk_live_…`); la key en claro se muestra una sola vez al emitirla. Resuelve el tenant en `/api/public/voice/*` (ADR-035). Múltiples `NULL` permitidos |
| `plan_id` | `TEXT` → FK `plans.plan_id` | Plan de suscripción al que está dado de alta el tenant |
| `parent_tenant_id` | `TEXT` (opt) → FK `tenants.tenant_id` | Tenant base del que se derivó (ADR-041). `NULL` = tenant raíz; sólo hay un nivel de anidamiento. Un tenant con derivados no se puede borrar |
| `created_at` / `updated_at` | `TIMESTAMPTZ` | |

Migraciones: `20261008_0000_add_tenant_settings.py`,
`20261028_1300_add_tenant_api_key_hash.py`,
`20261103_1200_add_tenant_llm_config.py`,
`20261111_1200_add_partner_role_and_tenant_parent.py` (rol `partner` +
`parent_tenant_id`) y `20261112_1200_add_tenant_slug.py` (`slug` + backfill
desde `name`).

El alta de un tenant derivado (`POST /api/partner/tenants`) **clona** agentes
(`bots` con la misma `config`, sin `channel_ids` ni contadores), `bot_modules` y
`tenant_modules` del base. Con `admin_user` en el body crea además la fila de
`users` (rol `admin`, `tenant_id` del derivado) en la misma transacción. No
copia `tenant_llm_configs`, ni `branding.template_id`, ni canales, clientes,
conversaciones, push subscriptions ni `api_key_hash`: el tenant nuevo carga su
proveedor de IA en Ajustes › Proveedor de IA.

### `tenant_billing_settings` (cobros del tenant base, ADR-047)

Una fila por tenant base que factura a sus derivados (PK = `tenant_id`). Si no
existe, la API devuelve defaults y la crea al guardar o al registrar el primer
pago.

| Campo | Tipo | Descripción |
|---|---|---|
| `tenant_id` | `TEXT PK` → FK `tenants.tenant_id` `ON DELETE CASCADE` | |
| `grace_days` | `INTEGER NOT NULL` | Días de gracia desde el vencimiento (0–90, default 7) |
| `soon_days` | `INTEGER NOT NULL` | Días antes del vencimiento para marcar «vence pronto» (0–90, default 7) |
| `auto_suspend` | `BOOLEAN NOT NULL` | Bandera de cálculo de estado (default true); en esta etapa no cambia `tenants.status` |
| `holder` / `cuit` / `alias` | `TEXT (opt)` | Datos del emisor para recordatorios y recibo |
| `receipt_seq` | `INTEGER NOT NULL` | Último número de recibo emitido; se incrementa con lock por tenant |

Migración: `20261206_1200_add_tenant_billing.py`.

### `tenant_payments` (pagos de clientes derivados, ADR-047)

| Campo | Tipo | Descripción |
|---|---|---|
| `payment_id` | `TEXT PK` | |
| `tenant_id` | `TEXT NOT NULL` → FK `tenants.tenant_id` `ON DELETE CASCADE` | Tenant base que cobra |
| `payer_tenant_id` | `TEXT NOT NULL` → FK `tenants.tenant_id` `ON DELETE CASCADE` | Cliente derivado que paga |
| `amount` | `NUMERIC(12,2) NOT NULL` | Importe cobrado (CHECK >= 0) |
| `months` | `INTEGER NOT NULL` | Meses cubiertos (1–24) |
| `paid_at` | `DATE NOT NULL` | Fecha del pago |
| `period_from` / `period_to` | `DATE NOT NULL` | Período cubierto (`period_to > period_from`) |
| `method` | `TEXT NOT NULL` | Transferencia, efectivo, etc. |
| `note` | `TEXT` | |
| `receipt_number` | `INTEGER NOT NULL` | Secuencial por `tenant_id` (índice único) |
| `created_by` | `TEXT (opt)` → FK `users.username` `ON DELETE SET NULL` | |
| `created_at` | `TIMESTAMPTZ` | |

Índices: `(tenant_id, paid_at)`, `(payer_tenant_id, period_to)` y único
`(tenant_id, receipt_number)`. La deuda se deriva del mayor `period_to` por
`payer_tenant_id`; no hay tabla de facturas ni de vencimientos. Los
comprobantes quedan para la etapa 2.

### `tenant_llm_configs` (proveedor de IA del tenant, ADR-038)

Una fila por tenant (PK = `tenant_id`). El proveedor, el modelo y la API key los
carga un admin del tenant desde Ajustes › Proveedor de IA. **Sin fila el agente
del tenant no responde**: no hay fallback a las keys globales de `.env`.

| Campo | Tipo | Descripción |
|---|---|---|
| `tenant_id` | `TEXT PK` → FK `tenants.tenant_id` `ON DELETE CASCADE` | |
| `provider` | `TEXT NOT NULL` | `claude` / `deepseek` / `openrouter` (CHECK `ck_tenant_llm_configs_provider`) |
| `model` | `TEXT NOT NULL` | Slug del modelo elegido (ej. `deepseek/deepseek-chat`) |
| `api_key_encrypted` | `TEXT NOT NULL` | Token Fernet de la key. La clave sale de `ENCRYPTION_KEY` (Fernet directa o derivada con SHA-256) |
| `api_key_hint` | `TEXT NOT NULL` | Últimos 4 caracteres, para mostrar que hay una key guardada |
| `last_validated_at` | `TIMESTAMPTZ` (opt) | Última validación exitosa contra el proveedor |
| `last_error` | `TEXT` (opt) | Último error de `POST /api/tenant/llm-config/validate` (truncado a 500 chars) |
| `updated_by` | `TEXT` → FK `users.username` `ON DELETE SET NULL` | Admin que guardó la config |
| `created_at` / `updated_at` | `TIMESTAMPTZ` | |

Migración: `20261103_1200_add_tenant_llm_config.py` (sin backfill: cada tenant
carga su config después del deploy).

### Módulos (entitlement): `modules`, `bot_modules`, `plan_modules`, `tenant_modules`

Catálogo de módulos conectables y su otorgamiento (ver ADR-008 / ADR-028 / ADR-029).
En `bot_modules` y `tenant_modules` la **existencia de la fila = otorgado** (revocar la
borra); `enabled` es lo que el tenant puede apagar.

| Tabla | Clave | Campos | Para qué |
|---|---|---|---|
| `modules` | `module_key TEXT PK` | `name`, `description` | Catálogo (semilla por migración: `rag`, `lead_funnel`, `appointments`) |
| `bot_modules` | `(bot_id, module_key)` | `granted`, `enabled`, `granted_by`, `granted_at`, `updated_at` + CHECK `NOT enabled OR granted` | Otorgamiento/habilitación **por bot** (dentro del agente) |
| `plan_modules` | `(plan_id, module_key)` | — | Baseline que un plan incluye |
| `tenant_modules` | `(tenant_id, module_key)` | `enabled` (default `true`), `granted_by`, `granted_at`, `updated_at` | Otorgamiento **por tenant**, sin depender de que haya agente (permite tenants con módulos autónomos) |

`is_available(bot_id, module_key)` = otorgado al bot **o** habilitado para su tenant **o**
incluido en el plan del tenant. Migración de `tenant_modules`:
`20261009_1200_add_tenant_modules.py`.

---

## ChromaDB (Knowledge Base)

ChromaDB almacena los embeddings de los documentos para RAG — no forma parte del esquema PostgreSQL descrito arriba, es un motor de vectores independiente. Es una única colección compartida por todos los bots, aislada por `bot_id` en la metadata de cada chunk (ver ADR-005 en `DECISIONS.md`).

**Collection:** `knowledge_base`

| Campo | Tipo | Descripción |
|---|---|---|
| `id` | string | `{doc_id}_{chunk_index}` |
| `document` | string | Texto del chunk |
| `embedding` | vector float | Embedding generado (384 dimensiones) |
| `metadata.bot_id` | string | Bot al que pertenece el documento. Obligatorio en toda ingesta y usado como filtro `where` en toda búsqueda/listado/borrado. |
| `metadata.title` | string | Título del documento |
| `metadata.category` | string | Categoría |
| `metadata.doc_id` | string | ID del documento padre |
| `metadata.chunk_index` | int | Índice del chunk |
| `metadata.total_chunks` | int | Total de chunks del doc |

`RAGService.list_documents`, `delete_document`, `search` y `get_context`
(`backend/app/rag_service.py`) requieren `bot_id` y lo combinan con el resto
del filtro vía `where={"$and": [...]}`. No hay forma de consultar/borrar
documentos de otro bot sin conocer su `bot_id` exacto.

**Modelo de embeddings:** `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` (384 dimensiones, multiidioma)

---

## Redis (rate limiting e idempotencia)

| Key pattern | TTL | Uso |
|---|---|---|
| `msg:{message_id}` | 86400s | Idempotencia de webhooks |
| `rate:{phone_or_chat_id}` | ventana configurable | Conteo de mensajes para rate limiting |
