# Onboarding Rocket.Chat + IA

Esta carpeta resume la integracion actual entre la intranet, Rocket.Chat embebido y el agente IA externo. Esta pensada para que una persona nueva pueda entender el flujo sin revisar primero todo el proyecto.

No contiene credenciales. Para valores reales revisar el archivo local de entorno correspondiente, por ejemplo `.env-localhost`, sin copiar valores a documentacion ni tickets.

## Orden recomendado de lectura

1. `01-arquitectura-y-flujo.md`
   - Entender el flujo end to end: widget, sala Rocket.Chat, conversacion local, webhook, IA y handoff.
2. `02-archivos-clave.md`
   - Ubicar que archivo hace cada cosa y en que orden conviene leer el codigo.
3. `03-configuracion-y-autenticacion.md`
   - Entender variables de entorno, autenticacion contra Rocket.Chat, autenticacion contra IA y departamentos.
4. `04-base-de-datos.md`
   - Entender tablas, campos, indices y que datos se guardan.
5. `05-operacion-pruebas-y-diagnostico.md`
   - Probar webhook, revisar logs, probar IA, diagnosticar tokens, rate limits y handoff.

## Resumen corto

La intranet autentica al usuario con CAS y renderiza el widget Rocket.Chat. Rocket.Chat es el canal visible de conversacion. Laravel crea una conversacion local asociando:

- usuario de intranet,
- sala Rocket.Chat,
- visitante Rocket.Chat,
- usuario/thread de la API IA.

La respuesta inicial la da el agente IA externo. En ambientes con URL publica, como OpenShift, la implementacion procesa mensajes por webhook entrante desde Rocket.Chat hacia Laravel. El request HTTP solo valida y encola el trabajo; Horizon/worker consume la cola Redis e invoca la IA. El polling queda como fallback para local o contingencia.

Cuando el usuario solicita humano, el sistema:

1. cambia `chat_conversations.handler_type` a `human`;
2. publica un mensaje de derivacion;
3. publica contexto de la conversacion previa con IA;
4. intenta transferir la sala al departamento humano de Rocket.Chat;
5. deja de invocar la IA para esa conversacion.

## Decisiones actuales

- El webhook es el mecanismo principal en ambientes con URL publica.
- El procesamiento del webhook debe correr por Redis/Horizon para evitar timeouts de Rocket.Chat.
- No se usa streaming de la API IA.
- No hay metricas avanzadas ni tablas de auditoria IA.
- No hay migraciones Laravel para este modulo. El esquema se maneja con SQL plano.
- La deteccion de derivacion es explicita: boton o comandos exactos.
- Las imagenes devueltas por IA se publican como Markdown en el texto para preservar el orden con el contenido.

## Limites de alcance

El trabajo del modulo chat no debe modificar:

- autenticacion general de la intranet,
- usuarios globales de la plataforma,
- permisos generales,
- navegacion general,
- infraestructura o deploy,
- logica de negocio ajena a Rocket.Chat/chat.
