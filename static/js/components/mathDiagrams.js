/**
 * Math & Series Visual Illustration Renderer
 * Renders crisp, educational light-mode SVG & structured diagrams from `visual_spec`.
 */

import { escapeHtml } from './atoms.js';

function renderSeriesArcsSvg(spec) {
  const nodes = Array.isArray(spec.nodes) ? spec.nodes : [];
  const targets = new Set(Array.isArray(spec.targets) ? spec.targets : []);
  const arcs = Array.isArray(spec.arcs) ? spec.arcs : [];
  if (nodes.length === 0) {
    return '';
  }

  const hasBottom = arcs.some((a) => a.lane === 'bottom');
  const stepX = nodes.length > 9 ? 66 : 74;
  const nodeW = nodes.length > 9 ? 50 : 56;
  const nodeH = 34;
  const padX = 24;
  const width = Math.max(360, padX * 2 + (nodes.length - 1) * stepX + nodeW);
  const nodeY = 66;
  const height = hasBottom ? 168 : 118;

  const centerX = (idx) => padX + idx * stepX + nodeW / 2;

  const arcsSvg = arcs.map((arc) => {
    const x1 = centerX(arc.from);
    const x2 = centerX(arc.to);
    if (Number.isNaN(x1) || Number.isNaN(x2)) {
      return '';
    }
    const isBottom = arc.lane === 'bottom';
    const color = isBottom ? '#0d9488' : '#2563eb';
    const yBase = isBottom ? nodeY + nodeH + 2 : nodeY - 2;
    const span = Math.abs(x2 - x1);
    const curveDrop = Math.min(46, Math.max(24, span * 0.28));
    const ctrlY = isBottom ? yBase + curveDrop : yBase - curveDrop;
    const midX = (x1 + x2) / 2;
    const labelY = isBottom ? yBase + curveDrop * 0.72 + 10 : yBase - curveDrop * 0.72 - 3;
    const label = escapeHtml(arc.label || '');
    const pillW = Math.max(28, label.length * 7 + 10);

    return `
      <g>
        <path
          d="M ${x1} ${yBase} Q ${midX} ${ctrlY} ${x2} ${yBase}"
          fill="none"
          stroke="${color}"
          stroke-width="1.8"
          marker-end="url(#${isBottom ? 'arrowTeal' : 'arrowBlue'})"
        />
        <rect
          x="${midX - pillW / 2}"
          y="${labelY - 11}"
          width="${pillW}"
          height="16"
          rx="4"
          fill="#ffffff"
          stroke="${color}"
          stroke-width="1"
        />
        <text
          x="${midX}"
          y="${labelY}"
          text-anchor="middle"
          font-size="10.5"
          font-weight="700"
          font-family="ui-monospace, monospace"
          fill="${color}"
        >${label}</text>
      </g>
    `;
  }).join('');

  const nodesSvg = nodes.map((val, idx) => {
    const x = padX + idx * stepX;
    const isTarget = targets.has(idx);
    const fill = isTarget ? '#dcfce7' : '#f8fafc';
    const stroke = isTarget ? '#15803d' : '#cbd5e1';
    const textFill = isTarget ? '#15803d' : '#09090b';
    const text = escapeHtml(val || '?');
    const fontSize = text.length > 5 ? '10.5' : '12.5';

    return `
      <g>
        <rect
          x="${x}"
          y="${nodeY}"
          width="${nodeW}"
          height="${nodeH}"
          rx="7"
          fill="${fill}"
          stroke="${stroke}"
          stroke-width="${isTarget ? '2' : '1.2'}"
        />
        <text
          x="${x + nodeW / 2}"
          y="${nodeY + 21}"
          text-anchor="middle"
          font-size="${fontSize}"
          font-weight="700"
          font-family="ui-monospace, monospace"
          fill="${textFill}"
        >${text}</text>
      </g>
    `;
  }).join('');

  return `
    <div class="math-svg-scroll">
      <svg class="math-svg" viewBox="0 0 ${width} ${height}" width="${width}" height="${height}" role="img" aria-label="${escapeHtml(spec.title || 'Ilustrasi Deret')}">
        <defs>
          <marker id="arrowBlue" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto-start-reverse">
            <path d="M 0 1 L 10 5 L 0 9 z" fill="#2563eb"/>
          </marker>
          <marker id="arrowTeal" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto-start-reverse">
            <path d="M 0 1 L 10 5 L 0 9 z" fill="#0d9488"/>
          </marker>
        </defs>
        ${arcsSvg}
        ${nodesSvg}
      </svg>
    </div>
  `;
}

