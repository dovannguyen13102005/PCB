/* PCB_runs 6-Model Benchmark Dashboard — Interactive Client Logic */
'use strict';

const SVG_NS = 'http://www.w3.org/2000/svg';

const MODEL_COLOR_VARS = {
  yolo11m: 'var(--m-yolo11m)',
  yolo11s: 'var(--m-yolo11s)',
  resnet50: 'var(--m-resnet50)',
  yolo11: 'var(--m-yolo11)',
  yolov8: 'var(--m-yolov8)',
  mobilenet: 'var(--m-mobilenet)',
};

const MODEL_ROLES = {
  yolo11m: 'YOLO11 Medium · 20.1M',
  yolo11s: 'Tối ưu Pareto · 9.4M',
  resnet50: 'Two-Stage chuẩn xác',
  yolo11: 'Siêu nhẹ Edge · 5.25MB',
  yolov8: 'Baseline Nano gọn nhẹ',
  mobilenet: 'Two-Stage nhẹ',
};

const RUN_LABELS = {
  all: 'Tổng hợp 6 mô hình (run_01 + run_02)',
  run_01: 'run_01 — 4 mô hình cơ sở',
  run_02: 'run_02 — 3 phiên bản YOLO11 (n / s / m)',
};

const WEIGHT_PRESETS = {
  balanced: { map: 40, mar: 20, speed: 20, size: 20 },
  accuracy: { map: 65, mar: 25, speed: 5, size: 5 },
  edge: { map: 25, mar: 15, speed: 25, size: 35 },
};

const state = {
  data: null,
  staticAllCache: null,
  split: 'test',          // 'test' | 'val'
  paretoX: 'time',        // 'time' | 'size'
  classMetric: 'mAP50_95',// 'mAP50_95' | 'mAR100'
  classSort: 'default',   // 'default' | 'difficulty'
  curveKey: 'valMap50_95',// 'valMap50_95' | 'valMap50' | 'lossNorm' | 'time'
  hiddenRadar: new Set(),
  hiddenTraining: new Set(),
  weights: { ...WEIGHT_PRESETS.balanced },
};

const collator = new Intl.Collator('vi', { numeric: true, sensitivity: 'base' });
const supportsCssHas = typeof CSS !== 'undefined' && typeof CSS.supports === 'function' && CSS.supports('selector(:has(*))');

/* ==================== Utilities ==================== */
const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];

function fmtPct(v, digits = 2) {
  if (v === null || v === undefined || Number.isNaN(v)) return '—';
  return `${(v * 100).toFixed(digits)}%`;
}

function fmtHours(sec) {
  if (sec === null || sec === undefined || Number.isNaN(sec)) return '—';
  const h = Math.floor(sec / 3600);
  const m = Math.round((sec % 3600) / 60);
  return `${h}h ${String(m).padStart(2, '0')}m`;
}

function fmtSize(mb) {
  if (mb === null || mb === undefined || Number.isNaN(mb)) return '—';
  return `${mb.toFixed(2)} MB`;
}

function escapeHtml(str) {
  return String(str ?? '')
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#39;');
}

function modelColor(id, fallbackColor = null) {
  return MODEL_COLOR_VARS[id] || fallbackColor || 'var(--accent)';
}

function shortCheckpointNote(note) {
  if (!note) return '';
  const m = String(note).match(/Epoch\s*(\d+\s*\/\s*\d+)(?:\s*EMA)?/i);
  if (m) return `Ep ${m[1].replace(/\s+/g, '')} EMA`;
  return String(note).length > 18 ? `${String(note).slice(0, 16)}…` : String(note);
}

function modelBadgesInlineHtml(model, { showSourceRun = false } = {}) {
  const parts = [];
  if (showSourceRun && model.sourceRun) {
    parts.push(
      `<span class="source-run-tag" title="Đợt huấn luyện nguồn: ${escapeHtml(model.sourceRun)}">${escapeHtml(model.sourceRun)}</span>`
    );
  }
  if (model.checkpointNote) {
    parts.push(
      `<span class="ckpt-note-badge" title="${escapeHtml(model.checkpointNote)}">${escapeHtml(shortCheckpointNote(model.checkpointNote))}</span>`
    );
  }
  return parts.length ? `<span class="model-tags-inline">${parts.join('')}</span>` : '';
}

function hasMultipleSourceRuns(models = state.data?.models) {
  if (!Array.isArray(models)) return false;
  const runs = new Set(models.map((m) => m.sourceRun).filter(Boolean));
  return runs.size > 1 || state.data?.runName === 'all';
}

function applyCountFallbackClass(container, count) {
  if (!container || supportsCssHas) return;
  container.classList.remove('has-count-1', 'has-count-2', 'has-count-3', 'has-count-4');
  if (count >= 1 && count <= 4) {
    container.classList.add(`has-count-${count}`);
  }
}

function formatRunOptionLabel(runId) {
  if (RUN_LABELS[runId]) return RUN_LABELS[runId];
  return runId;
}

function svgEl(tag, attrs = {}, text = null) {
  const el = document.createElementNS(SVG_NS, tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v !== null && v !== undefined) el.setAttribute(k, String(v));
  }
  if (text !== null) el.textContent = text;
  return el;
}

/* ==================== Floating Tooltip ==================== */
const tooltipEl = $('#chart-tooltip');

function showTooltip(evt, htmlContent) {
  tooltipEl.innerHTML = htmlContent;
  tooltipEl.hidden = false;
  moveTooltip(evt);
}

function moveTooltip(evt) {
  if (tooltipEl.hidden) return;
  const pad = 14;
  const vw = window.innerWidth;
  const vh = window.innerHeight;
  const rect = tooltipEl.getBoundingClientRect();
  let left = evt.clientX + pad;
  let top = evt.clientY + pad;
  if (left + rect.width > vw - 12) left = evt.clientX - rect.width - pad;
  if (top + rect.height > vh - 12) top = evt.clientY - rect.height - pad;
  tooltipEl.style.left = `${Math.max(8, left)}px`;
  tooltipEl.style.top = `${Math.max(8, top)}px`;
}

function hideTooltip() {
  tooltipEl.hidden = true;
}

/* ==================== Theme Toggle (Modern Web Guidance) ==================== */
function initThemeToggle() {
  const meta = document.querySelector('meta[name="color-scheme"]');
  const btn = $('#theme-toggle');
  const darkQuery = window.matchMedia('(prefers-color-scheme: dark)');

  function getStored() {
    try {
      const v = localStorage.getItem('color-scheme');
      return v === 'light' || v === 'dark' ? v : null;
    } catch {
      return null;
    }
  }

  function currentRenderedScheme() {
    const stored = getStored();
    if (stored) return stored;
    return darkQuery.matches ? 'dark' : 'light';
  }

  btn.addEventListener('click', () => {
    const systemScheme = darkQuery.matches ? 'dark' : 'light';
    const target = currentRenderedScheme() === 'dark' ? 'light' : 'dark';
    try {
      if (target === systemScheme) {
        localStorage.removeItem('color-scheme');
        meta.content = 'light dark';
      } else {
        localStorage.setItem('color-scheme', target);
        meta.content = target;
      }
    } catch {
      meta.content = target;
    }
  });

  window.addEventListener('storage', (e) => {
    if (e.key === 'color-scheme') {
      meta.content = e.newValue === 'light' || e.newValue === 'dark' ? e.newValue : 'light dark';
    }
  });
}

/* ==================== Accessible Tabs (Modern Web Guidance) ==================== */
function initTabs() {
  const tablist = $('.tablist');
  if (!tablist) return;
  const tabs = $$('[role="tab"]', tablist);
  const panels = tabs.map((t) => document.querySelector(`[role="tabpanel"][aria-labelledby="${t.id}"]`));

  function selectTab(targetTab, { moveFocus = false } = {}) {
    tabs.forEach((tab, i) => {
      const isSelected = tab === targetTab;
      tab.setAttribute('aria-selected', String(isSelected));
      tab.toggleAttribute('focusgroupstart', isSelected);
      if (!Object.hasOwn(HTMLElement.prototype, 'focusGroup')) {
        tab.tabIndex = isSelected ? 0 : -1;
      }
      const panel = panels[i];
      if (panel) {
        if (isSelected) {
          panel.removeAttribute('hidden');
          panel.tabIndex = 0;
        } else {
          panel.hidden = 'until-found';
          panel.removeAttribute('tabindex');
        }
      }
    });
    targetTab.scrollIntoView({ block: 'nearest', inline: 'nearest' });
    if (moveFocus) targetTab.focus();
  }

  if (!Object.hasOwn(HTMLElement.prototype, 'focusGroup')) {
    tabs.forEach((tab) => {
      tab.tabIndex = tab.getAttribute('aria-selected') === 'true' ? 0 : -1;
    });
  }

  tabs.forEach((tab, idx) => {
    tab.addEventListener('click', () => selectTab(tab));
    tab.addEventListener('keydown', (e) => {
      if (e.key === 'ArrowRight') {
        e.preventDefault();
        selectTab(tabs[(idx + 1) % tabs.length], { moveFocus: true });
      } else if (e.key === 'ArrowLeft') {
        e.preventDefault();
        selectTab(tabs[(idx - 1 + tabs.length) % tabs.length], { moveFocus: true });
      } else if (e.key === 'Home') {
        e.preventDefault();
        selectTab(tabs[0], { moveFocus: true });
      } else if (e.key === 'End') {
        e.preventDefault();
        selectTab(tabs[tabs.length - 1], { moveFocus: true });
      }
    });
  });

  panels.forEach((panel, i) => {
    if (!panel) return;
    panel.addEventListener('beforematch', () => selectTab(tabs[i]));
  });
}

/* ==================== Lightbox Dialog (Modern Web Guidance) ==================== */
function initLightbox() {
  const dialog = $('#lightbox-dialog');
  if (!dialog) return;

  if (!('closedBy' in HTMLDialogElement.prototype)) {
    dialog.addEventListener('click', (event) => {
      if (event.target !== dialog) return;
      const rect = dialog.getBoundingClientRect();
      const inside =
        rect.top <= event.clientY &&
        event.clientY <= rect.top + rect.height &&
        rect.left <= event.clientX &&
        event.clientX <= rect.left + rect.width;
      if (!inside) dialog.close();
    });
  }
}

function openLightbox(src, title, subtitle) {
  const dialog = $('#lightbox-dialog');
  $('#lightbox-title').textContent = title;
  $('#lightbox-subtitle').textContent = subtitle;
  const img = $('#lightbox-img');
  img.src = src;
  img.alt = title;
  dialog.showModal();
}

/* ==================== Sortable Table (Modern Web Guidance) ==================== */
function initSortableTable() {
  const table = $('#metrics-table');
  const tbody = $('#metrics-tbody');
  const statusEl = $('#table-sort-status');
  if (!table || !tbody) return;

  function reorderRows(orderedRows) {
    const move = () => {
      for (const row of orderedRows) {
        if (typeof tbody.moveBefore === 'function') {
          tbody.moveBefore(row, null);
        } else {
          tbody.appendChild(row);
        }
      }
    };
    if (typeof table.startViewTransition === 'function') {
      table.startViewTransition(move);
    } else {
      move();
    }
  }

  function sortBy(button) {
    const th = button.closest('th');
    const current = th.getAttribute('aria-sort');
    let direction;
    if (current === 'ascending') direction = 'descending';
    else if (current === 'descending') direction = 'ascending';
    else direction = th.dataset.type === 'number' ? 'descending' : 'ascending';

    for (const header of table.tHead.rows[0].cells) {
      header.removeAttribute('aria-sort');
    }
    th.setAttribute('aria-sort', direction);

    const index = th.cellIndex;
    const type = th.dataset.type;
    const factor = direction === 'ascending' ? 1 : -1;
    const rows = [...tbody.rows];

    rows.sort((a, b) => {
      const va = a.cells[index].dataset.value ?? a.cells[index].textContent.trim();
      const vb = b.cells[index].dataset.value ?? b.cells[index].textContent.trim();
      if (type === 'number') return factor * (Number(va) - Number(vb));
      return factor * collator.compare(va, vb);
    });

    reorderRows(rows);
    statusEl.textContent = `Đã sắp xếp theo ${button.textContent.trim()}, ${direction === 'ascending' ? 'tăng dần' : 'giảm dần'}, ${rows.length} mô hình.`;
  }

  table.addEventListener('command', (event) => {
    if (event.command === '--sort') sortBy(event.source);
  });

  if (!('commandForElement' in HTMLButtonElement.prototype)) {
    for (const btn of table.tHead.querySelectorAll('button[command="--sort"]')) {
      btn.addEventListener('click', () => sortBy(btn));
    }
  }
}

/* ==================== Data Loading ==================== */
function filterStaticPayloadForRun(basePayload, requestedRun) {
  if (!requestedRun || requestedRun === 'all' || requestedRun === basePayload.runName) {
    return basePayload;
  }
  const filtered = (basePayload.models || []).filter((m) =>
    requestedRun === 'run_02'
      ? m.sourceRun === 'run_02' || m.id === 'yolo11'
      : m.sourceRun === requestedRun
  );
  if (!filtered.length) return basePayload;
  return {
    ...basePayload,
    runName: requestedRun,
    models: filtered,
  };
}

async function loadRunData(runName = null) {
  const banner = $('#status-banner');
  banner.hidden = true;
  state.hiddenRadar.clear();
  state.hiddenTraining.clear();

  try {
    const url = runName ? `/api/data?run=${encodeURIComponent(runName)}` : '/api/data';
    const res = await fetch(url, { cache: 'no-store' });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    state.data = await res.json();
  } catch (apiErr) {
    try {
      if (!state.staticAllCache) {
        const res = await fetch('./data/run_01.json');
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        state.staticAllCache = await res.json();
      }
      state.data = filterStaticPayloadForRun(state.staticAllCache, runName);
      banner.textContent =
        'Đang chạy ở chế độ dữ liệu tĩnh (data/run_01.json). Chạy "python server.py" để đọc trực tiếp thư mục PCB_runs và xem toàn bộ ảnh biểu đồ gốc.';
      banner.hidden = false;
    } catch {
      banner.textContent = `Không thể tải dữ liệu đánh giá từ PCB_runs (${apiErr.message}). Vui lòng khởi động server.py.`;
      banner.hidden = false;
      return;
    }
  }
  renderAll();
}

