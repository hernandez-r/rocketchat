# Documentación Rocket.Chat + IA

Micrositio estático de onboarding técnico para el módulo que integra la intranet,
Rocket.Chat y un agente de IA externo. Está pensado como punto de entrada para
personas que se suman al proyecto.

## Ver el sitio

Puedes abrir `index.html` directamente o iniciar un servidor local:

```sh
python -m http.server 8000
```

Luego visita `http://localhost:8000`.

## Actualizar la web

Los documentos fuente viven en:

- `docs/*.md`
- `docs/rocketchat-onboarding/*.md`
- `docs/specs-componentes-tipos.csv`

Después de editar una fuente, regenera todas las páginas y el índice de búsqueda:

```sh
python tools/build_docs.py
```

No edites manualmente los HTML generados: el siguiente build los reemplazará.

## Publicar en GitHub Pages

El workflow `.github/workflows/pages.yml` regenera y publica el sitio al hacer
push a `master`. En GitHub, configura **Settings → Pages → Build and deployment →
Source** con la opción **GitHub Actions**. También puedes ejecutar el workflow
manualmente desde la pestaña **Actions**.

Los archivos `*.http` se excluyen expresamente del sitio publicado porque pueden
contener credenciales de prueba. No guardes secretos en Markdown, CSV o HTML.

La URL esperada para este repositorio es:

`https://hernandez-r.github.io/rocketchat/`
