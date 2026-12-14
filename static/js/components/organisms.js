/**
 * Organism Views (Onlook Dashboard, Catalog, Workspace, Review, History, Modal)
 */

import {
  escapeHtml,
  formatDateTime,
  formatDuration,
  iconSvg,
  renderCategoryBadge,
  renderPassBadge,
} from './atoms.js';
import {
  renderHistoryRow,
  renderNavigatorPanel,
  renderPackageCard,
  renderQuestionPanel,
  renderReviewCard,
} from './molecules.js';

const CATEGORY_TABS = [
  { key: 'ALL', label: 'Semua Paket' },
  { key: 'SIMULASI', label: 'Simulasi CAT' },
  { key: 'TWK', label: 'TWK' },
  { key: 'TIU', label: 'TIU' },
  { key: 'TKP', label: 'TKP' },
];

const REVIEW_FILTERS = [
  { key: 'ALL', label: 'Semua Soal' },
  { key: 'WRONG', label: 'Salah / Kurang' },
  { key: 'CORRECT', label: 'Benar' },
  { key: 'DOUBTFUL', label: 'Ragu-ragu' },
];

const FAQ_ITEMS = [
  {
    q: 'Bagaimana aturan penilaian resmi SKD CPNS di aplikasi ini?',
    a: 'Untuk TWK dan TIU, jawaban benar bernilai +5 dan salah/kosong bernilai 0. Untuk TKP, setiap opsi A–E memiliki bobot bertingkat 1 hingga 5 poin (tidak ada nilai 0 jika dijawab).',
  },
  {
    q: 'Berapa ambang batas Passing Grade untuk Simulasi CAT?',
    a: 'Paket Simulasi SKD menerapkan ambang batas resmi: TWK minimal 65, TIU minimal 80, dan TKP minimal 166. Ketiganya harus terpenuhi untuk dinyatakan Lulus PG.',
  },
  {
    q: 'Apa perbedaan Mode Simulasi CAT dan Mode Belajar?',
    a: 'Mode Simulasi CAT mensimulasikan ujian berbatas waktu dengan tombol Ragu-ragu serta menyembunyikan kunci hingga selesai. Mode Belajar tidak berpewaktu dan memiliki tombol "Cek Jawaban & Pembahasan" langsung di tiap soal.',
  },
  {
    q: 'Di mana riwayat pengerjaan dan nilai saya disimpan?',
    a: 'Seluruh sesi pengerjaan beserta detail jawaban disimpan otomatis di database SQLite lokal (data/cpns.db) pada komputer Anda—cepat, privat, dan bisa ditinjau ulang kapan saja.',
  },
];

function summarizeByCategory(packages) {
  const order = [
    { key: 'SIMULASI', title: 'Simulasi CAT', desc: 'Tryout SKD 100–110 Soal' },
    { key: 'TWK', title: 'TWK HOTS', desc: 'Nasionalisme, UUD, Pilar' },
    { key: 'TIU', title: 'TIU HOTS', desc: 'Verbal, Numerik, Figural' },
    { key: 'TKP', title: 'TKP HOTS', desc: 'Pelayanan & Profesionalisme' },
  ];

  return order.map((item) => {
    const matching = packages.filter((p) => p.category === item.key);
    const totalQuestions = matching.reduce((sum, p) => sum + Number(p.question_count || 0), 0);
    const totalAttempts = matching.reduce((sum, p) => sum + Number(p.attempt_count || 0), 0);
    return {
      ...item,
      packageCount: matching.length,
      questionCount: totalQuestions,
      attemptCount: totalAttempts,
      firstSlug: matching[0]?.slug || '',
    };
  });
}

