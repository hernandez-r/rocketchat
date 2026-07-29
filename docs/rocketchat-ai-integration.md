# Integración Rocket.Chat + agente IA externo

> Nota de mantenimiento: para onboarding tecnico completo usar tambien `docs/rocketchat-onboarding/`. Esa carpeta documenta el flujo actual, archivos clave, configuracion, base de datos y diagnostico.

## 1. Objetivo

El chat embebido usa Rocket.Chat como canal de conversación, pero la primera atención la realiza un agente IA externo. La intranet ya autentica al usuario, por lo que la conversación local se asocia al `id` interno del usuario de intranet, a una sala de Rocket.Chat y a un thread de la API IA. Para la API IA se usa el `username` CAS/Laravel como `user_id`.

La versión actual es mínima: usa cola Redis/Horizon para procesar webhooks fuera del request HTTP, pero no usa streaming, métricas avanzadas, scoring ni detección semántica.

## 2. Arquitectura simple

- `App\Services\Chat\AiAgentClient`: llama a la API IA externa.
- `App\Services\Chat\ChatConversationService`: crea/recupera conversaciones, guarda mensajes, cierra conversaciones y centraliza la derivación humana.
- `App\Services\RocketChatService`: encapsula llamadas REST a Rocket.Chat.
- `App\Services\Chat\ChatMessageHandler`: procesa mensajes de usuario, detecta comandos explícitos y publica respuestas IA.
- `App\Services\Chat\RocketChatWebhookService`: procesa webhooks entrantes desde Rocket.Chat.
- `App\Services\Chat\ChatPollingService`: lee mensajes nuevos desde Rocket.Chat como fallback.
- `App\Http\Controllers\ChatController`: expone endpoints del widget, captura de sala, encuesta y botón de handoff.
- `App\Http\Controllers\RocketChatWebhookController`: expone `POST /api/rocketchat/webhook`.
- `App\Jobs\ProcessRocketChatWebhookJob`: procesa el payload del webhook desde la cola.

## 3. Flujo de mensajes

1. El usuario logueado abre el chat embebido.
2. El widget configura el visitante Rocket.Chat con nombre/email y conserva localmente el `id` interno de intranet y el `username` para sincronizar la sala con Laravel.
3. Al identificar una sala, el backend crea o recupera `chat_conversations`.
4. En una conversación nueva, el backend guarda la sala localmente sin llamar todavía a la IA. Si `ROCKETCHAT_ASSIGN_AI_AGENT_ON_CAPTURE=true`, intenta asignar la sala al agente/departamento IA de Rocket.Chat.
5. Rocket.Chat llama a `POST /api/rocketchat/webhook` cada vez que llega un mensaje de visitante.
6. Laravel valida el token, encola `ProcessRocketChatWebhookJob` en Redis y responde `200` a Rocket.Chat sin esperar a la IA.
7. Horizon/worker consume el job. Si `handler_type = ai`, el backend asegura el usuario/thread IA usando `ai_user_id` con `/user/create/{input_user_id}` y `/user/new_thread/{input_user_id}`, y luego llama a `/chat/invoke/`.
8. El campo `content` de la respuesta IA se publica en Rocket.Chat.
9. Si se solicita humano por botón o comando, `handler_type` pasa a `human` y ya no se llama a la IA.

## 4. Endpoints IA usados

- `GET /health`
- `POST /user/create/{input_user_id}`
- `POST /user/new_thread/{input_user_id}`
- `POST /chat/invoke/`

Payload enviado a `/chat/invoke/`:

```json
{
  "message": "texto del usuario",
  "thread_id": "uuid-del-thread",
  "user_id": "username-cas-del-usuario"
}
```

Identidad usada:

- `chat_conversations.intranet_user_id`: ID local de Laravel, por ejemplo `3`.
- `chat_conversations.ai_user_id`: `username` CAS/Laravel, por ejemplo `e177008`.
- `chat_conversations.ai_thread_id`: UUID devuelto por `/user/new_thread/{ai_user_id}`.

Respuesta esperada:

```json
{
  "type": "ai",
  "content": "respuesta del agente IA"
}
```

## 5. Tablas SQL

El archivo `sql_rocketchat.sql` recrea sólo:

- `chat_conversations`
- `chat_messages`

Para instancias donde `livechat/messages/{rid}` no esta disponible, `chat_conversations` guarda `rocket_visitor_token` y el polling usa `livechat/messages.history/{rid}` como fallback.

También elimina tablas anteriores no usadas en esta versión mínima:

- `chat_ai_events`
- `chat_ai_interactions`
- `chat_conversation_ai_stats`
- `chat_transfers`
- `chat_agents`
- `chat_visitors`
- `chat_departments`

