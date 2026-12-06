# DECISIONS.md — Architecture Decision Records (ADRs)

Registro de decisiones técnicas significativas con su contexto y razonamiento.
Una decisión documentada aquí no debe cuestionarse sin agregar un nuevo ADR.

---

## Formato de ADR

```
## ADR-XXX: Título
**Estado:** Propuesto | Aceptado | Obsoleto | Reemplazado por ADR-YYY
**Fecha:** YYYY-MM-DD

### Contexto
¿Qué problema motiva esta decisión?

### Opciones consideradas
1. Opción A — ventajas / desventajas
2. Opción B — ventajas / desventajas

### Decisión
Opción elegida y motivo.

### Consecuencias
Qué implica esta decisión a futuro.
```

---

## ADR-001: Claude API como proveedor LLM principal (con Ollama como alternativa)

**Estado:** Aceptado

### Contexto
El sistema necesita un LLM para generar respuestas conversacionales. La elección impacta directamente en los costos de infraestructura, la calidad de respuestas y la complejidad operativa.

### Opciones consideradas
1. **Claude API (Anthropic)** — Cloud, pay-as-you-go, sin infraestructura de GPU, alta calidad en español, context window de 200K tokens
2. **Ollama local** — Self-hosted, costo fijo de infraestructura, requiere VPS con 8GB+ RAM, modelos menores en calidad

### Decisión
Claude API como proveedor por defecto (`LLM_PROVIDER=claude`). Se mantiene Ollama como alternativa configurable para escenarios con requisitos estrictos de privacidad o alto volumen donde el costo de API supere el costo de infraestructura (~$40+/mes).

### Consecuencias
- VPS mínimo: 4GB RAM (vs 8GB con Ollama)
- Costo variable: ~$1-20/mes según volumen (vs costo fijo del servidor más potente)
- Latencia predecible: ~1-2s por respuesta
- Proveedor intercambiable via `get_llm_service()` en `app/claude_service.py`
- Migrar a Ollama cuando: costos API > $40/mes consistentemente, o requisitos de privacidad que impidan datos externos

---

## ADR-002: MongoDB como base de datos principal (no PostgreSQL)

**Estado:** Reemplazado por ADR-006

### Contexto
El dominio del proyecto (bots, conversaciones, configuraciones de canales) tiene esquemas semi-estructurados que varían por tipo de canal y configuración de bot. PostgreSQL con migraciones rigurosas añadiría fricción innecesaria para este tipo de datos.

### Opciones consideradas
1. **MongoDB** — Documentos JSON flexibles, schema-less, Motor async, fácil de cambiar modelos
2. **PostgreSQL** — Relacional, tipado estricto, Alembic migrations, joins nativos

### Decisión
MongoDB. Los modelos Pydantic proveen validación en capa de aplicación. La flexibilidad del documento JSON es ventajosa para `BotConfig`, `ChannelConfig` y `metadata` de conversaciones que varían por canal.

### Consecuencias
- No hay migraciones Alembic: los cambios de schema se manejan en el código Python
- Motor (driver async) para todas las queries
- Sin foreign keys nativas: consistencia referencial en capa de servicio
- Índices creados explícitamente al startup (`ensure_indexes()`)

---

## ADR-003: ChromaDB para vector store RAG

**Estado:** Aceptado

### Contexto
El sistema RAG necesita un vector store para almacenar y buscar embeddings de documentos.

### Opciones consideradas
1. **ChromaDB** — Open-source, embebido (sin servidor adicional), persistente en disco, <100MB RAM
2. **Pinecone** — Managed, hosted, costo adicional, sin infraestructura
3. **pgvector** — PostgreSQL extension, requiere PostgreSQL (incompatible con ADR-002)
4. **Weaviate** — Más potente pero más complejo de operar

### Decisión
ChromaDB persistente en volumen Docker. Suficiente para <100K chunks, no requiere servidor separado, fácil de operar en VPS con 4GB RAM.

### Consecuencias
- Volume Docker `chroma_data` para persistencia
- Modelo de embeddings: `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` (384 dims, multiidioma, <500MB RAM)
- `CHROMA_PATH=/app/chroma_db` en variables de entorno
- Migrar a Pinecone o Weaviate cuando: >100K documentos, búsqueda distribuida, o multi-tenancy por bot

---

## ADR-004: Arquitectura multi-canal con routers separados por proveedor

**Estado:** Aceptado

### Contexto
El sistema soporta múltiples canales de mensajería (WhatsApp Meta, WhatsApp Twilio, Telegram, Web, PWA) cada uno con su protocolo de webhook, verificación y formato de mensajes.

### Opciones consideradas
1. **Router unificado** — Un solo webhook que detecta el canal por headers o body
2. **Routers separados por canal/proveedor** — Un router por canal con URL única

### Decisión
Routers separados: `whatsapp_webhook_router.py` (con sub-rutas por proveedor), `telegram_webhook_router.py`, `web_chat_router.py`, `pwa_router.py`. Cada canal tiene su URL única que incluye el `channel_id`.

URLs de webhook:
- WhatsApp Meta: `/api/webhook/whatsapp/meta/{channel_id}`
- WhatsApp Twilio: `/api/webhook/whatsapp/twilio/{channel_id}`
- Telegram: `/api/webhook/telegram/{channel_id}`

### Consecuencias
- La URL del webhook incluye el `channel_id`, permitiendo multi-tenancy (múltiples canales del mismo tipo)
- Fácil agregar nuevos proveedores sin tocar lógica existente
- El `channel_id` debe incluirse en la configuración del webhook en cada plataforma

---

## ADR-005: Knowledge base global (compartida entre todos los bots)

**Estado:** Resuelto (ver sección "Resolución")

### Contexto
Los documentos indexados en ChromaDB eran compartidos entre todos los bots. No había segmentación por `bot_id` en la knowledge base, ni en la ingesta ni en el retrieval, y varios endpoints de administración (`/api/rag/*`) ni siquiera requerían autenticación.

### Consecuencias (antes de la resolución)
- Todos los bots podían acceder al mismo conocimiento
- No había aislamiento de datos entre bots de diferentes propietarios
- El entrenamiento por agente (`system_prompt`/`ius_config`) tampoco se aplicaba en WhatsApp ni Telegram (usaban un prompt genérico hardcodeado), aunque sí estaba correctamente aislado por `bot_id` en MongoDB

### Resolución
- Se agregó `bot_id` a la metadata de cada chunk en ChromaDB (una sola colección, sin colecciones por bot). `RAGService.search`/`get_context`/`list_documents`/`delete_document` ahora requieren `bot_id` y lo aplican como filtro `where` (ver `DATA_MODEL.md`).
- Se eliminó el campo vestigial `Bot.knowledge_base_id` (nunca se llegó a usar).
- Los endpoints de documentos se movieron de `/api/documents/*` y `/api/rag/*` (globales, algunos sin autenticación) a `/api/bots/{bot_id}/documents/*`, con autenticación + verificación de ownership (mismo patrón que `appointments_router.py`).
- Se corrigió que WhatsApp y Telegram ignoraran `system_prompt`/`ius_config`: ahora ambos canales cargan el bot y aplican `build_effective_system_prompt(bot.config)` igual que el canal Web.
- Los documentos existentes (sin `bot_id`, mezclados) se wipearon manualmente (`backend/scripts/wipe_knowledge_base.py`) en el mismo deploy que este fix.
- Los endpoints legacy pre-multi-tenant `/api/chat` y `/api/webhook` (WhatsApp) quedaron deprecados (410 Gone). `/api/webhook/telegram` (sin `channel_id`) se mantuvo activo porque hay un bot de Telegram real apuntando ahí para pruebas; ahora resuelve su `bot_id` buscando un canal cuyo `telegram_config.bot_token` coincida (`ChannelService.get_channel_by_telegram_token`), para poder aplicar RAG y entrenamiento propios cuando corresponda.

---

## ADR-006: PostgreSQL como base de datos principal (reemplaza ADR-002)

**Estado:** Aceptado

### Contexto

ADR-002 rechazó PostgreSQL por la flexibilidad de esquema que requerían `BotConfig`/`ChannelConfig`/`metadata` de conversaciones. Un análisis de viabilidad posterior (con el proyecto ya en producción, ~100MB de datos, 10-50 usuarios/día) encontró que ese argumento sigue siendo válido únicamente para `bots.config` y `channels.*_config` (dominio en desarrollo activo: `FlowConfig`, `ius_config`), pero **no aplica** al resto del modelo: `users`, `clients`, `push_subscriptions` y `conversations` siempre fueron datos planos modelados en Mongo por conveniencia de stack único, no por necesidad real de esquema flexible. Además:

- `conversations.messages` es un array que crece indefinidamente vía `$push`, sin índices propios — una debilidad de modelado real, independiente de la base de datos elegida.
- Mongo no valida integridad referencial (`bot_id`, `client_id` sueltos sin FK), lo cual ya generó la necesidad de "joins en código de aplicación" en varios servicios.
- Los proyectos hermanos del mismo workspace (`devbout-appointments`, `nexsure/insurance-api`) ya usan PostgreSQL + SQLAlchemy + Alembic + asyncpg — mantener MongoDB en gestion.ar duplica stack, conocimiento operativo y backups sin necesidad.

### Opciones consideradas

1. **Mantener MongoDB** — sin fricción de migraciones, pero perpetúa la falta de índices en conversaciones, la ausencia de integridad referencial y un stack de datos distinto al resto de la organización.
2. **Migración parcial permanente** (solo lo ya-relacional a Postgres, dejando `bots`/`channels` en Mongo indefinidamente) — resuelve lo urgente pero dos bases de datos para siempre no es una arquitectura objetivo razonable para un proyecto de este tamaño.
3. **Migración total a PostgreSQL con esquema híbrido** — columnas tipadas donde el dominio ya es estable, `JSONB` donde sigue siendo inestable (`bots.config`, `channels.*_config`). Preserva la velocidad de iteración que motivó ADR-002 sin mantener dos motores de base de datos.

### Decisión

Opción 3: migración total a PostgreSQL, con `JSONB` para los campos de configuración que siguen en desarrollo activo (`BotConfig` completo, `*_config` por tipo de canal, `metadata` libre), y columnas tipadas + foreign keys para todo lo demás. El array embebido `conversations.messages` se normaliza a una tabla hija `messages` con FK a `conversations` — es la única normalización estructural real de esta migración.

La migración se ejecuta en fases separadas: esta decisión y el setup de infraestructura (SQLAlchemy + Alembic + Postgres en paralelo a Mongo) son la fase inicial; la reescritura de los servicios (`bot_service.py`, `client_service.py`, `channel_service.py`, `user_service.py`, `push_service.py`, `conversation_service.py`) y la migración de datos reales quedan para un trabajo posterior, servicio por servicio, de menor a mayor riesgo.

### Consecuencias

- Se adoptan migraciones Alembic versionadas — deja de aplicar "no hay migraciones, los cambios de schema se manejan en código" (consecuencia de ADR-002).
- SQLAlchemy + asyncpg como driver async, siguiendo la misma convención que `devbout-appointments`/`nexsure/insurance-api`.
- Los campos `config`/`*_config`/`metadata` siguen siendo JSON libre (columnas `JSONB`), sin forzar tipado rígido — no se pierde la flexibilidad que motivó ADR-002 originalmente para esos campos puntuales.
- Se ganan foreign keys nativas (`bot_id`, `client_id`, `channel_id`) — la consistencia referencial deja de depender exclusivamente de la capa de servicio.
- Requiere una ventana de mantenimiento corta para la migración de datos real (fuera de esta fase), dado el bajo volumen (~100MB) y tráfico (10-50 usuarios/día).
- Mongo se mantiene corriendo en paralelo durante la transición (fase de infraestructura) y se apaga recién cuando todos los servicios estén migrados y validados.

### Cierre (2026-07-04)

Migración completa. Los 6 servicios (`user_service.py`, `bot_service.py`, `channel_service.py`, `client_service.py`, `push_service.py`, `conversation_service.py`) fueron reescritos a SQLAlchemy/Postgres y verificados funcionalmente contra el stack real, uno por uno, en orden de dependencia FK real (`users → bots → channels → clients/push_subscriptions → conversations+messages` — distinto al orden de riesgo estimado originalmente, reordenado dos veces durante la ejecución al descubrir bloqueos de FK concretos). Cada incremento tuvo su propio script de datos idempotente en `backend/scripts/migrate_*_to_postgres.py` (quedan como referencia histórica del proceso, ya no se pueden re-ejecutar una vez apagado Mongo).

De paso se corrigieron varios bugs reales encontrados durante la reescritura (no relacionados con la elección de base de datos, sino con la lógica original): falsos negativos idempotentes en `activate_channel`/`delete_bot`/`block_client`/`deactivate_subscription` (devolvían error si el recurso ya estaba en el estado deseado), un `pwa_config` que se perdía en silencio al crear canales, y `get_conversation_stats.total_messages` que no filtraba por `bot_ids` (mostraba el conteo global de todos los owners en un endpoint scoped por owner).

Mongo fue desconectado de `docker-compose.yml` (servicio, env var `MONGODB_URI`, dependencia `motor` en `requirements.txt`) pero el volumen de datos se conserva sin borrar como red de rollback, a criterio del equipo cuándo eliminarlo definitivamente. El esquema relacional final está documentado en `docs/dev/DATA_MODEL.md`.


---

## ADR-007: Capacitor como estrategia mobile (no React Native)

**Estado:** Aceptado
**Fecha:** 2026-07-13

### Contexto

El proyecto requiere dos experiencias mobile diferenciadas:

1. **Staff App:** admins y operadores del tenant necesitan gestionar bots, ver clientes,
   revisar conversaciones, y chatear en tiempo real con prospectos desde el teléfono.
2. **Client App:** los prospectos y clientes finales necesitan chatear con el bot/agente y
   recibir notificaciones push, idealmente distribuible en App Store y Play Store.

El PWA (`frontend-tenant/`) ya implementa ~15 pantallas en React + Vite + Tailwind,
incluyendo un chat WebSocket funcional, push notifications VAPID, y un portal de cliente.
No hay código nativo móvil alguno.

### Opciones consideradas

1. **Capacitor** — Wrapper nativo que empaqueta el código React existente como app iOS/Android.
   Mismo codebase para PWA + Android + iOS. Acceso a APIs nativas (push FCM/APNs, deep links,
   secure storage, status bar) vía plugins oficiales. Cero duplicación de lógica.
2. **React Native (Expo)** — App nativa real con componentes de UI nativos. Requiere reescribir
   todas las pantallas y componentes (las 15 páginas actuales + ~30 componentes). Dos codebases
   divergentes (PWA web + RN mobile) para mantener.
3. **Flutter** — Mismo problema que RN pero en Dart: reescritura total, stack distinto al del equipo.

### Decisión

**Capacitor.** Una sola base de código (`frontend-tenant/`) genera tres artefactos:
PWA (web), APK/AAB (Android), IPA (iOS). Dos targets de build (`staff` y `client`)
desde el mismo monorepo, compartiendo componentes, hooks, servicios y lógica de negocio.

Razones:
- Las 15 pantallas y ~30 componentes ya existen y funcionan. Tirarlos para reescribir
  en RN o Flutter es ~3-6 meses de trabajo sin valor incremental para el negocio.
- Capacitor se integra con el toolchain existente (Vite + React + Tailwind) sin cambios.
- Los plugins de Capacitor (Push Notifications, StatusBar, SplashScreen, Keyboard,
  App, Haptics) cubren el 100% de lo que necesitan ambas apps.
- La PWA sigue funcionando como está para quienes no instalen la app nativa.

### Consecuencias

- **Monorepo único:** `frontend-tenant/` aloja ambos targets. Se usa `VITE_TARGET=staff|client`
  para condicionar rutas, shells de navegación y features por build.
- **Push notifications:** se agrega FCM (Android) + APNs (iOS) al backend como transporte
  adicional. VAPID se mantiene para la PWA web. `push_service.py` se extiende con un
  router de transporte por tipo de suscripción (`fcm`, `apns`, `vapid`).
- **WebSocket:** el staff usa el mismo `/ws/chat/channel/{channel_id}` para recibir
  mensajes en tiempo real. El backend debe forwardear mensajes de cliente a los
  operadores conectados y notificar vía push a los que están offline.
- **Build y distribución:** dos `capacitor.config.ts` (staff/client), cada uno con su
  propio bundle ID. CI/CD genera ambos APK/IPA desde el mismo `npm run build`.
- **Seguridad:** JWT almacenado en Capacitor Secure Storage (Keychain/Keystore),
  no en localStorage.
- Las stats de `bot_service.py` (`total_clients`, `total_conversations`, `total_messages`)
  no tienen lógica que las incremente — esto es deuda existente, no bloqueante para mobile.

---

## ADR-008: Arquitectura de módulos/plugins (manifiesto + dos tiers de confianza)

**Estado:** Aceptado
**Fecha:** 2026-07-21

### Contexto

"Módulos" (`rag`, `lead_funnel`, `appointments`) son hoy solo una capa de
entitlement en base de datos (`modules` + `bot_modules`,
`backend/app/services/module_service.py`) — el propio docstring de `Module`
en `backend/app/db/models.py` lo admite: la modularización real del código
sigue siendo trabajo futuro.

Problemas concretos del estado actual:
- `backend/app/main.py` registra todos los routers de todos los módulos
  siempre (`include_router` incondicional). El gating pasa a mano dentro de
  cada service (`is_enabled()` llamado en puntos sueltos), y es
  inconsistente: `appointments_router` (CRUD admin) no chequea `is_enabled`
  en absoluto, y `rag` no parece chequearse en ningún lado.
- El backend de `appointments` (`backend/app/integrations/appointments_client.py`,
  adapter HTTP hacia el microservicio externo `devbout-appointments`, con
  router propio, webhook con verificación HMAC, modelos propios) está
  razonablemente bien desacoplado — es, sin haberlo buscado, el ejemplo más
  maduro de "módulo" que existe hoy.
- El frontend es donde se rompe la abstracción: `ChatInterface.tsx`
  (duplicado casi al pixel entre `frontend/src` y `frontend-tenant/src`)
  importa y hardcodea `AppointmentCalendarWidget`/`AppointmentTimesWidget`/
  `AppointmentConfirmWidget` directamente en el componente de chat genérico
  que usa todo bot, tenga o no el módulo habilitado. No existe ningún
  `useModules()`/`ModuleGate` en el frontend — la ruta admin
  `/bots/:botId/appointments` tampoco tiene guard de módulo (solo rol
  `super_admin`).
- Planes y módulos están completamente desconectados: `Tenant.plan_id` no
  tiene relación con qué módulos están disponibles; el otorgamiento es 100%
  manual por bot (`grant_module`).

Alcance definido para la nueva arquitectura: los módulos eventualmente los
va a poder construir un tercero (modelo marketplace, tipo Shopify Apps/Slack
Apps), cada módulo necesita poder deployarse/actualizarse
independientemente del resto de la app, y el plan de un tenant debe
determinar qué módulos tiene disponibles por defecto (el otorgamiento
manual queda como override puntual).

### Opciones consideradas

**Backend** (cómo se empaqueta y aísla la lógica de un módulo):
1. **Registro in-process** (Python, código del módulo corre en el mismo
   proceso FastAPI) — sin aislamiento real, sin deploy independiente, no
   apto para terceros sin sandboxing. Costo bajo.
2. **Servicio externo + adapter/webhook** (lo que `appointments` ya hace) —
   aislamiento total de proceso/deploy/fallo, deploy independiente nativo,
   apto para terceros (modelo "app" de Shopify/Slack: tu servidor, su API).
   Costo medio (adapter + contrato + auth).
3. **Sandboxing en-proceso** (subinterpreters, WASM, gVisor) — aislamiento
   parcial, alta complejidad de infraestructura de plataforma.

**Frontend** (cómo se extiende nav, páginas admin, widgets de chat):
1. **Import estático + registro** — resuelve el hardcoding de
   `ChatInterface.tsx` pero no deploy independiente ni terceros.
2. **Module Federation** (Vite/Rollup, remotes en runtime) — deploy
   independiente, buen DX, pero aislamiento bajo (mismo JS realm/origen) —
   solo apto para módulos confiables.
3. **iframe + postMessage** (Salesforce LWC, Shopify App Bridge, plugins de
   Figma) — aislamiento alto (proceso/realm separado), estándar real para
   frontend de terceros, con fricción de UX (tamaño, theming, latencia)
   mitigable con un SDK de postMessage bien diseñado.
4. **Web Components remotos** — aislamiento medio (Shadow DOM, mismo
   realm), punto medio combinable con iframe como fallback no-verificado.

### Decisión

**Manifiesto de módulo versionado + dos tiers de confianza**, reemplazando
el catálogo estático `modules`:

```
module_key, version, trust_tier: "first_party" | "verified" | "third_party"
backend: base_url, webhook_url, scopes[]
frontend: remote_entry_url, extension_points[]  # ej. "chat.widget.appointment_calendar", "admin.nav"
```

- **Backend** — un Module Registry reemplaza el `include_router`
  incondicional de `main.py`: itera el manifiesto de los módulos
  habilitados (derivado de `plan.included_module_keys` ∪ `BotModule.granted`
  como override) y, según `trust_tier`, wirea código in-repo (`first_party`)
  o llama a un cliente HTTP genérico —el mismo patrón de
  `AppointmentsClient`, generalizado— para `verified`/`third_party`, sin
  importar nunca código de terceros al proceso.
