/* Startup. Loaded last (see index.html): every page's state (let/const in the page files)
   has to exist before the first page loads. */
const lastPage = localStorage.getItem('pitstop_last_page') || 'dashboard';
navigateTo(lastPage);
