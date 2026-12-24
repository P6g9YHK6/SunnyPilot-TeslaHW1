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

  localStorage.removeItem('pitstop_refresh_v2');  // the old auto refresh: pages follow the comma live now
  /* Font scale */
  const fs = localStorage.getItem('pitstop_font_scale');
  if (fs) adjFont(0);
})();