function renderSeriesGroupsHtml(spec) {
  const groups = Array.isArray(spec.groups) ? spec.groups : [];
  if (groups.length === 0) {
    return '';
  }

  return `
    <div class="diagram-groups-wrap">
      ${groups.map((grp) => `
        <div class="diagram-group-box ${grp.isTarget ? 'is-target' : ''}">
          <div class="diagram-group-label">${escapeHtml(grp.label)}</div>
          <div class="diagram-group-items">
            ${(grp.items || []).map((item) => `
              <span class="diagram-chip ${grp.isTarget ? 'is-target' : ''}">${escapeHtml(item)}</span>
            `).join('')}
          </div>
        </div>
      `).join('')}
    </div>
  `;
}

function renderScaleStagesSvg(spec) {
  const stages = Array.isArray(spec.stages) ? spec.stages : [];
  if (stages.length === 0) {
    return '';
  }

  const colW = 135;
  const width = Math.max(420, stages.length * colW + 40);
  const height = 140;
  const maxBarH = 74;
  const baseY = 104;

  const itemsSvg = stages.map((st, idx) => {
    const cx = 30 + idx * colW + 52;
    const barW = Math.max(20, Math.round(40 * Math.max(0.35, Number(st.ratio) || 0.5)));
    const barH = Math.max(18, Math.round(maxBarH * Math.max(0.22, Number(st.ratio) || 0.5)));
    const y = baseY - barH;
    const fill = st.highlight ? '#dcfce7' : '#dbeafe';
    const stroke = st.highlight ? '#15803d' : '#2563eb';
    const textFill = st.highlight ? '#15803d' : '#1e40af';

    const arrowSvg = idx < stages.length - 1
      ? `<text x="${cx + colW / 2}" y="${baseY - 28}" text-anchor="middle" font-size="16" font-weight="700" fill="#64748b">→</text>`
      : '';

    return `
      <g>
        <rect x="${cx - barW / 2}" y="${y}" width="${barW}" height="${barH}" rx="4" fill="${fill}" stroke="${stroke}" stroke-width="1.6"/>
        <text x="${cx}" y="${baseY + 15}" text-anchor="middle" font-size="10.5" font-weight="700" fill="#475569">${escapeHtml(st.label)}</text>
        <text x="${cx}" y="${baseY + 30}" text-anchor="middle" font-size="11" font-weight="700" font-family="ui-monospace, monospace" fill="${textFill}">${escapeHtml(st.value)}</text>
        ${arrowSvg}
      </g>
    `;
  }).join('');

  return `
    <div class="math-svg-scroll">
      <svg class="math-svg" viewBox="0 0 ${width} ${height}" width="${width}" height="${height}" role="img" aria-label="${escapeHtml(spec.title || 'Ilustrasi Skala')}">
        <line x1="16" y1="${baseY}" x2="${width - 16}" y2="${baseY}" stroke="#cbd5e1" stroke-width="1.2"/>
        ${itemsSvg}
      </svg>
    </div>
  `;
}

