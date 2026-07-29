# Operacion, Pruebas Y Diagnostico

## Logs

Log Laravel:

```bash
docker compose exec comunidad tail -f storage/logs/laravel.log
```

Mensajes relevantes:

- `captureRoom: sala Rocket.Chat capturada`
- `RocketChatWebhookController: webhook encolado`
- `ProcessRocketChatWebhookJob: webhook procesado`
- `RocketChatWebhookService: mensaje procesado por webhook`
- `RocketChatWebhookService: sala cerrada por webhook`
- `ChatMessageHandler: invocando agente IA`
- `ChatMessageHandler: respuesta IA publicada en Rocket.Chat`
- `ChatMessageHandler: no se pudo obtener respuesta IA`
- `ChatMessageHandler: mensaje de contingencia IA publicado en Rocket.Chat`
- `ChatPollingService: no se pudieron leer mensajes de Rocket.Chat`
- `No se pudo ejecutar la transferencia humana en Rocket.Chat`

## Webhook

Endpoint:

```text
POST /api/rocketchat/webhook
```

Configurar en Rocket.Chat:

```text
https://<url-publica-openshift>/api/rocketchat/webhook
```

En `Manage > Omnichannel > Webhooks`, poner el mismo valor de `ROCKETCHAT_WEBHOOK_TOKEN` en `Secret Token` y activar al menos `Visitor Messages` y `Chat Close`.

`Visitor Messages` es el evento que dispara la IA. Si en logs aparece un `POST /api/rocketchat/webhook` al iniciar el chat pero no aparece otro `POST` cuando el usuario envia un mensaje, falta activar `Visitor Messages` o Rocket.Chat no esta disparando ese evento.

El endpoint del webhook responde rapido y encola `ProcessRocketChatWebhookJob`. El job se manda a `ROCKETCHAT_WEBHOOK_QUEUE_CONNECTION=redis` y `ROCKETCHAT_WEBHOOK_QUEUE=default`. Para que la IA procese el mensaje sin ocupar procesos web debe estar activo Horizon/worker. Si aparece `RocketChatWebhookController: webhook encolado` pero no aparecen logs `ProcessRocketChatWebhookJob` ni `ChatMessageHandler`, revisar el worker.

Probar desde fuera del pod con un payload minimo, reemplazando valores:

```bash
curl -X POST 'https://<url-publica-openshift>/api/rocketchat/webhook' \
  -H 'Content-Type: application/json' \
  -H 'X-RocketChat-Livechat-Token: <token>' \
  -d '{"rid":"<rid>","text":"prueba webhook","message_id":"manual-test-1","visitor":{"_id":"<visitor-id>"},"intranetUserId":"<id-laravel>","aiUserId":"<usuario-cas>"}'
```

Si responde `401`, revisar `ROCKETCHAT_WEBHOOK_TOKEN` y como Rocket.Chat envia el token. Si responde `200` pero en logs el job queda con `reason=missing_conversation`, primero abrir el chat desde la intranet para que `/chat/capture-room` cree `chat_conversations`, o asegurar que el payload traiga `intranetUserId`.

## Polling fallback

Ejecutar una pasada:

```bash
docker compose exec comunidad php artisan chat:poll-rocketchat --cycles=1 --force
```

Ejecutar loop:

```bash
docker compose exec -d comunidad php artisan chat:poll-rocketchat --loop
```

No dejar el loop activo en OpenShift si el webhook ya esta funcionando, salvo contingencia controlada.

Ver si ya hay polling activo:

```bash
docker compose exec comunidad sh -lc 'ps -ef | grep "chat:poll-rocketchat" | grep -v grep || true'
```

Reiniciar polling:

```bash
docker compose exec comunidad pkill -f chat:poll-rocketchat
docker compose exec -d comunidad php artisan chat:poll-rocketchat --loop
```

La salida del comando muestra:

```text
rooms=<n> seen=<n> processed=<n> skipped=<n> failed=<n> rate_limited=<n> retry_after=<n>s
```

Interpretacion:

- `rooms=0`: no hay conversaciones abiertas en modo IA con token visitante.
- `seen=0`: Rocket.Chat no devolvio mensajes para esas salas.
- `processed=0` y `skipped>0`: mensajes duplicados, mensajes no visitante o mensajes vacios.
- `failed>0`: revisar logs.
- `rate_limited>0`: Rocket.Chat devolvio `429`; subir `ROCKETCHAT_POLLING_SLEEP_SECONDS` o bajar batch.

## Prueba directa de API IA

Sin pasar por widget ni Rocket.Chat:

```bash
docker compose exec comunidad php artisan chat:ai-invoke-raw --user=usuario-cas "mensaje de prueba"
```

Con thread existente:

```bash
docker compose exec comunidad php artisan chat:ai-invoke-raw --user=usuario-cas --thread=uuid-del-thread "mensaje de prueba"
```

Usar esto para revisar el JSON crudo, especialmente respuestas con imagenes.

## Validar autenticacion Rocket.Chat

Sin mostrar tokens:

```bash
docker compose exec comunidad php artisan tinker --execute='$rc=app(App\Services\RocketChatService::class); $me=$rc->makeRequest("GET","me"); echo json_encode(["username"=>$me["username"] ?? ($me["user"]["username"] ?? null),"name"=>$me["name"] ?? ($me["user"]["name"] ?? null)], JSON_UNESCAPED_UNICODE).PHP_EOL;'
```

Si devuelve `401`, revisar:

