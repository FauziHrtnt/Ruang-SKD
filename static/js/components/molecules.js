/**
 * Molecular UI Components (Onlook Dark Glass Edition)
 */

import {
  escapeHtml,
  formatDateTime,
  formatDuration,
  getOptionScore,
  getOptionText,
  renderCategoryBadge,
  renderFolderIcon,
  renderPassBadge,
} from './atoms.js';
import { renderMathVisual } from './mathDiagrams.js';

const LETTERS = ['A', 'B', 'C', 'D', 'E'];

export function renderPackageCard(pkg) {
  const bestLabel = pkg.best_score !== null && pkg.best_score !== undefined
    ? `Skor terbaik: ${pkg.best_score}`
    : 'Belum dikerjakan';

  const reviewBtnHtml = pkg.last_attempt_id
    ? `<button type="button" class="btn" style="margin-top: 0.5rem; width: 100%;" data-action="view-attempt" data-attempt-id="${escapeHtml(pkg.last_attempt_id)}">
        Lihat Pembahasan Terakhir
      </button>`
    : '';

  return `
    <article class="pkg-card" data-category="${escapeHtml(pkg.category)}">
      <div>
        <div class="folder-card-head">
          ${renderFolderIcon(pkg.category, pkg.question_count)}
          <div class="folder-meta-top">
            <div class="pkg-badges">
              ${renderCategoryBadge(pkg.category)}
              ${renderPassBadge(pkg.last_passed)}
            </div>
            <h3 class="pkg-title">${escapeHtml(pkg.title)}</h3>
            <p class="pkg-subtest">${escapeHtml(pkg.subtest)}</p>
          </div>
        </div>
        <p class="pkg-desc">${escapeHtml(pkg.description)}</p>
      </div>

      <div>
        <div class="pkg-specs">
          <span class="tabular-nums">${escapeHtml(pkg.duration_minutes)} Menit CAT</span>
          <span class="tabular-nums">${escapeHtml(bestLabel)}</span>
        </div>

        <div class="pkg-actions">
          <button type="button" class="btn btn-primary" data-action="start-cat" data-slug="${escapeHtml(pkg.slug)}">
            Simulasi CAT
          </button>
          <button type="button" class="btn" data-action="start-learn" data-slug="${escapeHtml(pkg.slug)}">
            Mode Belajar
          </button>
        </div>
        ${reviewBtnHtml}
      </div>
    </article>
  `;
}

export function renderQuestionPanel({
  question,
  index,
  total,
  mode,
  selectedOption,
  isDoubtful,
  checkResult,
  isChecking,
}) {
  const isTkp = question.category === 'TKP';

  const optionsHtml = LETTERS.map((letter) => {
    const text = getOptionText(question, letter);
    if (!text) {
      return '';
    }

    const classes = ['option-btn'];
    let scoreBadge = '';

    if (checkResult) {
      const scoreVal = getOptionScore(checkResult.option_scores, letter);
      if (isTkp) {
        if (scoreVal === 5) {
          classes.push('is-correct');
        } else if (letter === selectedOption) {
          classes.push('is-selected');
        }
        scoreBadge = `<span class="option-score-pill">${escapeHtml(scoreVal)} poin</span>`;
      } else if (letter === checkResult.correct_option) {
        classes.push('is-correct');
      } else if (letter === selectedOption && !checkResult.is_correct) {
        classes.push('is-wrong');
      }
    } else if (letter === selectedOption) {
      classes.push('is-selected');
    }

    return `
      <button type="button" class="${classes.join(' ')}" data-action="select-option" data-option="${letter}">
        <span class="option-letter">${letter}</span>
        <span class="option-text">${escapeHtml(text)}</span>
        ${scoreBadge}
      </button>
    `;
  }).join('');

  const passageHtml = question.passage_text
    ? `
      <div class="passage-box">
        <div class="passage-label">Wacana / Bacaan</div>
        <div>${escapeHtml(question.passage_text)}</div>
      </div>
    `
    : '';

  const checkExplanationHtml = checkResult
    ? renderExplanationBox(question, checkResult)
    : '';

  const checkButtonHtml = mode === 'learn'
    ? `
      <button type="button" class="btn btn-blue" data-action="check-answer" ${!selectedOption || isChecking ? 'disabled' : ''}>
        ${isChecking ? 'Memeriksa...' : 'Cek Jawaban & Pembahasan'}
      </button>
    `
    : '';

  return `
    <section class="question-panel" aria-label="Area Soal">
      <div class="question-meta">
        <div style="display: flex; align-items: center; gap: 0.5rem; flex-wrap: wrap;">
          <span class="question-num tabular-nums">Soal ${index + 1} dari ${total}</span>
          ${renderCategoryBadge(question.category)}
          <span class="badge badge-neutral">${escapeHtml(question.subtest)}</span>
        </div>
        ${mode === 'cat' ? `
          <button type="button" class="btn ${isDoubtful ? 'btn-warning' : ''}" data-action="toggle-doubtful">
            ${isDoubtful ? 'Ditandai Ragu-ragu' : 'Tandai Ragu-ragu'}
          </button>
        ` : ''}
      </div>

      ${passageHtml}
      <p class="question-text">${escapeHtml(question.question_text)}</p>

      <div class="options-list" role="radiogroup" aria-label="Pilihan jawaban">
        ${optionsHtml}
      </div>

      ${checkExplanationHtml}

      <div class="question-footer">
        <div class="question-footer-group">
          <button type="button" class="btn" data-action="prev-question" ${index === 0 ? 'disabled' : ''}>
            ← Sebelumnya
          </button>
          <button type="button" class="btn" data-action="next-question" ${index >= total - 1 ? 'disabled' : ''}>
            Berikutnya →
          </button>
        </div>

        <div class="question-footer-group">
          ${checkButtonHtml}
          <button type="button" class="btn btn-primary" data-action="open-submit-modal">
            Selesai &amp; Nilai
          </button>
        </div>
      </div>
    </section>
  `;
}