No hay migraciones Laravel para este módulo.

## 6. Estados

`chat_conversations.handler_type`:

- `ai`: los mensajes normales se envían a la IA.
- `human`: la IA queda desactivada para esa conversación.

`chat_conversations.status`:

- `open`: conversación activa.
- `closed`: conversación cerrada desde evento de fin o encuesta.

## 7. Derivación humana

La derivación está centralizada en:

```php
ChatConversationService::requestHumanHandoff($conversation, $reason)
```

Disparadores soportados:

- Botón `Hablar con agente humano`.
- Comandos exactos: `/humano`, `/agente`, `/soporte`.
- Cualquier controlador/servicio que invoque `requestHumanHandoff`.

No se usa NLP ni clasificación IA para derivar.

Cuando se solicita derivación, el sistema publica en la sala un bloque `Contexto para agente humano` con los últimos mensajes entre usuario e IA. Esto permite que el agente humano vea qué se habló antes de tomar la conversación.

El mensaje de contexto se genera desde `chat_messages`; no usa otra llamada a la IA ni crea tablas adicionales.

## 8. Webhook de Rocket.Chat

La integración procesa mensajes mediante webhook entrante:

```text
POST /api/rocketchat/webhook
```

URL a configurar en Rocket.Chat:

```text
https://<url-publica-openshift>/api/rocketchat/webhook
```

En Rocket.Chat se configura desde `Manage > Omnichannel > Webhooks`. El campo `Secret Token` debe tener el mismo valor que `ROCKETCHAT_WEBHOOK_TOKEN`; Rocket.Chat lo envia como header `X-RocketChat-Livechat-Token`.

También se acepta el token por `Authorization: Bearer <token>`, `X-RocketChat-Webhook-Token`, `X-RocketChat-Webhook-Secret`, `X-RocketChat-Token`, `X-RocketChat-Livechat-Token`, `X-RocketChat-Livechat-Secret`, `X-Webhook-Token`, `X-Webhook-Secret`, campo `webhook_token`, campo `secret` o campo `token`.

El webhook:

1. Valida `ROCKETCHAT_WEBHOOK_TOKEN`.
2. Encola `ProcessRocketChatWebhookJob` en Redis y responde `200` rapido a Rocket.Chat.
3. En el job extrae `rid`, texto, id de mensaje, visitante y evento desde varios formatos de payload.
4. Cierra la conversación local si llega un evento de cierre.
5. Procesa sólo eventos de mensaje (`type=Message`/`Visitor Messages`), no eventos de inicio de sala.
6. Procesa sólo conversaciones `open` con `handler_type = ai`.
7. Evita duplicados con `chat_messages.rocket_message_id`.
8. Ignora mensajes del bot configurado por `ROCKETCHAT_USER_ID` o `ROCKETCHAT_AI_AGENT_USER_ID`.
9. Reutiliza `ChatMessageHandler`, por lo que el flujo IA y handoff queda centralizado.

El webhook no usa sesion CAS. Por eso la conversación debe estar capturada previamente por el widget (`/chat/capture-room` o `/chat/sync`) o el payload debe traer `intranetUserId`/`aiUserId` como custom fields.

Para evitar timeouts del webhook, el endpoint encola el trabajo antes de responder. El job se manda explicitamente a `ROCKETCHAT_WEBHOOK_QUEUE_CONNECTION` y `ROCKETCHAT_WEBHOOK_QUEUE`, por defecto `redis/default`. En OpenShift debe estar activo el worker/Horizon y `ROCKETCHAT_WEBHOOK_QUEUE_CONNECTION=redis`.

## 9. Polling de Rocket.Chat como fallback

El polling queda disponible para pruebas locales o contingencia, pero ya no es el mecanismo principal:

```bash
php artisan chat:poll-rocketchat --loop
```

Para una ejecución puntual:

```bash
php artisan chat:poll-rocketchat --cycles=1
```

El polling:

1. Busca conversaciones `open` con `handler_type = ai`.
2. Lee mensajes con `GET /api/v1/livechat/messages/{rid}`.
3. Si ese endpoint no existe o devuelve error en la instancia, usa fallback `GET /api/v1/livechat/messages.history/{rid}` con `rocket_visitor_token`.
4. Procesa sólo mensajes del visitante.
5. Evita duplicados con `chat_messages.rocket_message_id`.
6. Reutiliza `ChatMessageHandler`, por lo que el flujo IA y handoff queda centralizado.

