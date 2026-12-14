/**
 * Main Application Controller (Onlook Dashboard Architecture)
 * Handles routing, live macOS menubar clock, interactive preview window,
 * CAT timer, keyboard navigation, and CSP-safe event delegation.
 */

import { api } from './api.js';
import { formatDuration } from './components/atoms.js';
import {
  renderConfirmModal,
  renderDashboardView,
  renderHistoryView,
  renderReviewView,
  renderWorkspaceView,
} from './components/organisms.js';

const KEY_TO_OPTION = { a: 'A', b: 'B', c: 'C', d: 'D', e: 'E' };
const DAY_NAMES = ['Min', 'Sen', 'Sel', 'Rab', 'Kam', 'Jum', 'Sab'];
const MONTH_NAMES = ['Jan', 'Feb', 'Mar', 'Apr', 'Mei', 'Jun', 'Jul', 'Agu', 'Sep', 'Okt', 'Nov', 'Des'];

const state = {
  route: 'dashboard',
  stats: null,
  packages: [],
  recentAttempts: [],
  catalogFilter: 'ALL',
  searchQuery: '',

  windowMode: 'grid',
  windowSelectedCat: 'SIMULASI',
  openFaqIndex: 0,

  session: null,
  timerIntervalId: null,
  isSubmitting: false,

  reviewDetail: null,
  reviewFilter: 'ALL',

  attempts: [],
  historyFilter: 'ALL',

  modal: null,
};

const appRoot = document.getElementById('appRoot');
const modalContainer = document.getElementById('modalContainer');
const toastContainer = document.getElementById('toastContainer');
const menubarClock = document.getElementById('menubarClock');
const navBrandBtn = document.getElementById('navBrandBtn');
const navDashboardBtn = document.getElementById('navDashboardBtn');
const navBankBtn = document.getElementById('navBankBtn');
const navHistoryBtn = document.getElementById('navHistoryBtn');

function updateMenubarClock() {
  if (!menubarClock) {
    return;
  }
  const now = new Date();
  const day = DAY_NAMES[now.getDay()];
  const dateNum = now.getDate();
  const month = MONTH_NAMES[now.getMonth()];
  const hh = String(now.getHours()).padStart(2, '0');
  const mm = String(now.getMinutes()).padStart(2, '0');
  menubarClock.textContent = `${day} ${dateNum} ${month} ${hh}:${mm}`;
}

function showToast(message, isError = false) {
  const wrap = document.createElement('div');
  wrap.className = `os-toast ${isError ? 'is-error' : ''}`;

  const badge = document.createElement('span');
  badge.className = 'brand-emblem';
  badge.style.flexShrink = '0';
  badge.textContent = 'SKD';

  const body = document.createElement('div');
  const title = document.createElement('div');
  title.style.fontWeight = '700';
  title.textContent = isError ? 'Perhatian' : 'Belajar CPNS';

  const msg = document.createElement('div');
  msg.className = 'toast-body-msg';
  msg.textContent = message;

  body.append(title, msg);
  wrap.append(badge, body);
  toastContainer.replaceChildren(wrap);

  window.setTimeout(() => {
    if (wrap.parentNode === toastContainer) {
      wrap.remove();
    }
  }, 4200);
}

function stopTimer() {
  if (state.timerIntervalId !== null) {
    window.clearInterval(state.timerIntervalId);
    state.timerIntervalId = null;
  }
}

function updateTopNavActive() {
  navDashboardBtn.classList.toggle('is-active', state.route === 'dashboard');
  navBankBtn.classList.toggle('is-active', state.route === 'workspace');
  navHistoryBtn.classList.toggle('is-active', state.route === 'history' || state.route === 'review');
}

function renderModal() {
  if (!state.modal) {
    modalContainer.innerHTML = '';
    return;
  }
  modalContainer.innerHTML = renderConfirmModal(state.modal);
}

function render() {
  updateTopNavActive();
  renderModal();

  if (state.route === 'dashboard') {
    appRoot.innerHTML = renderDashboardView({
      stats: state.stats,
      packages: state.packages,
      recentAttempts: state.recentAttempts,
      activeFilter: state.catalogFilter,
      searchQuery: state.searchQuery,
      windowMode: state.windowMode,
      windowSelectedCat: state.windowSelectedCat,
      openFaqIndex: state.openFaqIndex,
    });
    const searchInput = document.getElementById('catalogSearchInput');
    if (searchInput) {
      searchInput.addEventListener('input', handleSearchInput);
    }
    return;
  }

  if (state.route === 'workspace' && state.session) {
    appRoot.innerHTML = renderWorkspaceView({ session: state.session });
    return;
  }

  if (state.route === 'review' && state.reviewDetail) {
    appRoot.innerHTML = renderReviewView({
      detail: state.reviewDetail,
      reviewFilter: state.reviewFilter,
    });
    return;
  }

  if (state.route === 'history') {
    appRoot.innerHTML = renderHistoryView({
      attempts: state.attempts,
      historyFilter: state.historyFilter,
    });
    return;
  }

  appRoot.innerHTML = '<div class="page-shell"><div class="empty-state">Memuat tampilan...</div></div>';
}

