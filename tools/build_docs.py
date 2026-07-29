#!/usr/bin/env python3
"""Genera el sitio estático de documentación desde los Markdown canónicos."""

from __future__ import annotations

import csv
import html
import json
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SITE_NAME = "Rocket.Chat + IA"


@dataclass(frozen=True)
class Document:
    group: str
    title: str
    source: str
    output: str
    description: str
    step: str = ""


DOCUMENTS = [
    Document(
        "Inicio",
        "Visión general de la integración",
        "docs/rocketchat-ai-integration.md",
        "docs/rocketchat-ai-integration.html",
        "Referencia completa del flujo, endpoints, estados y variables del módulo.",
    ),
    Document(
        "Onboarding",
        "Bienvenida y mapa de lectura",
        "docs/rocketchat-onboarding/README.md",
        "docs/onboard/README.html",
        "Qué cubre el módulo, decisiones actuales y orden recomendado.",
        "00",
    ),
    Document(
        "Onboarding",
        "Arquitectura y flujo",
        "docs/rocketchat-onboarding/01-arquitectura-y-flujo.md",
        "docs/onboard/01-arquitectura-y-flujo.html",
        "Cómo viaja un mensaje entre la intranet, Rocket.Chat, Laravel y la IA.",
        "01",
    ),
    Document(
        "Onboarding",
        "Archivos clave",
        "docs/rocketchat-onboarding/02-archivos-clave.md",
        "docs/onboard/02-archivos-clave.html",
        "Mapa del código y orden sugerido para recorrerlo.",
        "02",
    ),
    Document(
        "Onboarding",
        "Configuración y autenticación",
        "docs/rocketchat-onboarding/03-configuracion-y-autenticacion.md",
        "docs/onboard/03-configuracion-y-autenticacion.html",
        "Variables, credenciales, webhook, polling y departamentos.",
        "03",
    ),
    Document(
        "Onboarding",
        "Base de datos",
        "docs/rocketchat-onboarding/04-base-de-datos.md",
        "docs/onboard/04-base-de-datos.html",
        "Tablas, relaciones, datos persistidos y consultas útiles.",
        "04",
    ),
    Document(
        "Onboarding",
        "Operación y diagnóstico",
        "docs/rocketchat-onboarding/05-operacion-pruebas-y-diagnostico.md",
        "docs/onboard/05-operacion-pruebas-y-diagnostico.html",
        "Pruebas, logs, fallos frecuentes y checklist end to end.",
        "05",
    ),
    Document(
        "Referencias",
        "Roles y permisos",
        "docs/roles-y-permisos.md",
        "docs/roles-y-permisos.html",
        "Autorización local, mapeo CAS y API keys.",
    ),
    Document(
        "Referencias",
        "API v1",
        "docs/specs-api-v1.md",
        "docs/specs-api-v1.html",
        "Contrato de endpoints, seguridad y códigos de respuesta.",
    ),
    Document(
        "Referencias",
        "Tipos de componentes",
        "docs/specs-componentes-tipos.csv",
        "docs/specs-componentes-tipos.html",
        "Catálogo consultable de componentes y tipos soportados.",
    ),
    Document(
        "Referencias",
        "Sistema de diseño",
        "docs/ui.md",
        "docs/ui.html",
        "Convenciones de Blade, Bootstrap, tablas y formularios.",
    ),
]


def slugify(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value)
    ascii_value = normalized.encode("ascii", "ignore").decode("ascii").lower()
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_value).strip("-")
    return slug or "seccion"


def inline_markdown(value: str) -> str:
    code_parts: list[str] = []

    def keep_code(match: re.Match[str]) -> str:
        code_parts.append(f"<code>{html.escape(match.group(1))}</code>")
        return f"\x00CODE{len(code_parts) - 1}\x00"

    value = re.sub(r"`([^`]+)`", keep_code, value)
    value = html.escape(value, quote=False)
    value = re.sub(
        r"!\[([^\]]*)\]\(([^)]+)\)",
        lambda m: f'<img src="{html.escape(m.group(2), quote=True)}" alt="{m.group(1)}">',
        value,
    )
    value = re.sub(
        r"\[([^\]]+)\]\(([^)]+)\)",
        lambda m: f'<a href="{html.escape(m.group(2), quote=True)}">{m.group(1)}</a>',
        value,
    )
    value = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", value)
    value = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<em>\1</em>", value)
    value = re.sub(r"~~([^~]+)~~", r"<del>\1</del>", value)
    for index, code in enumerate(code_parts):
        value = value.replace(f"\x00CODE{index}\x00", code)
    return value