/* ==================== Render Orchestrator ==================== */
function renderAll() {
  if (!state.data || !Array.isArray(state.data.models) || !state.data.models.length) return;
  renderHeaderAndEnv();
  renderModelCards();
  renderMetricsTable();
  renderDecisionMatrix();
  renderMetricsBarChart();
  renderParetoChart();
  renderRadarControls();
  renderRadarChart();
  renderResourceComparison();
  renderPerClassSection();
  renderTrainingControls();
  renderTrainingChart();
  renderConvergenceInsights();
  renderArtifactsGallery();
  renderSpecsAndFindings();
}

function getSplitMetrics(model) {
  return state.split === 'val' ? model.val : model.test;
}

/* ==================== 1. Header & Env ==================== */
function renderHeaderAndEnv() {
  const { runName, availableRuns, environment, dataset, runsDir, models } = state.data;
  const count = models.length;

  document.title = `Đánh giá & So sánh ${count} Mô hình Phát hiện Lỗi PCB — PCB_runs Benchmark`;
  $('#brand-sub').textContent = `Đánh giá ${count} Mô hình · PCB_runs`;
  $('#hero-title').textContent = `So sánh Hiệu năng ${count} Mô hình Phát hiện Lỗi Bảng mạch in (PCB)`;
  $('#metrics-section-title').textContent = `Bảng So sánh Chi tiết ${count} Mô hình`;
  $('#metrics-table-caption').textContent =
    `Bảng so sánh các chỉ số độ chính xác, độ nhạy, thời gian huấn luyện và kích thước của ${count} mô hình phát hiện lỗi PCB`;
  $('#model-cards').setAttribute('aria-label', `Tóm tắt ${count} mô hình`);
  $('#footer-title').textContent = `PCB Defect Detection Benchmark · ${count}-Model Evaluation Dashboard`;

  if (runName === 'all') {
    $('#hero-run-badge').textContent = `TỔNG HỢP RUN_01 + RUN_02 · ${count} MÔ HÌNH`;
    $('#footer-runs-path').textContent = `${runsDir} (run_01 + run_02)`;
  } else if (runName === 'run_02') {
    $('#hero-run-badge').textContent = `RUN_02 · ${count} PHIÊN BẢN HỌ YOLO11 (N / S / M)`;
    $('#footer-runs-path').textContent = hasMultipleSourceRuns(models)
      ? `${runsDir}\\run_02 (+ YOLO11n từ run_01)`
      : `${runsDir}\\run_02`;
  } else {
    $('#hero-run-badge').textContent = `${runName.toUpperCase()} · ${count} MÔ HÌNH`;
    $('#footer-runs-path').textContent = `${runsDir}\\${runName}`;
  }

  const oneStageNames = models.filter((m) => m.isYolo).map((m) => m.shortName);
  const twoStageNames = models.filter((m) => !m.isYolo).map((m) => m.shortName);
  let groupDescHtml;
  if (oneStageNames.length && twoStageNames.length) {
    groupDescHtml = `giữa ${oneStageNames.length} mô hình One-Stage Anchor-Free (<span class="mono">${escapeHtml(oneStageNames.join(', '))}</span>) và ${twoStageNames.length} mô hình Two-Stage (<span class="mono">${escapeHtml(twoStageNames.join(', '))}</span>)`;
  } else {
    groupDescHtml = `trên ${count} mô hình (<span class="mono">${escapeHtml(models.map((m) => m.shortName).join(', '))}</span>)`;
  }
  $('#hero-lead').innerHTML =
    `Đánh giá chuẩn hóa trên cùng bộ dữ liệu 9 lớp lỗi PCB (<span class="mono">SH, SP, SC, OP, MB, HB, CS, CFO, BMFO</span>) với cùng bộ đo COCO (<span class="mono">TorchMetrics MeanAveragePrecision</span>) ${groupDescHtml}.`;

  $('#active-split-label').textContent =
    state.split === 'test' ? 'Tập Kiểm thử (Test Split)' : 'Tập Đánh giá (Val Split)';

  const sel = $('#run-selector');
  const runsList = availableRuns && availableRuns.length ? availableRuns : [runName];
  sel.innerHTML = runsList
    .map((r) => `<option value="${escapeHtml(r)}" ${r === runName ? 'selected' : ''}>${escapeHtml(formatRunOptionLabel(r))}</option>`)
    .join('');
  sel.value = runName;

  const epochSet = [...new Set(models.map((m) => m.epochs))];
  const epochText =
    epochSet.length === 1
      ? `${epochSet[0]} epochs`
      : `30 epochs (${models.find((m) => m.epochs < 30)?.shortName ?? 'YOLO11m'}: ${Math.min(...epochSet)}/30 EMA)`;

  const runScopeDesc =
    runName === 'all'
      ? 'run_01 + run_02'
      : runName === 'run_02'
        ? 'họ YOLO11 n / s / m'
        : runName;

  const pills = [
    ['Bộ dữ liệu', `${dataset.trainImages?.toLocaleString('vi-VN') ?? '8.208'} train · ${dataset.valImages?.toLocaleString('vi-VN') ?? '1.026'} val · 1.025 test`],
    ['Số lớp lỗi', `${dataset.numClasses} lớp (${dataset.valInstances?.toLocaleString('vi-VN') ?? '2.044'} lỗi val)`],
    ['Số mô hình', `${count} mô hình (${runScopeDesc})`],
    ['Lịch huấn luyện', epochText],
    ['Phần cứng', environment.gpu || 'Tesla T4, 15GB'],
    ['Thư viện', `PyTorch ${environment.torch || '2.x'} · Ultralytics ${environment.ultralytics || '8.4'}`],
  ];

  $('#env-strip').innerHTML = pills
    .map(([k, v]) => `<span class="env-pill">${escapeHtml(k)}: <strong>${escapeHtml(v)}</strong></span>`)
    .join('');
}

/* ==================== 2. Adaptive Model Verdict Cards (3x2 / 3x1 / 2x2 / 2-col) ==================== */
function renderModelCards() {
  const showSourceRun = hasMultipleSourceRuns();
  const models = [...state.data.models].sort(
    (a, b) => getSplitMetrics(b).mAP50_95 - getSplitMetrics(a).mAP50_95
  );
  const maxMap = Math.max(...models.map((m) => getSplitMetrics(m).mAP50_95), 0.01);
  const container = $('#model-cards');

  container.innerHTML = models
    .map((m, idx) => {
      const s = getSplitMetrics(m);
      const fillPct = Math.min(100, (s.mAP50_95 / 0.6) * 100);
      const relDelta = idx === 0 ? 'Dẫn đầu' : `${((s.mAP50_95 - maxMap) * 100).toFixed(2)} đ%`;
      const roleText = idx === 0 ? 'Độ chính xác #1' : MODEL_ROLES[m.id] || m.family;
      const col = modelColor(m.id, m.color);
      const epSuffix = m.epochs && m.epochs < 30 ? ` (${m.epochs} ep)` : '';

      return `
        <article class="model-card" style="--model-color: ${col}">
          <div class="model-card-head">
            <div class="model-badges">
              <span class="model-rank">#${idx + 1} · ${relDelta}</span>
              <span class="model-role">${escapeHtml(roleText)}</span>
            </div>
            <div class="model-name-row">
              <h3 class="model-name">${escapeHtml(m.name)}</h3>
              ${modelBadgesInlineHtml(m, { showSourceRun })}
            </div>
            <div class="model-family">${escapeHtml(m.family)} · ${escapeHtml(String(m.paramsM ?? '—'))}M params</div>
          </div>

          <div class="model-hero-kpi">
            <div class="kpi-row">
              <span class="kpi-label">${state.split === 'test' ? 'Test' : 'Val'} mAP@50:95</span>
              <span class="kpi-big">${fmtPct(s.mAP50_95)}</span>
            </div>
            <div class="kpi-bar-track" aria-hidden="true">
              <div class="kpi-bar-fill" style="width:${fillPct.toFixed(1)}%"></div>
            </div>
          </div>

          <div class="model-sub-kpis">
            <div class="sub-kpi">
              <span>mAP@50</span>
              <strong>${fmtPct(s.mAP50)}</strong>
            </div>
            <div class="sub-kpi">
              <span>mAP@75</span>
              <strong>${fmtPct(s.mAP75)}</strong>
            </div>
            <div class="sub-kpi">
              <span>mAR@100</span>
              <strong>${fmtPct(s.mAR100)}</strong>
            </div>
          </div>

          <div class="model-meta-foot">
            <span>Train${escapeHtml(epSuffix)}: <strong>${fmtHours(m.elapsedSec)}</strong></span>
            <span>best.pt: <strong>${fmtSize(m.checkpointMb)}</strong></span>
          </div>
        </article>
      `;
    })
    .join('');

  applyCountFallbackClass(container, models.length);
}

/* ==================== 3. Sortable Metrics Table ==================== */
function renderMetricsTable() {
  const models = state.data.models;
  const showSourceRun = hasMultipleSourceRuns(models);
  const best = {
    mAP50_95: Math.max(...models.map((m) => getSplitMetrics(m).mAP50_95)),
    mAP50: Math.max(...models.map((m) => getSplitMetrics(m).mAP50)),
    mAP75: Math.max(...models.map((m) => getSplitMetrics(m).mAP75)),
    mAR1: Math.max(...models.map((m) => getSplitMetrics(m).mAR1)),
    mAR10: Math.max(...models.map((m) => getSplitMetrics(m).mAR10)),
    mAR100: Math.max(...models.map((m) => getSplitMetrics(m).mAR100)),
    gap: Math.min(...models.map((m) => Math.abs(m.valTestGap))),
    elapsed: Math.min(...models.map((m) => m.elapsedSec)),
    size: Math.min(...models.map((m) => m.checkpointMb ?? Infinity)),
  };

  const sorted = [...models].sort((a, b) => getSplitMetrics(b).mAP50_95 - getSplitMetrics(a).mAP50_95);

  const cell = (valText, rawVal, isBest) =>
    `<td class="num" data-value="${rawVal}">${isBest ? `<span class="best-val">★ ${valText}</span>` : valText}</td>`;

  $('#metrics-tbody').innerHTML = sorted
    .map((m) => {
      const s = getSplitMetrics(m);
      const gapPct = `${m.valTestGap * 100 >= 0 ? '+' : ''}${(m.valTestGap * 100).toFixed(2)}%`;
      const col = modelColor(m.id, m.color);
      return `
        <tr data-model="${escapeHtml(m.id)}">
          <td data-value="${escapeHtml(m.name)}">
            <span class="model-cell">
              <span class="dot" style="--dot-color:${col}"></span>
              <span>${escapeHtml(m.name)}</span>
              ${modelBadgesInlineHtml(m, { showSourceRun })}
            </span>
          </td>
          <td data-value="${escapeHtml(m.family)}">${escapeHtml(m.family)}</td>
          ${cell(fmtPct(s.mAP50_95), s.mAP50_95, Math.abs(s.mAP50_95 - best.mAP50_95) < 1e-6)}
          ${cell(fmtPct(s.mAP50), s.mAP50, Math.abs(s.mAP50 - best.mAP50) < 1e-6)}
          ${cell(fmtPct(s.mAP75), s.mAP75, Math.abs(s.mAP75 - best.mAP75) < 1e-6)}
          ${cell(fmtPct(s.mAR1), s.mAR1, Math.abs(s.mAR1 - best.mAR1) < 1e-6)}
          ${cell(fmtPct(s.mAR10), s.mAR10, Math.abs(s.mAR10 - best.mAR10) < 1e-6)}
          ${cell(fmtPct(s.mAR100), s.mAR100, Math.abs(s.mAR100 - best.mAR100) < 1e-6)}
          ${cell(gapPct, Math.abs(m.valTestGap), Math.abs(Math.abs(m.valTestGap) - best.gap) < 1e-6)}
          ${cell(fmtHours(m.elapsedSec), m.elapsedSec, Math.abs(m.elapsedSec - best.elapsed) < 1e-6)}
          ${cell(fmtSize(m.checkpointMb), m.checkpointMb ?? 9999, Math.abs((m.checkpointMb ?? 9999) - best.size) < 1e-6)}
        </tr>
      `;
    })
    .join('');

  const table = $('#metrics-table');
  for (const th of table.tHead.rows[0].cells) th.removeAttribute('aria-sort');
  table.tHead.rows[0].cells[2].setAttribute('aria-sort', 'descending');
}

/* ==================== 4. Multi-Criteria Decision Matrix ==================== */
function computeCompositeScores() {
  const models = state.data.models;
  const w = state.weights;
  const totalW = Math.max(1, w.map + w.mar + w.speed + w.size);

  const maps = models.map((m) => getSplitMetrics(m).mAP50_95);
  const mars = models.map((m) => getSplitMetrics(m).mAR100);
  const minTime = Math.max(1e-3, Math.min(...models.map((m) => m.elapsedSec || 1)));
  const minSize = Math.max(0.1, Math.min(...models.map((m) => m.checkpointMb ?? 10)));
  const maxMap = Math.max(...maps, 1e-6);
  const maxMar = Math.max(...mars, 1e-6);

  return models
    .map((m) => {
      const s = getSplitMetrics(m);
      const nMap = (s.mAP50_95 / maxMap) * 100;
      const nMar = (s.mAR100 / maxMar) * 100;
      const nSpeed = (minTime / Math.max(1e-3, m.elapsedSec)) * 100;
      const nSize = (Math.log(1 + minSize) / Math.log(1 + (m.checkpointMb ?? minSize))) * 100;

      const score = (w.map * nMap + w.mar * nMar + w.speed * nSpeed + w.size * nSize) / totalW;
      return { model: m, score, parts: { nMap, nMar, nSpeed, nSize } };
    })
    .sort((a, b) => b.score - a.score);
}