function renderRectTransformSvg(spec) {
  const before = spec.before || {};
  const after = spec.after || {};
  return `
    <div class="math-svg-scroll">
      <svg class="math-svg" viewBox="0 0 480 128" width="480" height="128" role="img" aria-label="${escapeHtml(spec.title || 'Ilustrasi Persegi Panjang')}">
        <rect x="24" y="24" width="150" height="72" rx="6" fill="#eff6ff" stroke="#2563eb" stroke-width="1.6"/>
        <text x="99" y="16" text-anchor="middle" font-size="10.5" font-weight="700" fill="#475569">${escapeHtml(before.w || 'Awal')}</text>
        <text x="14" y="64" text-anchor="middle" font-size="10.5" font-weight="700" fill="#475569">${escapeHtml(before.h || '')}</text>
        <text x="99" y="64" text-anchor="middle" font-size="12" font-weight="800" font-family="ui-monospace, monospace" fill="#1d4ed8">${escapeHtml(before.area || '')}</text>

        <text x="224" y="65" text-anchor="middle" font-size="20" font-weight="700" fill="#64748b">→</text>

        <rect x="268" y="30" width="166" height="60" rx="6" fill="#dcfce7" stroke="#15803d" stroke-width="1.8"/>
        <text x="351" y="20" text-anchor="middle" font-size="10.5" font-weight="700" fill="#15803d">${escapeHtml(after.w || 'Setelah')}</text>
        <text x="258" y="64" text-anchor="end" font-size="10" font-weight="700" fill="#15803d">${escapeHtml(after.h || '')}</text>
        <text x="351" y="64" text-anchor="middle" font-size="12" font-weight="800" font-family="ui-monospace, monospace" fill="#15803d">${escapeHtml(after.area || '')}</text>
      </svg>
    </div>
  `;
}

function renderOrderLineSvg(spec) {
  const fromTop = Number(spec.fromTop) || 1;
  const fromBottom = Number(spec.fromBottom) || 1;
  const total = Number(spec.total) || 1;
  return `
    <div class="math-svg-scroll">
      <svg class="math-svg" viewBox="0 0 480 116" width="480" height="116" role="img" aria-label="${escapeHtml(spec.title || 'Ilustrasi Urutan')}">
        <rect x="24" y="20" width="220" height="24" rx="5" fill="#dbeafe" stroke="#2563eb" stroke-width="1.3"/>
        <text x="134" y="36" text-anchor="middle" font-size="11" font-weight="700" fill="#1d4ed8">Dari atas: ke-${escapeHtml(fromTop)} (${escapeHtml(fromTop)} orang)</text>

        <rect x="200" y="52" width="256" height="24" rx="5" fill="#ccfbf1" stroke="#0d9488" stroke-width="1.3"/>
        <text x="328" y="68" text-anchor="middle" font-size="11" font-weight="700" fill="#0f766e">Dari bawah: ke-${escapeHtml(fromBottom)} (${escapeHtml(fromBottom)} orang)</text>

        <rect x="200" y="16" width="44" height="64" rx="5" fill="rgba(21,128,61,0.14)" stroke="#15803d" stroke-width="1.8" stroke-dasharray="3,2"/>
        <text x="222" y="98" text-anchor="middle" font-size="10.5" font-weight="700" fill="#15803d">Irisan 1 orang (-1) → Total = ${escapeHtml(total)}</text>
      </svg>
    </div>
  `;
}

function renderProportionBarsHtml(spec) {
  const items = Array.isArray(spec.items) ? spec.items : [];
  if (items.length === 0) {
    return '';
  }
  const bars = items.map((item) => {
    const pct = Math.max(8, Math.min(100, Number(item.pct) || 50));
    return `
      <div class="diagram-bar-row">
        <div class="diagram-bar-head">
          <span>${escapeHtml(item.label)}</span>
          <span class="mono">${escapeHtml(item.value)}</span>
        </div>
        <div class="diagram-bar-track">
          <div class="diagram-bar-fill ${item.highlight ? 'is-highlight' : ''}" style="width: ${pct}%;"></div>
        </div>
      </div>
    `;
  }).join('');

  const summary = spec.summary
    ? `<div class="diagram-note">${escapeHtml(spec.summary)}</div>`
    : '';

  return `<div class="diagram-bars-wrap">${bars}${summary}</div>`;
}

function renderPipelineStepsHtml(spec) {
  const blocks = Array.isArray(spec.blocks) ? spec.blocks : [];
  if (blocks.length === 0) {
    return '';
  }
  return `
    <div class="diagram-pipeline">
      ${blocks.map((b, idx) => `
        <div class="diagram-step-box ${b.highlight ? 'is-highlight' : ''}">
          <div class="diagram-step-label">${escapeHtml(b.label)}</div>
          <div class="diagram-step-val mono">${escapeHtml(b.val)}</div>
        </div>
        ${idx < blocks.length - 1 ? '<span class="diagram-step-arrow" aria-hidden="true">→</span>' : ''}
      `).join('')}
    </div>
  `;
}