def plain_markdown(value: str) -> str:
    value = re.sub(r"```.*?```", " ", value, flags=re.S)
    value = re.sub(r"`([^`]+)`", r"\1", value)
    value = re.sub(r"!\[[^\]]*\]\([^)]+\)", " ", value)
    value = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", value)
    value = re.sub(r"^[#>*+\-\d.\s]+", "", value, flags=re.M)
    value = re.sub(r"[*_~|]", " ", value)
    return re.sub(r"\s+", " ", value).strip()


def markdown_to_html(source: str) -> tuple[str, list[tuple[int, str, str]]]:
    lines = source.replace("\r\n", "\n").split("\n")
    output: list[str] = []
    headings: list[tuple[int, str, str]] = []
    used_ids: dict[str, int] = {}
    paragraph: list[str] = []
    list_type: str | None = None
    in_code = False
    code_language = ""
    code_lines: list[str] = []
    skipped_first_h1 = False
    i = 0

    def flush_paragraph() -> None:
        if paragraph:
            output.append(f"<p>{inline_markdown(' '.join(part.strip() for part in paragraph))}</p>")
            paragraph.clear()

    def close_list() -> None:
        nonlocal list_type
        if list_type:
            output.append(f"</{list_type}>")
            list_type = None

    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        if in_code:
            if stripped.startswith("```"):
                language = f' class="language-{html.escape(code_language)}"' if code_language else ""
                output.append(f"<pre><code{language}>{html.escape(chr(10).join(code_lines))}</code></pre>")
                in_code = False
                code_lines = []
                code_language = ""
            else:
                code_lines.append(line)
            i += 1
            continue

        if stripped.startswith("```"):
            flush_paragraph()
            close_list()
            in_code = True
            code_language = stripped[3:].strip()
            i += 1
            continue

        heading_match = re.match(r"^(#{1,4})\s+(.+?)\s*$", line)
        if heading_match:
            flush_paragraph()
            close_list()
            level = len(heading_match.group(1))
            label = re.sub(r"\s+#+$", "", heading_match.group(2)).strip()
            if level == 1 and not skipped_first_h1:
                skipped_first_h1 = True
                i += 1
                continue
            base_id = slugify(plain_markdown(label))
            count = used_ids.get(base_id, 0)
            used_ids[base_id] = count + 1
            heading_id = base_id if count == 0 else f"{base_id}-{count + 1}"
            headings.append((level, plain_markdown(label), heading_id))
            output.append(
                f'<h{level} id="{heading_id}">{inline_markdown(label)}'
                f'<a class="heading-anchor" href="#{heading_id}" '
                f'aria-label="Enlace a {html.escape(plain_markdown(label), quote=True)}">#</a></h{level}>'
            )
            i += 1
            continue

        if (
            "|" in line
            and i + 1 < len(lines)
            and re.match(r"^\s*\|?\s*:?-{3,}", lines[i + 1])
        ):
            flush_paragraph()
            close_list()
            headers = [cell.strip() for cell in line.strip().strip("|").split("|")]
            i += 2
            rows: list[list[str]] = []
            while i < len(lines) and "|" in lines[i] and lines[i].strip():
                rows.append([cell.strip() for cell in lines[i].strip().strip("|").split("|")])
                i += 1
            output.append("<div class=\"table-wrap\"><table><thead><tr>")
            output.extend(f"<th>{inline_markdown(cell)}</th>" for cell in headers)
            output.append("</tr></thead><tbody>")
            for row in rows:
                output.append("<tr>")
                output.extend(
                    f"<td>{inline_markdown(row[index] if index < len(row) else '')}</td>"
                    for index in range(len(headers))
                )
                output.append("</tr>")
            output.append("</tbody></table></div>")
            continue

        quote_match = re.match(r"^\s*>\s?(.*)", line)
        if quote_match:
            flush_paragraph()
            close_list()
            quote_lines = []
            while i < len(lines):
                match = re.match(r"^\s*>\s?(.*)", lines[i])
                if not match:
                    break
                quote_lines.append(match.group(1))
                i += 1
            output.append(f"<blockquote>{inline_markdown(' '.join(quote_lines))}</blockquote>")
            continue

        list_match = re.match(r"^\s*([-+*]|\d+\.)\s+(.+)", line)
        if list_match:
            flush_paragraph()
            wanted_type = "ol" if list_match.group(1)[0].isdigit() else "ul"
            if list_type != wanted_type:
                close_list()
                output.append(f"<{wanted_type}>")
                list_type = wanted_type
            output.append(f"<li>{inline_markdown(list_match.group(2))}</li>")
            i += 1
            continue

        if re.match(r"^\s*([-*_])(?:\s*\1){2,}\s*$", line):
            flush_paragraph()
            close_list()
            output.append("<hr>")
            i += 1
            continue

        if not stripped:
            flush_paragraph()
            close_list()
        else:
            if list_type and re.match(r"^\s{2,}\S", line):
                output.append(f"<li class=\"list-detail\">{inline_markdown(stripped)}</li>")
            else:
                close_list()
                paragraph.append(stripped)
        i += 1

    if in_code:
        language = f' class="language-{html.escape(code_language)}"' if code_language else ""
        output.append(f"<pre><code{language}>{html.escape(chr(10).join(code_lines))}</code></pre>")
    flush_paragraph()
    close_list()
    return "\n".join(output), headings


