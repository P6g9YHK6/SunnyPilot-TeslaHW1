/* ============ THEME ============ */
const THEMES = ['dark', 'light', 'hc'];

function applyTheme(t) {
  if (!THEMES.includes(t)) t = 'dark';
  document.documentElement.dataset.theme = t;
  document.querySelectorAll('[data-theme-pick]').forEach(b => {
    const on = b.dataset.themePick === t;
    b.classList.toggle('active', on);
    b.setAttribute('aria-checked', on);
    b.setAttribute('role', 'radio');
  });
}

function setTheme(t) {
  localStorage.setItem('pitstop_theme', t);
  applyTheme(t);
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
