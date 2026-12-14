/**
 * API Client for Belajar CPNS SKD Backend
 */

const JSON_HEADERS = {
  'Content-Type': 'application/json',
  Accept: 'application/json',
};

async function requestJson(url, options = {}) {
  const response = await fetch(url, {
    ...options,
    headers: {
      ...JSON_HEADERS,
      ...(options.headers || {}),
    },
  });

  if (response.status === 204) {
    return null;
  }

  const text = await response.text();
  const payload = text ? JSON.parse(text) : null;

  if (!response.ok) {
    const message = payload?.error || `Permintaan gagal (${response.status})`;
    throw new Error(message);
  }

  return payload;
}

export const api = {
  getStats() {
    return requestJson('/api/stats');
  },

  getPackages() {
    return requestJson('/api/packages');
  },

  getPackageQuestions(slug) {
    return requestJson(`/api/packages/${encodeURIComponent(slug)}/questions`);
  },

  checkQuestion(questionId, selectedOption) {
    return requestJson(`/api/questions/${encodeURIComponent(questionId)}/check`, {
      method: 'POST',
      body: JSON.stringify({ selected_option: selectedOption }),
    });
  },

  getAttempts(category = '') {
    const query = category && category !== 'ALL'
      ? `?category=${encodeURIComponent(category)}`
      : '';
    return requestJson(`/api/attempts${query}`);
  },

  submitAttempt(payload) {
    return requestJson('/api/attempts', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  getAttemptDetail(attemptId) {
    return requestJson(`/api/attempts/${encodeURIComponent(attemptId)}`);
  },

  deleteAttempt(attemptId) {
    return requestJson(`/api/attempts/${encodeURIComponent(attemptId)}`, {
      method: 'DELETE',
    });
  },
};