function handleSearchInput(event) {
  const value = event.target.value;
  const cursorPos = event.target.selectionStart;
  state.searchQuery = value;
  render();
  const nextInput = document.getElementById('catalogSearchInput');
  if (nextInput) {
    nextInput.focus();
    if (typeof cursorPos === 'number') {
      nextInput.setSelectionRange(cursorPos, cursorPos);
    }
  }
}

async function scrollToBankSection() {
  if (state.route !== 'dashboard') {
    await loadDashboard(false);
  }
  const el = document.getElementById('bankSoalSection');
  if (el) {
    el.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }
}

async function loadDashboard(scrollTop = true) {
  stopTimer();
  state.session = null;
  state.route = 'dashboard';
  try {
    const [stats, packages, recentAttempts] = await Promise.all([
      api.getStats(),
      api.getPackages(),
      api.getAttempts(),
    ]);
    state.stats = stats;
    state.packages = packages;
    state.recentAttempts = recentAttempts;
    render();
    if (scrollTop) {
      window.scrollTo({ top: 0, behavior: 'smooth' });
    }
  } catch (err) {
    appRoot.innerHTML = `<div class="page-shell"><div class="empty-state">Gagal memuat dashboard: ${err.message}</div></div>`;
    showToast(err.message, true);
  }
}

async function loadHistory(category = state.historyFilter) {
  stopTimer();
  state.session = null;
  state.route = 'history';
  state.historyFilter = category;
  try {
    state.attempts = await api.getAttempts(category);
    render();
    window.scrollTo({ top: 0, behavior: 'smooth' });
  } catch (err) {
    showToast(err.message, true);
  }
}

async function openAttemptReview(attemptId) {
  stopTimer();
  state.session = null;
  try {
    state.reviewDetail = await api.getAttemptDetail(attemptId);
    state.reviewFilter = 'ALL';
    state.route = 'review';
    render();
    window.scrollTo({ top: 0, behavior: 'smooth' });
  } catch (err) {
    showToast(err.message, true);
  }
}

async function startPackageSession(slug, mode) {
  stopTimer();
  try {
    const data = await api.getPackageQuestions(slug);
    const totalSeconds = Math.max(60, Number(data.package.duration_minutes || 100) * 60);

    state.session = {
      pkg: data.package,
      questions: data.questions,
      currentIndex: 0,
      mode,
      startedAtIso: new Date().toISOString(),
      startedMs: Date.now(),
      remainingSeconds: totalSeconds,
      answers: {},
      checkResults: {},
      checkingQuestionId: null,
    };
    state.route = 'workspace';
    render();
    window.scrollTo({ top: 0, behavior: 'smooth' });

    if (mode === 'cat') {
      startCatTimer();
    }
  } catch (err) {
    showToast(`Gagal membuka paket soal: ${err.message}`, true);
  }
}

function startCatTimer() {
  stopTimer();
  state.timerIntervalId = window.setInterval(() => {
    if (!state.session || state.route !== 'workspace') {
      stopTimer();
      return;
    }

    state.session.remainingSeconds = Math.max(0, state.session.remainingSeconds - 1);
    const timerEl = document.getElementById('workspaceTimer');
    if (timerEl) {
      const spanEl = timerEl.querySelector('span:last-child');
      if (spanEl) {
        spanEl.textContent = `Sisa Waktu ${formatDuration(state.session.remainingSeconds)}`;
      }
      timerEl.classList.toggle('is-warning', state.session.remainingSeconds <= 900 && state.session.remainingSeconds > 300);
      timerEl.classList.toggle('is-danger', state.session.remainingSeconds <= 300);
    }

    if (state.session.remainingSeconds <= 0) {
      stopTimer();
      showToast('Waktu simulasi habis. Mengumpulkan jawaban secara otomatis.');
      submitActiveSession();
    }
  }, 1000);
}

function selectOption(optionLetter) {
  if (!state.session) {
    return;
  }
  const question = state.session.questions[state.session.currentIndex];
  if (!question) {
    return;
  }

  const prev = state.session.answers[question.id] || { selected_option: null, is_doubtful: false };
  state.session.answers[question.id] = {
    ...prev,
    selected_option: optionLetter,
  };

  if (state.session.mode === 'learn' && state.session.checkResults[question.id]) {
    delete state.session.checkResults[question.id];
  }
  render();
}

