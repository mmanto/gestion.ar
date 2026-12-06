# API.md — Contratos de API

Documentación de los endpoints del backend (FastAPI).
La documentación interactiva está disponible en `/docs` (Swagger) cuando el servidor está corriendo.

---

## Convenciones

- **Base URL:** `/api`
- **Autenticación:** Bearer token JWT en header `Authorization: Bearer <token>`
- **Formato:** JSON en request y response
- **Paginación:** `?page=1&limit=20` (response incluye `total`, `page`, `pages`)

---

## Autenticación

### POST `/api/auth/login`

Obtener token JWT. Usa `application/x-www-form-urlencoded`.

**Request (form):**
```
username=admin&password=tu_password
```

**Response 200:**
```json
{
  "access_token": "eyJ...",
  "token_type": "bearer",
  "user": { "username": "admin", "email": "admin@example.com" }
}
```

---

### POST `/api/auth/register`

Autoregistro público de un usuario **admin** para un tenant existente
(flujo "Crea tu cuenta" del frontend-tenant). Crea el usuario y devuelve un
token JWT (login inmediato) junto con la URL de pago de Mercado Pago del
plan elegido. No provee tenants: el tenant debe existir y estar activo. Es
el reintento de la funcionalidad que antes estuvo deprecada (410).

Usa `application/json`.

**Request (JSON):**
```json
{
  "tenant_id": "tenant_6a10b2076443",
  "nombre": "Ana García",
  "email": "ana@despacho.com",
  "password": "mi_password_seguro",
  "plan": "mensual"
}
```
- `plan`: `"mensual"` | `"anual"` (default `"mensual"`).
- `password`: mínimo 8 caracteres. `email` se usa como `username` único.

**Response 200:**
```json
{
  "access_token": "eyJ...",
  "token_type": "bearer",
  "user": { "username": "ana@despacho.com", "email": "ana@despacho.com", "nombre": "Ana García", "tenant_id": "tenant_6a10b2076443", "role": "admin" },
  "payment": {
    "plan": "mensual",
    "amount": 690.0,
    "price_label": "$690.00 MXN /mes",
    "url": "https://www.mercadopago.com.mx/subscriptions/..."
  }
}
```
La `payment.url` apunta a la suscripción de Mercado Pago del plan (précios y
URLs configurados vía env `MP_LINK_MENSUAL` / `MP_LINK_ANUAL`).

El plan elegido se **registra en el usuario en estado Pendiente**
(`requested_plan_id` = plan del catálogo de la periodicidad correspondiente,
`subscription_status='pending'`). El pase a aprobado/vigente es manual
(super_admin) vía `PATCH /api/admin/users/{username}/plan-request` (ver ADR-013).

Para el tenant ius solo hay dos planes — **Pro Mensual** (`monthly`) y
**Pro Anual** (`annual`), seedeados como `plan_pro_mensual` /
`plan_pro_anual`. La resolución elige el **plan pagado** de la periodicidad
(no el Plan Básico por defecto `plan_000000000000`, amount 0): `mensual` →
Pro Mensual, `anual` → Pro Anual.

**Errores:** `404` si el tenant no existe; `403` si no está activo;
`409` si el email/username ya existe; `422` si el email o password no
cumplen lo mínimo.

---

### GET `/api/auth/me`

Obtener usuario autenticado actual. Requiere JWT.

---

### POST `/api/auth/biometric/enroll`

Registra o actualiza la credencial biométrica (huella) de un dispositivo. **Requiere JWT** (el usuario ya se logueó con password o OAuth). Solo se guarda el hash SHA-256 del secreto del dispositivo, nunca el secreto en claro.

**Request:**
```json
{
  "device_id": "uuid-del-dispositivo",
  "secret_hash": "<sha256 hex de 64 chars del secreto>",
  "device_name": "Motorola G73 de Juan",
  "platform": "android"
}
```

**Response 200:**
```json
{ "success": true, "device_id": "uuid-del-dispositivo", "updated": false, "message": "Credencial biométrica registrada" }
```

Re-enrolar el mismo `device_id` es un update (`updated: true`) — cubre el cambio de huellas (el Keystore invalida el secreto anterior).

---

### POST `/api/auth/biometric/login`

Inicia sesión con la huella: emite un JWT nuevo a partir del secreto del dispositivo (ya desbloqueado por la huella en el cliente). **No requiere JWT** — es la contraparte biométrica de `POST /api/auth/login`. Devuelve la misma forma que el login normal.

**Request:**
```json
{
  "username": "operativo_ius",
  "device_id": "uuid-del-dispositivo",
  "secret": "<secreto del dispositivo, desbloqueado por la huella>"
}
```

**Response 200:**
```json
{
  "access_token": "eyJ...",
  "token_type": "bearer",
  "user": { "username": "operativo_ius", "role": "operativo", "tenant_id": "..." }
}
```

**401** — credencial biométrica inválida o revocada: el cliente cae a login con contraseña.

---

### GET `/api/auth/biometric/devices`

Lista los dispositivos con huella habilitada del usuario actual. **Requiere JWT.**

**Response 200:**
```json
[
  {
    "device_id": "uuid-del-dispositivo",
    "device_name": "Motorola G73 de Juan",
    "platform": "android",
    "created_at": "2026-08-07T10:00:00+00:00",
    "last_used_at": "2026-08-07T11:00:00+00:00",
    "current": false
  }
]
```

---

### DELETE `/api/auth/biometric/devices/{device_id}`

Revoca el login biométrico de un dispositivo del usuario actual (no borra la fila; marca `revoked=true`). **Requiere JWT.**

**Response 200:**
```json
{ "success": true, "device_id": "uuid-del-dispositivo", "message": "Dispositivo revocado" }
```

**404** — dispositivo no encontrado o no pertenece al usuario.

---

## Bots

Todos los endpoints de bots requieren JWT. Los bots son filtrados por el `owner_id` del usuario autenticado.

### GET `/api/bots`

Listar bots del usuario. Query params: `skip`, `limit`, `status`.

### POST `/api/bots`

Crear un bot.

**Request:**
```json
{
  "name": "Asistente Legal",
  "description": "Bot para consultas legales laborales",
  "business_type": "servicios_legales",
  "config": {
    "system_prompt": "Eres un asistente legal...",
    "welcome_message": "¡Hola! ¿En qué puedo ayudarte?",
    "use_rag": true,
    "max_tokens": 1024,
    "temperature": 0.7,
    "rate_limit_messages": 10
  }
}
```

### GET `/api/bots/{bot_id}`

Obtener un bot por ID.

### PUT `/api/bots/{bot_id}`

Actualizar un bot.

### DELETE `/api/bots/{bot_id}`

Eliminar un bot y todos sus canales asociados.

---

## Canales

Un canal conecta un bot con una plataforma de mensajería específica.

### GET `/api/bots/{bot_id}/channels`

Listar canales de un bot.

### POST `/api/bots/{bot_id}/channels`

Crear un canal.

**Ejemplo — WhatsApp Meta:**
```json
{
  "bot_id": "bot_123",
  "channel_type": "whatsapp",
  "name": "WhatsApp Principal",
  "whatsapp_config": {
    "provider": "meta",
    "meta_config": {
      "phone_number_id": "123456789",
      "access_token": "EAARxxx",
      "verify_token": "mi_verify_token",
      "api_version": "v21.0"
    }
  }
}
```

