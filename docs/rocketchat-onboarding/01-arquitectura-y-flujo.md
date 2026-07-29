# Arquitectura Y Flujo

## Objetivo

Rocket.Chat funciona como canal embebido dentro de la intranet. El usuario ya esta autenticado en la intranet, por lo que Laravel conoce su identidad. La primera respuesta la da una API IA externa. Si el usuario solicita una persona, la conversacion pasa a modo humano y Laravel deja de llamar a la IA.

## Cajas principales

```text
Usuario intranet
  Entrada:
    - sesion CAS/Laravel
    - mensaje escrito en widget
  Salida:
    - mensaje visible en Rocket.Chat
    - boton "Hablar con agente humano"

Widget Rocket.Chat embebido
  Entrada:
    - ROCKETCHAT_BASE_URL
    - ROCKETCHAT_DEFAULT_DEPARTMENT_ID
    - datos del usuario autenticado
  Salida:
    - guest token local
    - room id Rocket.Chat
    - eventos started/assigned/ended
    - POST /chat/capture-room
    - POST /chat/sync
    - POST /chat/handoff

Laravel modulo chat
  Entrada:
    - usuario autenticado
    - token visitante Rocket.Chat
    - room id Rocket.Chat
    - webhooks de mensajes desde Rocket.Chat
  Salida:
    - filas en chat_conversations
    - filas en chat_messages
    - jobs en Redis para procesar webhooks
    - llamadas a API IA
    - respuestas publicadas en Rocket.Chat
    - transferencia a humano

Rocket.Chat REST API
  Entrada:
    - X-Auth-Token
    - X-User-Id
    - rid / token visitante / texto de respuesta
  Salida:
    - sala livechat
    - historial de mensajes
    - mensaje publicado
    - transferencia de sala

API IA externa
  Entrada:
    - x-api-key opcional
    - user_id
    - thread_id
    - message
  Salida:
    - content
    - datos auxiliares, por ejemplo sql_tool_response con imagenes
```

## Flujo de apertura de chat

1. Laravel renderiza `rocketchat-widget.blade.php` si `ROCKETCHAT_WIDGET_ENABLED=true`.
2. El Blade expone `window.rocketChatConfig` con:
   - `baseUrl`: Rocket.Chat.
   - `departmentId`: departamento inicial.
   - `user`: datos basicos del usuario autenticado.
3. `resources/js/chat.js` genera o reutiliza `rocket_guest_token` en `localStorage`.
4. El widget se carga desde `{ROCKETCHAT_BASE_URL}/livechat/rocketchat-livechat.min.js`.
5. El JS preconfigura visitante con token, nombre, email y departamento.
6. Cuando Rocket.Chat crea o asigna una sala, el JS intenta obtener el `rid`.
7. Si el evento no trae `rid`, Laravel lo busca contra Rocket.Chat usando el token visitante en `/chat/capture-room`.
8. Laravel crea o actualiza `chat_conversations`.

## Flujo de mensaje hacia IA

```text
Usuario escribe en widget
  -> Rocket.Chat guarda mensaje en sala livechat
  -> Rocket.Chat llama POST /api/rocketchat/webhook
  -> RocketChatWebhookController valida token, encola ProcessRocketChatWebhookJob y responde 200
  -> Horizon/worker consume el job
  -> RocketChatWebhookService filtra mensajes del visitante
  -> ChatMessageHandler guarda sender_type=user
  -> si handler_type=human, termina
  -> si mensaje es /humano, /agente o /soporte, ejecuta handoff
  -> si handler_type=ai, asegura usuario/thread IA
  -> AiAgentClient invoca POST /chat/invoke/
  -> ChatMessageHandler normaliza content e imagenes
  -> RocketChatService publica respuesta en Rocket.Chat
  -> ChatConversationService guarda sender_type=ai
```

## Flujo de thread IA

El `thread_id` no se inventa localmente. Se crea cuando una conversacion necesita llamar por primera vez a la IA.

1. `ChatConversationService::ensureAiThread()` toma `ai_user_id`.
2. Llama a `POST /user/create/{ai_user_id}`.
3. Llama a `POST /user/new_thread/{ai_user_id}`.
4. Guarda el `thread_id` devuelto en `chat_conversations.ai_thread_id`.
5. Cada mensaje posterior usa el mismo `ai_thread_id` para conservar contexto en la API IA.

## Identidad usada

- `intranet_user_id`: identificador interno Laravel del usuario autenticado. Se guarda para trazabilidad local.
- `ai_user_id`: usuario enviado a la API IA. Actualmente se prioriza el `username` CAS/Laravel; si no existe, email; si no existe, id interno.
- `rocket_room_id`: sala Rocket.Chat.
- `rocket_visitor_id`: id del visitante en Rocket.Chat, cuando esta disponible.
- `rocket_visitor_token`: token local usado por el widget y por `livechat/messages.history/{rid}`.

## Handoff humano

La derivacion esta centralizada en `ChatConversationService::requestHumanHandoff()`.

Disparadores:

- Boton flotante "Hablar con agente humano".
- Comandos exactos `/humano`, `/agente`, `/soporte`.
- Cualquier controlador/servicio que llame al metodo central.

Acciones:

1. `handler_type = human`.
2. `status = open`.
3. Publica el mensaje definido en `config('rocketchat.handoff_message')`, actualmente `Te voy a derivar con un agente humano.`.
4. Publica contexto de ultimos mensajes usuario/IA.
5. Intenta transferir sala con `livechat/room.forward`.
6. Guarda mensaje `sender_type=system`.

Desde ese momento `ChatMessageHandler` no invoca mas la API IA para esa conversacion.

## Imagenes devueltas por IA

La API IA puede devolver filas auxiliares con imagenes, por ejemplo `sql_tool_response[].image`.

El handler actual:

- extrae `content`;
- extrae imagenes desde `sql_tool_response`;
- normaliza HTML basico (`<b>`, `<i>`, `<br>`, listas) a Markdown o texto;
- agrega imagenes como Markdown `![Paso N](url)`;
- publica con `parseUrls=false` para evitar duplicados y mantener orden texto-imagen.
