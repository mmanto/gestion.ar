# CHANGELOG.md

Historial de cambios del proyecto. Seguir el formato [Keep a Changelog](https://keepachangelog.com/es/1.0.0/).

---

## [Sin versión] - En desarrollo

### Agregado
- **Cobros y abonos reales en el backoffice UrbanVoice** (`frontend-tenant/`,
  backend, ADR-047): nuevo ítem `/cobros` (admin/partner) con KPIs, **A
  cobrar**, **Pagos recibidos** y registro de pagos contra
  `/api/partner/billing/*`. Se agregan `tenant_billing_settings` y
  `tenant_payments` (migración `20261206_1200_add_tenant_billing.py`), con
  numeración de recibos por tenant base, cálculo de deuda/vencimiento desde el
  último pago y API de summary/pagos/settings. Los comprobantes quedan para la
  etapa 2; la suspensión automática sólo se muestra, no cambia el estado del
  tenant.

### Corregido
- **El admin del tenant base vuelve a administrar Clientes en UrbanVoice**
  (`backend/app/routers/partner_router.py`, ADR-046): `urban_admin` (rol
  `admin`) recibía 403 «No tenés permisos» al crear un cliente o un usuario
  desde la sección Clientes, porque `/api/partner/*` exigía sólo `partner`.
  La superficie ahora acepta `admin` y `partner` con el mismo alcance (tenant
  base + tenants derivados); `operativo` sigue fuera.

- **La landing comercial se sirve en `intellify.pro/` y `www.intellify.pro/`**
  (`sites/intellify-landing/`): se incorpora el HTML comercial al contenedor
  `landing` (nginx elige la raíz por Host) y se agregan los routers
  `landing-intellify-apex` (`Host(intellify.pro) && Path('/')`, priority 10) y
  `landing-intellify-www` (`Host(www.intellify.pro)`), ambos con
  `letsencrypt`. El apex sigue sirviendo el SPA de cada tenant en `/<slug>/…`
  y `/login`/`/assets/*`/`/api/*` por `tenant-internal` (priority 1). Ya no
  hace falta el Caddy externo: ambos hosts resuelven al Traefik. En el SPA,
  `frontend-tenant` manda la raíz sin slug a `www` (`MARKETING_URL`) como
  fallback si el router de borde no intercepta. **Requiere** rebuild del
  servicio `landing` (`make prod-rebuild SERVICE=landing`).

- **Ajustes de UrbanVoice con el tema del panel y bloques rebalanceados**
  (`templates/urbanvoice/settings/`, ADR-045): `/settings` ahora se renderiza
  dentro del shell de UrbanVoice (`UrbanVoiceAppLayout`), con la grilla del
  tema —Mi cuenta + Acceso y seguridad arriba; Marca y Proveedor de IA a ancho
  completo— en vez del layout genérico de 3 columnas que dejaba un tercio
  vacío al lado de IA y filas completas para biometría/passkeys. La lógica de
  Marca, IA, passkeys y huella se extrajo a hooks compartidos
  (`components/settings/use*Settings.ts`); la pantalla clásica de
  default/kero/devbout conserva su presentación y comportamiento. El sidebar
  suma el grupo **Ajustes › Configuración** y el bloque de cuenta de UrbanVoice
  no muestra los campos heredados del bot legal (DNI/Honorarios).

- **El contenido del admin UrbanVoice ocupa todo el ancho disponible**
  (`templates/urbanvoice/panel.css`): `.view` ya no se capa en 1480 px ni deja
  aire a la derecha en pantallas anchas; el listado y la ficha de Clientes
  usan el ancho completo del `main` (al lado del sidebar). En mobile no cambia
  porque el 100% ya era el comportamiento efectivo.

- **El login del panel de tenant ya no entra en loop con cuentas `partner` /
  `super_admin`** (`frontend-tenant`): una cuenta de otro rol autenticaba bien,
  pero `/dashboard` la rebotaba a `/login` y `/login` volvía a mandarla al
  home, en un ciclo. Ahora el rol se valida al establecer la sesión (password,
  OAuth, passkey, biometría y rehidratación), igual que en el panel admin: sólo
  `admin`/`operativo` entran, el resto ve un mensaje que lo deriva al panel de
  administración general y no se guarda token.

- **Vaciar el dominio propio de un tenant ya funciona** (`/admin/tenants →
  TenantEdit` y panel de partner): antes borrar el campo no tenía efecto porque
  el frontend omitía la clave y el backend nunca seteaba `NULL`. Ahora vaciarlo
  manda `domain: null`, el backend lo acepta explícitamente
  (`TenantService.update_tenant`) y el tenant vuelve a resolverse por su URL
  interna (`intellify.pro/<slug>`).

### Agregado
- **La ficha del cliente avisa por qué no tiene agentes y permite clonarlos**
  (ADR-046): el alta clona una foto del tenant base; si UrbanVoice no tenía
  agentes, el cliente nace sin ellos. Ahora el modal de alta muestra cuántos
  agentes se van a clonar (o advierte que el padre no tiene), la pestaña
  Agentes explica el caso real y ofrece **Clonar agentes de UrbanVoice**
  (`POST /api/partner/tenants/{id}/agents/clone`, copia los agentes actuales
  del base con sus módulos). El clon de agentes se extrajo a
  `build_cloned_bot_rows` y lo comparten el alta y la reparación.
- **Los clientes de UrbanVoice son tenants hijos reales** (ADR-046): la
  sección Clientes del panel del tenant (`templates/urbanvoice/clients/`)
  deja el `localStorage` demo y usa `/api/partner/tenants`. Listado con
  búsqueda y filtros por estado, alta («Nuevo cliente»: nombre, dominio,
  nombre interno y admin del cliente), ficha con Datos (nombre/dominio/nombre
  interno/marca), Usuarios y Agentes y módulos, suspensión/reactivación y
  eliminación. Se retiran las pestañas de abono, pagos, uso e historial (no
  hay API de facturación) y la campana de «pendientes», que era demo.
- **El alta de tenant derivado crea el admin del cliente en la misma
  transacción** (`POST /api/partner/tenants`, `admin_user`): usuario con rol
  `admin` y contraseña hasheada; si el usuario ya existe, el tenant no queda
  creado. El derivado ya no hereda `branding.template_id` — el tema del panel
  es del tenant base, no de sus clientes.
- **El login del tenant acepta el rol `partner` cuando el tenant es
  UrbanVoice** (`utils/authRoles.ts`): es el dueño de la plataforma y administra
  sus clientes desde `/clients`. En cualquier otro tenant sigue rechazado.
- **El login del tenant UrbanVoice usa la pantalla de la demo de administración**
  (`templates/urbanvoice/UrbanVoiceLogin.tsx`): con el tema `urbanvoice`
  (`branding.template_id`), `/login` muestra el layout de dos columnas de
  `administracion/index.html` —panel de marca con el logo blanco, «La
  plataforma para todos los clientes» y los tres bullets, más la caja blanca
  «Ingresar»— reutilizando `panel.css` scopeado a `.uv-admin`. El formulario es
  el `LoginForm` compartido con una variante `urbanvoice` (inputs/labels del
  panel, CTA azul y errores en línea); usuario/contraseña, Google, passkey y
  huella mantienen exactamente la misma lógica. El resto de los tenants sigue
  viendo el login genérico.
- **Partners en el backoffice de UrbanVoice** (`templates/urbanvoice/partners/`):
  réplica de la sección de la demo con listado (KPIs de partners activos,
  abonos de cartera, comisiones por liquidar y demos sin partner; tabla de
  cartera/comisión/mes anterior/por liquidar; barras de lo cobrado en el mes) y
  ficha con Cartera, Comisiones, Solicitudes y Equipo y datos. Se suman alta y
  edición de partner, liquidación de comisiones con detalle por cliente,
  suspender/reactivar, pase de un cliente a otro partner y la pestaña
  Solicitudes con los leads asignados o llegados por el link del partner. El
  store de demo (`uv-admin-db`) suma `liq` y `leads`
  (`ensureDemoDb` migra bases guardadas sin perder cambios), y `PartnersRoute`
  existe sólo para el tema `urbanvoice` (`/partners`, `/partners/:partnerId`).
  El menú del tema suma **Partners**, el listado de Clientes suma el botón
  **Partners** y la ficha de cliente suma **Cambiar partner**. No hay API: los
  datos siguen siendo de demo.

- **Landing pública de UrbanVoice servida por el SPA del tenant**
  (`frontend-tenant/src/templates/urbanvoice/Landing.tsx`): réplica del sitio
  estático que vivía en `sites/urbanvoice/`, ahora dentro de `frontend-tenant`
  y con acceso directo a `/login`. El CSS se vendoriza scopeado a `.uv-landing`
  (`templates/urbanvoice/landing/landing.css`) y los 26 assets pasan a
  `public/uv/landing/` (cache 7d en nginx, sin hash). El header queda sticky, el
  menú mobile y los anchors funcionan sin recargar, y la página fija
  título/description/Open Graph propios. La landing se resuelve por slug/nombre
  del tenant (`config/tenantLanding.ts`), no por `branding.template_id`; el
  resto de los tenants sigue con la landing genérica. Se retiran
  `sites/urbanvoice/` y el router `landing-urbanvoice`, y
  `urbanvoice.intellify.pro` pasa al SPA con el router `tenant-urbanvoice`
  (ADR-044). **Requiere** rebuild de `frontend-tenant` y recrear los labels de
  Traefik (`up -d`), y que el tenant exista con
  `domain=urbanvoice.intellify.pro` (o se entre por `intellify.pro/urbanvoice/`).

- **Tema «UrbanVoice» en el backoffice del tenant y réplica de la sección
  Clientes** (`frontend-tenant/src/templates/urbanvoice/`, ADR-043). Nuevo
  `template_id='urbanvoice'` (`VALID_TEMPLATE_IDS` lo acepta): shell propio
  (sidebar con sólo Clientes, topbar con buscador/campana/menú, colapso mini y
  off-canvas mobile), CSS de la demo vendorizado y scopeado a `.uv-admin`, e
  Inter local. Clientes incluye listado (búsqueda, chips de estado, filtros por
  plan/partner/tipo), ficha con Resumen, Abono y pagos, Uso y puesta en marcha
  e Historial, y las acciones de la demo (pagos y anulación, plan, precio
  especial, suspender/reactivar/baja, datos, notas, seguimientos, puesta en
  marcha, mensajes de WhatsApp, contraseña, recibos y CSV). Los datos son de
  demo y persisten en `localStorage['uv-admin-db']`; la API real queda para una
  etapa posterior. Con el tema activo el login cae en `/clients` y las demás
  rutas privadas redirigen salvo `/settings`. `operativo` se mapea al rol
  «Ventas» de la demo (sin montos ni cobros). El tenant UrbanVoice lo tiene por
  defecto cuando no hay `branding.template_id` guardado (por slug/nombre); el
  resto de los tenants sigue cayendo en «Clásico».

- **Acción «Sitio» en la grilla de tenants** (`/admin/tenants`): el desplegable de
  cada fila abre el sitio del tenant en otra pestaña. Prioriza el dominio externo
  (`tenants.domain`) y cae a la URL interna (`intellify.pro/<slug>`) cuando el
  tenant no tiene dominio; si no tiene ninguno de los dos (tenants viejos sin
  `slug`), muestra un toast en vez de abrir una pestaña vacía.

- **Nombre interno de tenant: la organización ya es accesible en
  `https://intellify.pro/<slug>/` apenas se crea** (ADR-042). Cada tenant tiene
  `tenants.slug` —se genera del nombre al dar de alta (`IUS Legal` →
  `ius-legal`, con `-2`, `-3`… si está tomado) y se puede editar en el alta y en
  la edición—, resuelto por `GET /api/public/tenants/by-slug/{slug}` en vez de
  por Host. El apex `intellify.pro` pasa a servir el SPA (router
  `tenant-internal`) y el sitio de marketing a `www.intellify.pro`; los
  dominios externos de cada tenant (`tenants.domain`) no cambian. En el panel
  admin, `Tenants` suma el campo **Nombre interno (URL)** y la columna **URL
  interna**, y `TenantEdit` lo permite editar (cambiarlo invalida la URL
  anterior). En el SPA del tenant: React Router monta con `basename` del slug,
  los links de chat/QR usan `<origen>/<slug>`, el manifest PWA recibe
  `base_path` y la sesión se aísla por tenant (un usuario de otra organización
  no puede iniciar sesión en la URL de un tenant distinto). Requiere la
  migración `20261112_1200_add_tenant_slug.py` y `WEBAUTHN_ORIGINS=https://intellify.pro`
  en `.env.prod` para las passkeys del apex.
- **ABM global de usuarios en el backoffice principal** (`/admin/users`, solo
  `super_admin`). Nueva pantalla `frontend/src/pages/admin/Users.tsx` con la
  grilla de todas las cuentas (usuario, nombre, email, rol, tenant, estado),
  alta con rol + tenant, edición de datos/rol/contraseña, habilitar/deshabilitar
  y baja con confirmación. El acceso a un tenant desde la grilla lleva a su
  pantalla de edición. En el backend, `POST /api/admin/users` ahora crea
  **super_admins sin tenant** (`tenant_id` opcional; obligatorio para el resto
  de los roles) y `PATCH` rechaza explícitamente (400 con el motivo)
  promover/degradar una cuenta a través del límite tenant ↔ sin tenant, en vez
  de fallar contra el CHECK de la base.
- **Rol `partner`: backoffice general para construir tenants derivados**
  (ADR-041). Un partner es un usuario con `role='partner'` asignado a un
  **tenant base** (`users.tenant_id`, se crea desde `/api/admin/users`). Entra
  al panel general y desde `/api/partner/*`:
  - crea tenants derivados (`tenants.parent_tenant_id`) que **clonan** el
    agente (`bots.config`), sus `bot_modules` y los `tenant_modules` del base —
    sin canales, datos operativos, ni config de IA (cada tenant carga su key en
    Ajustes › Proveedor de IA);
  - edita nombre/dominio/marca y suspende o elimina sus derivados — la baja
    borra también los agentes clonados, y se niega (409) si el tenant ya tiene
    usuarios, canales, clientes o conversaciones; el tenant base no se
    suspende ni se elimina desde acá;
  - prende/apaga módulos **ya otorgados** de sus agentes (otorgar/revocar sigue
    siendo de `super_admin`);
  - administra usuarios `admin`/`operativo`/`broker` de sus tenants.

  No crea agentes ni edita su configuración técnica, ni ve planes. En el
  frontend, `Tenants` y `TenantEdit` se reutilizan para ambos roles vía
  `tenantScope.service.ts`; la navegación oculta Planes y módulos al partner.
  Un tenant con derivados ya no se puede borrar (409).
- **El modo texto del canal de voz ya no pasa por Deepgram**
  (`POST /api/public/voice/text`, ADR-040). El APK abre el selector
  Voz | Texto; en Texto corre el mismo agente del bot (prompt, tools, RAG e
  historial del `device_id`) sin sesión de Deepgram, así que no hay minutos de
  agente, ni TTS que descartar, ni dependencia de micrófono. El turno se
  persiste con `source="text"` y avisa al staff como cualquier mensaje de
  cliente. Cambiar de modo cierra/abre la sesión de voz.
- **La edición de un usuario en la pantalla del tenant permite cambiar la
  contraseña** (`frontend/src/pages/admin/TenantEdit.tsx`). El diálogo «Editar
  usuario» suma el campo Contraseña (vacío = conservar la actual); el backend
  la hashea en `user_service.update_user` y `TenantUserUpdate` la acepta tanto
  en `PATCH /api/admin/users/{username}` como en
  `PATCH /api/tenant/users/{username}` (6–128 caracteres).
- **Landing chat-only por tenant** (`tenant.settings.chat_channel_id`). Si el
  tenant declara el ID de un canal web, la landing pública del dominio muestra
  únicamente el chat de ese canal y un enlace «Ingresar al backoffice», sin
  bloque de marca ni tagline. Sin ese setting la landing actual no cambia
  (`frontend-tenant/src/pages/Landing.tsx`, `ChatInterface` acepta
  `className`). El `ChatHeader` ya no cae al logo de IUS cuando el tenant no
  tiene logo: muestra la inicial del nombre sobre el color primario. Alta de
  los tenants demo productivos VELSA (`velsa.intellify.pro`) y BÖDEN SEED
  (`boden.intellify.pro`) con `backend/scripts/create_velsa_boden_tenants.py`
  (idempotente: tenant, admin, bot con prompt de venta, canal web y
  `tenant_llm_configs` OpenRouter) y sus routers en
  `docker-compose.tenants.prod.yml`.
- **Consulta del padrón electoral en el chat web, con verificador resuelto por
  el vecino** (módulo `padron`, ADR-039). El agente consulta
  `padron.gob.ar` (Justicia Nacional Electoral) cuando preguntan dónde votan:
  muestra la imagen del captcha en el chat (`widget_type: padron_captcha`),
  el usuario escribe el código y el interceptor del módulo devuelve
  establecimiento, dirección, mesa y orden. Dos tools: `solicitar_datos_padron`
  entiende el pedido y pregunta en el chat el DNI y el sexo registrado que
  falten (los completa con el texto libre de los turnos siguientes), y
  `consultar_padron` hace la consulta cuando ambos datos ya están. Sin navegador headless: dos POST
  con `httpx` y el token en la cookie `token`; reintento automático si el
  verificador vence (300 s) o el código es inválido, y derivación al enlace
  oficial si el sitio no responde. Sólo chat web (usa `session`); DNI, código
  y resultado no se cachean ni se guardan en `metadata`/logs: quedan en el
  historial de la conversación como cualquier mensaje. Nuevo módulo `scope="entitled"` (migración
  `20261104_1200_add_padron_module.py`) y `scripts/enable_pachoteayuda_padron.py`
  para habilitarlo en pachoteayuda.
- **Proveedor de IA por tenant: Claude, DeepSeek u OpenRouter con key propia**
  (ADR-038). Cada tenant elige proveedor + modelo + API key desde **Ajustes ›
  Proveedor de IA** (solo `admin`) y el agente del tenant usa esa config en cada
  turno —chat web, WhatsApp, Telegram, voz y tareas auxiliares (extracción de
  datos del cliente, resumen de conversación, auditoría semántica del
  `ius_config`)—. Cuatro endpoints nuevos: `GET/PUT/DELETE
  /api/tenant/llm-config` y `POST /api/tenant/llm-config/validate`
  (`backend/app/routers/tenant_router.py`). La key se **valida contra el
  proveedor antes de guardarse** (una key/modelo inválido no pisa la config
  vigente) y queda **cifrada** con `ENCRYPTION_KEY` en la tabla nueva
  `tenant_llm_configs` (migración `20261103_1200_add_tenant_llm_config.py`); la
  API nunca la devuelve, sólo `api_key_hint` (últimos 4). Nuevo
  `OpenRouterService` (OpenAI-compatible, costo real por respuesta vía
  `usage.cost`, tool calling con el mismo fallback anti-respuesta-vacía que
  DeepSeek). El canal de voz usa el proveedor del tenant como endpoint BYO de
  Deepgram. UI: `frontend-tenant/src/components/settings/AiProviderSection.tsx`.
- **`cryptography` como dependencia explícita** del backend
  (`backend/requirements.txt`): antes llegaba sólo transitivamente por
  `python-jose[cryptography]` y ahora cifra las keys de IA por tenant.
- **Tema «Panel» en el panel del tenant: shell de `@mmanto/devbout-ui`**
  (`frontend-tenant/src/templates/devbout/`). Nuevo `template_id='devbout'`
  seleccionable en Ajustes › Marca (junto a «Clásico» y «Kero»): sidebar
  colapsable a iconos (`SidebarProvider`/`Sidebar`/`SidebarRail` + cookie
  `sidebar_state`), `SidebarInset` con header de trigger + breadcrumb
  (`ShellHeader`), marca del tenant en el header del sidebar y `NavUser` en el
  pie con Compartir / Ajustes / Salir. La navegación sale del mismo manifiesto
  (`config/navLinks.tsx`, filtrado por rol y con labels por rubro) y en mobile
  el sidebar pasa a `Sheet`. **El contenido de las páginas no cambia**: el tema
  sólo reemplaza el chrome que aportaba `AppLayout`. Backend:
  `VALID_TEMPLATE_IDS` acepta `devbout` (`backend/app/routers/tenant_router.py`).
  Ver ADR-037 y `docs/design/DESIGN.md`.
- **API key del tenant en la configuración del canal de voz**
  (`frontend/src/components/channels/TenantApiKeyCard.tsx`, dentro de
  `ChannelEditForm`). La edición de un canal `voice` ahora muestra el estado de
  la key (`GET /api/admin/tenants/{id}/api-key`), permite **generarla**
  (`POST …/api-key`), **rotarla** con confirmación —rotar invalida la key
  anterior y los clientes de voz dejan de autenticar— y **copiarla**; la key en
  claro se muestra una sola vez, como en el backend. El canal expone
  `tenant_id` (ya venía en `Channel`) para resolver el tenant dueño de la key.
  Mismo endpoint que documentaba el setup; ya no hace falta `curl` para emitirla.
- **Detalle del tenant: acceso al agente asignado** (`frontend/src/pages/admin/TenantDetail.tsx`).
  Nueva sección «Agente» entre la cabecera y la grilla de usuarios: si el tenant
  tiene bots (`GET /api/bots?tenant_id=…`, que la pantalla ya pedía para bloquear
  el borrado), lista nombre, estado (chip Activo/Inactivo/Mantenimiento) y tipo
  de negocio, con un botón **«Ver agente»** que navega a `/bots/:bot_id`. Sin
  agente muestra «Este tenant no tiene un agente asignado». Documentado en
  `docs/design/SCREENS.md`.
- **Canal de voz Deepgram + API key de tenant** (ADR-034/ADR-035). Nuevo
  `channel_type='voice'` con `channels.voice_config` (migración
  `20261028_1200_add_channel_voice_config.py`): el backend hace de proxy
  WebSocket a `agent.deepgram.com`, arma el `Settings` (prompt/tools/voz) y
  ejecuta las tools in-process; cada turno queda en `conversations`/
  `messages` (`channel='voice'`, `tenant_id` derivado del bot) y notifica al
  staff. El cliente (`~/workspace/deepgram_chat`, Rust + Dioxus) ya no habla
  con Deepgram ni guarda una API key: pide un ticket con la **API key del
  tenant** (`tk_live_…`). Esta se emite una sola vez en
  `POST /api/admin/tenants/{id}/api-key`, se guarda como SHA-256
  (`tenants.api_key_hash`, migración `20261028_1300_add_tenant_api_key_hash.py`)
  y se resuelve por hash en `GET/POST /api/public/voice/*`. Incluye UI de
  canal de voz en el panel (tipo, voz Aura y URL del WebSocket; sin QR hasta
  que exista la UI de voz de la PWA). **No cambia** WhatsApp, Telegram, web ni
  PWA.
- **Reclamos de vecinos en el mapa de `/reclamos/` de pachoteayuda** — ya no son los 4 de
  ejemplo: la página muestra los reclamos reales del tenant y permite **marcar un punto en el
  mapa** (o usar la ubicación del teléfono) y registrar el reclamo ahí. Backend: tabla `reclamos`
  (migración `20261014_1200_add_reclamos.py`) y `app/routers/reclamos_router.py` con
  `GET /api/reclamos` (**público**: es el mapa de los vecinos; resuelve el tenant por Host y no
  expone el autor) y `POST /api/reclamos` (exige JWT del tenant, nace `pendiente`). En la landing,
  `sites/pachoteayuda-landing/reclamos/index.html` pide la lista a la API, escapa el texto de los
  vecinos antes de armar el popup del mapa y suma la barra **"Marcar un reclamo"** con formulario
  (tipo, descripción, referencia), botón "Usar mi ubicación" y pin arrastrable. **Sin sesión**: el
  botón y el aviso del mapa guardan el borrador —punto incluido— en `sessionStorage` y mandan a
  `/login?next=/reclamos/?nuevo=1`; el login ahora respeta `?next=`
  (`frontend-tenant/src/utils/homePath.ts`; sólo acepta caminos del propio sitio) y al volver el
  formulario se reabre con el punto y lo escrito. Si la sesión se cae en el POST, se limpia el
  navegador y se vuelve al login con el borrador. Razones en **ADR-033** (por qué no es un módulo
  y por qué el listado es público). **Requiere** migración + rebuild de `landing` **y** de
  `frontend-tenant` (el `?next=` del login viaja en el bundle del SPA).
- **Menú de sesión en la landing de pachoteayuda (nombre del usuario + "Salir")**. En el menú
  superior de las páginas de la landing —la de reclamos y las generadas de `/normas/`,
  `/tramites/` y `/residuos/`— aparece a la derecha el nombre del usuario con sesión y un
  desplegable con su correo y **Salir**. La landing es estática y no tiene login propio: el menú
  lo agrega `sites/pachoteayuda-landing/session-menu.js` (vanilla JS) leyendo la sesión que el
  SPA del tenant guarda en `localStorage` en el mismo origen (`'token'` y `'user'`, ver
  `frontend-tenant/src/services/tokenStorage.ts`) y la valida contra `GET /api/auth/me`. Sin
  sesión válida no se dibuja nada —un vecino sin cuenta ve el header como hasta ahora— y con un
  token vencido se limpia el navegador, igual que hace el SPA. "Salir" hace lo mismo que el
  logout del SPA (borra token y usuario; el JWT no se revoca, no hay endpoint de backend) y
  recarga la página. Los estilos van inyectados desde el propio script —igual que `chat-widget.js`,
  no en `landing/seo.css`— porque el service worker del SPA del tenant
  (`frontend-tenant/public/sw.js`, scope `/`) cachea para siempre los assets de nombre fijo de
  este origen: un cambio en el CSS compartido no llegaría a los navegadores que ya entraron al
  panel hasta que cambie su `CACHE_NAME`. El nav se corre a la derecha para dejar el menú contra
  el borde y en mobile el menú se acomoda al lado del logo. Ruteo: `/session-menu.js`
  sumado al rule del router `landing-pachoteayuda` en prod y local, más el location sin caché en
  el nginx de la landing (mismo criterio que `chat-widget.js`, que también es un nombre fijo
  entre redeploys). El `<script>` va además en el template del generador, así que las ~3.900
  páginas generadas lo incluyen. **Requiere** rebuild + redeploy del servicio `landing`.
- **Página de reclamos en la landing de pachoteayuda (`/reclamos/`), con los reclamos simulados
  del mapa de maparg**. Página estática versionada
  (`sites/pachoteayuda-landing/reclamos/index.html`): mapa Leaflet 1.9.4 (CDN con SRI) sobre las
  teselas de OpenStreetMap, un pin por reclamo del color de su tipo (acumulación de basura /
  pérdida de agua), leyenda con los conteos y una tarjeta por reclamo —id, estado, zona, fecha y
  descripción— con "Ver en el mapa" que centra el pin y abre su ficha. Los 4 reclamos son **de
  ejemplo** (los del mapa de `maparg`, con la forma que va a tener la respuesta de la API:
  id, tipo, descripcion, lugar, fecha, estado, lat, lon) y la página va con
  `noindex, nofollow` y sin enlazar desde la landing: cuando exista el registro de reclamos hay
  que sacar el noindex, sumar `/reclamos/` al nav de las páginas (template del generador) y a
  `sitemap.xml`. Ruteo: `/reclamos` y `/reclamos/` sumados al rule del router
  `landing-pachoteayuda` en prod y local (la landing no necesita nada en nginx: el location
  genérico sirve el `index.html` del directorio con `no-cache`). **Requiere** rebuild +
  redeploy del servicio `landing`.
- **Host local `<dominio>.localhost` para los tenants con dominio propio, con su landing**.
  En `docker-compose.tenants.local.yml` el tenant ya no se prueba con su dominio real
  (`pachoteayuda.ar`, que en un navegador local apunta al sitio de producción) sino con
  `pachoteayuda.ar.localhost`: cualquier `*.localhost` resuelve a loopback por RFC 6761, así
  que **no** requiere entrada en `/etc/hosts` (los tenants simulados erma/ius siguen con
  `erma.com.test` / `ius.mx.test`). Además se agregó el router `landing-pachoteayuda` local
  —que replica el reparto de paths de prod— por lo que `/`, los `.html`, `/landing/`,
  `/normas/`, `/tramites/` y `/residuos/` los sirve la landing y `/login`, `/chat/c/<channel>`,
  `/api/*` y `/ws/*` el SPA del tenant; antes la landing de pachoteayuda no estaba ruteada en
  local y todo caía en el SPA. `GET /api/public/tenants/current` reintenta la búsqueda del
  tenant sin el sufijo `.localhost` (ver docs/dev/API.md), así que el SPA lo resuelve por Host
  como en prod (sin `?tenant=`), y `sites/nginx.conf` mapea el host nuevo a la raíz de la
  landing. El router de hot-reload (`docker-compose.tenants.dev.yml`) y `scripts/stack-dev.sh`
  (`TENANT_DOMAINS`: los `.localhost` no se exigen en `/etc/hosts`) quedan alineados. **Prod no
  cambia**: `docker-compose.tenants.prod.yml` sigue con `pachoteayuda.ar` como único host.
- **Tenant `eltunel` (El Tunel Padel Club): el sitio del club no vive en la plataforma (ADR-031)**.
  El sitio se desarrolló como **app Next.js standalone**, con deploy propio y fuera de este
  repo, y se retiró de `gestion.ar`: se eliminó el rubro `branding.industry = 'padel'` y sus
  pantallas React (`frontend-tenant/src/club/`), su CSS aislado y el plugin PostCSS local que
  lo prefijaba a `.club-app` (`postcss-plugins/scope-club-css.mjs`), el ruteo por dominio
  (routers Traefik `tenant-eltunel` / `tenant-eltunel-hmr` en los compose de tenants local/dev)
  y el script de alta del tenant (`backend/scripts/create_eltunel_tenant.py`). El SPA del
  tenant vuelve a ser sólo el backoffice.
- **Módulos por tenant: el entitlement deja de depender del agente (ADR-029)**. Nueva tabla
  `tenant_modules` (misma forma que `bot_modules`: la fila implica otorgado, revocar la
  borra) con su migración, tres endpoints de administración general
  (`GET/POST/DELETE /api/admin/tenants/{tenant_id}/modules[/{module_key}/grant]`) y
  `is_available(bot_id, module_key)` ampliado a «otorgado al bot **o** habilitado para su
  tenant **o** incluido en el plan». El manifiesto deja de declarar `requires=("agent",)`
  (los módulos se conectan con agente por el chat **o** funcionan autónomos con sus propias
  pantallas) y el `scope` de esos módulos pasa de `bot` a `entitled`.
- **Manifiesto de módulos + `AgentService` (ADR-028)**. `backend/app/modules/manifest.py`
  pasa a ser la fuente de verdad de qué módulos existen, de qué dependen, qué routers
  montan y qué superficies exponen (`agent` como módulo de plataforma que hospeda el chat,
  y `rag` / `appointments` / `lead_funnel` como módulos por bot con `requires=("agent",)`).
  `app/module_registry.py` desaparece en favor de `app/modules/registry.py` (los routers
  salen del manifiesto; `tenant_appointments_router` deja de estar fuera del registry).
  Nuevo env `ENABLED_MODULES` (install list del deploy; un módulo cuyas dependencias no
  estén instaladas corta el arranque) y `GET /api/public/modules/manifest` (proyección
  pública que consumen las dos SPAs para derivar nav, rutas y widgets de chat).
  Nuevo `app/services/agent_service.py`: un único `run_turn` (intercept de módulos → RAG →
  tools → LLM) que reemplaza la pipeline duplicada en los 2 WebSockets de
  `web_chat_router`, el webhook de WhatsApp y los handlers de Telegram; las extensiones de
  chat de cada módulo (`startup`/`interceptor`/`tools_provider`) se declaran en su
  manifiesto y mantienen su estado por conexión en un namespace propio. En el frontend,
  `ModulesProvider` + `MODULE_SCREENS` + `ModuleGate` + `CHAT_WIDGETS` reemplazan la
  navegación, las rutas de módulo y los 4 `lazy(import('appointments/*'))` hardcodeados en
  `ChatWidget.tsx` de ambas SPAs.
- **El detalle de un tenant vuelve a mostrar «Alta»** (`created_at`, `formHidden` en
  alta/edición). El campo es un timestamp ISO y `formatDate` del paquete sólo aceptaba
  fechas civiles, así que salía crudo: el fix (`@mmanto/devbout-ui` 0.3.1, changeset
  `format-date-iso-datetime`) hace que el detalle formatee timestamps ISO (`Z`/`+00:00`) en
  la zona del runtime, sin corrimiento para las fechas civiles. Requiere `npm install
  @mmanto/devbout-ui@^0.4.0` después del release (esa versión trae el fix de `formatDate` y
  el slot `toolbarActions` que usa la grilla de usuarios).
- **Landing pública de UrbanVoice en `urbanvoice.intellify.pro`**
  (`sites/urbanvoice/`, service block `landing-urbanvoice`). El sitio —un
  `index.html` con el CSS inline más la carpeta `images/`— se sirve con nginx
  estático detrás de Traefik, igual que las demás landings (`Dockerfile` +
  `nginx.conf` propios). Es la única landing **sin** `frontend-tenant-*`: el
  tenant UrbanVoice todavía no existe, así que su router matchea el host entero
  (sin regla de `Path`) y `/login`, `/dashboard`, `/assets/*`… devuelven 404 de
  nginx hasta que el tenant se implemente — ahí hay que restringir el rule de
  la landing a `(Path(/) || PathRegexp(^/.*\.html$) || PathPrefix(/images/))` y
  agregar `frontend-tenant-urbanvoice` con `priority=1` (ver
  `docs/ops/INFRASTRUCTURE.md` § "Caso urbanvoice"). **Requiere**
  `up -d --build landing-urbanvoice` en el VPS.
- **Regla de nulidad por falta de aviso a la Comisión Mixta Disciplinaria de iUS**
  (`docs/ius_legal_config.json`). Nueva regla verde `rescision_sin_aviso_comision_mixta`
  (precedencia 27, inmediatamente antes de `imss_rescision_causal_cuestionable`): la
  rescisión del Art. 47 LFT sin notificación a la Comisión Mixta Disciplinaria —requisito
  del CCT IMSS-SNTSS para personal sindicalizado de base— es nula. Marcada
  `pendiente_validacion_legal: true`. Con esto el prompt pasa de 32 a 33 reglas. Ver ADR-025.
- **Árbol de decisión del semáforo legal de iUS en el prompt canónico**
  (`docs/ius_legal_config.json`). El embudo —9 pasos de evaluación, plazos en
  días naturales con interrupción por conciliación, matriz de documentación,
  señales de decisión, intención de pago, semáforo final con acciones y criterios
  de descarte inmediato— vivía sólo en un HTML fuera del repo, y el prompt no lo
  describía. El JSON suma las secciones `HOW_TO_USE`, `agent_identity`, `config`
  (precio de la asesoría), `plazos_legales` (IMSS 60 días / ISSSTE 120 días, en
  días naturales y con la interrupción por solicitud de conciliación),
  `arbol_decision` (los 9 pasos con sus nodos del `flow`), `matriz_documentacion`,
  `senales_decision`, `intencion_pago`, `descarte_inmediato` y `acciones_por_color`.
- **5 reglas nuevas del semáforo de iUS** (`docs/ius_legal_config.json`):
  `issste_mas_de_120_dias`, `hechos_no_veridicos`, `usuario_conflictivo`,
  `rechazo_pago_persistente` y `sin_pruebas` — 32 reglas en total. Quedan activas
  y marcadas `pendiente_validacion_legal: true` para el equipo legal del cliente.
  Ver ADR-022.
- **Documentación generada del árbol de decisión**
  (`scripts/build_ius_arbol_decision.py`, `docs/IUS_ARBOL_DECISION.md`,
  `docs/IUS_ARBOL_DECISION.html`). El generador lee el JSON del prompt y emite el
  diagrama Mermaid del árbol con los colores del semáforo, las tablas de plazos
  (60/120 días naturales + conciliación), la matriz de documentación, las señales
  de decisión, la intención de pago ($2,500 MXN), las acciones por color, el
  descarte inmediato, las 32 reglas y las restricciones de la IA, en un HTML
  autocontenido con descarga de SVG/PNG. Se corre con
  `python3 scripts/build_ius_arbol_decision.py`.
- **Validador estructural del semáforo de iUS y test offline**
  (`backend/app/services/ius_validator.py`, `backend/tests/test_ius_legal_config.py`).
  `_validate_ius_semaforo` corre sólo para las configs que declaran
  `arbol_decision` (no afecta a ERMA ni a pachoteayuda): valida los plazos de cada
  institución, las reglas (nombre, color, texto, unicidad), que cada campo y valor
  de filtro de una regla exista en `state_vars` o en `priority.umbrales` (el
  desajuste `tiempo_desvinculacion`/`tiempo_transcurrido` que el repo ya había
  sufrido), que los gotos del árbol resuelvan y que los nodos del `flow` citados
  existan. El test corre el validador y esas invariantes contra el JSON
  versionado, sin stack de LLM.
- **Fixture de 23 casos de semáforo y script de aplicación de la config**
  (`docs/qa/ius_casos_semaforo.txt`, `scripts/test_ius_casos_semaforo.py`,
  `backend/scripts/apply_ius_config.py`). El fixture suma 8 casos (honorarios
  reales, ISSSTE fuera de plazo, rechazo de pago, hechos contradictorios, ISSSTE
  14 semanas con pago en efectivo, IMSS 6 semanas sin documentos de indicaciones,
  IMSS en tiempo con documentación completa y honorarios simulados) y el
  invariante deja de exigir exactamente 5 por color. El script de aplicación
  descubre el bot calificable, hace merge del JSON versionado sobre la config viva
  (preserva las claves que sólo viven en la base de datos), elimina las claves que
  el JSON renombró (`identity` → `agent_identity`) y tiene `--dry-run`/`--apply`.
- **Precedencia explícita en las 32 reglas del semáforo de iUS**
  (`docs/ius_legal_config.json`). `priority.reglas` tenía reglas que empataban en
  especificidad (varias con todos sus filtros en `cualquiera` y la condición sólo en
  prosa) y el modelo elegía una distinta en cada conversación: 11 de los 23 casos del
  fixture no reproducían su color entre corridas idénticas. Ahora cada regla declara
  `precedencia` (1 a 32), `priority.instruccion_de_aplicacion` indica recorrerlas en
  orden ascendente y quedarse con la primera que coincida, y las reglas que sólo
  tenían prosa pasaron a tener filtros reales (`firmo_renuncia`, `funciones_confianza`,
  `documentacion`, `contrato`) o `condicion` declarada. Las excepciones nombradas
  (renuncia impugnada, promesa de liquidación incumplida, ventanas con renuncia y
  huella) quedaron antes de `renuncia_voluntaria_firmada`. Además
  `renuncia_voluntaria_firmada` y `renuncia_con_promesa_liquidacion_incumplida` pasaron
  a ser mutuamente excluyentes con una variable nueva (`promesa_liquidacion_incumplida`,
  capturada por el nodo `validacion_promesa_liquidacion`): el modelo las citaba a las dos
  en el mismo turno y el caso oscilaba entre rojo y verde. El validador exige que
  `precedencia` sea única y contigua, que cada regla tenga filtro o condición, y que
  las excepciones estén antes de la regla que exceptúan.
- **Nuevo `--repetitions N` en la suite de semáforo** (`scripts/test_ius_casos_semaforo.py`).
  El modelo no es determinista y el total de una corrida no era comparable (16, 18 y
  15 de 23 con el mismo prompt). Con `--repetitions N` el script corre cada caso N
  veces y reporta el consenso por caso, la estabilidad y el OK de cada corrida
  individual; el código de salida mira el consenso. El "usuario" de prueba ahora
  responde la fecha de desvinculación y la conciliación en vez de decir que no tiene
  más datos (dejaba al bot sin poder cerrar la evaluación), y ya no pide "el color del
  semáforo", que el prompt prohíbe y el modelo se negaba a dar.
- **Antigüedad explícita en los dos casos verdes nuevos del fixture de iUS**
  (`docs/qa/ius_casos_semaforo.txt`): sin ese dato el modelo podía inferir
  `menos_de_un_año` y activar la regla amarilla de junior, con lo que el caso oscilaba
  entre verde y amarillo entre corridas.
- **Fechas relativas en dos casos del fixture de semáforo de iUS**
  (`docs/qa/ius_casos_semaforo.txt`). Los casos de SEPOMEX y de la trabajadora
  social conservaban fechas absolutas viejas ("el 01 de junio", "el 16 de junio"):
  con la instrucción nueva de computar días naturales desde la fecha de
  desvinculación se leían como desvinculaciones de hace meses y el caso de SEPOMEX
  llegaba a clasificar por `issste_mas_de_120_dias` (rojo), contra los 3 semanas
  que describen sus hechos. Ahora son relativas, como el resto del fixture.
- **Preguntas sobre recolección de residuos en el chat de pachoteayuda.ar**
  (`backend/app/services/public_sources_service.py`,
  `backend/scripts/enable_pachoteayuda_public_sources.py`). El prompt del
  asistente ya prometía responder "cuándo pasa el camión de la basura ·
  reciclado y puntos verdes · dónde tirar pilas, electrónicos, aceite usado o
  neumáticos" (`menu_de_capacidades`) y `mapa_urls_por_tema` ya apuntaba a
  `bolivar.gob.ar/bolivarverde/`, pero el dato no estaba en ninguna de las dos
  fuentes del chat —el corpus del RAG es sólo el HCD y las fuentes públicas en
  vivo cubrían SIBOM, farmacia y autoridades—: la consulta terminaba en la
  derivación al municipio. Se sumó la cuarta tool de fuentes públicas,
  `recoleccion_de_residuos` (residuos gruesos, domiciliarios, barrido, secos y
  especiales, con los teléfonos de las áreas responsables), con filtro opcional
  por tema que resuelve sinónimos del vecino ("el camión de la basura" →
  "Residuos Domiciliarios") priorizando el título de la sección, caché Redis de
  24 h y el mismo contrato de error con la URL oficial que las otras tres. El
  parser conserva los cortes de línea de la grilla (aplanada, "desde las 6am"
  queda pegado al día siguiente) y el script idempotente de fuentes públicas
  agrega el tema a `datos_que_cambian_seguido.temas`, la entrada en
  `herramienta_por_tema` y la instrucción `como_consultar_residuos`. Ver ADR-020.
- **Páginas de recolección de residuos en pachoteayuda.ar**
  (`scripts/generate_pachoteayuda_pages.py`, `sites/pachoteayuda-landing/`).
  `/residuos/` y `/residuos/<slug>/` —una por sección, con el texto completo, el
  contacto del área responsable, `FAQPage` y BreadcrumbList— generadas desde la
  misma página oficial del municipio y sin necesitar el corpus (`--only
  residuos`). El router de la landing suma `PathPrefix(/residuos/)` y el
  `COPY residuos/` del Dockerfile rompe el build si el generador no corrió, como
  los otros dos. La portada (manual) suma la tarjeta que enlaza el hub. Ver
  ADR-020.
- **Suite de integración LLM de calificación por semáforo de iUS**
  (`scripts/test_ius_casos_semaforo.py`, `docs/qa/ius_casos_semaforo.txt`).
  Corre los 15 casos reales de calificación (5 rojo / 5 amarillo / 5 verde) por el
  canal de chat web/PWA (`/ws/chat/{bot_id}` o `/ws/chat/channel/{channel_id}`),
  descubre el bot calificable (acepta los dos schemas de `ius_config`,
  `traffic_light` o `priority.reglas`) y verifica que el agente registre el color
  vía `registrar_calificacion_prospecto` leyendo `clients.color_semaforo`. Reporta
  OK / MISMATCH / SIN_CALIFICACIÓN por caso. El fixture versionado normaliza las
  26 fechas del archivo original a formas relativas: el prompt usa la fecha real
  del sistema y los 5 casos GANABLE estaban fechados en junio 2026, por lo que
  quedaban fuera de la ventana `pocos_dias` y verde era inalcanzable. Además, la
  suite no existía: el único test que tocaba el semáforo era el de plumbing del
  event loop. Informe completo en `docs/IUS_SEMAFORO_INFORME_2026-09-11.md`.
- **Prompt canónico de iUS versionado** (`docs/ius_legal_config.json`). El prompt
  de producción (reglas de calificación en `priority.reglas`, `traffic_light`,
  `flujo`) existía únicamente en la base de datos, sin copia en el repo; se exportó
  con la instrucción de la tool y las 3 decisiones de calificación.

### Cambiado
- **BÖDEN SEED actualiza su propuesta de venta (ajustes del 9 de noviembre)**
  (`backend/scripts/create_velsa_boden_tenants.py`). El agente se presenta como
  Reina, el producto pasa a ser KING F1 Full Shield HR con su bloque de
  beneficios (paquete de resistencias Full Shield HR, producción constante
  hasta 14 meses, frutos XL uniformes, firmes y de larga vida de anaquel,
  adaptabilidad de clima y suelo) y las certificaciones GSSP, SAGARPA,
  SENASICA y COFEPRIS; el saludo de la landing es el texto nuevo del cliente y
  queda prohibido llamar «Don» al productor. Se ofrece como ideal para
  invernadero y adaptable a campo abierto, sin afirmar que no sirve en campo
  abierto. VELSA no cambia. Se aplica re-ejecutando el script idempotente.
- **La pantalla de edición del tenant absorbe la gestión de usuarios y agente**
  (`frontend/src/pages/admin/TenantEdit.tsx`). Se elimina la acción «Gestionar usuarios y
  módulos» del menú de fila de Tenants y la pantalla de detalle
  (`/admin/tenants/:id`, `TenantDetail.tsx`): `/admin/tenants/:id/editar` ahora reúne datos
  generales y marca, agente asignado, grilla de usuarios y zona de peligro. El bloque de
  módulos del tenant se quita de la pantalla: los módulos se administran en el agente.
  Guardar los datos ya no abandona la pantalla: refresca el tenant y muestra un toast; las
  mutaciones de usuarios recargan sólo esa grilla.
- **Los agentes del tenant pasan a una grilla canónica con alta desde la misma pantalla**
  (`TenantEdit.tsx`). El bloque de tarjetas se reemplaza por un `DataTable`
  (`defineTableDTO`, como usuarios y tenants) con columnas Agente / Estado / Tipo de
  negocio, buscador, paginación y acción «Abrir configuración». El toolbar suma «Nuevo
  agente» (`Dialog` con nombre, tipo de negocio, descripción y módulos iniciales); el
  tenant queda fijado por la pantalla y el alta se puede repetir para sumar varios agentes.
- **Reordenamiento del formulario de datos generales del tenant**
  (`TenantEdit.tsx`, `FormField.tsx`). Tagline pasa a la fila de Plan (ocupa las dos
  columnas libres a su derecha) y logos + color principal quedan juntos en la última fila,
  dentro de un bloque con `bg-primary/5` (tinte tenue del primario). `Field` gana
  `reserveHint` —reserva dos líneas de ayuda— y `content-start`, para que los campos de una
  fila queden alineados aunque uno tenga ayuda de varias líneas.
- **Los formularios del admin usan una rejilla canónica de 3 columnas.** El
  detalle/edición del tenant y los diálogos de usuario de su detalle, más los
  formularios de agente y canal, reparten los campos en una sola rejilla: 1
  columna por defecto, 2 desde 28rem de contenedor (`@md`) y 3 desde 42rem
  (`@2xl`). Los campos multilínea (`Textarea`) ocupan 2 columnas y pasan a 3
  cuando quedan solos en su fila. La regla queda documentada como canon visual
  (`devbout-docs/docs/design/DESIGN.md` §9.1) y se implementa con `FormGrid` +
  `Field` en `frontend/src/components/common/FormField.tsx`. El detalle del
  tenant suma un bloque **Datos generales** con la misma rejilla (nombre,
  dominio, estado, plan y marca) y el detalle que abre la grilla
  (`detail.surface`) usa `TenantSummary`, también con la rejilla canónica
  (`DetailEntity` de `@mmanto/devbout-ui` 0.7.0 no aplica las variantes de
  contenedor). Se mantiene `@mmanto/devbout-ui` 0.7.0: los tarballs de 0.7.1 y
  0.7.2 no quedaron descargables en el registry.
- **El backoffice de tenant escala la tipografía con la resolución.** Mientras
  hay un layout privado montado, `frontend-tenant` aplica
  `:root.backoffice { font-size: clamp(1rem, calc(100vw / 192 + 0.625rem), 1.25rem) }`:
  16 px en notebooks chicas, 18 px a 1536 px y 20 px (125% de 16) desde 1920 px.
  Como la UI usa `rem`, también escalan espaciado y sidebar; las páginas
  públicas (Landing/Login/Chat) siguen en 16 px. Las medidas sueltas en `px` del
  backoffice se pasaron a `rem` para no quedar desproporcionadas.
- **BREAKING (operativo): el LLM deja de ser global.** `LLM_PROVIDER` +
  `ANTHROPIC_API_KEY`/`DEEPSEEK_API_KEY` quedan sólo para paths sin tenant
  (bots legacy) y para Ollama. **Sin config de IA propia el agente del tenant no
  responde**: el turno devuelve `message=None` con `metadata.llm_error =
  "not_configured"`, el chat web no envía mensaje, WhatsApp/Telegram no envían
  nada (`{"skipped": true}`) y la voz cierra el WS con error. Tras el deploy
  cada tenant tiene que cargar proveedor + modelo + key. Requiere
  `ENCRYPTION_KEY` en el entorno.
- **El canal de voz ya no tiene LLM gestionado por Deepgram**: se eliminan
  `VOICE_THINK` y `VOICE_FALLBACK_LLM` (y con ellos el tope de 25 000 caracteres
  del prompt). `build_think` arma el endpoint BYO del proveedor del tenant
  (Anthropic nativo para Claude, OpenAI-compatible para DeepSeek/OpenRouter).
- **Se elimina `GET /api/public/llm-info`** (y sus consumidores comentados en
  los `UserMenu` de ambos frontends): ya no hay un proveedor/modelo global que
  informar.
- **`POST /api/bots/validate-ius-config`** ahora exige `bot_id` cuando
  `semantic=true`: el análisis semántico corre con el proveedor de IA del tenant
  dueño del bot (`validate_semantics` recibe un servicio LLM, no un cliente
  Anthropic). `frontend/src/services/iusValidation.service.ts` manda `bot_id`.
- **`frontend-tenant/` migra a Tailwind CSS 4 (CSS-first)** — mismo stack que
  `frontend/`. Se eliminan `tailwind.config.js` y `postcss.config.js`; el build
  usa el plugin `@tailwindcss/vite` y `src/index.css` pasa a `@import
  "tailwindcss"` + `@import "@mmanto/devbout-ui/tailwind.css"` + `tw-animate-css`
  + `shadcn/tailwind.css`, con la escala tipográfica (`--fs-*`/`--fw-*`), la
  paleta de marca y los tokens base-mira en `@theme inline`. Para que el
  contenido de las páginas quede idéntico se restituyen en `@layer base`/`@theme`
  los defaults de v3 que cambiaron en v4: `border-color` gray-200,
  `::placeholder` gray-400, `--shadow-sm` y `cursor: pointer` en botones; el
  único cambio de clase necesario fue `bg-opacity-50` → `bg-black/50` en
  `pages/Users.tsx` (eliminada en v4). Ver ADR-037.

### Corregido
- **Los tenants sin turnos ya no descargan el remote de `appointments`** (ADR-009,
  addendum). Con la estrategia de shares por defecto, el bootstrap de
  `frontend-tenant` precargaba `https://appointments-widgets.intellify.pro`
  (entry + todos los chunks de los widgets) en **cada** página, incluso en la
  landing/login de un tenant que no usa reservas — y ese `await` bloqueaba el
  primer render mientras el remote estaba caído, que es lo que se veía en
  `pachoteayuda.ar` con toda la consola llena de errores CORS. Ahora
  `vite.config.ts` usa `shareStrategy: 'loaded-first'`: el remote se descarga
  sólo cuando se monta un widget `appointment_*` (chat con el módulo de turnos).
- **El build de producción del SPA de tenant salía inválido** (ADR-009, addendum
  2): el chunk de entrada quedaba con referencias a un identificador privado
  (`$m`, de `react-dom/client`) que esbuild había renombrado dentro del chunk de
  shares de `@module-federation/vite`, así que **todas** las rutas (`/login`,
  `/dashboard`, el chat de pachoteayuda) cargaban en blanco con
  `ReferenceError: $m is not defined`. `vite.config.ts` pasa a minificar con
  `terser` (nueva devDependency), que mantiene los nombres entre chunks y deja
  el bundle ejecutable.
- **El flujo del padrón trababa el chat: con la consulta a medio armar, todos
  los mensajes recibían la misma respuesta** (`backend/app/modules/padron_ext.py`).
  Con la recolección de DNI/sexo abierta (`ns["collect"]`), el interceptor
  devolvía "necesito tu DNI y el sexo" para **todos** los turnos siguientes —
  incluso "hola", "gracias" o una consulta distinta, que nunca llegaban al
  LLM. Y con el verificador pendiente (`ns["pending"]`), cualquier texto que no
  fuera un código recibía "escribí el código que se ve en la imagen". Ahora el
  interceptor sólo se queda con el turno si lo puede resolver: para los datos,
  si el texto aporta el DNI o el sexo (o cancela); con el verificador, si es un
  código (los saludos siguen sin gastar el token). Cualquier otro mensaje suelta
  la recolección —el verificador pendiente se conserva— y sigue al LLM, que
  puede volver a pedir lo que falte. **Requiere** rebuild + redeploy del
  servicio `app`.
- **El chat del tenant quedaba mudo con OpenRouter: respuestas 200 OK con
  `content: ""`** (`backend/app/openrouter_service.py`,
  `backend/app/services/tenant_llm_service.py`). OpenRouter rutea cada request
  a un upstream distinto y varios de ellos razonan por default
  (`deepseek-v4-flash` en Venice/GMICloud/Relace): los tokens de razonamiento
  salen del mismo `max_tokens` del turno, así que con el presupuesto agotado la
  respuesta llega vacía, `finish_reason="length"`, sin error. El agente devolvía
  `message=""` y el WebSocket no enviaba nada (tampoco lo logueaba ni lo
  persistía): el usuario veía el chat colgado. Ahora el payload manda
  `reasoning: {"enabled": false}` explícito salvo que el bot tenga
  `llm_thinking` prendido (mismo criterio que `DeepSeekService` con
  `thinking`), reintenta una vez con más presupuesto si igual vuelve vacío y,
  si sigue vacío, levanta `LLMProviderError` para que el canal muestre
  `fallback_message` en vez de quedarse callado. La validación de credenciales
  también rechaza el HTTP 200 con `choices[0].error` (modelo/ruteo inválido se
  detecta al guardar, no en el primer mensaje).
  **Requiere** rebuild + redeploy del servicio `app`.
- **El canal de voz no conectaba con Deepgram Agent**
  (`backend/app/routers/voice_router.py`). El proxy abría el WebSocket del
  cliente, mandaba `meta` y cerraba con 1011
  (`{"type":"error","message":"Se cortó la conexión con el agente de voz"}`)
  porque el handshake hacia `wss://agent.deepgram.com/v1/agent/converse`
  fallaba con `TypeError: create_connection() got an unexpected keyword
  argument 'additional_headers'`: el código usaba la API asyncio de
  `websockets` ≥ 14, pero `requirements.txt` fija `websockets==12.0` (la que
  arrastra uvicorn 0.27). Pasa a `extra_headers`, el nombre de la API legacy
  de 12.x; verificado contra el endpoint real (101 Switching Protocols). La
  app móvil dejaba de reconectar en bucle en cuanto el upstream respondía.
  **Requiere** rebuild + redeploy del servicio `app`.
- **Se desactiva temporalmente el remote de `devbout-appointments` (turnos)**
  (`frontend/vite.config.ts`, `src/modules/chatWidgets.tsx`,
  `src/pages/BotAppointments.tsx`, `src/pages/MfAdminTestPage.tsx`). El remote
  compila con Tailwind 3 y `bundleAllCSS` inyecta su CSS **global** en el
  documento del host; su preflight (reglas **sin `@layer`**) pisa las utilidades
  de Tailwind 4 del host (en capas): `button,…{background-color:transparent}` y
  `button,…{color:inherit}` dejaban **transparentes todos los botones
  primarios** (p. ej. «Nuevo tenant»/«Nuevo usuario» del `DataTable`, que sí
  tienen `bg-primary` en el DOM) mientras la ubicación del toolbar seguía bien.
  Se comentan el plugin `federation`, los lazy imports de `appointments/*` y el
  registry de widgets de chat; la pantalla `/bots/:botId/appointments` ahora
  muestra un aviso («Turnos deshabilitado temporalmente») y los widgets de
  turnos no renderizan. El modulo y su API siguen intactos. Se rehabilita cuando
  el remote deje de emitir preflight (`corePlugins.preflight=false`, ver
  devbout-docs `CHANGELOG`/`SETUP.md` §1.6).
- **La grilla de usuarios del tenant vuelve a mostrar el alta en el toolbar**
  (`frontend/src/pages/admin/TenantDetail.tsx`, `frontend/package.json`).
  `TenantDetail` pasaba el botón «Nuevo usuario» por `toolbarActions`, pero
  `gestion.ar` estaba en `@mmanto/devbout-ui@0.3.0`, que todavía no renderiza ese
  slot: la grilla de `Tenants` mostraba el alta (viene de `entity.create`) y la de
  usuarios no, con lo que las dos pantallas parecían tablas distintas. Ahora se
  usa `^0.4.0`, el botón se declara sin cast y con la `Button`/icono del paquete,
  así ambas grillas heredan el mismo toolbar (búsqueda, alta, masivas, tamaño de
  página y columnas) del `DataTable`.
- **El login y el alta con passkey funcionan en el dominio de cada tenant**
  (`backend/app/routers/tenant_passkey_router.py`, `backend/app/services/oauth_config.py`,
  `backend/app/services/tenant_service.py`). El RP ID de WebAuthn salía de una config global
  de entorno (`WEBAUTHN_RP_ID` / el host de `FRONTEND_URL`), o sea que toda ceremonia
  iniciada en el dominio de un cliente pedía `rp.id = admin.intellify.pro`: el navegador la
  bloqueaba con `SecurityError` —lo que el frontend muestra como *"El navegador bloqueó la
  passkey. Verificá que el sitio use HTTPS y el dominio correcto"*— y no se podía crear ni
  usar ninguna passkey en `pachoteayuda.ar`, `ius.intellify.pro`, `erma.com.ar`, etc.
  (verificado contra la API de prod: las opciones de ceremonia devolvían
  `rp.id = admin.intellify.pro` en una página servida por `pachoteayuda.ar`). Ahora el
  `rp.id` y el origin aceptado se derivan del origen de **la página** de cada ceremonia
  (`Origin`, no el host del API: el dev-server de Vite proxea `/api` con `changeOrigin`), y
  solo se aceptan hosts que sirven una organización —misma resolución `Host → tenant` que
  `GET /api/public/tenants/current`, ahora en `TenantService.get_tenant_by_host`— (`400` si
  no). `WEBAUTHN_RP_ID` desaparece y `WEBAUTHN_ORIGINS` queda como escape de dev (Vite en
  `localhost` con `?tenant=<id>`); `docker-compose.tenants.local.yml` ya no necesita
  configurar el dominio. Además se dejan de montar las rutas de passkeys de
  `devbout_oauth.create_router` (`/api/auth/oauth/passkey/*`): aceptan una config fija —el
  mismo problema— y no tienen cliente. Ver ADR-032 y docs/dev/API.md.
- **Deploy de producción documentado sobre `./stack.prod` y health-wait del `up`
  arreglado**. Los docs (`docs/ops/DEPLOYMENT.md`, `docs/ops/RUNBOOK.md`,
  `docs/dev/MOBILE.md`) y el comentario de `docker-compose.prod.yml` mandaban a
  `./deploy.sh`, un script que ya no existe (borrado en el commit `93c8f0d`): el
  reemplazo real es `git pull && ./stack.prod rebuild`, que carga `.env.prod` y los
  **tres** compose files. Los docs viejos omitían `docker-compose.tenants.prod.yml`,
  que es justamente el que trae los servicios `frontend-tenant` y `landing`: sin él
  ninguna request a `ius.intellify.pro` (ni a los otros hosts de tenant) matchea un
  router de Traefik y el servidor responde 404. Además `./stack.prod up` contaba como
  "no listos" a los contenedores que **tienen** healthcheck (`grep -c '"Health"'`,
  y todos los traen como campo), así que terminaba siempre en "Timeout esperando
  healthy" con el stack perfecto — un up sano se reportaba como fallido y llevaba a
  repetir deploys. Ahora cuenta sólo los `starting`/`unhealthy` o en estado
  `exited`/`restarting`, y el mensaje de timeout dice cuántos contenedores faltan.
- **El paso de régimen de seguridad social del árbol de iUS no distinguía IMSS de
  ISSSTE** (`docs/ius_legal_config.json`, `docs/IUS_ARBOL_DECISION.md`,
  `docs/IUS_ARBOL_DECISION.html`, `scripts/build_ius_arbol_decision.py`,
  `backend/app/services/ius_validator.py`). El paso 4 llevaba una sola salida
  (`siguiente: plazo`): el árbol lo documentaba como un sí/no sobre "tener o no
  tener seguridad social" y las dos instituciones quedaban colapsadas en el mismo
  nodo, aunque su tratamiento es independiente —IMSS → LFT, Apartado A, 60 días
  naturales; ISSSTE → LFTSE, Apartado B, 120 días naturales—. Ahora el paso declara
  `ramas` (una por cada valor de `institucion`: IMSS, ISSSTE y sin registro) con la
  particularidad legal de cada camino, se dibujan como aristas etiquetadas en el
  diagrama y se listan en la tabla de pasos; el generador las renderiza y el
  validador falla si un paso que discrimina por una variable no declara rama para
  alguno de sus valores admitidos, si un `goto` no resuelve o si falta la banda de
  plazos del régimen. El bloque `plazos_legales` suma la banda `sin_registro`
  (informal: 2 meses del Art. 518 LFT, la falta de registro no suspende el plazo),
  que se documenta como tercera fila de la tabla de plazos. El copy del flow deja de
  asumir un plazo único de 2 meses: `validacion_institucion` pregunta explícitamente
  en cuál de las dos instituciones estuvo registrado y `advertencia_plazo` /
  `advertencia_plazo_vencido` nombran los dos plazos. Ver ADR-024.
- **El conteo de reglas estaba hardcodeado en el prompt de iUS**
  (`docs/ius_legal_config.json`). `registro_automatico_calificacion` declaraba
  "25 reglas" sobre un array que ya tenía 27 (32 tras este cambio): el número se
  sacó del texto y la instrucción ahora remite a `priority.reglas` ("la más
  específica tiene precedencia"), para que no vuelva a desactualizarse.
- **El template trataba el convenio de conciliación como cierre del plazo**
  (`docs/ius_system_prompt.json`). `qualification.paso_3_viabilidad.caso_inviable`
  listaba "celebró un convenio ante el Centro de Conciliación aunque no esté
  conforme con el monto" como caso inviable, cuando la solicitud de conciliación
  **interrumpe** el plazo y éste se retoma al día siguiente de la Constancia de No
  Conciliación. Ahora el caso inviable es el convenio con el plazo posterior ya
  vencido, y `config` del template declara los plazos en días naturales (IMSS 60,
  ISSSTE 120) con la misma regla de interrupción del canónico.
- **El chat de pachoteayuda no cierra la respuesta con el enlace oficial**
  (`backend/app/services/public_sources_service.py`,
  `backend/scripts/enable_pachoteayuda_public_sources.py`). Reportado por el
  cliente: ante una consulta por el horario de recolección que el asistente ya
  había contestado con la grilla, cerraba con "Si querés consultar los horarios
  por tu zona o barrio puntual, podés llamar a Espacios Públicos o ver la grilla
  completa en https://www.bolivar.gob.ar/bolivarverde/" — el vecino salía del
  chat con la pregunta resuelta. El enlace estaba pedido en el propio contexto
  del turno: las descripciones de las tools decían "Devolvé siempre el enlace
  oficial" y las instrucciones del prompt (`como_consultar_residuos`,
  `como_consultar_en_vivo`) pedían responder "con … el enlace oficial que
  devuelva". Ahora hay una sola regla —`REGLA_DE_ENLACES`, el mismo texto en las
  cuatro descripciones de tools y en el bloque nuevo
  `ius_config.regla_de_enlaces`—: el enlace va sólo si el vecino lo pide o
  pregunta por la fuente, si la tool no pudo responder, o si es la fuente del
  texto que el asistente cita (el texto de una norma). La derivación al sitio
  oficial cuando el chat no tiene el dato queda intacta, igual que el teléfono
  del área para un barrio puntual. Medido con el modelo de producción
  (`deepseek-v4-flash`) y el prompt reconstruido, 3 corridas por pregunta: las
  dos consultas de residuos cerraban con el enlace 6/6 y ahora 0/6, y la
  consulta por el texto de la ordenanza 2459 sigue trayendo el enlace de SIBOM.
  Ver ADR-021.
- **El agente consulta la grilla de residuos aunque el corpus hable del tema**
  (`backend/scripts/enable_pachoteayuda_public_sources.py`). Verificado en el
  chat de producción: ante "¿dónde llevo el aceite de cocina usado y las
  pilas?" el asistente respondió sin consultar la fuente (cero claves nuevas en
  la caché de Redis) y mandó el aceite usado a los "puntos verdes", cuando la
  grilla oficial lo recibe en la Escuela Nº 501. El corpus del HCD tiene anexos
  de presupuesto que describen el servicio de recolección, así que el modelo
  cree que ya tiene el dato — el mismo modo de falla que ADR-018 documentó con
  SIBOM. Ahora la instrucción y la descripción de la tool aclaran que los días,
  horarios y puntos de recepción vigentes NO están en la base ni se deducen de
  las normas, y los temas entran desglosados con las palabras del vecino
  ("residuos especiales (pilas, electrónicos, aceite usado, neumáticos)",
  "puntos verdes y separación de residuos secos"). Medido en el chat, con la
  caché vaciada antes de cada turno: los tres casos probados (residuos gruesos
  por zona, aceite usado y pilas, horario de la basura) llamaron a la tool
  (clave `public_sources:v1:residuos:*` nueva) y respondieron con la grilla y el
  enlace oficial.
