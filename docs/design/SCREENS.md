# SCREENS.md — Inventario de pantallas del dashboard

---

## Pantallas implementadas

| Pantalla | Ruta | Descripción |
|---|---|---|
| Login | `/login` | Autenticación con usuario y contraseña |
| Dashboard | `/` | Vista principal con métricas de conversaciones |
| Bots | `/bots` | Grilla (`DataTable`) de agentes con buscador, columnas, paginación y acceso a la configuración (`/bots/:id`); alta con diálogo propio (tenant + módulos) |
| Bot - Detalle | `/bots/:id` | Configuración de un bot específico |
| Canales | `/bots/:id/channels` | Gestión de canales de un bot. En un canal de voz, la edición incluye «API key del tenant»: estado, **Generar**/**Rotar** (la key se ve una sola vez, con botón Copiar) para autenticar el APK/PWA de voz. |
| Conversaciones | `/conversations` | Listado y búsqueda de conversaciones |
| Conversación | `/conversations/:id` | Vista de una conversación con opción de responder como agente |
| Clientes | `/clients` | Listado de clientes (leads) con filtros |
| Knowledge Base | `/knowledge-base` | Gestión de documentos RAG |
| Chat Web | `/chat/:botId` | Chat público embebible para canal web |
| Chat Canal | `/chat/c/:channelId` | Chat público de un canal específico |
| Tenants | `/admin/tenants` | Grilla (`DataTable`) de tenants con alta, buscador y acceso a la edición. `super_admin` ve todos y elige plan/estado del alta; un `partner` (ADR-041) ve sólo su tenant base y sus derivados y el alta pide únicamente nombre y dominio (plan, estado y settings salen del base). El alta incluye **Nombre interno (URL)** —el slug de `https://intellify.pro/<slug>/`, vacío = se genera del nombre— y una columna **URL interna** con el link `/`+slug (o `—` si el tenant todavía no tiene). El desplegable de acciones de la fila suma **Sitio**, que abre en otra pestaña el sitio del tenant: prioriza el dominio externo (`tenants.domain`) y, si no tiene, usa la URL interna (`intellify.pro/<slug>`); con ninguno de los dos muestra un toast de error. El detalle del tenant muestra la misma URL como subtítulo, o el dominio si no hay slug |
| Usuarios | `/admin/users` | ABM global de cuentas de la plataforma (`DataTable`): usuario, nombre, email, rol, tenant y estado; alta con rol + tenant (el tenant desaparece para `super_admin`), edición de datos/rol/contraseña, habilitar/deshabilitar y baja con confirmación. El tenant de una cuenta existente es de sólo lectura. Solo `super_admin` |
| Editar tenant | `/admin/tenants/:id/editar` | Pantalla única de administración del tenant: datos generales (nombre, **nombre interno (URL)**, dominio, estado, plan) y marca (logos, color, tagline), grilla de agentes (con alta de múltiples agentes y enlace a `/bots/:id`), grilla de usuarios (edición de datos, rol y contraseña) y zona de peligro. Los módulos se administran en el agente. `super_admin`: todo. `partner` (ADR-041), variante acotada: sin campo Plan, estado de sólo lectura en su tenant base (select sobre los derivados), agentes sin alta ni enlace a `/bots/:id` — la acción de fila es **Gestionar módulos**, un diálogo con checkboxes de los módulos **ya otorgados** (el partner no otorga ni revoca) —, usuarios sólo `admin`/`operativo`/`broker` y sin columna Plan, y zona de peligro sólo en tenants derivados |
| Planes | `/admin/plans` | Grilla (`DataTable`) de planes con buscador, columnas y paginación; alta/edición por `defineEntity` (nombre, descripción, monto, periodicidad) y borrado con confirmación. Solo `super_admin` |

**Frontend de tenant (`frontend-tenant/`, un panel por tenant):**

Sólo `admin` y `operativo` del tenant tienen acceso. `super_admin` y `partner`
pertenecen al panel de administración general (`frontend/`, ADR-041): el login
valida el rol antes de guardar la sesión y los rechaza con un mensaje que los
deriva a ese panel (sin el guard, `/dashboard` → `/login` → `/dashboard` era un
loop).

| Pantalla | Ruta | Descripción |
|---|---|---|
| Login (tema UrbanVoice) | `/login` | Con `branding.template_id` = `urbanvoice`, `pages/Login.tsx` renderiza `templates/urbanvoice/UrbanVoiceLogin.tsx`: réplica del ingreso de la demo de administración (panel de marca con logo blanco, titular y bullets; caja blanca con «Ingresar»), con `panel.css` scopeado a `.uv-admin`. El formulario es el `LoginForm` compartido en variante `urbanvoice` (usuario/contraseña, Google, passkey y huella conservan la misma lógica). |
| Landing UrbanVoice | `/` | Sitio público del tenant UrbanVoice (slug/nombre `urbanvoice`, ver `config/tenantLanding.ts`): réplica del sitio estático en `templates/urbanvoice/Landing.tsx` + `landing/landing.css` scopeado a `.uv-landing`, con assets en `public/uv/landing/`. Secciones hero, proceso, asistente, mapa, servicios, clientes, equipo, CTA y footer; menú mobile, anchors sin recarga y acceso a `/login`. No depende de `branding.template_id`; el resto de los tenants sigue con la landing genérica. |
| Registro "Crea tu cuenta" | `/registro` (alias `/register`) | Autoregistro público de un admin del tenant: plan mensual/anual, nombre/correo/contraseña y pago Mercado Pago. Réplica del bloque de la landing ius. |
| Ajustes | `/settings` | Información de la cuenta; **Marca** (solo `admin`): logos, color primario, tagline, rubro (`branding.industry`), visibilidad de la barra lateral y **tema visual del panel** —«Clásico» (`default`), «Kero» (`kero`), «Panel» (`devbout`, shell de `@mmanto/devbout-ui`) o «UrbanVoice» (`urbanvoice`, réplica de la demo; es el tema por defecto del tenant UrbanVoice cuando no hay uno guardado, ver `config/tenantTemplateDefaults.ts`)—, guardado por tenant en `branding.template_id`; **Proveedor de IA** (solo `admin`, ver ADR-038): proveedor (Claude/DeepSeek/OpenRouter), modelo, API key propia con estado configurado/sin configurar, botones Guardar / Probar conexión / Quitar configuración; biometría y passkeys. |
| Clientes (tema UrbanVoice) | `/clients`, `/clients/:clientId` | Clientes reales: los **tenants hijos** del tenant servido (`GET /api/partner/tenants`, ADR-046). Listado con búsqueda por nombre/dominio/nombre interno, chips por estado (activo / en prueba / suspendido), alta y suspensión/reactivación por fila. Alta («Nuevo cliente»): nombre, dominio y nombre interno opcionales, y el admin del cliente (usuario + contraseña inicial) — el backend clona el agente/módulos del padre y crea ese admin en una transacción. Ficha con **Datos** (nombre, dominio, nombre interno, marca), **Usuarios** (alta/edición/baja del admin y operativos del cliente) y **Agentes y módulos** (módulos ya otorgados: prender/apagar; si el cliente no tiene agentes, explica que el alta copia una foto del padre y, si el padre tiene agentes, ofrece «Clonar agentes de UrbanVoice»). Acciones: suspender/reactivar y eliminar. El rol `partner` sólo ve Clientes; `admin` del tenant base ve además Partners y Configuración. Partners sigue con datos demo (`localStorage`, `uv-admin-db`). |
| Partners (tema UrbanVoice) | `/partners`, `/partners/:partnerId` | Réplica de la sección Partners de la demo: KPIs (partners activos, abonos de cartera, comisiones por liquidar, demos sin partner), tabla con cartera/MRR/comisión/mes anterior/por liquidar y barras de lo cobrado en el mes. Ficha con Cartera, Comisiones (liquidar y ver detalle por mes), Solicitudes (leads asignados o llegados por su link) y Equipo y datos; alta/edición de partner, suspender/reactivar y pase de un cliente de un partner a otro. Mismo store de demo que Clientes. |
| Cobros y abonos (tema UrbanVoice) | `/cobros` | Cobros reales del tenant base a sus clientes (tenants hijos, ADR-047): KPIs (deuda vencida, comprobantes para revisar, cobrado en el mes, abono mensual), pestañas **A cobrar** (vencimientos calculados desde el último pago, recordatorio individual/lote por WhatsApp y registro de pago contra `/api/partner/billing/payments`), **Comprobantes** (segunda etapa: subida/aprobación de archivos pendiente) y **Pagos recibidos** (navegación por mes, recibos y CSV). Sólo `admin`/`partner`; pagos y settings persisten en `tenant_billing_settings`/`tenant_payments`. |
| Ajustes (tema UrbanVoice) | `/settings` | `SettingsRoute` despacha al tema: shell de UrbanVoice, sidebar con **Ajustes › Configuración** y grilla de dos columnas (Mi cuenta + Acceso y seguridad; Marca y Proveedor de IA a ancho completo). Marca/IA sólo para `admin`; la cuenta no muestra los campos heredados del bot legal. Misma lógica que la pantalla genérica (`components/settings/use*Settings.ts`), presentación propia en `templates/urbanvoice/settings/`. |
| Compartir | `/compartir` | El staff comparte sus datos y su link de chat web propio con un cliente por WhatsApp: input de número + botón que abre `wa.me` con el mensaje armado. |

---

## Pantallas pendientes / por definir

- [ ] Analytics avanzados (timeline de uso, costo por bot)
- [ ] Gestión de usuarios (multi-usuario por organización)
- [ ] Templates de mensajes WhatsApp
- [ ] Configuración de flujo conversacional (LeadTrackers - FlowConfig)
- [ ] Vista de lead scoring por cliente

---

## Convenciones del dashboard

- Layout: sidebar de navegación + área de contenido principal. El chrome depende
  del **tema visual** del tenant (`branding.template_id`, se elige en Ajustes ›
  Marca):
  - «Clásico» (`default`): Navbar oscura fija + sidebar propio colapsable.
  - «Kero» (`kero`): topbar + sidebar flotante.
  - «Panel» (`devbout`): shell de `@mmanto/devbout-ui` — sidebar colapsable a
    iconos (`SidebarProvider`/`Sidebar`/`SidebarRail`), `SidebarInset` con header
    de breadcrumb y `NavUser` en el pie. El contenido de las páginas es el mismo
    en los temas anteriores.
  - «UrbanVoice» (`urbanvoice`): shell propio (sidebar con Clientes, Partners y
    Cobros y abonos, topbar con buscador/campana/menú) y CSS de la demo
    vendorizado y scopeado a `.uv-admin`. El contenido de Clientes, Partners y
    Cobros también es propio; el resto de las rutas privadas redirige a
    `/clients` salvo `/partners`, `/cobros` y `/settings`.
- **Navegación mobile (< `md`)**: en «Clásico» y «Kero» la sidebar no se muestra
  —el menú del avatar (UserMenu) ES el menú de la aplicación—; en «Panel» el
  sidebar pasa a `Sheet` (drawer) y el menú del avatar se reemplaza por el
  `NavUser` del sidebar. En «UrbanVoice» la sidebar es off-canvas: la abre el
  botón hamburguesa de la topbar y se cierra con el scrim.
- Framework: React + Vite + TypeScript
- Estilos: Tailwind CSS
- Estado servidor: React Query (TanStack Query)
- Routing: React Router
