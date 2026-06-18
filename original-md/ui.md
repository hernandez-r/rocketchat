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