function renderOnlookWindow({ packages, windowMode, selectedCat }) {
  const categories = summarizeByCategory(packages);
  const activeMeta = categories.find((c) => c.key === selectedCat) || categories[0];

  const bodyHtml = windowMode === 'grid'
    ? `
      <div class="window-grid">
        ${categories.map((cat) => {
          const isHighlight = cat.key === selectedCat;
          const isLive = cat.key === 'SIMULASI';
          return `
            <button
              type="button"
              class="cam-tile ${isHighlight ? 'is-highlight' : ''}"
              data-action="select-window-cat"
              data-category="${cat.key}"
            >
              <div class="cam-tile-top">
                <span class="tabular-nums">${cat.packageCount} Paket</span>
                <span>${cat.questionCount} Soal</span>
              </div>
              <div>
                <div class="cam-tile-name">
                  <span>${escapeHtml(cat.title)}</span>
                  ${isLive ? '<span class="live-dot" aria-hidden="true"></span>' : ''}
                </div>
                <div class="cam-tile-meta">${escapeHtml(cat.desc)}</div>
              </div>
            </button>
          `;
        }).join('')}
      </div>
    `
    : `
      <div class="window-detail">
        <div class="window-detail-top">
          <div style="display: flex; align-items: center; gap: 0.5rem;">
            ${renderCategoryBadge(activeMeta.key)}
            <span style="font-weight: 700; font-size: 0.95rem;">${escapeHtml(activeMeta.title)}</span>
          </div>
          <span class="live-badge">
            <span class="live-dot" aria-hidden="true"></span>
            <span>Siap</span>
          </span>
        </div>

        <p style="margin: 0; font-size: 0.84rem; color: var(--text-secondary);">
          ${escapeHtml(activeMeta.desc)} — tersedia lengkap dengan kunci jawaban dan pembahasan rinci.
        </p>

        <div class="window-metric-row">
          <div class="window-metric-box">
            <div class="window-metric-label">Jumlah Paket</div>
            <div class="window-metric-val tabular-nums">${activeMeta.packageCount}</div>
          </div>
          <div class="window-metric-box">
            <div class="window-metric-label">Total Butir</div>
            <div class="window-metric-val tabular-nums">${activeMeta.questionCount}</div>
          </div>
          <div class="window-metric-box">
            <div class="window-metric-label">Sesi Anda</div>
            <div class="window-metric-val tabular-nums">${activeMeta.attemptCount}</div>
          </div>
        </div>

        <div style="display: flex; gap: 0.6rem; flex-wrap: wrap;">
          ${activeMeta.firstSlug ? `
            <button type="button" class="btn btn-primary" style="flex: 1;" data-action="start-cat" data-slug="${escapeHtml(activeMeta.firstSlug)}">
              Mulai Simulasi
            </button>
          ` : ''}
          <button type="button" class="btn" style="flex: 1;" data-action="filter-and-scroll" data-filter="${activeMeta.key}">
            Lihat Daftar Paket
          </button>
        </div>
      </div>
    `;

  return `
    <div class="onlook-window">
      <div class="window-header">
        <div class="window-title-wrap">
          <span class="window-title">Paket SKD CPNS</span>
          <span class="window-count-pill tabular-nums">${packages.length}</span>
        </div>
        <div class="window-toggle-group" role="group" aria-label="Mode tampilan jendela">
          <button
            type="button"
            class="window-toggle-btn ${windowMode === 'grid' ? 'is-active' : ''}"
            data-action="set-window-mode"
            data-mode="grid"
            title="Tampilan Grid"
          >
            ${iconSvg('grid')}
          </button>
          <button
            type="button"
            class="window-toggle-btn ${windowMode === 'detail' ? 'is-active' : ''}"
            data-action="set-window-mode"
            data-mode="detail"
            title="Tampilan Detail"
          >
            ${iconSvg('square')}
          </button>
        </div>
      </div>
      ${bodyHtml}
    </div>
  `;
}