function toggleDoubtful() {
  if (!state.session) {
    return;
  }
  const question = state.session.questions[state.session.currentIndex];
  if (!question) {
    return;
  }
  const prev = state.session.answers[question.id] || { selected_option: null, is_doubtful: false };
  state.session.answers[question.id] = {
    ...prev,
    is_doubtful: !prev.is_doubtful,
  };
  render();
}

async function checkCurrentQuestion() {
  if (!state.session) {
    return;
  }
  const question = state.session.questions[state.session.currentIndex];
  if (!question) {
    return;
  }
  const answerState = state.session.answers[question.id];
  if (!answerState || !answerState.selected_option) {
    showToast('Pilih salah satu opsi terlebih dahulu.', true);
    return;
  }

  state.session.checkingQuestionId = question.id;
  render();

  try {
    const result = await api.checkQuestion(question.id, answerState.selected_option);
    state.session.checkResults[question.id] = result;
  } catch (err) {
    showToast(err.message, true);
  } finally {
    if (state.session) {
      state.session.checkingQuestionId = null;
      render();
    }
  }
}

function openSubmitModal() {
  if (!state.session) {
    return;
  }
  const total = state.session.questions.length;
  const answered = Object.values(state.session.answers).filter((a) => Boolean(a.selected_option)).length;
  const unanswered = total - answered;

  state.modal = {
    title: 'Kumpulkan Jawaban Sekarang?',
    message: unanswered > 0
      ? `Anda telah menjawab ${answered} dari ${total} soal (${unanswered} soal masih kosong). Hasil akan dinilai dan disimpan ke riwayat.`
      : `Semua ${total} soal telah terjawab. Lanjutkan untuk melihat skor akhir dan pembahasan lengkap.`,
    confirmLabel: 'Ya, Nilai & Simpan',
    confirmAction: 'confirm-submit-session',
  };
  renderModal();
}

async function submitActiveSession() {
  if (!state.session || state.isSubmitting) {
    return;
  }
  state.isSubmitting = true;
  state.modal = null;
  stopTimer();

  const { pkg, questions, mode, startedAtIso, startedMs, answers } = state.session;
  const elapsedSeconds = Math.max(1, Math.round((Date.now() - startedMs) / 1000));

  const payload = {
    package_id: pkg.id,
    mode,
    started_at: startedAtIso,
    duration_seconds: elapsedSeconds,
    answers: questions.map((q) => {
      const entry = answers[q.id] || {};
      return {
        question_id: q.id,
        selected_option: entry.selected_option || null,
        is_doubtful: Boolean(entry.is_doubtful),
      };
    }),
  };

  try {
    const detail = await api.submitAttempt(payload);
    state.session = null;
    state.reviewDetail = detail;
    state.reviewFilter = 'ALL';
    state.route = 'review';
    showToast('Jawaban berhasil dinilai dan disimpan ke riwayat.');
    render();
    window.scrollTo({ top: 0, behavior: 'smooth' });
  } catch (err) {
    showToast(`Gagal menyimpan hasil: ${err.message}`, true);
    renderModal();
  } finally {
    state.isSubmitting = false;
  }
}

async function deleteHistoryAttempt(attemptId) {
  try {
    await api.deleteAttempt(attemptId);
    state.attempts = state.attempts.filter((a) => Number(a.id) !== Number(attemptId));
    state.modal = null;
    showToast('Riwayat pengerjaan dihapus.');
    render();
  } catch (err) {
    showToast(err.message, true);
  }
}