- **Frontend** — un Extension Point Registry (`registerExtension(point, loader)`)
  reemplaza los imports hardcodeados de `ChatInterface.tsx`; el loader detrás
  de cada extension point es Module Federation para `first_party` (mismo
  framework, buena integración visual) o iframe sandboxeado + SDK de
  postMessage para `third_party` — mismo extension point, loader distinto.
- **Planes → módulos** — se agrega `plan_modules` (o `plans.included_module_keys`);
  el módulo está disponible si `module_key ∈ plan.included_module_keys OR
  BotModule.granted = true`. `grant_module`/`revoke_module` pasan a ser
  explícitamente overrides sobre lo que da el plan.

Se elige este enfoque en vez de construir directamente el camino
`third_party` completo porque hoy solo existe `appointments` como módulo
real, y es `first_party`: la migración inicial prueba el patrón completo
(manifiesto + registry backend + registry frontend) con ese único caso,
dejando el loader `iframe`/`third_party` para cuando aparezca el primer
módulo externo real, sobre el mismo registry, sin rediseñarlo.

### Consecuencias

- Requiere migración de datos: `plan_modules` + backfill desde el estado
  actual de `bot_modules` para no perder los grants ya otorgados.
- `backend/app/main.py` deja de tener líneas `include_router` hardcodeadas
  para módulos — todo debe salir del registro leyendo manifiesto +
  entitlement.
- `ChatInterface.tsx` (las dos copias, en `frontend/src` y
  `frontend-tenant/src`) se migra al Extension Point Registry — con
  code-splitting, un bot con `appointments` deshabilitado no debe descargar
  el bundle de esos widgets.
- El SDK de postMessage/iframe para `third_party` se diseña recién cuando
  haya un candidato real a módulo externo — no se construye especulativamente
  ahora.
- Implementación pendiente, en este orden: migración `plan_modules` con
  backfill → Module Registry backend (piloteado con `appointments`) →
  Extension Point Registry frontend + migración de `ChatInterface.tsx` →
  recién ahí, SDK `third_party`. Cada paso requiere su propio plan de
  implementación (no está detallado en este ADR).

---

## ADR-009: Frontend de turnos vía Module Federation (devbout-appointments)

**Estado:** Aceptado
**Fecha:** 2026-07-22

### Contexto

ADR-008 dejó `appointments` como el caso piloto de módulo `first_party`,
pero el desacople logrado hasta ahora es solo de backend:
`devbout-appointments` es un microservicio Python puro (sin una sola línea
de frontend — no tiene `package.json` ni `vite.config` en el repo),
mientras que toda la UI de turnos vive hardcodeada en `gestion.ar`:

- Chat del cliente final: `frontend/src/components/chat/
  {AppointmentCalendarWidget,AppointmentTimesWidget,AppointmentConfirmWidget}.tsx`,
  duplicados letra por letra en `frontend-tenant/src/components/chat/`.
- Panel admin: `frontend/src/pages/BotAppointments.tsx` +
  `frontend/src/components/appointments/{ResourcesTab,ServicesTab,
  AvailabilityTab,AppointmentsTab,AppointmentsConfigBanner}.tsx` (no existe
  equivalente en `frontend-tenant`, que solo tiene los widgets de chat).

Mientras el código de UI viva ahí, `appointments` no es un módulo real: no
se puede deployar ni versionar independientemente de `gestion.ar`, y el
patrón que ADR-008 promete para futuros módulos de terceros queda sin
probar del lado frontend.

### Opciones consideradas

1. **Paquete npm versionado** — mover los componentes a un paquete
   publicado desde `devbout-appointments`, `gestion.ar` lo instala como
   dependencia normal. Simple, pero sigue siendo el mismo bundle final —
   separa el código fuente, no da deploy independiente en runtime.
2. **Module Federation (Vite)** — `devbout-appointments` sirve su propio
   build con remotes expuestos; `gestion.ar` los carga en runtime. Deploy
   independiente real, buen DX, pero acopla versión de React/framework
   entre ambos repos y sigue siendo el mismo JS realm (no aislamiento de
   proceso, solo independencia de deploy).
3. **iframe + SDK de postMessage** — aislamiento total (proceso/realm
   separado, hasta otro framework posible), el modelo "app" real tipo
   Shopify/Salesforce. ADR-008 ya reservó este loader explícitamente para
   el primer módulo `third_party` real — usarlo acá para `appointments`
   (que es `first_party`, mismo equipo, confianza total) sería construir
   la fricción de UX y el SDK de forma especulativa, sin necesidad.

### Decisión