function renderDecisionMatrix() {
  const totalW = Math.max(1, state.weights.map + state.weights.mar + state.weights.speed + state.weights.size);
  $('#w-map-val').textContent = `${Math.round((state.weights.map / totalW) * 100)}%`;
  $('#w-mar-val').textContent = `${Math.round((state.weights.mar / totalW) * 100)}%`;
  $('#w-speed-val').textContent = `${Math.round((state.weights.speed / totalW) * 100)}%`;
  $('#w-size-val').textContent = `${Math.round((state.weights.size / totalW) * 100)}%`;

  const ranked = computeCompositeScores();
  const top = ranked[0];
  const second = ranked[1];

  $('#weighted-bars').innerHTML = ranked
    .map(
      (item, idx) => `
      <div class="wbar-row">
        <div class="wbar-name">
          <span class="dot" style="--dot-color:${modelColor(item.model.id, item.model.color)}"></span>
          <span>#${idx + 1} ${escapeHtml(item.model.shortName)}</span>
        </div>
        <div class="wbar-track">
          <div class="wbar-fill" style="width:${item.score.toFixed(1)}%; background:${modelColor(item.model.id, item.model.color)}"></div>
        </div>
        <div class="wbar-score">${item.score.toFixed(1)}</div>
      </div>
    `
    )
    .join('');

  const topS = getSplitMetrics(top.model);
  const deltaText = second
    ? `, hơn ${escapeHtml(second.model.shortName)} <strong>+${(top.score - second.score).toFixed(1)}</strong> điểm`
    : '';
  $('#weighted-verdict').innerHTML = `
    <strong>Đề xuất số 1: ${escapeHtml(top.model.name)}</strong> (${top.score.toFixed(1)}/100 điểm${deltaText}).
    Đạt mAP@50:95 <strong>${fmtPct(topS.mAP50_95)}</strong>, mAR@100 <strong>${fmtPct(topS.mAR100)}</strong>, thời gian train <strong>${fmtHours(top.model.elapsedSec)}</strong> và trọng số <strong>${fmtSize(top.model.checkpointMb)}</strong>.
  `;
}

/* ==================== 5. Grouped 6-Metric Bar Chart ==================== */
function renderMetricsBarChart() {
  const models = state.data.models;
  const metrics = [
    { key: 'mAP50_95', label: 'mAP@50:95' },
    { key: 'mAP50', label: 'mAP@50' },
    { key: 'mAP75', label: 'mAP@75' },
    { key: 'mAR1', label: 'mAR@1' },
    { key: 'mAR10', label: 'mAR@10' },
    { key: 'mAR100', label: 'mAR@100' },
  ];

  $('#legend-metrics-bar').innerHTML = models
    .map(
      (m) => `<span class="legend-item"><span class="dot" style="--dot-color:${modelColor(m.id, m.color)}"></span>${escapeHtml(m.shortName)}</span>`
    )
    .join('');

  const W = 680, H = 305;
  const pad = { top: 20, right: 16, bottom: 38, left: 46 };
  const plotW = W - pad.left - pad.right;
  const plotH = H - pad.top - pad.bottom;

  const svg = svgEl('svg', {
    viewBox: `0 0 ${W} ${H}`,
    role: 'img',
    'aria-label': `Biểu đồ cột so sánh 6 chỉ số COCO của ${models.length} mô hình`,
  });

  for (let tick = 0; tick <= 100; tick += 20) {
    const y = pad.top + plotH * (1 - tick / 100);
    svg.appendChild(svgEl('line', { x1: pad.left, y1: y, x2: W - pad.right, y2: y, class: 'chart-grid-line' }));
    svg.appendChild(svgEl('text', { x: pad.left - 8, y: y + 4, 'text-anchor': 'end', class: 'chart-axis-text' }, `${tick}%`));
  }

  const groupW = plotW / metrics.length;
  const widthRatio = models.length >= 6 ? 0.84 : models.length >= 4 ? 0.75 : models.length === 3 ? 0.66 : 0.56;
  const innerW = groupW * widthRatio;
  const barGap = models.length >= 6 ? 1.8 : 2.5;
  const barW = Math.max(4, (innerW - barGap * (models.length - 1)) / models.length);

  metrics.forEach((met, gi) => {
    const gx = pad.left + gi * groupW + (groupW - innerW) / 2;
    svg.appendChild(
      svgEl('text', { x: pad.left + gi * groupW + groupW / 2, y: H - 12, 'text-anchor': 'middle', class: 'chart-label-text' }, met.label)
    );

    models.forEach((m, mi) => {
      const val = getSplitMetrics(m)[met.key] ?? 0;
      const pct = val * 100;
      const barH = (pct / 100) * plotH;
      const bx = gx + mi * (barW + barGap);
      const by = pad.top + plotH - barH;

      const rect = svgEl('rect', {
        x: bx,
        y: by,
        width: barW,
        height: Math.max(1, barH),
        rx: models.length >= 6 ? 2.5 : 3,
        fill: modelColor(m.id, m.color),
        class: 'chart-bar',
      });

      rect.addEventListener('mouseenter', (e) => {
        const rowsHtml = models
          .map((mm) => {
            const v = getSplitMetrics(mm)[met.key];
            const bold = mm.id === m.id ? ' style="font-weight:800"' : '';
            return `<div class="tt-row"${bold}><span class="tt-key"><span class="dot" style="--dot-color:${modelColor(mm.id, mm.color)}"></span>${escapeHtml(mm.shortName)}</span><span class="tt-val">${fmtPct(v)}</span></div>`;
          })
          .join('');
        showTooltip(e, `<div class="tt-title">${met.label} (${state.split.toUpperCase()})</div>${rowsHtml}`);
      });
      rect.addEventListener('mousemove', moveTooltip);
      rect.addEventListener('mouseleave', hideTooltip);
      svg.appendChild(rect);
    });
  });

  svg.appendChild(svgEl('line', { x1: pad.left, y1: pad.top + plotH, x2: W - pad.right, y2: pad.top + plotH, class: 'chart-axis-line' }));

  const stage = $('#chart-metrics-bar');
  stage.innerHTML = '';
  stage.appendChild(svg);
}

/* ==================== 6. Pareto Efficiency Scatter Plot ==================== */
function renderParetoChart() {
  const models = state.data.models;
  const W = 640, H = 305;
  const pad = { top: 26, right: 32, bottom: 44, left: 52 };
  const plotW = W - pad.left - pad.right;
  const plotH = H - pad.top - pad.bottom;

  const isTime = state.paretoX === 'time';
  const yVals = models.map((m) => getSplitMetrics(m).mAP50_95 * 100);
  const yMin = Math.floor(Math.min(...yVals) - 2.0);
  const yMax = Math.ceil(Math.max(...yVals) + 2.4);

  const maxHoursRaw = Math.max(...models.map((mm) => mm.elapsedHours || (mm.elapsedSec / 3600) || 1));
  const xMaxHours = maxHoursRaw <= 3.2 ? Math.ceil((maxHoursRaw + 0.4) * 2) / 2 : Math.ceil(maxHoursRaw + 1.2);
  const logMin = Math.log10(3);
  const logMax = Math.log10(500);

  function mapX(m) {
    if (isTime) {
      const hrs = m.elapsedHours ?? m.elapsedSec / 3600;
      return pad.left + (hrs / xMaxHours) * plotW;
    }
    const mb = Math.max(3.1, m.checkpointMb || 10);
    return pad.left + ((Math.log10(mb) - logMin) / (logMax - logMin)) * plotW;
  }

  function mapY(pct) {
    return pad.top + plotH * (1 - (pct - yMin) / Math.max(1e-6, yMax - yMin));
  }

  const svg = svgEl('svg', {
    viewBox: `0 0 ${W} ${H}`,
    role: 'img',
    'aria-label': `Biểu đồ Pareto giữa độ chính xác và chi phí của ${models.length} mô hình`,
  });

  const ySteps = 5;
  for (let i = 0; i <= ySteps; i++) {
    const val = yMin + ((yMax - yMin) * i) / ySteps;
    const y = mapY(val);
    svg.appendChild(svgEl('line', { x1: pad.left, y1: y, x2: W - pad.right, y2: y, class: 'chart-grid-line' }));
    svg.appendChild(svgEl('text', { x: pad.left - 8, y: y + 4, 'text-anchor': 'end', class: 'chart-axis-text' }, `${val.toFixed(1)}%`));
  }

  if (isTime) {
    const xStep = xMaxHours <= 4 ? 0.5 : 2;
    for (let h = 0; h <= xMaxHours + 1e-6; h += xStep) {
      const x = pad.left + (h / xMaxHours) * plotW;
      svg.appendChild(svgEl('line', { x1: x, y1: pad.top, x2: x, y2: pad.top + plotH, class: 'chart-grid-line' }));
      const label = Number.isInteger(h) ? `${h}h` : `${h.toFixed(1)}h`;
      svg.appendChild(svgEl('text', { x, y: pad.top + plotH + 16, 'text-anchor': 'middle', class: 'chart-axis-text' }, label));
    }
  } else {
    for (const tick of [5, 10, 20, 45, 100, 220, 400]) {
      const x = pad.left + ((Math.log10(tick) - logMin) / (logMax - logMin)) * plotW;
      svg.appendChild(svgEl('line', { x1: x, y1: pad.top, x2: x, y2: pad.top + plotH, class: 'chart-grid-line' }));
      svg.appendChild(svgEl('text', { x, y: pad.top + plotH + 16, 'text-anchor': 'middle', class: 'chart-axis-text' }, `${tick}MB`));
    }
  }

  svg.appendChild(
    svgEl(
      'text',
      { x: pad.left + plotW / 2, y: H - 5, 'text-anchor': 'middle', class: 'chart-label-text' },
      isTime ? '← Nhanh hơn · Thời gian huấn luyện (giờ)' : '← Nhẹ hơn · Dung lượng best.pt (MB, thang log)'
    )
  );

  // Pareto frontier: minimize X, maximize Y
  const byX = [...models].sort((a, b) =>
    isTime ? a.elapsedSec - b.elapsedSec : (a.checkpointMb ?? 9999) - (b.checkpointMb ?? 9999)
  );
  const frontier = [];
  let bestY = -Infinity;
  for (const m of byX) {
    const yv = getSplitMetrics(m).mAP50_95 * 100;
    if (yv > bestY + 1e-6) {
      frontier.push(m);
      bestY = yv;
    }
  }

  if (frontier.length >= 2) {
    const pts = frontier.map((m) => `${mapX(m)},${mapY(getSplitMetrics(m).mAP50_95 * 100)}`).join(' ');
    svg.appendChild(
      svgEl('polyline', {
        points: pts,
        fill: 'none',
        stroke: 'var(--accent)',
        'stroke-width': 2.2,
        'stroke-dasharray': '5 4',
        opacity: 0.8,
      })
    );
  }
  svg.appendChild(
    svgEl(
      'text',
      {
        x: W - pad.right - 4,
        y: pad.top + 13,
        'text-anchor': 'end',
        class: 'chart-axis-text',
        fill: 'var(--accent)',
      },
      `★ Đường biên Pareto (${frontier.map((f) => f.shortName).join(' → ')})`
    )
  );

  // Precompute bubble positions & radii for collision-free label placement
  const nodes = models.map((m) => {
    const cx = mapX(m);
    const yPct = getSplitMetrics(m).mAP50_95 * 100;
    const cy = mapY(yPct);
    const r = Math.max(8, Math.min(22, 6 + Math.sqrt(m.checkpointMb || 10) * 0.85));
    const label = `${m.shortName} (${yPct.toFixed(2)}%)`;
    const estW = label.length * 6.3;
    const estH = 14;
    return { m, cx, cy, r, yPct, label, estW, estH };
  });

  const placedBoxes = [];
  function boxOverlapArea(a, b) {
    const ox = Math.max(0, Math.min(a.x2, b.x2) - Math.max(a.x1, b.x1));
    const oy = Math.max(0, Math.min(a.y2, b.y2) - Math.max(a.y1, b.y1));
    return ox * oy;
  }

  nodes.forEach((node) => {
    const { m, cx, cy, r, label, estW, estH } = node;
    const col = modelColor(m.id, m.color);
    const g = svgEl('g', { style: 'cursor:pointer' });

    g.appendChild(
      svgEl('circle', {
        cx,
        cy,
        r,
        fill: col,
        'fill-opacity': 0.24,
        stroke: col,
        'stroke-width': 2.5,
      })
    );
    g.appendChild(svgEl('circle', { cx, cy, r: 3.5, fill: col }));

    const candidates = [
      { dx: 0, dy: -r - 7, anchor: 'middle' },
      { dx: r + 8, dy: 4, anchor: 'start' },
      { dx: 0, dy: r + 14, anchor: 'middle' },
      { dx: -r - 8, dy: 4, anchor: 'end' },
      { dx: r + 7, dy: -r - 2, anchor: 'start' },
      { dx: r + 7, dy: r + 12, anchor: 'start' },
      { dx: -r - 7, dy: -r - 2, anchor: 'end' },
      { dx: -r - 7, dy: r + 12, anchor: 'end' },
    ];

    let bestCand = candidates[0];
    let bestPenalty = Infinity;
    for (const cand of candidates) {
      const tx = cx + cand.dx;
      const ty = cy + cand.dy;
      const x1 = cand.anchor === 'middle' ? tx - estW / 2 : cand.anchor === 'end' ? tx - estW : tx;
      const x2 = x1 + estW;
      const y1 = ty - estH + 3;
      const y2 = ty + 3;
      const box = { x1, y1, x2, y2 };

      let penalty = 0;
      if (x1 < pad.left + 2) penalty += (pad.left + 2 - x1) * 40;
      if (x2 > W - pad.right - 2) penalty += (x2 - (W - pad.right - 2)) * 40;
      if (y1 < pad.top + 2) penalty += (pad.top + 2 - y1) * 40;
      if (y2 > pad.top + plotH - 2) penalty += (y2 - (pad.top + plotH - 2)) * 40;

      // Avoid top-right Pareto caption zone
      if (y1 < pad.top + 18 && x2 > W - pad.right - 220) penalty += 600;

      for (const other of nodes) {
        const bubbleBox = {
          x1: other.cx - other.r - 3,
          y1: other.cy - other.r - 3,
          x2: other.cx + other.r + 3,
          y2: other.cy + other.r + 3,
        };
        penalty += boxOverlapArea(box, bubbleBox) * 5;
      }
      for (const prev of placedBoxes) {
        penalty += boxOverlapArea(box, prev) * 12;
      }

      if (penalty < bestPenalty) {
        bestPenalty = penalty;
        bestCand = { ...cand, box };
      }
    }
    if (bestCand.box) placedBoxes.push(bestCand.box);

    g.appendChild(
      svgEl(
        'text',
        {
          x: cx + bestCand.dx,
          y: cy + bestCand.dy,
          'text-anchor': bestCand.anchor,
          class: 'chart-label-text',
          fill: col,
        },
        label
      )
    );

    g.addEventListener('mouseenter', (e) => {
      const s = getSplitMetrics(m);
      const noteRow = m.checkpointNote
        ? `<div class="tt-row"><span class="tt-key">Checkpoint</span><span class="tt-val">${escapeHtml(shortCheckpointNote(m.checkpointNote))}</span></div>`
        : '';
      const runRow = m.sourceRun
        ? `<div class="tt-row"><span class="tt-key">Đợt chạy</span><span class="tt-val">${escapeHtml(m.sourceRun)}</span></div>`
        : '';
      showTooltip(
        e,
        `<div class="tt-title">${escapeHtml(m.name)}</div>
         <div class="tt-row"><span class="tt-key">mAP@50:95</span><span class="tt-val">${fmtPct(s.mAP50_95)}</span></div>
         <div class="tt-row"><span class="tt-key">mAP@50</span><span class="tt-val">${fmtPct(s.mAP50)}</span></div>
         <div class="tt-row"><span class="tt-key">Thời gian train</span><span class="tt-val">${fmtHours(m.elapsedSec)} (${m.elapsedHours}h)</span></div>
         <div class="tt-row"><span class="tt-key">best.pt</span><span class="tt-val">${fmtSize(m.checkpointMb)}</span></div>
         ${runRow}${noteRow}`
      );
    });
    g.addEventListener('mousemove', moveTooltip);
    g.addEventListener('mouseleave', hideTooltip);
    svg.appendChild(g);
  });

  svg.appendChild(svgEl('line', { x1: pad.left, y1: pad.top, x2: pad.left, y2: pad.top + plotH, class: 'chart-axis-line' }));
  svg.appendChild(svgEl('line', { x1: pad.left, y1: pad.top + plotH, x2: W - pad.right, y2: pad.top + plotH, class: 'chart-axis-line' }));

  const stage = $('#chart-pareto');
  stage.innerHTML = '';
  stage.appendChild(svg);
}