- `ROCKETCHAT_AUTH_TOKEN`;
- `ROCKETCHAT_USER_ID`;
- que ambos pertenezcan al mismo usuario;
- que el PAT no haya expirado o sido revocado.

## Validar captura de sala

En navegador, consola esperada:

```text
[RC] Chat iniciado - capturando roomId via backend
[RC] roomId capturado via backend (...): <rid>
```

En logs Laravel:

```text
captureRoom: sala Rocket.Chat capturada
```

Si no aparece:

- revisar que el usuario este autenticado en intranet;
- revisar que `ROCKETCHAT_BASE_URL` apunte al servidor correcto;
- revisar que el widget este cargando `/livechat/rocketchat-livechat.min.js`;
- revisar horario comercial y disponibilidad del departamento/agente en Rocket.Chat;
- revisar que el departamento inicial exista y tenga agente disponible.

## Validar respuesta IA desde widget

1. Iniciar chat desde widget.
2. Confirmar fila nueva en `chat_conversations`.
3. Confirmar que Rocket.Chat tiene configurado el webhook.
4. Escribir mensaje desde widget.
5. Revisar logs:

```text
RocketChatWebhookController: webhook encolado
ProcessRocketChatWebhookJob: webhook procesado
RocketChatWebhookService: mensaje procesado por webhook
ChatMessageHandler: invocando agente IA
ChatMessageHandler: respuesta IA publicada en Rocket.Chat
```

6. Confirmar filas `sender_type=user` y `sender_type=ai` en `chat_messages`.

## Handoff humano

Formas soportadas:

- boton flotante;
- mensaje exacto `/humano`;
- mensaje exacto `/agente`;
- mensaje exacto `/soporte`.

Resultado esperado:

- `handler_type=human`;
- mensaje visible `Te voy a derivar con un agente humano.`;
- mensaje visible de contexto para agente humano;
- transferencia a `ROCKETCHAT_HUMAN_DEPARTMENT_ID` si esta configurado;
- no se invoca mas la IA para esa conversacion.

Si Rocket.Chat responde:

```text
error-forwarding-department-target-not-allowed
```

Revisar permisos de transferencia y configuracion de departamentos en Rocket.Chat. El backend igual deja la conversacion local en modo humano, pero puede no mover la sala de departamento.

## Errores frecuentes

### `AI_AGENT_BASE_URL no esta configurada`

Falta variable de entorno o el contenedor no tomo cambios. Revisar `.env-localhost` y limpiar cache de config si aplica.

```bash
docker compose exec comunidad php artisan optimize:clear
```

### `AI agent API error: HTTP 504`

La API IA o un gateway/proxy delante de la API IA no respondio dentro del timeout. Si el error aparece cerca de 30 segundos aunque `AI_AGENT_TIMEOUT_SECONDS` sea mayor, probablemente corta el route/proxy upstream, no Laravel. Revisar logs del servicio IA en la misma hora, timeout del gateway y duracion real de `/chat/invoke/`.

Con el webhook encolado correctamente, un `504` no deberia producir `499` en `POST /api/rocketchat/webhook`. Si aparece `499`, el pod probablemente esta corriendo codigo viejo o el procesamiento sigue sin salir del request HTTP.

### `Rocket.Chat API error: HTTP 401`

Token Rocket.Chat invalido o `X-User-Id` no corresponde al token.

### `Rocket.Chat API error: HTTP 404` leyendo mensajes

Algunas instancias no soportan `livechat/messages/{rid}`. La implementacion actual usa `livechat/messages.history/{rid}` con `rocket_visitor_token`. Verificar que `chat_conversations.rocket_visitor_token` este cargado.

### No responde IA aunque hay sala

Revisar:

- webhook configurado contra `/api/rocketchat/webhook`;
- `ROCKETCHAT_WEBHOOK_TOKEN` igual en Laravel y Rocket.Chat;
- log `RocketChatWebhookController: webhook encolado`;
- worker/Horizon activo si el webhook ya encolo;
- conversacion `status=open`;
- conversacion `handler_type=ai`;
- logs de `ProcessRocketChatWebhookJob` y `RocketChatWebhookService`;
- que el mensaje no sea duplicado por `rocket_message_id`.

### Respuesta publicada con usuario equivocado

Revisar:

- `ROCKETCHAT_AUTH_TOKEN`;
- `ROCKETCHAT_USER_ID`;
- si se usa `ROCKETCHAT_AI_AGENT_DISPLAY_NAME`, permiso `message-impersonate`.

## Cache y assets

El Blade carga CSS/JS con `filemtime`, por lo que normalmente un refresh fuerte alcanza.

Si el navegador mantiene assets viejos:

- usar `Ctrl+F5`;
- revisar que `public/js/chat.js` y `resources/js/chat.js` esten sincronizados;
- revisar que `public/css/chat-rating.css` sea el archivo servido.

## Checklist para una prueba end to end

1. Variables `.env-localhost` completas, sin exponer valores.
2. `php artisan optimize:clear` si se cambiaron variables.
3. Usuario/agente Rocket.Chat disponible en departamento IA.
4. Widget entra al departamento IA.
5. Nueva fila `chat_conversations`.
6. Webhook configurado y autenticado.
7. `RocketChatWebhookController: webhook encolado`.
8. `ProcessRocketChatWebhookJob: webhook procesado`.
9. Mensaje visitante guardado como `user`.
10. Llamada IA visible en logs.
11. Respuesta publicada en Rocket.Chat.
12. Mensaje IA guardado como `ai`.
13. Boton humano cambia `handler_type` a `human`.
14. Mensajes posteriores no invocan IA.
