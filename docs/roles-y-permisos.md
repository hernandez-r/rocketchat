# Roles y permisos en comunidad

## 1) Flujo de login CAS

- El middleware `CASAuth` autentica en CAS.
- `CasProvisioner` crea/actualiza el usuario local.
- `CasRoleSync` sincroniza roles desde grupos CAS.
- Se guarda en `users.cas_roles_synced` qué roles vinieron de CAS en ese login.

Archivos:

- `app/Http/Middleware/CASAuth.php`
- `app/Services/CasProvisioner.php`
- `app/Services/CasRoleSync.php`

## 2) Fuentes del mapeo CAS -> rol local

- Fallback por config: `config/cas_roles.php`
  - Hoy: `UTSM_Desarrollo => admin`
- Mapeo dinámico por UI: tabla `cas_role_mappings`
  - Alta/baja/activo desde `admin/access/cas-role-mappings`

## 3) Regla clave CAS vs manual

- CAS agrega/quita solo roles CAS (los guardados en `cas_roles_synced`).
- Roles manuales asignados en la app se preservan.

## 4) Gestión manual de accesos

- Gestor de accesos: `/admin/access`
  - activar/desactivar usuario
  - asignar/quitar roles manuales
- Mapeo CAS: `/admin/access/cas-role-mappings`
  - grupo CAS (CN) -> rol local
  - activar/desactivar mapeo

## 5) Middleware de rutas (autorización)

- Administración general: `role:admin` (rutas `/admin/*`)
- Administración specs: `role:admin|specs-admin|specs-editor` (rutas `/admin/specs/*`)
- Además hay permisos finos (Spatie) usados en controllers/vistas:
  - `specs.view`
  - `specs.create`
  - `specs.edit`
  - `specs.delete`
  - `specs.publish`

Archivo clave de rutas:

- `routes/web.php`

## 6) Línea de trabajo acordada

- Mantener `config/cas_roles.php` solo con fallback crítico (`admin`).
- Gestionar grupos operativos por UI (`cas_role_mappings`).
- Usar `/admin/access` para excepciones manuales.
- Fuente única para roles CAS: `CasRoleSync` (evitar lógica duplicada en otros servicios).

## 7) API keys (clientes externos)

- Permisos:
  - `api.clients.manage`: crear/editar/activar-desactivar/rotar key.
  - `api.clients.rotate`: solo rotar key.
- Roles sugeridos:
  - `api-admin`: `api.clients.manage` + `api.clients.rotate`.
  - `api-client-manager`: `api.clients.rotate`.
- UI:
  - `/admin/specs/api-clients`
  - Visible en `Equipos > Administración > API keys` para usuarios con esos permisos.