- **El build de producción de `frontend` y `frontend-tenant` ya no muere con
  `npm error Exit handler never called!`**. No era el código ni el lockfile:
  es el bug de npm 10.x/11.x en `agent-base` (npm/cli#9386). npm abre 15
  conexiones (`maxsockets`) y encola el resto; cuando una conexión contra
  `registry.npmjs.org` falla (timeout intermitente del VPS), las encoladas
  nunca arrancan, sus promesas no se resuelven y npm se queda sin event loop:
  muere con ese mensaje genérico y sin imprimir el `ETIMEDOUT` real. Ahora los
  dos Dockerfiles corren `npm ci --maxsockets 1000 --no-audit --no-fund` con
  `NPM_CONFIG_FETCH_RETRIES=5`, así un fallo de red del server se ve como
  `ETIMEDOUT`/`ENOTFOUND` en el log del build en vez de ese error opaco.
  Reproducido con `node:22-alpine` (npm 10.9.9) contra un registry
  inalcanzable: con `maxsockets` default aparece exactamente
  `Exit handler never called!`; con `--maxsockets 1000` el mismo build falla
  mostrando `connect ETIMEDOUT` sobre el tarball real.
- **`app` ya no corta el build en `apt-get` por un fetch fallido**. `apt-get`
  sale con `exit code: 100` ante cualquier error de descarga y Docker sólo
  muestra el `/bin/sh -c apt-get …`: el motivo real (falla de DNS, reloj
  desfasado, disco lleno) queda en las líneas `E:` de arriba. El Dockerfile de
  `backend/` ahora corre `apt-get -o Acquire::Retries=5` (el default de apt es
  cero reintentos). Diagnóstico en `docs/ops/DEPLOYMENT.md`.

### Cambiado
- **Nuevo logotipo del panel: «Intellify»** (antes «Gestiona/GESTIONA»). La
  marca pasa a una utilidad `brand-logo` (`frontend/src/index.css`): Cormorant
  Garamond itálica de 33px, peso 372 y color `#546e87`; la familia se carga en
  `frontend/index.html` desde Google Fonts (sólo itálica 400, la cara más
  cercana al peso pedido). Se aplica en la landing sin sesión
  (`components/layout/Navbar.tsx`), el sidebar de «Clásico»
  (`templates/default/AppSidebar.tsx`) y el de «Kero» (`templates/kero/Sidebar.tsx`,
  desktop y drawer), con «I» cuando el sidebar está colapsado. En «Clásico» el
  logotipo queda centrado horizontalmente en el ancho del sidebar (expandido y
  colapsado), igual que en «Kero».
- **Tema por defecto: preset Cian, títulos «Más grande» y barra de menú en Página**
  (`frontend/`). `DEFAULT_SELECTION` (nuevo `lib/theme-presets/selection.ts`)
  define lo que ve un navegador sin elección guardada: preset **Cian**
  (`b1tNnABoO`), bloque «Barra de menú» con tono **Página** y títulos en
  **Más grande** (`xl`). No se persiste, así un cambio futuro del default sigue
  llegando; `bootstrapThemePreset()` reconstruye el payload desde la selección
  (y migra los payloads viejos con `code: null`, marcados ahora con
  `version: 2`) para que el primer paint ya salga con el default. La tarjeta
  «Predeterminado» de Apariencia pasa a llamarse **Base** (es el tema base, no
  el default) y «Restablecer» borra `localStorage['theme-preset']` y vuelve al
  default (`reset`/`isDefault` nuevos en `useThemePreset()`).
- **Selección de template movida a Ajustes y «Clásico» como default**
  (`frontend/`). El selector «Diseño» deja de vivir en el dropdown del usuario
  (`components/layout/UserMenu.tsx` y `templates/default/NavUser.tsx`) y pasa a
  una tarjeta en Ajustes (`pages/Settings.tsx`, visible para todo usuario
  autenticado), junto a «Vistas de entidad». Se elimina
  `components/layout/TemplatePicker.tsx`. El template por defecto pasa de
  «Kero» a «Clásico» en `context/TemplateContext.tsx`; en `frontend-tenant/`
  el default de `resolveTemplateId` también pasa a «Clásico» (la selección ya
  vivía en Ajustes › Marca).
- **Los listados de Planes y Agentes usan la grilla declarativa como Tenants**
  (`frontend/src/pages/admin/Plans.tsx`, `frontend/src/pages/Bots.tsx`,
  `frontend/src/hooks/useBots.ts`). Ambas pantallas pasan de tarjetas propias a
  `DataTable` + `defineTableDTO` de `@mmanto/devbout-ui`: buscador, visibilidad
  de columnas, tamaño de página y paginación del paquete; la cabecera (título +
  contador) va en `dto.header` y la `onDataChange` mantiene la grilla
  controlada. **Planes** además reemplaza el modal propio por `defineEntity`:
  el schema (nombre, descripción, monto, periodicidad) alimenta alta y edición
  (superficie del paquete) y el borrado pasa por la confirmación del componente.
  **Agentes** conserva su diálogo de alta (tenant + multi-selección de módulos,
  que el schema no cubre) expuesto en `toolbarActions`; la fila muestra nombre
  (link a `/bots/:id`), estado con chip, tenant, tipo de negocio y métricas, y
  trae la lista completa (`limit=100`) para que pagine la grilla. Se elimina
  `useBots` (quedó sin uso).
- **Apariencia se movió dentro de Ajustes** (`frontend/src/pages/Settings.tsx`,
  `frontend/src/pages/Apariencia.tsx`, `App.tsx`, `config/navLinks.tsx`,
  `templates/default/NavUser.tsx`). Se eliminó la pantalla independiente
  `/apariencia`, el link del sidebar y el ítem del menú de usuario; la sección
  se renderiza dentro de `/settings` (solo `super_admin`, como antes). Se
  actualizaron `docs/design/SCREENS.md` y `DESIGN.md`.
- **La cabecera de las grillas pasa a `dto.header`** (`Tenants.tsx`,
  `TenantDetail.tsx`). El título/métricas ya no se renderiza con un
  `PageHeader` fuera del `DataTable`: ahora va en el slot `header` del
  componente, así respeta su layout (`pt-4` + toolbar + tabla + paginación) como
  en `devbout-ui/base`. El toolbar ya renderizaba los cinco grupos con las
  primitivas del paquete.
- **Build del stack mucho más rápido y liviano** (`backend/Dockerfile`,
  `frontend/Dockerfile`, `frontend-tenant/Dockerfile`, `.dockerignore`,
  `docker-compose.dev.yml`, `Makefile`; ADR-036). La imagen `app` pasa de
  **11.8 GB a 2.77 GB** (dev; prod ~3.7 GB con el modelo) porque
  `sentence-transformers` ya no arrastra
  `torch+cu132`/`nvidia-*`: se instala `torch` CPU desde el índice de
  PyTorch antes de `requirements.txt`. El backend ya **no hace `apt-get`**
  (wheels + `devbout-oauth` desde tarball de GitHub; healthcheck con Python),
  así que el build no depende de `deb.debian.org`. Se vendorizan los wheels
  `numpy-1.26.4` (por `langchain==0.1.4` con `numpy<2`) y
  `chroma_hnswlib-0.7.3` cp313-linux-x86_64 (`backend/vendor/`): ninguno tiene
  wheel cp313 en PyPI y compilarlos requiere g++/meson (que no está en
  `python:3.13-slim`), por lo que un build limpio fallaba en
  `requirements.txt`. Se agregan cache mounts de
  BuildKit para pip/npm (npm compartido entre los dos frontends), `.dockerignore` por
  servicio (backend sin tests/datos/secretos; `frontend-tenant` sin `android/`,
  `dist-*`, `www/` ni `tenant-assets/`), etapas `deps`/`dev`/`prod` en el
  backend (dev no hace `COPY . .` ni bakea el modelo; prod bakea con timeout
  180 s) y `COMPOSE_BAKE=true` en `make build`/`rebuild`. En dev, el modelo de
  embeddings se descarga al primer uso y se cachea en el volumen `hf_cache`.
  Verificado: build de dev del backend ~3 s en caliente (1.5 s tras tocar
  código), build completo en caliente ~3 s, cambio real de `frontend-tenant`
  ~17 s. Para diagnosticar DNS del daemon antes de buildear: `make net-check`.
  Si el contenedor de build no resuelve (DNS del daemon roto), `make build` /
  `prod-build` caen solos a `docker build --network=host`
  (`BUILD_NETWORK=auto`, scripts/net-check.sh + scripts/build-host.sh); también
  se puede forzar con `make build-host` / `make prod-build-host`.
- **El stack se maneja con `make` en vez de `./stack.dev` / `./stack.prod`**
  (`Makefile`, `scripts/{preflight,status,clean,android-build}.sh`). Se eliminaron
  los symlinks `stack.*` y los scripts interactivos `scripts/stack-{dev,prod}.sh`.
  `make` (o `make help`) es ahora la entrada única: desarrollo en targets sin
  prefijo (`up`, `down`, `reset`, `restart`, `rebuild`, `build`, `logs`, `ps`, `status`,
  `shell`, `test`, `config`, `clean`, `build-android`) y producción con `prod-*`
  (`prod-up`, `prod-rebuild`, `prod-status`, `prod-clean`, …), como en
  `cms-saas`/`gestion360`. La lógica no trivial vive en helpers no interactivos
  bajo `scripts/`; el build Android quedó unificado para dev y prod
  (`make build-android` / `make prod-build-android`).
- **«Gestionar usuarios y módulos» usa el `DataTable` del paquete**: la grilla de usuarios
  pasa de la tabla propia a `defineTableDTO` + `DataTable` (`@mmanto/devbout-ui`, como la
  lista de tenants) — buscador, columnas visibles y menú de acciones de fila
  (Editar / Habilitar-deshabilitar / Eliminar, con la confirmación del paquete) —; el alta y
  la edición siguen en los diálogos propios, con el botón «+ Nuevo usuario» en el **toolbar
  de la grilla** (slot `toolbarActions`, al lado del buscador tras la barra separadora), y el
  bloque «Agente» se reemplaza por el selector de módulos del tenant. La **zona de peligro
  arranca oculta**, con un botón «Mostrar»/«Ocultar».
- **Rediseño de «Gestionar usuarios y módulos» (`/admin/tenants/:id`)** con el diseño de
  los formularios del tenant: la pantalla deja las utilidades grises (`bg-white`,
  `text-gray-900`, `border-gray-300`, que en modo oscuro quedaban ilegibles) y pasa a
  tokens; las secciones van planas, sin tarjetas contenedoras y sin título (los bloques del
  tenant —dominio, estado, marca— se identifican sólo por la etiqueta de cada campo) y los
  alta/edición de usuario van en un `Dialog` con los campos en filas de dos
  (`Input`/`Select`, label arriba, pie cancelar/enviar a la derecha) —la misma receta que
  los formularios de entidad del paquete (`@container` + `@md:grid-cols-2`)—, la tabla de
  usuarios usa el `Table` del sistema y los estados/pendientes pasan
  a `Badge`. Se agrega además el rol `broker` (válido en el backend, `UserRole` en
  `app/models/tenant.py`) al tipo `TenantUserRole` y a las opciones del formulario: antes
  se mostraba como «Usuario» y no se podía elegir. Ver `docs/design/DESIGN.md`.
- **La marca del tenant se edita en `/admin/tenants/:id/editar`** (nueva pantalla
  `TenantEdit`): los logos (con el uploader de la app), el color principal y la tagline se
  movieron desde «Gestionar usuarios y módulos», que ahora es sólo usuarios, módulos del
  agente y zona de peligro. La edición del tenant pasa a ser pantalla propia
  (`edit.href` del DTO) en lugar del formulario del paquete, porque el schema del paquete no
  puede renderizar el uploader de logos; el alta sigue con el formulario del paquete. El
  `PATCH` reenvía las claves de `branding` que la pantalla no edita (`logo_url` legacy,
  `sidebar_visible`, `industry`) porque el backend reemplaza el dict completo.
- **El detalle del agente y la navegación del admin se derivan del manifiesto de módulos**:
  los botones de módulo (`Turnos`, `Documentos`) salen de los `bot_tabs` declarados por
  cada módulo, así que `lead_funnel` —cuya interfaz es el chat— ya no muestra el botón
  "Configurar", y los widgets de chat que no estén registrados dejan de renderizar en vez
  de romper. WhatsApp y Telegram comparten ahora el turno del agente (mismo RAG, mismas
  herramientas de calificación; suman las fuentes públicas si el bot las tiene
  configuradas) — ver ADR-028.
- **Rediseño del template «Clásico» del admin (`frontend/`)** según el sistema de
  diseño de `devbout-ui/base` (estilo shadcn *base-mira*). El template `default`
  pasa de navbar+sidebar navy propio a un shell con sidebar colapsable a iconos
  (16rem ↔ 3rem, cookie `sidebar_state`), header de `h-16` con breadcrumb y
  contenido en un inset sobre `bg-background`; se elimina el chrome de tarjeta
  hardcodeado (`rounded-[1.4rem] shadow-[…] p-6 sm:p-8`) de 14 páginas. Para eso
  el frontend migra a **Tailwind CSS 4 (CSS-first)**: se borran
  `tailwind.config.js` y `postcss.config.js`, entra `@tailwindcss/vite` y todos
  los tokens viven en `src/index.css` (`@theme inline` + `:root`/`.dark` en
  oklch, `--radius: 0.625rem`). Se portan las primitivas de base
  (`src/components/ui/*`: sidebar, dialog, sheet, select, dropdown-menu, badge,
  table-adjacent, tooltip, etc.) y las compartidas de
  `src/components/common/*` (Button con variantes/tamaños de caja, Card, Table,
  PageHeader, Alert, EmptyState, Spinner, Toast) se reescriben con esos tokens.
  `ButtonProps` conserva los alias `primary`/`danger` y `md` porque es contrato
  del remoto Module Federation `appointments`. Se elimina el eje de acento por
  template (`styles/accentTheme.ts`, `hooks/useAccentTheme.ts`) y el
  `SidebarContext` propio (`context/SidebarContext.tsx`, `hooks/useSidebar.ts`,
  `types/sidebar.types.ts`, `components/layout/Sidebar.tsx`). Ver
  `docs/design/DESIGN.md`.
- **Sistema de temas con pantalla `Apariencia` (`/apariencia`)**. Nuevo catálogo
  de 9 presets vendoreado (`src/lib/theme-presets/*`, generado con
  `scripts/generate-theme-presets.mjs`), más selector de **modo de color**
  (Claro / Oscuro / Sistema, que sigue la preferencia del SO; la clase `.dark`
  va en `<html>` y la tecla `d` sigue alternando), tonos de bloque y tamaño de
  títulos. La elección se persiste en `localStorage['theme-preset']` /
  `['gestionar-theme']` y se aplica **antes del primer render**
  (`bootstrapThemePreset()`/`bootstrapColorScheme()` en `src/main.tsx`),
  emitiendo CSS `html:root` / `html:root.dark`. Es global a toda la app (afecta
  también a `kero` y a las páginas públicas).
- **El listado de tenants pasó de tarjetas a la grilla de `@mmanto/devbout-ui`**
  (`frontend/src/pages/admin/Tenants.tsx`). La pantalla usa el `DataTable`
  declarativo del paquete: buscador por nombre, orden, selector de columnas y
  paginación, y la navegación a la pantalla de gestión usa el adapter de router
  (`EntityNavigateProvider` con el `navigate` de react-router). Las columnas muestran lo mismo que las
  tarjetas (tenant, dominio, estado) y el estado pasó a chips con tokens
  semánticos (`--success`/`--warning`/`--destructive`). El paquete se consume desde
  npm (Apache-2.0) y sus clases se escanean con
  `@import "@mmanto/devbout-ui/tailwind.css"` en `frontend/src/index.css`.
- **`@mmanto/devbout-ui` 0.3.0: entidad declarativa por schema** (ver
  `docs/design/DESIGN.md` y el README del paquete). El paquete reemplaza
  `CreateDTO`/`EditDTO`/`DetailDTO` por una sola declaración por entidad —
  `defineEntity({ schema, ... })` sobre `TableDTO.entity`: el schema (campos +
  labels, JSON puro) define el alta, la edición **y el detalle** de una vez (el
  cuerpo del detalle se deriva de los mismos campos, con `display: "badge"` para los
  `select` y label de la opción para el plan; `detail.sections`/`detail.surface` son
  el escape hatch). Suma validación en el paquete (`required`, `minLength`,
  `maxLength`, `pattern`, `min`, `max`) y `EntityViewProvider` acepta
  `locale`/`dateFormat`/`numberFormat` (acá `locale="es-AR"`). La superficie global
  (panel lateral / modal / página) se elige en **Ajustes › Vistas de entidad**
  (`frontend/src/pages/Settings.tsx`) y el `EntityViewProvider` vive en la raíz
  (`frontend/src/App.tsx`). La entidad tenant migró a este schema: el alta salió del
  modal propio de la página y ahora la grilla deriva alta/edición/detalle de una sola
  declaración, con `onSubmit` contra la API (`POST`/`PATCH /api/admin/tenants`) y
  refetch silencioso; el botón de alta queda al lado del buscador (barra del
  componente), los checks de fila ocultos (`selectable: false`), `Badge` del paquete
  como chip de estado y una `rowAction` «Gestionar usuarios y módulos» a
  `/admin/tenants/:id`. Requiere `npm install @mmanto/devbout-ui@^0.3.0` en
  `frontend/`.
- **Colapso de contenedores por-tenant a 2 compartidos** (breaking infra, ver
  ADR-027). Los 13 contenedores `frontend-tenant-<slug>` + `landing-<slug>` pasan
  a un único `frontend-tenant` (SPA de todos, tenant resuelto por Host contra
  `tenants.domain` vía `GET /api/public/tenants/current`) y un único `landing`
  (todas las landings, sitio elegido por `map $http_host $landing_root` en
  `sites/nginx.conf`). El flag `statsTwoColsMobile` se mueve a la columna
  `tenants.settings` (JSONB, migración `20261008_0000_add_tenant_settings.py`) y
  el favicon PWA por tenant lo sirve nginx (`map $http_host $tenant_icon_slug`).
  Alta de un tenant = crear el tenant con `domain` + labels Traefik (no un
  contenedor). **Requiere** migración + `scripts/backfill_tenant_domains.py`
  antes de levantar (ver `docs/ops/DEPLOYMENT.md`).
- **Regla verde `verde_cinco_condiciones` relajada por la definición D1**
  (`docs/ius_legal_config.json`). Se quitó el filtro estricto `copia_contrato: "si"` y se
  reemplazó por `documentacion: "con_documentacion"`: basta acreditar la relación laboral
  por cualquier medio (contrato, nombramiento, Formato Único de Personal, recibos, oficios,
  alta IMSS/ISSSTE). El texto aclara que la copia ilegible/parcial cuenta y que las
  prestaciones desglosadas en nómina cuentan. `renuncia_con_promesa_liquidacion_incumplida`
  aclara lo mismo en su texto (D1b).
- **`issste_mas_de_120_dias` desmarcada de validación legal (D4)**
  (`docs/ius_legal_config.json`). La definición confirma 4 meses = 120 días naturales con
  interrupción por conciliación, así que se quitó `pendiente_validacion_legal: true`.
- **Fixture del semáforo: fechas D3 de los casos 7 y 9** (`docs/qa/ius_casos_semaforo.txt`).
  Samsung (AMARILLO 2) explicita desvinculación de 0 días (entrega del Aviso hoy); José
  (AMARILLO 4) explicita rompimiento real de 35 días, no el COVID.
- **`interinato_complejo_issste` acotada a interinatos de plaza vacante** (`docs/ius_legal_config.json`).
  La regla amarilla declara "inició cubriendo el interinato de una plaza que quedó vacante",
  pero el modelo la aplicaba a contrataciones directas como eventual/temporal (ej. la
  trabajadora social de la Alcaldía con nombramientos mensuales renovados). Se agregó "NO
  aplica a contratación directa como eventual o temporal" al texto y a la condición.
- **Fixture del semáforo: aclaraciones D1/D3 de los casos 11 y 15** (`docs/qa/ius_casos_semaforo.txt`).
  PGR→PROVICTIMA (VERDE 1) explicita que sus funciones eran operativas y de atención a
  usuarios, sin mando (no de confianza); la trabajadora social (VERDE 5) explicita que la
  desvinculación fue el día del aviso de no renovación (hace 4 días) y que la vacación corre
  por separado.
- **Mandato de registro de calificación reforzado** (`docs/ius_legal_config.json`). Para
  reducir los casos en que el modelo responde sin registrar el color: la acción de `forbidden`
  que prohibía "clasificar" ahora aclara que se refiere a la respuesta al usuario (no al
  registro interno), y `registro_automatico_calificacion` agrega que el registro es OBLIGATORIO,
  que una fecha relativa alcanza para computar el plazo y que no hay que bloquear la calificación
  por un dato puntual.
- **`identity` → `agent_identity` en el prompt canónico de iUS**
  (`docs/ius_legal_config.json`). El runtime lee
  `agent_identity.{nombre,rol,presentacion}` y el validador del panel lo exige:
  con la clave vieja el prompt efectivo caía al fallback genérico ("Eres un
  asistente virtual de este negocio.") y el panel reportaba la config como
  inválida. El saludo (`presentacion`) queda idéntico al texto de `flow[0].msg`.
- **Unificación del vocabulario de variables del semáforo de iUS**
  (`docs/ius_legal_config.json`). Las 27 reglas filtraban por
  `tiempo_desvinculacion` y `antiguedad_laboral`, variables que ningún nodo del
  `flow` escribía —el flujo captura `tiempo_transcurrido` y `periodo_trabajado`—,
  así que eran imposibles de cumplir. El rename se aplicó en todo
  `priority.reglas` y los valores `institucion: sin_institucion` pasaron a
  `ninguna`, que es el que declara `state_vars`.
- **`validacion_urgencia` captura la fecha exacta de desvinculación**
  (`docs/ius_legal_config.json`). El nodo era un menú de 4 bandas que nunca
  producía `seis_siete_semanas` (42-49 días) ni `catorce_quince_semanas` (98-105),
  justo las bandas de las 6 reglas amarillas de ventana. Ahora pide la fecha del
  último día de trabajo y rutea por días naturales según la institución
  (IMSS/ISSSTE), con la pregunta de conciliación y su Constancia.
- **El trigger de pensión ya no es terminal** (`docs/ius_legal_config.json`).
  `manejo_tema_pensionario` cortaba la conversación (`terminal: true`) y el árbol
  trata la pensión como un tipo de asunto más: el trigger pasa a no terminal y el
  nodo suma la opción de que un especialista lo revise.
- **Promoción de los primeros cuatro meses en la página privada del Programa de
  Abogados Fundadores** (`sites/ius-landing/fundadores.html`,
  `sites/ius-landing/fundadores-pago.html`). La página de registro fundador —se
  comparte por URL (`https://ius.intellify.pro/fundadores.html`), no se enlaza
  desde ninguna página de la landing y va con `noindex, nofollow`— prometía "30
  días gratis" sin mencionar ningún período bonificado. Ahora el mensaje es el de
  la campaña: **primer mes gratis y los 3 meses siguientes bonificados con
  descuento de Fundador**, con la tarifa congelada de $699 MXN/mes **desde el mes
  5** (antes decía "a partir del segundo mes", que contradecía los meses
  bonificados). Se sumó la tarjeta "3 meses bonificados con descuento" al pitch,
  se corrigieron el subtítulo de la tarjeta de registro y el `meta description`, y
  la caja del plan de la página de pago pasó de una fila "Próximos meses" a tres
  (mes 1 / meses 2-4 / desde el mes 5) más la aclaración en la letra chica. El
  **importe** del descuento no se escribe en las páginas: lo define el plan de
  suscripción de Mercado Pago (el link sigue siendo el placeholder
  `REEMPLAZAR-LINK-FUNDADORES`), así que ese plan tiene que replicar la misma
  escalera — mes 1 $0, meses 2-4 con descuento, desde el mes 5 $699 MXN/mes.
- **La calificación por semáforo necesita instrucción explícita de la tool en el
  prompt** (`docs/ius_legal_config.json`, `docs/ius_system_prompt.json`). Con
  DeepSeek/Claude, la descripción del schema de `registrar_calificacion_prospecto`
  no alcanzaba: el modelo respondía con orientación o se negaba a "clasificar"
  (la sección `restrictions`/`forbidden` le prohíbe dar conclusiones jurídicas), y
  el color no se registraba en 12 de 15 casos. Se agregó `registro_automatico_calificacion`
  (cuándo, cómo y la aclaración de que el registro es interno, no una conclusión
  hacia el usuario), un paso en `HOW_TO_USE.orden_de_ejecucion`, una regla más en
  `rules` y la precedencia "si aplica una regla ROJO, no recalificar". Medido:
  3/15 → 9/15 (rojo 5/5). El arnés no cambia el orden de evaluación de las reglas
  de color: el procedimiento explícito que se probó no mejoró el total (9/15) y se
  descartó.
- **Reglas de calificación ajustadas** (`docs/ius_legal_config.json`, 27 reglas):
  terminación por embarazo u otra condición protegida → verde sin corte por plazo
  (`embarazo_discriminacion`); `personal_confianza_sector_publico` se evalúa por
  las funciones reales y no por la etiqueta del nombramiento;
  `renuncia_voluntaria_firmada` no aplica cuando hubo promesa de liquidación
  incumplida o retractación documentada
  (`renuncia_con_promesa_liquidacion_incumplida`, verde). Pendiente de validación
  del equipo legal del cliente: las definiciones abiertas de la corrida (6 casos)
  quedaron desglosadas para el abogado de referencia en
  `docs/qa/IUS_CONSULTA_ABOGADO_SEMAFORO.md`, con el texto de prueba, los fragmentos
  que hacen fallar cada caso y la corrección propuesta. El mismo documento tiene
  versión interactiva en HTML (tema claro, `docs/qa/IUS_CONSULTA_ABOGADO_SEMAFORO.html`):
  los nueve `Definición` son campos de respuesta, con guardado local, descarga de las
  respuestas en `.md` e impresión; se genera con
  `scripts/build_ius_consulta_abogado.py`.
- **Páginas de normas del HCD y de trámites municipales en pachoteayuda.ar**
  (`scripts/generate_pachoteayuda_pages.py`,
  `sites/pachoteayuda-landing/`). El dominio servía una sola URL de 80 palabras
  y todo el contenido real (las ~3.800 normas del HCD, las fuentes públicas en
  vivo) vivía detrás del WebSocket del chat: para un buscador el sitio era una
  página de marca. El generador —stdlib, sin dependencias— arma desde el mismo
  corpus JSONL que indexa el RAG (ver ADR-016) una página por norma
  (`/normas/<sección>/<año>/<slug>/`, con el texto completo, la fecha y el enlace
  al PDF oficial en `hcdbolivar.gob.ar`), más índices por sección y año, el hub
  `/normas/`, los 9 trámites de la Guía de Trámites del municipio en `/tramites/`
  (requisitos citados y enlace oficial) y el `sitemap.xml` con las 3.642 URLs.
  Datos estructurados por tipo (`Legislation` + `BreadcrumbList` en las normas,
  `FAQPage` en los trámites) y CTA al chat en todas. Las ~300 normas sin texto
  digitalizado se publican igual pero con `noindex, follow` y fuera del sitemap.
  Las páginas generadas no se versionan: se regeneran antes del build (paso en
  `docs/ops/DEPLOYMENT.md`). Requiere rebuild + redeploy de
  `landing-pachoteayuda`. Ver ADR-019.
- **SEO técnico de la landing de pachoteayuda.ar**
  (`sites/pachoteayuda-landing/`). `robots.txt` propio (el SPA del tenant
  respondía `200 text/html` en `/robots.txt`, así que el archivo no existía para
  Google), `sitemap.xml`, favicons, `og-image.png` 1200×630 con Open Graph y
  Twitter Card (el link compartido por WhatsApp no mostraba imagen), JSON-LD
  `Organization` + `FAQPage`, una sección visible de preguntas frecuentes —cuyas
  respuestas son exactamente las del JSON-LD— y otra de "Qué podés consultar"
  que enlaza `/tramites/` y `/normas/`. Las cinco imágenes que estaban embebidas
  en base64 pasaron a `.webp` en `/landing/` con `width`/`height`, `loading` y
  `fetchpriority`. El router de la landing suma `/robots.txt`, `/sitemap.xml`,
  `/landing/`, `/normas/` y `/tramites/`.
- **Base de conocimiento de normas del HCD de Bolívar para el chat de
  pachoteayuda.ar.** El bot del chat de la landing (`bot_7b6946dceb98`, canal
  `channel_96ad03bc1a1d`) puede responder con el texto completo de las ~3.800
  normas municipales (ordenanzas, decretos, resoluciones y comunicaciones,
  1965–2026) en lugar de hacerlo con información genérica: la grilla de
  `hcdbolivar.gob.ar` es sólo título + enlace y el contenido real está en los
  PDFs enlazados. Pipeline de dos pasos, idempotente y resumible:
  `scripts/fetch_bolivar_normas.py` (máquina de trabajo: descarga los PDFs
  —el sitio está detrás de un desafío JS anti-bot, de ahí la cookie
  `wssplashchk`— y arma un corpus JSONL con el texto extraído vía poppler, con
  OCR de tesseract para las escaneadas, descartando cada PDF al extraerlo) y
  `backend/scripts/index_bolivar_normas.py` (dentro del contenedor `app`:
  indexa el corpus en ChromaDB scoped al bot, un documento por norma
  —**57.840 chunks** en total— con chunking 700/120 y la identidad de la norma
  repetida al frente de cada chunk, más metadata de número, sección, fecha y
  enlace oficial; `--purge` para re-indexar de cero y `--rag-results` para fijar
  `rag_results_count` del bot). Del corpus quedan ~300 normas escaneadas sin
  texto extraíble: se indexan como ficha con título, fecha y enlace.
  Procedimiento completo en `docs/ops/RUNBOOK.md`.
- **La fuente de cada fragmento va en el contexto RAG**
  (`RAGService.get_context`, `backend/app/rag_service.py`). Cada chunk del
  contexto va encabezado por `[título · número · sección · fecha · enlace]`
  (sólo los campos presentes en la metadata del documento), así el modelo cita
  la norma y el enlace exactos en vez de parafrasear el contenido. Aplica a
  cualquier documento subido con metadata, no sólo al corpus del HCD.
- **Búsqueda RAG por número de norma** (`RAGService.search`,
  `backend/app/rag_service.py`). Cuando la consulta cita un identificador
  (`3142/2026`, `3142/26`), esos documentos se resuelven por metadata exacta y
  van primero en el contexto, antes del resultado vectorial. El embedding no
  resuelve identificadores: en el corpus del HCD recuperaba el documento
  correcto el 2,5–7,5 % de las veces por similitud y el 100 % con este filtro.
  Sólo aplica a documentos indexados con metadata `numero`; el resto de los bots
  no cambia de comportamiento.
- **Pantalla de progreso en la landing de pachoteayuda.ar**
  (`sites/pachoteayuda-landing/index.html`). Overlay a pantalla completa con
  marca, spinner y barra de progreso que cubre la página hasta que cargan
  todos sus elementos: decodificación de las imágenes base64, tipografías de
  Google y el evento `load` del documento (con red de seguridad de 12 s y
  variante sin-JS que no bloquea la página). El overlay se elimina del DOM al
  terminar; el scroll queda bloqueado mientras dura la carga.
- **Chatbot en la landing de openpadel.pro** (`sites/openpadel-landing/`).
  Botón flotante verde (marca de la landing) que abre un panel con el chat del
  tenant en un iframe (`/chat/c/channel_9c867a601ecf`, mismo origen) — mismo
  patrón que la landing de ERMA. Script vanilla `chat-widget.js` inyectado
  desde `index.html`, servido por la landing con - **Chat de openpadel sin botón de notificaciones.** Nuevo script
  `backend/scripts/disable_openpadel_push_notifications.py` que pone
  `config.push_notifications_enabled = False` en el bot del canal de la landing
  (`channel_9c867a601ecf`), de modo que el chat deja de mostrar "Recibir
  notificaciones" (y el prompt de instalación PWA — ambos agrupados por ese
  flag en `ChatPage`). Ejecutar en el backend: `docker compose exec app python
  scripts/disable_openpadel_push_notifications.py`. Se aplica en vivo vía
  `/api/public/channels/{id}` (sin redeploy del frontend).
- **Fuentes públicas en vivo en el chat de pachoteayuda.ar**
  (`backend/app/services/public_sources_service.py`). El corpus del HCD es
  estático (no ve nada publicado después de indexar), así que el chat suma dos
  tools que el LLM consulta en el momento de la conversación, sin reindexar ni
  reiniciar contenedores. Se habilitan por bot con `config.public_sources`
  (`BotConfig.public_sources`, sin migración: `config` es JSONB), así que los
  demás tenants no cambian de comportamiento:
  - `buscar_norma_publicada`: búsqueda en el Sistema de Boletín Oficial
    Municipal (SIBOM, `sibom.slyt.gba.gob.ar`; Bolívar = `city_id` 15) con el
    texto completo de la norma más relevante y su enlace oficial. El resultado
    aclara que SIBOM ordena por relevancia y publica desde 2016, para que el
    modelo no concluya que una norma no existe cuando en realidad es anterior
    al boletín (caso Ordenanza 2130/2010, que sólo está en el corpus del HCD).
  - `farmacia_de_turno`: listado semanal de farmacias del sitio del municipio
    (`#listafarmacias`), con la de hoy marcada — un dato que el corpus no puede
    tener. Verificado en vivo contra el sitio oficial: nombre, dirección y
    teléfono coinciden.
  - `autoridades_municipales`: el listado oficial de `bolivar.gob.ar/autoridades`
    — el intendente y, por área, secretarios, directores y jefes, con cargo,
    dirección y teléfonos (44 personas en 10 áreas al momento de la
    verificación). Sin esta tool el chat respondía "no tengo confirmados los
    nombres de las autoridades": el prompt le prohíbe afirmarlos sin
    verificarlos en el sitio oficial y ninguna otra tool leía esa página. El
    parámetro opcional `area` filtra sin acentos ni mayúsculas y, si no coincide
    con nada, devuelve el listado completo con una nota. Los concejales quedan
    afuera a propósito: el sitio del Concejo está detrás de un desafío anti-bot,
    así que no hay fuente parseable (la tool lo aclara).
  Las consultas se cachean en Redis (`public_sources:v1:*`: 24 h búsquedas y
  autoridades, 7 días contenido de normas, 1 h farmacias) y se degradan a "sin
  caché" si
  Redis no responde. Los parsers están separados de la red y se prueban contra
  recortes literales del HTML real (`backend/tests/test_public_sources_service.py`);
  el listado de farmacias anida un `<ul>` por farmacia, así que el recorte del
  listado balancea etiquetas en vez de cortar en el primer `</ul>`.
  `backend/scripts/enable_pachoteayuda_public_sources.py` (idempotente) carga el
  bloque en el bot, agrega las herramientas a
  `ius_config.estado_de_herramientas` y completa `datos_que_cambian_seguido` con
  el mapa tema → herramienta y la instrucción de usarla: el prompt pide
  "consultar en vivo" cuando el tema es de `datos_que_cambian_seguido` y la
  herramienta está implementada, pero no nombra cuál, y con la entrada en
  `false` la `regla_si_no_implementada` le prohíbe al agente usarla. Medido con
  el prompt y el RAG reales: la farmacia de turno se consulta siempre; la
  búsqueda en SIBOM, cuando el corpus ya tiene la norma, en 2-3 de cada 4
  corridas (la variabilidad es del modelo con tool choice automático; cuando no
  la llama, deriva al sitio oficial sin inventar el dato).
- **Enlaces clickeables en el chat del tenant**
  (`frontend-tenant/src/utils/linkify.tsx`). Las URLs que el bot ya escribía en
  sus respuestas (normas, boletín, sitio del municipio) salían como texto
  plano: ahora se convierten en enlaces que abren en otra pestaña
  (`target="_blank"`, `rel="noopener noreferrer"`), recortando antes los signos
  de puntuación que quedan pegados al final de la URL. El resto del mensaje
  conserva el formato, y los mensajes sin URLs no cambian.

### Cambiado
- **El `index.html` del SPA de tenant no se cachea** (`frontend-tenant/nginx.conf`).
  Sin `Cache-Control`, el navegador lo guardaba "fresco" por heurística (10 % del
  tiempo desde el deploy) y un deploy quedaba invisible para quien ya había
  visitado el sitio: seguía ejecutando el bundle viejo durante horas, porque el
  HTML referencia los assets por hash. Detectado en la verificación en vivo del
  linkify, donde la pestaña seguía corriendo el bundle previo al deploy. Los
  assets hasheados mantienen cache inmutable de 1 año (mismo criterio que el
  service worker, que ya revalida el shell contra la red).
- **Se quita el email del mensaje de la pantalla Compartir**
  (`frontend-tenant/src/pages/Share.tsx`). El mensaje que el abogado envía
  por WhatsApp ya no incluye la línea "Mi correo: …" — queda solo la
  presentación con el nombre y el link de chat (también se actualiza la
  vista previa, que deriva del mismo texto).
- **Logo del tenant en el círculo del banner del menú del avatar**
  (`frontend-tenant/src/components/layout/UserMenu.tsx`). El círculo donde
  iba la imagen/foto del usuario ahora muestra el logo del tenant (para iUS,
  el logo de iUS) con fondo blanco para que conserve su color original; el
  logo usado es el vertical del branding con fallback al general/horizontal.
  Si el tenant no tiene logo configurado se mantiene el comportamiento
  anterior (avatar del usuario o inicial). Aplica a todos los tenants — cada
  uno ve su propio logo.
- **Trigger del menú del avatar solo con "Opciones" en todas las pantallas**
  (`frontend-tenant/src/components/layout/UserMenu.tsx`). El botón que abre
  el menú mostraba el círculo con la inicial del nombre en desktop y mobile
  (en desktop además el texto "Opciones", oculto bajo `sm`). Ahora el
  trigger es solo el texto "Opciones" con el chevron, sin el círculo de la
  inicial, en ambas variantes (dark/light) y cualquier ancho. La identidad
  del usuario (avatar + nombre + email) sigue en el banner del dropdown
  abierto.
- **Colores del tag de suscripción en el menú del avatar del panel**
  (`frontend-tenant/src/components/layout/UserMenu.tsx`). El tag con el plan
  del abogado ahora distingue el estado de la suscripción con una paleta
  discreta: `pending` se muestra en ámbar (como antes) y `approved`/`active`
  en verde suave (antes verde intenso `green-500` con texto blanco), para no
  competir con el banner de acento del template.

### Corregido
- **La landing de pachoteayuda ya no se queda en la pantalla de carga**
  (`sites/pachoteayuda-landing/index.html`). El overlay de progreso tapaba todo
  el contenido (`position:fixed; inset:0; z-index:99999`) hasta que se cumplían
  el `load`, `document.fonts.ready` y el decode de las cinco imágenes, con una
  red de seguridad de 12 s: medido en el navegador, podía seguir visible después
  del `load` — el LCP era la pantalla de carga, no el hero. Con el overlay
  eliminado y las imágenes fuera del HTML, la página queda en 25 KB de HTML
  (7,7 KB gzip) contra los 280 KB (194 KB gzip) que se transferían antes: 259 KB
  (92 %) eran cinco JPEG en base64, incacheables y sin `lazy`.
- **`robots.txt` y `sitemap.xml` de pachoteayuda.ar los servía el SPA del
  tenant** (`docker-compose.tenants.prod.yml`,
  `sites/pachoteayuda-landing/nginx.conf`). El router de la landing sólo
  matcheaba `/`, `*.html` y `/chat-widget.js`, así que ambos paths caían en el
  router del tenant:`200 text/html` con `<title>Backoffice</title>` — un
  robots.txt en HTML que Google descarta. Ahora los sirve la landing
  (`text/plain` y `text/xml`) y además cualquier ruta inexistente del dominio
  devuelve 404 en esas páginas, en vez del `200` del catch-all del SPA.
- **`www.pachoteayuda.ar` no daba certificado**
  (`docker-compose.tenants.prod.yml`). El DNS de www ya apuntaba al servidor por
  CNAME, pero ningún router de Traefik matcheaba ese host: no había certificado
  que pedir y Traefik completaba el handshake con su certificado por defecto
  (`CN=TRAEFIK DEFAULT CERT`), que el navegador rechaza. Se agrega un router para
  `www` con `tls.certresolver=letsencrypt` — es lo que dispara la emisión por el
  challenge TLS-ALPN ya configurado — más una redirección 301 al apex, que es el
  dominio canónico (ahí viven la landing y el chat, y así lo declara el
  `<link rel="canonical">` de la landing). Verificado: certificado de Let's
  Encrypt para www, 301 que conserva path y query, y la cadena
  `http://www…` → apex termina en 200 con el chat conectado.
- **El chat de pachoteayuda ahora responde por una norma citada sin el año
  ("Ordenanza 2130")** (`backend/app/rag_service.py`). `_norm_number_variants`
  sólo reconocía números con año (`3142/2026`) — la forma en que la metadata
  `numero` guarda el identificador — así que una consulta con el número pelado
  no generaba ninguna variante y se salteaba el filtro exacto por metadata:
  quedaba sólo la búsqueda vectorial, que no resuelve identificadores, y el
  bot contestaba que no tenía la ordenanza aunque estuviera indexada (con el
  año, "2130/2010", respondía bien). Ahora un número sin año se expande a todas
  las variantes `número/AAAA` y `número/AA` de los años posibles del corpus en
  un solo `$in`. Los años sueltos ("el presupuesto 2026") y los códigos de área
  ("02314") no se expanden, para no inyectar normas ajenas a la consulta.
- **El contexto RAG viaja en el turno del usuario, no en el system prompt**
  (`backend/app/claude_service.py`, `deepseek_service.py`, `ollama_service.py`,
  `routers/web_chat_router.py`). Un asistente que ya había respondido "no tengo
  esa ordenanza" seguía sosteniendo el rechazo en los turnos siguientes de la
  misma conversación aunque el documento se recuperara bien: con el contexto
  delante del último turno del usuario sí lo usa. `build_user_message_with_context`
  centraliza el armado para los tres proveedores y el wrapper del chat web, así
  que el comportamiento deja de depender del proveedor de LLM.
- **Scroll horizontal en las grillas de clientes del Escritorio (mobile)**
  (`frontend-tenant/src/components/dashboard/ClientsGrid.tsx`,
  `frontend-tenant/src/templates/kero/ClientsGrid.tsx`,
  `frontend-tenant/src/components/common/Table.tsx`). En pantallas
  móviles la grilla de clientes (las 4 vistas de llegada filtradas por
  semáforo desde el Escritorio) forzaba un ancho mayor al viewport — la
  primera columna con el nombre del cliente crecía con el contenido y el
  wrapper mostraba scroll horizontal. Ahora en mobile la tabla usa layout
  fijo (`table-fixed w-full`): la primera columna (Cliente) ocupa el ancho
  restante y su contenido se trunca con ellipsis, y la columna de acciones
  queda fija — sin desplazamiento horizontal. Desktop sin cambios.
- **Footer sin estilos en las pantallas legales de la landing de iUS**
  (`terminos-condiciones.html`, `aviso-privacidad.html` y las demás páginas
  que comparten `footer.css` en `sites/ius-landing/`). El CSS del footer no
  se copiaba a la imagen Docker (`Dockerfile` copiaba solo `*.html`,
  `register-embed.js` e imágenes) ni estaba listado en la regla del router
  `landing-ius` de Traefik (`docker-compose.tenants.prod.yml` /
  `docker-compose.tenants.local.yml`), así que `/footer.css` caía en el SPA
  del tenant y devolvía 404 — el footer renderizaba como HTML sin estilos.
  Se agrega `*.css` al `COPY` del Dockerfile y `Path(`/footer.css`)` a la
  rule del router landing-ius (prod y local).
- **El tag del plan dejaba de verse en el menú del avatar tras entrar con
  correo+contraseña** (`frontend-tenant/src/context/AuthContext.tsx`). El
  login guardaba como usuario la respuesta de `/auth/login`, que no incluye
  el plan (`requested_plan_id`/`subscription_status`/`plan_name`) — esos
  campos solo vienen de `/auth/me`, así que el tag aparecía recién tras un
  reload de la app (o en los flujos Google/huella, que sí refrescan). Ahora
  el login por contraseña refresca el usuario con `/auth/me` después de
  emitir el token, igual que ya hacía `loginWithProvider`.

### Cambiado
- **Chat desactivado en la landing de ERMA** (`sites/erma/index.html`): el
  `<script src="./chat-widget.js">` queda comentado, así la landing ya no
  muestra el botón flotante ni el panel de chat embebido. Reversible: basta
  descomentar la línea; `chat-widget.js` se sigue sirviendo y permanece
  listado en `nginx.conf` y en las reglas Path de Traefik.
- **Unificada la navegación de retorno: flecha de volver arriba a la
  izquierda en toda pantalla que no es el Escritorio.** Antes convivían un
  botón "Ir al Escritorio" (Ajustes, Compartir) con flechas de volver
  (ConversationView, drill del Dashboard). Ahora un único `BackButton`
  (frontend-tenant/src/components/layout/BackButton.tsx) se muestra
  automáticamente en la topbar (navbar clásica y topbar kero, ya bajo
  safe-area): vuelve a la pantalla anterior si hay historial en la sesión
  (`history.state.idx > 0`) y, si se entró por deep-link, va al padre lógico
  (lista de conversaciones para `/conversations/:id`, Escritorio para el
  resto). Se eliminaron los botones "Ir al Escritorio" de `Settings.tsx` y
  `Share.tsx` y la prop `backTo` de `Navbar`. El drill interno del Dashboard
  (categoría → clientes) conserva su flecha en el encabezado por ser estado
  de la misma ruta. **Requiere rebuild + redeploy de `frontend-tenant`.**
- **Simplificado el menú del avatar (topbar) del panel de tenant.** Se
  quitaron las categorías "Navegación" y "Mi cuenta" y el acceso directo
  "Escritorio" del dropdown (`components/layout/UserMenu.tsx`, frontend-
  tenant). "Compartir" ahora va primero —por encima de "Ajustes"— con texto e
  ícono en el color de acento del template para llamar la atención.
- **Rediseñado el menú de cuatro cards del Escritorio del tenant iUS**
  (semáforo VIABLE / POTENCIAL / EXPLORACIÓN / SOLICITAN CONTACTO) para
  replicar la referencia `dashboard_clientes.html`: cada card pasa de tinte
  plano con ícono en círculo a degradado suave 150°, píldora de color sólida
  con el estado, descripción, número grande con etiqueta "clientes" e ícono
  al costado, y franja inferior "Ver clientes" con flecha. En mobile el
  encabezado del menú ahora saluda con "Hola, <nombre>" + "Gestioná tus
  clientes y oportunidades". Componentes: `TrendStatCard.tsx`, `StatsCards.tsx`
  y el branch mobile de `pages/Dashboard.tsx` (frontend-tenant).
- **Eliminado el tenant `ipachoteayuda` (`pachoteayuda.intellify.pro`).** El
  tenant de negocio de Pacho queda solo en el dominio propio del cliente
  `pachoteayuda.ar`. Se eliminaron los service blocks
  `frontend-tenant-ipachoteayuda` y `landing-ipachoteayuda` de
  `docker-compose.tenants.{prod,local,dev}.yml`, el directorio
  `sites/ipachoteayuda-landing/`, el seed
  `backend/scripts/create_ipachoteayuda_tenant.py` y la variable
  `TENANT_ID_IPACHOTESAYUDA`. `TENANT_ID_PACHOTESAYUDA` ahora apunta al
  tenant real `tenant_2fc38a44e696`. El borrado de la fila de DB (tenant +
  bot + canal + datos de negocio) se hace con
  `backend/scripts/remove_ipachoteayuda_tenant.py` (idempotente, nunca toca
  `tenant_2fc38a44e696`).
- **Clientes y conversaciones del canal general visibles para todo el staff.**
  Los clientes que entran por el chat del bot sin link de abogado asignado
  (`clients.owner_username` vacío — canal general o registros previos a la
  separación por usuario) no aparecían en Clientes/Conversaciones para
  operativos y brokers: el filtro `owner_username IN (…)` los excluía, así
  que solo el admin (sin restricción) los veía. Ahora el alcance por rol
  incluye también los clientes sin owner, consistente con las notificaciones
  (`get_notified_usernames` ya avisaba a todo el staff para esos clientes).
  Aplica a `/api/clients`, `/api/clients/stats`, `/api/conversations`,
  timeline/stats, detalle de cliente/conversación y el WebSocket del staff.
  Solo backend — sin rebuild del frontend.
- **Avatar del chat del tenant: eliminado el borde blanco alrededor de la
  imagen** (`frontend-tenant/src/components/chat/ChatHeader.tsx`). El badge
  circular (`w-9 h-9`) dejaba un halo blanco de ~4px visible porque la imagen
  se renderizaba más chica (`w-7 h-7`) centrada sobre el disco `bg-white`.
  Ahora la imagen llena el círculo completo (`w-9 h-9`), manteniendo el
  recorte circular (`rounded-full` + `object-cover`); el fondo blanco solo
  queda como respaldo detrás de logos con transparencia, ya no como borde
  en avatares opacos (foto de pachoteayuda). **Requiere rebuild + redeploy
  de `frontend-tenant`.**
- **Pantalla Ajustes rediseñada y sin "Mi link de chat"** (`frontend-tenant/`, web
  y APK móvil del tenant). Se eliminó el bloque "Mi link de chat" (QR + link +
  copiar) de `/settings`; el link propio sigue disponible desde "Compartir"
  (`/compartir`). Las secciones (Mi cuenta, Marca, biometría) pasaron de cards
  sin caja a cards contenidas (`bg-white`, borde, sombra suave) y la grilla
  quedó responsive (`grid-cols-1 md:grid-cols-3`): en mobile las cards apilan
  con separación y padding cómodos, el campo Honorarios pasa a columna completa
  y su nota "pesos mexicanos" envuelve bajo el input en vez de desbordar.
  Requiere rebuild + redeploy del frontend del tenant y del APK.
- **Login/registro con Google: pantalla intermedia de carga en vez de
  quedarse en el formulario.** Tras autenticar en el Chrome Custom Tab y
  volver a la app, en conexiones lentas el usuario veía el login con el botón
  "Conectando…" y podía re-tocar el botón, reiniciando el flujo. Ahora durante
  el OAuth se reemplaza el formulario por una pantalla de carga (spinner +
  "Autenticando con Google…") sin controles interactivos, y se agregó un guard
  anti-reintento (`oauthInFlight`) para que un segundo clic nunca arranque un
  flujo concurrente (los botones de Google ya quedaban deshabilitados;
  la pantalla intermedia los elimina por completo). Aplica a `LoginForm` y
  `RegisterForm`. **Requiere reinstall del APK.**
- **La app nativa Android del tenant ius se llama "ius" (antes "ius Staff").**
  `TENANT_APPNAME_IUS` (`.env.prod`/`.env.example`), el default de
  `frontend-tenant/capacitor.config.ts` y el `app_name`/`title_activity_main`
  del snapshot Android se alinearon al nombre corto — `build-android` lo
  patchea automáticamente desde `TENANT_APPNAME_IUS`. **Requiere reinstall del
  APK** (`frontend-tenant/dist-apk/gestionar-ius-debug.apk`).
- **Landing de pachoteayuda con el diseño dedicado de "César Pacho ·
  Asistente Ciudadano de Bolívar".** `sites/ipachoteayuda-landing/index.html`
  pasó del template genérico (Tailwind, paleta sun) al diseño propio del
  cliente: paleta violeta (`#130a21`/`#441e7d`), tipografías Montserrat +
  JetBrains Mono, header centrado con el logo, hero de dos columnas con foto
  y CTA **"Empezar a chatear"**, y footer-banner con curva y logos de la
  Municipalidad de Bolívar. Se mantiene el **chat embebido del tenant**
  (`/chat-widget.js`, botón flotante + panel con el iframe del canal
  `channel_96ad03bc1a1d`, disparado también por `data-open-chat`), con el
  del FAB ajustado a la nueva paleta (`#130a21`). El chat **se abre
  automáticamente al cargar la página** (configurable: `__IPA_CHAT__ =
  { openOnLoad: false }` arranca cerrado). Meta title/description/
  OG actualizados a la marca nueva, canonical a `https://pachoteayuda.intellify.pro/`.
  **Requiere rebuild + redeploy de `landing-ipachoteayuda`.**
- **Escritorio de ERMA: del semáforo de leads al calendario de turnos.** El
  tenant ERMA quedó configurado con `branding.industry = 'salud'`, con lo que
  el Dashboard oculta los cards del semáforo (Viable/Potencial/Exploración) y
  muestra en su lugar el calendario de turnos del consultorio
  (`AppointmentsCalendar`), manteniendo la grilla de pacientes debajo; el menú
  pasa a "Pacientes"/"Historia Clínica". Se rediseñó el calendario con una
  paleta verde salvia/musgo armónica con la marca de ERMA (`#4a6741`): celdas
  de día redondeadas con hover suave, día seleccionado relleno en salvia,
  badge de conteo de turnos, cabecera de mes y detalle del día con barra de
  acento verde. En una segunda pasada el calendario quedó compacto (celdas
  bajas tipo Google) y el mes + los turnos del día seleccionado se muestran
  en la misma fila, dos columnas: izquierda el calendario, derecha el listado.
  **Requiere rebuild + redeploy de `frontend-tenant`** y aplicar
  `industry=salud` en los tenants ERMA (`docker compose exec app python
  scripts/apply_erma_branding.py`).

### Corregido
- **El modelo de embeddings RAG no cargaba cuando el host no resuelve
  `huggingface.co`.** `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`
  se descargaba de Hugging Face en el primer arranque del contenedor; sin DNS
  hacia el hub el arranque fallaba (warning `NameResolutionError`, RAG
  desactivado) y cada request reintentaba la descarga. Ahora el Dockerfile
  (`backend/Dockerfile`) intenta descargar y bakear el modelo en **build** y el
  runtime corre offline (`HF_HUB_OFFLINE=1` / `TRANSFORMERS_OFFLINE=1`, sin
  contactar el hub). El paso de bake es **tolerante**: si el host del build no
  alcanza huggingface.co, la imagen se construye igual (antes el deploy
  abortaba y quedaba corriendo la imagen vieja) y el modelo se provee como
  snapshot local montado en `/models/embedding-model` (docker-compose.prod.yml)
  con `EMBEDDING_MODEL` en `.env.prod`. `backend/app/rag_service.py` resuelve
  el modelo desde la env `EMBEDDING_MODEL` (ID de HF o ruta local) y falla con
  un error accionable si no lo encuentra. **Requiere rebuild de la imagen del
  backend**; en hosts sin acceso al hub, además montar el snapshot (ver
  docs/ops/RUNBOOK.md).
- **El menú superior / botón de volver se superponía a la barra de sistema en
  mobile.** En PWA standalone y en la app nativa (APK con targetSdk 36 →
  edge-to-edge forzado en Android 15+) la WebView corre debajo de la barra de
  estado y las barras superiores (navbar clásica y layout kero) quedaban
  debajo del notch. Se agregó soporte de safe-area (`env(safe-area-inset-*)`,
  ya activo vía `viewport-fit=cover`): utilidades `.pt-safe-area` /
  `.pb-safe-area` en `frontend-tenant/src/index.css`, aplicadas a la navbar
  (`components/layout/Navbar.tsx`), al layout kero
  (`templates/kero/AppLayout.tsx`), al header del chat
  (`components/chat/ChatHeader.tsx`) y a los overlays a pantalla completa
  (`common/Modal.tsx`, `common/Drawer.tsx` y los modales inline de
  `pages/Users.tsx`), de modo que menú y botones de volver quedan siempre
  debajo de la barra del sistema. En navegador/desktop `env()` vale 0: sin
  cambio visual. **Requiere rebuild + redeploy de `frontend-tenant`.**
- **Avatar del chat del tenant se veía como un cuadrado deformado dentro del
  círculo del header.** El `ChatHeader` de `frontend-tenant`
  (`frontend-tenant/src/components/chat/ChatHeader.tsx`) renderizaba la imagen
  del branding (`logo_url_vertical`/`logo_url`) en el badge circular como un
  `<img>` de 28px sin `object-cover` ni recorte circular: con una fuente no
  cuadrada (la foto-avatar de pachoteayuda es 1664×928) el navegador la
  estiraba para llenar el cuadrado y las esquinas del rectángulo sobresalían
  del disco blanco. Ahora la imagen se recorta en círculo desde el centro
  (`rounded-full` + `object-cover`, contenedor con `overflow-hidden`) y se ve
  como un avatar circular nítido, sin importar la proporción de la imagen
  subida. **Requiere rebuild + redeploy de `frontend-tenant`.**
- **El diálogo de permisos de notificaciones se pedía en el instante en que
  terminaba el login con Google, cortando el flujo en algunos equipos.**
  `useNativeStaffPush` lanzaba `PushNotifications.requestPermissions()` apenas
  `isAuthenticated` pasaba a `true`, justo en la ventana de retorno del Chrome
  Custom Tab del OAuth — en algunos móviles el diálogo del sistema quedaba
  detrás / se perdía la respuesta y el usuario veía la app "colgada" sin entrar.
  Ahora el pedido se difiere hasta que la Activity está en foco
  (`@capacitor/app` `appStateChange`/`getState`) y tras un margen de
  asentamiento del dashboard, y es no-bloqueante (try/catch), así el prompt
  sale siempre en primer plano y nunca puede percibirse como un fallo del
  login. Nota: en Android el permiso `POST_NOTIFICATIONS` no se puede conceder
  automáticamente (API 33+, targetSdk 36) — la solución es el timing/foreground.
  **Requiere reinstall del APK**
  (`frontend-tenant/dist-apk/gestionar-ius-debug.apk`).
- **"Compartir enlace" / "Mi link de chat" en el APK Android apuntaban al
  dominio del API (`api.intellify.pro`) en vez del frontend del tenant
  (`ius.intellify.pro`).** En la app nativa (Capacitor) todas las llamadas
  van directo al backend (`VITE_API_URL`), así que `getPublicUrl()` derivaba
  el dominio público del Host de la request — el del API. `build-android`
  hornea `VITE_TENANT_PUBLIC_URL` desde `TENANT_PUBLIC_URL_<SLUG>` (`.env.prod`,
  ius ya seteado a `https://ius.intellify.pro`) y el frontend lo usa como base
  del link de chat cuando está presente, cayendo a la derivación por Host solo
  en web. **Causa raíz del deploy previo:** `stack-prod.sh`/`stack-dev.sh`
  leían la variable con el nombre mal (`PUBLICURL`, `TENANT_PUBLICURL_<SLUG>`)
  en vez de `PUBLIC_URL` (`TENANT_PUBLIC_URL_<SLUG>`), así que horneaban una
  URL vacía y el fix no surtía efecto. Corregido en ambos scripts y APK de ius
  regenerado con la URL horneada. **Requiere reinstall del APK**
  (`frontend-tenant/dist-apk/gestionar-ius-debug.apk`).
- **Tenant local de ERMA apuntaba a un tenant inexistente:** en
  `docker-compose.tenants.local.yml` y en el dev-server de
  `docker-compose.tenants.dev.yml`, `TENANT_ID=tenant_bf351fa15c7d` no existía
  en la base local — el SPA no resolvía el tenant. Se corrigió a
  `tenant_4d47f2900969` (ERMA local, `erma.com.test`).
- **Hosts nuevos de `*.intellify.pro` no obtenían certificado — y cuando se
  tocó el Traefik, se cayeron TODOS los hosts:** dos causas encadenadas.
  (1) El certresolver del Traefik embebido (`docker-compose.yml`, container
  `gestionar_traefik`) usaba HTTP-01 en `entrypoints.web`: con el redirect
  global HTTP→HTTPS, el challenge de Let's Encrypt seguía a `https://` (sin
  cert aún) y moría con `tls: internal error`, impidiendo la primera emisión
  de cualquier host nuevo (p.ej. `pachoteayuda.intellify.pro`: "no puede
  otorgar una conexión segura"). Se cambió a **TLS-ALPN-01**
  (`acme.tlschallenge=true`), que negocia el challenge a nivel TLS en `:443`
  sin pasar por el redirect. (2) En paralelo, el store ACME se montaba con
  `./acme.json:/acme.json`: como ese archivo no existe en el repo, Docker
  creó un **directorio** en su lugar → el resolver `letsencrypt` quedaba
  skiped ("permissions 755 ... are too open", el volume se montaba en
  `:/acme.json` — path inexistente → Docker crea ahí un **directorio**) →
  TODOS los routers con `certresolver=letsencrypt` reportaban "nonexistent
  certificate resolver" y **ningún** host emitía ni servía cert. Se reemplazó
  por montar el **volumen nombrado `traefik_acme_data` en un directorio**
  (`traefik_acme_data:/acme`) con el store como archivo dentro
  (`--certificatesresolvers.letsencrypt.acme.storage=/acme/acme.json`).
  **Requiere** en el server:
  `git pull && docker compose --profile traefik up -d --force-recreate traefik`
  (los certs previos se re-emiten solos al primer tráfico; ver
  `docs/ops/RUNBOOK.md`).

### Agregado
- **Nuevo tenant `ipachoteayuda` con dominio propio de subdominio
  `pachoteayuda.intellify.pro` y su landing.** Alta del tenant (id
  `tenant_9ef2a8bdd6b7`, status `active`, Plan Básico), su usuario admin
  (`ipachoteayuda_admin`), el bot `ipachoteayuda` (business_type `asistencia`)
  y su canal web vía
  `backend/scripts/create_ipachoteayuda_tenant.py` — el canal es el que
  embeber la landing en `/chat/c/<channel_id>`. (Nota: el canal activo en
  prod — verificado el 2026-08-16 — es `channel_96ad03bc1a1d`, bot
  `bot_7b6946dceb98` "Muni bolivar AG" (id corregido 2026-09-09, estaba escrito
  con un dígito de más); el id originalmente documentado
  `channel_1d2fc630d688` no existía en la DB.) Landing estática en
  `sites/ipachoteayuda-landing/` (`index.html` + `chat-widget.js` +
  `nginx.conf` + `Dockerfile`, estilo laboralia/erma) con botón/chat flotante
  del tenant. Service blocks `frontend-tenant-ipachoteayuda` +
  `landing-ipachoteayuda` en `docker-compose.tenants.local.yml`, `.dev.yml` y
  `.tenants.prod.yml` (Traefik `Host(\`pachoteayuda.intellify.pro\`)`, igual
  que ius/laboralia/proptech — subdominio cubierto por el wildcard
  `*.intellify.pro`) y la variable `TENANT_ID_IPACHOTESAYUDA` en
  `.env.example`/`.env.prod`/`ENV.md`. **Requiere**: en prod,
  `up -d --build frontend-tenant-ipachoteayuda landing-ipachoteayuda` con el
  stack de tenants (ver `docs/ops/DEPLOYMENT.md`).
- **Edición y eliminación de tenants en el panel admin.** La página de
  detalle del tenant (`/admin/tenants/:tenantId`) ahora permite editar el
  **nombre y dominio propio** (además de estado, plan y marca) y eliminar el
  tenant desde una zona de peligro. En backend, `DELETE
  /api/admin/tenants/{tenant_id}` rechaza (409) si el tenant tiene bots,
  usuarios, canales, clientes o conversaciones — nunca borra en cascada datos
  de negocio (mismo criterio que `delete_plan`/`delete_user`).
- **Nuevo tenant `pachoteayuda` con dominio propio `pachoteayuda.ar`.** Alta
  del tenant (id `tenant_7099f777c4d8`, status `active`, Plan Básico) y su
  usuario admin (`pachoteayuda_admin`) vía
  `backend/scripts/create_pachoteayuda_tenant.py`; service block
  `frontend-tenant-pachoteayuda` en `docker-compose.tenants.local.yml`,
  `.dev.yml` y `.tenants.prod.yml` (Traefik `Host(\`pachoteayuda.ar\`)`) y la
  variable `TENANT_ID_PACHOTESAYUDA` en `.env.example`/`.env.prod`/`ENV.md`.
  **Requiere**: en prod, apuntar el DNS A/CNAME de `pachoteayuda.ar` a este
  servidor y `up -d --build frontend-tenant-pachoteayuda` con el stack de
  tenants (ver `docs/ops/DEPLOYMENT.md`).
- **Chat en blanco por carga de página para alta de pacientes/ciudadanos**
  (`BotConfig.blank_chat_on_load`): los bots configurados con `true` (ERMA, y
  pachoteayuda cuando exista) arrancan cada visita del chat con identidad de
  sesión nueva — no se reutiliza el `device_id` persistido, la conversación
  empieza en blanco y el flujo vuelve a pedir nombre/DNI/WhatsApp, quedando
  un alta nueva de paciente/ciudadano en el backoffice. El flag se expone en
  `GET /api/public/channels/{id}` (`bot.blank_chat_on_load`) y el frontend
  (`ChatPage`/`useWebSocketChat`) lo aplica generando una identidad nueva por
  carga de página (estable entre reconexiones). Sin el flag, el chat conserva
  la sesión del dispositivo y el historial como hasta ahora.

### Corregido
- **Registro por Google en la landing de iUS** (`sites/ius-landing/registro.html`):
  el botón "Registrarme con Google" de la landing mostraba un `alert()` demo
  hardcodeado ("Conecta este botón a tu proveedor de Google OAuth. (demo)") en
  vez de hacer el OAuth real. Se restauró el wiring del micro-frontend de
  registro (el bundle `register-embed.js`, que ya existía y el router servía):
  el form estático se reemplazó por `#register-root` y ahora monta el
  `RegisterForm` real, que dispara el flujo OAuth de Google (relacionado con el
  Diagnóstico de Nango). También se agregó `/register-embed.js` a la regla del
  router `landing-ius` local (en prod ya estaba). El SPA `/register` del tenant
  ya funcionaba — este bug era solo de la landing estática.

- **El chat público ya no pide iniciar sesión** (`frontend-tenant/src/services/api.ts`):
  el interceptor de axios redirigía a `/login` ante **cualquier** respuesta 401,
  sin distinguir ruta pública de protegida. Como el chat del cliente del mismo
  origen comparte `localStorage` con el backoffice, si quedaba un token vencido
  del staff, `AuthProvider.checkAuth()` recibía 401 al validarlo y el embed del
  chat de la landing saltaba al login. Ahora la limpieza del token ocurre siem-
  pre, pero el redirect a `/login` solo se dispara en rutas protegidas del
  backoffice; las públicas (`/`, `/login`, `/register`, `/registro`, `/chat/*`,
  `/u/*`) se quedan en su página. El redirect de backoffice sigue intacto.

### Agregado

- **Registro de turnos ERMA: garantía de datos del paciente** (`docs/turnos.json`,
  `docs/erma_ius_config.json`): el flujo de reserva (`iniciar_reserva_turno`)
  pide y valida los tres datos obligatorios — apellido y nombre completo, DNI
  y WhatsApp — antes de mostrar el calendario; no se confirma ningún turno sin
  ellos. Se corrigieron los keys de `turnos.json` (antes `name`/`phone`, que el
  booking service no vuelca al Client del backoffice) a los well-known
  (`nombre`/`dni`/`whatsapp`), y el system prompt de ERMA ahora instruye al
  agente a no confirmar ni saltear esos datos, y cómo manejar a quien no los
  quiera dar.

- **Scroll nativo en la landing de ERMA** (`sites/erma/scroll-fix.js`): el
  bundle de la landing inicializa Lenis (smooth-scroll) con easing largo — el
  wheel casi no desplazaba la página (un giro de 400px movía ~55px; ticks
  seguidos, 0px) y el HTML quedaba con `class="lenis lenis-smooth"`. Como la
  instancia de Lenis no queda expuesta en `window` (no se puede `.stop()`),
  este script la neutraliza desde afuera: quita la clase `lenis-smooth` del
  `<html>` y bloquea en fase de captura el listener de `wheel` de Lenis **sin**
  `preventDefault` → el navegador hace scroll nativo, fluido y 1:1 con la
  rueda. Servido por la landing con `expires -1` y listado en la regla Path de
  `landing-erma` (prod y local).
- **Chat embebido en la landing de ERMA** (`sites/erma/chat-widget.js`): botón
  flotante verde (marca de la landing) que abre un panel con el chat del tenant
  en un iframe (`/chat/c/channel_3728c7f54d80`, mismo origen). Script vanilla
  inyectado desde `index.html` (la landing es un build sin fuente); se sirve
  por la landing con `expires -1` y está listado en la regla Path de
  `landing-erma` (prod y local). Al cerrar el panel se descarga el iframe
  (`about:blank`) para cortar WS/push en background.
- **Landing estática de ERMA en el stack** (`sites/erma/` → contenedor
  `landing-erma`): comparte el dominio `erma.com.ar` con `frontend-tenant-erma`
  igual que ius/laboralia/proptech — el router de Traefik matchea `/`, `.html`,
  el bundle (`/assets/bundle.js`) e imágenes de la landing; cualquier otra ruta
  (`/login`, `/dashboard`, `/api/*`…) cae en la app del tenant. Se agregó el
  servicio a `docker-compose.tenants.prod.yml` y `.local.yml`, y `erma-landing`
  a `SITES` en `stack-dev.sh`/`stack-prod.sh`. **Requiere deploy** (el DNS de
  `erma.com.ar` debe apuntar al VPS para que el login del tenant responda en
  `/login` — ver `docs/ops/INFRASTRUCTURE.md`).

### Agregado
- **Pantalla de carga en la landing de ERMA** (`sites/erma/index.html`):
  un overlay con spinner + marca cubre el sitio y se oculta recién cuando
  `window.load` dispara (el bundle es `defer`, así que a ese punto el root ya
  está renderizado), con un safety timeout de 12s por si algún recurso cuelga
  el load. La landing solo se muestra estando completamente cargada.

### Cambiado
- **Chat de ERMA arranca abierto + foco en el input:** en `chat-widget.js` el
  panel ya no espera el click del FAB — se abre por defecto apenas carga la
  landing (el FAB queda oculto y reaparece si se cierra con la X). Y el
  `ChatInputBar` del SPA enfoca el textarea en cuanto el chat queda conectado
  (mientras no conecta viene `disabled` y no recibe foco), para que el prompt
  esté listo para escribir.
- **Barra superior del chat web (`/chat/c/:channelId`) marcada con el branding
  del tenant:** el `ChatHeader` del SPA dejó de estar hardcodeado en índigo con
  logo de ius y ahora se pinta con el `primary_color` del tenant, muestra su
  logo (`logo_url_vertical`/`logo_url`) y su nombre vía `useTenant()` —
  cada tenant define su color/logo desde Ajustes > Marca y se refleja en su
  chat. En la landing de ERMA, se quitó la cabecera verde duplicada que
  agregaba `chat-widget.js` (que además llevaba la X de cierre reubicada como
  overlay sobre la barra del chat): ahora queda una sola barra, la del chat,
  ya marcada con el color e imagen del negocio. **Requiere rebuild + redeploy**
  de `frontend-tenant` y `landing-erma`.
- **Menú mobile (app Android y web < `md`):** por definición de producto, el
  menú del avatar ahora solo muestra **Escritorio, Ajustes y Salir** (se quitó
  la navegación lateral completa del menú mobile). En desktop la sidebar sigue
  siendo el menú de aplicación completo. Se agrega además el ítem **Compartir**
  (sección "Mi cuenta") que abre la pantalla `/compartir`: input de número de
  WhatsApp + botón que envía un mensaje con los datos del staff (nombre,
  correo) y su link de chat web propio (`/chat/c/{channel_id}`).

### Cambiado
- **Navegación mobile del dashboard (app Android y web < `md`):** el menú de la
  aplicación ya no se abre por hamburguesa/drawer lateral — la sidebar es solo
  desktop y, en mobile, el **menú del avatar es el menú de la aplicación**
  (lleva los links de navegación del panel). Se quitaron el drawer mobile del
  template default y del template kero. En Ajustes también se eliminó la
  opción "Mostrar la barra lateral de navegación" (el campo `sidebar_visible`
  del branding queda en el modelo, sin control en la UI).

### Corregido
- **App Android — el login con huella fallaba con "PROMPT_ERROR" en el primer
  intento (el segundo funcionaba):** los métodos de plugin de Capacitor 8 se
  ejecutan en un `HandlerThread` propio ("CapacitorPlugins"), y
  `BiometricPrompt.authenticate()` exige el main thread (el FragmentManager de
  androidx lanza `IllegalStateException: Must be called from main thread of
  fragment host` al añadir el diálogo). Ahora el plugin ejecuta el prompt en el
  main thread y recién cuando la activity está `RESUMED`, tanto en login como en
  el enrolamiento. Además se normalizaron los errores del plugin en
  `biometric.service.ts`: antes el UI mostraba el código crudo ("PROMPT_ERROR",
  "NEED_REENROLL", números…). Requiere rebuild + reinstall del APK.

### Corregido
- **App Android — los widgets de turnos (Module Federation) no cargaban en el
  dispositivo:** el build de Capacitor (`vite build --mode capacitor`) no carga
  `.env.dev`/`.env.prod`, y los scripts `stack-dev.sh`/`stack-prod.sh` no
  inyectaban `VITE_APPOINTMENTS_REMOTE_URL`, así que el fallback de
  `vite.config.ts` (`http://localhost:5180/remoteEntry.js`) quedaba horneado en
  el APK — inalcanzable desde el celular (`Failed to fetch`). Ahora ambos
  scripts derivan la URL del remote desde el host del backend (`:8180`, mismo
  patrón que Nango) u la sobreescriben con `VITE_APPOINTMENTS_REMOTE_URL`, y el
  fallback de config pasó a ser la URL de prod. Requiere rebuild + reinstall
  del APK.

### Corregido
- **App Android — la sección "Acceso con huella" reportaba "sin huella
  configurada" aunque el dispositivo sí tiene una:** el plugin nativo
  `BiometricAuth` (que envuelve el `BiometricPrompt` + Keystore) no se
  autoregistraba ante Capacitor en builds multidex — la clase quedaba en
  `classes11.dex` y Capacitor descubre plugins de la app escaneando el dex
  primario, así que `isAvailable()` tiraba "plugin not registered" en el
  puente (atrapado en silencio: sin `reason` ni log nativo). Fix: registro
  explícito con `registerPlugin(BiometricAuthPlugin.class)` en
  `MainActivity.onCreate` antes de crear el bridge. Requiere rebuild +
  reinstall del APK.
- **App Android — el login pasó a mostrar el front de ADMIN (sin huella ni
  login social):** los `assets/` de `frontend-tenant/android/` estaban
  commitados con un bundle stale del panel admin (`index.html` → `index-sS5bLEIw.js`),
  así que un `assembleDebug` directo empaquetaba ese bundle (login sin "Entrá
  con tu huella" y Google deshabilitado) y el service worker en
  `https://localhost` servía además la caché vieja del admin. Fix: `npx cap
  sync android` restauró el bundle del tenant (index.html → `index-xbj8IGzg.js`),
  se limpió el service worker y se reinstaló. Nota: los `assets/` corregidos
  deben quedar commitados para que no reaparezca.
- **Login OAuth nativo (Android) — el webhook de Nango ya no es un SPOF:**
  diagnosticado en prod (2026-08-09) — el pipeline backend completo funciona
  con datos reales (webhook firmado 200, session→webhook→status entrega el
  resultado, y se completó un login end-to-end con una conexión real de
  Google), pero **la entrega del webhook de Nango al backend no llega**: las
  45 conexiones de intentos fallidos existen en Nango (creadas por el Custom
  Tab con `endUser.id = tsignup_…`) y ningún login se completó. Sospecha:
  hairpin NAT/DNS del container de Nango en el VPS (ver RUNBOOK). Fix: el
  status endpoint ahora **resuelve el login activamente por pull** — cuando
  está pendiente, busca la connection en Nango por `endUser.id`
  (`GET /connection?endUserId=`) y completa el login sin depender del
  webhook; el webhook queda como camino rápido (resuelve antes si llega).
  **Requiere redeploy del backend.** El frontend no cambia (el poll ya existe).

### Corregido
- **Login OAuth nativo (Android) — vuelta al login tras autorizar en Google:**
  el endpoint `/tenant/oauth/connect/login/status` hacía fetch-and-delete del
  resultado (single-use), y la primera request de la WebView tras retomar del
  Chrome Custom Tab se aborta — si esa request había consumido el resultado,
  el login quedaba `pending` para siempre aunque el webhook de Nango lo hubiera
  resuelto. Ahora el status endpoint **lee sin consumir** (peek): el retry del
  poll vuelve a leer el resultado intacto, y la exposición queda acotada por el
  TTL (5 min) y el nonce firmado. Además, el listener de `browserFinished` se
  registra **antes** de `Browser.open` para no perder el cierre del tab. Se
  verificó en prod (2026-08-09): el secret de `NANGO_WEBHOOK_SECRET` valida
  correctamente un webhook firmado (200) y el loop
  session→webhook→status→resultado funciona; el error
  `Item with given key does not exist` de SecureStorage en el log es ruido del
  interceptor de axios, no la causa. **Requiere redeploy del backend y rebuild
  del APK.** Falta confirmar en el dashboard de Nango que la Webhook URL y el
  evento auth estén activados (única pieza no verificable desde el servidor).

### Corregido
- **Login OAuth nativo (Android):** se diagnosticó la causa raíz del "cancelled"
  persistente. El flujo mobile depende de que Nango entregue el webhook de auth
  al backend (`POST /api/tenant/oauth/webhook/nango`) para resolver
  `/tenant/oauth/connect/login/status`; si la **Webhook URL del environment no
  está configurada** en el Nango self-hosted (`primary_url` vacío en
  `_nango_external_webhooks`), Nango no envía **ningún** webhook y el login
  queda `pending` para siempre → la app mostraba un fallo silencioso y volvía
  al login. Cambios: (1) el backend ahora loguea cada webhook recibido y su
  resolución/omisión (antes el `no hay login pendiente` / éxito eran mudos);
  (2) la app ya no traduce este fallo a "cancelled" silencioso, sino a un
  mensaje accionable; (3) se documentó la configuración del webhook en
  `docs/dev/SETUP.md` y su diagnóstico en `docs/ops/RUNBOOK.md`. **Configuración
  requerida en servidor:** activar la Webhook URL de Nango
  (`https://api.intellify.pro/api/tenant/oauth/webhook/nango`) + evento auth.

### Corregido
- **Login OAuth nativo (Android):** el polling a
  `/tenant/oauth/connect/login/status` fallaba por dos motivos: (1) moría con
  `AxiosError: Network Error` al volver del Chrome Custom Tab — la primera
  request tras retomar la WebView se aborta y, al no manejar errores de red, se
  tiraba todo el login; ahora esos errores se reintentan hasta el deadline. (2)
  se marcaba "cancelado" en el primer poll "pending" tras el cierre del tab,
  pero ese cierre también ocurre cuando el OAuth termina — el webhook de Nango
  a veces tardaba un instante en marcar `done` y el login se cancelaba igual;
  ahora se espera una ventana de gracia de 8 s antes de dar por cancelado. (3)
  además, el `tenant_oauth_router` verificaba el webhook contra
  `X-Nango-Signature`, que Nango genera como `sha256(secret+body)` (legacy) —
  el backend calcula un HMAC, así que nunca coincidía y el webhook moría en 401
  sin resolver el login. Ahora verifica `X-Nango-Hmac-Sha256` (HMAC-SHA256 hex),
  el header que coincide con el algoritmo usado.

### Agregado
- **Login con huella dactilar (app nativa Android):** el staff puede iniciar
  sesión con su huella en lugar de usuario+contraseña. En Settings se habilita
  "Acceso con huella" (genera un secreto cifrado en el Keystore bajo la huella
  y registra su hash en el backend); desde el login se entra con la huella sin
  escribir credenciales. Se pueden gestionar/revocar dispositivos. Backend:
  tabla `device_credentials` + endpoints `/api/auth/biometric/{enroll,login,devices}`
  (ver ADR-014). Plugin nativo `BiometricAuth` con `androidx.biometric`.

- **Plan y estado de suscripción en el menú del avatar:** el menú del usuario
  (frontend-tenant) muestra el plan al que está suscripto y su estado
  (Pendiente/Aprobado/Vigente). `/auth/me` ahora devuelve `requested_plan_id`,
  `subscription_status` y `plan_name`.

### Agregado
- **Gestión de suscripción por el admin del tenant:** el admin (p.ej. ius)
  puede modificar el **estado de la suscripción** del plan de cada usuario
  (`pending` → `approved`/`active`) desde la gestión de usuarios del panel
  (`PATCH /api/tenant/users/{username}`), además de editar/dar de baja
  usuarios. Ver ADR-013.

### Agregado
- **Asignación de suscripción en el alta por gmail (tenant ius):** al darse de
  alta por gmail/formulario se asigna el plan elegido (`mensual` → **Pro
  Mensual**, `anual` → **Pro Anual**), seedeados en el catálogo
  (`plan_pro_mensual` / `plan_pro_anual`). La resolución elige el plan pagado
  de la periodicidad en lugar del Plan Básico por defecto; queda en estado
  Pendiente y la aprobación es manual (ver ADR-013).

### Agregado
- **Borrado de usuario del propio tenant:** `DELETE /api/tenant/users/{username}`
  (admin del tenant), para quitar cuentas de prueba creadas por autoregistro/
  gmail en desarrollo. Siempre scoped al tenant; no permite borrarse a sí
  mismo.

### Agregado
- **Registro del plan solicitado en el alta (estado Pendiente):** al darse de
  alta un usuario por autoregistro (formulario "Crea tu cuenta" o gmail), el
  plan que quiere suscribirse se registra **sobre el usuario** en estado
  **Pendiente** (`requested_plan_id` + `subscription_status='pending'`). Cada
  usuario elige y paga su propio plan. El pase a aprobado/vigente es **manual**
  (super_admin) vía el nuevo endpoint `PATCH /api/admin/users/{username}/plan-request`
  (ver ADR-013). El detalle del tenant muestra las solicitudes pendientes por
  usuario y permite aprobarlas.
### Implementado
- Bot multi-canal: WhatsApp (Meta + Twilio), Telegram, Web (WebSocket), PWA
- Sistema RAG con ChromaDB y sentence-transformers
- Integración con Claude API (Anthropic) y Ollama como proveedores LLM intercambiables
- Gestión de bots, canales y clientes por propietario (JWT)
- Flujo conversacional progresivo para captura de datos (LeadTrackers)
- Push Notifications via VAPID para canal PWA
- Agente IUS para embudo de conversión de servicios legales laborales
- Dashboard frontend con React + Vite + Tailwind
- Docker Compose para entorno de desarrollo y producción

### Agregado
- **Pantalla de registro "Crea tu cuenta" en `frontend-tenant`** (`/registro`):
  autoregistro público de un admin del tenant con selección de plan
  (mensual/anual), login con Google y formulario nombre/correo/contraseña con
  términos — réplica del bloque de la landing ius. Se apoya en
  `POST /api/auth/register` (antes deprecado), que crea el usuario y devuelve
  token JWT + URL de pago de Mercado Pago del plan (`payment.url`).
- **Landing ius embebe el registro real (micro-frontend):** el bloque de
  registro estático de `sites/ius-landing/registro.html` (demo, no creaba
  cuentas) se reemplazó por el mismo `RegisterForm` del panel, compilado a un
  bundle autocontenido (`npm run build:embed` → `register-embed.js`, servido
  por la landing en `/register-embed.js`). El formulario crea el admin y
  redirige al pago real de Mercado Pago del plan; Google login idem al panel.
- **App Android nativa del staff de ius (ADR-007), Capacitor:** empaqueta el
  mismo panel de `frontend-tenant/` (`appId: ius.intellify.pro`, `appName:
  'ius Staff'`) tal cual, sin fork de build ni de componentes — un solo
  target (`npm run build:capacitor`), tenant fijo horneado en build vía
  `bake-tenant-config.mjs`, y todo lo nativo (back button, push, secure
  storage, status bar/splash) agregado como progressive enhancement detrás
  de `Capacitor.isNativePlatform()`. Comando `build-android` en
  `stack.dev`/`stack.prod`
- **Push a staff cuando un cliente escribe**, en los tres canales (Web,
  WhatsApp, Telegram): `notify_staff_of_client_message()` combina WS en
  tiempo real (`/ws/staff/chat/{bot_id}`) + push nativo/VAPID para staff en
  background o con la app cerrada
- **Push multi-plataforma:** `push_service.py` rutea notificaciones por
  `platform` (vapid/fcm/apns). Nuevo endpoint autenticado
  `POST /api/pwa/subscribe-staff` (deriva `user_id` siempre del JWT, nunca
  del body) para que el staff registre su device token nativo sin poder
  suscribirse con la identidad de otro miembro del staff
- JWT del staff en Capacitor Secure Storage (Keychain/Keystore) en nativo,
  no en `localStorage`
- Nuevas dependencias: `@capacitor/core`, `@capacitor/android`,
  `@capacitor/push-notifications`, `@capacitor/app`,
  `@capacitor/splash-screen`, `@capacitor/status-bar`,
  `capacitor-secure-storage-plugin`, `firebase-admin`, `aioapns`
- Migración Alembic: `push_subscriptions` extiende con `platform`,
  `device_token`, `user_id` (FK a users)
- Documentación: ADR-007 en `docs/dev/DECISIONS.md`, contratos WebSocket en
  `docs/dev/API.md`, modelo actualizado en `docs/dev/DATA_MODEL.md`. Estado
  y pendientes (prueba en dispositivo real, firma de release, iOS) en
  `docs/dev/MOBILE.md`.
- App del **cliente final** (quien le escribe al bot): proyecto aparte, no
  incluido acá

- **Branding de tenant autogestionable:** endpoints `POST /api/tenant/branding/logo`, `PATCH /api/tenant/branding`, `DELETE /api/tenant/branding/logo` para que el admin del tenant suba su logo, defina color principal y tagline. Se refleja en Landing y Login del frontend-tenant. El super_admin también puede editar branding desde el panel de administración general (`TenantDetail`). Nuevo componente `BrandingSection` en `frontend-tenant/src/pages/Settings.tsx`.

### Implementado
- Sistema de notificaciones toast (`useToast`) enganchado al interceptor de errores de `api.ts`: cualquier error de una petición al backend (validación, conflicto, red, etc.) ahora se le informa siempre al usuario, en vez de quedar solo en la consola del navegador (ej. dar de alta un usuario con un nombre ya existente no mostraba ningún aviso)

### Corregido
- Páginas HTML de las landings (`sites/*/nginx.conf`): no emitían
  `Cache-Control`, así que nginx aplicaba caché heurística y el navegador
  guardaba una copia por URL (query incluido). Tras un deploy, una URL ya
  visitada (p.ej. `registro.html?plan=anual`) podía seguir mostrando una
  versión vieja mientras otra no visitada (`?plan=mensual`) traía la actual —
  daba la impresión de que "sólo cambia el parámetro" pero una fallaba.
  Ahora todo `.html` de la landing se sirve con `Cache-Control: no-cache`
  (revalida por ETag); los assets estáticos mantienen `expires 1y, immutable`.
- Ruteo Traefik de las landings que comparten dominio con el tenant
  (`docker-compose.tenants.prod.yml` / `.local.yml`): los routers `landing-*`
  matcheaban una lista fija de paths, así que cualquier página `.html` nueva
  (p.ej. `contacto.html`) caía en el SPA del tenant y su nginx la reemplazaba
  por `index.html`, quedando "invisible". Ahora usan `PathRegexp(^/.*\.html$)`
  → cualquier `.html` de la landing la sirve su propio contenedor, sin
  editar la regla por cada archivo.
- Build Android nativo (`cmd_build_android` en `stack.dev`/`stack.prod`): no seteaba `VITE_STATS_TWO_COLS_MOBILE`, por lo que `bake-tenant-config.mjs` horneaba `statsTwoColsMobile: false` en el APK — el dashboard mostraba las stat cards en 1 columna en el celular en vez de 2, a diferencia de la web de `ius` (que sí seteaba `STATS_TWO_COLS_MOBILE=true` vía `docker-compose.tenants.*.yml`)
- Dropdown de tenant al crear un agente (`frontend/src/pages/Bots.tsx`): pedía `limit=200` al listar tenants, pero el backend (`GET /api/admin/tenants`) rechaza `limit>100` (422 Unprocessable Content), dejando el desplegable vacío
- Aislamiento de datos por agente en RAG (ChromaDB): cada documento ahora pertenece a un único bot_id, tanto en la ingesta como en la búsqueda/listado/borrado (antes la knowledge base era global y compartida entre todos los agentes)
- El entrenamiento configurado por agente (system_prompt/ius_config) ahora se aplica también en WhatsApp y Telegram (antes solo se usaba en el canal Web; los demás canales respondían con un prompt genérico igual para todos los agentes)
- Los endpoints de documentos (`/api/documents/*`, `/api/rag/*`) ahora requieren autenticación y ownership del bot; varios de ellos no requerían login en absoluto
- Service Worker de `frontend-tenant` (`public/sw.js`) cacheaba `tenant-config.js` con estrategia cache-first pese a que nginx lo sirve con `Cache-Control: no-store` — si un navegador lo pedía antes de que `TENANT_ID_<SLUG>` quedara bien seteado, quedaba pegado a esa respuesta vacía para siempre ("este contenedor no tiene un tenant configurado") aunque el servidor ya sirviera la config correcta. Ahora se excluye de la caché del SW y se bumpeó `CACHE_NAME` para invalidar las entradas ya guardadas
- Login OAuth con Google (panel y landing, ADR-012): el `sessionToken` que el backend creaba contra el Nango interno (`nango-server:8080`) no validaba en la instancia pública (`api.nango.intellify.pro`), así que el Connect UI moría con **401** en `wss://api.nango.intellify.pro/`. Al apuntar `NANGO_HOST` (`.env.prod`) a la URL pública, el backend crea la sesión sobre la misma instancia que consume el browser y el flujo funciona.

### Eliminado
- `/api/documents/*` y `/api/rag/*` (globales, sin bot_id) → reemplazados por `/api/bots/{bot_id}/documents/*`
- `POST /api/chat` y `POST`/`GET /api/webhook` (WhatsApp legacy) deprecados (410 Gone)
- Campo vestigial `Bot.knowledge_base_id` (nunca se llegó a usar)

---

## Formato

```
## [x.y.z] - YYYY-MM-DD

### Agregado
- Nuevas features

### Cambiado
- Cambios en features existentes

### Corregido
- Bug fixes

### Eliminado
- Features o endpoints removidos

### Breaking Changes
- Cambios que rompen compatibilidad
```
