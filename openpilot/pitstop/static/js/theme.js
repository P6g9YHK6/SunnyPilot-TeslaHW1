/* ============ THEME ============ */
const THEMES = ['dark', 'light', 'hc'];
const THEME_ICONS = { dark: '☾', light: '☀', hc: '◈' };
const THEME_LABELS = { dark: 'Dark', light: 'Light', hc: 'High Contrast' };

function applyTheme(t) {
  document.documentElement.dataset.theme = t;
  const btn = document.getElementById('theme-cycle-btn');
  if (btn) {
    btn.textContent = THEME_ICONS[t];
    btn.title = `Theme: ${THEME_LABELS[t]} — tap to cycle`;
  }
}

function cycleTheme() {
  const current = document.documentElement.dataset.theme || 'dark';
  const next = THEMES[(THEMES.indexOf(current) + 1) % THEMES.length];
  localStorage.setItem('pitstop_theme', next);
  applyTheme(next);
}

/* ---------- Init ---------- */
(function restoreSettings() {
  const theme = localStorage.getItem('pitstop_theme') || 'dark';
  applyTheme(theme);

  /* Auto-refresh defaults to Off; only restore if explicitly saved */
  const saved = localStorage.getItem('pitstop_refresh_v2');
  const sel = document.getElementById('refresh-interval-select');
  if (sel && saved && saved !== '0') {
    ensureSelectOption(sel, saved);
    setAutoRefresh(saved);
  }
  /* Font scale */
  const fs = localStorage.getItem('pitstop_font_scale');
  if (fs) adjFont(0);
})();
