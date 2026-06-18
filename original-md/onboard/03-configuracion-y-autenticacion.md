# Configuracion Y Autenticacion

## Regla de seguridad

No documentar valores reales de:

- `ROCKETCHAT_AUTH_TOKEN`
- `ROCKETCHAT_USER_ID`
- `AI_AGENT_API_KEY`
- URLs internas si no son publicas
- tokens de visitante
- PAT de usuarios o bots

Usar esta guia para nombres de variables y significado. Los valores reales viven en `.env-localhost` u otro archivo de entorno local.

## Variables de entorno actuales

Variables Rocket.Chat:

```env
ROCKETCHAT_BASE_URL=
ROCKETCHAT_AUTH_TOKEN=
ROCKETCHAT_USER_ID=
ROCKETCHAT_DEFAULT_DEPARTMENT_ID=
ROCKETCHAT_HUMAN_DEPARTMENT_ID=
ROCKETCHAT_AI_DEPARTMENT_ID=
ROCKETCHAT_AI_AGENT_USER_ID=
ROCKETCHAT_ASSIGN_AI_AGENT_ON_CAPTURE=
ROCKETCHAT_TIMEOUT=
ROCKETCHAT_VERIFY_SSL=
ROCKETCHAT_WIDGET_ENABLED=
ROCKETCHAT_POLLING_ENABLED=
ROCKETCHAT_POLLING_SLEEP_SECONDS=
ROCKETCHAT_POLLING_BATCH_SIZE=
ROCKETCHAT_POLLING_MESSAGE_COUNT=
ROCKETCHAT_AI_AGENT_DISPLAY_NAME=
ROCKETCHAT_HANDOFF_CONTEXT_MESSAGE_LIMIT=
```

Variables API IA:

```env
AI_AGENT_BASE_URL=
AI_AGENT_API_KEY=
AI_AGENT_TIMEOUT_SECONDS=
AI_AGENT_VERIFY_SSL=
AI_AGENT_UNAVAILABLE_MESSAGE=
```

## Autenticacion intranet

El chat se renderiza dentro de rutas protegidas por `CASAuth`. El modulo chat no autentica al usuario desde cero. Usa el usuario Laravel ya autenticado.

Campos usados desde `auth()->user()`:

- `getAuthIdentifier()`: se guarda como `chat_conversations.intranet_user_id`.
- `username`: se prioriza como `chat_conversations.ai_user_id`.
- `email`: fallback para `ai_user_id` y perfil visitante.
- `name`, `first_name`, `last_name`: perfil visible del visitante Rocket.Chat.

El metodo que resuelve el usuario para IA esta en:

```php
ChatController::authenticatedAiUserId()
```

Orden actual:

1. `username`
2. `email`
3. id interno Laravel

## Autenticacion API IA

Archivo:

```text
comunidad/app/Services/Chat/AiAgentClient.php
```

La API IA se consume con:

- base URL: `AI_AGENT_BASE_URL`
- timeout: `AI_AGENT_TIMEOUT_SECONDS`
- SSL verify: `AI_AGENT_VERIFY_SSL`
- API key opcional: `AI_AGENT_API_KEY`

Si `AI_AGENT_API_KEY` esta configurada, se envia como:

```text
x-api-key: <valor>
```

Endpoints usados:

```text
GET  /health
POST /user/create/{input_user_id}
POST /user/new_thread/{input_user_id}
POST /chat/invoke/
```

Payload a `/chat/invoke/`:

```json
{
  "message": "texto del usuario",
  "thread_id": "uuid-devuelto-por-api-ia",
  "user_id": "username-cas-o-fallback"
}
```

La API debe devolver al menos:

```json
{
  "type": "ai",
  "content": "respuesta"
}
```

Tambien puede devolver datos auxiliares como `sql_tool_response`.

## Autenticacion Rocket.Chat

Archivo:

```text
comunidad/app/Services/RocketChatService.php
```

Todas las llamadas REST a Rocket.Chat usan:

```text
X-Auth-Token: valor de ROCKETCHAT_AUTH_TOKEN
X-User-Id: valor de ROCKETCHAT_USER_ID
```

Ambos valores deben pertenecer al mismo usuario Rocket.Chat. Si el token pertenece a otro usuario, Rocket.Chat responde `401`.

Permisos necesarios del usuario/token:

- leer salas livechat u omnichannel;
- publicar con `chat.postMessage`;
- transferir sala si se usa handoff por API;
- permiso `message-impersonate` si se usa `ROCKETCHAT_AI_AGENT_DISPLAY_NAME` como alias.

Para que las respuestas aparezcan como el bot real, `ROCKETCHAT_AUTH_TOKEN` y `ROCKETCHAT_USER_ID` deben pertenecer al usuario bot. Si se usa un usuario humano temporal, se puede configurar alias, pero depende del permiso `message-impersonate`.

## Departamentos Rocket.Chat

### Departamento inicial

Variable:

```env
ROCKETCHAT_DEFAULT_DEPARTMENT_ID=
```

Se pasa directamente al widget con:

```js
this.setDepartment(window.rocketChatConfig.departmentId)
```

Recomendacion: usar el `_id` interno del departamento Rocket.Chat. Si se usa nombre literal y la instancia no lo acepta, el widget puede no enrutar correctamente.

Para este flujo, el departamento inicial deberia ser el departamento IA, por ejemplo `AtencionIA`.

### Departamento humano

Variable:

```env
ROCKETCHAT_HUMAN_DEPARTMENT_ID=
```

Se usa en `RocketChatService::assignToHuman()`. El servicio intenta resolver un nombre exacto contra `GET /api/v1/livechat/department`; aun asi, se recomienda usar el `_id` interno.

Para este flujo, deberia apuntar a `Mesa de ayuda` o su `_id`.

### Departamento IA y agente IA

Variables:

```env
ROCKETCHAT_AI_DEPARTMENT_ID=
ROCKETCHAT_AI_AGENT_USER_ID=
ROCKETCHAT_ASSIGN_AI_AGENT_ON_CAPTURE=
```

Si `ROCKETCHAT_ASSIGN_AI_AGENT_ON_CAPTURE=true`, cuando Laravel crea la conversacion local intenta transferir/asignar la sala con `livechat/room.forward`.

`ROCKETCHAT_AI_AGENT_USER_ID` debe ser el `_id` interno del usuario Rocket.Chat, no necesariamente el username visible.

## Configuracion Rocket.Chat esperada

1. Crear usuario bot o usuario operativo que publique respuestas IA.
2. Darle rol de Livechat/Omnichannel Agent.
3. Agregarlo al departamento inicial de IA.
4. Mantenerlo disponible para tomar chats.
5. Configurar el widget para que entre al departamento IA.
6. Configurar departamento humano para handoff.
7. Verificar que el usuario/token pueda leer historial, publicar y transferir.

## Configuracion de polling

Variables recomendadas para evitar rate limit:

```env
ROCKETCHAT_POLLING_ENABLED=true
ROCKETCHAT_POLLING_SLEEP_SECONDS=45
ROCKETCHAT_POLLING_BATCH_SIZE=1
ROCKETCHAT_POLLING_MESSAGE_COUNT=10
```

El polling es lento a proposito. Es la alternativa actual al webhook en ambientes donde Rocket.Chat no puede alcanzar la URL local de Laravel.

## Widget y archivos publicos

El navegador carga:

```text
public/js/chat.js
public/css/chat-rating.css
```

El codigo fuente equivalente esta en:

```text
resources/js/chat.js
```

Si se modifica `resources/js/chat.js`, sincronizar tambien `public/js/chat.js` o ajustar el build para publicar el asset.

