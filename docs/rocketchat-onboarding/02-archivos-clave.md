# Archivos Clave

## Lectura recomendada del codigo

1. `comunidad/config/rocketchat.php`
   - Mapa central de variables de entorno y valores por defecto.
2. `comunidad/resources/views/components/rocketchat-widget.blade.php`
   - Punto donde se inserta el widget, se expone `window.rocketChatConfig`, se carga CSS/JS y se renderiza boton de handoff.
3. `comunidad/resources/js/chat.js`
   - Logica browser: guest token, carga del widget, captura de sala, sync, boton humano y encuesta.
4. `comunidad/app/Http/Controllers/ChatController.php`
   - Endpoints propios del chat: capture-room, sync, handoff, rating y proxy.
5. `comunidad/app/Http/Controllers/RocketChatWebhookController.php`
   - Endpoint publico `POST /api/rocketchat/webhook` con token compartido; responde rapido y encola el procesamiento.
6. `comunidad/app/Services/Chat/ChatConversationService.php`
   - Conversaciones locales, thread IA, guardado de mensajes, cierre y handoff centralizado.
7. `comunidad/app/Services/Chat/RocketChatWebhookService.php`
   - Webhook entrante desde Rocket.Chat y filtrado de mensajes del visitante.
8. `comunidad/app/Jobs/ProcessRocketChatWebhookJob.php`
   - Job de cola que procesa el payload del webhook fuera del request HTTP.
9. `comunidad/app/Services/Chat/ChatPollingService.php`
   - Polling saliente hacia Rocket.Chat como fallback.
10. `comunidad/app/Services/Chat/ChatMessageHandler.php`
   - Flujo principal de mensaje: deduplicacion, comandos, IA, publicacion, imagenes y fallback.
11. `comunidad/app/Services/Chat/AiAgentClient.php`
   - Cliente HTTP de la API IA.
12. `comunidad/app/Services/RocketChatService.php`
   - Cliente HTTP de Rocket.Chat.
13. `comunidad/app/Models/Chat/ChatConversation.php` y `comunidad/app/Models/Chat/ChatMessage.php`
    - Modelos Eloquent del modulo.
14. `comunidad/routes/console.php`
    - Comandos `chat:poll-rocketchat` y `chat:ai-invoke-raw`.
15. `sql_rocketchat.sql` y `sql_rocketchat_add_visitor_token.sql`
    - Esquema SQL plano del modulo.

## Frontend del widget

### `rocketchat-widget.blade.php`

Responsabilidades:

- Solo renderiza si `config('rocketchat.widget_enabled')` esta activo.
- Toma datos del usuario autenticado desde Laravel.
- Define `window.rocketChatConfig`.
- Incluye `public/css/chat-rating.css` con cache busting por `filemtime`.
- Renderiza boton flotante `#requestHumanAgentBtn`.
- Renderiza modal de encuesta.
- Incluye `public/js/chat.js` con cache busting por `filemtime`.

No debe implementar reglas de negocio de IA. Solo prepara datos y UI.

### `resources/js/chat.js` y `public/js/chat.js`

Hay dos copias. En este proyecto el archivo publico es el servido por el navegador. Mantener ambas sincronizadas cuando se cambie el JS.

Responsabilidades:

- Crear/reutilizar `rocket_guest_token` en `localStorage`.
- Configurar visitante Rocket.Chat.
- Configurar custom fields `intranetUserId`, `aiUserId` y `username` cuando el SDK lo soporta.
- Configurar departamento inicial.
- Cargar SDK Livechat.
- Capturar `roomId` mediante eventos o backend.
- Sincronizar estado con `/chat/sync`.
- Ejecutar boton humano con `/chat/handoff`.
- Mostrar y enviar encuesta al cierre.

Claves `localStorage` usadas:

- `rocket_guest_token`.
- `rocket_last_room_id`.

## Backend HTTP

### `RocketChatWebhookController`

Endpoint publico bajo `routes/api.php`:

- `POST /api/rocketchat/webhook`
  - Valida `ROCKETCHAT_WEBHOOK_TOKEN`.
  - Acepta el token por header, query string o body.
  - Crea `ProcessRocketChatWebhookJob`, lo manda a `ROCKETCHAT_WEBHOOK_QUEUE_CONNECTION`/`ROCKETCHAT_WEBHOOK_QUEUE` y responde rapido a Rocket.Chat.

