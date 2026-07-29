# Base De Datos

## Archivos SQL

El modulo usa SQL plano, no migraciones Laravel.

Archivos:

```text
sql_rocketchat.sql
sql_rocketchat_add_visitor_token.sql
```

`sql_rocketchat.sql` recrea el esquema minimo y elimina tablas antiguas del modulo chat. Es apto para ambiente de prueba donde no hace falta preservar datos.

`sql_rocketchat_add_visitor_token.sql` agrega `rocket_visitor_token` si ya existia el esquema anterior.

## Tablas actuales

### `chat_conversations`

Representa una conversacion local asociada a una sala Rocket.Chat y a un thread IA.

Campos:

| Campo | Tipo conceptual | Uso |
| --- | --- | --- |
| `id` | bigint | Identificador local |
| `intranet_user_id` | string | ID interno Laravel del usuario autenticado |
| `rocket_room_id` | string | Sala Rocket.Chat livechat |
| `rocket_visitor_id` | string nullable | ID visitante Rocket.Chat cuando esta disponible |
| `rocket_visitor_token` | string nullable | Token visitante usado para leer `messages.history` |
| `ai_user_id` | string nullable | Usuario enviado a la API IA, normalmente username CAS |
| `ai_thread_id` | string nullable | Thread devuelto por `/user/new_thread/{ai_user_id}` |
| `handler_type` | enum | `ai` o `human` |
| `status` | enum | `open` o `closed` |
| `created_at` | timestamp nullable | Creacion |
| `updated_at` | timestamp nullable | Ultima actualizacion |
| `closed_at` | timestamp nullable | Cierre local |

Indices y claves:

- `rocket_room_id` unico.
- `ai_thread_id` unico.
- indice por `intranet_user_id`.
- indice por `rocket_room_id`.
- indice por `rocket_visitor_token`.
- indice por `ai_thread_id`.
- indice por `handler_type`.
- indice por `status`.

Reglas funcionales:

- Una sala Rocket.Chat representa una conversacion local.
- Una conversacion nueva empieza con `handler_type=ai` y `status=open`.
- Cuando se solicita humano, `handler_type` pasa a `human`.
- Cuando termina o se envia encuesta, `status` pasa a `closed`.
- Al capturar una sala nueva del mismo usuario/visitante, se cierran conversaciones abiertas anteriores.

### `chat_messages`

Representa mensajes locales asociados a una conversacion.

Campos:

| Campo | Tipo conceptual | Uso |
| --- | --- | --- |
| `id` | bigint | Identificador local |
| `conversation_id` | bigint | FK a `chat_conversations.id` |
| `rocket_message_id` | string nullable | ID del mensaje Rocket.Chat |
| `sender_type` | enum | `user`, `ai`, `human`, `system` |
| `message_text` | longtext | Texto guardado localmente |
| `created_at` | timestamp nullable | Creacion |

Indices y claves:

- `rocket_message_id` unico.
- FK `conversation_id` con delete cascade.
- indice por `conversation_id`.
- indice por `rocket_message_id`.
- indice por `sender_type`.

Reglas funcionales:

- Los mensajes de visitante se guardan como `sender_type=user`.
- Las respuestas IA se guardan como `sender_type=ai`.
- Los eventos internos, por ejemplo handoff, se guardan como `sender_type=system`.
- `rocket_message_id` evita procesar dos veces el mismo mensaje recibido por webhook o leido por polling fallback.

## Datos que se guardan

Se guarda:

- relacion usuario intranet - sala Rocket.Chat - thread IA;
- token visitante Rocket.Chat necesario para leer historial;
- mensajes intercambiados entre usuario e IA;
- mensajes de sistema para trazabilidad minima;
- estado de conversacion y derivacion.

No se guarda:

- credenciales Rocket.Chat;
- API key IA;
- token PAT Rocket.Chat;
- metricas avanzadas;
- eventos IA detallados;
- streaming;
- embeddings;
- prompts internos.

## Consultas utiles

Ultimas conversaciones:

```sql
SELECT
    id,
    intranet_user_id,
    rocket_room_id,
    rocket_visitor_id,
    ai_user_id,
    ai_thread_id,
    handler_type,
    status,
    created_at,
    updated_at,
    closed_at
FROM chat_conversations
ORDER BY id DESC
LIMIT 10;
```

Mensajes de una conversacion:

```sql
SELECT
    id,
    conversation_id,
    rocket_message_id,
    sender_type,
    LEFT(message_text, 500) AS preview,
    created_at
FROM chat_messages
WHERE conversation_id = :conversation_id
ORDER BY id ASC;
```

Conversaciones abiertas en modo IA que el polling puede leer:

```sql
SELECT
    id,
    intranet_user_id,
    rocket_room_id,
    rocket_visitor_token,
    ai_user_id,
    ai_thread_id,
    updated_at
FROM chat_conversations
WHERE status = 'open'
  AND handler_type = 'ai'
  AND rocket_visitor_token IS NOT NULL
  AND rocket_visitor_token <> ''
ORDER BY id DESC;
```

## Tablas antiguas eliminadas por el SQL base

`sql_rocketchat.sql` elimina tablas anteriores que no se usan en la version minima:

- `chat_ai_events`
- `chat_ai_interactions`
- `chat_conversation_ai_stats`
- `chat_transfers`
- `chat_agents`
- `chat_visitors`
- `chat_departments`

No recrearlas en esta etapa salvo que se agregue una funcionalidad concreta que las necesite.