export function renderDashboardView({
  stats,
  packages,
  recentAttempts,
  activeFilter,
  searchQuery,
  windowMode,
  windowSelectedCat,
  openFaqIndex,
}) {
  const normalizedQuery = searchQuery.trim().toLowerCase();
  const filteredPackages = packages.filter((pkg) => {
    const matchCategory = activeFilter === 'ALL' || pkg.category === activeFilter;
    if (!matchCategory) {
      return false;
    }
    if (!normalizedQuery) {
      return true;
    }
    const haystack = `${pkg.title} ${pkg.subtest} ${pkg.description}`.toLowerCase();
    return haystack.includes(normalizedQuery);
  });

  const firstSimulasi = packages.find((p) => p.category === 'SIMULASI') || packages[0];

  const filterButtons = CATEGORY_TABS.map((tab) => {
    const count = tab.key === 'ALL'
      ? packages.length
      : packages.filter((p) => p.category === tab.key).length;
    return `
      <button
        type="button"
        class="filter-pill ${activeFilter === tab.key ? 'is-active' : ''}"
        data-action="set-catalog-filter"
        data-filter="${tab.key}"
      >
        <span>${escapeHtml(tab.label)}</span>
        <span class="tabular-nums" style="opacity: 0.65;">${count}</span>
      </button>
    `;
  }).join('');

  const cardsHtml = filteredPackages.length > 0
    ? filteredPackages.map(renderPackageCard).join('')
    : '<div class="empty-state" style="grid-column: 1 / -1;">Tidak ada paket soal yang cocok dengan pencarian Anda.</div>';

  const recentHtml = recentAttempts.length > 0
    ? `
      <div class="activity-list">
        ${recentAttempts.slice(0, 3).map((attempt) => `
          <div class="activity-item">
            <div style="min-width: 0;">
              <div class="activity-title">
                ${escapeHtml(attempt.package_title)}
              </div>
              <div class="activity-meta">
                ${escapeHtml(formatDateTime(attempt.finished_at))} · Skor <strong class="mono activity-score">${escapeHtml(attempt.total_score)}</strong>/${escapeHtml(attempt.max_score)}
              </div>
            </div>
            <div style="display: flex; align-items: center; gap: 0.45rem; flex-shrink: 0;">
              ${renderPassBadge(attempt.passed_passing_grade)}
              <button type="button" class="btn" style="min-height: 36px; padding: 0 0.75rem; font-size: 0.76rem;" data-action="view-attempt" data-attempt-id="${escapeHtml(attempt.id)}">
                Buka
              </button>
            </div>
          </div>
        `).join('')}
      </div>
    `
    : `
      <div class="empty-state" style="padding: 1.5rem 1rem;">
        Belum ada riwayat pengerjaan. Selesaikan satu paket Simulasi CAT atau Mode Belajar untuk melihat log skor di sini.
      </div>
    `;

  const faqHtml = FAQ_ITEMS.map((item, idx) => `
    <div class="faq-item ${openFaqIndex === idx ? 'is-open' : ''}">
      <button type="button" class="faq-trigger" data-action="toggle-faq" data-faq-index="${idx}">
        <span>${escapeHtml(item.q)}</span>
        ${iconSvg('chevron-down')}
      </button>
      <div class="faq-answer">${escapeHtml(item.a)}</div>
    </div>
  `).join('');

  return `
    <!-- 1. HERO DASHBOARD & INTERACTIVE WINDOW -->
    <section class="hero-section">
      <div class="hero-grid">
        <div>
          <div class="hero-kicker">
            <span class="live-dot" aria-hidden="true"></span>
            <span>Sistem CAT Lokal · ${escapeHtml(stats?.total_questions || 0)} Soal Terverifikasi</span>
          </div>
          <h1 class="hero-display">
            SKD CPNS dalam<br><span class="hero-display-muted">satu dashboard</span>
          </h1>
          <p class="hero-lead">
            Latih soal TWK, TIU, dan TKP asli secara offline dengan pewaktu CAT, kalkulasi Passing Grade otomatis, riwayat persisten, serta pembahasan rinci di setiap nomor.
          </p>

          <div class="hero-cta-row">
            ${firstSimulasi ? `
              <button type="button" class="btn-cta-dark" data-action="start-cat" data-slug="${escapeHtml(firstSimulasi.slug)}">
                Mulai Simulasi Cepat
              </button>
            ` : ''}
            <button type="button" class="btn-cta-light" data-action="scroll-to-bank">
              Jelajahi ${escapeHtml(stats?.total_packages || 25)} Paket Soal
            </button>
          </div>
        </div>

        <div>
          ${renderOnlookWindow({
            packages,
            windowMode,
            selectedCat: windowSelectedCat,
          })}
        </div>
      </div>

      <!-- Floating macOS App Dock -->
      <div class="dock-wrap">
        <nav class="macos-dock" aria-label="Dock Navigasi Cepat">
          <button type="button" class="dock-item is-active" data-action="go-dashboard">
            Dashboard
          </button>
          <button type="button" class="dock-item" data-action="scroll-to-bank">
            Bank Soal
          </button>
          ${firstSimulasi ? `
            <button type="button" class="dock-item" data-action="start-cat" data-slug="${escapeHtml(firstSimulasi.slug)}">
              Simulasi CAT
            </button>
          ` : ''}
          <button type="button" class="dock-item" data-action="go-history">
            Riwayat
          </button>
        </nav>
      </div>
    </section>

    <!-- 2. STATISTIK RINGKAS TRIAD -->
    <section class="section-band is-alt">
      <div class="section-inner">
        <div class="section-heading-center">
          <div class="section-kicker">Ringkasan Progres Belajar</div>
          <h2 class="section-title">Dirancang untuk fokus ujian.</h2>
          <p class="section-lead">
            Pantau kesiapan SKD Anda dari seluruh paket simulasi dan latihan HOTS yang telah tersimpan langsung di database lokal.
          </p>
        </div>

        <div class="triad-grid">
          <div class="triad-card">
            <div class="triad-icon-box">${iconSvg('layers')}</div>
            <div class="triad-stat tabular-nums">${escapeHtml(stats?.total_packages || 0)} Paket · ${escapeHtml(stats?.total_questions || 0)} Soal</div>
            <h3 class="triad-title">Bank Soal Terstruktur</h3>
            <p class="triad-desc">
              Mencakup 10 Simulasi SKD 2024 dan 15 paket HOTS TWK, TIU, serta TKP siap dikerjakan dalam Mode CAT maupun Belajar.
            </p>
          </div>

          <div class="triad-card">
            <div class="triad-icon-box">${iconSvg('check-circle')}</div>
            <div class="triad-stat tabular-nums">${escapeHtml(stats?.total_attempts || 0)} Sesi Selesai</div>
            <h3 class="triad-title">Evaluasi Passing Grade</h3>
            <p class="triad-desc">
              ${escapeHtml(stats?.passed_attempts || 0)} sesi telah memenuhi ambang batas nilai. Setiap butir soal langsung tersimpan ke riwayat pengerjaan.
            </p>
          </div>

          <div class="triad-card">
            <div class="triad-icon-box">${iconSvg('award')}</div>
            <div class="triad-stat tabular-nums">Skor ${escapeHtml(stats?.best_total_score || 0)}</div>
            <h3 class="triad-title">Performa &amp; Akurasi</h3>
            <p class="triad-desc">
              Rata-rata ketepatan jawaban Anda saat ini ${Number(stats?.average_accuracy_pct || 0).toFixed(1)}%. Tinjau kembali soal yang salah melalui halaman Pembahasan.
            </p>
          </div>
        </div>
      </div>
    </section>

    <!-- 3. ACTIVITY LOG & LOCAL PRIVACY SHIELD -->
    <section class="section-band is-deep">
      <div class="section-inner">
        <div class="benefits-grid">
          <article class="benefit-card">
            <div>
              ${recentHtml}
            </div>
            <div style="display: flex; align-items: flex-end; justify-content: space-between; gap: 1rem; flex-wrap: wrap;">
              <div>
                <h3 class="benefit-card-title">Log Aktivitas Terbaru</h3>
                <p class="benefit-card-desc">
                  Akses cepat ke hasil simulasi terakhir untuk meninjau skor TWK, TIU, TKP, dan pembahasan tiap nomor.
                </p>
              </div>
              <button type="button" class="btn" data-action="go-history">Semua Riwayat →</button>
            </div>
          </article>

          <article class="benefit-card">
            <div class="privacy-visual">
              <div class="privacy-ring-outer">
                <div class="privacy-ring-core">
                  ${iconSvg('shield')}
                </div>
              </div>
            </div>
            <div>
              <h3 class="benefit-card-title">Semua tetap di komputer Anda</h3>
              <p class="benefit-card-desc">
                Berjalan lokal di atas server Rust Axum dan SQLite. Tidak ada server eksternal atau pelacakan—latihan lebih cepat, responsif, dan privat.
              </p>
            </div>
          </article>
        </div>
      </div>
    </section>

    <!-- 4. BANK SOAL & KATALOG PAKET -->
    <section id="bankSoalSection" class="section-band">
      <div class="section-inner">
        <div style="margin-bottom: 1.75rem;">
          <div class="section-kicker">Katalog Paket Latihan</div>
          <h2 class="section-title" style="font-size: clamp(1.6rem, 3vw, 2.25rem);">Pilih Paket Simulasi atau Subtes</h2>
        </div>

        <div class="toolbar">
          <div class="filter-pills" role="tablist" aria-label="Filter kategori paket">
            ${filterButtons}
          </div>
          <div class="search-box">
            <span class="search-icon" aria-hidden="true">⌕</span>
            <input
              type="search"
              id="catalogSearchInput"
              class="search-input"
              placeholder="Cari judul paket atau subtes..."
              value="${escapeHtml(searchQuery)}"
              aria-label="Cari paket soal"
            >
          </div>
        </div>

        <div class="package-grid">
          ${cardsHtml}
        </div>
      </div>
    </section>

    <!-- 5. FAQ ACCORDION -->
    <section class="section-band is-alt">
      <div class="section-inner faq-layout">
        <div>
          <h2 style="margin: 0; font-size: clamp(1.6rem, 3vw, 2.15rem); font-weight: 800; line-height: 1.15; color: var(--text-primary);">
            Pertanyaan yang<br>sering diajukan.
          </h2>
          <p style="margin: 0.85rem 0 0; font-size: 0.9rem; color: var(--text-secondary); line-height: 1.6;">
            Panduan singkat seputar aturan penilaian CAT SKD CPNS, mode belajar, dan penyimpanan riwayat lokal.
          </p>
        </div>

        <div class="faq-list">
          ${faqHtml}
        </div>
      </div>
    </section>
  `;
}

