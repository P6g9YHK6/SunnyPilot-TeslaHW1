/* Startup. Loaded last (see index.html): every page's state (let/const in the page files)
   has to exist before the first page loads. */
startAppStatus();
updateLogsErrorBadge();
loadThemeLinks();
// a link can open a page directly: http://comma/#vehicle
const hashPage = location.hash.slice(1);
const lastPage = (hashPage && document.getElementById('page-' + hashPage) ? hashPage : null)
  || localStorage.getItem('pitstop_last_page') || 'dashboard';
navigateTo(lastPage);