/* ==================== 7. 6-Axis Radar Chart ==================== */
function renderRadarControls() {
  const wrap = $('#radar-toggles');
  wrap.innerHTML = state.data.models
    .map(
      (m) => `
      <button type="button" class="pill-toggle" data-radar-model="${escapeHtml(m.id)}" aria-pressed="${!state.hiddenRadar.has(m.id)}">
        <span class="dot" style="--dot-color:${modelColor(m.id, m.color)}"></span>
        <span>${escapeHtml(m.shortName)}</span>
      </button>
    `
    )
    .join('');

  $$('[data-radar-model]', wrap).forEach((btn) => {
    btn.addEventListener('click', () => {
      const id = btn.dataset.radarModel;
      if (state.hiddenRadar.has(id)) state.hiddenRadar.delete(id);
      else if (state.hiddenRadar.size < state.data.models.length - 1) state.hiddenRadar.add(id);
      btn.setAttribute('aria-pressed', String(!state.hiddenRadar.has(id)));
      renderRadarChart();
    });
  });
}

function renderRadarChart() {
  const models = state.data.models;
  const maxMap95 = Math.max(...models.map((m) => getSplitMetrics(m).mAP50_95), 1e-6);
  const maxMap50 = Math.max(...models.map((m) => getSplitMetrics(m).mAP50), 1e-6);
  const maxMap75 = Math.max(...models.map((m) => getSplitMetrics(m).mAP75), 1e-6);
  const maxMar100 = Math.max(...models.map((m) => getSplitMetrics(m).mAR100), 1e-6);
  const minTime = Math.max(1e-3, Math.min(...models.map((m) => m.elapsedSec || 1)));
  const minSize = Math.max(0.1, Math.min(...models.map((m) => m.checkpointMb ?? 10)));

  const axes = [
    { label: 'mAP@50:95', fn: (m) => (getSplitMetrics(m).mAP50_95 / maxMap95) * 100 },
    { label: 'mAP@50', fn: (m) => (getSplitMetrics(m).mAP50 / maxMap50) * 100 },
    { label: 'mAP@75', fn: (m) => (getSplitMetrics(m).mAP75 / maxMap75) * 100 },
    { label: 'mAR@100', fn: (m) => (getSplitMetrics(m).mAR100 / maxMar100) * 100 },
    { label: 'Tốc độ train', fn: (m) => (minTime / Math.max(1e-3, m.elapsedSec)) * 100 },
    { label: 'Độ gọn nhẹ', fn: (m) => (Math.log(1 + minSize) / Math.log(1 + (m.checkpointMb ?? minSize))) * 100 },
  ];

  const W = 520, H = 330;
  const cx = W / 2, cy = H / 2 + 4;
  const R = 118;
  const svg = svgEl('svg', {
    viewBox: `0 0 ${W} ${H}`,
    role: 'img',
    'aria-label': `Biểu đồ radar 6 trục so sánh ${models.length} mô hình`,
  });

  const angleAt = (i) => -Math.PI / 2 + (i * 2 * Math.PI) / axes.length;

  for (const level of [25, 50, 75, 100]) {
    const r = (R * level) / 100;
    const pts = axes.map((_, i) => `${cx + r * Math.cos(angleAt(i))},${cy + r * Math.sin(angleAt(i))}`).join(' ');
    svg.appendChild(svgEl('polygon', { points: pts, fill: 'none', class: 'chart-grid-line' }));
    svg.appendChild(svgEl('text', { x: cx + 4, y: cy - r + 11, class: 'chart-axis-text', opacity: 0.75 }, `${level}`));
  }

  axes.forEach((ax, i) => {
    const ang = angleAt(i);
    const x2 = cx + R * Math.cos(ang);
    const y2 = cy + R * Math.sin(ang);
    svg.appendChild(svgEl('line', { x1: cx, y1: cy, x2, y2, class: 'chart-grid-line' }));

    const lx = cx + (R + 22) * Math.cos(ang);
    const ly = cy + (R + 18) * Math.sin(ang) + 4;
    const anchor = Math.abs(Math.cos(ang)) < 0.2 ? 'middle' : Math.cos(ang) > 0 ? 'start' : 'end';
    svg.appendChild(svgEl('text', { x: lx, y: ly, 'text-anchor': anchor, class: 'chart-label-text' }, ax.label));
  });

  models.forEach((m) => {
    if (state.hiddenRadar.has(m.id)) return;
    const col = modelColor(m.id, m.color);
    const vals = axes.map((ax) => ax.fn(m));
    const pts = vals
      .map((v, i) => {
        const r = (R * v) / 100;
        return `${cx + r * Math.cos(angleAt(i))},${cy + r * Math.sin(angleAt(i))}`;
      })
      .join(' ');

    const poly = svgEl('polygon', {
      points: pts,
      fill: col,
      'fill-opacity': 0.13,
      stroke: col,
      'stroke-width': 2.2,
      style: 'cursor:pointer',
    });

    poly.addEventListener('mouseenter', (e) => {
      const rows = axes
        .map((ax, i) => `<div class="tt-row"><span class="tt-key">${ax.label}</span><span class="tt-val">${vals[i].toFixed(1)}/100</span></div>`)
        .join('');
      showTooltip(e, `<div class="tt-title">${escapeHtml(m.name)}</div>${rows}`);
    });
    poly.addEventListener('mousemove', moveTooltip);
    poly.addEventListener('mouseleave', hideTooltip);
    svg.appendChild(poly);

    vals.forEach((v, i) => {
      const r = (R * v) / 100;
      svg.appendChild(
        svgEl('circle', {
          cx: cx + r * Math.cos(angleAt(i)),
          cy: cy + r * Math.sin(angleAt(i)),
          r: 3.4,
          fill: col,
        })
      );
    });
  });

  const stage = $('#chart-radar');
  stage.innerHTML = '';
  stage.appendChild(svg);
}

/* ==================== 8. Resource Comparison Panel ==================== */
function renderResourceComparison() {
  const models = state.data.models;
  const maxTime = Math.max(...models.map((m) => m.elapsedSec || 1), 1);
  const minTime = Math.max(1, Math.min(...models.map((m) => m.elapsedSec || 1)));
  const maxSize = Math.max(...models.map((m) => m.checkpointMb || 1), 1);
  const minSize = Math.max(0.1, Math.min(...models.map((m) => m.checkpointMb || 1)));

  const timeRows = [...models]
    .sort((a, b) => a.elapsedSec - b.elapsedSec)
    .map((m) => {
      const pct = (m.elapsedSec / maxTime) * 100;
      const ratio = (m.elapsedSec / minTime).toFixed(2);
      const col = modelColor(m.id, m.color);
      const epLabel = m.epochs && m.epochs < 30 ? ` (${m.epochs}ep)` : '';
      return `
        <div class="res-row">
          <span class="model-cell"><span class="dot" style="--dot-color:${col}"></span>${escapeHtml(m.shortName + epLabel)}</span>
          <div class="res-track"><div class="res-fill" style="width:${pct.toFixed(1)}%;background:${col}"></div></div>
          <span class="res-val">${fmtHours(m.elapsedSec)} (${ratio}×)</span>
        </div>
      `;
    })
    .join('');

  const sizeRows = [...models]
    .sort((a, b) => (a.checkpointMb ?? 9999) - (b.checkpointMb ?? 9999))
    .map((m) => {
      const mb = m.checkpointMb ?? 0;
      const pct = (mb / maxSize) * 100;
      const ratio = (mb / minSize).toFixed(1);
      const col = modelColor(m.id, m.color);
      return `
        <div class="res-row">
          <span class="model-cell"><span class="dot" style="--dot-color:${col}"></span>${escapeHtml(m.shortName)}</span>
          <div class="res-track"><div class="res-fill" style="width:${Math.max(2.5, pct).toFixed(1)}%;background:${col}"></div></div>
          <span class="res-val">${fmtSize(m.checkpointMb)} (${ratio}×)</span>
        </div>
      `;
    })
    .join('');

  const yoloSpeedCards = models
    .filter((m) => m.speedMs)
    .map(
      (m) => `
      <div class="speed-mini">
        <div class="speed-title" style="color:${modelColor(m.id, m.color)}">${escapeHtml(m.name)} · Tốc độ Val trên T4</div>
        <div class="speed-nums">
          Suy luận: <strong>${m.speedMs.inference} ms/ảnh</strong> (~${m.speedMs.fpsInference} FPS)<br>
          Toàn quy trình: <strong>${m.speedMs.total} ms/ảnh</strong> (~${m.speedMs.fpsTotal} FPS)
        </div>
      </div>
    `
    )
    .join('');

  $('#resource-comparison').innerHTML = `
    <div>
      <h4 class="res-group-title">Thời gian huấn luyện thực tế (nhỏ hơn là nhanh hơn)</h4>
      <div class="res-rows">${timeRows}</div>
    </div>
    <div>
      <h4 class="res-group-title">Dung lượng tệp trọng số best.pt (nhỏ hơn là gọn nhẹ hơn)</h4>
      <div class="res-rows">${sizeRows}</div>
    </div>
    ${yoloSpeedCards ? `<div class="res-speed-box">${yoloSpeedCards}</div>` : ''}
  `;
}