**Ejemplo — Telegram:**
```json
{
  "bot_id": "bot_123",
  "channel_type": "telegram",
  "name": "Telegram Bot",
  "telegram_config": {
    "bot_token": "1234567890:ABCdef",
    "webhook_secret": "mi_secreto"
  }
}
```

**Ejemplo — Web (WebSocket):**
```json
{
  "bot_id": "bot_123",
  "channel_type": "web",
  "name": "Chat Web",
  "web_config": { "allowed_origins": ["https://mi-sitio.com"] }
}
```

**Ejemplo — Voz (Deepgram):**
```json
{
  "bot_id": "bot_123",
  "channel_type": "voice",
  "name": "Voz",
  "voice_config": {
    "listen_model": "nova-3",
    "language": "es",
    "voice_model": "aura-2-celeste-es"
  }
}
```
`voice_config` es opcional (defaults del servidor). El canal no requiere
credenciales: la key de Deepgram vive en el backend (ver ADR-034).

### GET `/api/channels/{channel_id}`

Obtener un canal por ID.

### PUT `/api/channels/{channel_id}`

Actualizar la configuración de un canal.

### DELETE `/api/channels/{channel_id}`

Eliminar un canal.

---

## Clientes

Personas que interactúan con un bot a través de algún canal.

**Alcance por rol:** admin/super_admin ven todos los clientes del tenant. Un
operativo ve solo sus clientes (los que entraron por su link propio,
`clients.owner_username = su username`) más los del canal general del bot sin
abogado asignado (`owner_username NULL`) — mismo criterio que las
notificaciones. Un broker ve lo suyo + lo de su equipo + los sin owner.

### GET `/api/bots/{bot_id}/clients`

Listar clientes de un bot específico.

### GET `/api/bots/{bot_id}/clients/{client_id}`

Obtener un cliente específico.

### PUT `/api/bots/{bot_id}/clients/{client_id}`

Actualizar datos del cliente (nombre, email, estado, score).

---

## Conversaciones

### GET `/api/conversations`

Listar conversaciones del usuario. Query params: `page`, `limit`, `user_id`, `platform`, `date_from`, `date_to`, `search`, `sort_by`, `order`.

### GET `/api/conversations/stats`

Estadísticas globales de conversaciones (total, tokens, costo, plataformas).

### GET `/api/conversations/stats/timeline`

Estadísticas por día. Query: `days` (1-365).

### GET `/api/conversations/{conversation_id}`

Obtener conversación completa con todos sus mensajes.

### POST `/api/conversations/{conversation_id}/agent-message`

Enviar un mensaje de agente humano a una conversación activa. Se entrega via WebSocket si el cliente está conectado y dispara push notification.

**Request:**
```json
{ "content": "Hola, soy un agente humano. ¿En qué puedo ayudarte?" }
```

---

## RAG (Knowledge Base)

Todos los endpoints están scoped por bot (`bot_id` en la URL) y requieren JWT
del propietario del bot (mismo patrón que Canales/Turnos). Cada documento
pertenece a un único agente; no hay forma de listar/buscar/borrar documentos
de otro bot.

### GET `/api/bots/{bot_id}/documents`

Listar documentos del agente.

### POST `/api/bots/{bot_id}/documents/upload`

Subir un archivo (PDF, DOCX, TXT) para indexar en el RAG de este agente.

**Request:** `multipart/form-data`
- `file`: archivo
- `title`: título (string)
- `category`: categoría (string, default: "general")

### POST `/api/bots/{bot_id}/documents/text`

Agregar texto directamente al RAG de este agente.

**Request:**
```json
{
  "title": "Horarios de atención",
  "text": "Lunes a Viernes de 9:00 a 18:00.",
  "category": "info"
}
```

### DELETE `/api/bots/{bot_id}/documents/{doc_id}`

Eliminar un documento del agente por doc_id. 404 si el doc_id no pertenece a este bot.

### GET `/api/bots/{bot_id}/documents/stats`

Estadísticas de la base de conocimiento de este agente (total chunks, dimensión de embeddings).

### DELETE `/api/bots/{bot_id}/documents?confirm=ELIMINAR`

Vaciar toda la base de conocimiento de este agente. Requiere `?confirm=ELIMINAR`.

---

## Endpoints deprecados

- `POST /api/chat` — 410 Gone. Usar `/ws/chat/{bot_id}` o `/ws/chat/channel/{channel_id}`.
- `GET`/`POST /api/webhook` (WhatsApp legacy, sin `channel_id`) — 410 Gone. Usar `/api/webhook/whatsapp/meta/{channel_id}` o `/twilio/{channel_id}`.
- `GET /api/public/llm-info` — **eliminado**. El proveedor/modelo ya no es global: cada tenant lo
  configura en Ajustes › Proveedor de IA (`/api/tenant/llm-config`, ADR-038).
- `POST /api/webhook/telegram` (sin `channel_id`) — **no deprecado** (bot de Telegram real en uso). Resuelve `bot_id` buscando un canal cuyo `telegram_config.bot_token` coincida con `TELEGRAM_BOT_TOKEN`; si no hay match, procesa el mensaje sin agente asociado (sin RAG, prompt genérico) y rechaza subida de documentos.

---

## Webhooks entrantes (canales)

Estos endpoints reciben mensajes de plataformas externas. No requieren JWT.

### WhatsApp (Meta)

- `GET /api/webhook/whatsapp/meta/{channel_id}` — Verificación del webhook
- `POST /api/webhook/whatsapp/meta/{channel_id}` — Recibir mensajes

### WhatsApp (Twilio)

- `POST /api/webhook/whatsapp/twilio/{channel_id}` — Recibir mensajes (Twilio usa POST para verificación)

### Telegram

- `POST /api/webhook/telegram/{channel_id}` — Recibir updates

---

## Web Chat (WebSocket)

- `GET /api/web-chat/{channel_id}/qr` — Obtener QR code para iniciar chat
- `WS /api/web-chat/{channel_id}/ws/{session_id}` — Conexión WebSocket para chat en tiempo real

---


## Push Notifications (PWA + Apps Nativas)

Registro de suscripciones push. Soporta tres plataformas: `vapid` (PWA web),
`fcm` (Android nativo), `apns` (iOS nativo).

### GET `/api/push/vapid-public-key`

Obtener clave pública VAPID para suscripción en el navegador. Sin cambios.

### POST `/api/push/subscribe`

Registrar suscripción push. Acepta dos formatos según `platform`.

**VAPID (PWA web) — sin cambios:**
```json
{
  "platform": "vapid",
  "bot_id": "bot_abc123",
  "channel_id": "channel_xyz",
  "client_id": "client_def",
  "subscription": {
    "endpoint": "https://fcm.googleapis.com/...",
    "keys": { "p256dh": "...", "auth": "..." }
  }
}
```

**FCM / APNs (apps nativas) — nuevo:**
```json
{
  "platform": "fcm",
  "bot_id": "bot_abc123",
  "device_token": "eIx...fcm_token",
  "user_id": "admin",
  "client_id": null
}
```

`user_id` y `client_id` son mutuamente excluyentes:
- Staff app → `user_id` poblado, `client_id: null`
- Client app → `client_id` poblado, `user_id: null`

### POST `/api/push/send`

Enviar notificación push. Requiere JWT. Sin cambios en el contrato;
el backend routea automáticamente por `platform` del registro.

---

## WebSocket — Staff Chat (Nuevo)

Conexión para que el staff (admin/operador) reciba mensajes de clientes
y responda en tiempo real desde la app mobile.

