/**
 * Atomic UI Helpers, Formatters & Inline SVG Icons
 * Strict HTML escaping to protect against XSS in dynamically rendered content.
 */

const ESCAPE_MAP = {
  '&': '&amp;',
  '<': '&lt;',
  '>': '&gt;',
  '"': '&quot;',
  "'": '&#39;',
};

export function escapeHtml(value) {
  if (value === null || value === undefined) {
    return '';
  }
  return String(value).replace(/[&<>"']/g, (ch) => ESCAPE_MAP[ch]);
}

export function formatDuration(totalSeconds) {
  const safe = Math.max(0, Number(totalSeconds) || 0);
  const hours = Math.floor(safe / 3600);
  const minutes = Math.floor((safe % 3600) / 60);
  const seconds = safe % 60;
  const pad = (n) => String(n).padStart(2, '0');
  if (hours > 0) {
    return `${pad(hours)}:${pad(minutes)}:${pad(seconds)}`;
  }
  return `${pad(minutes)}:${pad(seconds)}`;
}

export function formatDateTime(isoString) {
  if (!isoString) {
    return '-';
  }
  const date = new Date(isoString);
  if (Number.isNaN(date.getTime())) {
    return escapeHtml(isoString);
  }
  return new Intl.DateTimeFormat('id-ID', {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  }).format(date);
}

const CATEGORY_BADGE_MAP = {
  SIMULASI: { cls: 'badge-simulasi', label: 'Simulasi CAT' },
  TWK: { cls: 'badge-twk', label: 'TWK' },
  TIU: { cls: 'badge-tiu', label: 'TIU' },
  TKP: { cls: 'badge-tkp', label: 'TKP' },
};

export function renderCategoryBadge(category) {
  const meta = CATEGORY_BADGE_MAP[category] || { cls: 'badge-neutral', label: category || 'SKD' };
  return `<span class="badge ${meta.cls}">${escapeHtml(meta.label)}</span>`;
}

export function renderPassBadge(passed) {
  if (passed === null || passed === undefined) {
    return '';
  }
  return passed
    ? '<span class="badge badge-pass">Lulus PG</span>'
    : '<span class="badge badge-fail">Belum Lulus PG</span>';
}

export function renderFolderIcon(category, questionCount) {
  const safeCat = escapeHtml(category || 'SKD');
  return `
    <div class="ui-sf" aria-hidden="true">
      <div class="ui-sf-icon">
        <div class="ui-sf-back"></div>
        <div class="ui-sf-doc ui-sf-doc-2"></div>
        <div class="ui-sf-doc ui-sf-doc-1"></div>
        <div class="ui-sf-front">
          <span class="ui-sf-code">${safeCat}</span>
          <span class="ui-sf-code">${escapeHtml(questionCount)}</span>
        </div>
      </div>
    </div>
  `;
}

export function getOptionText(item, letter) {
  const key = `option_${letter.toLowerCase()}`;
  return item[key] || '';
}

export function getOptionScore(optionScores, letter) {
  if (!optionScores) {
    return 0;
  }
  return Number(optionScores[letter.toLowerCase()] ?? 0);
}

export function iconSvg(name) {
  switch (name) {
    case 'layers':
      return '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polygon points="12 2 2 7 12 12 22 7 12 2"/><polyline points="2 17 12 22 22 17"/><polyline points="2 12 12 17 22 12"/></svg>';
    case 'check-circle':
      return '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><polyline points="22 4 12 14.01 9 11.01"/></svg>';
    case 'award':
      return '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="8" r="7"/><polyline points="8.21 13.89 7 23 12 20 17 23 15.79 13.88"/></svg>';
    case 'shield':
      return '<svg width="30" height="30" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><path d="m9 12 2 2 4-4"/></svg>';
    case 'chevron-down':
      return '<svg class="faq-chevron" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="6 9 12 15 18 9"/></svg>';
    case 'grid':
      return '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="3" width="7" height="7"/><rect x="14" y="3" width="7" height="7"/><rect x="14" y="14" width="7" height="7"/><rect x="3" y="14" width="7" height="7"/></svg>';
    case 'square':
      return '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="4" y="4" width="16" height="16" rx="2"/></svg>';
    default:
      return '';
  }
}