def depth_root(output_path: str) -> str:
    return "../" * (len(Path(output_path).parts) - 1)


def nav_html(current: str, root: str) -> str:
    groups: list[str] = []
    for group in ("Inicio", "Onboarding", "Referencias"):
        items = []
        for doc in (item for item in DOCUMENTS if item.group == group):
            active = ' active" aria-current="page' if doc.output == current else ""
            step = f'<span class="nav-step">{doc.step}</span>' if doc.step else ""
            items.append(
                f'<li><a class="nav-link{active}" href="{root}{doc.output}">'
                f"{step}<span>{html.escape(doc.title)}</span></a></li>"
            )
        groups.append(
            f'<section class="nav-section"><h3>{group}</h3><ul>{"".join(items)}</ul></section>'
        )
    return "\n".join(groups)


def shell(
    *,
    current: str,
    title: str,
    subtitle: str,
    eyebrow: str,
    content: str,
    toc: str,
    root: str,
    body_class: str = "",
) -> str:
    page_title = SITE_NAME if title == SITE_NAME else f"{title} · {SITE_NAME}"
    return f"""<!doctype html>
<html lang="es">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="description" content="{html.escape(subtitle, quote=True)}">
  <title>{html.escape(page_title)}</title>
  <link rel="stylesheet" href="{root}assets/site.css">
  <script>window.SITE_ROOT = "{root}";</script>
  <script defer src="{root}assets/search-index.js"></script>
  <script defer src="{root}assets/app.js"></script>
</head>
<body class="{body_class}">
  <a class="skip-link" href="#contenido">Saltar al contenido</a>
  <div class="app-shell">
    <aside class="sidebar" id="sidebar">
      <div class="brand">
        <a href="{root}index.html" class="brand-mark" aria-label="Ir al inicio">RC</a>
        <div>
          <a href="{root}index.html" class="brand-title">{SITE_NAME}</a>
          <p>Guía técnica de incorporación</p>
        </div>
      </div>
      <div class="search-box">
        <label for="docSearch">Buscar <kbd>/</kbd></label>
        <input id="docSearch" type="search" placeholder="Webhook, handoff, SQL…" autocomplete="off">
        <div id="searchResults" class="search-results" aria-live="polite"></div>
      </div>
      <nav class="doc-nav" aria-label="Documentación">
        {nav_html(current, root)}
      </nav>
      <p class="sidebar-note">Sin credenciales ni datos sensibles. Consulta los entornos autorizados para valores reales.</p>
    </aside>
    <div class="main-area">
      <header class="topbar">
        <button class="icon-button menu-toggle" type="button" aria-controls="sidebar" aria-expanded="false" aria-label="Abrir navegación">☰</button>
        <div class="crumbs"><a href="{root}index.html">Documentación</a><span>/</span><span>{html.escape(title)}</span></div>
        <div class="top-actions">
          <button class="theme-toggle" type="button" aria-label="Cambiar tema"><span aria-hidden="true">◐</span> Tema</button>
        </div>
      </header>
      <main id="contenido" class="content-layout">
        <article class="article-card">
          <header class="page-header">
            <p class="eyebrow">{html.escape(eyebrow)}</p>
            <h1>{html.escape(title)}</h1>
            <p class="page-subtitle">{html.escape(subtitle)}</p>
          </header>
          {content}
        </article>
        <aside class="toc-panel" aria-label="Índice de secciones">
          <div class="toc-sticky">
            <h2>En esta página</h2>
            {toc}
          </div>
        </aside>
      </main>
      <footer class="site-footer">Documentación interna del módulo Rocket.Chat + IA</footer>
    </div>
  </div>
</body>
</html>
"""


