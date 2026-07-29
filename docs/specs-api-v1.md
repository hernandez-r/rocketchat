# Specs API v1

API de consulta de especificaciones (solo lectura) para clientes autorizados.

## Base URL

- DESA local: `https://localhost/api/v1/specs`
- Producción: `https://<host>/api/v1/specs`

## Endpoints

## Seguridad

La API requiere encabezado de autenticación por cliente:

```http
X-API-Key: <tu_api_key>
Accept: application/json
```

- Si la API key es inválida o falta: `401 Unauthorized`.
- Si el cliente no tiene scope `specs:read`: `403 Forbidden`.
- Si supera el límite configurado por cliente: `429 Too Many Requests`.

### 1) Listar marcas

`GET /brands`

Ejemplo:

```http
GET https://localhost/api/v1/specs/brands
X-API-Key: <tu_api_key>
Accept: application/json
```

Respuesta (resumen):

```json
{
  "data": [
    {
      "id": 1,
      "name": "Alcatel",
      "image_url": "https://tienda.antel.com.uy/razuna/assets/..."
    }
  ]
}
```

### 2) Listar equipos por marca

`GET /brands/{brandId}/devices`

Ejemplo:

```http
GET https://localhost/api/v1/specs/brands/1/devices
X-API-Key: <tu_api_key>
Accept: application/json
```

Respuesta (resumen):

```json
{
  "data": [
    {
      "id": 85,
      "brand": "Alcatel",
      "commercial_name": "1",
      "technical_name": "5033M",
      "device_type": "Teléfono / Smartphone",
      "image_url": "https://tienda.antel.com.uy/images/prestaciones/1_5033m.jpg"
    }
  ],
  "brand": {
    "id": 1,
    "name": "Alcatel"
  }
}
```

### 3) Listar equipos

`GET /devices`

Ejemplo:

```http
GET https://localhost/api/v1/specs/devices
X-API-Key: <tu_api_key>
Accept: application/json
```

Respuesta:

- misma estructura de item que `/brands/{brandId}/devices`
- incluye equipos activos/publicados

### 4) Obtener ficha de equipo

`GET /devices/{deviceId}`

Ejemplo:

```http
GET https://localhost/api/v1/specs/devices/284
X-API-Key: <tu_api_key>
Accept: application/json
```

Respuesta (resumen):

```json
{
  "id": 287,
  "status": 1,
  "brand": "Alcatel",
  "commercial_name": "Alcatel Pro",
  "technical_name": "Copia 89",
  "device_type": "Teléfono / Smartphone",
  "description": "...",
  "size": "...",
  "weight": 0,
  "simlock": false,
  "acm_code": "123456",
  "main_image_url": "https://tienda.antel.com.uy/razuna/assets/...",
  "images": [
    {
      "type_id": 1,
      "type": "Front",
      "url": "https://tienda.antel.com.uy/razuna/assets/..."
    }
  ],
  "variants": [
    {
      "rom": "128 GB",
      "ram": "6 GB",
      "acm_code": "123456"
    }
  ],
  "memories": [
    {
      "type": "RAM",
      "capacity": 6,
      "unit": "GB"
    }
  ]
}
```

## Códigos de respuesta

- `200 OK`: respuesta válida.
- `404 Not Found`: marca/equipo no existe o no está publicado.
- `401 Unauthorized`: API key ausente o inválida.
- `403 Forbidden`: scope no autorizado.
- `429 Too Many Requests`: límite por cliente excedido.