export function renderWorkspaceView({ session }) {
  const { pkg, questions, currentIndex, mode, answers, checkResults, checkingQuestionId, remainingSeconds } = session;
  const question = questions[currentIndex];
  if (!question) {
    return `<div class="page-shell"><div class="empty-state">Soal tidak ditemukan pada paket ini.</div></div>`;
  }

  const answerState = answers[question.id] || { selected_option: null, is_doubtful: false };
  const answeredCount = Object.values(answers).filter((a) => Boolean(a.selected_option)).length;
  const doubtfulCount = Object.values(answers).filter((a) => Boolean(a.is_doubtful)).length;

  let timerClass = 'timer-box';
  if (mode === 'cat') {
    if (remainingSeconds <= 300) {
      timerClass += ' is-danger';
    } else if (remainingSeconds <= 900) {
      timerClass += ' is-warning';
    }
  }

  const timerLabel = mode === 'cat'
    ? `Sisa Waktu ${formatDuration(remainingSeconds)}`
    : `Mode Belajar · ${answeredCount}/${questions.length}`;

  return `
    <div class="page-shell">
      <div class="workspace-header">
        <div class="workspace-title-group">
          <button type="button" class="btn" data-action="exit-workspace">← Dashboard</button>
          <div>
            <h1 class="workspace-title">${escapeHtml(pkg.title)}</h1>
            <div class="workspace-subtitle">
              ${escapeHtml(pkg.subtest)} · ${mode === 'cat' ? 'Simulasi CAT Terjadwal' : 'Mode Belajar Interaktif'}
            </div>
          </div>
        </div>

        <div class="${timerClass}" id="workspaceTimer" aria-live="off">
          ${mode === 'cat' ? '<span class="live-dot" aria-hidden="true"></span>' : ''}
          <span>${escapeHtml(timerLabel)}</span>
        </div>
      </div>

      <div class="workspace-layout">
        ${renderQuestionPanel({
          question,
          index: currentIndex,
          total: questions.length,
          mode,
          selectedOption: answerState.selected_option,
          isDoubtful: answerState.is_doubtful,
          checkResult: checkResults[question.id] || null,
          isChecking: checkingQuestionId === question.id,
        })}

        ${renderNavigatorPanel({
          questions,
          currentIndex,
          answers,
          answeredCount,
          doubtfulCount,
        })}
      </div>
    </div>
  `;
}