/* ==================== 9. Per-Class 9-Defect Evaluation ==================== */
function renderPerClassSection() {
  const models = state.data.models;
  const classes = [...state.data.dataset.classNames];
  const distMap = new Map(
    (state.data.dataset.valClassDistribution || []).map((c) => [c.className, c])
  );
  const metricKey = state.classMetric;
  const metricLabel = metricKey === 'mAP50_95' ? 'mAP@50:95' : 'mAR@100';

  $('#per-class-chart-title').textContent = `${metricLabel} theo từng lớp lỗi PCB (${state.split.toUpperCase()}, %)`;

  const classRows = classes.map((cls) => {
    const vals = models.map((m) => ({
      model: m,
      val: getSplitMetrics(m).perClass?.[cls]?.[metricKey] ?? 0,
    }));
    const avg = vals.reduce((a, b) => a + b.val, 0) / Math.max(1, vals.length);
    const sortedVals = [...vals].sort((a, b) => b.val - a.val);
    const best = sortedVals[0];
    const worst = sortedVals[sortedVals.length - 1];
    return {
      cls,
      instances: distMap.get(cls)?.instances ?? null,
      vals,
      avg,
      best,
      spread: best.val - worst.val,
    };
  });

  if (state.classSort === 'difficulty') {
    classRows.sort((a, b) => a.avg - b.avg);
  }

  // Win count strip
  const wins = new Map(models.map((m) => [m.id, []]));
  classRows.forEach((row) => wins.get(row.best.model.id)?.push(row.cls));

  const winStrip = $('#class-win-strip');
  winStrip.innerHTML = models
    .map((m) => {
      const wonList = wins.get(m.id) || [];
      const col = modelColor(m.id, m.color);
      return `
        <div class="win-card">
          <div class="win-head">
            <span class="model-cell"><span class="dot" style="--dot-color:${col}"></span>${escapeHtml(m.shortName)}</span>
            <span class="win-count" style="color:${col}">${wonList.length}/${classes.length}</span>
          </div>
          <div class="win-classes">${wonList.length ? `Dẫn đầu: ${wonList.join(', ')}` : 'Chưa dẫn đầu lớp nào'}</div>
        </div>
      `;
    })
    .join('');
  applyCountFallbackClass(winStrip, models.length);

  // Legend
  $('#per-class-legend').innerHTML = models
    .map(
      (m) => `<span class="legend-item"><span class="dot" style="--dot-color:${modelColor(m.id, m.color)}"></span>${escapeHtml(m.shortName)}</span>`
    )
    .join('');

  // Grouped bar SVG across 9 classes
  const W = 1180, H = 320;
  const pad = { top: 20, right: 20, bottom: 44, left: 48 };
  const plotW = W - pad.left - pad.right;
  const plotH = H - pad.top - pad.bottom;

  const svg = svgEl('svg', {
    viewBox: `0 0 ${W} ${H}`,
    role: 'img',
    'aria-label': `Biểu đồ ${metricLabel} theo 9 lớp lỗi PCB trên ${models.length} mô hình`,
  });

  for (let tick = 0; tick <= 100; tick += 20) {
    const y = pad.top + plotH * (1 - tick / 100);
    svg.appendChild(svgEl('line', { x1: pad.left, y1: y, x2: W - pad.right, y2: y, class: 'chart-grid-line' }));
    svg.appendChild(svgEl('text', { x: pad.left - 8, y: y + 4, 'text-anchor': 'end', class: 'chart-axis-text' }, `${tick}%`));
  }

  const groupW = plotW / classRows.length;
  const widthRatio = models.length >= 6 ? 0.84 : models.length >= 4 ? 0.76 : models.length === 3 ? 0.68 : 0.56;
  const innerW = groupW * widthRatio;
  const barGap = models.length >= 6 ? 1.6 : 2.2;
  const barW = Math.max(4, (innerW - barGap * (models.length - 1)) / models.length);

  classRows.forEach((row, gi) => {
    const gx = pad.left + gi * groupW + (groupW - innerW) / 2;
    svg.appendChild(
      svgEl('text', { x: pad.left + gi * groupW + groupW / 2, y: H - 17, 'text-anchor': 'middle', class: 'chart-label-text' }, row.cls)
    );
    if (row.instances !== null) {
      svg.appendChild(
        svgEl('text', { x: pad.left + gi * groupW + groupW / 2, y: H - 4, 'text-anchor': 'middle', class: 'chart-axis-text', opacity: 0.7 }, `n=${row.instances}`)
      );
    }

    row.vals.forEach((item, mi) => {
      const pct = item.val * 100;
      const barH = (pct / 100) * plotH;
      const bx = gx + mi * (barW + barGap);
      const by = pad.top + plotH - barH;

      const rect = svgEl('rect', {
        x: bx,
        y: by,
        width: barW,
        height: Math.max(1, barH),
        rx: models.length >= 6 ? 2.5 : 3,
        fill: modelColor(item.model.id, item.model.color),
        class: 'chart-bar',
      });

      rect.addEventListener('mouseenter', (e) => {
        const rowsHtml = row.vals
          .map((it) => {
            const isTop = it.model.id === row.best.model.id;
            const bold = it.model.id === item.model.id ? ' style="font-weight:800"' : '';
            return `<div class="tt-row"${bold}><span class="tt-key"><span class="dot" style="--dot-color:${modelColor(it.model.id, it.model.color)}"></span>${escapeHtml(it.model.shortName)}</span><span class="tt-val">${isTop ? '★ ' : ''}${fmtPct(it.val)}</span></div>`;
          })
          .join('');
        showTooltip(
          e,
          `<div class="tt-title">Lớp lỗi ${escapeHtml(row.cls)} · ${metricLabel} (${state.split.toUpperCase()})</div>${rowsHtml}`
        );
      });
      rect.addEventListener('mousemove', moveTooltip);
      rect.addEventListener('mouseleave', hideTooltip);
      svg.appendChild(rect);
    });
  });

  svg.appendChild(svgEl('line', { x1: pad.left, y1: pad.top + plotH, x2: W - pad.right, y2: pad.top + plotH, class: 'chart-axis-line' }));

  const stage = $('#chart-per-class');
  stage.innerHTML = '';
  stage.appendChild(svg);

  // Dynamic N x 9 Heatmap table header & rows
  $('#heatmap-thead').innerHTML = `
    <tr>
      <th scope="col">Lớp lỗi</th>
      <th scope="col" class="num">Mẫu Val</th>
      ${models
        .map(
          (m) =>
            `<th scope="col" class="num"><span class="th-model"><span class="dot" style="--dot-color:${modelColor(m.id, m.color)}"></span>${escapeHtml(m.shortName)}</span></th>`
        )
        .join('')}
      <th scope="col" class="num">Trung bình</th>
      <th scope="col" class="num">Chênh lệch</th>
      <th scope="col">Dẫn đầu</th>
    </tr>
  `;

  const allFlat = classRows.flatMap((r) => r.vals.map((v) => v.val));
  const minV = Math.min(...allFlat);
  const maxV = Math.max(...allFlat);

  $('#heatmap-tbody').innerHTML = classRows
    .map((row) => {
      const byId = new Map(row.vals.map((v) => [v.model.id, v.val]));
      const cellsHtml = models
        .map((m) => {
          const v = byId.get(m.id) ?? 0;
          const norm = maxV > minV ? (v - minV) / (maxV - minV) : 0.5;
          const alpha = (0.06 + norm * 0.28).toFixed(2);
          const isBest = row.best.model.id === m.id;
          return `<td class="num heat-cell" style="background:color-mix(in srgb, var(--accent) ${Math.round(alpha * 100)}%, transparent)">${isBest ? `<strong>★ ${fmtPct(v)}</strong>` : fmtPct(v)}</td>`;
        })
        .join('');
      const bestCol = modelColor(row.best.model.id, row.best.model.color);
      return `
        <tr>
          <td><span class="class-badge">${escapeHtml(row.cls)}</span></td>
          <td class="num">${row.instances ?? '—'}</td>
          ${cellsHtml}
          <td class="num">${fmtPct(row.avg)}</td>
          <td class="num">+${(row.spread * 100).toFixed(2)}%</td>
          <td><span class="model-cell"><span class="dot" style="--dot-color:${bestCol}"></span>${escapeHtml(row.best.model.shortName)}</span></td>
        </tr>
      `;
    })
    .join('');
}

/* ==================== 10. Training Convergence Curves (Mixed Epoch Lengths Safe) ==================== */
function renderTrainingControls() {
  const wrap = $('#training-toggles');
  wrap.innerHTML = state.data.models
    .map(
      (m) => `
      <button type="button" class="pill-toggle" data-train-model="${escapeHtml(m.id)}" aria-pressed="${!state.hiddenTraining.has(m.id)}">
        <span class="dot" style="--dot-color:${modelColor(m.id, m.color)}"></span>
        <span>${escapeHtml(m.shortName)}</span>
      </button>
    `
    )
    .join('');

  $$('[data-train-model]', wrap).forEach((btn) => {
    btn.addEventListener('click', () => {
      const id = btn.dataset.trainModel;
      if (state.hiddenTraining.has(id)) state.hiddenTraining.delete(id);
      else if (state.hiddenTraining.size < state.data.models.length - 1) state.hiddenTraining.add(id);
      btn.setAttribute('aria-pressed', String(!state.hiddenTraining.has(id)));
      renderTrainingChart();
    });
  });
}

function renderTrainingChart() {
  const models = state.data.models;
  const visible = models.filter((m) => !state.hiddenTraining.has(m.id) && Array.isArray(m.history) && m.history.length > 0);
  const key = state.curveKey;
  const count = models.length;
  const hasTorch = visible.some((m) => !m.isYolo);
  const hasYolo = visible.some((m) => m.isYolo);
  const partialModel = models.find((m) => m.checkpointNote || (m.history && m.history.length > 0 && m.history.length < 30));

  const titles = {
    valMap50_95: [
      `Đường cong hội tụ Val mAP@50:95 qua 30 Epoch (%) — ${count} mô hình`,
      hasTorch && hasYolo
        ? 'Mốc Epoch 11: StepLR ×0.1 Faster R-CNN tạo bước nhảy lớn · Mốc Epoch 21: Tắt Mosaic 4 ảnh trên họ YOLO (+3.7 đến +4.5 đ%)'
        : 'Mốc Epoch 21 (close_mosaic=10): tắt ghép Mosaic 4 ảnh giúp họ YOLO11 nhảy vọt độ chính xác định vị trong 10 epoch cuối',
    ],
    valMap50: [
      `Đường cong hội tụ Val mAP@50 qua 30 Epoch (%) — ${count} mô hình`,
      `Theo dõi đà tăng trưởng Val mAP@50 của ${count} mô hình theo từng epoch`,
    ],
    lossNorm: [
      'Đường cong suy giảm Training Loss (chuẩn hóa % so với Epoch 1)',
      'Chuẩn hóa theo Epoch 1 = 100% để so sánh tốc độ hội tụ giữa tổng loss Box+Cls+DFL của YOLO và hàm loss RPN+RoI của Faster R-CNN',
    ],
    time: [
      'Thời gian huấn luyện tích lũy theo từng Epoch (giờ)',
      'So sánh tốc độ hoàn thành mỗi epoch trên GPU Colab Tesla T4 15GB',
    ],
  };

  $('#training-chart-title').textContent = titles[key][0];
  $('#training-chart-sub').textContent = titles[key][1];

  const partialNote = partialModel
    ? ` Riêng <span class="mono">${escapeHtml(partialModel.shortName)}</span> hiện có lịch sử cục bộ <strong>Epoch 1–${partialModel.history.length}</strong> (${escapeHtml(partialModel.checkpointNote || 'EMA checkpoint')}) từ phần tải Google Drive tại máy.`
    : '';
  $('#training-method-note').innerHTML =
    `<strong>Lưu ý phương pháp đo:</strong> Trong quá trình huấn luyện theo từng epoch, nhánh <span class="mono">YOLO</span> ghi nhận chỉ số Val từ bộ đo gốc Ultralytics (<span class="mono">results.csv / train_results</span>), còn nhánh <span class="mono">Faster R-CNN</span> ghi nhận từ <span class="mono">TorchMetrics</span> (<span class="mono">history.jsonl</span>). Sau khi kết thúc huấn luyện, toàn bộ ${count} checkpoint (<span class="mono">best.pt</span>) đều được chấm lại bằng <strong>cùng một bộ đo chuẩn hóa COCO</strong> trên cả tập Val và Test (hiển thị ở Mục 01–03).${partialNote}`;

  const stage = $('#chart-training');
  if (!visible.length) {
    stage.innerHTML = '<div class="method-note">Chưa có lịch sử epoch cho lựa chọn hiện tại.</div>';
    return;
  }

  function extractVal(m, row) {
    if (key === 'valMap50_95') return (row.valMap50_95 ?? 0) * 100;
    if (key === 'valMap50') return (row.valMap50 ?? 0) * 100;
    if (key === 'time') return (row.elapsedSec ?? 0) / 3600;
    if (key === 'lossNorm') {
      const base = m.history[0]?.loss || 1;
      return ((row.loss ?? 0) / base) * 100;
    }
    return 0;
  }

  const allVals = visible.flatMap((m) => m.history.map((r) => extractVal(m, r)));
  const minRaw = Math.min(...allVals);
  const maxRaw = Math.max(...allVals);
  const yMin = key === 'time' ? 0 : Math.max(0, Math.floor(minRaw / 5) * 5 - 5);
  const yMax = Math.max(yMin + 1, Math.ceil(maxRaw / 5) * 5 + (key === 'time' ? 1 : 3));
  const allEpochs = models.flatMap((m) => (m.history || []).map((r) => Number(r.epoch)));
  const maxEpoch = Math.max(...allEpochs, 30);

  const W = 1100, H = 345;
  const pad = { top: 24, right: 26, bottom: 40, left: 54 };
  const plotW = W - pad.left - pad.right;
  const plotH = H - pad.top - pad.bottom;

  const mapX = (ep) => pad.left + ((ep - 1) / Math.max(1, maxEpoch - 1)) * plotW;
  const mapY = (v) => pad.top + plotH * (1 - (v - yMin) / Math.max(1e-6, yMax - yMin));

  const svg = svgEl('svg', { viewBox: `0 0 ${W} ${H}`, role: 'img', 'aria-label': titles[key][0] });

  const yTicks = 5;
  for (let i = 0; i <= yTicks; i++) {
    const val = yMin + ((yMax - yMin) * i) / yTicks;
    const y = mapY(val);
    svg.appendChild(svgEl('line', { x1: pad.left, y1: y, x2: W - pad.right, y2: y, class: 'chart-grid-line' }));
    const suffix = key === 'time' ? 'h' : '%';
    svg.appendChild(
      svgEl('text', { x: pad.left - 8, y: y + 4, 'text-anchor': 'end', class: 'chart-axis-text' }, `${val.toFixed(key === 'time' ? 1 : 0)}${suffix}`)
    );
  }

  for (const ep of [1, 5, 10, 15, 20, 25, 30]) {
    if (ep > maxEpoch) continue;
    const x = mapX(ep);
    svg.appendChild(svgEl('line', { x1: x, y1: pad.top, x2: x, y2: pad.top + plotH, class: 'chart-grid-line', opacity: 0.45 }));
    svg.appendChild(svgEl('text', { x, y: pad.top + plotH + 18, 'text-anchor': 'middle', class: 'chart-axis-text' }, `Ep ${ep}`));
  }

  if (key !== 'time') {
    const milestones = [];
    if (hasTorch) milestones.push({ ep: 11, label: 'Ep 11: StepLR ×0.1 (Faster R-CNN)' });
    if (hasYolo) milestones.push({ ep: 21, label: hasTorch ? 'Ep 21: Tắt Mosaic YOLO / LR ÷10' : 'Ep 21: Tắt Mosaic (close_mosaic=10)' });
    milestones.forEach((ms) => {
      if (ms.ep > maxEpoch) return;
      const mx = mapX(ms.ep);
      svg.appendChild(
        svgEl('line', {
          x1: mx,
          y1: pad.top,
          x2: mx,
          y2: pad.top + plotH,
          stroke: 'var(--accent-copper)',
          'stroke-width': 1.3,
          'stroke-dasharray': '4 4',
          opacity: 0.65,
        })
      );
      svg.appendChild(
        svgEl('text', { x: mx + 5, y: pad.top + 12, class: 'chart-axis-text', fill: 'var(--accent-copper)' }, ms.label)
      );
    });
  }

  visible.forEach((m) => {
    const sortedHist = [...m.history].sort((a, b) => Number(a.epoch) - Number(b.epoch));
    if (!sortedHist.length) return;
    const col = modelColor(m.id, m.color);
    const pts = sortedHist.map((r) => `${mapX(Number(r.epoch))},${mapY(extractVal(m, r))}`).join(' ');
    svg.appendChild(
      svgEl('polyline', {
        points: pts,
        fill: 'none',
        stroke: col,
        'stroke-width': 2.5,
        'stroke-linejoin': 'round',
        'stroke-linecap': 'round',
      })
    );

    const lastRow = sortedHist[sortedHist.length - 1];
    if (Number(lastRow.epoch) < maxEpoch) {
      svg.appendChild(
        svgEl('circle', {
          cx: mapX(Number(lastRow.epoch)),
          cy: mapY(extractVal(m, lastRow)),
          r: 4,
          fill: col,
          stroke: 'var(--surface)',
          'stroke-width': 1.8,
        })
      );
    }

    if ((key === 'valMap50_95' || key === 'valMap50') && m.bestValEpoch) {
      const bestRow = sortedHist.find((r) => Number(r.epoch) === Number(m.bestValEpoch));
      if (bestRow) {
        svg.appendChild(
          svgEl('circle', {
            cx: mapX(Number(bestRow.epoch)),
            cy: mapY(extractVal(m, bestRow)),
            r: 5,
            fill: 'var(--surface)',
            stroke: col,
            'stroke-width': 2.6,
          })
        );
      }
    }
  });

  svg.appendChild(svgEl('line', { x1: pad.left, y1: pad.top, x2: pad.left, y2: pad.top + plotH, class: 'chart-axis-line' }));
  svg.appendChild(svgEl('line', { x1: pad.left, y1: pad.top + plotH, x2: W - pad.right, y2: pad.top + plotH, class: 'chart-axis-line' }));

  // Interactive vertical crosshair & epoch-matched hover lookup
  const hoverLine = svgEl('line', {
    x1: pad.left,
    y1: pad.top,
    x2: pad.left,
    y2: pad.top + plotH,
    stroke: 'var(--ink-muted)',
    'stroke-width': 1.2,
    'stroke-dasharray': '3 3',
    opacity: 0,
  });
  svg.appendChild(hoverLine);

  const hoverDots = new Map();
  const historyByEpochMap = new Map();
  visible.forEach((m) => {
    const dot = svgEl('circle', {
      r: 4.5,
      fill: modelColor(m.id, m.color),
      stroke: 'var(--surface)',
      'stroke-width': 2,
      opacity: 0,
    });
    svg.appendChild(dot);
    hoverDots.set(m.id, dot);
    const epLookup = new Map();
    for (const r of m.history) epLookup.set(Number(r.epoch), r);
    historyByEpochMap.set(m.id, epLookup);
  });

  const overlay = svgEl('rect', {
    x: pad.left,
    y: pad.top,
    width: plotW,
    height: plotH,
    fill: 'transparent',
    style: 'cursor:crosshair',
  });

  overlay.addEventListener('mousemove', (e) => {
    const rect = svg.getBoundingClientRect();
    const relX = ((e.clientX - rect.left) / Math.max(1, rect.width)) * W;
    const epFloat = 1 + ((relX - pad.left) / plotW) * (maxEpoch - 1);
    const ep = Math.max(1, Math.min(maxEpoch, Math.round(epFloat)));
    const cx = mapX(ep);

    hoverLine.setAttribute('x1', cx);
    hoverLine.setAttribute('x2', cx);
    hoverLine.setAttribute('opacity', '1');

    const rowsHtml = visible
      .map((m) => {
        const epLookup = historyByEpochMap.get(m.id);
        const row = epLookup ? epLookup.get(ep) : undefined;
        const dot = hoverDots.get(m.id);
        const col = modelColor(m.id, m.color);

        if (!row) {
          dot.setAttribute('opacity', '0');
          const maxModelEp = Math.max(...m.history.map((r) => Number(r.epoch)));
          return `<div class="tt-row is-muted"><span class="tt-key"><span class="dot" style="--dot-color:${col}"></span>${escapeHtml(m.shortName)}</span><span class="tt-val">tới Ep ${maxModelEp}</span></div>`;
        }

        const val = extractVal(m, row);
        dot.setAttribute('cx', cx);
        dot.setAttribute('cy', mapY(val));
        dot.setAttribute('opacity', '1');

        let displayVal;
        if (key === 'time') displayVal = `${val.toFixed(2)}h (${fmtHours(row.elapsedSec)})`;
        else if (key === 'lossNorm') displayVal = `${val.toFixed(1)}% (raw ${(row.loss ?? 0).toFixed(3)})`;
        else displayVal = `${val.toFixed(2)}%`;

        return `<div class="tt-row"><span class="tt-key"><span class="dot" style="--dot-color:${col}"></span>${escapeHtml(m.shortName)}</span><span class="tt-val">${displayVal}</span></div>`;
      })
      .join('');

    showTooltip(e, `<div class="tt-title">Epoch ${ep} / ${maxEpoch}</div>${rowsHtml}`);
  });

  overlay.addEventListener('mouseleave', () => {
    hoverLine.setAttribute('opacity', '0');
    hoverDots.forEach((d) => d.setAttribute('opacity', '0'));
    hideTooltip();
  });

  svg.appendChild(overlay);

  stage.innerHTML = '';
  stage.appendChild(svg);
}