### `WS /ws/staff/chat/{bot_id}`

**Requiere:** JWT vía query param `?token=eyJ...`

**Eventos del servidor → staff:**

```json
// Nuevo mensaje de un cliente
{
  "type": "client_message",
  "conversation_id": "conv_abc",
  "client_id": "client_xyz",
  "client_name": "María",
  "channel": "whatsapp",
  "content": "Hola, necesito ayuda con...",
  "timestamp": "2026-07-13T14:30:00Z"
}
```

```json
// Cliente se conectó al chat
{
  "type": "client_connected",
  "client_id": "client_xyz",
  "client_name": "María",
  "channel": "pwa"
}
```

```json
// Cliente está escribiendo
{
  "type": "client_typing",
  "conversation_id": "conv_abc",
  "client_id": "client_xyz"
}
```

**Eventos del staff → servidor:**

```json
// Responder a un cliente
{
  "type": "agent_message",
  "conversation_id": "conv_abc",
  "content": "Hola María, ya reviso tu caso."
}
```

```json
// Staff está escribiendo (se forwardea al cliente)
{
  "type": "agent_typing",
  "conversation_id": "conv_abc"
}
```

**Nota:** El cliente (PWA o app nativa) se conecta al WebSocket existente
`/ws/chat/channel/{channel_id}`. El backend forwardea mensajes entre
el WebSocket del cliente y el WebSocket del staff en tiempo real.
Si el staff está offline, se envía push notification (FCM/APNs/VAPID).
---


## Público — Tenants

Endpoints sin autenticación, usados por `frontend-tenant` (un único contenedor
para todos los tenants) para resolver el tenant y pintar landing/login con su
marca.

### GET `/api/public/tenants/current`

