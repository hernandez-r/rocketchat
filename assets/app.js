
(function () {
  const root = window.SITE_ROOT || '';
  const index = window.SEARCH_INDEX || [];
  const html = document.documentElement;
  const storedTheme = localStorage.getItem('doc-theme');
  if (storedTheme) {
    html.dataset.theme = storedTheme;
  } else if (window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches) {
    html.dataset.theme = 'dark';
  }

  function normalize(value) {
    return (value || '')
      .toString()
      .normalize('NFD')
      .replace(/[\u0300-\u036f]/g, '')
      .toLowerCase();
  }

  function escapeHtml(value) {
    return (value || '').replace(/[&<>"]/g, function (char) {
      return ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[char];
    });
  }

  function markTerms(value, terms) {
    let safe = escapeHtml(value);
    terms.forEach(function (term) {
      if (!term) return;
      const escaped = term.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
      safe = safe.replace(new RegExp('(' + escaped + ')', 'ig'), '<mark>$1</mark>');
    });
    return safe;
  }

  function snippet(text, terms) {
    const normalized = normalize(text);
    let pos = -1;
    for (const term of terms) {
      pos = normalized.indexOf(normalize(term));
      if (pos >= 0) break;
    }
    if (pos < 0) pos = 0;
    const start = Math.max(0, pos - 70);
    const end = Math.min(text.length, pos + 170);
    return (start > 0 ? '…' : '') + text.slice(start, end) + (end < text.length ? '…' : '');
  }

  function runSearch(query) {
    const terms = normalize(query).split(/\s+/).filter(Boolean);
    if (!terms.length) return [];
    return index
      .map(function (doc) {
        const haystack = normalize([doc.title, doc.path, doc.summary, doc.text].join(' '));
        const matchesAll = terms.every(function (term) { return haystack.includes(term); });
        if (!matchesAll) return null;
        let score = 0;
        terms.forEach(function (term) {
          if (normalize(doc.title).includes(term)) score += 5;
          if (normalize(doc.path).includes(term)) score += 3;
          if (normalize(doc.summary).includes(term)) score += 2;
          if (normalize(doc.text).includes(term)) score += 1;
        });
        return Object.assign({}, doc, { score: score, terms: terms });
      })
      .filter(Boolean)
      .sort(function (a, b) { return b.score - a.score || a.title.localeCompare(b.title); })
      .slice(0, 8);
  }

  function renderResults(results, container, query) {
    if (!query.trim()) {
      container.classList.remove('open');
      container.innerHTML = '';
      return;
    }
    if (!results.length) {
      container.classList.add('open');
      container.innerHTML = '<div class="no-results">No encontré resultados para <strong>' + escapeHtml(query) + '</strong>.</div>';
      return;
    }
    container.classList.add('open');
    container.innerHTML = results.map(function (doc) {
      const text = snippet(doc.text || doc.summary || '', doc.terms);
      return '<a href="' + root + doc.url + '">' +
        '<strong>' + markTerms(doc.title, doc.terms) + '</strong>' +
        '<small>' + escapeHtml(doc.path) + '</small>' +
        '<p>' + markTerms(text, doc.terms) + '</p>' +
        '</a>';
    }).join('');
  }

  document.querySelectorAll('.theme-toggle').forEach(function (button) {
    function updateLabel() {
      const dark = html.dataset.theme === 'dark';
      button.setAttribute('aria-label', dark ? 'Usar tema claro' : 'Usar tema oscuro');
      button.title = dark ? 'Usar tema claro' : 'Usar tema oscuro';
    }
    updateLabel();
    button.addEventListener('click', function () {
      const next = html.dataset.theme === 'dark' ? 'light' : 'dark';
      html.dataset.theme = next;
      localStorage.setItem('doc-theme', next);
      updateLabel();
    });
  });

  const menuButton = document.querySelector('.menu-toggle');
  if (menuButton) {
    menuButton.addEventListener('click', function () {
      const open = document.body.classList.toggle('sidebar-open');
      menuButton.setAttribute('aria-expanded', open ? 'true' : 'false');
    });
    document.addEventListener('click', function (event) {
      if (!document.body.classList.contains('sidebar-open')) return;
      if (event.target.closest('.sidebar') || event.target.closest('.menu-toggle')) return;
      document.body.classList.remove('sidebar-open');
      menuButton.setAttribute('aria-expanded', 'false');
    });
    document.addEventListener('keydown', function (event) {
      if (event.key !== 'Escape' || !document.body.classList.contains('sidebar-open')) return;
      document.body.classList.remove('sidebar-open');
      menuButton.setAttribute('aria-expanded', 'false');
      menuButton.focus();
    });
  }

  const input = document.getElementById('docSearch');
  const results = document.getElementById('searchResults');
  if (input && results) {
    input.addEventListener('input', function () {
      renderResults(runSearch(input.value), results, input.value);
    });
    input.addEventListener('keydown', function (event) {
      if (event.key === 'Escape') {
        input.value = '';
        renderResults([], results, '');
        input.blur();
      }
    });
    document.addEventListener('keydown', function (event) {
      if (event.key === '/' && !/input|textarea|select/i.test(document.activeElement.tagName)) {
        event.preventDefault();
        input.focus();
      }
    });
    document.addEventListener('click', function (event) {
      if (!event.target.closest('.search-box')) results.classList.remove('open');
    });
  }
})();