function renderNumberLineSvg(spec) {
  const val = Number(spec.value ?? 0);
  const op = String(spec.op || '<');
  const isLeft = op === '<' || op === '≤' || op === '<=';
  const isClosed = op === '≤' || op === '≥' || op === '<=' || op === '>=';
  const ticks = [val - 2, val - 1, val, val + 1, val + 2];
  const width = 460;
  const height = 104;
  const yAxis = 56;
  const xStart = 44;
  const xEnd = 416;
  const centerX = 230;

  const shadeX1 = isLeft ? xStart + 6 : centerX;
  const shadeX2 = isLeft ? centerX : xEnd - 6;

  const ticksSvg = ticks.map((t, idx) => {
    const x = 90 + idx * 70;
    const isTarget = idx === 2;
    return `
      <line x1="${x}" y1="${yAxis - 6}" x2="${x}" y2="${yAxis + 6}" stroke="${isTarget ? '#15803d' : '#94a3b8'}" stroke-width="${isTarget ? '2' : '1.2'}"/>
      <text x="${x}" y="${yAxis + 24}" text-anchor="middle" font-size="11.5" font-weight="${isTarget ? '800' : '600'}" font-family="ui-monospace, monospace" fill="${isTarget ? '#15803d' : '#475569'}">${escapeHtml(t)}</text>
    `;
  }).join('');

  const arrowPath = isLeft
    ? `M ${centerX} ${yAxis - 18} L ${xStart + 14} ${yAxis - 18}`
    : `M ${centerX} ${yAxis - 18} L ${xEnd - 14} ${yAxis - 18}`;

  return `
    <div class="math-svg-scroll">
      <svg class="math-svg" viewBox="0 0 ${width} ${height}" width="${width}" height="${height}" role="img" aria-label="${escapeHtml(spec.title || 'Garis Bilangan')}">
        <defs>
          <marker id="nlArrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto">
            <path d="M 0 1 L 10 5 L 0 9 z" fill="#15803d"/>
          </marker>
        </defs>
        <rect x="${shadeX1}" y="${yAxis - 24}" width="${Math.max(10, shadeX2 - shadeX1)}" height="24" rx="4" fill="rgba(21,128,61,0.12)"/>
        <line x1="${xStart}" y1="${yAxis}" x2="${xEnd}" y2="${yAxis}" stroke="#64748b" stroke-width="1.6"/>
        ${ticksSvg}
        <path d="${arrowPath}" stroke="#15803d" stroke-width="2.4" fill="none" marker-end="url(#nlArrow)"/>
        <circle cx="${centerX}" cy="${yAxis - 18}" r="5.5" fill="${isClosed ? '#15803d' : '#ffffff'}" stroke="#15803d" stroke-width="2.2"/>
        <text x="${centerX}" y="20" text-anchor="middle" font-size="12" font-weight="800" font-family="ui-monospace, monospace" fill="#15803d">Daerah Penyelesaian: ${escapeHtml(spec.label || `x ${op} ${val}`)}</text>
      </svg>
    </div>
  `;
}

export function renderMathVisual(spec) {
  if (!spec || typeof spec !== 'object' || !spec.type) {
    return '';
  }

  let inner = '';
  switch (spec.type) {
    case 'series_arcs':
      inner = renderSeriesArcsSvg(spec);
      break;
    case 'series_groups':
      inner = renderSeriesGroupsHtml(spec);
      break;
    case 'scale_stages':
      inner = renderScaleStagesSvg(spec);
      break;
    case 'rect_transform':
      inner = renderRectTransformSvg(spec);
      break;
    case 'order_line':
      inner = renderOrderLineSvg(spec);
      break;
    case 'proportion_bars':
      inner = renderProportionBarsHtml(spec);
      break;
    case 'pipeline_steps':
      inner = renderPipelineStepsHtml(spec);
      break;
    case 'number_line':
      inner = renderNumberLineSvg(spec);
      break;
    default:
      return '';
  }

  if (!inner) {
    return '';
  }

  return `
    <div class="math-diagram-card">
      <div class="math-diagram-title">${escapeHtml(spec.title || 'Ilustrasi Penyelesaian')}</div>
      ${inner}
    </div>
  `;
}