def render_toc(headings: list[tuple[int, str, str]]) -> str:
    visible = [item for item in headings if item[0] in (2, 3)]
    if not visible:
        return '<p class="muted small">Esta página no tiene subsecciones.</p>'
    return '<ol class="toc-list">' + "".join(
        f'<li class="toc-level-{level}"><a href="#{heading_id}">{html.escape(label)}</a></li>'
        for level, label, heading_id in visible
    ) + "</ol>"


def pager(current_index: int) -> str:
    onboarding = [index for index, doc in enumerate(DOCUMENTS) if doc.group == "Onboarding"]
    if current_index not in onboarding:
        return ""
    position = onboarding.index(current_index)
    links = []
    if position > 0:
        previous = DOCUMENTS[onboarding[position - 1]]
        links.append(
            f'<a class="pager-link" href="{Path(previous.output).name}">'
            f"<span>Anterior</span><strong>{html.escape(previous.title)}</strong></a>"
        )
    else:
        links.append("<span></span>")
    if position < len(onboarding) - 1:
        following = DOCUMENTS[onboarding[position + 1]]
        links.append(
            f'<a class="pager-link next" href="{Path(following.output).name}">'
            f"<span>Siguiente</span><strong>{html.escape(following.title)}</strong></a>"
        )
    return f'<nav class="pager" aria-label="Lectura anterior y siguiente">{"".join(links)}</nav>'


def render_csv(doc: Document) -> tuple[str, list[tuple[int, str, str]], str]:
    source_path = ROOT / doc.source
    with source_path.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.reader(handle))
    if not rows:
        return "<p>El catálogo está vacío.</p>", [], ""
    headers, data = rows[0], rows[1:]
    table = ['<div class="table-tools"><label for="tableFilter">Filtrar catálogo</label><input id="tableFilter" type="search" placeholder="Escribe un tipo o componente…"></div>']
    table.append('<div class="table-wrap"><table id="componentTable"><thead><tr>')
    table.extend(f"<th>{html.escape(cell)}</th>" for cell in headers)
    table.append("</tr></thead><tbody>")
    for row in data:
        table.append("<tr>")
        table.extend(f"<td>{html.escape(row[i] if i < len(row) else '')}</td>" for i in range(len(headers)))
        table.append("</tr>")
    table.append("</tbody></table></div>")
    table.append(
        """<script>
document.addEventListener('DOMContentLoaded', function () {
  const input = document.getElementById('tableFilter');
  const rows = Array.from(document.querySelectorAll('#componentTable tbody tr'));
  input.addEventListener('input', function () {
    const query = input.value.toLocaleLowerCase('es');
    rows.forEach(function (row) {
      row.hidden = !row.textContent.toLocaleLowerCase('es').includes(query);
    });
  });
});
</script>"""
    )
    return "\n".join(table), [], " ".join(" ".join(row) for row in rows)


def render_document(doc: Document, index: int) -> dict[str, str]:
    source_path = ROOT / doc.source
    if source_path.suffix.lower() == ".csv":
        body, headings, searchable = render_csv(doc)
    else:
        source = source_path.read_text(encoding="utf-8")
        body, headings = markdown_to_html(source)
        searchable = plain_markdown(source)
    root = depth_root(doc.output)
    source_link = f"{root}{doc.source}"
    article = (
        f'<div class="article-body">{body}</div>'
        f'<p class="source-note">Fuente: <a href="{source_link}"><code>{html.escape(doc.source)}</code></a></p>'
        f"{pager(index)}"
    )
    page = shell(
        current=doc.output,
        title=doc.title,
        subtitle=doc.description,
        eyebrow=doc.group,
        content=article,
        toc=render_toc(headings),
        root=root,
    )
    output_path = ROOT / doc.output
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(page, encoding="utf-8", newline="\n")
    return {
        "title": doc.title,
        "url": doc.output,
        "path": doc.source,
        "summary": doc.description,
        "text": searchable,
    }