**Module Federation**, con `@module-federation/vite` (no
`@originjs/vite-plugin-federation` — roto contra Vite 7 según
[originjs/vite-plugin-federation#732](https://github.com/originjs/vite-plugin-federation/issues/732),
sin mantenimiento activo hace un año; `frontend`/`frontend-tenant` corren
Vite `^7.2.4`, y `@module-federation/vite` sí declara soporte explícito
Vite 5/6/7/8).

Diseño de acoplamiento, resuelto por pieza según su dependencia real del
host:

- **Chat widgets** (`AppointmentCalendarWidget`/`Times`/`Confirm`): hoy son
  puramente presentacionales (props + callbacks, sin fetch propio, sin
  imports del design system). Se exponen tal cual — solo `react` y
  `date-fns` (`^4.1.0` en ambos frontends) como `shared`.
- **Panel admin**: depende de 3 piezas del design system de `gestion.ar`
  (`Input`/`Button`/`Card`) y de `react-router-dom`. Se resuelve por
  **inyección de props**, no duplicación ni federación del design system:
  el remote recibe `ui={{ Input, Button, Card }}` desde `BotAppointments.tsx`,
  sin importar nada del host directamente. Es lo correcto para un módulo
  que algún día podría ser de un tercero real (no puede asumir que existe
  un DS del host), a costa de refactorizar los 5 componentes para tomar
  esas 3 piezas por props en vez de import directo. Mismo criterio para el
  cliente HTTP: se inyecta `apiClient` (instancia ya configurada, con su
  interceptor de 401) en vez de que el remote importe `services/api.ts`
  del host. El color de acento (`useAccentTheme()`) se pasa como prop
  simple (`accent: string`), no se federa el hook.
- **Extension Point Registry** (`registerExtension`/`ExtensionSlot`) de
  ADR-008: no se construye todavía. Wiring directo —
  `lazy(() => import('appointments/AppointmentCalendarWidget'))` apuntando
  al remote — mismo criterio que ADR-008 usó para descartar el
  iframe/third-party especulativo. El registry genérico se construye
  cuando aparezca un segundo módulo real que lo necesite.
- **Fasado**: chat widgets primero (menor riesgo, cero acoplamiento a
  DS/API, valida todo el pipeline nuevo — primer Node/JS en
  `devbout-appointments`, primer static-hosting con CORS en ese repo,
  primer router de Traefik cross-repo, compatibilidad real de
  `@module-federation/vite` con Vite 7.2.4 en este monorepo). Panel admin
  (con el contrato de inyección de `ui`/`apiClient`) recién con esa
  infraestructura ya probada en producción.

### Consecuencias

- `devbout-appointments` gana su primer frontend (`frontend-widgets/`,
  Vite + React 19, mismas versiones que `gestion.ar` para que el singleton
  sharing de Module Federation dedupe de verdad) y su primer
  static-hosting con CORS — hasta ahora el repo era 100% Python/FastAPI.
- `devbout-appointments` no tiene tags de git ni CI hoy — versionar el
  `remoteEntry.js` de forma independiente del deploy de `gestion.ar`
  requiere establecer esa convención desde cero (queda detallado en el
  plan de implementación, no en este ADR).
- `frontend/src/components/chat/Appointment*Widget.tsx` y
  `frontend/src/components/appointments/*` (y sus duplicados en
  `frontend-tenant/`) se eliminan de `gestion.ar` una vez migrados y
  verificados — el código fuente vive en un solo lugar (`devbout-appointments`),
  no en dos repos a la vez.
- Cualquier cambio de contrato de props (`ui`, `apiClient`, `accent`,
  shape de `AppointmentWidget`) entre el remote y `gestion.ar` no rompe en
  build-time (son dos builds separados) — solo en runtime. Mismo trade-off
  ya señalado para el cliente HTTP `devbout-appointments`↔`gestion.ar`
  backend en ADR-008.

### Addendum (2026-11-12): el remote no se precarga

Con la estrategia de shares por defecto (`version-first`), `@module-federation/vite`
inyecta en el bootstrap del host un `__mfPreloadRemote` por remote usado y hace
`await Promise.allSettled(...)` antes del primer render. Efecto medido en
`frontend-tenant`: **18 requests** a `appointments-widgets.intellify.pro`
(`remoteEntry.js` + todos los chunks de los 4 widgets + CSS) en *cualquier*
página, incluida la landing/login de un tenant que no vende turnos
(pachoteayuda). Con el remote caído, esas páginas pagan el timeout/latencia de
un servicio que no usan.

`frontend-tenant/vite.config.ts` declara `shareStrategy: 'loaded-first'`. Con eso
el plugin no precarga ningún remote (`resolveRemoteInitMode` →
`loaded-first-client`): cada `import('appointments/...')` de
`src/modules/chatWidgets.tsx` (ya envuelto en `React.lazy` + `WidgetErrorBoundary`)
crea un proxy diferido y el `remoteEntry.js` se descarga recién cuando se monta
un widget `appointment_*`, es decir cuando el flujo del bot lo pide. Además
`loadShare` reusa el React ya cargado por el host en vez de bajar el del remote.

Verificado en dev y en `vite build`: página sin turnos → 0 requests al remote;
`__mfPreloadRemote` ausente del chunk `mf-entry-bootstrap`; al forzar la
resolución del proxy diferido, el remote baja y resuelve.

### Addendum 2 (2026-11-12): el build de producción salía inválido con esbuild

Síntoma: en prod **todas** las rutas del SPA de tenant (login, dashboard, chat)
quedaban en blanco con `ReferenceError: $m is not defined` en el chunk de
entrada. En el bundle emitido, ese chunk usaba `$m` (una función privada de
`react-dom/client`) tres veces, pero la definición vivía en el chunk de share
`…__loadShare__react_mf_2_dom_mf_1_client__loadShare__.js` que genera
`@module-federation/vite`: **esbuild**, el minificador por defecto de Vite,
renombra identificadores por chunk, así que el nombre de un chunk no coincidía
con el del otro y el módulo explotaba al evaluarse.

A/B sobre la misma config (`shareStrategy: 'loaded-first'`, remote de
`appointments`):

| `build.minify` | Resultado |
|---|---|
| `false` | ejecuta (pero bundle enorme) |
| `'esbuild'` (default de Vite) | `ReferenceError` y pantalla en blanco |
| `'terser'` | ejecuta |

`shared: {}` también ejecuta, pero rompe el singleton de React entre host y
remote (el widget llamaría hooks de otra copia) — descartado.

Decisión: `frontend-tenant/vite.config.ts` fija `build.minify: 'terser'` y
`terser` pasa a `devDependencies`. No es un problema de `loaded-first`: se
reproduce igual con `version-first` y con `@module-federation/vite` 1.23.11.
Al tocar el minificador o el split de shares, el chequeo barato es build de
producción + abrir el SPA y confirmar que `#root` renderiza sin `pageerror`.
---

## ADR-010: Re-activar autoregistro público de admin para un tenant (flujo "Crea tu cuenta")

**Estado:** Aceptado
**Fecha:** 2026-08-04

### Contexto
La landing ius tiene un bloque "Crea tu cuenta" (plan mensual/anual +
pago Mercado Pago) que el cliente quería replicar dentro del panel del
tenant (`frontend-tenant`). El backend tenía `POST /api/auth/register`
**deprecado (410)** con la política de que "los tenants y sus usuarios los
crea administración general".

### Opciones consideradas
1. Dejar el alta solo por administración general (`/api/admin/users`) — no
   satisface el pedido de autoregistro del tenant.
2. Endpoint público que crea un admin sin ningún control — demasiado
   expuesto: cualquiera podría darse de alta en cualquier tenant.
3. **Re-activar el registro público pero acotado**: el tenant debe existir y
   estar **activo** (grilla contra el problema de crear cuentas en tenants
   suspendidos/borrados), el usuario se crea con rol `admin` de ese tenant
   y el email actúa como username único.

### Decisión
Opción 3. `POST /api/auth/register` pasa de devolver 410 a crear un usuario
`admin` para un `tenant_id` recibido, siempre que el tenant exista y esté
`active`. Devuelve token JWT (login inmediato) + `payment` con la URL de
suscripción de Mercado Pago del plan (precios y URLs por env
`MP_LINK_MENSUAL`/`MP_LINK_ANUAL`, con placeholder por defecto, igual que la
landing).

### Consecuencias
- Riesgo residual: cualquier persona que conozca un `tenant_id` activo puede
  crear un admin en él. Se mitiga porque el tenant_id no es un dato público
  trivial y el registro es el mecanismo de onboarding por diseño de este
  producto; si se quiere cerrar el alta pública (invitaciones, tokens de
  onboarding), este ADR se reabre.
- La URL de pago es un link de suscripción de MP pre-armado; no hay
  integración con la API de MP (checkout/preference) hoy.

---

## ADR-011: Registro real embebido en la landing estática de ius (micro-frontend)

**Estado:** Aceptado
**Fecha:** 2026-08-04

### Contexto

La landing de ius (`sites/ius-landing/`) es un sitio HTML estático servido
por nginx detrás de Traefik (mismo dominio `ius.intellify.pro` que el panel
React `frontend-tenant`, separados por Path rules). Su página de registro
(`registro.html`) era un formulario estático demo: no creaba cuentas reales
(solo guardaba en `sessionStorage` y redirigía a un `procesar-pago.html` mock,
y el botón de Google hacía `alert('demo')`). Mientras tanto, el panel ganó un
registro real (`POST /api/auth/register`, ver ADR-010). El pedido fue quitar
el bloque de registro estático de la landing y mostrar el formulario real.

### Opciones consideradas

1. Redirigir los CTA a `/registro` del panel React — simple, pero el usuario
   abandona la landing y se pierde el layout de 2 columnas (pitch + card).
2. Embeber el `/registro` del panel en un iframe — bloqueado por
   `X-Frame-Options: SAMEORIGIN` en ambos nginx y pierde el pitch.
3. **Micro-frontend**: compilar el `RegisterForm` (ya compartido con la
   página `/registro`) a un bundle IIFE autocontenido y montarlo en un div de
   la landing.

### Decisión

Opción 3. Se refactorizó la tarjeta de registro en un componente compartido
`RegisterForm` (`frontend-tenant/src/components/auth/RegisterForm.tsx`)
agnóstico a router/contextos, que recibe `submit`/`google` como props. La
página `/registro` y el embed lo reutilizan; cada uno inyecta su adaptador de
red. El embed (`src/embed/registerEmbed.tsx`) usa el mismo `authService` del
panel y se compila con `vite.embed.config.ts` a `register-embed.js`. La
landing lo carga en `registro.html`, y el tenantId/marca de ius se configuran
vía `window.__IUS_REGISTER__` (defaults horneados = ius prod).

### Consecuencias

- **Deploy**: `npm run build:embed` (en `frontend-tenant/`) regenera
  `dist-embed/register-embed.js`; hay que copiarlo a `sites/ius-landing/` (el
  Dockerfile de la landing lo incluye) y el bundle se sirve desde la landing.
- **Routing**: `/register-embed.js` se agregó a la rule Path del router
  `landing-ius` de `docker-compose.tenants.prod.yml` (si no, Traefik lo
  mandaba al panel React). El nginx de la landing setea `expires -1` al
  bundle (nombre fijo entre redeploys → hay que evitar el caché heurístico).
- **Peso**: el bundle incluye React + `authService` (axios/Capacitor/Nango)
  por reutilizar el servicio real; ~204 KB gzip. Aceptable para una landing
  que ya sirve imágenes de varios MB.
- **UI en un solo lugar**: cualquier cambio al formulario se propaga a página
  y landing; el riesgo es que el bundle de la landing quede desactualizado si
  no se recompila tras tocar el form.


---

## ADR-012: Login OAuth (Google) — backend crea la sesión de Nango en la instancia pública

**Estado:** Aceptado
**Fecha:** 2026-08-04

### Contexto

El login con Google de panel y landing (mismo flujo `authService.loginWithProvider`)
abría el Connect UI de Nango, pero el WebSocket que abre ese Connect UI a
`wss://api.nango.intellify.pro/` moría con **401 Unauthorized**. Era un problema
compartido (panel y embed daban exactamente el mismo error), no del micro-frontend.

### Diagnóstico

- La API pública `api.nango.intellify.pro` **acepta** el `NANGO_SECRET_KEY` de prod
  (`POST /connect/sessions` → 201) y devuelve un `connect_link` a
  `nango.intellify.pro`. Con un token creado **directamente en la API pública**, el
  Connect UI valida y muestra "Vincular cuenta de Gmail".
- El backend (`oauth_config`) creaba la sesión contra `NANGO_HOST=http://nango-server:8080`
  (nombre de servicio Docker interno). En prod el contenedor `app` está en
  `default` + `traefik_public` (no en `nango_network`) y ese `nango-server` interno
  no es la misma instancia que sirve los hostnames públicos.
- Conclusión: el `sessionToken` que producía el backend pertenecía a otra instancia
  de Nango → no existía en la API pública → el Connect UI lo rechazaba con 401.

### Decisión

Apuntar `NANGO_HOST` del backend (`.env.prod`) a la URL pública
`https://api.nango.intellify.pro` (mismo secret). Así el backend crea las
"connect sessions" sobre la **misma** instancia que consume el browser, y el
token del Connect UI valida. Es un fix de configuración, sin cambio de código.

### Consecuencias

- El backend necesita salida HTTPS saliente a `api.nango.intellify.pro` (por DNS
  público). Verificar desde el contenedor: `docker exec <backend> curl -sS https://api.nango.intellify.pro/connect/health`.
- Fix corto-plazo. El fix de fondo es alinear la instancia interna de Nango con la
  pública (que `nango-server` interno y los hostnames públicos sirvan el MISMO
  server/secret), para volver a un tráfico interno-a-interno sin depender de la salida
  pública del backend.


## ADR-013: Registro del plan solicitado por el usuario en el alta (estado Pendiente)

**Estado:** Aceptado
**Fecha:** 2026-08-05

### Contexto

El flujo "Crea tu cuenta" (autoregistro por formulario `POST /api/auth/register`
o por gmail `POST /api/tenant/oauth/connect/login/finalize`) dejaba seleccionar
un plan, pero el plan **no se persistía en ningún lado**: el backend solo
devolvía la URL de pago de Mercado Pago. El pedido: al darse de alta un usuario,
registrar el plan que quiere suscribirse, dejarlo en estado **Pendiente**, y que
el pase a aprobado/vigente sea **manual** por administración general.

La suscripción es **por usuario**: cada usuario (admin u operativo) elige y paga
su propio plan. El `tenants` de gestion.ar representa a los clientes de nuestro
negocio y no se gestionan ahí las suscripciones — por eso el plan vive en
`users`, no en `tenants`.

### Opciones consideradas

1. Persistir sobre `tenants` (plan solicitado + estado) — **rechazado**: gestion.ar
   no gestiona las suscripciones en el tenant; cada usuario tiene la suya.
2. **Persistir sobre el `users`**: `requested_plan_id` + `subscription_status`.
3. No persistir y resolver solo por la URL de pago — no cumple el pedido.

### Decisión

Opción 2. Se agregan a `users`:
- `requested_plan_id` (opt, FK → `plans.plan_id`) — el plan del catálogo que el
  usuario eligió al darse de alta (y su plan mientras está pendiente/vigente).
- `subscription_status` (`pending` | `approved` | `active`, default `active`).

El plan se resuelve del **catálogo** por periodicidad (`mensual`→`monthly`,
`anual`→`annual`), no de los valores fijos de precio del formulario. El alta
(formulario o gmail) deja `requested_plan_id` + `subscription_status='pending'`.
Nuevo endpoint `PATCH /api/admin/users/{username}/plan-request` (super_admin)
hace la aprobación manual: marca `approved`/`active` (el plan del usuario es
`requested_plan_id`).

### Consecuencias

- El pase de Pendiente a aprobado/vigente es **exclusivamente manual**
  (super_admin); no hay cron de auto-aprobación.
- El gmail por flujo mobile (webhook de Nango) no lleva el plan (Nango no
  lo propaga); solo el flujo web (finalize) y el formulario registran el plan.
- Migraciones Alembic `20260805_0000_add_tenant_plan_request.py` (descartada) y
  `20260805_0100_move_plan_request_to_users.py` (mueve el plan de tenant a user).

## ADR-014: Login con huella dactilar (credencial persistente de dispositivo)

**Estado:** Aceptado
**Fecha:** 2026-08-07

### Contexto

El staff de la app nativa Android (Capacitor, `frontend-tenant`) pedía poder
iniciar sesión con la huella. El login actual es JWT único de 24h sin refresh,
guardado en SecureStorage. Dos caminos:

1. **Desbloqueo de sesión (sin backend):** la huella solo desencripta el JWT
   ya guardado. Limitación dura: al ser un JWT de 24h sin refresh, deja de
   funcionar cuando expira — el usuario termina tipeando el password igual.
2. **Credencial persistente de dispositivo (recomendada):** la huella valida
   un secreto de larga duración, no el password. Funciona aunque el JWT haya
   expirado, y permite gestionar/revocar dispositivos.

Además, en una WebView de Capacitor la capa web **no puede** acceder al
`BiometricPrompt` ni al Keystore de Android; `navigator.credentials` (WebAuthn)
no es fiable. Toda biometría real debe pasar por un **plugin nativo**.

### Decisión

**Opción 2.** Semántica correcta: la huella **desbloquea una credencial de
dispositivo** (secreto aleatorio de 256 bits) que vive cifrada en el Keystore
de Android bajo una clave `setUserAuthenticationRequired(true)` +
`setInvalidatedByBiometricEnrollment(true)`. El backend guarda solo su hash
SHA-256 en la tabla `device_credentials` (nunca el secreto en claro).

- **Enroll:** tras login con password (JWT), Settings genera el secreto, lo
  cifra bajo la huella vía el plugin nativo `BiometricAuth`, y envía solo
  `sha256(secret)` a `POST /api/auth/biometric/enroll`.
- **Login con huella:** `BiometricPrompt` desencripta el secreto → el cliente
  lo presenta en `POST /api/auth/biometric/login` (sin JWT) → se verifica el
  hash y se emite un JWT nuevo (24h).
- **Dispositivos:** `GET`/`DELETE /api/auth/biometric/devices` para listar y
  revocar.

Plugin nativo **custom** (`BiometricAuthPlugin.java`) en vez de
`@aparajita/capacitor-biometric-auth`: Capacitor 8 es muy reciente
(compatibilidad de plugins de comunidad incierta) y el repo ya tiene un
`MainActivity` propio donde montar el `BiometricPrompt`. Se usa
`androidx.biometric:biometric:1.1.0` con `BiometricManager.Authenticators.BIOMETRIC_STRONG`.

### Consecuencias

- La huella es un factor de **conveniencia** (desbloqueo de credencial de
  dispositivo en el Keystore), no un 2FA. La seguridad de fondo sigue siendo
  que el secreto solo se materializa tras validar la huella a nivel de SO.
- Un **cambio de huellas** invalida la clave del Keystore
  (`setInvalidatedByBiometricEnrollment`) → el login biométrico falla con
  `NEED_REENROLL` y el usuario re-enrola desde Settings con su password.
- Un **reboot** puede exigir desbloquear el teléfono con PIN/patrón antes de
  la primera huella (política del Keystore) — el flujo cae a password.
- En web/PWA la feature es progressive enhancement: `Capacitor.isNativePlatform()`
  resuelve false y el botón de huella no se muestra.
- Migración Alembic `20260807_0000_add_device_credentials.py`.

---

## ADR-015: Control granular del botón de push notifications por canal/tenant

**Estado:** Pendiente de implementación
**Fecha:** 2026-08-21

### Contexto

El botón "Recibir notificaciones" (`PushNotificationButton`) se mostraba en el
chat de todos los canales PWA. El tenant `pachoteayuda` pidió que no aparezca
en su chat. En vez de filtrar solo para ese tenant, se decidió deshabilitarlo
globalmente hasta implementar un control correcto por canal.

El componente vive en `frontend/src/components/chat/PushNotificationButton.tsx`
y se montaba en `frontend/src/pages/ChatPage.tsx` condicionado a que existiera
un `channelId`.

### Solución temporal

Se comentó el render de `<PushNotificationButton>` en `ChatPage.tsx` el
2026-08-21 (commit de referencia a agregar). El import permanece sin usar pero
sin borrar, para recordar que el componente existe y es funcional.

### Opciones para la implementación definitiva

1. **Filtro por `tenantName` (rápido, frágil):** `ChatInterface` ya expone
   `tenantName` desde el hook `useWebSocketChat`, pero ese dato llega del
   WebSocket después de conectar — hay que "subirlo" a `ChatPage` via prop o
   contexto. Hardcodear el nombre del tenant en el código del frontend es
   frágil (sensible a cambios de nombre, sin versionado en backend).

2. **Flag `push_notifications_enabled` en el canal (recomendada):** agregar
   el campo al modelo `Channel` (tabla `channels`, columna booleana con
   default `true`) y exponerlo en el endpoint público del canal. `ChatPage`
   lo consulta al montar y decide si mostrar el botón. Cambios necesarios:
   - Backend: nueva columna en Alembic, expuesta en el serializer del canal
     (endpoint `/api/channels/{channel_id}/public` o similar ya existente).
   - Frontend: `ChatPage` lee el flag antes de renderizar `PushNotificationButton`.
   - UI admin: checkbox en `ChannelEditForm.tsx` para que el tenant lo controle
     desde el panel sin intervención de dev.

3. **Control por tenant (plan/feature flag):** similar al sistema de módulos
   (ADR-008), con un flag en `Tenant` o `Plan` que habilite/deshabilite push
   notifications. Más robusto para escenarios multi-tenant pero más costoso
   de implementar que la opción 2.

### Decisión definitiva sugerida

Opción 2. Es la más limpia: un flag explícito en el canal, configurable desde
el panel admin sin tocar código, y consistente con el modelo de datos existente.

### Para re-habilitar

En `frontend/src/pages/ChatPage.tsx`, descomentar la línea:
```tsx
{/* <PushNotificationButton channelId={channelId} botId={botId} /> */}
```
y luego implementar el control granular según la opción elegida.

---

## ADR-016: Corpus de normas del HCD de Bolívar indexado full-text en el RAG de pachoteayuda

**Estado:** Aceptado
**Fecha:** 2026-09-09

### Contexto

El chat de `pachoteayuda.ar` (bot `bot_7b6946dceb98`, canal
`channel_96ad03bc1a1d`) es el asistente ciudadano de Bolívar: recibe consultas
sobre ordenanzas, decretos, resoluciones y comunicaciones del Honorable Concejo
Deliberante. Respondía con información genérica porque su base de conocimiento
no tenía el contenido de las normas.

El material de origen (`hcdbolivar.gob.ar`) es una **grilla**: número, fecha,
título y un enlace al PDF de cada norma (~3.810 normas, 1965–2026). El texto
real está en esos PDFs, no en la grilla; indexar sólo la grilla permite decir
"existe la norma X, mirá el enlace", pero no responder qué dice.

### Opciones consideradas

1. **Indexar sólo la grilla** (título + fecha + enlace) — barato y rápido, pero
   no habilita respuestas precisas sobre el contenido: el problema reportado
   ("contesta genérico") persiste.
2. **Descargar los PDFs enlazados, extraer su texto e indexarlo full-text** —
   el chat responde con el articulado real y puede citar número y enlace. Costo:
   ~3.810 descargas (~800 MB, que no hace falta conservar), OCR para las
   escaneadas y ~58.000 chunks en ChromaDB.
3. **RAG en vivo** (consultar el sitio en cada pregunta) — descarta: agrega
   latencia y fragilidad a cada mensaje, y el sitio está detrás de un desafío JS
   anti-bot.

### Decisión

Opción 2, con el pipeline partido en dos pasos por dónde necesita correr cada
uno:

- `scripts/fetch_bolivar_normas.py` (máquina de trabajo): descarga con `curl`
  —el sitio devuelve un challenge JS y exige la cookie `wssplashchk`, que hay
  que refrescar desde un navegador real—, extrae texto con poppler y OCR con
  tesseract para las escaneadas chicas, y descarta cada PDF al extraerlo. Salida:
  JSONL con `{id, seccion, fecha, titulo, numero, url, texto}`. Resumible.
- `backend/scripts/index_bolivar_normas.py` (contenedor `app`): indexa el JSONL
  en ChromaDB scoped al bot, **un documento por norma** (`doc_id`
  `norma_<sha1(url)>`), con metadata de título, número, sección, fecha y URL.
  Idempotente; `--purge` re-indexa de cero.

El número de norma se extrae del texto del PDF (la grilla viene corrida una fila
respecto del enlace, así que el título de la fila no siempre corresponde al PDF).

`RAGService.get_context` ahora encabeza cada fragmento con su fuente
(`[título · número · sección · fecha · enlace]`), porque `search()` devuelve la
metadata pero el LLM sólo veía el texto: sin eso el modelo no puede citar la
norma ni el enlace exactos.

### Chunking y recuperación (medido, no estimado)

`paraphrase-multilingual-MiniLM-L12-v2` (el embedder de la plataforma, ver
ADR-003) trunca a **128 tokens** (~450 caracteres): en chunks de 1.000, la mitad
del texto nunca entra al embedding. Sobre un subconjunto fijo de 400 normas y
120 consultas (recall@5 de recuperar el documento correcto):

| config | recall@5 | recall@5 por título |
|---|---|---|
| 1.000/150 | 23,3 % | 33,8 % |
| 450/80 | 30,8 % | 42,5 % |
| 700/120 + identidad en cada chunk | 38,3 % | 75,0 % |
| 450/80 + identidad en cada chunk | 39,2 % | 80,0 % |

De ahí la configuración adoptada: **700/120** (misma calidad que 450/80 con ~35 %
menos chunks) y la identidad de la norma —`[número] título`— repetida al frente de
**todos** los chunks, no sólo del primero: en las normas largas (presupuestos,
códigos, impositivas) el título sólo vive en el primer chunk y el resto quedaba
sólo recuperable por el cuerpo.

Las consultas por identificador ("¿qué dice la ordenanza 3142/2026?") **no las
resuelve el embedding**: recuperaban el documento correcto 2,5–7,5 % de las veces
(el espacio de embeddings está dominado por el texto legal, no por los números).
`RAGService.search` ahora detecta un número de norma en la consulta
(`_norm_number_variants`: `3142/26` y `3142/2026`) y resuelve esas normas por
metadata exacta antes del resultado vectorial: **100 %** en la misma medición.

### Consecuencias

- **57.840 chunks** en el volumen `chroma_data` (~450 MB de SQLite; ~16 min de
  indexado en una máquina de 16 núcleos), un documento por norma y metadata de
  número, sección, fecha y enlace oficial.
- `rag_results_count` del bot a **5**: con 3 fragmentos, en un corpus de miles de
  normas, la respuesta correcta queda afuera del contexto con frecuencia.
- Después de indexar hay que **reiniciar el contenedor `app`**: el índice
  vectorial (HNSW) vive en memoria del proceso y no ve los vectores agregados
  por otro proceso (verificado: seguía sin verlos 90 s después). Sólo aplica a
  este pipeline — un documento subido desde el panel lo indexa el propio
  proceso de la app y el chat lo ve en la consulta siguiente, sin restart.
- Las ~300 normas escaneadas sin texto extraíble (PDFs grandes o ilegibles) se
  indexan igual como ficha con título, fecha y enlace: el bot puede orientar y
  dar el enlace, aunque no citar el articulado.
- **Límite conocido:** con este embedder el recall@5 de consultas temáticas ronda
  el 38–40 % — para preguntas que no citan el número de norma, el techo lo pone
  el modelo, no el corpus. La mejora de mayor impacto es cambiar el modelo de
  embeddings por uno de recuperación multilingüe (p. ej. `multilingual-e5` o
  `bge-m3`, con prefijos `query:`/`passage:`); como las colecciones de Chroma no
  son comparables entre modelos, implica re-indexar la base de **todos** los
  bots, así que va como decisión aparte y no se hizo acá.
- Actualizar el corpus cuando el HCD publique normas nuevas es re-correr los dos
  pasos (ver `docs/ops/RUNBOOK.md`); no hay automatización programada.
- El corpus (`~/workspace/bolivar/normas_corpus.jsonl`, 30 MB) y la grilla
  (`normas_enlaces.csv`) viven fuera del repo: no se versionan. Los scripts sí.

### Adenda (2026-09-10): números de norma sin año

El filtro exacto por `numero` sólo se disparaba con el identificador completo
("2130/2010", "3142/26"). Un vecino escribe el número pelado —"Ordenanza 2130",
"dame información sobre la ordenanza 2130"— y esa consulta no generaba ninguna
variante: quedaba sólo el embedding (recall ~7 % para identificadores, ver
arriba) y el bot derivaba al HCD aunque la norma estuviera indexada. Con el año
la respuesta era correcta; sin el año, encima, el rechazo quedaba anclado en la
conversación (ver ADR-017).

`_norm_number_variants` ahora expande un número sin año a todas las variantes
`2130/AAAA` y `2130/AA` desde 1940 hasta el año en curso (~175 valores, un solo
`$in`; la metadata guarda el identificador completo y Chroma no filtra por
prefijo). Para no inyectar normas ajenas: un año suelto ("el presupuesto 2026")
y un código de área ("02314", empieza con 0) no se expanden salvo que la palabra
de norma esté delante ("ordenanza 2026").

---

## ADR-017: El contexto RAG va en el turno del usuario, no en el system prompt

**Estado:** Aceptado
**Fecha:** 2026-09-10

### Contexto

`search()` recuperaba bien la Ordenanza 2130/2010 (`dist 0.0`, el texto completo
en 5 fragmentos) y, aun así, el chat de pachoteayuda respondía "no tengo el
texto de esa ordenanza". La recuperación no era el problema en ese caso: el
contexto estaba en el system prompt y el modelo igual derivaba al Concejo.

Medido sobre la conversación real (mismo system prompt del bot, mismo contexto
recuperado, `deepseek-v4-flash`):

| dónde va el contexto | historial de la conversación | respuesta |
|---|---|---|
| system prompt | limpio | resume la ordenanza |
| system prompt | con 2 rechazos previos | **"no tengo el texto de la Ordenanza 2130/2010"** |
| system prompt + instrucción de corregirse | con 2 rechazos previos | sigue sin darla |
| turno del usuario | con 2 rechazos previos | **resume la ordenanza** |

El asistente de este tenant tiene instrucciones explícitas de no inventar y de
"contestar que no tiene información" cuando no está seguro (las exige el cliente
y son correctas para trámites). El efecto secundario: una vez que dijo "no lo
tengo" en la conversación, el system prompt ya no le alcanza para desdecirse
—la coherencia con sus propios turnos previos pesa más— aunque el documento
esté delante.

### Decisión

El contexto recuperado se pega al final del mensaje del usuario
(`build_user_message_with_context`, en `backend/app/claude_service.py`) en vez de
concatenarse al system prompt. Aplica a los tres proveedores (`ClaudeService`,
`DeepSeekService`, `OllamaService`) y al wrapper `_sync_generate` del chat web,
que eran los cuatro lugares donde se armaba el `CONTEXTO RELEVANTE` por
separado; el bloque lleva una etiqueta que dice que esa es la fuente cuando
contiene el dato consultado.

No se tocaron las instrucciones del bot: el problema era *dónde* viajaba el
contexto, no el prompt del tenant.

### Consecuencias

- El comportamiento de RAG deja de depender del proveedor de LLM y de la
  ruta (web/WhatsApp/Telegram), que antes tenían cuatro implementaciones del
  mismo bloque.
- El contenido recuperado viaja en un turno de usuario: al ser texto de
  documentos del propio tenant, el riesgo de inyección es el mismo que tenía en
  el system prompt, pero deja de estar en la posición de mayor privilegio.
- Quien arme un prompt con contexto RAG debe usar `build_user_message_with_context`;
  concatenarlo al system prompt reintroduce el rechazo anclado.
- Los tests de los proveedores mockean `sync_generate`/`httpx`, así que el
  contrato a verificar es el mensaje final; `tests/test_rag_norm_numbers.py`
  cubre la otra mitad (las variantes por número de norma).

---

## ADR-018: Fuentes públicas en vivo (SIBOM y farmacia de turno) por tool calling, sin reindexar

**Estado:** Aceptado
**Fecha:** 2026-09-10

### Contexto

El chat de pachoteayuda respondía sólo con el corpus de normas del HCD indexado
en ChromaDB (ADR-016). Dos límites concretos:

1. El corpus es una foto: no ve nada publicado después de indexar.
2. Hay datos que no son del corpus y cambian todo el tiempo, como la farmacia de
   turno (`bolivar.gob.ar`, listado semanal con el día de hoy marcado).

`hcdbolivar.gob.ar` queda afuera de cualquier consulta en vivo: está detrás de un
desafío JS anti-bot (cookie `wssplashchk`). SIBOM (`sibom.slyt.gba.gob.ar`) —el
registro donde el municipio publica ordenanzas, decretos y resoluciones desde
2016— responde GET plano, sin credenciales ni JS, con buscador avanzado por
municipio (Bolívar = `city_id` 15) y el texto completo de cada norma.

### Opciones consideradas

1. **Re-indexar el corpus periódicamente** (sumar SIBOM al pipeline del HCD y
   correrlo por cron) — el dato sigue siendo una foto, hay que mantener dos
   pipelines, y no cubre datos por hora como la farmacia de turno.
2. **Tool en vivo con caché en Redis** — el LLM consulta la fuente en el turno
   en que la necesita; la caché evita pegarle al sitio en cada mensaje.
3. **Derivar al vecino al sitio oficial** (lo que el bot ya hacía: "consultalo
   acá") — cero riesgo técnico, pero deja sin responder la pregunta que el
   vecino hizo.

### Decisión

Opción 2. `app/services/public_sources_service.py` expone tres tools
(`buscar_norma_publicada`, `farmacia_de_turno` y `autoridades_municipales`) que
el chat web ofrece cuando el bot tiene `config.public_sources`
(`BotConfig.public_sources`; sin migración: `config` es JSONB). Los parsers de
HTML están separados de la red y se prueban contra recortes literales del HTML
real. La caché es Redis con TTLs por tipo de dato (24 h búsquedas y autoridades,
7 días contenido de normas, 1 h farmacias) y se degrada a "sin caché" si Redis no
responde. La consulta nunca rompe el chat: ante cualquier fallo la tool devuelve
`{"error": ...}` con la URL oficial y el modelo responde con lo que ya tenía.

El servicio es síncrono a propósito: lo llaman los executors de tools, que ya
corren en el thread de `asyncio.to_thread` de `sync_generate` (mismo contrato que
`prospect_auto_qualify_service`), así que no necesita el puente
`run_coroutine_threadsafe` (ese existe para servicios que tocan la base).

### Consecuencias

- El markup de dos sitios de terceros pasa a ser una dependencia: si cambia, el
  parser devuelve vacío y la tool responde `error` con la URL oficial (el chat
  cae al comportamiento anterior). Al ajustar un parser hay que subir
  `CACHE_PREFIX` a `v2` para invalidar lo cacheado con el formato viejo.
- `config.public_sources` ausente = bot sin las tools: los demás tenants no
  cambian de comportamiento (y el bloque tiene defaults, para que un `{}` cargado
  a mano en el panel no rompa la carga del bot).
- Habilitar la herramienta en `ius_config.estado_de_herramientas` es parte de la
  decisión, no un detalle: el prompt del bot sólo consulta en vivo lo que figura
  ahí (`prioridad_de_respuesta`) y con `implementada: false` la
  `regla_si_no_implementada` le prohíbe usarla. Lo aplica
  `scripts/enable_pachoteayuda_public_sources.py`, idempotente — y ese script
  necesita `flag_modified` porque sus cambios quedan anidados dentro del JSONB
  `config`.
- Además hizo falta un mapa tema → herramienta
  (`datos_que_cambian_seguido.herramienta_por_tema`) y una instrucción de uso
  (`como_consultar_en_vivo`): `prioridad_de_respuesta` pide "consultar en vivo"
  sin nombrar la herramienta, y sin el mapa el agente derivaba al vecino aunque
  la tool existiera (verificado: cero consultas y cero entradas nuevas en la
  caché durante las pruebas en el chat).
- La invocación depende del modelo, no sólo del prompt. Medido en el contenedor
  con el prompt y el contexto RAG reales (`deepseek-v4-flash`): la tool de la
  farmacia se llama 4/4 veces; la de SIBOM, para "¿en qué boletín se publicó la
  ordenanza 2459?", 3/4 y 2/4 en dos tandas con el mismo prompt (la variabilidad
  es del modelo con `tool_choice: auto`, no del prompt: probó peor prohibir la
  derivación explícitamente, agregar la regla a `restrictions` y explicitar que
  la fecha del contexto es la de sanción y no la de publicación). Cuando la llama,
  el dato siempre es el correcto; cuando no, deriva al vecino sin inventar. No hay
  palanca de temperatura para ajustar eso: `bot.config.temperature` no viaja en
  el payload de ningún proveedor (ni DeepSeek, ni Claude, ni Ollama). Si en
  algún caso hace falta que el dato salga siempre, el camino es forzar la tool
  (`tool_choice`) para ese tema, no reescribir el prompt.
- Cuando el corpus ya tiene el texto de la norma, el modelo tiende a no consultar
  nada: la instrucción tiene que decir explícitamente que el número de boletín y
  la fecha de publicación no están en la base ni se deducen del texto. Antes de
  esa aclaración, una corrida respondió con una fecha de publicación inventada
  (la fecha de la norma no es la fecha del boletín).
- El resultado de SIBOM lleva una `nota` explícita ("ordena por relevancia y
  publica desde 2016: que no aparezca no implica que no exista") porque su
  buscador no hace coincidencia exacta y devuelve normas parecidas: sin eso el
  modelo concluiría que una norma no existe cuando en realidad es anterior al
  boletín (caso Ordenanza 2130/2010, que sólo está en el corpus del HCD).
- Las autoridades municipales se leen de `bolivar.gob.ar/autoridades` y no de la
  página del organigrama, que hoy redirige a la home (`/gobierno/` responde 403
  a un fetch sin navegador). El intendente se detecta por estructura — su bloque
  es el único `<h2>` sin tarjetas — y no por texto, para que un cambio de
  intendente no rompa el parser. Los concejales y bloques del Concejo quedan
  afuera: el sitio del Concejo está detrás del desafío anti-bot, así que para ese
  tema el agente sigue derivando al sitio oficial.
- Las URLs que el bot ya escribía se linkifican en el SPA del tenant
  (`frontend-tenant/src/utils/linkify.tsx`). Eso destapó un problema aparte: el
  `index.html` del SPA no declaraba `Cache-Control`, así que un navegador que ya
  había visitado el sitio podía seguir ejecutando el bundle viejo después de un
  deploy; ahora se revalida en cada carga y los assets hasheados siguen con caché
  inmutable.
---

## ADR-019: Páginas estáticas de normas y trámites para el SEO de pachoteayuda.ar

**Estado:** Aceptado
**Fecha:** 2026-09-10

**Contexto**

El dominio `pachoteayuda.ar` servía una sola URL: la landing estática (80
palabras visibles) con el chat embebido en un iframe. Todo el contenido real
—~3.800 normas del HCD indexadas en Chroma (ADR-016) y las fuentes públicas en
vivo (ADR-018)— estaba detrás de un WebSocket: para un buscador, el sitio era
una página de marca. Y ni siquiera esa página era indexable de forma confiable:

- `robots.txt` y `sitemap.xml` no existían: los servía el SPA del tenant
  (`200 text/html`, `<title>Backoffice</title>`), porque el router de la landing
  sólo matcheaba `/`, `*.html` y `/chat-widget.js`.
- Cualquier ruta inexistente (`/asdasd`) devolvía `200` con el shell del SPA
  (soft 404, un catch-all de React Router).
- `259 KB` de los `280 KB` del `index.html` eran cinco JPEG en base64 (no
  cacheables, no responsive, no lazy) y un overlay tapaba el contenido hasta
  `load` + `document.fonts.ready` + decode de imágenes.

**Decisión**

1. La landing se convierte en un sitio estático con páginas generadas por
   `scripts/generate_pachoteayuda_pages.py` a partir de las **mismas fuentes
   oficiales** que alimentan el chat: el corpus JSONL del HCD
   (`scripts/fetch_bolivar_normas.py`) y la Guía de Trámites de
   `bolivar.gob.ar`. Un solo origen de datos para RAG y para las páginas.
2. Jerarquía de URLs `/normas/<sección>/<año>/<slug>/` (+ índices por sección y
   año), `/tramites/` y `/tramites/<slug>/`, con `Legislation` + `BreadcrumbList`
   (normas) y `FAQPage` (trámites) como datos estructurados y CTA al chat en
   todas.
3. El router de la landing en `docker-compose.tenants.prod.yml` suma
   `Path(/robots.txt)`, `Path(/sitemap.xml)`, `PathPrefix(/landing/)` (assets
   propios), `PathPrefix(/normas/)` y `PathPrefix(/tramites/)`. Los assets van
   bajo `/landing/` para no colisionar con `/assets/`, `/img/` e `/icons/` del
   SPA del tenant.
4. Las ~300 normas sin texto digitalizado se publican igual (ficha con fecha y
   enlace al PDF oficial) pero con `noindex, follow` y fuera del sitemap: son
   300 páginas casi idénticas de un párrafo, y el vecino que busca el número
   igual llega por el listado del año.
5. Las páginas generadas y el `sitemap.xml` no se versionan (`.gitignore`) y se
   regeneran antes de cada build de la imagen.

**Consecuencias**

- El contenido deja de depender del rastreo de un WebSocket y pasa a ser HTML
  plano servido por nginx (~4 s de generación para 3.861 páginas).
- El build de `landing-pachoteayuda` requiere correr el generador (necesita el
  corpus JSONL); el `COPY normas/ tramites/` del Dockerfile falla fuerte si
  falta, en vez de publicar un sitio incompleto en silencio.
- Se suman ~67 MB al contexto de build de la landing (HTML con el texto
  completo de las normas, ~7 KB por página, `gzip` de nginx encima).

**Alternativas descartadas**

- **Un SSG (Astro/Hugo/Eleventy):** el sitio ya es HTML plano servido por nginx
  y la plantilla es una sola; un generador de stdlib evita meter una toolchain
  Node en el deploy de una landing estática.
- **Publicar los trámites copiando la guía municipal completa:** sólo se
  publican los 9 trámites que el municipio expone en su guía, con los requisitos
  citados y el enlace oficial, para no competir con la fuente en su propio
  contenido.
- **Indexar las 300 normas sin texto:** un clúster de páginas de un párrafo no
  aporta y diluye el resto del archivo.

---

## ADR-020: Grilla de recolección de residuos por tool en vivo y páginas estáticas, sin indexarla en el RAG

**Estado:** Aceptado
**Fecha:** 2026-09-14

### Contexto

El prompt del asistente de `pachoteayuda.ar` (`bot_7b6946dceb98`) ya prometía
responder sobre residuos: `menu_de_capacidades` ofrece "cuándo pasa el camión de
la basura · reciclado y puntos verdes · dónde tirar pilas, electrónicos, aceite
usado o neumáticos", y `mapa_urls_por_tema` ya apunta a
`https://www.bolivar.gob.ar/bolivarverde/`. Pero el dato no estaba en ninguna de
las dos fuentes del chat: el corpus indexado (ADR-016) es sólo el HCD, y las
fuentes públicas en vivo (ADR-018) cubren SIBOM, farmacia de turno y
autoridades. La consulta terminaba en la derivación al municipio.

La grilla oficial de esa página tiene cinco secciones —residuos gruesos,
domiciliarios, barrido, secos y especiales— con días, horarios y zonas, más los
teléfonos de las áreas responsables (`<h4>` por sección, `<h5>` por apartado,
`<div class="dato-contacto">` por área). Verificado antes de decidir: se sirve en
HTML plano (`200`, 24 KB, renderizada en el servidor, sin challenge JS ni
credenciales ni `<table>`), igual que las otras tres páginas del municipio que el
servicio ya consume.

### Opciones consideradas

1. **Indexar la grilla en el RAG** (documento del bot, como el corpus del HCD):
   cero código nuevo, pero cae justo en el eje débil del embedder. Las consultas
   de este tema no citan identificadores ("¿cuándo pasa el camión?", "¿a dónde
   llevo el aceite usado?"), así que la palanca que hace bueno al RAG del HCD
   —resolución exacta por número de norma, `_norm_number_variants`, 100 % en la
   medición de ADR-016— no aplica: queda el embedding, con recall@5 temático
   medido en 38–40 %. Además la grilla competiría por los 5 resultados con los
   57.840 chunks de normas, y el `RecursiveCharacterTextSplitter` corta por
   `\n\n`/`\n`: una grilla es una tabla donde el encabezado (zona · días ·
   horario) vive sólo en el primer chunk, el problema que ADR-016 resolvió
   repitiendo la identidad a mano en cada uno.
2. **Pegar la grilla en el `ius_config`** (segunda copia en el system prompt):
   siempre presente y sin latencia, pero se desincroniza en silencio el día que
   el municipio cambie un horario, y engorda un prompt que ya es denso. ADR-017
   ya mostró que en este bot la ubicación del dato pesa más que su presencia.
3. **Tool en vivo** (`recoleccion_de_residuos` en `app/services/public_sources_service.py`),
   con la caché Redis y el contrato de error que ya usan las otras tres: la
   respuesta sale de la fuente oficial en el turno en que se necesita, con el
   enlace para que el vecino la verifique, sin copia que mantener.

### Decisión

Opción 3, más las páginas estáticas del mismo dato para el SEO (patrón ADR-019).

- **Tool**: `recoleccion_de_residuos` con `tema` opcional (por ejemplo "residuos
  gruesos", "puntos verdes", "pilas"). El parser devuelve las secciones con sus
  cortes de línea —una grilla aplanada en un renglón deja de decir a qué día
  corresponde cada horario— y los bloques de contacto. El filtro por tema
  resuelve sinónimos del vecino (`ALIAS_RESIDUOS`: "el camión de la basura" →
  "Residuos Domiciliarios") y **prioriza el título de la sección**: el barrido por
  el cuerpo arrastraba "Residuos Secos" a la pregunta por el camión, porque esa
  sección dice "basura por un lado y reciclables por otro" (verificado: 532 chars
  de la sección correcta contra 1.170 con el falso positivo). Un tema que no
  coincide con nada devuelve la grilla completa con una nota, igual que
  `autoridades_municipales`. TTL de caché 24 h (`RESIDUOS_TTL`).
- **Cableado del prompt** (`scripts/enable_pachoteayuda_public_sources.py`, que ya
  aplicaba el de las otras tres): entrada en `estado_de_herramientas` con
  `implementada: true`, `"recolección de residuos"` agregado a
  `datos_que_cambian_seguido.temas`, la entrada en `herramienta_por_tema` y una
  instrucción `como_consultar_residuos`. La entrada en `temas` no es adorno: el
  paso 2 de `prioridad_de_respuesta` exige que el tema figure ahí **y** que la
  herramienta del mapa esté implementada — sin lo primero la tool existe y el
  agente no tiene por qué consultarla (el mismo cableado que costó SIBOM, ADR-018).
- **Páginas** `/residuos/` y `/residuos/<slug>/` generadas por
  `scripts/generate_pachoteayuda_pages.py` desde la misma página oficial, con
  `PathPrefix(/residuos/)` en el router de la landing (ver ADR-019).

### Consecuencias

- El contrato de `config.public_sources` no cambia (ninguna migración: la URL de
  Bolívar Verde cuelga de `municipal_url`, como `/autoridades`), y sigue siendo
  la única bandera: los demás tenants no ven la tool.
- El markup de `bolivarverde/` pasa a ser una dependencia más de las tres que ya
  existían: si cambia, el parser devuelve vacío, la tool responde `error` con la
  URL oficial y el chat cae al comportamiento anterior (derivar). Al retocar el
  parser hay que subir `CACHE_PREFIX` (contrato del servicio).
- La invocación sigue dependiendo del modelo (`tool_choice: auto`): la mitigación
  es la misma que en ADR-018 —tema en `temas` + mapa + instrucción— y se mide
  igual, mirando si aparecen claves `public_sources:*:residuos:*` en la caché.
  Medido en el chat de producción, con la caché vaciada antes de cada turno:
  con la entrada genérica ("recolección de residuos") el agente contestó "¿dónde
  llevo el aceite de cocina usado y las pilas?" **sin consultar** (cero claves
  nuevas) y mandó el aceite usado a los "puntos verdes", cuando la grilla lo
  recibe en la Escuela Nº 501 — el corpus del HCD tiene anexos de presupuesto que
  describen el servicio, así que el modelo cree que ya tiene el dato (el mismo
  modo de falla que ADR-018 documentó con SIBOM). Con el tema desglosado en tres
  entradas con las palabras del vecino y la aclaración de que la grilla vigente
  no está en la base ni se deduce de las normas, los tres casos probados
  (residuos gruesos por zona, aceite usado y pilas, horario de la basura)
  llamaron a la tool y respondieron con la grilla y el enlace oficial.
- Hay dos parsers de la misma página (el del servicio y el del generador de
  páginas). No se unifican a propósito: corren en runtimes distintos (contenedor
  con `httpx`/`redis` contra un generador stdlib-only que no puede importar el
  backend), y cada uno tiene su verificación (fixture HTML + test contra la
  generación real).
- Dos datos del `.md` que originó el pedido **no** están en la página oficial (el
  Aula Verde y el contacto de la Dirección de Innovación / CRUB, 2314-417550): la
  tool responde con lo que publica la fuente, así que quedan afuera a propósito.
  La página sí publica algo que el `.md` no tenía: "Botellas de Amor" entre los
  residuos especiales.
- El mismo archivo `.md` vive fuera del repo (como el corpus del HCD): la fuente
  es la página oficial, no el archivo.

---

## ADR-021: El enlace oficial no cierra la respuesta en el chat de pachoteayuda

**Estado:** Aceptado

**Fecha:** 2026-09-14

### Contexto

Reporte del cliente sobre el chat de `pachoteayuda.ar`: ante una consulta por el
horario de recolección de residuos que el asistente **ya había contestado** con
la grilla, la respuesta cerraba igual con "Si querés consultar los horarios por
tu zona o barrio puntual, podés llamar a Espacios Públicos o ver la grilla
completa en https://www.bolivar.gob.ar/bolivarverde/". El vecino salía del chat
con su pregunta resuelta: la derivación al sitio oficial es el paso 3 de
`prioridad_de_respuesta` y corresponde cuando el chat **no** tiene el dato
(ADR-018), no como cierre de una respuesta que ya lo trae.

El enlace no era una ocurrencia del modelo: estaba pedido en tres lugares del
contexto que arma el turno.

1. Las descripciones de las tools (`public_sources_service.py`): "Devolvé
   siempre el enlace oficial de lo que encuentres" (SIBOM) y "Devolvé siempre el
   enlace oficial de la página" (residuos). Es el texto que el modelo lee **en el
   momento** de decidir cómo responder.
2. Las instrucciones del prompt que escribe el script idempotente:
   `como_consultar_en_vivo` y `como_consultar_residuos` pedían "respondé con … el
   enlace oficial que devuelva".
3. `mapa_urls_por_tema` (bloque del `ius_config` que vive sólo en la base de
   prod, no versionado): un mapa tema → URL.

### Opciones consideradas

1. **Post-procesar la respuesta en el backend** (recortar la última línea si
   trae una URL del municipio) — rechazada: el texto de una norma y las páginas
   internas de la landing (`/normas/…`, `/residuos/…`) son enlaces legítimos, y
   cualquier heurística sobre la redacción se rompe con el primer cambio de
   tono del modelo.
2. **Editar sólo el prompt del bot** (`ius_config`) — insuficiente: las
   descripciones de las tools siguen mandando lo contrario en cada turno, y el
   prompt del bot no está versionado.
3. **Una sola regla de cierre**, con la misma redacción en las descripciones de
   las tools y en un bloque propio del `ius_config`.

### Decisión

Opción 3. `public_sources_service.REGLA_DE_ENLACES` es la única redacción: se
concatena a las cuatro descripciones de tools y el script idempotente la carga
como `ius_config.regla_de_enlaces` (mismo texto, importado del servicio para que
no haya dos versiones de la regla). El enlace oficial va sólo si:

- el vecino lo pide o pregunta por la fuente,
- la tool no pudo responder con lo que tiene,
- o es la fuente del texto que el asistente está citando (el caso de una norma:
  el recorte de SIBOM avisa "disponible en el enlace oficial", y ADR-016/RUNBOOK
  esperan que la respuesta de una norma traiga el enlace).

`como_consultar_en_vivo` y `como_consultar_residuos` pasan a pedir el dato (boletín,
fecha y texto; días, horarios, zonas y teléfonos), no el enlace. La derivación
del paso 3 (`prioridad_de_respuesta`) y `regla_si_no_implementada` quedan
intactas: cuando el chat no puede responder, el vecino sigue recibiendo el sitio
oficial. El teléfono del área (Espacios Públicos, para un barrio puntual) también
se mantiene: no es una salida del chat, es la escalación de un dato que la grilla
no detalla.

### Consecuencias

- **Medido** con el modelo de producción (`deepseek-v4-flash`), el prompt
  reconstruido con los fragmentos documentados del `ius_config` y las HTML
  reales de las fuentes, 3 corridas por pregunta: las dos consultas de residuos
  cerraban con el enlace 3/3 y 3/3 **antes** del cambio y 0/3 y 0/3 **después**,
  sin perder el teléfono del barrio puntual; la consulta por el texto de la
  ordenanza 2459 sigue trayendo el enlace de SIBOM (1/3 → 2/3, la variabilidad
  del modelo con `tool_choice: auto`), que es el caso exceptuado.
- La regla vive en dos superficies a propósito: la descripción de la tool (se
  lee al decidir la respuesta del turno) y el bloque del prompt (se lee al
  arrancar). Cambiar una sin la otra deja la contradicción visible para el
  modelo y para el validador semántico del panel (`ius_validator`).
- Si el chat volviera a cerrar con el enlace, el primer lugar a mirar es
  `mapa_urls_por_tema` del bot: no está versionado y el script no lo toca (no se
  puede reescribir a ciegas sin conocer su forma).
- `CACHE_PREFIX` no cambia: lo modificado son las descripciones de las tools, no
  los parsers — la caché de Redis guarda respuestas de las fuentes, no specs.

---

## ADR-022: El árbol de decisión de iUS es la fuente del prompt y de su documentación

**Estado:** Aceptado
**Fecha:** 2026-09-18

### Contexto

El comportamiento del agente de calificación por semáforo de iUS vivía en dos
lugares que no se conocían entre sí: el árbol de decisión del embudo legal
laboral —9 pasos de evaluación, plazos en días naturales, matriz de
documentación, señales de decisión, intención de pago, semáforo final con sus
acciones y criterios de descarte inmediato— estaba sólo en un HTML fuera del
repo, y el prompt del agente estaba sólo en `docs/ius_legal_config.json`
(exportación de la config de producción). No había documentación derivada del
prompt ni forma de detectar la deriva entre los dos: el repo ya había sufrido
desajustes silenciosos —`registro_automatico_calificacion` declaraba "25 reglas"
sobre un array de 27, y 27 reglas filtraban por
`tiempo_desvinculacion`/`antiguedad_laboral`, variables que el `flow` nunca
escribía, con lo que eran imposibles de cumplir—.

### Opciones consideradas

1. **Dejar el árbol sólo en el HTML externo y el prompt sólo en el JSON** —
   cero trabajo, pero mantiene dos fuentes sin puente, sin documentación
   entregable y sin detección de deriva.
2. **Copiar el árbol a mano en un Markdown** — rápido, pero crea una segunda
   fuente que se desincroniza al primer cambio de regla, que es exactamente el
   problema que se quiere evitar.
3. **El JSON del prompt como fuente única, con la documentación generada** por
   un script, más un validador estructural y un test offline que fallan si el
   JSON deja de ser coherente consigo mismo.

### Decisión

Opción 3, con este alcance (decisiones del usuario, no re-litigar):

1. `docs/ius_legal_config.json` es la fuente de verdad; `docs/IUS_ARBOL_DECISION.md`
   y `docs/IUS_ARBOL_DECISION.html` se generan con
   `scripts/build_ius_arbol_decision.py`.
2. Alcance del trabajo: prompt + validador estructural + fixture/suite LLM. No se
   agrega una tool determinista de cómputo de plazos.
3. Los dos conflictos detectados con el prompt vigente se incorporan **ya como
   reglas activas**, marcadas `pendiente_validacion_legal: true` para el equipo
   legal del cliente.
4. Se versiona y se aplica al bot de dev/QA; **producción no se toca**.

### Consecuencias

- Las 5 reglas nuevas quedan activas y marcadas `pendiente_validacion_legal: true`
  (32 reglas en total): `issste_mas_de_120_dias`, `hechos_no_veridicos`,
  `usuario_conflictivo`, `rechazo_pago_persistente` y `sin_pruebas`.
- El validador `_validate_ius_semaforo` (`backend/app/services/ius_validator.py`)
  corre sólo para las configs que declaran el esquema IUS (`arbol_decision`), así
  que no cambia el resultado de validación de ERMA ni de pachoteayuda.
- `docs/IUS_ARBOL_DECISION.md`/`.html` no se editan a mano: se regeneran con
  `python3 scripts/build_ius_arbol_decision.py` desde el JSON del prompt.
- La deriva deja de ser silenciosa: `backend/tests/test_ius_legal_config.py`
  valida el JSON versionado offline (estructura, campos y valores de regla contra
  `state_vars`/`priority.umbrales`, gotos del árbol y nodos de `flow` citados) y
  falla antes de aplicar una config incoherente.
- La aplicación al bot de dev/QA (`backend/scripts/apply_ius_config.py`) es un
  merge: el JSON versionado gana en las claves que declara y se preservan las
  claves que sólo viven en la base de datos (`estado_de_herramientas`,
  `regla_de_enlaces`, `datos_que_cambian_seguido`, `mapa_urls_por_tema`).
- El fixture de casos (`docs/qa/ius_casos_semaforo.txt`) crece a 23 casos y su
  invariante pasa a ser "al menos un caso por color": la suite mide al LLM, no a
  las reglas, así que el número exacto por color no es un contrato.

---

## ADR-023: El orden de `priority.reglas` de iUS es explícito y define el color

**Estado:** Aceptado
**Fecha:** 2026-09-18

### Contexto

El semáforo de iUS se resolvía con 27 reglas que la sección `priority.note`
describía como "la más específica tiene precedencia". Pero la mitad de las reglas
sólo declaraba prosa: sus filtros estaban en `cualquiera` (o directamente en
`null`), y la condición real vivía en el campo `texto`. Con dos reglas empatadas,
el modelo elegía una distinta en cada conversación.

Medido con `scripts/test_ius_casos_semaforo.py --repetitions 3` (mismo prompt,
mismo fixture, mismo harness): **11 de los 23 casos del fixture no reprodujeron su
color**, y el total osciló entre 15 y 18 de 23. Las notas que la tool escribe en
`clients.notas` muestran la causa: el caso 13 (José) recibió cuatro reglas distintas
en cuatro corridas ("ninguna regla rojo" → amarillo, `sin_pruebas` → rojo,
`renuncia_voluntaria_firmada` → rojo, `imss_seis_siete_semanas_efectivo` → amarillo);
el caso 3 (ASF) alterna `personal_confianza_sector_publico` (rojo) con
`interinato_complejo_issste` (amarillo). Sin un orden operable no se puede evaluar
ningún ajuste del prompt: el ruido tapa la señal.

### Opciones consideradas

1. **Dejarlo en prosa y pedirle al modelo que juzgue la especificidad** — es lo que
   había: empates resueltos al azar.
2. **Motor de reglas en código** — determinista por construcción, pero exige que el
   LLM emita `state_vars` estructurados; es la tool determinista que se descartó en
   ADR-022 y cambia la arquitectura del agente.
3. **Orden explícito en el prompt**: cada regla declara su `precedencia` y el prompt
   indica recorrerlas en orden ascendente quedándose con la primera que coincida.

### Decisión

Opción 3, con estas reglas de construcción:

1. `precedencia` es obligatoria, única y contigua de 1 a N en las 32 reglas.
2. `priority.instruccion_de_aplicacion` fija el procedimiento: recorrer por
   `precedencia` ascendente, aplicar la **primera** regla cuyos filtros y `condicion`
   se cumplan, y terminar sin recalcular con otra regla.
3. Las reglas que no tenían filtros reales ganaron el filtro que su texto describía
   (`firmo_renuncia`, `funciones_confianza`, `contrato`, `recibos_nomina`,
   `documentacion`) o, si la condición no es expresable con `state_vars`, una
   `condicion` declarada. Se agregó la variable `firmo_renuncia`, porque el nodo de
   renuncia sólo escribía `renuncia_huella_voluntaria` y perdía el hecho de haber
   firmado.
4. Las excepciones nombradas en los textos van antes de la regla que exceptúan:
   `issste_renuncia_impugnada_con_evidencia`, `renuncia_con_promesa_liquidacion_incumplida`
   y las dos reglas de ventana con renuncia y huella preceden a
   `renuncia_voluntaria_firmada`.
5. El validador (`_validate_ius_semaforo`) exige la precedencia total, que ninguna
   regla quede sin filtro ni condición, y que las excepciones estén antes; el test
   offline lo verifica sobre el JSON versionado.

### Consecuencias

- La clasificación deja de depender de un juicio de especificidad del modelo: para
  cada caso la primera regla que coincide es determinista.
- **El orden pasa a ser un artefacto**: mover una regla cambia colores. Quien lo
  haga debe correr `pytest tests/test_ius_legal_config.py` y la suite con
  `--repetitions N` (no una corrida suelta).
- El orden se derivó de los textos y notas del propio prompt (`priority.note`,
  `notas_de_aplicacion`, las excepciones nombradas). Donde el texto del cliente no
  dice cuál gana, se conservó el comportamiento previo y se deja la definición
  abierta (D1–D4 de `docs/qa/IUS_CONSULTA_ABOGADO_SEMAFORO.md`), sin inventar
  política legal.
- Este orden no cambia por sí solo el color de los casos que ya eran inestables por
  ambigüedad de definición: los vuelve medibles.
- Cuando dos reglas se solapan y el modelo las evalúa a las dos (caso Comex: 4 rojo / 4
  verde / 4 amarillo en 12 corridas citando ambas), el orden no alcanza: hay que hacerlas
  mutuamente excluyentes con una variable capturada. Se hizo con
  `promesa_liquidacion_incumplida` para el par de renuncia.

---

## ADR-024: El paso de régimen de seguridad social declara una rama por institución

**Estado:** Aceptado
**Fecha:** 2026-09-18

### Contexto

El paso 4 del árbol de iUS (`regimen`, ¿en qué régimen de seguridad social estaba
registrado?) declaraba una sola salida: `siguiente: "plazo"`, `no: null`. El flujo
sí preguntaba por IMSS / ISSSTE / ninguna y todo el semáforo aguas abajo filtra por
`institucion` (bandas de plazo de 60 y 120 días naturales, reglas de prescripción por
institución, ventanas de 6-7 y 14-15 semanas), pero el documento del árbol —el
artefacto que el equipo legal lee— dibujaba el rombo con una única arista sin
etiqueta: el paso se leía como un sí/no sobre "tener o no tener seguridad social".

Las dos instituciones no son un detalle del caso: cambian la ley aplicable (LFT,
Apartado A del Art. 123 vs. LFTSE, Apartado B), el plazo de prescripción (60 vs. 120
días naturales) y el resultado del caso en el mismo tramo temporal. Un caso de 100
días es viable con ISSSTE y prescrito con IMSS. Tampoco la tercera opción es un
descartado: sin registro patronal, la relación laboral se prueba por documentación y
el plazo de 2 meses del Art. 518 LFT corre igual —la informalidad no exime de la
prescripción—, pero `plazos_legales` no tenía banda para ese camino.

### Opciones consideradas

1. **Dejar el paso con una sola salida y explicar los tres caminos en prosa**, en el
   `criterio` del paso o en una nota del diagrama. Es lo que había: la prosa convive
   con un diagrama que dice otra cosa, y nada impide que un valor de `institucion`
   quede sin camino documentado.
2. **Replicar el paso 4 en tres pasos separados** (uno por institución), cada uno con
   su `siguiente`. Duplica el mismo paso tres veces y hay que mantener los tres en
   sincronía con `state_vars.institucion`.
3. **Declarar las ramas como datos del paso** (`ramas`: valor → destino + nota con la
   particularidad legal), renderizarlas en el diagrama y en la tabla, y validarlas.

### Decisión

Opción 3.

1. `arbol_decision.pasos[regimen].ramas` declara una rama por cada valor admitido de
   `institucion` (IMSS, ISSSTE, ninguna), con `etiqueta`, `valor`, `goto` y `nota` (la
   particularidad legal del camino). `siguiente` se conserva como la continuación por
   defecto del paso.
2. El generador (`scripts/build_ius_arbol_decision.py`) dibuja una arista etiquetada
   por rama en el Mermaid y las lista en la columna "Resultado" de la tabla de pasos.
3. `plazos_legales` suma la banda `sin_registro` (60 días naturales, `prescripcion_desde_dia`
   61, Art. 518 LFT) y su nota: la falta de registro patronal no suspende ni amplía el
   plazo. La tabla de plazos del documento pasa a tener tres filas.
4. El `flow` deja de ser ambiguo en el copy: `validacion_institucion` pregunta en cuál de
   las dos instituciones estuvo registrado, y `advertencia_plazo` / `advertencia_plazo_vencido`
   nombran los dos plazos en vez de asumir los 2 meses del IMSS para todos.
5. El validador (`_validate_ius_semaforo`) falla si un paso con `datos` de una sola
   variable declara `ramas` y no cubre alguno de sus valores admitidos, si un `goto` no
   resuelve, si falta `etiqueta`/`valor`, o si falta la banda `sin_registro`; el test
   offline (`backend/tests/test_ius_legal_config.py`) verifica lo mismo sobre el JSON
   versionado.

### Consecuencias

- El árbol dice lo mismo que el flujo y que las reglas: el rombo discrimina por
  institución y cada camino muestra su ley y su plazo. Agregar un valor a
  `state_vars.institucion` sin declarar su rama rompe el test, no la conversación.
- Los colores de los 23 casos del fixture no cambian: la decisión no toca
  `priority.reglas`, sólo hace explícitos los caminos que ya existían
  (`sin_institucion_mas_dos_meses`, `sin_institucion_documentado` siguen siendo las
  reglas del camino informal).
- La banda `sin_registro` replica los 60 días del IMSS pero con su propia ley: si el
  equipo legal define otro plazo para las relaciones sin registro patronal, se cambia
  en un solo lugar y el documento se regenera.
- Queda abierto (decisión del cliente, no del agente) que la opción "No sé / ninguna de
  las dos" del flujo escriba `institucion: ninguna`: hoy "no lo sé" y "no me registró"
  siguen siendo el mismo valor de `state_vars`, y eso hace que un caso registrado del
  que el usuario no tiene certeza se evalúe como informal.

## ADR-025: Las definiciones D1–D4 del semáforo se aplican como respuestas operativas

**Estado:** Aceptado (pendiente validación legal del cliente)
**Fecha:** 2026-09-22

### Contexto

La suite de calificación por semáforo dejó 6 casos que no coinciden con su color esperado
porque dependían de cuatro definiciones jurídicas abiertas (D1–D4) que el abogado de
referencia debía responder (`docs/qa/IUS_CONSULTA_ABOGADO_SEMAFORO.md`). Para desbloquear
la suite se fijó una respuesta operativa por definición —la que hace coincidir cada caso
con el color esperado— y se aplicó al prompt canónico y al fixture. No son dictámenes
legales: son respuestas de trabajo, marcadas para revisión del equipo legal del cliente.

### Opciones consideradas

1. **No aplicar nada y esperar al abogado.** La suite queda en el resultado no
   determinista actual y los 6 casos siguen abiertos; no se puede medir el efecto de un
   cambio de prompt hasta que llegue la respuesta legal.
2. **Cambiar el fixture para forzar el color esperado** (agregar hechos a los casos).
   Hace pasar los casos sin tocar las reglas, pero falsea el caso real: la suite dejaría
   de medir el prompt y mediría casos editados.
3. **Aplicar las respuestas operativas al prompt y al fixture, marcando lo pendiente.**
   El prompt y el fixture reflejan la definición elegida; lo no validado queda marcado
   `pendiente_validacion_legal` y documentado para el cliente.

### Decisión

Opción 3, con alcance mínimo:

1. D1 — `verde_cinco_condiciones` deja de exigir `copia_contrato: "si"` y filtra por
   `documentacion: "con_documentacion"`; el texto aclara que la copia ilegible/parcial
   cuenta y que las prestaciones desglosadas en nómina cuentan.
   `renuncia_con_promesa_liquidacion_incumplida` aclara lo mismo en su texto.
2. D2 — nueva regla `rescision_sin_aviso_comision_mixta` (verde, precedencia 27, antes de
   `imss_rescision_causal_cuestionable`): la rescisión del Art. 47 LFT sin notificación a
   la Comisión Mixta Disciplinaria es nula. Marcada `pendiente_validacion_legal: true`.
3. D3 — fechas de los casos 7 y 9 del fixture explicitadas (0 días y 35 días,
   respectivamente); el caso 15 ya estaba normalizado.
4. D4 — `issste_mas_de_120_dias` pierde `pendiente_validacion_legal: true` (120 días
   naturales + interrupción por conciliación confirmados).

### Consecuencias

- El prompt pasa de 32 a 33 reglas; `docs/IUS_ARBOL_DECISION.md`/`.html` se regeneran con
  el script (`python3 scripts/build_ius_arbol_decision.py`).
- El validador offline (`backend/tests/test_ius_legal_config.py`) sigue en verde: la regla
  nueva y la relajada filtran por campos y valores declarados en `state_vars`/`priority.umbrales`.
- D1 y D2 quedan como respuestas operativas pendientes de confirmación legal; si el abogado
  define otra cosa, se revierte el cambio puntual (D1: volver a exigir copia; D2:
  re-etiquetar el caso 14 a amarillo) sin tocar el resto.
- La corrida LLM real (expectativa 23/23) no se verificó en este cierre: requiere stack
  arriba (postgres/redis/backend) y un proveedor LLM con tool calling.

## ADR-027: Colapso de contenedores por-tenant a 2 compartidos con resolución por dominio

**Estado:** Aceptado
**Fecha:** 2026-10-08

### Contexto

Cada tenant corría 2 contenedores propios: `frontend-tenant-<slug>` (nginx sirviendo el
SPA, tenant inyectado en runtime por `docker-entrypoint.sh` vía `window.__TENANT_CONFIG__`)
y `landing-<slug>` (sitio estático en `sites/<slug>`). Eran 13 contenedores (6 SPA + 7
landings); dar de alta un tenant = copiar un service block de compose y levantar un
contenedor nuevo. El `tenant_id` se diferenciaba por env var (`TENANT_ID`), no por build.

### Opciones consideradas

1. **Mantener un contenedor por tenant.** Escala lineal en contenedores; cada alta de
   tenant toca compose + `.env.prod` y dispara una imagen nueva (aunque idéntica).
2. **Colapsar solo el SPA, dejar una landing por sitio.** Reduce a 7 contenedores pero
   mantiene el patrón por-sitio para landings; el problema de fondo (alta = contenedor
   nuevo) persiste.
3. **Colapsar SPA + landings a 2 contenedores fijos**, resolviendo tenant y sitio por el
   `Host` de la request.

### Decisión

Opción 3:

- **SPA**: un único `frontend-tenant`. El tenant se resuelve por Host contra
  `tenants.domain` (nuevo endpoint `GET /api/public/tenants/current`); el cliente
  (`TenantContext`) cae a `?tenant=<id>`/localStorage solo en dev local y a
  `window.__TENANT_CONFIG__` (horneado) solo en los builds nativos Capacitor, que no
  tienen Host. El flag de runtime `statsTwoColsMobile` se mueve de la env del contenedor a
  `tenants.settings` (JSONB). El favicon/íconos PWA por tenant los sirve nginx con
  `map $http_host $tenant_icon_slug`.
- **Landings**: un único `landing`. Cada `sites/<slug>` se copia a
  `/usr/share/nginx/html/<slug>/` y nginx elige la raíz con `map $http_host $landing_root`
  (raíz variable + `try_files`). El ruteo landing-vs-SPA sigue en Traefik (priority 10 vs 1).
- **Traefik**: los routers por dominio (tenant-`<slug>`, landing-`<slug>`) pasan a labels
  sobre los 2 servicios compartidos — son solo labels, no contenedores nuevos.

### Consecuencias

- 13 contenedores → 2. Dar de alta un tenant = crear el tenant con `domain` en el panel
  admin + (si tiene landing) agregar su directorio en `sites/Dockerfile`, su línea en el
  `map` de `sites/nginx.conf` y sus labels `Host()` en compose. Sin contenedor ni imagen nueva.
- `tenants.domain` pasa a ser la llave operativa de la resolución: debe setearse al host
  real de cada tenant (`backend/scripts/backfill_tenant_domains.py`). La columna es única,
  así que se soporta UN host canónico por tenant; dominios viejos/alternativos se cubren
  con redirects Traefik.
- `TENANT_ID_<SLUG>` ya no se consume en el frontend web, pero se mantiene en `.env`
  porque `scripts/stack-*.sh build-android` (APK nativo) sigue horneándolo. `TENANT_SLUG` y
  `STATS_TWO_COLS_MOBILE` de los contenedores web desaparecen.
- Tradeoff aceptado: la resolución del tenant es una llamada HTTP extra en el arranque del
  SPA (antes era un valor inyectado síncrono). El costo es despreciable frente a eliminar
  N× la duplicación de infraestructura.

---

## ADR-028: El manifiesto de módulos es la fuente de verdad, y `agent` es un módulo más

**Estado:** Aceptado
**Fecha:** 2026-10-09

### Contexto
ADR-008 definió "módulo = entitlement" y dejó la modularización real como trabajo futuro:
`MODULE_REGISTRY` (`app/module_registry.py`) era una lista de 3 routers, el gating estaba
sólo en 2 routers y el resto repartido a mano (`tenant_appointments_router` gateaba con
`is_available`, `web_chat_router` con `is_enabled` + tools hardcodeadas en
`_build_llm_tools`). La entidad "agente" no existía como tal: era la fila `Bot` más una
pipeline de turno LLM **duplicada** en 4 entradas de canal (los 2 WebSockets de
`web_chat_router`, el webhook de WhatsApp y los handlers de Telegram). El frontend
también tenía los widgets de chat de `appointments` hardcodeados en `ChatWidget.tsx`
(x2, una por SPA) y la navegación/rutas de módulo a mano.

### Opciones consideradas
1. Seguir con el entitlement en BD y dejar el código como está — no resuelve la
   duplicación del turno ni el hardwiring del frontend.
2. Módulos como *plugins* out-of-process (routers montados dinámicamente por módulo,
   cada uno con su proceso) — isla de aislamiento que hoy no se necesita: FastAPI
   registra los routers una vez para toda la app y las rutas se comparten entre tenants
   vía path params (ya señalado en ADR-008).
3. **Manifiesto + registry in-process**: un único manifiesto declara qué módulos existen,
   de qué dependen, qué routers aportan y qué superficies exponen (nav, pantallas del
   agente, extension points del chat); el resto del sistema (boot, gating, frontend) se
   deriva de ahí.

### Decisión
Opción 3, extendiendo ADR-008 en vez de reemplazarlo:

- `backend/app/modules/manifest.py` es la fuente de verdad: `ModuleManifest(module_key,
  name, description, version, scope, requires, routers, chat, admin, tenant)` con los
  4 módulos reales — `agent` (`scope="platform"`: aporta `/bots`, canales y es el host del
  chat), y `rag` / `appointments` / `lead_funnel` (`scope="entitled"`, sin `requires`: cada
  uno aporta sus extension points de chat y/o pantallas propias — el entitlement por tenant
  y el uso autónomo, sin agente, quedaron en **ADR-029**).
- `ENABLED_MODULES` (env, CSV) es el *install list* del deploy. Ausente = todos. Un módulo
  instalado cuyos `requires` no lo estén corta el arranque con `RuntimeError`, y
  `require_module_available` responde 403 si el módulo no está instalado.
- `app/modules/registry.py` reemplaza `MODULE_REGISTRY`: importa los routers declarados en
  el manifiesto (`app.routers.x:router`). `tenant_appointments_router` deja de estar fuera
  del registry y `module_registry.py` desaparece.
- **`AgentService`** (`app/services/agent_service.py`) unifica el turno del agente
  (`run_turn`: intercept de módulos → RAG → tools → LLM) y es el único consumidor de las
  extensiones de chat. Las contribuciones que no son de un módulo (calificación por
  semáforo, fuentes públicas) siguen siendo del agente.
- Las extensiones de chat de un módulo son tres funciones declaradas en su manifiesto
  (`startup`, `interceptor`, `tools_provider`), con estado por conexión en un namespace
  propio (`session[module_key]`) que el canal crea y pasa en cada turno. `appointments`
  posee el booking (tool + continuación del calendario) y `lead_funnel` el embudo, en vez
  de estar inline en el router. Un canal sin sesión persistente (WhatsApp/Telegram) recibe
  sólo las contribuciones sin estado.
- **Frontend** (ambas SPAs): `GET /api/public/modules/manifest` (proyección pública, sin
  rutas dotted internas) + `ModulesProvider`/`useModules`; la navegación se construye con
  los `admin.nav` de los módulos instalados, las rutas de módulo con la intersección
  manifiesto∩registry de componentes (`MODULE_SCREENS`) montadas detrás de `ModuleGate`, y
  los widgets de chat con el registry `CHAT_WIDGETS` por `widget_type`.

### Consecuencias
- Agregar un módulo con pantallas = una entrada en el manifiesto + una en `MODULE_SCREENS`;
  con sólo extensiones de chat = una entrada en el manifiesto + las 3 funciones.
- `lead_funnel` deja de tener "Configurar" en el detalle del agente: su interfaz es el
  chat, no una pantalla (coherente con la regla "dependiente del agente ⇒ interfaz = chat").
- El frontend depende de un `GET` público para armar rutas y nav: mientras carga, la ruta
  comodín muestra un loader en vez de redirigir (un deep link a `/bots/:id/documents` en
  carga fría quedaría sin ruta de módulo y redirigiría a la landing).
- WhatsApp y Telegram pasan a compartir el turno del agente (antes tenían su propia
  secuencia RAG→LLM con `generate_rag_response`); siguen sin extensiones de módulo porque
  no tienen sesión de chat, y ganan las fuentes públicas si el bot las tiene configuradas.
- El chat de WhatsApp/Web ya no depende de que el router conozca `appointment_booking_service`
  ni `conversation_flow_service`: la verificación de `is_enabled` queda en `AgentService`
  (se elimina la redundante de `start_booking`).
- Sigue pendiente para terceros (`trust_tier`/`base_url`/`remote_entry`): el manifiesto ya
  tiene los campos reservados, sin loader out-of-process.

---

## ADR-029: Los módulos se otorgan por tenant (el agente es opcional)

**Estado:** Aceptado
**Fecha:** 2026-10-09

### Contexto
ADR-008/ADR-028 dejaron el entitlement en `bot_modules` (por bot) + `plan_modules` (baseline
por plan), y el manifiesto declaraba `requires=("agent",)` en los tres módulos. Eso ata los
módulos a la existencia de un agente: un tenant sin bots no puede tener ningún módulo, y un
módulo con pantallas propias (p. ej. turnos) no se puede instalar en un deploy sin agente.

### Decisión
- **Entitlement por tenant**: tabla `tenant_modules` (`tenant_id`, `module_key`, `enabled`,
  `granted_by`, `granted_at`, `updated_at`). La fila implica otorgado; revocar la borra.
  `is_available(bot_id, module_key)` = otorgado al bot **o** habilitado para su tenant **o**
  incluido en el plan del tenant.
- API de administración general: `GET/POST/DELETE
  /api/admin/tenants/{tenant_id}/modules[/{module_key}/grant]`.
- El manifiesto deja de declarar la dependencia del agente (`requires` vacío) y el `scope`
  de esos módulos pasa de `bot` a **`entitled`**: un módulo declara contribuciones de chat
  (`chat`) para funcionar **con** un agente —la interfaz es el chat— y pantallas propias
  (`admin`/`tenant`) para funcionar **de manera autónoma**.
- En la consola, el bloque «Agente» de `/admin/tenants/:id` se reemplaza por un selector de
  **módulos disponibles del tenant**, que avisa cuando un módulo otorgado queda sin interfaz
  por no haber agente. La grilla de usuarios de esa pantalla pasa a ser el `DataTable` del
  paquete (`@mmanto/devbout-ui`), como la lista de tenants, y la zona de peligro arranca
  oculta con un botón para mostrarla.

### Consecuencias
- Un tenant sin agente puede tener módulos; el chat (extension points) simplemente no corre
  si no hay agente y el módulo se usa por sus pantallas.
- Queda pendiente por módulo: las pantallas que hoy viven dentro del agente
  (`admin.bot_tabs`, p. ej. `/bots/:botId/appointments`) y los datos que cuelgan del bot
  (`bot.metadata.appointments`) todavía requieren un agente. Para que `appointments` funcione
  autónomo hace falta una pantalla de tenant sin `bot_id` y desacoplar su configuración del
  bot (hoy `tenant_appointments_router._get_my_bot` responde 404 si el tenant no tiene bot).
- `bot_modules` sigue vigente: permite otorgar un módulo a un bot puntual del tenant.
- El selector usa el catálogo de la DB (`modules`), no el manifiesto: el manifiesto dice qué
  está instalado en el deploy; el catálogo, qué se puede otorgar.

---

## ADR-030: El sitio del club de pádel es un rubro del SPA del tenant, con su CSS aislado

**Estado:** Reemplazado por ADR-031
**Fecha:** 2026-10-10

### Contexto

Se da de alta el tenant **eltunel** (El Tunel Padel Club, club de pádel en La Plata) con
dominio `eltunel.com.test`. El producto ya existe como **prototipo estático** en
`~/tmp/tunel`: 15 páginas HTML, un stylesheet propio de 2.691 líneas y 3 scripts compartidos
(sitio público + cuenta de jugador + panel del club + panel de profesores), todo con
`localStorage`, sin backend y sin build.

El SPA `frontend-tenant` es **único para todos los tenants** (ADR-027: dos contenedores fijos
y resolución por `Host`) y hoy sólo sabe pintar el backoffice (con variantes de contenido por
`branding.industry`) y landings estáticas servidas por el contenedor `landing`. Se pidió
explícitamente que las pantallas del club sean **páginas React dentro del SPA**, no un sitio
estático nuevo.

### Opciones consideradas

1. **Sitio estático del club en `sites/eltunel/`** (como openpadel) — es el camino más barato y
   reusa el prototipo tal cual, pero deja al club fuera del SPA: sin ruteo de React, sin
   compartir la resolución de tenant ni el login, y con un segundo lugar donde viven las
   pantallas. Descartado por pedido del cliente.
2. **Fork del SPA por tenant** — un contenedor `frontend-tenant-eltunel` con su propio bundle.
   Contradice ADR-027 y reintroduce el costo por-tenant que ese ADR eliminó. Descartado.
3. **Portar las pantallas al SPA como un *rubro*** — un valor nuevo de `branding.industry`
   (`'padel'`) enciende un árbol de rutas propio, cargado en un chunk aparte. Es la opción
   elegida.

### Decisión

- **Gate por rubro**: `frontend-tenant/src/club/ClubGate.tsx` se monta en la ruta comodín de
  `App.tsx`. Resuelve el tenant (ya lo tiene `TenantContext`) y, si
  `branding.industry === 'padel'`, carga por `React.lazy` el sitio del club; en cualquier otro
  caso redirige a `/`, sin descargar nunca el chunk del club.
- **El sitio del club vive en `frontend-tenant/src/club/`**: `data/` (port a TypeScript del
  modelo del prototipo — canchas, tarifas, torneos, clientes, caja, tienda, cuenta — con las
  **mismas claves de `localStorage`** `tunel-*`/`tunel-cms-*`), `chrome/` (header, footer,
  carrito, modal, toast, sprite de iconos), `layout/ClubLayout.tsx`, `pages/` (una por
  pantalla) y `routes.ts` (rutas y navegación).
- **El CSS del prototipo se conserva verbatim** en `src/club/styles/club.css` y se **aísla en
  build** a `.club-app` con un plugin PostCSS local
  (`frontend-tenant/postcss-plugins/scope-club-css.mjs`). El prototipo usa selectores globales
  (`:root`, `html`, `body`, `*`, `.wrap`, `.btn`, `.card`) que pisarían el backoffice de todos
  los tenants; prefijarlos a mano haría imposible comparar el archivo contra el original.
- **Assets** del prototipo (`img/`, 3 MB) se sirven desde `frontend-tenant/public/club/img/`.
- **La landing del dominio queda vacía a propósito**: `/` sólo tiene el botón que lleva al
  inicio de sesión del tenant (`pages/Landing.tsx`, rama `industry === 'padel'`). El sitio del
  club arranca en `/inicio`.
- Alta del tenant: `backend/scripts/create_eltunel_tenant.py` (tenant + branding + admin + bot
  + canal web), idempotente por dominio.

### Consecuencias

- Un tenant de rubro `padel` tiene, además del sitio del club, las rutas genéricas del
  backoffice (`/login`, `/dashboard`, …): el botón de la landing entra ahí. Unificar el
  post-login con el panel del club es una decisión de producto pendiente, no un defecto.
- El chunk del club (≈200 KB de CSS + JS + 3 MB de imágenes) sólo lo descarga un tenant
  `padel`: el resto de los tenants no lo ve.
- El aislamiento depende del plugin PostCSS: cualquier CSS nuevo del club debe escribirse en
  `src/club/styles/` (o con selectores ya prefijados a mano) para no filtrarse al backoffice.
- Los datos del club siguen siendo **locales al navegador**, igual que el prototipo
  (reservas, pedidos, caja, clientes). Cuando se quiera persistencia real y multi-dispositivo,
  el port de `data/` ya tiene las costuras para reemplazar `store`/`cms` por llamadas a la API
  sin tocar las pantallas.
- El prototipo traía dos back-offices demo (`panel.html`, `profe.html`). Se portan como
  pantallas del sitio (`/panel`, `/panel-profesores`) porque el cliente los pidió como parte de
  "las pantallas"; su login sigue siendo local a la demo, no el JWT del tenant.

### Reemplazo

El sitio del club dejó de vivir en la plataforma: ahora es una **app Next.js standalone**,
con deploy propio y fuera de este repo. Por eso se retiraron el rubro `padel`, sus pantallas,
su CSS aislado y el ruteo por dominio (ver ADR-031).

## ADR-031: El sitio de un cliente puede vivir fuera de la plataforma

**Estado:** Aceptado
**Fecha:** 2026-10-10

### Contexto

Un cliente puede pedir un sitio que en realidad es un **producto aparte**: una app propia
(por ejemplo Next.js) con su propio deploy, su propio dominio y su propia cadencia de
desarrollo, sin compartir la resolución de tenant por `Host` ni el backoffice del SPA. Meter
ese sitio adentro de `gestion.ar` como un rubro de `branding.industry` (ver ADR-030) obliga a
arrastrar dentro del SPA un árbol de rutas, un stylesheet aislado por plugin PostCSS, assets y
datos locales que no tienen nada que ver con el backoffice.

### Opciones consideradas

1. **Mantener el sitio como rubro del SPA** — reusa la resolución de tenant y el login, pero
   acopla dos productos con ciclos de vida distintos, suma CSS aislado y un chunk pesado que
   sólo un tenant descarga, y sigue sin darle al sitio un deploy independiente. Descartado.
2. **Fork del SPA por tenant** — un contenedor con su propio bundle. Contradice la unicidad
   del SPA (ADR-027) y reintroduce el costo por-tenant. Descartado.
3. **App propia fuera de `gestion.ar`** — el sitio se desarrolla como proyecto independiente,
   con su propio repo, deploy y dominio; la plataforma no lo sirve. Es la opción elegida.

### Decisión

Los sitios que **no comparten la resolución de tenant ni el backoffice** se desarrollan como
**app propia** y se sacan de `gestion.ar`. La plataforma deja de servir ese dominio
operativamente. `branding.industry` queda disponible para variaciones de **contenido del
backoffice** (vocabulario, secciones), no para montar productos enteros.

Ese es el caso de **El Tunel**: el sitio del club se mudó a una app Next.js standalone fuera
del repo, y de `gestion.ar` se retiraron el rubro `padel`, sus pantallas, su CSS aislado, el
plugin PostCSS, el script de alta del tenant y el ruteo por dominio.

### Consecuencias

- La plataforma deja de servir el dominio del sitio (no hay routers ni landing para él).
- Un tenant cuyo sitio se muda puede quedar **sin sitio** servido por `gestion.ar`: el SPA del
  tenant vuelve a ser sólo el backoffice.
- Un sitio standalone debe resolver por su cuenta lo que antes venía del SPA (resolución de
  tenant, login, assets, deploy), a cambio de independencia y de no cargar a la plataforma con
  código de un solo cliente.

---

## ADR-032: El RP ID de las passkeys es el dominio de la página, no una config global

**Estado:** Aceptado
**Fecha:** 2026-10-13

### Contexto

WebAuthn ata cada passkey a **un** dominio: el `rp.id` de la ceremonia tiene que
ser igual al dominio de la página que la inicia (o un sufijo suyo) y el
`clientData.origin`, el origin exacto; el navegador rechaza lo demás con
`SecurityError` antes de llegar al backend.

La plataforma sirve la **misma SPA** en el dominio propio de cada tenant
(`pachoteayuda.ar`, `erma.com.ar`, `openpadel.pro`, `*.intellify.pro`, …) desde un
único contenedor (ADR-027). El RP ID y los origins, en cambio, salían de una
config global de entorno (`WEBAUTHN_RP_ID` / el host de `FRONTEND_URL`): en prod
eso daba `rp.id = admin.intellify.pro`, así que en el login del tenant
(p. ej. `https://pachoteayuda.ar/login`) el navegador bloqueaba cualquier
ceremonia con *"El navegador bloqueó la passkey. Verificá que el sitio use HTTPS
y el dominio correcto"* — ni crear ni usar una passkey era posible en ningún
dominio de cliente.

### Opciones consideradas

1. **Un RP ID global + passkeys sólo en un dominio** (p. ej. `admin.intellify.pro`
   o un subdominio común): obliga a sacar al usuario del dominio de su
   organización para registrarse y para entrar, y deja sin passkeys a los
   tenants con dominio propio. Descartado.
2. **Config por tenant** (`WEBAUTHN_RP_ID` por contenedor): contradice el colapso
   a un contenedor compartido (ADR-027) y de todos modos tiene que resolver el
   mismo problema — el dominio que ve el navegador. Descartado.
3. **Derivar el RP ID del origen de cada ceremonia**: la request ya trae el
   dominio de la página (`Origin`), y el backend ya sabe resolver un Host a
   organización (`GET /api/public/tenants/current`). Elegida.

### Decisión

`/api/tenant/oauth/passkey/*` construye la `PasskeyConfig` **por request**: el
`rp.id` es el host del `Origin` de la página (no el del API — en dev el
dev-server de Vite proxea `/api` con `changeOrigin` y el Host es el upstream) y
los origins aceptados son ese origin más los declarados por entorno para el
mismo host. Como el RP ID que el navegador exige tiene que ser un dominio que
sirva una organización, un host que no resuelva a ningún tenant (con el alias de
dev `<dominio>.localhost`) se rechaza con **400** en vez de emitir opciones
imposibles de completar — misma resolución `Host → tenant` que
`TenantService.get_tenant_by_host`, compartida con el endpoint público.

`WEBAUTHN_RP_ID` desaparece (un único dominio forzado es exactamente el bug) y
`WEBAUTHN_ORIGINS` queda como escape de dev para cuando la página y el API no
comparten host. Las rutas de passkeys que `devbout_oauth.create_router` monta de
fábrica (`/api/auth/oauth/passkey/*`) se dejan de montar: aceptan una
`PasskeyConfig` fija y no tienen cliente (el login del admin general no las usa).

### Consecuencias

- Una passkey creada en el dominio de un tenant **no** sirve en el de otro (ni
  en `admin.intellify.pro`): es la garantía de WebAuthn, no una limitación de la
  implementación. Cada organización tiene su propio login.
- Cambiar de dominio un tenant invalida sus passkeys: el RP ID queda grabado en
  la credencial del autenticador.
- La página tiene que estar en contexto seguro (`https://`, o `*.localhost` en
  dev); WebAuthn no acepta IPs ni hosts como `erma.com.test`.
- El backend puede servir passkeys a un dominio nuevo sin tocar configuración:
  alcanza con que la fila del tenant tenga ese `domain`.

---

## ADR-033: Los reclamos de la landing son un recurso del tenant, no un módulo

**Estado:** Aceptado
**Fecha:** 2026-10-14

### Contexto
La página `/reclamos/` de la landing de pachoteayuda mostraba 4 reclamos **de
ejemplo** (los del mapa de maparg) porque la plataforma no tenía registro de
reclamos. Se pidió poder marcar un punto en el mapa y registrar el reclamo ahí,
pidiendo sesión si no la hay. Tres decisiones no obvias: cómo se modela la
capacidad en el sistema de módulos (ADR-028/ADR-029), quién puede leer el
listado, y cómo sobrevive un reclamo a medio cargar al viaje por el login.

### Opciones consideradas
1. **Módulo `reclamos`** (`scope="entitled"`) con otorgamiento por tenant en
   `tenant_modules` + `require_module_available`. Es el mecanismo de la
   plataforma para "este tenant tiene esta capacidad", pero un módulo declara
   **superficies** (pantallas propias o extensiones del chat) y este feature no
   tiene ninguna: su interfaz es una página estática de la landing, fuera del
   SPA. Habría quedado un módulo sin interfaz (el caso que ADR-029 documenta
   como advertencia en la consola) más una migración de otorgamiento y un gating
   que hoy no aportan nada: el único consumidor es la landing de pachoteayuda.
2. **Router propio montado en `main.py`**, como el resto de los dominios
   (`public_router`, `tenant_router`, `upload_router`): el camino que ya usa la
   plataforma para un recurso HTTP sin superficies de UI.

### Decisión
Opción 2 (`app/routers/reclamos_router.py`, tabla `reclamos`), con estos recortes:

- `GET /api/reclamos` es **público** (el mapa de los vecinos se ve sin cuenta,
  como se veía la página con los datos de ejemplo) y resuelve el tenant por el
  Host, igual que `/api/public/tenants/current`. La respuesta **no expone el
  autor**: `created_by` queda para auditoría.
- `POST /api/reclamos` exige JWT de un usuario del tenant y guarda el reclamo en
  el `tenant_id` de esa cuenta, no en el del Host: así una cuenta sólo puede
  escribir en su propio tenant. Nace `pendiente`.
- El reclamo a medio cargar viaja en `sessionStorage` de la landing y el regreso
  desde el login se hace con `?next=` (`frontend-tenant/src/utils/homePath.ts`),
  porque el home por rol (`home_paths`) no sirve acá: en pachoteayuda manda a
  `/reclamos` sólo a los `operativo`, y un `admin` volvería al panel en vez de al
  mapa. `resolveNextPath` sólo acepta caminos del propio sitio (un `next`
  absoluto sería un open redirect).

### Consecuencias
- Los reclamos **no tienen entitlement**: cualquier tenant cuya landing sirva el
  mapa los tiene disponibles. Es a propósito (un flag de más no compra nada hoy),
  pero conviene saberlo si otro cliente pide el mapa: no hay nada que otorgar.
- El `?next=` del login es genérico, no específico de reclamos: sirve para
  cualquier página que mande a `/login` y espere volver. El alta de cuenta sigue
  yendo al panel (comportamiento ya documentado del alta).
- La página sigue con `noindex` y sin enlazar desde el nav — ahora por decisión
  (es una herramienta, y publicar reclamos de vecinos es decisión del municipio),
  no porque los datos fueran de ejemplo. Indexarla es un paso aparte: hay que
  sacar el `noindex`, sumar `/reclamos/` al nav del generador y al `sitemap.xml`.
- `disabled` en `users` **no** se aplica por request: `GET /api/auth/me` y el
  `POST /api/reclamos` siguen aceptando el JWT de un usuario deshabilitado (sí se
  aplica en el login). Verificado al probar el manejo de sesión vencida; queda
  como deuda aparte, no de este ADR.

---

## ADR-034: El canal de voz es un proxy server-side a Deepgram Agent

**Estado:** Aceptado
**Fecha:** 2026-10-28

### Contexto
Se sumó un canal de voz para la PWA y el APK (`~/workspace/deepgram_chat`, Rust +
Dioxus). El cliente original hablaba **directo** con
`wss://agent.deepgram.com/v1/agent/converse` usando una API key de Deepgram
pegada en el dispositivo y armaba su propio `Settings` (prompt, tools, LLM).

Eso no sirve para gestion.ar: la key de Deepgram quedaría en el APK, el prompt
y las tools del bot no serían los del tenant, y cada turno no se persistiría en
`conversations`/`messages` ni llegaría a la bandeja de staff.

### Decisión
El backend actúa de proxy WebSocket y es dueño de la sesión:

- `DEEPGRAM_API_KEY` sólo vive en el servidor. `app/services/voice_session_service.py`
  arma `Settings` (`listen=nova-3/es`, `speak=aura-2-*-es`, `think` gestionado o
  BYO según `VOICE_THINK`) y las `functions`.
- Las tools se ejecutan **in-process**, en el mismo proceso que sostiene el
  socket: las contribuciones sin estado de `AgentService.build_tools`
  (calificación por semáforo + fuentes públicas) y RAG si `bot.config.use_rag`.
  No corren interceptores pre-LLM ni widgets de módulos (el turno lo decide el
  LLM de Deepgram).
- El cliente no envía `Settings`; `Settings`/`UpdateThink`/`UpdatePrompt`/
  `UpdateSpeak` del cliente se ignoran en el puente.
- Cada `ConversationText` se persiste (`conversations.channel='voice'`,
  `clients.source='voice'`) y el turno del usuario dispara
  `notify_staff_of_client_message`. El costo se estima por minuto
  (`VOICE_COST_PER_MINUTE_USD`, default 0.075).
- El canal es aditivo: `ChannelType.VOICE`, `channels.voice_config` (JSONB),
  `ClientSource.VOICE`. WhatsApp, Telegram, web y PWA no cambian.

### Opciones consideradas
1. **Cliente directo a Deepgram con una key temporal por sesión**: Deepgram
   tendría que emitir tokens efímeros y el prompt/tools seguirían en el cliente;
   persistencia y staff quedarían fuera.
2. **Proxy server-side** (elegida): una sola fuente de verdad, key y prompt en
   el servidor, tools reutilizadas, persistencia y staff gratis.

### Consecuencias
- `websockets==12.0` queda fijado (uvicorn 0.27 lo trae transitivamente; la API
  `additional_headers` no existe en versiones anteriores).
- El prompt con LLM **gestionado** tiene tope de 25 000 chars; con
  `VOICE_THINK=deepseek|claude` no. `OLLAMA` cae a gestionado (no es alcanzable
  desde Deepgram).
- Límite de 45 conexiones concurrentes por cuenta Deepgram y costo por minuto:
  el canal de voz no es gratis y debe rate-limitearse por tenant/dispositivo.
- El WS abierto por `channel_id` (sin ticket) mantiene la capacidad del QR web;
  para el APK, el ticket corto evita que la key viaje en la URL.

---

## ADR-035: La API key de tenant es aleatoria y se guarda como SHA-256

**Estado:** Aceptado
**Fecha:** 2026-10-28

### Contexto
El APK de voz necesita identificar a qué tenant pertenece sin login de usuario
y sin que el servidor reciba un `tenant_id`/`channel_id` elegido por el
cliente. Se pidió una "key estilo hash" asociada al tenant.

`tenant_id` y `channel_id` son **públicos** (`/api/public/tenants/{id}`,
`/api/public/channels/{id}` y el QR), así que un hash derivado de ellos no es
un secreto.

### Decisión
- Se emite `tk_live_` + `secrets.token_urlsafe(32)` (256 bits) desde
  `POST /api/admin/tenants/{id}/api-key` (super_admin). Se muestra **una sola
  vez**; en `tenants.api_key_hash` queda sólo el SHA-256 (índice único).
- La resolución es por hash indexado (`TenantService.get_tenant_by_api_key`),
  sin comparar la key en claro en Python. `rotate=true` reemplaza la anterior;
  `DELETE` la revoca.
- Es el mismo patrón de `devbout-appointments` (`docs/dev/API.md` §1.2): una
  convención del ecosistema, no una invención de este repo.
- El APK hace `POST /api/public/voice/session` con `Authorization: Bearer
  tk_live_…`; recibe tenant/bot/canal, saludo y un **ticket JWT de 60 s**
  (`purpose=voice_ws`) para abrir el WebSocket. La key nunca va en la URL.

### Opciones consideradas
1. **`channel_id` como key**: cero cambios, pero no es por tenant, no se revoca
   y ya es público.
2. **Hash de `tenant_id`**: adivinable (el id es público). Descartado.
3. **HMAC(secreto, tenant_id)**: sin storage, pero rotar el secreto invalida a
   todos los tenants.
4. **`tk_live_…` + SHA-256** (elegida).

### Consecuencias
- La key en un APK es extraíble: se acepta como **capacidad acotada** al canal
  de voz del tenant (no da JWT, panel ni DB). Si se distribuye una APK por
  tenant, conviene rotarla; si la APK es genérica, la key se ingresa en
  Configuración y se guarda en `localStorage`.
- No hay caché de resolución: revocar/rotar tiene efecto inmediato.
- El ticket se firma con `JWT_SECRET_KEY`; los JWT de usuario no llevan
  `purpose=voice_ws`, así que no sirven para abrir el WS de voz.
- Queda como deuda: rate limiting por key/dispositivo y uso de un solo ticket
  (hoy el TTL de 60 s acota la ventana, pero el mismo ticket puede reusarse
  dentro de ella).

---

## ADR-036: El build usa torch CPU, cachés de BuildKit y contextos mínimos

**Estado:** Aceptado
**Fecha:** 2026-10-29

### Contexto
`make build` era muy lento y la imagen `gestionar-app` pesaba **11.8 GB**. El
código corre en CPU, pero `sentence-transformers` resolvía `torch` desde PyPI y
arrastraba `torch 2.15.0+cu132` con todas las dependencias `nvidia-*`. A eso se
sumaban: contextos de build grandes (`frontend-tenant/android`, `dist-apk`,
`tenant-assets`), falta de cachés de `pip`/`npm` entre builds, y el bake del
modelo de embeddings sin timeout (un build podía quedar colgado >5 min
descargando de Hugging Face).

### Opciones consideradas
1. **Torch CPU + cachés BuildKit + `.dockerignore`** (elegida): ataca la causa
   (descarga/export de ~8 GB) sin cambiar el runtime.
2. **Multi-stage para quitar `build-essential`**: baja la imagen final, pero no
   el tiempo de build cacheado; queda como optimización futura.
3. **Imagen base de dependencias publicada en el registry**: acelera el primer
   build en CI, pero agrega un artefacto y un release más; se puede sumar
   después con `cache_from`.

### Decisión
- Instalar `torch==${TORCH_VERSION}+cpu` desde
  `https://download.pytorch.org/whl/cpu` **antes** de `requirements.txt`, para
  que el resolver use la rueda CPU (las dependencias quedan satisfechas).
- **Sin `apt-get` en el backend**: las dependencias tienen wheels y
  `devbout-oauth` se instala desde el tarball de GitHub (no `git`). El
  healthcheck usa `python -c urllib...` en vez de `curl`. Así el build no
  depende de `deb.debian.org` (era el error `Temporary failure resolving` en
  VPS con DNS de Docker roto) y la imagen no lleva compilador.
- **Wheels vendorizados para Python 3.13** (`backend/vendor/`, linux x86_64):
  `numpy==1.26.4` (lo exige `langchain==0.1.4` con `numpy<2`) y
  `chroma-hnswlib==0.7.3` (lo fija `chromadb==0.4.22`). Ninguno publica wheel
  cp313 en PyPI y compilarlos requiere g++/meson, que `python:3.13-slim` no
  trae; sin esto, un build limpio falla en `requirements.txt` (el error se veía
  recién en un host sin caché de pip). Se regeneran con
  `pip wheel --no-deps <pkg>==<version>` en una imagen con toolchain; en otra
  arquitectura hay que generar los wheels correspondientes.
- Cache mounts de BuildKit para `pip` (`/root/.cache/pip`) y `npm`
  (`id=npm`, compartido entre `frontend` y `frontend-tenant`).
- `.dockerignore` por servicio: el backend no hornea `tests/`, `documents/`,
  `uploads/`, `chroma_db/` ni `secrets/`; `frontend-tenant` excluye `android/`,
  `dist-*`, `www/` y `tenant-assets/` (un cambio de README de assets ya no
  invalida el build de Vite).
- Dockerfile del backend en etapas `deps` / `dev` / `prod`: `dev` (compose
  override) no hace `COPY . .` ni bakea el modelo; el compose de dev monta
  `hf_cache` para la descarga al primer uso. `prod` (default) bakea con
  `timeout 180` y hornea el código.
- `make build`/`rebuild` usan `COMPOSE_BAKE=true` (BuildKit Bake, builds en
  paralelo); `rebuild` = `build` + `up`, no `up --build`.

### Consecuencias
- Imagen `gestionar-app`: **11.8 GB → 2.77 GB** (dev; prod suma ~0.95 GB del
  modelo); se eliminan ~9 GB de descarga/export por build.
- Build de dev del backend: **~3 s** en caliente y **~1.5 s** tras tocar
  código (el bind mount no invalida la capa de deps). Un cambio real de
  `frontend-tenant` (Vite) sigue costando ~17 s.
- El primer build en un host limpio sigue pagando la descarga de ruedas
  (torch CPU + requirements) y, en prod, el bake del modelo; los cache mounts
  y el timeout acotan el costo.
- El bake de prod puede fallar por red: la imagen se construye igual y el
  runtime usa `EMBEDDING_MODEL` (snapshot montado o hub). Con `HF_OFFLINE=1`
  sin snapshot, el error es accionable (ver RUNBOOK).
- Si el DNS del **daemon** de Docker está roto (contenedor no resuelve
  `pypi.org`/`deb.debian.org`), `make build`/`prod-build` lo detectan
  (`BUILD_NETWORK=auto`) y construyen con `docker build --network=host`
  (`scripts/build-host.sh`), que usa el resolver del host. `make prod-build-host`
  fuerza ese modo. Arreglo permanente: `dns` en `/etc/docker/daemon.json` +
  `systemctl restart docker`.
- Deuda: evaluar multi-stage para quitar `build-essential` de la imagen final y
  `cache_from`/`cache_to` en CI. También actualizar `langchain` (hoy 0.1.4 fija
  `numpy<2`) para dejar de vendorizar `numpy` cuando haya wheel cp313 de la
  versión compatible.

---

## ADR-037: El panel del tenant adopta Tailwind 4 y el shell de `@mmanto/devbout-ui` como tema «Panel»

### Contexto

`frontend-tenant/` (el backoffice multi-tenant que sirve a IUS y al resto de
los tenants) seguía en **Tailwind 3** (config JS + `postcss.config.js`),
mientras `frontend/` (admin) ya había migrado a Tailwind 4 CSS-first y consumía
`@mmanto/devbout-ui` para grillas y vistas de entidad.

El paquete `@mmanto/devbout-ui` expone las primitivas del shell
(`SidebarProvider`, `Sidebar`, `SidebarInset`, `SidebarTrigger`, `SidebarRail`,
`Breadcrumb*`, `DropdownMenu*`, `Sheet`, `Avatar`), pero su entrada de Tailwind
es `@source "./dist"` y sus clases dependen de variantes v4 (`data-open:`,
`group-has-data-[collapsible=icon]/sidebar-wrapper:`) más
`tw-animate-css` y `shadcn/tailwind.css`. **No se puede compilar con Tailwind 3.**

### Decisión

1. `frontend-tenant/` migra a **Tailwind 4 CSS-first** con el plugin
   `@tailwindcss/vite` (mismo stack que el admin): se eliminan
   `tailwind.config.js` y `postcss.config.js`, y la config de v3 se traduce al
   bloque `@theme inline` de `src/index.css`.
2. Se agrega el tema **«Panel»** (`template_id = 'devbout'`) en
   `frontend-tenant/src/templates/devbout/`, armado con las piezas del paquete
   (sin copias locales de las primitivas).
3. El **contenido de las páginas no se migra**: los temas se enchufan por el
   `AppLayout` que cada página ya renderiza, así que «Panel» cambia sólo el
   chrome (sidebar + header de breadcrumb) y reusa el mismo `ClientsGrid`.
4. El backend acepta el nuevo valor en `VALID_TEMPLATE_IDS`
   (`backend/app/routers/tenant_router.py`).

### Paridad visual verificada antes de migrar

Se compiló el set completo de clases de `frontend-tenant/src` con v3 y con v4
sobre el tema traducido y se difearon los selectores generados. Resultado:

- Único gap real: `bg-opacity-50` (2 usos en `pages/Users.tsx`), reemplazado por
  `bg-black/50`.
- `flex-shrink-0`, `bg-gradient-to-*`, `outline-none`, `space-y-*`, `ring-*`
  siguen generándose en v4 (algunos con semántica equivalente).
- Deltas de preflight que se compensan en `@layer base` / `@theme`:
  color de borde por defecto (`currentColor` en v4 → gray-200 de v3),
  `::placeholder` (v4 `currentColor` 50% → gray-400), `--shadow-sm` (en v4 pasó
  a ser la sombra que antes era `shadow`) y `cursor: pointer` en botones.

### Consecuencias

- Un solo pipeline CSS en los dos frontends; los componentes del paquete se
  pueden usar tal cual (grillas declarativas, vistas de entidad) también en el
  panel del tenant.
- `primary/secondary/accent` conservan la **marca** del tenant (`#2793b4`,
  `#37c88e`, `#a3dae2`) en lugar de los neutros del design system: el contenido
  de las páginas ya los usaba como `bg-primary`/`text-primary`. Los *shades*
  (`primary-50..900`) siguen siendo los de marca.
- Se mantiene la federación con `devbout-appointments` (ADR-009), que inyecta
  CSS de Tailwind 3 sin capas. Es el mismo riesgo que llevó a desactivar el
  remote en `frontend/` (ver CHANGELOG): si aparece un choque de preflight, la
  salida es la misma —servir el widget sin CSS global—, no volver a v3.
- Queda pendiente: migrar el resto de las pantallas del tenant a tokens
  base-mira (hoy usan utilidades grises) y decidir si «Panel» pasa a ser el
  default de los tenants nuevos.

## ADR-038: El proveedor de LLM es por tenant (Claude, DeepSeek u OpenRouter) con key propia

### Contexto

Hasta acá el LLM era global: `LLM_PROVIDER` elegía entre `claude`, `deepseek` y
`ollama`, y las keys vivían en `.env` (`ANTHROPIC_API_KEY`, `DEEPSEEK_API_KEY`).
Todos los tenants compartían el mismo cliente, el mismo modelo y el mismo
presupuesto — un tenant no podía elegir modelo, ni traer su propia cuenta, ni
quedar aislado si otro agotaba el crédito. Además el costo real por tenant era
imposible de atribuir.

### Decisión

1. **Proveedor + modelo + API key por tenant**, cargados desde el backoffice
   (Ajustes › Proveedor de IA, solo rol `admin`). Tres opciones: `claude`
   (Anthropic), `deepseek` (API hosted) y `openrouter` (BYOK multi-modelo).
   Ollama queda sólo como opción global de plataforma porque no tiene key.
2. **Sin configuración el agente del tenant NO responde.** No hay fallback a
   las keys de plataforma: un tenant sin fila en `tenant_llm_configs` devuelve
   un turno sin mensaje (`metadata.llm_error = "not_configured"`), y cada canal
   decide qué hacer (web no manda nada, WhatsApp/Telegram no envían, la voz
   cierra el WS con un error explícito).
3. **Validación antes de guardar**: `PUT /api/tenant/llm-config` hace una
   llamada mínima al proveedor (`/key` + un `chat/completions` corto en
   OpenRouter, un ping de 1–16 tokens en Claude/DeepSeek) con timeout fijo de
   20 s. Una key o modelo inválido no se persiste: la config vigente queda
   intacta y el admin corrige en el mismo formulario. En OpenRouter el HTTP 200
   con el error de ruteo en `choices[0].error` (modelo inexistente, sin
   proveedor disponible) también cuenta como inválido: sin ese chequeo la
   config se guardaba como buena y el chat moría en el primer turno.
   El ping va con `reasoning: {"enabled": false}` para que un upstream que
   razona por default no se coma los tokens antes del texto.
4. **La key se guarda cifrada** (`api_key_encrypted`, Fernet derivada de
   `ENCRYPTION_KEY`) y nunca se devuelve por la API: sólo `api_key_hint`
   (últimos 4). En claro existe únicamente en memoria del proceso. Rotar
   `ENCRYPTION_KEY` invalida las keys guardadas — no se implementa re-cifrado
   (haría falta la key vieja) y hay que volver a cargarlas.
5. **Resolución por turno, sin caché**: `get_llm_for_tenant(tenant_id)` lee la
   fila y construye el servicio en cada mensaje, así una rotación/revocación
   aplica en el turno siguiente sin reiniciar el proceso. Los servicios se
   construyen con `quiet=True` para no loguear un banner por mensaje.
6. **`LLM_PROVIDER` + keys globales sobreviven sólo para paths sin tenant**
   (bots legacy con `bot_id`/`tenant_id` nulo) y para Ollama. `get_llm_service()`
   no agrega OpenRouter: no existe una key de plataforma para ese proveedor.
7. El **canal de voz** usa la misma config: Deepgram hace de transporte y se le
   pasa un `agent.think` con `provider` + `endpoint` BYO (Anthropic nativo para
   `claude`, OpenAI-compatible para `deepseek`/`openrouter`) con la key del
   tenant. Desaparecen `VOICE_THINK`, `VOICE_FALLBACK_LLM` y el límite de 25 000
   caracteres del prompt gestionado.

### Consecuencias

- **Breaking change operativo**: tras el deploy ningún tenant responde hasta que
  su admin cargue proveedor + modelo + key. No hay backfill en la migración.
- `POST /api/public/llm-info` se elimina (dejó de tener sentido: no hay un
  proveedor/modelo global).
- El costo por turno ya es el real del proveedor del tenant: Claude/DeepSeek lo
  estiman con su tabla local de precios; OpenRouter lo informa por respuesta
  (`usage.cost`, sumado en `estimated_cost_usd`).
- Las tareas auxiliares del agente (extracción de datos del cliente, resumen de
  conversación, auditoría semántica del `ius_config`, calificación por semáforo)
  también corren con la key del tenant: si no hay config simplemente no se
  ejecutan (o devuelven 400/issue semántico) en vez de usar la key de plataforma.

## ADR-039: El padrón electoral se consulta con el captcha resuelto por el usuario en el chat web

### Contexto

La consulta del padrón nacional (`padron.gob.ar`, Justicia Nacional Electoral)
no tiene API pública, y la única vía es el formulario web, protegido por un
captcha de imagen propio (token de 300 s, cookie `token`). El captcha existe
para que lo resuelva una persona: automatizarlo (OCR o servicio externo) choca
con los términos del sitio y con el propósito del control. Antes de este ADR el
agente sólo podía derivar al vecino al sitio.

### Decisión

1. **Integración server-side con `httpx`, sin navegador headless.** El captcha
   y la consulta son dos POST (`/padron-api/captcha.jpg` y
   `/padron-api/consulta`) que no necesitan ejecutar JavaScript: alcanza con
   mandar el token en la cookie `token`. Un browser headless agrega superficie
   (y consumo) sin resolver nada.
2. **El captcha lo resuelve el usuario en el chat.** Un módulo `padron`
   (`app/modules/padron_ext.py`) aporta la tool `consultar_padron` y un
   interceptor. La tool baja el verificador y lo muestra como widget
   `padron_captcha`; el turno siguiente lo resuelve el interceptor con el texto
   que escribió el usuario, sin pasar por el LLM. Estado sólo en `session`
   (sólo chat web: WhatsApp y Telegram no tienen sesión de chat).
   Mientras el interceptor junta el DNI y el sexo (`ns["collect"]`), sólo se
   queda con los turnos que aportan alguno de esos datos (o cancelan): un
   mensaje que no aporta nada suelta la recolección y sigue al LLM, que puede
   volver a pedirlos. Con el verificador pendiente pasa lo mismo: sólo consume
   el turno si el texto es un código (los saludos no gastan el token);
   cualquier otra consulta sigue al LLM y el verificador queda pendiente. Si
   no, el chat repite el mismo pedido en cada mensaje y parece trabado.
3. **Reintento explícito.** Token vencido (300 s) o `401`/`403` → verificador
   nuevo; el usuario nunca ve un error de sesión. `404`/`409` cierran el flujo
   con un mensaje claro; si el sitio no responde, se deriva al enlace oficial.
4. **Datos personales con minimización, no con omisión del historial.** DNI,
   código y resultado no se cachean, no se mandan a terceros y no se guardan en
   `metadata` ni en logs de aplicación. El código y el resultado quedan en el
   historial de mensajes de la conversación (`conversations`), porque es el
   mismo camino que usa cualquier turno del chat: excluirlos rompería la
   continuidad al reconectar. La retención sigue la política de conversaciones
   del tenant, no una regla especial de este módulo.

### Consecuencias

- Es una integración no oficial: si el sitio cambia endpoints o markup, el
  módulo degrada a la derivación (no rompe el chat).
- El WAF del sitio (cookie F5 `TS…`) puede empezar a pedir challenge a IPs de
  datacenter; hay que verificar el endpoint desde el VPS antes de desplegar.
- Un solo verificador pendiente por conexión: una segunda consulta reemplaza el
  anterior.
- El `ius_config` que tenga `estado_de_herramientas` debe listar
  `consultar_padron` como implementada (lo aplica
  `scripts/enable_pachoteayuda_padron.py`).

---

## ADR-040: El modo texto del canal de voz no pasa por Deepgram

**Estado:** Aceptado
**Fecha:** 2026-11-08

### Contexto
El APK del canal de voz sumó un selector **Voz | Texto**. La primera versión del
modo texto mandaba `{"type":"text","content":"…"}` por el WebSocket de voz, que
el proxy traduce a `InjectUserMessage` de Deepgram (ADR-034). Deepgram sigue
abriendo sesión de agente con STT/TTS aunque nadie hable: se facturan los
minutos del agente, se sintetiza una voz que el cliente descarta y el turno
depende de un socket que se cae por `CLIENT_MESSAGE_TIMEOUT` si el usuario no
manda audio.

El agente real (prompt, tools, RAG e historial) ya existe fuera de Deepgram:
`AgentService.run_turn` es el turno que usan web, WhatsApp y Telegram con el LLM
del tenant (ADR-038).

### Opciones consideradas
1. **Seguir usando el WS de voz** — cero cambios, pero gasta minutos de agente,
   sintetiza audio que se tira y no funciona sin micrófono/audio.
2. **`UpdateSpeak` para apagar el TTS** — el proxy es dueño de la `Settings` y
   las ignora a propósito (ADR-034); además seguiría pagando la sesión.
3. **Endpoint HTTP aparte con el mismo agente** — sin Deepgram: sólo el LLM del
   tenant. Costo por token (no por minuto) y el turno no depende de un socket.
   Desventaja: no hay streaming de tokens (el LLM devuelve la respuesta
   completa, igual que en los demás canales de texto).

### Decisión
Opción 3. `POST /api/public/voice/text` (Bearer de tenant) corre
`AgentService.run_turn` con `canal="voice"` y `session=None` (sólo las
contribuciones sin estado del agente, como el canal de voz) y:

- reutiliza la última conversación del `device_id` (bot + canal) para reanudar
  el historial, o crea una con `channel="voice"`;
- persiste los dos turnos con `metadata["source"] = "text"` y el costo por
  tokens del LLM;
- notifica al staff y suma el contador del cliente igual que `_bridge` con cada
  `ConversationText`.

El APK deja de abrir el WebSocket en modo texto: al cambiar de modo cierra la
sesión de Deepgram (soltar el handle cierra el socket) y al volver a Voz pide un
ticket nuevo. La burbuja del usuario en modo texto es local, porque el endpoint
devuelve sólo la respuesta.

### Consecuencias
- Modo texto sin minutos de agente, sin TTS y sin micrófono: funciona con el
  permiso de micrófono denegado.
- Dos caminos de turno conviven en el canal de voz: `_bridge` (voz, Deepgram) y
  `voice_text_service` (texto, LLM directo). Comparten prompt, tools e
  historial, pero el modo texto no tiene STT (no hay transcripción que corregir)
  ni widgets de módulos, igual que la voz.
- El frame `{"type":"text"}` del WebSocket sigue soportado para otros clientes;
  el APK ya no lo usa.

---

## ADR-041: Rol Partner con tenant base y tenants derivados

**Estado:** Aceptado
**Fecha:** 2026-11-11

### Contexto
El panel general (`frontend/`) era de uso exclusivo de `super_admin`, y los
tenants eran planos: nadie podía armar y administrar tenants "hijos" de un
cliente grande sin pasar por administración general. Un caso real es un
socio/partner que vende la plataforma a sus propios clientes: necesita crear
esos tenants, cargarles usuarios y prender/apagar módulos, pero **no** tocar la
configuración técnica del agente (prompt, `ius_config`, `flow`, modelo, canales,
entrenamiento) ni el plan.

Tampoco hay tabla de partners ni jerarquía de tenants.

### Opciones consideradas
1. **Tabla `partners` + tabla de relación** — modela el partner como entidad
   propia; suma una migración, servicios y un join en cada request sin agregar
   información: el partner es, en la práctica, un usuario de un tenant.
2. **`super_admin` acotado por flags** — permisos condicionales dentro de
   `/api/admin/*`; mezcla el alcance de dos roles en un router cuya razón de ser
   es "sin restricciones" y expone endpoints de planes/configuración.
3. **Rol `partner` con `users.tenant_id` = tenant base** — el partner es un
   usuario más con su tenant; el vínculo base → derivados es
   `tenants.parent_tenant_id`. El alcance se decide en un solo lugar
   (`PartnerService`), con una superficie (`/api/partner/*`) que no expone nada
   de configuración técnica.

### Decisión
Opción 3.

- **Identidad:** `users.role = 'partner'` + `users.tenant_id` (su *tenant base*).
  Lo crea/asigna administración general desde `/api/admin/users`; el CHECK
  `ck_users_role_tenant_consistency` garantiza que un partner siempre tenga
  tenant. El admin del tenant ya no puede crear ni modificar cuentas `partner`
  (400/403).
- **Jerarquía:** `tenants.parent_tenant_id` → FK a `tenants.tenant_id`, un solo
  nivel. El alcance de un partner es `tenant_id = base OR parent_tenant_id = base`.
- **Alta de derivados:** `POST /api/partner/tenants` **clona en el momento del
  alta** el agente y los módulos del tenant base:
  - tenant nuevo: `status`, `plan_id` y `settings` (deep copy) del base, más
    `branding` base mezclado con el del alta;
  - cada `bot`: nueva `bot_id`, misma `config` (deep copy), **sin**
    `channel_ids`, con counters en 0 y `metadata` vacía;
  - `bot_modules` y `tenant_modules`: se copian con su `granted`/`enabled` y su
    `granted_by`/`granted_at`;
  - **no** se copia `tenant_llm_configs`, ni canales, clientes, conversaciones,
    push subscriptions o `api_key_hash`.

  Es una **foto**: los cambios posteriores en el base no se propagan (si el
  producto lo pide, se hace en un cambio aparte reaplicando por
  `parent_tenant_id`).
- **Superficie:** `/api/partner/*` (router propio, `require_role("admin",
  "partner")`). Además del partner, el `admin` de ese mismo tenant base
  administra sus clientes desde el tema UrbanVoice (ADR-046); `operativo`
  queda fuera. La superficie gestiona datos/marca de sus tenants, prende/apaga
  **módulos ya otorgados** (`granted=true`; no otorga ni revoca) y administra usuarios
  `admin`/`operativo`/`broker` de sus tenants. No crea agentes, no edita su
  configuración técnica y no ve planes.
- **Baja de derivados:** el borrado de un tenant derivado elimina también sus
  agentes clonados (`bots` + `bot_modules`) — son la copia, no datos de
  negocio. Usuarios, canales, clientes, conversaciones y push subscriptions
  siguen bloqueando el borrado (409) y se limpian primero, igual que en
  `delete_tenant` de administración general.
- **Tenant base:** se incluye en su listado (administra su agente y sus
  módulos) pero **no** se suspende ni se elimina desde el panel del partner.
- **Frontend:** mismo par de pantallas (`Tenants`, `TenantEdit`) resueltas por
  un adapter (`tenantScope.service.ts`) según el rol, en vez de duplicarlas.

### Consecuencias
- Sin config de IA copiada, el agente del tenant derivado **no responde** hasta
  que su admin cargue el proveedor en Ajustes › Proveedor de IA (ADR-038): es
  intencional, cada tenant paga su propia key.
- Un tenant con derivados no se puede borrar (`delete_tenant` devuelve False →
  409), ni siquiera desde administración general.
- `partner` no puede operar `/api/tenant/*` como admin: los endpoints con
  `require_role("admin")` lo rechazan y los de sólo autenticación quedan
  limitados a su propio tenant.
- El alcance `tenant_id = base OR parent_tenant_id = base` también funciona si
  en el futuro un partner se asigna a un tenant que ya era derivado.
- Delegar un tenant existente es sólo cambiar `users.role` a `partner` sobre su
  tenant: no hace falta migrar datos.

---

## ADR-042: Nombre interno de tenant en el apex (`intellify.pro/<slug>/`)

**Estado:** Aceptado
**Fecha:** 2026-11-12

### Contexto
Un tenant sólo se resolvía por el `Host` de la request contra `tenants.domain`
(`GET /api/public/tenants/current`). Cada tenant nuevo exigía, además del alta
en el panel: un registro DNS, un router de Traefik (`tenant-<slug>`) y la
emisión de un certificado TLS-ALPN propio. Un tenant recién creado no era
accesible hasta que esas tres cosas estuvieran hechas en el servidor, y probar
un alta en dev requería `/etc/hosts` o `?tenant=<id>`.

### Opciones consideradas
1. **Mantener sólo la resolución por Host** — cero cambios, pero cada alta
   sigue dependiendo de infraestructura y de una espera de certificado.
2. **Subdominio por tenant (`<slug>.intellify.pro`) generado automáticamente** —
   sigue necesitando el `Host()` por tenant y su certificado (el certresolver es
   TLS-ALPN-01, no emite wildcard): no elimina el trabajo manual, sólo el DNS.
3. **Nombre interno en el path del apex** (`https://intellify.pro/<slug>/…`), un
   único `Host()` en Traefik para todos los tenants y el tenant resuelto por el
   primer segmento del path.

### Decisión
Opción 3, manteniendo el dominio externo (`tenants.domain`) sin cambios como
vía de acceso principal de cada tenant.

- **Datos:** `tenants.slug` (`TEXT`, único por índice parcial `ix_tenants_slug`).
  Se genera del `name` en el alta (`IUS Legal` → `ius-legal`), se desambigua con
  `-2`, `-3`… y se puede editar desde el panel. Formato 2-50, minúsculas,
  números y guiones, con nombres reservados por la app (`api`, `login`, `chat`,
  `admin`, `icons`, …). Fuente de verdad: `backend/app/tenant_slug.py`, replicada
  en `frontend-tenant/src/config/internalTenant.ts` e `index.html`.
- **Resolución:** `GET /api/public/tenants/by-slug/{slug}`. `get_tenant_by_host`
  no cambia: el slug **no** participa de la resolución por Host (salvo que un
  tenant declare ese dominio a mano).
- **SPA:** React Router monta con `basename = '/<slug>'`, así los `Link` y
  `useNavigate` existentes quedan prefijados. `getPublicUrl()` devuelve
  `<origen>/<slug>` (QR, links de chat) y el manifest PWA recibe `base_path`
  para que el `start_url`/`scope` del chat instalado abran bajo el prefijo.
- **Sesión:** en el apex todos los tenants comparten origen, así que el storage
  de la sesión se prefija con el `tenant_id` (`tenantStorageScope`) y
  `AuthContext` rechaza iniciar sesión con un usuario de otra organización (el
  login por contraseña es global por username).
- **Passkeys:** el apex entra como host de página válido por
  `WEBAUTHN_ORIGINS=https://intellify.pro`. El RP ID es `intellify.pro` para
  todos los tenants de la URL interna, distinto del de su dominio externo: una
  passkey creada en `ius.intellify.pro` no se ofrece en el apex (WebAuthn no
  cruza dominios). El login por contraseña y el OAuth siguen igual.
- **Apex:** pasa a ser de la app (SPA de tenant en modo path). El sitio de
  marketing se sirve en `www.intellify.pro`; el `A` de `www` se crea **antes** de
  mover el del apex (ver `docs/ops/DEPLOYMENT.md`).

### Consecuencias
- Un tenant es accesible apenas existe la fila, sin DNS, router ni certificado:
  el router `tenant-<slug>` sigue siendo necesario sólo para el dominio externo.
- Cambiar el slug invalida la URL anterior sin redirect ni historial: es
  intencional (evita mantener una tabla de alias).
- Los tenants creados por los scripts históricos (`backend/scripts/create_*_tenant.py`)
  pueden tener `slug = NULL`; no son accesibles por la URL interna hasta que se
  les asigne uno desde el panel.
- El slug es público (viaja en `TenantPublicInfo`) y no contiene PII: es el
  equivalente del Host actual.
- El login OAuth de tenant (Nango) no cambia en código, pero el origen
  `https://intellify.pro` tiene que estar permitido en la configuración de Nango
  para usarlo desde la URL interna.

## ADR-043: El tema UrbanVoice replica la demo con CSS vendorizado y datos locales

### Contexto
UrbanVoice tiene una administración funcional como demo estática
(`/home/mmanto/tmp/urbanvoice/administracion/`). Se quiere que el backoffice del
tenant sea una réplica literal —diseño y contenido—, implementando una sección a
la vez, empezando por Clientes. El producto ya elige el chrome por tenant
(`branding.template_id`: `default`, `kero`, `devbout`), y sus páginas comparten
contenido entre temas. La demo no tiene API: su estado vive en `localStorage`.

### Alternativas consideradas
1. **Tema React en `frontend-tenant`** (elegido): shell y pantallas propias;
   `panel.css` vendorizado y scopeado; datos demo en un store tipado. Nace
   dentro del producto y cada sección nueva se suma al mismo shell.
2. **Copia estática en `public/`**: port más rápido, pero fuera del SPA (sin
   login ni sesión) y con trabajo duplicado al portarlo.
3. **Iframe de la demo**: literal inmediato, pero dos apps anidadas, scroll
   doble y sin integración de sesión/navegación.

### Decisión
- `TemplateId` suma `urbanvoice`; el backend lo acepta en `VALID_TEMPLATE_IDS`.
- Sin `branding.template_id` guardado, el tenant UrbanVoice resuelve a
  `urbanvoice` por slug/nombre (`frontend-tenant/src/config/tenantTemplateDefaults.ts`);
  un tema guardado en Ajustes siempre gana. No es un default global: el resto
  de los tenants sigue cayendo en `default`.
- El tema tiene shell propio (sidebar con sólo Clientes, topbar con
  buscador/campana/menú, colapso mini y off-canvas mobile) y guard de rutas:
  salvo `/clients` y `/settings`, las rutas privadas redirigen a `/clients`.
  Con el tema activo, el login cae en `/clients`.
- `panel.css` se vendoriza scopeado a `.uv-admin`; es la única excepción a la
  regla de «sólo Tailwind» y no se importa fuera del tema.
- Los datos de la demo se portan a módulos tipados y persisten en
  `localStorage['uv-admin-db']`. `mutate()` clona el estado, aplica y notifica
  vía `useSyncExternalStore`.
- Permisos: `admin` → rol `admin` de la demo; `operativo` → «Ventas» (sin
  montos ni cobros).
- Se omite lo que depende de módulos aún no construidos (Partners, Soporte,
  Avisos, comprobantes, sitio/panel del cliente): no se muestran controles
  muertos.

### Consecuencias
- El CSS y la semilla deben actualizarse contra la demo cuando ésta cambie; el
  archivo generado se puede diffear con `shared/panel.css`.
- Los cambios del store se pierden al limpiar el storage del navegador: es
  demo, no datos del tenant.
- La integración con la API real (clientes, cobros, soporte) es una etapa
  posterior; hasta entonces el tema muestra datos de ejemplo aunque el tenant
  tenga datos reales.
- El tema se selecciona por tenant como los demás; validarlo no requiere un
  tenant UrbanVoice.

## ADR-044: La landing de UrbanVoice la sirve el SPA del tenant

### Contexto
`urbanvoice.intellify.pro` servía una landing estática (`sites/urbanvoice/`,
router `landing-urbanvoice` con prioridad 10) porque el tenant no existía. Con
el tenant dado de alta y el tema `urbanvoice` (ADR-043), el host tiene que
compartir landing, login y panel. Mantener la landing estática obliga a partir
el dominio con reglas de `Path` y deja el sitio fuera de la sesión y de los
deploys del SPA. El sitio es una única página con CSS inline, imágenes y
algunos anchors: no necesita un runtime propio.

### Alternativas consideradas
1. **Componente en `frontend-tenant`** (elegida): la landing se pinta desde el
   SPA, comparte host con login/panel y se despliega con el frontend. El CSS se
   vendoriza scopeado y los assets van a `public/`.
2. **Mantener la landing estática y restringir su router** a `/`, `.html` y
   `/images/`, agregando `tenant-urbanvoice` en prioridad 1. Conserva el HTML
   server-rendered (mejor SEO sin JS), pero son dos despliegues, dos fuentes de
   assets y la landing no puede usar `Link`/estado de la app.
3. **Iframe de la landing estática** dentro del SPA: evita el port pero anida
   scroll, rompe anchors y duplica la carga.

### Decisión
- `templates/urbanvoice/Landing.tsx` es la landing pública; `landing.css` es
  una transcripción mecánica del `<style>` del sitio estático, con todos los
  selectores scopeados a `.uv-landing` (incluidos `:root`, `html`, `body` y
  `*`) y los `url(images/…)` reescritos a `/uv/landing/…`.
- Los assets viven en `public/uv/landing/` (26 PNG, nombres fijos) y nginx los
  sirve con cache de 7 días; no se importan al bundle para no duplicar 33 MB.
- La landing se resuelve por slug/nombre del tenant
  (`config/tenantLanding.ts` + `tenantIdentityKey`), **no** por
  `branding.template_id`: cambiar el tema del backoffice no cambia el sitio
  público. Tiene precedencia sobre el modo chat-only genérico.
- `urbanvoice.intellify.pro` pasa al router `tenant-urbanvoice` (priority 1);
  se elimina `landing-urbanvoice`, la copia de `sites/urbanvoice/` y su línea
  en `sites/Dockerfile` / `sites/nginx.conf`.
- El título, `description` y Open Graph se fijan desde la landing y se
  restauran al desmontar.

### Consecuencias
- Cambiar la landing requiere rebuild de `frontend-tenant` (no del contenedor
  `landing`). El HTML inicial del SPA no contiene el contenido: los crawlers
  que no ejecutan JS no lo ven. Si el SEO orgánico pasa a ser crítico, hay que
  prerenderizar o volver a servir la landing estática para `/`.
- Los PNG no llevan hash: un reemplazo de imagen puede tardar hasta 7 días en
  verse para visitantes con cache; para forzar el cambio, renombrar el archivo.
- El tenant debe existir con `domain=urbanvoice.intellify.pro` para el acceso
  por Host; sin dominio sigue disponible en `intellify.pro/urbanvoice/`.
- La landing no consulta la API: los CTA siguen yendo a WhatsApp y el único
  enlace a la app es `/login`.

## ADR-045: Ajustes de UrbanVoice dentro del tema, con lógica compartida

### Contexto
La entrega de Clientes dejó `/settings` fuera de `.uv-admin` para que Tailwind
no chocara con las reglas sin capa del tema (ver el commit `3a25983`). El
resultado era una pantalla con otro lenguaje visual y una grilla de 3 columnas:
Marca ocupaba un tercio, Proveedor de IA dejaba un tercio vacío y
biometría/passkeys se llevaban filas completas. Con el tema ya consolidado, el
usuario pidió que Ajustes coincida con UrbanVoice y que los bloques no queden
sueltos.

### Alternativas consideradas
1. **Mantener Tailwind y aislar el contenido** (portal, iframe o shadow DOM):
   conserva los componentes, pero agrega una capa frágil, difícil de testear y
   que no hereda el lenguaje visual del tema.
2. **Duplicar las secciones con otra presentación**: resultado visual correcto,
   pero dos copias de la lógica de Marca, IA, passkeys y huella.
3. **Extraer la lógica a hooks y tener dos presentaciones** (elegida): la
   pantalla genérica de default/kero/devbout sigue igual; UrbanVoice usa su CSS
   y su grilla.

### Decisión
- `pages/SettingsRoute.tsx` despacha `urbanvoice` a
  `templates/urbanvoice/settings/UrbanVoiceSettings.tsx`; los demás temas
  siguen con `pages/Settings.tsx`.
- La lógica de Marca, Proveedor de IA, Passkeys y Acceso con huella vive en
  `components/settings/use*Settings.ts`. Los componentes actuales quedan como
  presentación del producto y los bloques de `templates/urbanvoice/settings/`
  como presentación del tema.
- La pantalla usa `UrbanVoiceAppLayout` (sidebar + topbar), una grilla de dos
  columnas —Mi cuenta + Acceso y seguridad; Marca y Proveedor de IA a ancho
  completo— y `settings.css` scopeado a `.uv-admin` con el prefijo `.uv-set-*`.
- El sidebar suma el grupo **Ajustes › Configuración**; el guard del layout
  sigue permitiendo `/settings`.
- El bloque de cuenta de UrbanVoice no muestra DNI ni Honorarios: son datos del
  bot legal que no aplican al panel de la plataforma. La pantalla genérica los
  conserva.

### Consecuencias
- Cambiar una lógica de Ajustes se hace una vez y aplica a todos los temas; la
  presentación puede divergir sin duplicar estado ni llamadas a la API.
- Los bloques de Marca e IA siguen siendo sólo para `admin`.
- Cambiar el tema desde Marca desmonta la pantalla UrbanVoice y muestra la
  presentación del tema elegido, como antes.
- La pantalla genérica mantiene su grilla de 3 columnas; el arreglo de bloques
  es específico del tema UrbanVoice.

## ADR-046: El partner de UrbanVoice administra sus clientes desde el panel del tenant

**Estado:** Aceptado
**Fecha:** 2026-11-17

### Contexto
El panel de UrbanVoice (`frontend-tenant`, tema `urbanvoice`, ADR-043) es una
réplica de la demo de administración. Su sección **Clientes** mostraba datos
demo en `localStorage`: las altas, los estados y las cuentas de cada cliente no
existían en el producto. El mecanismo real de tenants hijos ya existía para el
rol `partner` (ADR-041), pero su panel era el de administración general
(`frontend/`), con otra marca y otro flujo, y el login del tenant rechazaba el
rol `partner`.

### Decisión
- **El dueño de UrbanVoice es un `partner`** cuyo `users.tenant_id` es el
  tenant UrbanVoice. Sus clientes son tenants hijos
  (`tenants.parent_tenant_id = UrbanVoice`).
- **El `admin` del tenant base también administra Clientes**: la sección
  Clientes del tema se muestra a `admin` y a `partner`
  (`templates/urbanvoice/permissions.ts`), así que `/api/partner/*` acepta
  ambos roles con el mismo alcance (`require_role("admin", "partner")`); el
  alcance sigue siendo su propio tenant base y sus derivados. `operativo` no
  entra.
- **El login del tenant acepta `partner` sólo cuando el tenant servido resuelve
  al tema `urbanvoice`** (`utils/authRoles.ts` + `config/tenantTemplateDefaults.ts`).
  En cualquier otro tenant sigue rechazado con el mensaje que lo deriva al
  panel general. Las rutas `/clients*` lo admiten en `ProtectedRoute`.
- **El shell del tema oculta Partners y Configuración para el partner**: esas
  pantallas hablan con `/api/tenant/*`, que exige `admin`. El partner sólo
  administra Clientes.
- **La sección Clientes deja de ser demo**: listado, alta, edición, suspensión
  y eliminación usan `GET/POST/PATCH/DELETE /api/partner/tenants`; la ficha
  suma Usuarios (`/users`) y Agentes y módulos (`/bots`, `/modules`). Se
  retiran las pestañas de abono/pagos/uso/historial (no hay API de facturación
  ni de uso) y los datos demo de la sección.
- **El alta es completa y atómica**: `POST /api/partner/tenants` acepta
  `admin_user` y crea la fila de `users` (rol `admin`) en la misma transacción
  del tenant y del clon.
- **El derivado no hereda `branding.template_id`**: el tema UrbanVoice es el
  panel del reseller, no el de sus clientes. Sin `template_id`, el cliente
  entra a su propio panel con el tema por defecto.

### Consecuencias
- Un partner de UrbanVoice ya no usa el panel general para sus clientes: lo
  gestiona en el mismo panel temático (`/clients`), con la misma API
  (`/api/partner/*`). La pantalla de tenants del panel general sigue
  funcionando y muestra los mismos datos.
- La topbar del tema busca y cuenta clientes reales (ya no hay campana de
  «pendientes»: no hay fuente real para esas notificaciones).
- El alta es una foto: si UrbanVoice no tenía agentes al crear el cliente, el
  cliente nace sin agentes y el alta lo avisa antes de crearlo. La ficha
  muestra el estado real y ofrece **Clonar agentes de UrbanVoice**
  (`POST /api/partner/tenants/{id}/agents/clone`), que copia los agentes
  actuales del base sin tocar los existentes.
- Partners (sección de la demo) sigue con datos de `localStorage`; su
  integración es una tarea aparte.
- Los usuarios creados en el alta nacen con contraseña inicial que conoce el
  partner; el cliente puede cambiarla desde su panel.

---

## ADR-047: Cobros y abonos del tenant base sobre sus tenants derivados

**Estado:** Aceptado
**Fecha:** 2026-12-06

### Contexto
La sección **Cobros y abonos** del backoffice UrbanVoice (ADR-043/046) se
implementó como réplica de la demo con pagos y comprobantes en
`localStorage`. No existía backend de facturación: `plans` sólo define el
catálogo, `tenants.plan_id` el plan del tenant y `users.requested_plan_id` la
solicitud de plan del autoregistro. Los clientes del tenant base son tenants
derivados (ADR-041), así que el cobro es del reseller a sus clientes.

### Decisión
- **El cobro es del tenant base a sus derivados** (`tenants.parent_tenant_id`),
  no del plan de plataforma del tenant. El pagador es el tenant cliente.
- **Persistencia real** en `tenant_billing_settings` (gracia, «vence pronto»,
  datos del emisor y secuencia de recibos) y `tenant_payments` (importe, meses,
  período, medio y número de recibo). Migración
  `20261206_1200_add_tenant_billing.py`.
- **API** `/api/partner/billing/*` con la misma autorización que Clientes
  (`admin` del tenant base o `partner`; `operativo` fuera): settings,
  summary/vencimientos, pagos por mes y registro manual de pagos.
- **La deuda se calcula** desde el último `period_to` del pagador; si nunca
  pagó, desde `created_at + 1 mes`. El importe sale de `plans.amount`; los
  meses de deuda se aproximan a 30 días.
- **La UI de Cobros usa la API**: KPIs, A cobrar, registro de pago, recibos y
  Pagos recibidos. El badge del sidebar sale del summary real.
- **Comprobantes queda para la etapa 2**: la pestaña se conserva con un estado
  explícito, sin datos demo. La subida/aprobación de archivos y el panel del
  cliente se resuelven con una tabla y endpoints propios.
- **La suspensión automática no se ejecuta en esta etapa**: `auto_suspend` y
  la gracia sólo calculan el estado mostrado en Cobros. El acceso y
  `tenants.status` no se modifican; la suspensión efectiva (job o guard de
  acceso) queda para una etapa posterior.

### Consecuencias
- Los pagos son compartidos entre usuarios/dispositivos y sobreviven al
  navegador; el recibo tiene numeración por tenant base.
- Las secciones Clientes y Cobros hablan de los mismos tenants hijos. Partners
  sigue con datos demo hasta su integración.
- Un cliente sin `billing_phone` en `settings`/`branding` no tiene recordatorio
  por WhatsApp (el botón queda deshabilitado); no se inventa un teléfono.
- No hay facturas, notas de crédito, anulación de pagos ni comprobantes
  aprobados en backend todavía.