function handleActionClick(event) {
  const target = event.target.closest('[data-action]');
  if (!target) {
    return;
  }
  const action = target.dataset.action;

  switch (action) {
    case 'set-window-mode':
      state.windowMode = target.dataset.mode || 'grid';
      render();
      break;
    case 'select-window-cat':
      state.windowSelectedCat = target.dataset.category || 'SIMULASI';
      state.windowMode = 'detail';
      render();
      break;
    case 'filter-and-scroll':
      state.catalogFilter = target.dataset.filter || 'ALL';
      render();
      scrollToBankSection();
      break;
    case 'scroll-to-bank':
      scrollToBankSection();
      break;
    case 'toggle-faq': {
      const idx = Number(target.dataset.faqIndex);
      state.openFaqIndex = state.openFaqIndex === idx ? -1 : idx;
      render();
      break;
    }
    case 'set-catalog-filter':
      state.catalogFilter = target.dataset.filter || 'ALL';
      render();
      break;
    case 'start-cat':
      startPackageSession(target.dataset.slug, 'cat');
      break;
    case 'start-learn':
      startPackageSession(target.dataset.slug, 'learn');
      break;
    case 'retry-package':
      startPackageSession(target.dataset.slug, target.dataset.mode || 'cat');
      break;
    case 'view-attempt':
      openAttemptReview(Number(target.dataset.attemptId));
      break;
    case 'select-option':
      selectOption(target.dataset.option);
      break;
    case 'toggle-doubtful':
      toggleDoubtful();
      break;
    case 'check-answer':
      checkCurrentQuestion();
      break;
    case 'prev-question':
      if (state.session && state.session.currentIndex > 0) {
        state.session.currentIndex -= 1;
        render();
      }
      break;
    case 'next-question':
      if (state.session && state.session.currentIndex < state.session.questions.length - 1) {
        state.session.currentIndex += 1;
        render();
      }
      break;
    case 'jump-question':
      if (state.session) {
        const idx = Number(target.dataset.index);
        if (Number.isInteger(idx) && idx >= 0 && idx < state.session.questions.length) {
          state.session.currentIndex = idx;
          render();
        }
      }
      break;
    case 'open-submit-modal':
      openSubmitModal();
      break;
    case 'confirm-submit-session':
      submitActiveSession();
      break;
    case 'exit-workspace':
      state.modal = {
        title: 'Kembali ke Dashboard?',
        message: 'Progres sesi yang belum dikumpulkan tidak akan disimpan ke riwayat.',
        confirmLabel: 'Ya, Keluar',
        confirmAction: 'confirm-exit-workspace',
        confirmDanger: true,
      };
      renderModal();
      break;
    case 'confirm-exit-workspace':
      state.modal = null;
      loadDashboard();
      break;
    case 'close-modal':
      state.modal = null;
      renderModal();
      break;
    case 'set-review-filter':
      state.reviewFilter = target.dataset.filter || 'ALL';
      render();
      break;
    case 'set-history-filter':
      loadHistory(target.dataset.filter || 'ALL');
      break;
    case 'delete-attempt':
      state.modal = {
        title: 'Hapus Riwayat Pengerjaan?',
        message: 'Data skor dan jawaban untuk sesi ini akan dihapus permanen dari database.',
        confirmLabel: 'Hapus Permanen',
        confirmAction: 'confirm-delete-attempt',
        confirmDanger: true,
        attemptId: Number(target.dataset.attemptId),
      };
      renderModal();
      break;
    case 'confirm-delete-attempt':
      if (state.modal && state.modal.attemptId) {
        deleteHistoryAttempt(state.modal.attemptId);
      }
      break;
    case 'go-dashboard':
      loadDashboard();
      break;
    case 'go-history':
      loadHistory('ALL');
      break;
    default:
      break;
  }
}

function handleKeyboardShortcuts(event) {
  if (state.route !== 'workspace' || !state.session || state.modal) {
    return;
  }
  const tag = event.target?.tagName;
  if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') {
    return;
  }

  if (event.key === 'ArrowLeft' && state.session.currentIndex > 0) {
    state.session.currentIndex -= 1;
    render();
    return;
  }

  if (event.key === 'ArrowRight' && state.session.currentIndex < state.session.questions.length - 1) {
    state.session.currentIndex += 1;
    render();
    return;
  }

  const mapped = KEY_TO_OPTION[event.key.toLowerCase()];
  if (mapped) {
    selectOption(mapped);
  }
}

function bindEvents() {
  navBrandBtn.addEventListener('click', () => loadDashboard());
  navDashboardBtn.addEventListener('click', () => loadDashboard());
  navBankBtn.addEventListener('click', () => scrollToBankSection());
  navHistoryBtn.addEventListener('click', () => loadHistory('ALL'));

  document.querySelectorAll('[data-footer-nav]').forEach((btn) => {
    btn.addEventListener('click', () => {
      const dest = btn.dataset.footerNav;
      if (dest === 'dashboard') {
        loadDashboard();
      } else if (dest === 'bank') {
        scrollToBankSection();
      } else if (dest === 'history') {
        loadHistory('ALL');
      }
    });
  });

  appRoot.addEventListener('click', handleActionClick);
  modalContainer.addEventListener('click', (event) => {
    if (event.target.classList.contains('modal-backdrop')) {
      state.modal = null;
      renderModal();
      return;
    }
    handleActionClick(event);
  });

  document.addEventListener('keydown', handleKeyboardShortcuts);
}

updateMenubarClock();
window.setInterval(updateMenubarClock, 1000);
bindEvents();
loadDashboard(false);