function renderConvergenceInsights() {
  const models = state.data.models;
  const insightTemplates = {
    yolo11m: (m) => ({
      tag: `YOLO11M · MEDIUM (${m.epochs}/30 EP EMA)`,
      title: `Vượt YOLO11s từ Epoch 15, đạt Val ${fmtPct(m.val.mAP50_95)}`,
      body: `Với 20.06M tham số (68.3 GFLOPs), YOLO11m khởi đầu chậm hơn trong pha Mosaic nhưng vượt YOLO11s từ Epoch 15 và bứt tốc mạnh ngay khi tắt Mosaic ở Epoch 21 (Test mAP@50:95 đạt ${fmtPct(m.test.mAP50_95)}${m.checkpointNote ? `, đánh giá từ ${shortCheckpointNote(m.checkpointNote)}` : ''}).`,
    }),
    yolo11s: (m) => ({
      tag: 'YOLO11S · ĐIỂM NGỌT PARETO',
      title: `Hội tụ liên tục tới Epoch ${m.bestValEpoch ?? 30} (${fmtHours(m.elapsedSec)})`,
      body: `Chỉ với 9.43M tham số (${fmtSize(m.checkpointMb)}) và ${fmtHours(m.elapsedSec)} huấn luyện, YOLO11s tăng +4.52 đ% trong 10 epoch close_mosaic cuối để đạt Val ${fmtPct(m.val.mAP50_95)} / Test ${fmtPct(m.test.mAP50_95)} — không hề có dấu hiệu overfitting.`,
    }),
    resnet50: (m) => ({
      tag: 'RESNET50-FPN · STEP DECAY',
      title: `Đạt đỉnh sớm ở Epoch ${m.bestValEpoch ?? 13} (${fmtPct(m.val.mAP50_95)})`,
      body: `Sau mốc giảm LR ×0.1 ở Epoch 11, Val mAP@50:95 nhảy vọt từ 42.98% lên 50.02% ở Epoch 13 (Test ${fmtPct(m.test.mAP50_95)}), nhưng tốn tới ${fmtHours(m.elapsedSec)} và checkpoint nặng ${fmtSize(m.checkpointMb)}.`,
    }),
    yolo11: (m) => ({
      tag: 'YOLO11N · SIÊU NHẸ EDGE',
      title: `Chỉ ${fmtSize(m.checkpointMb)} nhưng đạt Test ${fmtPct(m.test.mAP50_95)}`,
      body: `Với 2.59M tham số (6.5 GFLOPs), YOLO11n tăng đều qua mốc tắt Mosaic Epoch 21 đến Epoch ${m.bestValEpoch ?? 30}, phù hợp hoàn hảo cho thiết bị nhúng AOI giới hạn bộ nhớ.`,
    }),
    yolov8: (m) => ({
      tag: 'YOLOV8N · BASELINE NANO',
      title: `Ổn định (${fmtHours(m.elapsedSec)}, lệch Val–Test +${(m.valTestGap * 100).toFixed(2)}%)`,
      body: `Đạt đỉnh Val ở Epoch ${m.bestValEpoch ?? 28} (${fmtPct(m.val.mAP50_95)}) và Test ${fmtPct(m.test.mAP50_95)}, làm mốc chuẩn tin cậy để kiểm chứng mức cải tiến kiến trúc C3k2+C2PSA của họ YOLO11.`,
    }),
    mobilenet: (m) => ({
      tag: 'MOBILENETV3-FPN · BÃO HÒA',
      title: `Trần đặc trưng ở ${fmtPct(m.val.mAP50_95)} Val / ${fmtPct(m.test.mAP50_95)} Test`,
      body: `Dù dùng backbone nhẹ nhưng cơ chế hai giai đoạn RPN + RoI vẫn mất ${fmtHours(m.elapsedSec)} huấn luyện (${fmtSize(m.checkpointMb)}) và hạn chế độ nhạy trên các lỗi PCB vi mô dưới 15×15 px.`,
    }),
  };

  const cards = models.map((m) => {
    const fn = insightTemplates[m.id];
    if (fn) return fn(m);
    return {
      tag: `${m.shortName.toUpperCase()} · ${m.epochs} EPOCHS`,
      title: `Đỉnh Val ở Epoch ${m.bestValEpoch ?? m.epochs}`,
      body: `Đạt Val mAP@50:95 = ${fmtPct(m.val.mAP50_95)} và Test mAP@50:95 = ${fmtPct(m.test.mAP50_95)} trong ${fmtHours(m.elapsedSec)}.`,
    };
  });

  const grid = $('#convergence-insights');
  grid.innerHTML = cards
    .map(
      (c) => `
      <div class="mini-insight">
        <div class="mi-tag">${escapeHtml(c.tag)}</div>
        <h3 class="mi-title">${escapeHtml(c.title)}</h3>
        <p>${escapeHtml(c.body)}</p>
      </div>
    `
    )
    .join('');
  applyCountFallbackClass(grid, cards.length);
}

/* ==================== 11. Visual Artifacts Gallery (Multi-Model + Extra Batches) ==================== */
function artifactCardHtml(modelName, modelId, modelColorHex, label, filename, url, sourceRun = null) {
  if (!url) return '';
  const col = modelColor(modelId, modelColorHex);
  const runSuffix = sourceRun && hasMultipleSourceRuns() ? ` (${sourceRun})` : '';
  return `
    <figure class="artifact-figure">
      <button type="button" class="artifact-trigger" data-lightbox-src="${escapeHtml(url)}" data-lightbox-title="${escapeHtml(modelName + runSuffix)} — ${escapeHtml(label)}" data-lightbox-sub="${escapeHtml(filename)}">
        <img src="${escapeHtml(url)}" alt="${escapeHtml(modelName)} ${escapeHtml(label)}" loading="lazy">
      </button>
      <figcaption class="artifact-caption">
        <strong><span class="dot" style="--dot-color:${col};display:inline-block;margin-right:6px"></span>${escapeHtml(modelName + runSuffix)} · ${escapeHtml(label)}</strong>
        <span>${escapeHtml(filename)}</span>
      </figcaption>
    </figure>
  `;
}

function renderArtifactGroupBlock(title, filename, label, modelsList, emptyNote = null) {
  const cards = modelsList
    .filter((m) => m.artifacts && m.artifacts[filename])
    .map((m) => artifactCardHtml(m.shortName, m.id, m.color, label, filename, m.artifacts[filename], m.sourceRun));

  if (!cards.length) {
    return emptyNote
      ? `<div class="gallery-block"><h4 class="gallery-sub-title">${escapeHtml(title)}</h4><div class="method-note">${emptyNote}</div></div>`
      : '';
  }
  return `
    <div class="gallery-block">
      <h4 class="gallery-sub-title">${escapeHtml(title)}</h4>
      <div class="gallery-auto-grid">${cards.join('')}</div>
    </div>
  `;
}

