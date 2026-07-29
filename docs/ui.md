# Sistema de diseño (Specs admin)

Este proyecto usa **Laravel Blade + Bootstrap 5** como base visual. Para mantener la coherencia de nuevas vistas seguí estos lineamientos.

## Layout base
- Usa siempre `@extends('layouts.app')` y `@include('partials.navbar')` para heredar el header, mensajes y fuentes.
- El `<main>` del layout ya incluye breadcrumbs y los scripts globales (bootstrap, jQuery, DataTables helper `initDTOnce`).

## CSS común
- El archivo `public/css/app.css` contiene las utilidades comunes: `.table-compact`, `.btn-icon`, `.scrollable-box`, tarjetas con bordes suaves, etc. Preferí usar estas clases antes que estilos inline.
- Para textos con acentos usá entidades HTML (`&oacute;`, `&ntilde;`) si el archivo Blade no está guardado explícitamente en UTF-8.

## Tablas y DataTables
Usamos DataTables con un helper JS global (`initDTOnce`). Patrón recomendado:

```blade
<div class="card shadow-sm">
  <div class="card-body">
    <div class="table-responsive">
      <table id="myTable" class="table table-striped table-compact align-middle mb-0">
        <thead>
          <tr>
            <th>Columna</th>
            <th class="table-actions text-end">Acciones</th>
          </tr>
        </thead>
        <tbody>
          {{-- filas --}}
        </tbody>
      </table>
    </div>
  </div>
</div>

@push('scripts')
<script>
$(function(){
  initDTOnce('#myTable', {
    pageLength: 10,
    order: [[0,'asc']],
    language: { url: 'https://cdn.datatables.net/plug-ins/1.13.8/i18n/es-ES.json' }
  });
});
</script>
@endpush
```

## Tarjetas y formularios
- Organizá los formularios en `row g-3` y columnas `col-md-*` para mantener el espaciado.
- Para tarjetas usa `.card` + `.card-header` (color definido en app.css) + contenido en `.list-group` para valores simples.
- Para chips seleccionables (conectividades, sensores) reutilizá la estructura de `resources/views/admin/specs/devices/steps/connectivity.blade.php` y las clases `.scrollable-box` + badges.

## Scripts reutilizables
- Si necesitás comportamiento similar al de conectividades (chips, auto-check), revisá `window.setupConnectivityStep` en `resources/views/admin/specs/devices/edit.blade.php`.
- Para repetibles (pantallas/cámaras) usá `window.setupMultimediaStep` como referencia.

## Snippets frecuentes
- **Botón de acción compacto**: `<button class="btn btn-sm btn-primary btn-icon"><i class="bi bi-pencil"></i></button>`.
- **Chip badge**: `<span class="badge rounded-pill bg-primary-subtle text-primary-emphasis d-inline-flex align-items-center gap-2 px-3 py-2 fw-semibold">Texto</span>`.

## Checklist al crear una vista
1. Extender `layouts.app` y usar el navbar.
2. Envolver contenido en `.card shadow-sm` si es una tabla o formulario independiente.
3. Incluir tablas con `table table-striped table-compact align-middle` y registrar DataTables con `initDTOnce`.
4. Reutilizar utilidades de `app.css` (no inventar nuevos estilos salvo necesidad justificada).
5. Para scripts específicos, declararlos en `@push('scripts')` al final de la vista.

Con estos pasos cualquier nueva pantalla mantiene el mismo look&feel y comportamiento del resto del sistema.