Resuelve el tenant por el `Host` de la request (matchea `tenants.domain`).
Es lo que permite servir a todos los tenants desde un único contenedor
`frontend-tenant` (ver docs/dev/DECISIONS.md, ADR "Colapso de contenedores
por-tenant"). **404** si el Host no corresponde a ningún tenant.

Si el Host termina en `.localhost` y no matchea ningún dominio, se reintenta la
búsqueda sin ese sufijo (`pachoteayuda.ar.localhost` → `pachoteayuda.ar`): es el
atajo de dev local (`http://pachoteayuda.ar.localhost/`, ver
`docker-compose.tenants.local.yml`), ya que cualquier `*.localhost` resuelve a
loopback por RFC 6761 y no hace falta `/etc/hosts` ni duplicar la fila del
tenant con un dominio de prueba. En producción ese Host no llega nunca: ningún
router de Traefik lo matchea.

**Response 200:**
```json
{
  "tenant_id": "tenant_17d505040583",
  "name": "ius",
  "slug": "ius",
  "status": "active",
  "branding": { "primary_color": "#25357a" },
  "settings": { "stats_two_cols_mobile": true }
}
```

### GET `/api/public/tenants/by-slug/{slug}`

Resuelve el tenant por su **nombre interno** (`tenants.slug`). Es la resolución
paralela a `/tenants/current` para la URL interna `https://intellify.pro/<slug>/…`:
en el apex todos los tenants comparten Host, así que el que los distingue es el
primer segmento del path. Mismo shape de response que `/tenants/current`; **404**
si ningún tenant tiene ese nombre interno.

El slug se genera del nombre al dar de alta el tenant (`IUS Legal` → `ius-legal`,
con `-2`, `-3`… si está tomado) y se puede editar desde el panel. Cambiarlo
invalida la URL anterior: no hay redirect ni historial. Formato: 2-50 caracteres,
minúsculas, números y guiones; hay nombres reservados por la app (`api`, `login`,
`chat`, `admin`, …). Ver `backend/app/tenant_slug.py`.

### GET `/api/public/tenants/{tenant_id}`

Info pública de un tenant por id (sin PII) — mismo shape que el de arriba.
Usado por el fallback de desarrollo `?tenant=<id>` y por los builds nativos
(Capacitor), donde no hay Host que matchee un dominio.

### GET `/api/public/channels/{channel_id}/manifest.webmanifest?base_path=<prefijo>`

Manifest PWA dinámico del chat de un canal (es el único manifest instalable).
`base_path` es opcional: el prefijo del tenant cuando la página vive bajo la URL
interna del apex (`https://intellify.pro/<slug>/chat/c/<channel_id>`). Se valida
contra el formato del nombre interno —si no lo es, **400** `base_path inválido`—
y se aplica a `id`, `start_url` y `scope` (`/<slug>/chat/c/<canal>`,
`/<slug>/chat/`). Sin `base_path` las URLs son las de siempre
(`/chat/c/<canal>`, scope `/chat/`), que es lo que usan los dominios por Host.

---

## Administración general — Tenants

CRUD de tenants para el `super_admin` (panel admin). Requieren JWT con rol
`super_admin`.

### POST `/api/admin/tenants`

Crear un tenant. Body:
```json
{
  "name": "pachoteayuda",
  "domain": "pachoteayuda.ar",
  "slug": "pachoteayuda",
  "plan_id": "plan_000000000000"
}
```
`status` (opcional, default `active`), `branding` (opcional) y `slug` (opcional:
el **nombre interno** de la URL del apex). Sin `slug` se genera del nombre y se
desambigua con `-2`, `-3`…; con `slug` explícito se respeta y, si ya existe,
responde **409** (`Ya existe un tenant con ese nombre interno`). Un slug con
formato inválido o reservado es **422** (validación de Pydantic).

### GET `/api/admin/tenants?page=1&limit=20`

Lista paginada de tenants.

### GET `/api/admin/tenants/{tenant_id}`

Detalle de un tenant.

### PATCH `/api/admin/tenants/{tenant_id}`

Editar un tenant. Todos los campos opcionales: `name`, `domain`, `slug`,
`status` (`active`|`suspended`|`trial`), `branding`, `plan_id`. Cambiar `slug`
cambia la URL interna del tenant (la anterior deja de resolver) y **409** si ya
lo usa otro tenant.

`domain: null` (o `""`) **borra** el dominio propio: el tenant vuelve a
resolverse por su URL interna (`intellify.pro/<slug>`). Omitir `domain` no lo
toca; en el resto de los campos `null` también significa "no tocar".

### DELETE `/api/admin/tenants/{tenant_id}`

Eliminar un tenant. **409** si el tenant no existe o tiene datos asociados
(bots, usuarios, canales, clientes, conversaciones, tenants derivados) que
deben eliminarse primero — nunca borra en cascada datos de negocio.

### GET `/api/admin/tenants/{tenant_id}/api-key`

¿El tenant tiene API key emitida? `{"success": true, "has_key": true|false}`.
Nunca devuelve la key ni su hash.

### POST `/api/admin/tenants/{tenant_id}/api-key?rotate=false`

Emite la **API key del tenant** (`tk_live_` + `secrets.token_urlsafe(32)`) y la
devuelve **en claro una sola vez**:
```json
{ "success": true, "api_key": "tk_live_…", "note": "Guardala ahora: no se puede volver a mostrar" }
```
En la BD solo queda su **SHA-256** (`tenants.api_key_hash`, índice único). Sin
`rotate=true`, un tenant que ya tiene key responde **409**; con `rotate=true`
la reemplaza (la anterior deja de resolver al instante). La key se usa en
`/api/public/voice/*` (ver ADR-035).

### DELETE `/api/admin/tenants/{tenant_id}/api-key`

Revoca la key. Los clientes que la usan pasan a `401`.

---

## Administración general — Usuarios

ABM global de cuentas de la plataforma. Requieren JWT con rol `super_admin`;
el panel principal los expone en la pantalla **Usuarios** (`/admin/users`).

Regla del modelo: el rol está atado a la existencia de tenant
(`ck_users_role_tenant_consistency`) — `super_admin` es el único rol sin
`tenant_id`, y todo el resto lo exige.

### GET `/api/admin/users?tenant_id=&page=1&limit=50`

Lista paginada. `tenant_id` filtra por tenant; sin parámetro devuelve todas
las cuentas, incluidos los `super_admin` (con `tenant_id: null`).

### POST `/api/admin/users`

Alta. Body: `username`, `password` (6+), `email`, `nombre`, `apellido`,
`avatar_url`, `role`, `tenant_id`, `broker_username`.

- `role: "super_admin"` **no** lleva `tenant_id` (**400** si viene).
- Cualquier otro rol exige `tenant_id` de un tenant existente (**400** si falta,
  **404** si el tenant no existe).
- `broker_username` sólo aplica a `role: "operativo"`.
- **201** `{"success": true, "user": {...}}`.

### PATCH `/api/admin/users/{username}`

Edita un usuario de cualquier tenant. Body opcional: `role`, `disabled`,
`email`, `nombre`, `apellido`, `avatar_url`, `broker_username`,
`clear_broker` y `password`.

- `password`: 6–128 caracteres; se hashea antes de guardarse. Si se omite, la
  contraseña actual queda intacta.
- Un usuario con tenant no puede pasar a `super_admin` (**400**): creá una
  cuenta nueva. Tampoco se puede degradar un `super_admin` a otro rol, porque
  quedaría sin tenant (**400**).
- El `tenant_id` no se edita: mover una cuenta entre tenants rompería sus
  agentes y clientes.

### DELETE `/api/admin/users/{username}`

Elimina la cuenta. **409** si no existe o si tiene recursos asociados
(`bots.owner_id`) que deben reasignarse primero.

---

## Partner — construcción de tenants

Panel general del rol `partner` y del `admin` de su tenant base (ADR-041,
ADR-046). Requieren JWT con rol `partner` o `admin`
(`require_role("admin", "partner")`). El alcance es **su tenant base** — el de
su `users.tenant_id` — y los **tenants derivados** de él
(`tenants.parent_tenant_id`): fuera de eso todo responde **404** (no se filtra
qué tenants existen).

Un partner **no** puede: crear agentes, editar su configuración técnica
(`system_prompt`, `ius_config`, `flow`, parámetros del modelo, canales,
entrenamiento), otorgar/revocar módulos, ver ni asignar planes, suspender o
eliminar su tenant base, ni administrar cuentas `partner`/`super_admin`.

### GET `/api/partner/tenants?page=1&limit=20`

Tenant base + derivados, del más nuevo al más viejo. Mismo shape que
`GET /api/admin/tenants`.

### POST `/api/partner/tenants`

Alta de un tenant derivado. Body:
```json
{
  "name": "Cliente Partner",
  "domain": "cliente-partner.test",
  "admin_user": { "username": "cliente_admin", "password": "secreto", "nombre": "Ana", "email": "ana@cliente.test" }
}
```
`admin_user` es opcional: se inserta en la **misma transacción** del alta con
rol `admin` y `tenant_id` del tenant nuevo (la contraseña se hashea; nunca se
devuelve). Si el usuario ya existe, no queda un tenant a medio provisionar.

`branding` (opcional) se mezcla sobre el del tenant base, **excepto**
`template_id`: el tema del panel es del tenant base (p. ej. el UrbanVoice del
reseller), no de sus clientes. El resto **no** se elige: `status`, `plan_id` y
`settings` se copian del base, junto con sus agentes (misma `config`, sin
`channel_ids` ni contadores) y sus módulos (con `granted`/`enabled` tal como
estaban). No se copia `tenant_llm_configs`, ni canales, clientes o
conversaciones.

- **201** `{"success": true, "tenant": {...}}` (incluye `parent_tenant_id`).
- **403** si el tenant base está suspendido.
- **409** si ya existe un tenant con ese dominio o un usuario con ese
  `admin_user.username`.

### GET `/api/partner/tenants/{tenant_id}`

Detalle (base o derivado). **404** fuera de alcance.

### PATCH `/api/partner/tenants/{tenant_id}`

Edita `name`, `domain`, `status` y `branding`. `domain: null` (o `""`) borra el
dominio propio y el tenant vuelve a su URL interna; omitirlo no lo toca. **400**
si se intenta cambiar `status` del tenant base; **404** fuera de alcance.

### DELETE `/api/partner/tenants/{tenant_id}`

Elimina un tenant derivado junto con sus **agentes clonados** (`bots` y sus
`bot_modules`; los `tenant_modules` y la config de IA caen por FK). **400**
sobre el tenant base; **409** si todavía tiene usuarios, canales, clientes,
conversaciones, push subscriptions o pagos — esos datos operativos se limpian primero
y nunca se borran en cascada.

### GET `/api/partner/tenants/{tenant_id}/bots?page=1&limit=20`

Resumen read-only de los agentes (`bot_id`, `name`, `description`, `status`,
`business_type`) — mismo shape que `/api/tenant/bots`.

### POST `/api/partner/tenants/{tenant_id}/agents/clone`

Copia al cliente los agentes **actuales** del tenant base, con sus módulos
(`granted`/`enabled`), sin canales ni contadores. Es el camino de reparación:
el alta clona una foto del base, y si entonces no tenía agentes (o el base sumó
agentes después) el cliente quedó sin ellos.

- **200** `{"success": true, "cloned": 1}`.
- **400** sobre el tenant base, si el cliente ya tiene agentes o si el base no
  tiene ninguno.
- **404** fuera de alcance.

### GET `/api/partner/tenants/{tenant_id}/bots/{bot_id}/modules`

Módulos del agente con `granted`/`enabled`/`available`. **404** si el agente no
es de ese tenant.

### PATCH `/api/partner/tenants/{tenant_id}/bots/{bot_id}/modules/{module_key}`

```json
{ "enabled": false }
```
Prende/apaga el módulo. **403** si el módulo no está otorgado (`granted=false`):
el partner no otorga ni revoca.

### GET `/api/partner/tenants/{tenant_id}/users?page=1&limit=50`

Usuarios del tenant; mismo shape que `/api/admin/users`.

### POST `/api/partner/tenants/{tenant_id}/users`

Alta desde el panel del partner (el `tenant_id` va en la ruta). Body:
`username`, `password`, `email`, `nombre`, `apellido`, `avatar_url`, `role`
(`admin`|`operativo`|`broker`), `broker_username`.

- **201** `{"success": true, "user": {...}}`.
- **400** si `role` es `partner` o `super_admin`.

### PATCH `/api/partner/tenants/{tenant_id}/users/{username}`

Mismos campos que `PATCH /api/tenant/users/{username}`.

- **400** al asignar `partner`/`super_admin`.
- **403** si el usuario objetivo es `partner` (lo administra administración general).
- **404** si el usuario no es de ese tenant.

### DELETE `/api/partner/tenants/{tenant_id}/users/{username}`

Mismas guardas; **409** si el usuario tiene agentes u otros recursos asociados.

---

## Partner — Cobros y abonos

Cobros del tenant base a sus clientes (tenants derivados, ADR-047). Misma
autorización que el resto de `/api/partner/*` (`admin` del tenant base o
`partner`); `operativo` recibe **403**. Los importes salen de `plans.amount`
del plan de cada cliente.

### GET `/api/partner/billing/settings`

Configuración de cobro del tenant base; si nunca se guardó, devuelve defaults
(`grace_days=7`, `soon_days=7`, `auto_suspend=true`).

```json
{
  "success": true,
  "settings": {
    "grace_days": 7, "soon_days": 7, "auto_suspend": true,
    "holder": "UrbanVoice", "cuit": "20-12345678-9", "alias": "uv.cobros"
  }
}
```

### PUT `/api/partner/billing/settings`

Mismos campos, todos opcionales. `holder`/`cuit`/`alias` aceptan `null` para
borrarlos. **200** con `settings` actualizado.

### GET `/api/partner/billing/summary?month=YYYY-MM`

KPIs, vencimientos y settings del mes (default: mes actual).
`overdue_amount/count` incluyen estados `atrasado` y `suspendido`;
`mrr/active_count` suman el abono mensual de clientes activos; `pending_proofs`
es 0 hasta la etapa de comprobantes.

```json
{
  "success": true,
  "month": "2026-12",
  "settings": { "...": "..." },
  "overdue_amount": 690,
  "overdue_count": 1,
  "pending_proofs": 0,
  "collected_month": 1380,
  "collected_count": 2,
  "mrr": 1380,
  "active_count": 2,
  "due": [
    {
      "payer_tenant_id": "tenant_abc123",
      "name": "Cliente Atrasado",
      "slug": "cliente-atrasado",
      "domain": null,
      "phone": "5491122334455",
      "status": "suspendido",
      "plan_id": "plan_pro_mensual",
      "plan_name": "Pro Mensual",
      "plan_amount": 690,
      "due_date": "2026-11-22",
      "left_days": -14,
      "months_due": 1,
      "amount_due": 690
    }
  ]
}
```

Cada cliente se evalúa desde el `period_to` de su último pago; si nunca pagó,
desde `created_at + 1 mes`. `status` puede ser `activo`, `pronto`, `prueba`,
`atrasado` o `suspendido` (según `grace_days`, `soon_days`, `auto_suspend` y el
estado real del tenant). **En esta etapa el estado de cobro no cambia
`tenants.status` ni bloquea el acceso**: es información de Cobros; la
suspensión efectiva queda para una etapa posterior.

### GET `/api/partner/billing/payments?month=YYYY-MM`

Pagos del mes (default: mes actual), ordenados por fecha descendente.

```json
{
  "success": true,
  "month": "2026-12",
  "total": 1380,
  "count": 2,
  "payments": [
    {
      "payment_id": "pay_04053cbb6ca8",
      "payer_tenant_id": "tenant_abc123",
      "payer_name": "Cliente Billing",
      "payer_slug": "cliente-billing",
      "amount": 690,
      "months": 1,
      "paid_at": "2026-12-06",
      "period_from": "2026-12-06",
      "period_to": "2027-01-06",
      "method": "Transferencia",
      "note": "prueba",
      "receipt_number": 1,
      "created_by": "billing_verify",
      "created_at": "2026-12-06T19:02:38+00:00"
    }
  ]
}
```

### POST `/api/partner/billing/payments`

Registra un pago manual de un cliente derivado.

```json
{
  "payer_tenant_id": "tenant_abc123",
  "amount": 690,
  "months": 1,
  "paid_at": "2026-12-06",
  "method": "Transferencia",
  "note": "opcional",
  "period_from": "2026-12-06"
}
```

`period_from` es opcional: default = `period_to` del último pago del cliente, o
`paid_at` si es el primero. `period_to = period_from + months` (meses
calendario). El `receipt_number` es secuencial por tenant base y se serializa
con lock de `tenant_billing_settings`. El cliente debe ser un derivado del
tenant base; si no, **404**. **201** con `payment`.

---

## Tenant — Branding

Endpoints para que el admin del tenant gestione su marca (logo, color, tagline).
Requieren JWT. Solo el rol `admin` del tenant puede modificar branding.

### POST `/api/tenant/branding/logo`

Subir el logo del tenant. Acepta multipart `file`.

**Request:** `multipart/form-data`
- `file`: imagen (JPG, PNG, WEBP, SVG — hasta 2MB)

**Response 200:**
```json
{ "success": true, "url": "/api/uploads/tenants/abc123.png" }
```

### PATCH `/api/tenant/branding`

Actualizar campos de marca. Todos opcionales (`null`/ausente = no se toca).

**Request:**
```json
{
  "primary_color": "#ff5722",
  "tagline": "Justicia laboral",
  "template_id": "devbout",
  "industry": "legal",
  "sidebar_visible": true
}
```

- `template_id` — tema visual del panel: `default` («Clásico»), `kero`,
  `devbout` («Panel», shell de `@mmanto/devbout-ui`) o `urbanvoice` (réplica de
  la demo UrbanVoice). Cualquier otro valor devuelve 400. El backend valida
  contra `VALID_TEMPLATE_IDS` (`backend/app/routers/tenant_router.py`), que debe
  actualizarse junto con `frontend-tenant/src/types/template.types.ts`.
- `industry` — `legal` | `salud` | `generico` (`VALID_INDUSTRIES`).
- `sidebar_visible` — booleano; oculta la barra lateral del panel.

**Response 200:**
```json
{
  "success": true,
  "branding": {
    "logo_url": "/api/uploads/tenants/abc123.png",
    "primary_color": "#ff5722",
    "tagline": "Justicia laboral"
  }
}
```

### DELETE `/api/tenant/branding/logo`

Eliminar el logo del tenant (solo la referencia — no borra el archivo en disco).

**Response 200:**
```json
{ "success": true }
```

---

## Tenant — OAuth (login social)

Login con Google/Microsoft por tenant vía Nango. En web, el popup de Nango
avisa el resultado por `window.postMessage`; en mobile (Chrome Custom Tabs, sin
`window.opener`) el backend se entera por el webhook de Nango y la app hace
polling. No requieren JWT (públicos, scoped al tenant).

### POST `/api/tenant/oauth/connect/login/session`

Crea una sesión de login OAuth para el tenant. Body: `{tenant_id, provider}`
(`provider`: `google` | `microsoft`). Devuelve `sessionToken` (Connect UI web),
`connectLink` (magic link para abrir en Custom Tabs), `nonce` (token firmado,
válido 5 min) y `providerConfigKey`. Registra el login como `pending` en Redis.

### GET `/api/tenant/oauth/connect/login/status?nonce=<token>`

Polling mobile. Devuelve `{"status": "pending"}` mientras el login no
resuelve, o el resultado (`{"status": "done", "token": ...}` /
`{"status": "error", "message": ...}`). **Lee sin consumir** (peek) — el
resultado queda disponible hasta el TTL (5 min); un fetch-and-delete perdería
el login si la request que lo consumía se aborta al retomar la WebView tras el
Custom Tab. Además, si sigue `pending`, el endpoint **resuelve el login
activamente** (pull): busca en Nango la connection creada por el Custom Tab
(`GET /connection?endUserId=<nonce_id>`) y completa el login sin esperar el
webhook — el webhook (push) es solo el camino rápido, este fallback hace el
flujo mobile independiente de su entrega.

### POST `/api/tenant/oauth/connect/login/finalize`

Flujo web: completa el login con un `connectionId` ya autorizado. Body:
`{connectionId, provider, nonce, plan?}` (`plan`: `mensual` | `anual`, para el
autoregistro). Verifica que la connection pertenezca al nonce. Devuelve el
resultado del login (token + usuario del proveedor).

### POST `/api/tenant/oauth/webhook/nango`

Webhook entrante de Nango (evento `auth`). Verifica firma
(`X-Nango-Hmac-Sha256` contra `NANGO_WEBHOOK_SECRET`; 401 si no coincide, o
acepta sin verificar si el secret está vacío). Resuelve el login `pending`
del `endUser.endUserId` y guarda el resultado. Configurar en el dashboard de
Nango: Webhook URL = `https://api.intellify.pro/api/tenant/oauth/webhook/nango`
+ evento auth (ver `docs/dev/SETUP.md`).

---

## Tenant — Passkeys (WebAuthn)

Login alternativo con Face ID / huella / Windows Hello / llave de seguridad,
sobre las mismas cuentas de `users`. El backend guarda solo la clave pública y
el contador de firmas del autenticador (`passkey_credentials`); la clave privada
nunca sale del dispositivo. Las ceremonias son *stateless*: el `challengeToken`
firmado que devuelven los `*/options` (válido 5 min) viaja de vuelta en el body
de los `*/verify`.

El **RP ID** (`rp.id` de las opciones) es el dominio de **la página que inicia
la ceremonia** — del header `Origin`, no del host del API: el mismo backend
sirve la SPA de todos los tenants y WebAuthn ata cada passkey a un dominio (el
navegador bloquea con `SecurityError` toda ceremonia cuyo `rp.id` no sea el
dominio de la página). Un host que no sirva ninguna organización (`tenants.domain`,
con el alias de dev `<dominio>.localhost`) devuelve **400**. En dev, el
dev-server de Vite (que proxea `/api` a otro host) se declara con
`WEBAUTHN_ORIGINS`. Ver ENV.md y docs/dev/DECISIONS.md (ADR-032).

### POST `/api/tenant/oauth/passkey/register/options`

**Requiere JWT.** Opciones de `navigator.credentials.create()` para el usuario
actual; sus passkeys ya registradas viajan como `excludeCredentials`.

**Response 200:** `{ "options": {...}, "challengeToken": "eyJ..." }`

### POST `/api/tenant/oauth/passkey/register/verify`

**Requiere JWT.** Body: `{credential, challengeToken, name?}`. Valida la
attestation (desafío, `rp_id`, origin) y guarda la clave pública. `400` si la
attestation no verifica, `403` si el desafío es de otro usuario, `409` si esa
passkey ya estaba registrada.

### POST `/api/tenant/oauth/passkey/login/options`

Body: `{tenant_id, username?}`. Sin `username` es un login "sin usuario": el
navegador ofrece cualquier passkey del dominio y la cuenta se resuelve al
verificar la aserción (`allowCredentials` vacío ⇒ credencial descubrible).
`409` con instrucciones si ese tenant (o esa cuenta) todavía no tiene ninguna
passkey, en vez de abrir el picker del sistema con el que el usuario no tiene
salida.

### POST `/api/tenant/oauth/passkey/login/verify`

Body: `{tenant_id, credential, challengeToken}`. Valida la aserción contra la
clave pública guardada y emite el JWT (misma forma que el login OAuth de
tenant). `401` si la credencial es desconocida o la firma no verifica, `403` si
la cuenta pertenece a otra organización (mismo criterio que
`find_or_create_tenant_user`).

### POST `/api/tenant/oauth/passkey/signup/options` · `/signup/verify`

Alta de cuenta **nueva** con passkey, sin email ni teléfono (los completa
administración): el `username` (`pk_<hex>`) lo genera el backend y viaja firmado
dentro del `challengeToken`, así que una ceremonia abandonada no crea cuentas a
medio crear. Body de `verify`: `{tenant_id, credential, challengeToken, nombre,
plan?}`; en un tenant con alta gratuita (`settings.free_signup`) no se registra
plan. `409` si el usuario ya existe.

### GET `/api/tenant/oauth/passkey/credentials` · DELETE `/{credential_id}`

**Requieren JWT.** Lista / revoca las passkeys del usuario actual (revocar borra
la fila; el dispositivo puede registrar una nueva).

---

## Tenant — Usuarios

Gestión de usuarios del propio tenant (requiere JWT con rol `admin` del
tenant). Todos los endpoints están scoped a `current_user.tenant_id`.

### GET `/api/tenant/users`

Lista los usuarios del tenant. Query: `page`, `limit`.

### POST `/api/tenant/users`

Crea un usuario en el tenant. `tenant_id` se fuerza desde el JWT (no se
acepta en el body). Rol: `admin` | `operativo` (nunca `super_admin`).

### PATCH `/api/tenant/users/{username}`

Edita un usuario del tenant (email, nombre, apellido, avatar, rol, estado,
**contraseña**) y el **estado de la suscripción** del plan asociado
(`subscription_status`: `pending` | `approved` | `active`) — el admin del
tenant puede aprobar un plan pendiente, de acuerdo al flujo de ADR-013. El
usuario debe pertenecer al tenant del admin autenticado.

**Request (JSON, solo se envían los campos a cambiar):**
```json
{ "subscription_status": "active", "password": "nueva_clave" }
```

- `password`: 6–128 caracteres; se hashea antes de guardarse. Si se omite, la
  contraseña actual queda intacta.

### DELETE `/api/tenant/users/{username}`

Elimina un usuario del propio tenant (p.ej. para quitar cuentas de prueba
creadas por autoregistro/gmail en desarrollo).

- `400` si intentás borrarte a ti mismo.
- `404` si el usuario no existe o no pertenece a tu tenant.
- `409` si el usuario tiene recursos asociados (bots/canales) que impiden el
  borrado.

**Response 200:**
```json
{ "success": true, "message": "Usuario eliminado" }
```

---

## Tenant — Proveedor de IA

Cada tenant carga **su** proveedor de IA (Claude, DeepSeek u OpenRouter), el
modelo y su API key desde el backoffice (Ajustes › Proveedor de IA). La key se
valida contra el proveedor antes de guardarse y queda **cifrada** con
`ENCRYPTION_KEY`: la API nunca la devuelve, sólo `api_key_hint` (últimos 4
caracteres). **Sin esta configuración el agente del tenant no responde** — no
hay fallback a las keys de plataforma de `.env` (ADR-038).

Todos requieren JWT y rol `admin` del tenant. El `tenant_id` sale siempre del
usuario autenticado (nunca del body), así que un admin de otro tenant no puede
leer ni modificar esta config.

### GET `/api/tenant/llm-config`

```json
{
  "success": true,
  "config": {
    "configured": true,
    "provider": "openrouter",
    "model": "deepseek/deepseek-chat",
    "api_key_hint": "1234",
    "last_validated_at": "2026-11-03T14:02:11+00:00",
    "last_error": null,
    "updated_at": "2026-11-03T14:02:11+00:00",
    "updated_by": "admin_ius"
  }
}
```
Sin config cargada: `{"configured": false}` y el resto de los campos en `null`.

### PUT `/api/tenant/llm-config`

**Request:**
```json
{ "provider": "openrouter", "model": "deepseek/deepseek-chat", "api_key": "sk-or-v1-…" }
```
- `provider`: `claude` | `deepseek` | `openrouter`.
- `model`: 3–200 caracteres. Tiene que existir para ese proveedor.
- `api_key`: 8–512 caracteres. **Opcional** sólo si se mantiene el mismo
  proveedor: se reusa la key guardada. Al cambiar de proveedor es obligatoria.

Valida key + modelo contra el proveedor **antes** de escribir: si falla, la
config vigente queda intacta. Responde `{ "success": true, "config": {...} }`.
- `400` con el mensaje del proveedor (key inválida, modelo inexistente, sin
  crédito) o por falta de key al cambiar de proveedor.
- `500` si falta `ENCRYPTION_KEY` en el servidor.

### POST `/api/tenant/llm-config/validate`

Revalida la config guardada. Nunca falla por el proveedor: persiste el motivo en
`last_error` y lo devuelve.
```json
{ "success": true, "valid": false, "error": "DeepSeek: credit balance is too low" }
```
- `404` si el tenant todavía no tiene config.

### DELETE `/api/tenant/llm-config`

Borra la config; el agente deja de responder hasta que se cargue otra.
```json
{ "success": true, "deleted": true }
```

---

## Reclamos (mapa de vecinos)

Los reclamos georreferenciados que carga la landing de pachoteayuda
(`sites/pachoteayuda-landing/reclamos/index.html`): el vecino marca un punto en
el mapa —o usa la ubicación del teléfono— y el reclamo queda en el tenant del
dominio. No es un módulo (ADR-028/ADR-029) sino un recurso del tenant que sólo
consume la landing — ver ADR-033.

### GET `/api/reclamos`

**Público** (sin JWT): es el mapa de los vecinos. El tenant sale del Host de la
request, igual que `/api/public/tenants/current` (el nginx del SPA lo reenvía sin
reescribir). Devuelve los reclamos del tenant, del más nuevo al más viejo (tope
de 500) y **sin el autor**: el reclamo es del vecino, no de la cuenta que lo
cargó. `404` si el Host no corresponde a ningún tenant.

**Response 200:**
```json
[
  {
    "id": 12,
    "tipo": "basura",
    "descripcion": "Contenedor desbordado y bolsas sobre la vereda.",
    "lugar": "Centro",
    "fecha": "2026-10-14",
    "estado": "pendiente",
    "lat": -36.228491,
    "lon": -61.111923
  }
]
```

### POST `/api/reclamos`

Requiere JWT de un usuario del tenant: la landing es estática y comparte origen
con el SPA, así que manda el mismo token (`Authorization: Bearer`). El reclamo
queda en el `tenant_id` del usuario (no en el del Host) y nace en estado
`pendiente` — el pasaje a `en curso`/`resuelto` lo hace el municipio, todavía sin
pantalla.

**Request (JSON):**
```json
{
  "tipo": "basura",
  "descripcion": "Contenedor desbordado y bolsas sobre la vereda.",
  "lugar": "Centro",
  "lat": -36.228491,
  "lon": -61.111923
}
```

`tipo`: `basura` | `agua` (los tipos que declara la landing). `lugar` es opcional
(referencia en palabras; el punto exacto es `lat`/`lon`). `descripcion`: 1–600
caracteres, y se recorta antes de validar (un texto en blanco no es un reclamo).

**Response 201:** el reclamo creado (mismo shape que el listado).

**Errores:** `401`/`403` sin sesión válida; `422` si el `tipo` no es uno de los
dos, si la descripción queda vacía o si `lat`/`lon` se salen del rango
(`±90` / `±180`).

---

## Módulos (manifiesto + entitlement)

El catálogo de módulos vive en `backend/app/modules/manifest.py` (fuente de verdad: qué
módulos existen, de qué dependen, qué routers montan y qué superficies exponen) — ver
ADR-028. Los routers de módulos se incluyen al boot desde ese manifiesto, y
`ENABLED_MODULES` (env, CSV) decide qué módulos están instalados en el deploy.

### GET `/api/public/modules/manifest`

Manifiesto de los módulos instalados, sin auth. Lo consumen las dos SPAs
(`frontend/` y `frontend-tenant/`) para derivar navegación, rutas y widgets de chat.

**Response 200:**
```json
{
  "modules": [
    {
      "module_key": "agent",
      "name": "Agente",
      "description": "Agente conversacional: chat, canales y runtime LLM.",
      "version": "1.0.0",
      "scope": "platform",
      "requires": [],
      "admin": { "nav": { "to": "/bots", "label": "Agentes", "icon": "Bot", "roles": [] },
                 "bot_tabs": [{ "path": "/bots/:botId/channels", "label": "Canales" }] },
      "tenant": null,
      "chat": null
    },
    {
      "module_key": "appointments",
      "name": "Turnos",
      "description": "Reserva de turnos por chat y calendario.",
      "version": "1.0.0",
      "scope": "entitled",
      "requires": [],
      "admin": { "nav": null, "bot_tabs": [{ "path": "/bots/:botId/appointments", "label": "Turnos" }] },
      "tenant": null,
      "chat": { "widget_types": ["appointment_options", "appointment_calendar",
                                 "appointment_times", "appointment_confirm"] }
    }
  ]
}
```

- `scope`: `platform` (lo instala el deploy, sin entitlement: `agent`) o `entitled`
  (se otorga por tenant vía `/api/admin/tenants/{tenant_id}/modules` y, opcionalmente, por
  bot vía `/api/admin/bots/{bot_id}/modules`).
- `requires`: claves que deben estar instaladas; al arrancar, un módulo instalado con
  dependencias faltantes corta el boot (`RuntimeError`). Ningún módulo declara al agente:
  los módulos se conectan con agente (por el chat) o funcionan de manera autónoma (con sus
  propias pantallas) — ver ADR-029.
- Nunca expone las referencias internas del manifiesto (`tools_provider`, `interceptor`,
  `routers`).

**Errores:** no tiene (es un `GET` público sin parámetros).

### Integración saliente: padrón electoral (módulo `padron`, ADR-039)

El módulo `padron` consulta `https://www.padron.gob.ar/` (Justicia Nacional
Electoral), que no tiene API pública pero sí dos POST sin JavaScript. No agrega
endpoints propios: aporta dos tools y un interceptor al chat.

- `solicitar_datos_padron(dni?, sexo?, distrito?)`: primer paso de cualquier
  consulta. Con los datos incompletos pide en el chat el DNI y el sexo
  registrado que falten, y los va completando con lo que el vecino escribe en
  los turnos siguientes (o con `cancelar`). Con DNI y sexo presentes arranca el
  captcha igual que la otra tool.
- `consultar_padron(dni, sexo, distrito?)`: consulta directa cuando el LLM ya
  tiene ambos datos; si falta alguno devuelve error y el agente usa la anterior.

| Paso | Request | Respuesta |
|---|---|---|
| Verificador | `POST /padron-api/captcha.jpg` | `token\|ttl\|base64JPEG` (ttl 300 s) |
| Consulta | `POST /padron-api/consulta`, form-urlencoded `c` (código), `m` (DNI), `d` (distrito), `s` (`m`/`f`/`x`), `e` (mail opcional), Cookie `token=<token>` | `200` resultado, `401` código inválido, `403` sesión expirada, `404` no figura, `409` distrito no habilitado |

El token se manda como cookie explícita: no hace falta conservar cookies del
sitio entre turnos. Distrito por defecto: `2` (Buenos Aires).

El `200` viene con claves de una letra (es lo que lee el renderer del sitio):
`d` nombre, `b` documento, `h` establecimiento, `i` dirección, `t` localidad,
`f` circuito, `g` sección, `n` mesa, `o` orden. Con el padrón provisional
(`modo.provisorio`, hoy activo para 2027) `n` y `o` no vienen: el chat avisa que
mesa y orden se publican con el padrón definitivo.

**Flujo en el chat:** la tool baja el verificador y deja `ns["result"]` con el
widget; el turno devuelve ese mensaje en lugar de la narración del LLM. El
código que escribe el usuario lo toma el interceptor del módulo (el LLM no
vuelve a intervenir). Si el token venció o el sitio devuelve `401`/`403`, el
interceptor pide un verificador nuevo; si el sitio no responde, responde con el
enlace oficial. Sólo chat web (usa `session`).

**Widget `padron_captcha`** en `metadata` del mensaje del asistente:

```json
{
  "widget_type": "padron_captcha",
  "image": "data:image/jpeg;base64,..."
}
```

El usuario puede mandar el código como texto, o `otro captcha` para pedir un
verificador nuevo. DNI, código y resultado no se cachean, no se envían a
terceros y no se guardan en `metadata` ni en logs; el código y el resultado
quedan en el historial de mensajes de la conversación como cualquier turno del
chat.

### Módulos por tenant (ADR-029)

El entitlement que no depende de que el tenant tenga agente.

### GET `/api/admin/tenants/{tenant_id}/modules`

Todos los módulos del catálogo con su estado para el tenant: `granted` (hay fila en
`tenant_modules`), `enabled` y `available` (otorgado **o** incluido en el plan del tenant).
`404` si el tenant no existe.

### POST `/api/admin/tenants/{tenant_id}/modules/{module_key}/grant`

Otorga el módulo al tenant. `404` si el tenant no existe o el `module_key` no está en el
catálogo. Responde `{"success": true, "module": { "tenant_id", "module_key", "granted",
"enabled", "available", "module_name", "module_description" }}`.

### DELETE `/api/admin/tenants/{tenant_id}/modules/{module_key}/grant`

Revoca el otorgamiento (borra la fila). `404` si el módulo no estaba otorgado a ese tenant.

### Endpoints de entitlement por bot

`GET/POST/DELETE /api/admin/bots/{bot_id}/modules*` y
`PATCH /api/tenant/bots/{bot_id}/modules/{module_key}` no cambian de contrato, pero un
módulo no instalado en el deploy (`ENABLED_MODULES`) ya no queda accesible: los routers
gateados con `require_module_available` devuelven `403 El módulo '<key>' no está instalado`.

---

## Canal de voz (Deepgram, ADR-034/ADR-035)

Proxy WebSocket server-side: la `DEEPGRAM_API_KEY`, el prompt, las tools y la
voz los arma el backend; el cliente sólo transporta PCM. Dos formas de entrar:
por API key de tenant (APK) o por `channel_id` (PWA/QR).

### GET `/api/public/voice/config?channel_id=<opt>`

Header `Authorization: Bearer tk_live_…`. Resuelve el tenant activo de la key y
su canal de voz. Si el tenant tiene más de un canal activo, `channel_id` es
obligatorio (`409` si falta). Todo `channel_id` se valida contra el tenant
(`404`/`400`/`403` si no corresponde, no es `voice` o está inactivo).

```json
{
  "tenant": { "tenant_id": "tenant_…", "name": "turnos-qa" },
  "bot": { "bot_id": "bot_…", "name": "Bot QA" },
  "channel": { "channel_id": "channel_…" },
  "greeting": "¡Hola! ¿Cómo puedo ayudarte hoy?",
  "ws_path": "/ws/voice/channel/channel_…"
}
```

### POST `/api/public/voice/session`

Header `Authorization: Bearer tk_live_…`. Body:
```json
{ "device_id": "uuid-del-dispositivo", "channel_id": "opcional" }
```
Devuelve lo mismo que `/config` más `device_id`, `ticket` y `ticket_ttl` (60 s).
El `ticket` es un JWT con `purpose=voice_ws` y los ids firmados; sirve **sólo**
para abrir el WebSocket y no como sesión de usuario.

Errores: `401` key inválida/tenant inactivo, `409` sin canal o varios sin
`channel_id`, `403` canal inactivo.

### POST `/api/public/voice/text`

Header `Authorization: Bearer tk_live_…`. Turno **escrito** del canal de voz:
corre el mismo agente del bot (prompt, tools, RAG e historial) sin abrir sesión
de Deepgram (ni STT, ni TTS, ni minutos de agente) — ver ADR-040. Es la ruta del
modo texto del APK; sustituye al frame `{"type":"text"}` del WebSocket de voz.

Body:
```json
{ "device_id": "uuid-del-dispositivo", "content": "¿Qué trámite necesito?" }
```
`content` se recorta y tiene tope de 4000 caracteres; `channel_id` es opcional
igual que en `/session`.

Respuesta:
```json
{
  "conversation_id": "dev-123_2026-11-08T12:00:00",
  "device_id": "dev-123",
  "reply": "Necesitás el DNI y el formulario de inicio.",
  "model": "deepseek-chat",
  "tokens_used": 812,
  "estimated_cost_usd": 0.00042
}
```

Reutiliza la última conversación del `device_id` (bot + canal) para reanudar el
historial, y persiste los dos turnos con `source="text"`; avisa al staff por
WebSocket/push como cualquier mensaje de cliente. Si no hay conversación previa
la crea con `channel="voice"`.

Errores: `401` key inválida/tenant inactivo, `409` sin canal o varios sin
`channel_id`, `403` canal inactivo, `404` bot no encontrado, `422` mensaje vacío
y `503` tenant sin proveedor de IA configurado.

### GET `/api/voice/channels/{channel_id}/config`

Config pública del canal (PWA/QR). `404`/`400`/`403` igual que arriba.

### WS `/ws/voice/channel/{channel_id}?ticket=<jwt>&device_id=<id>`

- Con `ticket`: valida `purpose`, que sea del mismo canal y que tenant/canal
  sigan activos. Es la ruta del APK.
- Sin `ticket`: modo abierto por `channel_id` (misma capacidad que el QR del
  chat web). El `channel_id` es el secreto de facto.
- Crea/reutiliza el `client` (`source="voice"`, `external_id=device_id`) y una
  `conversation` (`channel="voice"`, `tenant_id` del bot) y reanuda el historial
  de esa conversación anterior en `agent.context`.

Frames servidor → cliente: `meta` (`conversation_id`, `bot_name`,
`tenant_name`, `greeting`), `SettingsApplied`, `ConversationText`,
`UserStartedSpeaking`, `AgentThinking`, `AgentStartedSpeaking`,
`AgentAudioDone`, `Error`, `Warning`, y tramas binarias PCM16 24 kHz.
Cliente → servidor: binario PCM16 16 kHz o `{"type":"text","content":"…"}`
(este frame se traduce a `InjectUserMessage` de Deepgram: sigue gastando la
sesión de voz, así que el APK en modo texto usa `POST /api/public/voice/text`).
`Settings`/`UpdateThink`/`UpdatePrompt`/`UpdateSpeak` se ignoran: el servidor
es dueño de la configuración.

---

## Sistema

### GET `/`

Endpoint raíz. No requiere auth.

### GET `/api/health`

Health check. Devuelve `{"status": "healthy", "timestamp": "...", "service": "...", "version": "0.1.0"}`.

---

## Autenticación en Swagger

1. Abrir `/docs`
2. Hacer clic en **Authorize**
3. Obtener token via `POST /api/auth/login`
4. Pegar: `Bearer eyJ...`