### `ChatController`

Endpoints dentro del grupo autenticado por CAS:

- `POST /chat/capture-room`
  - Entrada: `token`.
  - Busca sala Rocket.Chat asociada al token visitante.
  - Crea/actualiza `chat_conversations`.

- `POST /chat/sync`
  - Entrada: `token`, `rid`, `event`, `payload`, `visitor`.
  - Mantiene conversacion local y cierra si el evento es `ended`.

- `POST /chat/handoff`
  - Entrada: `conversation_id` o `rid` o `token`.
  - Resuelve conversacion y llama `requestHumanHandoff`.

- `POST /chat/rating`
  - Entrada: token, rid y puntajes.
  - Envia encuesta a Rocket.Chat con `livechat/room.survey`.
  - Cierra conversacion local.

- `POST /chat/proxy`
  - Proxy limitado para Rocket.Chat. Usarlo con cuidado en diagnostico.

## Servicios de dominio

### `ChatConversationService`

Responsabilidades:

- `findOrCreateConversation`.
- Asociar usuario intranet, sala Rocket.Chat, visitante y usuario IA.
- Crear usuario/thread IA cuando sea necesario.
- Guardar mensajes.
- Cerrar conversaciones.
- Cerrar conversaciones antiguas del mismo usuario/visitante al capturar una sala nueva.
- Centralizar handoff humano.

Regla importante: toda derivacion debe pasar por `requestHumanHandoff()`.

### `ChatPollingService`

Responsabilidades:

- Actuar como fallback; no es el mecanismo principal en OpenShift.
- Leer conversaciones `open` en modo `ai`.
- Leer historial Rocket.Chat con token visitante.
- Filtrar mensajes del visitante.
- Evitar duplicados por `rocket_message_id`.
- Respetar rate limit si Rocket.Chat devuelve `429`.
- Delegar procesamiento en `ChatMessageHandler`.

### `RocketChatWebhookService`

Responsabilidades:

- Extraer `rid`, texto, id de mensaje, visitante y evento desde payloads de Rocket.Chat.
- Cerrar conversaciones locales si llega un evento de cierre.
- Procesar solo conversaciones `open` en modo `ai`.
- Ignorar mensajes del bot configurado.
- Evitar duplicados por `rocket_message_id`.
- Delegar procesamiento en `ChatMessageHandler`.

### `ChatMessageHandler`

Responsabilidades:

- Guardar mensaje del usuario.
- Ignorar duplicados.
- No llamar IA si `handler_type=human`.
- Detectar comandos exactos de handoff.
- Asegurar `ai_thread_id`.
- Invocar IA.
- Normalizar respuesta e imagenes.
- Publicar respuesta en Rocket.Chat.
- Guardar mensaje IA.
- Publicar mensaje de contingencia si falla la API IA.

### `AiAgentClient`

Responsabilidades:

- `GET /health`.
- `POST /user/create/{input_user_id}`.
- `POST /user/new_thread/{input_user_id}`.
- `POST /chat/invoke/`.

Autenticacion: header `x-api-key` cuando `AI_AGENT_API_KEY` esta configurado.

### `RocketChatService`

Responsabilidades:

- Centralizar llamadas a `/api/v1`.
- Enviar headers `X-Auth-Token` y `X-User-Id`.
- Leer sala/visitante/mensajes.
- Publicar con `chat.postMessage`.
- Transferir con `livechat/room.forward`.
- Resolver nombre exacto de departamento a `_id` cuando aplica.

## Comandos

### `chat:poll-rocketchat`

Procesa mensajes desde Rocket.Chat como fallback local o contingencia. No debe correr en paralelo al webhook salvo que se quiera una redundancia temporal controlada.

```bash
php artisan chat:poll-rocketchat --loop
```

Ejecucion puntual:

```bash
php artisan chat:poll-rocketchat --cycles=1 --force
```

### `chat:ai-invoke-raw`

Invoca la API IA y muestra JSON crudo para diagnostico.

```bash
php artisan chat:ai-invoke-raw --user=usuario-cas "mensaje de prueba"
```

Con thread existente:

```bash
php artisan chat:ai-invoke-raw --user=usuario-cas --thread=uuid-del-thread "mensaje de prueba"
```