Por defecto el polling usa `ROCKETCHAT_POLLING_SLEEP_SECONDS=45`, `ROCKETCHAT_POLLING_BATCH_SIZE=1` y `ROCKETCHAT_POLLING_MESSAGE_COUNT=10`. Esto reduce la probabilidad de `HTTP 429` en Rocket.Chat. Si Rocket.Chat devuelve `429`, el comando respeta el tiempo de espera informado por la API antes del siguiente ciclo.

Requisitos Rocket.Chat:

- `ROCKETCHAT_AUTH_TOKEN` y `ROCKETCHAT_USER_ID` deben pertenecer a un usuario/bot con permiso para leer salas livechat (`view-l-room`).
- Para que las respuestas aparezcan como el bot real, `ROCKETCHAT_AUTH_TOKEN` y `ROCKETCHAT_USER_ID` deberían pertenecer al usuario `RocketChatIA`. `ROCKETCHAT_AI_AGENT_DISPLAY_NAME` es opcional; si se usa alias, Rocket.Chat exige permiso `message-impersonate`.
- Para evitar que el visitante quede en cola, crear un usuario Rocket.Chat dedicado a la IA, darle rol de Omnichannel/Livechat Agent, asociarlo al departamento inicial y dejarlo disponible para tomar chats.
- En Rocket.Chat, el departamento inicial del widget debería ser el departamento IA, no el departamento humano final. La derivación humana se hace después con `ROCKETCHAT_HUMAN_DEPARTMENT_ID`.

Configuración recomendada de Rocket.Chat:

1. Crear usuario/agente `asistente-ia`.
2. Asignarle rol de Livechat Agent.
3. Asociarlo al departamento IA usado por el widget.
4. Marcarlo como disponible para Omnichannel.
5. Configurar `ROCKETCHAT_DEFAULT_DEPARTMENT_ID` con el departamento IA.
6. Configurar `ROCKETCHAT_HUMAN_DEPARTMENT_ID` con `Mesa de ayuda` o su `_id`.
7. Opcionalmente configurar `ROCKETCHAT_AI_AGENT_USER_ID` y `ROCKETCHAT_ASSIGN_AI_AGENT_ON_CAPTURE=true` para que Laravel intente transferir/asignar la sala al agente IA al capturarla.

Flujo operativo esperado:

1. El primer mensaje del visitante entra al departamento `AtencionIA`.
2. `RocketChatIA` es el único agente de ese departamento y toma la sala.
3. Rocket.Chat envia el mensaje al webhook de Laravel.
4. Laravel encola `ProcessRocketChatWebhookJob`; Horizon/worker invoca la API IA y publica la respuesta usando el token del bot `RocketChatIA`.
5. Al tocar `Hablar con agente humano`, Laravel pasa `handler_type` a `human` y transfiere la sala al departamento `Mesa de ayuda`.
6. Desde ese momento la sala queda en el flujo/cola normal de atención humana y Laravel deja de llamar a la IA.

Endpoints Rocket.Chat usados para lectura fallback, publicación y transferencia:

- `GET /api/v1/livechat/messages/{rid}`
- `GET /api/v1/livechat/messages.history/{rid}`
- `POST /api/v1/chat.postMessage`
- `POST /api/v1/livechat/room.forward` si se habilita asignación inicial al bot o derivación humana.

Referencias Rocket.Chat:

- `livechat/messages/{rid}` requiere headers de autenticación y permiso `view-l-room`.
- `livechat/messages.history/{rid}` requiere el token del visitante como query param `token`; por eso se guarda `chat_conversations.rocket_visitor_token`.
- `chat.postMessage` permite `alias`, pero sólo si el usuario tiene permiso `message-impersonate`.
- Si la API IA devuelve imagenes en `sql_tool_response[].image`, se agregan al texto como Markdown `![Paso N](url)` y se publica con `parseUrls=false`. No se usan attachments para evitar duplicados y preservar el orden texto-imagen.

Para diagnosticar una respuesta cruda de la API IA:

```bash
php artisan chat:ai-invoke-raw --user=e177008 "mensaje que dispara imagen"
```

El comando crea un thread nuevo si no se pasa `--thread`. Para reutilizar uno existente:

```bash
php artisan chat:ai-invoke-raw --user=e177008 --thread=uuid-del-thread "mensaje"
```

## 10. Cómo probar manualmente