export function renderReviewView({ detail, reviewFilter }) {
  const { attempt, package: pkg, answers } = detail;
  const isSimulasi = pkg.category === 'SIMULASI';

  const twkSub = isSimulasi ? `Ambang Batas ${pkg.passing_grade_twk}` : 'Subtes TWK';
  const tiuSub = isSimulasi ? `Ambang Batas ${pkg.passing_grade_tiu}` : 'Subtes TIU';
  const tkpSub = isSimulasi ? `Ambang Batas ${pkg.passing_grade_tkp}` : 'Subtes TKP';

  const filteredAnswers = answers.filter((item) => {
    if (reviewFilter === 'CORRECT') {
      return item.category === 'TKP' ? item.score_earned >= 4 : item.is_correct;
    }
    if (reviewFilter === 'WRONG') {
      return item.category === 'TKP' ? item.score_earned < 4 : !item.is_correct;
    }
    if (reviewFilter === 'DOUBTFUL') {
      return Boolean(item.is_doubtful);
    }
    return true;
  });

  const filterBtns = REVIEW_FILTERS.map((f) => `
    <button
      type="button"
      class="filter-pill ${reviewFilter === f.key ? 'is-active' : ''}"
      data-action="set-review-filter"
      data-filter="${f.key}"
    >
      ${escapeHtml(f.label)}
    </button>
  `).join('');

  const cardsHtml = filteredAnswers.length > 0
    ? filteredAnswers.map(renderReviewCard).join('')
    : '<div class="empty-state">Tidak ada soal pada kategori filter ini.</div>';

  return `
    <div class="page-shell">
      <section class="summary-card">
        <div class="summary-header">
          <div>
            <div style="display: flex; align-items: center; gap: 0.5rem; flex-wrap: wrap; margin-bottom: 0.45rem;">
              ${renderCategoryBadge(pkg.category)}
              ${renderPassBadge(attempt.passed_passing_grade)}
              <span class="badge badge-neutral">${attempt.mode === 'cat' ? 'Simulasi CAT' : 'Mode Belajar'}</span>
            </div>
            <h1 class="workspace-title" style="font-size: 1.4rem;">${escapeHtml(pkg.title)}</h1>
            <div class="workspace-subtitle">
              Selesai pada ${escapeHtml(formatDateTime(attempt.finished_at))} · Durasi ${escapeHtml(formatDuration(attempt.duration_seconds))}
            </div>
          </div>

          <div style="display: flex; gap: 0.5rem; flex-wrap: wrap;">
            <button type="button" class="btn" data-action="go-dashboard">← Dashboard</button>
            <button type="button" class="btn" data-action="go-history">Semua Riwayat</button>
            <button type="button" class="btn btn-primary" data-action="retry-package" data-slug="${escapeHtml(pkg.slug)}" data-mode="${escapeHtml(attempt.mode)}">
              Ulangi Paket
            </button>
          </div>
        </div>

        <div class="score-breakdown">
          <div class="score-tile">
            <div class="score-tile-head">TOTAL SKOR</div>
            <div class="score-tile-val">${escapeHtml(attempt.total_score)} <span style="font-size: 0.9rem; color: var(--text-muted);">/ ${escapeHtml(attempt.max_score)}</span></div>
            <div class="score-tile-sub tabular-nums">Terjawab ${escapeHtml(attempt.answered_count)}/${escapeHtml(attempt.total_questions)} · Benar ${escapeHtml(attempt.correct_count)}</div>
          </div>
          <div class="score-tile">
            <div class="score-tile-head">TWK</div>
            <div class="score-tile-val">${escapeHtml(attempt.twk_score)}</div>
            <div class="score-tile-sub">${escapeHtml(twkSub)}</div>
          </div>
          <div class="score-tile">
            <div class="score-tile-head">TIU</div>
            <div class="score-tile-val">${escapeHtml(attempt.tiu_score)}</div>
            <div class="score-tile-sub">${escapeHtml(tiuSub)}</div>
          </div>
          <div class="score-tile">
            <div class="score-tile-head">TKP</div>
            <div class="score-tile-val">${escapeHtml(attempt.tkp_score)}</div>
            <div class="score-tile-sub">${escapeHtml(tkpSub)}</div>
          </div>
        </div>
      </section>

      <div class="toolbar">
        <div class="filter-pills">${filterBtns}</div>
        <div class="workspace-subtitle tabular-nums">Menampilkan ${filteredAnswers.length} dari ${answers.length} soal</div>
      </div>

      <section class="review-list" aria-label="Pembahasan Jawaban">
        ${cardsHtml}
      </section>
    </div>
  `;
}