function renderArtifactsGallery() {
  const models = state.data.models;
  const yoloWithArtifacts = models.filter((m) => m.artifacts && Object.keys(m.artifacts).length > 0);
  const titleNames = yoloWithArtifacts.map((m) => m.shortName).join(' · ');
  $('#artifacts-section-title').textContent = titleNames
    ? `Đối chiếu Trực quan: ${titleNames}`
    : 'Đối chiếu Trực quan Biểu đồ & Dự đoán từ PCB_runs';

  // Tab 1: Confusion Matrices
  const cmHtml = [
    renderArtifactGroupBlock(
      'Ma trận nhầm lẫn chuẩn hóa theo lớp (Normalized Confusion Matrix)',
      'confusion_matrix_normalized.png',
      'Confusion Matrix (Normalized)',
      yoloWithArtifacts,
      'Chưa có tệp confusion_matrix_normalized.png trong thư mục cục bộ của đợt chạy này.'
    ),
    renderArtifactGroupBlock(
      'Ma trận nhầm lẫn theo số lượng thực tế (Raw Counts)',
      'confusion_matrix.png',
      'Confusion Matrix (Raw)',
      yoloWithArtifacts
    ),
  ]
    .filter(Boolean)
    .join('');
  $('#gallery-cm').innerHTML = cmHtml || '<div class="method-note">Chưa có ảnh ma trận nhầm lẫn cho đợt chạy này.</div>';

  // Tab 2: PR & F1 Curves
  const curvesHtml = [
    renderArtifactGroupBlock(
      'Đường cong F1 theo Ngưỡng Độ tin cậy (F1-Confidence Curve)',
      'BoxF1_curve.png',
      'Box F1 Curve',
      yoloWithArtifacts
    ),
    renderArtifactGroupBlock(
      'Đường cong Precision–Recall (PR Curve)',
      'BoxPR_curve.png',
      'Box PR Curve',
      yoloWithArtifacts
    ),
    renderArtifactGroupBlock(
      'Đường cong Precision (BoxP_curve.png)',
      'BoxP_curve.png',
      'Precision Curve',
      yoloWithArtifacts
    ),
    renderArtifactGroupBlock(
      'Đường cong Recall (BoxR_curve.png)',
      'BoxR_curve.png',
      'Recall Curve',
      yoloWithArtifacts
    ),
  ]
    .filter(Boolean)
    .join('');
  $('#gallery-curves').innerHTML = curvesHtml || '<div class="method-note">Chưa có ảnh đường cong PR/F1 cục bộ cho đợt chạy này.</div>';

  // Tab 3: Validation Batches GT vs Pred
  const valBlocks = [1, 0, 2]
    .map((idx) => {
      const lblFile = `val_batch${idx}_labels.jpg`;
      const predFile = `val_batch${idx}_pred.jpg`;
      const gtOwner = yoloWithArtifacts.find((m) => m.artifacts?.[lblFile]);
      const predModels = yoloWithArtifacts.filter((m) => m.artifacts?.[predFile]);
      if (!gtOwner && !predModels.length) return '';

      const cards = [];
      if (gtOwner) {
        cards.push(
          artifactCardHtml(
            'Ground Truth',
            'resnet50',
            null,
            `Val Batch ${idx} — Nhãn thực tế`,
            lblFile,
            gtOwner.artifacts[lblFile],
            null
          )
        );
      }
      for (const pm of predModels) {
        cards.push(
          artifactCardHtml(
            pm.shortName,
            pm.id,
            pm.color,
            `Val Batch ${idx} — Dự đoán`,
            predFile,
            pm.artifacts[predFile],
            pm.sourceRun
          )
        );
      }
      return `
        <div class="gallery-block">
          <h4 class="gallery-sub-title">Validation Batch ${idx} — Đối chiếu Nhãn gốc (Ground Truth) vs Dự đoán (${predModels.map((m) => m.shortName).join(', ') || 'GT'})</h4>
          <div class="gallery-auto-grid">${cards.join('')}</div>
        </div>
      `;
    })
    .filter(Boolean)
    .join('');
  $('#gallery-val').innerHTML =
    valBlocks || '<div class="method-note">Chưa có ảnh dự đoán Validation Batch trong thư mục cục bộ.</div>';

  // Tab 4: Training Batches (Early Mosaic vs Final-10-Epoch close_mosaic)
  const closeMosaicCards = [];
  for (const m of yoloWithArtifacts) {
    for (const [fname, stepDesc] of [
      ['train_batch20520.jpg', 'Epoch 21 Step 0 — Tắt Mosaic (close_mosaic=10)'],
      ['train_batch20522.jpg', 'Epoch 21 Step 2 — Tắt Mosaic (close_mosaic=10)'],
    ]) {
      if (m.artifacts?.[fname]) {
        closeMosaicCards.push(artifactCardHtml(m.shortName, m.id, m.color, stepDesc, fname, m.artifacts[fname], m.sourceRun));
      }
    }
  }

  const earlyBatchCards = [];
  for (const fname of ['train_batch0.jpg', 'train_batch1.jpg', 'train_batch2.jpg']) {
    for (const m of yoloWithArtifacts) {
      if (m.artifacts?.[fname]) {
        earlyBatchCards.push(
          artifactCardHtml(m.shortName, m.id, m.color, `Epoch 1 (${fname.replace('.jpg', '')}) — Ghép 4 ảnh Mosaic`, fname, m.artifacts[fname], m.sourceRun)
        );
      }
    }
  }

  const batchesHtml = [
    closeMosaicCards.length
      ? `<div class="gallery-block">
           <h4 class="gallery-sub-title">Giai đoạn Tinh chỉnh 10 Epoch cuối (Epoch 21–30 · close_mosaic=10, ảnh đơn thực tế tại bước 20.520+)</h4>
           <div class="gallery-auto-grid">${closeMosaicCards.join('')}</div>
         </div>`
      : '',
    earlyBatchCards.length
      ? `<div class="gallery-block">
           <h4 class="gallery-sub-title">Giai đoạn Tăng cường Mosaic 20 Epoch đầu (Epoch 1–20 · ghép 4 ảnh PCB/ô, batch=8)</h4>
           <div class="gallery-auto-grid">${earlyBatchCards.join('')}</div>
         </div>`
      : '',
  ]
    .filter(Boolean)
    .join('');
  $('#gallery-batches').innerHTML =
    batchesHtml || '<div class="method-note">Chưa có ảnh mẫu batch huấn luyện cho lựa chọn hiện tại.</div>';

  // Tab 5: Summary & Label Distribution
  const labelOwner = yoloWithArtifacts.find((m) => m.artifacts?.['labels.jpg']);
  const summaryHtml = [
    renderArtifactGroupBlock(
      'Biểu đồ Tổng hợp Huấn luyện Ultralytics (results.png)',
      'results.png',
      'Training Results Summary',
      yoloWithArtifacts
    ),
    labelOwner
      ? `<div class="gallery-block">
           <h4 class="gallery-sub-title">Phân bố 9 Lớp lỗi & Tương quan Kích thước Bounding Box (labels.jpg — 16.184 nhãn Train)</h4>
           <div class="gallery-pair-grid">
             ${artifactCardHtml('Tập dữ liệu DsPCBSD+', labelOwner.id, labelOwner.color, 'Phân bố nhãn & kích thước box', 'labels.jpg', labelOwner.artifacts['labels.jpg'], null)}
             <div class="method-note" style="display:flex;align-items:center">
               <div>
                 <strong>Ghi chú nguồn tệp trực quan:</strong><br>
                 • Ở <span class="mono">run_02</span>, thư mục cục bộ là gói tải một phần (~1.99 GB) từ Google Drive nên giữ các tệp trực quan đại diện (<span class="mono">YOLO11s confusion_matrix_normalized.png</span>, <span class="mono">YOLO11m BoxF1_curve.png</span>, <span class="mono">val_batch1_pred.jpg</span>, <span class="mono">train_batch20520/20522.jpg</span>).<br>
                 • Hai mô hình <span class="mono">Faster R-CNN</span> ghi nhật ký định lượng (<span class="mono">history.jsonl, val/test_metrics.json</span>) được trực quan hóa đầy đủ ở Mục 01–04.
               </div>
             </div>
           </div>
         </div>`
      : '',
  ]
    .filter(Boolean)
    .join('');
  $('#gallery-summary').innerHTML = summaryHtml || '<div class="method-note">Chưa có ảnh tổng hợp cho lựa chọn hiện tại.</div>';

  $$('[data-lightbox-src]').forEach((btn) => {
    btn.addEventListener('click', () => {
      openLightbox(btn.dataset.lightboxSrc, btn.dataset.lightboxTitle, btn.dataset.lightboxSub);
    });
  });
}

/* ==================== 12. Technical Specs & Academic Findings ==================== */
function renderSpecsAndFindings() {
  const models = state.data.models;
  const showSourceRun = hasMultipleSourceRuns(models);

  $('#specs-thead').innerHTML = `
    <tr>
      <th scope="col">Thuộc tính</th>
      ${models
        .map(
          (m) => `
          <th scope="col">
            <span class="model-cell">
              <span class="dot" style="--dot-color:${modelColor(m.id, m.color)}"></span>
              <span>${escapeHtml(m.shortName)}</span>
              ${modelBadgesInlineHtml(m, { showSourceRun })}
            </span>
          </th>`
        )
        .join('')}
    </tr>
  `;

  const specRows = [
    ['Đợt chạy nguồn', ...models.map((m) => m.sourceRun || state.data.runName)],
    ['Nhóm kiến trúc', ...models.map((m) => m.family)],
    ['Cấu trúc chính', ...models.map((m) => m.architecture)],
    [
      'Số tham số',
      ...models.map((m) =>
        m.paramsExact ? `${m.paramsExact.toLocaleString('vi-VN')} (${m.paramsM}M)` : `~${m.paramsM}M`
      ),
    ],
    [
      'Chi phí tính toán',
      ...models.map((m) =>
        m.gflops ? `${m.gflops} GFLOPs${m.layers ? ` · ${m.layers} layers` : ''}` : 'Two-stage RPN + RoIAlign'
      ),
    ],
    ['Kích thước đầu vào', ...models.map((m) => m.inputSize || '640×640')],
    [
      'Batch size / Epochs',
      ...models.map((m) => `${m.batchSize ?? '—'} / ${m.epochs}${m.checkpointNote ? ' (EMA)' : ''}`),
    ],
    ['Optimizer & Lịch LR', ...models.map((m) => m.optimizer || '—')],
    [
      'Tổng thời gian train',
      ...models.map((m) => `${fmtHours(m.elapsedSec)} (${m.secPerEpoch}s/ep)`),
    ],
    ['Dung lượng best.pt', ...models.map((m) => fmtSize(m.checkpointMb))],
    [
      'Val mAP@50:95 / mAP@50',
      ...models.map((m) => `${fmtPct(m.val.mAP50_95)} / ${fmtPct(m.val.mAP50)}`),
    ],
    [
      'Test mAP@50:95 / mAP@50',
      ...models.map((m) => `${fmtPct(m.test.mAP50_95)} / ${fmtPct(m.test.mAP50)}`),
    ],
  ];

  $('#specs-tbody').innerHTML = specRows
    .map(
      (row) => `
      <tr>
        <td>${escapeHtml(row[0])}</td>
        ${row
          .slice(1)
          .map((val) => `<td class="mono">${escapeHtml(val)}</td>`)
          .join('')}
      </tr>
    `
    )
    .join('');

  // Dynamic data-driven academic findings adapting to 6-model, 4-model, or 2-model views
  const byTest = [...models].sort((a, b) => b.test.mAP50_95 - a.test.mAP50_95);
  const top1 = byTest[0];
  const top2 = byTest[1];
  const byId = new Map(models.map((m) => [m.id, m]));
  const y11m = byId.get('yolo11m');
  const y11s = byId.get('yolo11s');
  const y11n = byId.get('yolo11');
  const r50 = byId.get('resnet50');
  const mob = byId.get('mobilenet');

  const findings = [];

  if (y11s && y11m && r50) {
    const mBeatsR50 = y11m.test.mAP50_95 > r50.test.mAP50_95;
    const sGainVsR50 = ((y11s.test.mAP50_95 - r50.test.mAP50_95) * 100).toFixed(2);
    findings.push({
      badge: 'BƯỚC NHẢY HIỆU NĂNG TỪ RUN_02',
      title: `${top1.name} vươn lên dẫn đầu toàn bộ 6 mô hình trên tập Test (${fmtPct(top1.test.mAP50_95)})`,
      body: mBeatsR50
        ? `Việc mở rộng quy mô họ YOLO11 lên bản Small (${fmtPct(y11s.test.mAP50_95)}) và Medium (${fmtPct(y11m.test.mAP50_95)}) giúp cả hai vượt qua Faster R-CNN ResNet50-FPN (${fmtPct(r50.test.mAP50_95)}) trong khi nhẹ hơn từ ${(r50.checkpointMb / Math.max(1, y11m.checkpointMb)).toFixed(1)}× đến ${(r50.checkpointMb / Math.max(1, y11s.checkpointMb)).toFixed(1)}× và huấn luyện nhanh hơn tới ${(r50.elapsedSec / Math.max(1, y11s.elapsedSec)).toFixed(1)}×.`
        : `Hoàn tất đủ 30/30 epoch ở run_02, YOLO11s đạt Test mAP@50:95 = ${fmtPct(y11s.test.mAP50_95)} và mAP@50 = ${fmtPct(y11s.test.mAP50)} — vượt qua Faster R-CNN ResNet50-FPN (${fmtPct(r50.test.mAP50_95)}, +${sGainVsR50} đ%) trong khi nhẹ hơn ${(r50.checkpointMb / Math.max(1, y11s.checkpointMb)).toFixed(1)}× (${fmtSize(y11s.checkpointMb)} vs ${fmtSize(r50.checkpointMb)}) và huấn luyện nhanh hơn ${(r50.elapsedSec / Math.max(1, y11s.elapsedSec)).toFixed(1)}×. Riêng YOLO11m hiện đánh giá trên checkpoint cục bộ ${shortCheckpointNote(y11m.checkpointNote) || 'Ep 25/30 EMA'} (Val ${fmtPct(y11m.val.mAP50_95)}, Test ${fmtPct(y11m.test.mAP50_95)}, thiếu 5 epoch cuối 26–30 trên Google Drive).`,
    });
    findings.push({
      badge: 'KHUYẾN NGHỊ TRIỂN KHAI AOI CÔNG NGHIỆP',
      title: 'YOLO11s là "điểm ngọt" Pareto tối ưu giữa độ chính xác, tốc độ và dung lượng',
      body: `YOLO11s chỉ nặng ${fmtSize(y11s.checkpointMb)} (9.43M tham số, 21.7 GFLOPs) và mất ${fmtHours(y11s.elapsedSec)} huấn luyện 30 epoch, nhưng dẫn đầu cả Test mAP@50:95 (${fmtPct(y11s.test.mAP50_95)}) lẫn Test mAP@50 (${fmtPct(y11s.test.mAP50)}) — lý tưởng cho dây chuyền kiểm tra bo mạch thời gian thực.`,
    });
    const mBeatsS = y11m.test.mAP50_95 >= y11s.test.mAP50_95;
    const sGainVsN = y11n ? ((y11s.test.mAP50_95 - y11n.test.mAP50_95) * 100).toFixed(2) : '1.60';
    findings.push({
      badge: 'QUY LUẬT MỞ RỘNG QUY MÔ HỌ YOLO11 (N → S → M)',
      title: mBeatsS
        ? 'Tăng dung lượng C3k2 + C2PSA cải thiện nhất quán từ Nano lên Small & Medium'
        : 'YOLO11n → YOLO11s tăng +1.60 đ% Test; YOLO11m dẫn trước tại Ep 25 nhưng dừng sớm trước hội tụ cuối',
      body: mBeatsS
        ? `Trong cùng họ kiến trúc YOLO11 trên bộ DsPCBSD+: từ YOLO11n (${fmtPct(y11n?.test.mAP50_95)}, 2.59M) lên YOLO11s (${fmtPct(y11s.test.mAP50_95)}, 9.43M) và YOLO11m (${fmtPct(y11m.test.mAP50_95)}, 20.06M), độ chính xác định vị tăng nhất quán nhờ trường tiếp nhận giàu chi tiết hơn.`
        : `Khi hoàn tất đủ 30/30 epoch, nâng từ YOLO11n (${fmtPct(y11n?.test.mAP50_95)}, 2.59M) lên YOLO11s (${fmtPct(y11s.test.mAP50_95)}, 9.43M) giúp tăng +${sGainVsN} đ% Test mAP@50:95. Với YOLO11m (20.06M), tại cùng mốc Epoch 25 trong quá trình train mô hình đã vượt YOLO11s (50.46% vs 49.75% native Val; COCO Val đạt ${fmtPct(y11m.val.mAP50_95)} > YOLO11n ${fmtPct(y11n?.val.mAP50_95)}), còn Test thấp hơn (${fmtPct(y11m.test.mAP50_95)}) là do dừng ở ${shortCheckpointNote(y11m.checkpointNote) || 'Ep 25/30'} trước pha giảm LR tinh chỉnh cuối (Ep 26–30).`,
    });
  } else if (y11s && y11m) {
    const sLeadsTest = top1.id === 'yolo11s';
    const sGainVsN = y11n ? ((y11s.test.mAP50_95 - y11n.test.mAP50_95) * 100).toFixed(2) : '1.60';
    const nSummary = y11n
      ? `, vượt cả YOLO11n từ run_01 (${fmtPct(y11n.test.mAP50_95)}, +${sGainVsN} đ%)`
      : '';
    findings.push({
      badge: y11n ? 'ĐỐI CHIẾU 3 QUY MÔ HỌ YOLO11 (N · S · M)' : 'ĐỐI CHIẾU TRỰC TIẾP YOLO11S VS YOLO11M',
      title: sLeadsTest
        ? `YOLO11s (30/30 ep) dẫn đầu họ YOLO11 trên tập Test (${fmtPct(y11s.test.mAP50_95)} mAP@50:95 · ${fmtPct(y11s.test.mAP50)} mAP@50)`
        : `${top1.name} dẫn đầu độ chính xác Test (${fmtPct(top1.test.mAP50_95)}), trong khi YOLO11s & YOLO11n tối ưu tốc độ`,
      body: sLeadsTest
        ? `YOLO11s hoàn tất đủ 30/30 epoch chỉ trong ${fmtHours(y11s.elapsedSec)} (${fmtSize(y11s.checkpointMb)}) để đạt Test mAP@50:95 = ${fmtPct(y11s.test.mAP50_95)} (Val ${fmtPct(y11s.val.mAP50_95)})${nSummary} và vượt bản checkpoint cục bộ ${shortCheckpointNote(y11m.checkpointNote) || 'Ep 25/30 EMA'} của YOLO11m (${fmtSize(y11m.checkpointMb)}, Val ${fmtPct(y11m.val.mAP50_95)}, Test ${fmtPct(y11m.test.mAP50_95)}).`
        : `YOLO11m (${fmtSize(y11m.checkpointMb)}, 68.3 GFLOPs) dẫn đầu với Test mAP@50:95 = ${fmtPct(y11m.test.mAP50_95)}, theo sau là YOLO11s (${fmtPct(y11s.test.mAP50_95)}, ${fmtSize(y11s.checkpointMb)})${y11n ? ` và YOLO11n (${fmtPct(y11n.test.mAP50_95)}, ${fmtSize(y11n.checkpointMb)})` : ''}.`,
    });
    if (y11n) {
      const mBeatsS = y11m.test.mAP50_95 >= y11s.test.mAP50_95;
      findings.push({
        badge: 'QUY LUẬT MỞ RỘNG KIẾN TRÚC C3K2 + C2PSA',
        title: mBeatsS
          ? 'Độ chính xác tăng nhất quán theo quy mô tham số: Nano (2.59M) → Small (9.43M) → Medium (20.06M)'
          : 'Nâng Nano → Small tăng +1.60 đ% Test; bản Medium dẫn trước ở Ep 25 nhưng dừng trước hội tụ cuối',
        body: mBeatsS
          ? `Từ YOLO11n (${fmtPct(y11n.test.mAP50_95)}, 6.5 GFLOPs) lên YOLO11s (${fmtPct(y11s.test.mAP50_95)}, 21.7 GFLOPs) và YOLO11m (${fmtPct(y11m.test.mAP50_95)}, 68.3 GFLOPs), năng lực biểu diễn đặc trưng tăng giúp bắt chính xác hơn các lỗi PCB vi mô.`
          : `Ở đủ 30/30 epoch, YOLO11s (9.43M, 21.7 GFLOPs) vượt rõ rệt YOLO11n (2.59M, 6.5 GFLOPs) cả trên Val (${fmtPct(y11n.val.mAP50_95)} → ${fmtPct(y11s.val.mAP50_95)}) lẫn Test (${fmtPct(y11n.test.mAP50_95)} → ${fmtPct(y11s.test.mAP50_95)}). Riêng YOLO11m (20.06M, 68.3 GFLOPs) tại Epoch 25 đã vượt YOLO11s trên native Val (50.46% vs 49.75%; COCO Val ${fmtPct(y11m.val.mAP50_95)} > YOLO11n ${fmtPct(y11n.val.mAP50_95)}), nhưng dừng ở ${shortCheckpointNote(y11m.checkpointNote) || 'Ep 25/30'} trước 5 epoch tinh chỉnh LR cuối.`,
      });
      findings.push({
        badge: 'PHÂN TẦNG TRIỂN KHAI: EDGE VS TRẠM GPU AOI',
        title: `YOLO11n siêu nhẹ (${fmtSize(y11n.checkpointMb)}) cho thiết bị nhúng · YOLO11s (${fmtSize(y11s.checkpointMb)}) cho dây chuyền chuẩn`,
        body: `YOLO11n nhẹ hơn YOLO11s ${(y11s.checkpointMb / Math.max(0.1, y11n.checkpointMb)).toFixed(1)}× và nhẹ hơn YOLO11m ${(y11m.checkpointMb / Math.max(0.1, y11n.checkpointMb)).toFixed(1)}× với chỉ 6.5 GFLOPs nhưng vẫn đạt ${fmtPct(y11n.test.mAP50_95)} Test mAP@50:95 — tối ưu cho thiết bị Edge hạn chế tài nguyên; trong khi YOLO11s đạt điểm ngọt hiệu năng/chi phí cao nhất cho trạm AOI công nghiệp.`,
      });
    }
    findings.push({
      badge: 'HIỆU QUẢ CỦA CLOSE_MOSAIC=10 Ở EPOCH 21',
      title: 'Tắt ghép Mosaic 4 ảnh trong 10 epoch cuối giúp nhảy vọt +3.5 đến +4.5 đ% mAP trên toàn họ YOLO11',
      body: `Khi chuyển từ ảnh ghép Mosaic sang ảnh bo mạch đơn từ bước 20.520 (Epoch 21), cả 3 biến thể YOLO11 (n / s / m) đều giảm nhanh cls_loss và tinh chỉnh chính xác khung bao cho khuyết tật nhỏ, hạn chế báo động giả trên nền đồng.`,
    });
  } else {
    findings.push({
      badge: 'DẪN ĐẦU ĐỢT CHẠY',
      title: `${top1.name} đạt độ chính xác cao nhất (${fmtPct(top1.test.mAP50_95)} Test mAP@50:95)`,
      body: top2
        ? `${top1.name} dẫn đầu với Test mAP@50:95 = ${fmtPct(top1.test.mAP50_95)} và mAP@50 = ${fmtPct(top1.test.mAP50)}, xếp trên ${top2.name} (${fmtPct(top2.test.mAP50_95)}).`
        : `Đạt Test mAP@50:95 = ${fmtPct(top1.test.mAP50_95)}.`,
    });
    if (y11n && r50) {
      findings.push({
        badge: 'TRIỂN KHAI THIẾT BỊ NHÚNG EDGE',
        title: `YOLO11n nhẹ hơn ${(r50.checkpointMb / y11n.checkpointMb).toFixed(0)}× so với ResNet50-FPN`,
        body: `YOLO11n chỉ nặng ${fmtSize(y11n.checkpointMb)} nhưng đạt Test mAP@50:95 = ${fmtPct(y11n.test.mAP50_95)}, phù hợp khi tài nguyên phần cứng hạn chế.`,
      });
    }
  }

  if (mob) {
    findings.push({
      badge: 'SO SÁNH NHÁNH ONE-STAGE VS TWO-STAGE',
      title: 'Họ YOLO11 vượt trội hoàn toàn Faster R-CNN MobileNetV3-FPN trên biên Pareto',
      body: `Faster R-CNN MobileNetV3-FPN tốn ${fmtHours(mob.elapsedSec)} và ${fmtSize(mob.checkpointMb)} nhưng chỉ đạt Test mAP@50:95 = ${fmtPct(mob.test.mAP50_95)}, chứng tỏ kiến trúc One-Stage C3k2 + FPN/PAN đa tỉ lệ của YOLO phù hợp hơn hẳn với ảnh AOI vuông 226×226.`,
    });
  }

  findings.push({
    badge: 'PHÂN TÍCH ĐỘ KHÓ 9 LỚP LỖI PCB',
    title: 'HB & SH đạt độ chính xác rất cao, trong khi SP, MB, CS và CFO là nhóm thách thức',
    body: `Các lỗi có hình thái rõ nét như HB (Hole Breakout, F1 ~0.95) và SH (Short, Recall ~99%) đạt kết quả xuất sắc. Nhóm lỗi vi mô ở rìa mạch (SP, MB) và vết xước/dị vật bề mặt (CS, CFO) có độ phân tán kích thước lớn; đặt ngưỡng tin cậy suy luận quanh 0.37–0.40 giúp cân bằng F1 tối ưu (~0.81).`,
  });

  const fullModels = models.filter((m) => !m.checkpointNote && (m.epochs ?? 30) >= 30);
  const fullMaxGap = fullModels.length
    ? Math.max(...fullModels.map((m) => Math.abs(m.valTestGap) * 100))
    : Math.max(...models.map((m) => Math.abs(m.valTestGap) * 100));
  const maxGap = Math.max(...models.map((m) => Math.abs(m.valTestGap) * 100));
  findings.push({
    badge: 'KIỂM CHỨNG ĐỘ TỔNG QUÁT HÓA VAL → TEST',
    title:
      fullModels.length && fullModels.length < models.length
        ? `Độ lệch |Val–Test| ≤ ${fullMaxGap.toFixed(2)} đ% ở cả ${fullModels.length} mô hình hoàn tất 30 epoch (tối đa ${maxGap.toFixed(2)} đ% gồm bản Ep 25)`
        : `Độ lệch |Val–Test| tối đa chỉ ${maxGap.toFixed(2)} đ% — không rò rỉ dữ liệu, không overfit`,
    body: `Nhờ khử trùng lặp mã băm pixel RGB SHA-256 và phân tầng đa nhãn cân bằng 9 lớp giữa tập Val (1.026 ảnh) và Test (1.025 ảnh), mọi mô hình đủ 30 epoch đều giữ khoảng cách Val–Test cực nhỏ (YOLO11s thậm chí đạt Test cao hơn Val +0.56 đ%).`,
  });

  $('#findings-grid').innerHTML = findings
    .slice(0, 6)
    .map(
      (f) => `
      <article class="finding-card">
        <span class="f-badge">${escapeHtml(f.badge)}</span>
        <h3>${escapeHtml(f.title)}</h3>
        <p>${escapeHtml(f.body)}</p>
      </article>
    `
    )
    .join('');
}