1. Ejecutar el SQL de `sql_rocketchat.sql` en la base de prueba.
2. Configurar las variables de entorno.
3. Confirmar que `GET {AI_AGENT_BASE_URL}/health` responde correctamente.
4. Iniciar sesión en la intranet y abrir el chat.
5. Iniciar una sala Rocket.Chat desde el widget.
6. Verificar que se crea una fila en `chat_conversations` con `handler_type = ai`.
7. Configurar en Rocket.Chat `Manage > Omnichannel > Webhooks` contra `/api/rocketchat/webhook`, con `Secret Token` igual a `ROCKETCHAT_WEBHOOK_TOKEN`.
8. Enviar un mensaje normal desde el widget y verificar:
   - se guarda un mensaje `sender_type = user`;
   - se llama a `/chat/invoke/`;
   - la respuesta se publica en Rocket.Chat;
   - se guarda un mensaje `sender_type = ai`.
9. Enviar `/humano` o usar el botón.
10. Verificar que `handler_type = human`, se publica `Te voy a derivar con un agente humano.`, se agrega el contexto para el agente humano y no se invoca más la IA.

## 11. Variables de entorno

```env
AI_AGENT_BASE_URL=
AI_AGENT_API_KEY=
AI_AGENT_TIMEOUT_SECONDS=30
AI_AGENT_VERIFY_SSL=false
AI_AGENT_UNAVAILABLE_MESSAGE="Estoy teniendo una demora para responder. Por favor intentá nuevamente en unos instantes."

ROCKETCHAT_BASE_URL=
ROCKETCHAT_AUTH_TOKEN=
ROCKETCHAT_USER_ID=
ROCKETCHAT_DEFAULT_DEPARTMENT_ID=
ROCKETCHAT_HUMAN_DEPARTMENT_ID=
ROCKETCHAT_AI_DEPARTMENT_ID=
ROCKETCHAT_AI_AGENT_USER_ID=
ROCKETCHAT_ASSIGN_AI_AGENT_ON_CAPTURE=false
ROCKETCHAT_TIMEOUT=30
ROCKETCHAT_VERIFY_SSL=false
ROCKETCHAT_WIDGET_ENABLED=true
ROCKETCHAT_POLLING_ENABLED=false
ROCKETCHAT_POLLING_SLEEP_SECONDS=45
ROCKETCHAT_POLLING_BATCH_SIZE=1
ROCKETCHAT_POLLING_MESSAGE_COUNT=10
ROCKETCHAT_WEBHOOK_TOKEN=
ROCKETCHAT_WEBHOOK_QUEUE_CONNECTION=redis
ROCKETCHAT_WEBHOOK_QUEUE=default
ROCKETCHAT_AI_AGENT_DISPLAY_NAME=
ROCKETCHAT_HANDOFF_CONTEXT_MESSAGE_LIMIT=12
```

`AI_AGENT_API_KEY` se envia a la API IA como header `x-api-key`.

Si `/chat/invoke/` devuelve error o timeout, se publica `AI_AGENT_UNAVAILABLE_MESSAGE` en Rocket.Chat como respuesta visible y se registra el fallo en logs. No se reintenta automáticamente en esta versión.

`ROCKETCHAT_DEFAULT_DEPARTMENT_ID` es el departamento inicial del widget. Para esta arquitectura debería apuntar al departamento IA o al departamento donde está el agente bot.

`ROCKETCHAT_AI_AGENT_USER_ID` es el `_id` del usuario Rocket.Chat que oficia de agente bot. Si `ROCKETCHAT_ASSIGN_AI_AGENT_ON_CAPTURE=true`, el backend llama a `livechat/room.forward` con ese usuario cuando crea la conversación local.

`ROCKETCHAT_AI_DEPARTMENT_ID` es opcional. Si se configura junto con `ROCKETCHAT_AI_AGENT_USER_ID`, se envía también como `departmentId` en la asignación inicial. Puede ser el `_id` del departamento IA; para local también se intenta resolver por nombre exacto.

`ROCKETCHAT_HUMAN_DEPARTMENT_ID` es opcional. Si está vacío, el sistema cambia la conversación a modo humano y publica el mensaje, pero no ejecuta transferencia de departamento. Si se configura, debe ser el `_id` del departamento de Rocket.Chat; como ayuda para local, el servicio intenta resolver un nombre exacto como `Mesa de ayuda` contra `GET /api/v1/livechat/department`.

## 12. Pendientes

- Confirmar el formato exacto del `thread_id` si la API IA devuelve otra estructura.
- Ajustar `RocketChatService::assignToHuman()` si la instancia usa otro endpoint o payload de transferencia.
- Agregar streaming mediante `/chat/stream`.
- Agregar métricas y auditoría en tablas separadas.
- Agregar pruebas automatizadas con clientes HTTP fakeados.
- Evaluar si el contexto para el agente humano debe publicarse como mensaje visible o integrarse a notas internas de Omnichannel si la instancia lo soporta.
