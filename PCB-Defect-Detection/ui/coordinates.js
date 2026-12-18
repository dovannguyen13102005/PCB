export default function coordinates({parentElement: root, data}) {
  const $ = selector => root.querySelector(selector);
  const el = (tag, text = '') => {
    const node = document.createElement(tag);
    node.textContent = text;
    return node;
  };
  const panel = $('.coordinates');
  const dialog = $('dialog');
  const syncTheme = () => {
    const light = document.documentElement.dataset.pcbTheme === 'light';
    panel.classList.toggle('light', light);
    dialog.classList.toggle('light', light);
  };
  syncTheme();
  const observer = new MutationObserver(syncTheme);
  observer.observe(document.documentElement, {attributes: true, attributeFilter: ['data-pcb-theme']});

  const columns = [
    ['id', '#'], ['class', 'Loại'], ['confidence', 'Độ tin cậy'],
    ['x1', 'x1'], ['y1', 'y1'], ['x2', 'x2'], ['y2', 'y2'], ['size', 'W × H'],
  ];
  const rows = data.rows.map((row, index) => ({
    ...row, id: index + 1,
    width: Math.round(row.x2 - row.x1), height: Math.round(row.y2 - row.y1),
  }));
  const selected = new Set(data.classes.map(c => c.code));
  let sortKey = 'id', direction = 1, page = 0, visible = [];
  const pageSize = 50;

  function renderPage() {
    const start = page * pageSize;
    const fragment = document.createDocumentFragment();
    for (const row of visible.slice(start, start + pageSize)) {
      const tr = el('tr');
      tr.append(el('td', row.id), el('td', row.class));
      const score = el('td');
      const bar = el('span');
      bar.className = 'confidence';
      bar.style.setProperty('--fill', row.confidence * 100 + '%');
      score.append(bar, row.confidence.toFixed(4));
      tr.append(score);
      for (const n of [row.x1, row.y1, row.x2, row.y2]) tr.append(el('td', n.toFixed(1)));
      tr.append(el('td', row.width + ' × ' + row.height));
      fragment.append(tr);
    }
    $('tbody').replaceChildren(fragment);
    $('.viewport').scrollTop = 0;
    const last = Math.min(start + pageSize, visible.length);
    $('.pagination').hidden = visible.length <= pageSize;
    $('#prev').disabled = page === 0;
    $('#next').disabled = last === visible.length;
    $('[role=status]').textContent = visible.length > pageSize
      ? (start + 1) + '–' + last + ' / ' + visible.length + ' vị trí'
      : visible.length + ' / ' + rows.length + ' vị trí';
  }

  function update() {
    page = 0;
    visible = rows.filter(row => selected.has(row.class));
    visible.sort((a, b) => {
      if (sortKey === 'class') return direction * a.class.localeCompare(b.class);
      if (sortKey === 'size') return direction * (a.width - b.width || a.height - b.height);
      return direction * (a[sortKey] - b[sortKey]);
    });
    for (const th of root.querySelectorAll('th')) {
      if (th.dataset.key === sortKey) th.setAttribute('aria-sort', direction === 1 ? 'ascending' : 'descending');
      else th.removeAttribute('aria-sort');
    }
    for (const button of root.querySelectorAll('.filters button')) {
      button.setAttribute('aria-pressed', selected.has(button.textContent));
    }
    renderPage();
  }

  $('.filters').replaceChildren();
  for (const {code, title, color} of data.classes) {
    const button = el('button', code);
    button.title = title;
    button.style.setProperty('--swatch', color);
    button.onclick = () => {
      if (selected.has(code)) selected.delete(code);
      else selected.add(code);
      if (!selected.size) for (const item of data.classes) selected.add(item.code);
      update();
    };
    $('.filters').append(button);
  }
  $('thead tr').replaceChildren();
  for (const [key, label] of columns) {
    const th = el('th');
    th.scope = 'col';
    th.dataset.key = key;
    const button = el('button', label);
    button.title = 'Sắp xếp theo ' + (key === 'size' ? 'chiều rộng và chiều cao (px)' : label);
    button.onclick = () => {
      direction = sortKey === key ? -direction : 1;
      sortKey = key;
      update();
    };
    th.append(button);
    $('thead tr').append(th);
  }
  $('#prev').onclick = () => {page--; renderPage();};
  $('#next').onclick = () => {page++; renderPage();};

  // Match the six-column schema of the full report, including rows off the current page.
  $('#csv').onclick = () => {
    const keys = ['class', 'confidence', 'x1', 'y1', 'x2', 'y2'];
    const escapeCell = value => {
      const text = String(value).replace(/"/g, '""');
      return '"' + (/^\s*[=+@-]/.test(text) ? "'" : '') + text + '"';
    };
    const lines = [keys.join(',')];
    for (const row of visible) lines.push(keys.map(k => escapeCell(row[k])).join(','));
    const file = new Blob(['\uFEFF', lines.join('\r\n')], {type: 'text/csv;charset=utf-8'});
    const link = el('a');
    link.href = URL.createObjectURL(file);
    link.download = 'pcb_filtered.csv';
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 1000);
  };

  const expand = $('#expand');
  const host = root.host || root;
  function setExpanded(value) {
    expand.title = value ? 'Thu nhỏ bảng' : 'Mở rộng bảng';
    expand.setAttribute('aria-label', expand.title);
    expand.focus({preventScroll:true});
  }
  expand.onclick = () => {
    if (dialog.open) return dialog.close();
    // Preserve the surrounding report's scroll position when moving into the top layer.
    host.style.minHeight = panel.offsetHeight + 'px';
    dialog.append(panel);
    dialog.showModal();
    setExpanded(true);
  };
  dialog.onclose = () => {
    host.style.removeProperty('min-height');
    dialog.before(panel);
    setExpanded(false);
  };
  dialog.onclick = e => {if (e.target === dialog) dialog.close();};
  update();
  return () => observer.disconnect();
}