export function renderHistoryView({ attempts, historyFilter }) {
  const filterBtns = CATEGORY_TABS.map((tab) => `
    <button
      type="button"
      class="filter-pill ${historyFilter === tab.key ? 'is-active' : ''}"
      data-action="set-history-filter"
      data-filter="${tab.key}"
    >
      ${escapeHtml(tab.label)}
    </button>
  `).join('');

  const contentHtml = attempts.length > 0
    ? `
      <div class="history-table-wrap">
        <table class="history-table">
          <thead>
            <tr>
              <th>Paket &amp; Waktu</th>
              <th>Kategori</th>
              <th>Total Skor</th>
              <th>Akurasi</th>
              <th>Durasi</th>
              <th>Status PG</th>
              <th style="text-align: right;">Aksi</th>
            </tr>
          </thead>
          <tbody>
            ${attempts.map(renderHistoryRow).join('')}
          </tbody>
        </table>
      </div>
    `
    : `
      <div class="empty-state">
        <p style="margin: 0 0 1rem;">Belum ada riwayat pengerjaan untuk filter ini.</p>
        <button type="button" class="btn btn-primary" data-action="go-dashboard">Mulai Latihan Sekarang</button>
      </div>
    `;

  return `
    <div class="page-shell">
      <div style="margin-bottom: 1.75rem;">
        <div class="section-kicker">Rekam Jejak Evaluasi</div>
        <h1 class="section-title" style="font-size: clamp(1.65rem, 3vw, 2.3rem);">Riwayat Pengerjaan &amp; Pembahasan</h1>
        <p class="section-lead" style="margin-left: 0;">
          Seluruh hasil Simulasi CAT dan Mode Belajar tersimpan permanen pada database lokal SQLite beserta skor per kategori.
        </p>
      </div>

      <div class="toolbar">
        <div class="filter-pills">${filterBtns}</div>
        <button type="button" class="btn" data-action="go-dashboard">← Kembali ke Dashboard</button>
      </div>

      ${contentHtml}
    </div>
  `;
}

export function renderConfirmModal({ title, message, confirmLabel, confirmAction, confirmDanger = false }) {
  return `
    <div class="modal-backdrop" role="dialog" aria-modal="true" aria-labelledby="modalTitle">
      <div class="modal-card">
        <h2 id="modalTitle" class="modal-title">${escapeHtml(title)}</h2>
        <p class="modal-desc">${escapeHtml(message)}</p>
        <div class="modal-actions">
          <button type="button" class="btn" data-action="close-modal">Batal</button>
          <button type="button" class="btn ${confirmDanger ? 'btn-danger' : 'btn-primary'}" data-action="${escapeHtml(confirmAction)}">
            ${escapeHtml(confirmLabel)}
          </button>
        </div>
      </div>
    </div>
  `;
}