def render_home() -> None:
    root = ""
    journey_docs = [doc for doc in DOCUMENTS if doc.group == "Onboarding" and doc.step != "00"]
    journey = "".join(
        f'<a class="journey-card" href="{doc.output}"><span>{doc.step}</span>'
        f'<div><strong>{html.escape(doc.title)}</strong><p>{html.escape(doc.description)}</p></div></a>'
        for doc in journey_docs
    )
    references = "".join(
        f'<a class="reference-card" href="{doc.output}"><strong>{html.escape(doc.title)}</strong>'
        f'<span>{html.escape(doc.description)}</span><b aria-hidden="true">→</b></a>'
        for doc in DOCUMENTS if doc.group == "Referencias"
    )
    content = f"""
<section class="hero-panel">
  <div>
    <p class="eyebrow">Empieza por aquí</p>
    <h2>Entiende el flujo completo antes de tocar código.</h2>
    <p>Esta guía aísla el módulo de chat del proyecto mayor. Recorre el widget embebido, Rocket.Chat, Laravel, la API de IA, la persistencia y la derivación a atención humana.</p>
    <div class="hero-meta"><span>6 capítulos</span><span>Lectura: 30–45 min</span><span>Actualizable desde Markdown</span></div>
  </div>
  <div class="hero-actions">
    <a class="primary-button" href="docs/onboard/README.html">Comenzar onboarding</a>
    <a class="secondary-button" href="docs/rocketchat-ai-integration.html">Referencia completa</a>
  </div>
</section>
<section class="scope-panel" aria-labelledby="alcance">
  <div><p class="eyebrow">Alcance</p><h2 id="alcance">Un mapa del módulo, no de toda la plataforma.</h2></div>
  <p>La guía se concentra en la integración de chat. La autenticación global, la infraestructura, el despliegue general y la lógica ajena a Rocket.Chat quedan fuera salvo cuando afectan directamente este flujo.</p>
</section>
<section class="journey-section" aria-labelledby="ruta">
  <div class="section-heading"><div><p class="eyebrow">Ruta recomendada</p><h2 id="ruta">De la arquitectura al diagnóstico</h2></div><p>Sigue este orden si recién te sumas al proyecto.</p></div>
  <div class="journey-grid">{journey}</div>
</section>
<section class="references-section" aria-labelledby="referencias">
  <div class="section-heading"><div><p class="eyebrow">Consulta puntual</p><h2 id="referencias">Referencias del proyecto</h2></div><p>Contratos y convenciones para volver cuando los necesites.</p></div>
  <div class="reference-grid">{references}</div>
</section>
<section class="local-help">
  <h2>¿Buscas algo concreto?</h2>
  <p>Usa el buscador de la barra lateral o presiona <kbd>/</kbd>. Prueba términos como <strong>webhook</strong>, <strong>handoff</strong>, <strong>CAS</strong>, <strong>SQL</strong> o <strong>Horizon</strong>.</p>
</section>
"""
    page = shell(
        current="",
        title=SITE_NAME,
        subtitle="El punto de entrada para entender, operar y extender la integración sin recorrer primero toda la intranet.",
        eyebrow="Guía técnica del módulo",
        content=content,
        toc='<ol class="toc-list"><li><a href="#alcance">Alcance</a></li><li><a href="#ruta">Ruta recomendada</a></li><li><a href="#referencias">Referencias</a></li></ol>',
        root=root,
        body_class="home-page",
    )
    (ROOT / "index.html").write_text(page, encoding="utf-8", newline="\n")


def main() -> None:
    search_index = [render_document(doc, index) for index, doc in enumerate(DOCUMENTS)]
    render_home()
    search_js = "window.SEARCH_INDEX = " + json.dumps(
        search_index, ensure_ascii=False, indent=2
    ) + ";\n"
    (ROOT / "assets/search-index.js").write_text(search_js, encoding="utf-8", newline="\n")
    print(f"Sitio generado: {len(DOCUMENTS)} documentos + portada")


if __name__ == "__main__":
    main()