/* ==================== CSV Export ==================== */
function exportComparisonCsv() {
  if (!state.data) return;
  const header = [
    'model_id',
    'model_name',
    'source_run',
    'checkpoint_note',
    'family',
    'split',
    'mAP50_95',
    'mAP50',
    'mAP75',
    'mAR1',
    'mAR10',
    'mAR100',
    'val_test_gap_mAP50_95',
    'epochs',
    'elapsed_sec',
    'checkpoint_mb',
    ...state.data.dataset.classNames.map((c) => `class_${c}_mAP50_95`),
  ];

  const rows = state.data.models.map((m) => {
    const s = getSplitMetrics(m);
    return [
      m.id,
      `"${String(m.name).replaceAll('"', '""')}"`,
      m.sourceRun || state.data.runName,
      `"${String(m.checkpointNote ?? '').replaceAll('"', '""')}"`,
      `"${String(m.family).replaceAll('"', '""')}"`,
      state.split,
      s.mAP50_95.toFixed(6),
      s.mAP50.toFixed(6),
      s.mAP75.toFixed(6),
      s.mAR1.toFixed(6),
      s.mAR10.toFixed(6),
      s.mAR100.toFixed(6),
      m.valTestGap.toFixed(6),
      m.epochs,
      m.elapsedSec.toFixed(2),
      m.checkpointMb ?? '',
      ...state.data.dataset.classNames.map((c) => (s.perClass?.[c]?.mAP50_95 ?? 0).toFixed(6)),
    ].join(',');
  });

  const csvContent = '\uFEFF' + [header.join(','), ...rows].join('\n');
  const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = `pcb_${state.data.models.length}models_${state.data.runName}_${state.split}.csv`;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

/* ==================== Wire Global Controls ==================== */
function wireControls() {
  $$('[data-split]').forEach((btn) => {
    btn.addEventListener('click', () => {
      state.split = btn.dataset.split;
      $$('[data-split]').forEach((b) => {
        const active = b === btn;
        b.classList.toggle('is-active', active);
        b.setAttribute('aria-pressed', String(active));
      });
      renderHeaderAndEnv();
      renderModelCards();
      renderMetricsTable();
      renderDecisionMatrix();
      renderMetricsBarChart();
      renderParetoChart();
      renderRadarChart();
      renderPerClassSection();
    });
  });

  $('#run-selector').addEventListener('change', (e) => {
    loadRunData(e.target.value);
  });

  $('#btn-export-csv').addEventListener('click', exportComparisonCsv);

  $$('[data-pareto-x]').forEach((btn) => {
    btn.addEventListener('click', () => {
      state.paretoX = btn.dataset.paretoX;
      $$('[data-pareto-x]').forEach((b) => {
        const active = b === btn;
        b.classList.toggle('is-active', active);
        b.setAttribute('aria-pressed', String(active));
      });
      renderParetoChart();
    });
  });

  $$('[data-class-metric]').forEach((btn) => {
    btn.addEventListener('click', () => {
      state.classMetric = btn.dataset.classMetric;
      $$('[data-class-metric]').forEach((b) => {
        const active = b === btn;
        b.classList.toggle('is-active', active);
        b.setAttribute('aria-pressed', String(active));
      });
      renderPerClassSection();
    });
  });

  $$('[data-class-sort]').forEach((btn) => {
    btn.addEventListener('click', () => {
      state.classSort = btn.dataset.classSort;
      $$('[data-class-sort]').forEach((b) => {
        const active = b === btn;
        b.classList.toggle('is-active', active);
        b.setAttribute('aria-pressed', String(active));
      });
      renderPerClassSection();
    });
  });

  $$('[data-curve]').forEach((btn) => {
    btn.addEventListener('click', () => {
      state.curveKey = btn.dataset.curve;
      $$('[data-curve]').forEach((b) => {
        const active = b === btn;
        b.classList.toggle('is-active', active);
        b.setAttribute('aria-pressed', String(active));
      });
      renderTrainingChart();
    });
  });

  const sliderIds = [
    ['w-map', 'map'],
    ['w-mar', 'mar'],
    ['w-speed', 'speed'],
    ['w-size', 'size'],
  ];

  sliderIds.forEach(([id, key]) => {
    $(`#${id}`).addEventListener('input', (e) => {
      state.weights[key] = Number(e.target.value);
      $$('.preset-btn').forEach((b) => b.classList.remove('is-active'));
      renderDecisionMatrix();
    });
  });

  $$('.preset-btn').forEach((btn) => {
    btn.addEventListener('click', () => {
      const preset = WEIGHT_PRESETS[btn.dataset.preset];
      if (!preset) return;
      state.weights = { ...preset };
      $('#w-map').value = preset.map;
      $('#w-mar').value = preset.mar;
      $('#w-speed').value = preset.speed;
      $('#w-size').value = preset.size;
      $$('.preset-btn').forEach((b) => b.classList.toggle('is-active', b === btn));
      renderDecisionMatrix();
    });
  });
}

/* ==================== Bootstrap ==================== */
document.addEventListener('DOMContentLoaded', () => {
  initThemeToggle();
  initTabs();
  initLightbox();
  initSortableTable();
  wireControls();
  loadRunData();
});