export function renderExplanationBox(question, result) {
  const isTkp = question.category === 'TKP';
  const boxClass = isTkp
    ? (result.score_earned >= 4 ? 'is-correct' : '')
    : (result.is_correct ? 'is-correct' : 'is-wrong');

  const statusText = isTkp
    ? `Skor TKP Anda: +${result.score_earned} poin (Nilai maksimal 5 pada opsi ${result.correct_option})`
    : (result.is_correct
      ? `Benar! (+${result.score_earned} poin · Kunci ${result.correct_option})`
      : `Kurang tepat (Kunci ${result.correct_option} · +0 poin)`);

  const tkpBar = isTkp
    ? `
      <div class="tkp-weights-bar">
        ${LETTERS.map((l) => {
          const pts = getOptionScore(result.option_scores, l);
          return `<span class="tkp-chip ${pts === 5 ? 'is-top' : ''}">${l}: ${pts}</span>`;
        }).join('')}
      </div>
    `
    : '';

  return `
    <div class="explanation-box ${boxClass}">
      <div class="explanation-head">${escapeHtml(statusText)}</div>
      <p class="explanation-body">${escapeHtml(result.explanation || 'Pembahasan belum tersedia untuk butir soal ini.')}</p>
      ${renderMathVisual(result.visual_spec)}
      ${tkpBar}
    </div>
  `;
}

export function renderNavigatorPanel({ questions, currentIndex, answers, answeredCount, doubtfulCount }) {
  const cellsHtml = questions.map((q, idx) => {
    const state = answers[q.id] || {};
    const classes = ['nav-cell'];
    if (state.is_doubtful) {
      classes.push('is-doubtful');
    } else if (state.selected_option) {
      classes.push('is-answered');
    }
    if (idx === currentIndex) {
      classes.push('is-current');
    }
    return `
      <button type="button" class="${classes.join(' ')}" data-action="jump-question" data-index="${idx}" aria-label="Soal ${idx + 1}">
        ${idx + 1}
      </button>
    `;
  }).join('');

  return `
    <aside class="nav-panel" aria-label="Navigasi Nomor Soal">
      <h3 class="nav-panel-title">Navigasi Soal</h3>
      <div class="nav-panel-meta tabular-nums">
        Terjawab ${answeredCount}/${questions.length} · Ragu ${doubtfulCount}
      </div>

      <div class="nav-grid">
        ${cellsHtml}
      </div>

      <div class="nav-legend">
        <span class="legend-item"><span class="legend-dot is-current"></span> Aktif</span>
        <span class="legend-item"><span class="legend-dot is-answered"></span> Terjawab</span>
        <span class="legend-item"><span class="legend-dot is-doubtful"></span> Ragu-ragu</span>
        <span class="legend-item"><span class="legend-dot"></span> Kosong</span>
      </div>

      <button type="button" class="btn btn-primary" style="width: 100%;" data-action="open-submit-modal">
        Kumpulkan Jawaban
      </button>
    </aside>
  `;
}

export function renderReviewCard(item) {
  const isTkp = item.category === 'TKP';
  const optionsHtml = LETTERS.map((letter) => {
    const text = getOptionText(item, letter);
    if (!text) {
      return '';
    }
    const classes = ['option-btn'];
    if (letter === item.correct_option) {
      classes.push('is-correct');
    } else if (letter === item.selected_option && !item.is_correct) {
      classes.push('is-wrong');
    }

    const scoreVal = getOptionScore(item.option_scores, letter);
    const pill = isTkp
      ? `<span class="option-score-pill">${escapeHtml(scoreVal)} poin</span>`
      : '';

    const userTag = letter === item.selected_option
      ? `<span class="badge badge-neutral" style="margin-left: auto;">Jawaban Anda</span>`
      : '';

    return `
      <div class="${classes.join(' ')}" style="cursor: default;">
        <span class="option-letter">${letter}</span>
        <span class="option-text">${escapeHtml(text)}</span>
        ${userTag}
        ${pill}
      </div>
    `;
  }).join('');

  const statusBadge = !item.selected_option
    ? '<span class="badge badge-neutral">Tidak Dijawab</span>'
    : isTkp
      ? `<span class="badge ${item.score_earned >= 4 ? 'badge-pass' : 'badge-neutral'}">+${item.score_earned} Poin TKP</span>`
      : item.is_correct
        ? '<span class="badge badge-pass">Benar (+5)</span>'
        : '<span class="badge badge-fail">Salah (0)</span>';

  return `
    <article class="review-item">
      <div class="question-meta">
        <div style="display: flex; align-items: center; gap: 0.5rem; flex-wrap: wrap;">
          <span class="question-num tabular-nums">No. ${escapeHtml(item.question_number)}</span>
          ${renderCategoryBadge(item.category)}
          <span class="badge badge-neutral">${escapeHtml(item.subtest)}</span>
          ${item.is_doubtful ? '<span class="badge" style="background: var(--warning-soft); color: var(--warning);">Ragu-ragu</span>' : ''}
        </div>
        ${statusBadge}
      </div>

      ${item.passage_text ? `
        <div class="passage-box">
          <div class="passage-label">Wacana / Bacaan</div>
          <div>${escapeHtml(item.passage_text)}</div>
        </div>
      ` : ''}

      <p class="question-text">${escapeHtml(item.question_text)}</p>

      <div class="options-list">
        ${optionsHtml}
      </div>

      ${renderExplanationBox(item, item)}
    </article>
  `;
}

export function renderHistoryRow(attempt) {
  const modeLabel = attempt.mode === 'cat' ? 'Simulasi CAT' : 'Mode Belajar';
  return `
    <tr>
      <td>
        <div style="font-weight: 700;">${escapeHtml(attempt.package_title)}</div>
        <div style="font-size: 0.76rem; color: var(--text-muted); margin-top: 0.15rem;">
          ${escapeHtml(formatDateTime(attempt.finished_at))} · ${escapeHtml(modeLabel)}
        </div>
      </td>
      <td>${renderCategoryBadge(attempt.package_category)}</td>
      <td class="mono">${escapeHtml(attempt.total_score)} / ${escapeHtml(attempt.max_score)}</td>
      <td class="mono">${escapeHtml(attempt.correct_count)}/${escapeHtml(attempt.total_questions)}</td>
      <td class="mono">${escapeHtml(formatDuration(attempt.duration_seconds))}</td>
      <td>${renderPassBadge(attempt.passed_passing_grade)}</td>
      <td>
        <div style="display: flex; gap: 0.4rem; justify-content: flex-end;">
          <button type="button" class="btn" data-action="view-attempt" data-attempt-id="${escapeHtml(attempt.id)}">
            Pembahasan
          </button>
          <button type="button" class="btn btn-danger-ghost" data-action="delete-attempt" data-attempt-id="${escapeHtml(attempt.id)}" aria-label="Hapus riwayat ${escapeHtml(attempt.package_title)}">
            Hapus
          </button>
        </div>
      </td>
    </tr>
  `;
}
