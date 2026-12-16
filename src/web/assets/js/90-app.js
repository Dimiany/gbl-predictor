// app — router, header, footer, theme, refresh, scroll effects, boot.

const app = document.getElementById('app');
const root = document.documentElement;

/** Main menu [page key, label]: render.NAV_PAGES (the static HTML of every page has it too). */
const NAV = ROUTES.nav || [['home', T('Αρχική', 'Home')]];

pages.notfound = () => [pageBanner(T('Η σελίδα δεν βρέθηκε', 'Page not found'), T('Ίσως άλλαξε η διεύθυνση ή γράφτηκε λάθος.', 'The address may have changed or been mistyped.'),
  h('a', {class: 'btn btn-ghost', href: url('home')}, T('← Στην αρχική', '← Back to home')))];

/** Post-render effects for any freshly inserted subtree (page or tab panel). */
function afterRender(container) {
  drawCharts(container);
  revealIn(container);
  growBars(container);
  countUp(container);
  if (state.flashMetric) {
    const card = document.getElementById(`metric-${state.flashMetric}`);
    state.flashMetric = null;
    if (card) {
      setTimeout(() => card.scrollIntoView({behavior: REDUCED_MOTION ? 'auto' : 'smooth', block: 'center'}), 80);
      card.classList.add('flash');
      setTimeout(() => card.classList.remove('flash'), 2200);
    }
  }
}

/** Every team the data mentions (this season's and older ones), for /teams/<slug>. */
const KNOWN_TEAMS = [...new Set([...TEAMS, ...played.flatMap(g => [g.home, g.away])])];

/** /page[/tab]  or  /teams/<team>[/tab]  ->  {page, tab, name} */
function parseRoute() {
  const parts = location.pathname.split('/').filter(Boolean).map(p => decodeURIComponent(p));
  if (ROUTES.prefix) {
    if (parts.shift() !== ROUTES.prefix) return {page: 'notfound'};
    if (!parts.length) return {page: 'home'};
  }
  if (!parts.length || (parts.length === 1 && parts[0] === 'index.html')) return {page: 'home'};
  const page = Object.keys(ROUTES.pages).find(k => k !== 'home' && ROUTES.pages[k] === parts[0]);
  const notFound = {page: 'notfound'};
  if (page === 'matches') return parts.length === 2 && MATCHES.has(parts[1]) ? {page: 'match', key: parts[1]} : notFound;
  if (!page || !pages[page]) return notFound;
  if (page === 'teams' && parts.length > 1) {
    const name = KNOWN_TEAMS.find(t => slugOf(t) === parts[1]);
    const tab = tabFromSlug('team', parts[2]);
    return name && tab && parts.length <= 3 ? {page: 'team', name, tab} : notFound;
  }
  if (parts.length === 1) return {page, tab: tabFromSlug(page)};
  const tab = parts.length === 2 && tabFromSlug(page, parts[1]);
  return tab ? {page, tab} : notFound;
}

/** Go to an address inside the site without reloading the page. */
function go(path) {
  if (path !== location.pathname + location.search) history.pushState(null, '', path);
  // Cross-fade to the new page where the browser supports it (and motion is welcome).
  if (document.startViewTransition && !matchMedia('(prefers-reduced-motion: reduce)').matches) {
    document.startViewTransition(() => route(true, true));
  } else route(true);
}

function route(scrollTop, viewTransition = false) {
  hideTip();
  const r = parseRoute();
  app.replaceChildren(...[].concat(pages[r.page](r)).filter(Boolean));
  app.classList.remove('enter');
  if (!viewTransition) { void app.offsetWidth; app.classList.add('enter'); }
  const active = r.page === 'team' ? 'teams' : r.page === 'match' ? 'predictions' : r.page;
  document.querySelectorAll('#nav a, .tabbar a, .sheet a').forEach(a => {
    const on = a.dataset.k === active;
    a.classList.toggle('active', on);
    if (on) a.setAttribute('aria-current', 'page'); else a.removeAttribute('aria-current');
  });
  menuBtn.classList.toggle('current', !TABBAR.some(([k]) => k === active));
  setMenu(false);
  document.querySelectorAll('a[hreflang]').forEach(a => { a.href = otherLanguagePath(); });
  applyMeta(r.page === 'notfound' ? T(`Η σελίδα δεν βρέθηκε · ${BRAND.name}`, `Page not found · ${BRAND.name}`) : `${r.name ? tn(r.name) : BRAND.name} · ${BRAND.name}`);
  afterRender(app);
  if (scrollTop) window.scrollTo({top: 0, behavior: 'instant'});
  settleSections(++routeId);
}

/** Sections below the fold start skipped (content-visibility:auto in app.css) with a
 *  520px placeholder height, so the first paint is fast. Left like that, the page grows as
 *  the visitor scrolls (home on a phone: 6,700 -> 10,100 px) and dragging the scrollbar
 *  with a finger keeps jumping back. So once the page is quiet, draw them one per idle
 *  slot: the page reaches its real height long before anyone gets down there. */
let routeId = 0;
function settleSections(id) {
  const idle = window.requestIdleCallback || (f => setTimeout(f, 60));
  let rest = null;
  const next = () => {
    if (!rest) rest = [...app.children].filter(el => getComputedStyle(el).contentVisibility === 'auto');
    if (id !== routeId || !rest.length) return;
    rest.shift().style.contentVisibility = 'visible';
    idle(next, {timeout: 400});
  };
  setTimeout(() => idle(next, {timeout: 400}), 1200);
}

// ---------------------------------------------------------------- header
const nav = document.getElementById('nav');
/** EN / ΕΛ button (header; on phones in the menu sheet): the same address in the other
 *  language (/standings <-> /en/standings). It loads a whole new page (the other language
 *  has its own data file), so the in-page router skips links with hreflang. */
function otherLanguagePath() {
  const path = location.pathname;
  if (ENGLISH) return path.replace(/^\/en(?=\/|$)/, '') || '/';
  if (/^\/en(\/|$)/.test(path)) return path.replace(/^\/en/, '') || '/';  // never /en/en/...
  return path === '/' ? '/en' : '/en' + path;
}
nav.replaceChildren(...NAV.map(([k, label]) => h('a', {href: url(k), 'data-k': k}, label)));

// ---------------------------------------------------------------- phone tab bar
// Phones get an app-style bar at the bottom, within thumb reach (the top menu row is
// hidden there, app.css). "Μενού" opens a sheet with every page.
const ICONS = {
  home: 'M3 10.5 12 3l9 7.5V20a1 1 0 0 1-1 1h-5.5v-6h-5v6H4a1 1 0 0 1-1-1z',
  predictions: 'M12 21a9 9 0 1 1 0-18 9 9 0 0 1 0 18zm0-4.5a4.5 4.5 0 1 1 0-9 4.5 4.5 0 0 1 0 9zm0-3.6a.9.9 0 1 1 0-1.8.9.9 0 0 1 0 1.8z',
  standings: 'M3 20h18M4.5 20v-7h4.5v7M9.75 20V5h4.5v15M15 20v-10h4.5v10',
  teams: 'M12 3l8 3v6c0 4.6-3.3 7.9-8 9-4.7-1.1-8-4.4-8-9V6z',
  menu: 'M4 7h16M4 12h16M4 17h16',
};
function icon(name) {
  const svg = s('svg', {viewBox: '0 0 24 24', width: 22, height: 22, 'aria-hidden': 'true', fill: 'none', stroke: 'currentColor',
    'stroke-width': 1.8, 'stroke-linecap': 'round', 'stroke-linejoin': 'round'});
  s('path', {d: ICONS[name]}, svg);
  return svg;
}
const TABBAR = [['home', T('Αρχική', 'Home')], ['predictions', T('Προβλέψεις', 'Predictions')], ['standings', T('Βαθμολογία', 'Standings')], ['teams', T('Ομάδες', 'Teams')]];
const menuBtn = h('button', {type: 'button', class: 'tb-item', 'aria-haspopup': 'dialog', 'aria-expanded': 'false', 'aria-controls': 'menu-sheet'},
  icon('menu'), h('span', null, T('Μενού', 'Menu')));
const sheet = h('div', {class: 'sheet', id: 'menu-sheet', role: 'dialog', 'aria-modal': 'true', 'aria-label': T('Όλες οι σελίδες', 'All pages'), tabindex: '-1', hidden: true},
  h('div', {class: 'sheet-grip', 'aria-hidden': 'true'}),
  [...NAV, ['help', T('Οδηγίες', 'Help')]].map(([k, label]) => h('a', {href: url(k), 'data-k': k}, label, h('span', {'aria-hidden': 'true'}, '›'))),
  h('a', {class: 'sheet-lang', href: otherLanguagePath(), hreflang: T('en', 'el'), lang: T('en', 'el')}, T('English', 'Ελληνικά'), h('img', {class: 'flag', src: T('/flag-gb.svg', '/flag-gr.svg'), alt: '', width: 21, height: 14})));
const backdrop = h('div', {class: 'sheet-backdrop', hidden: true});
function setMenu(open) {
  sheet.hidden = backdrop.hidden = !open;
  menuBtn.setAttribute('aria-expanded', String(open));
  menuBtn.classList.toggle('open', open);
  if (open) sheet.focus();
}
menuBtn.addEventListener('click', () => setMenu(sheet.hidden));
backdrop.addEventListener('click', () => setMenu(false));
addEventListener('keydown', e => { if (e.key === 'Escape' && !sheet.hidden) { setMenu(false); menuBtn.focus(); } });
document.querySelector('.viz-root').append(backdrop, sheet,
  h('nav', {class: 'tabbar', 'aria-label': T('Πλοήγηση', 'Navigation')},
    TABBAR.map(([k, label]) => h('a', {class: 'tb-item', href: url(k), 'data-k': k}, icon(k), h('span', null, label))), menuBtn));

const focusSel = document.getElementById('focus');
focusSel.replaceChildren(...teamOptions().map(([t, label]) => h('option', {value: t, selected: t === state.focus}, label)));
focusSel.addEventListener('change', e => setFocus(e.target.value));

// Theme: the visitor's system setting (CSS prefers-color-scheme) until they press ◐; their
// choice is then remembered. A remembered choice is applied here, before anything is drawn.
const systemLight = matchMedia('(prefers-color-scheme: light)');
const savedTheme = store.get('gbl-theme');
if (savedTheme === 'light' || savedTheme === 'dark') root.dataset.theme = savedTheme;
const currentTheme = () => root.dataset.theme || (systemLight.matches ? 'light' : 'dark');
const themeBtn = document.getElementById('theme');
/** Sun in the dark theme (press for light), moon in the light one. */
function paintThemeButton() {
  const dark = currentTheme() === 'dark';
  const svg = s('svg', {viewBox: '0 0 24 24', width: 18, height: 18, 'aria-hidden': 'true', fill: 'none', stroke: 'currentColor', 'stroke-width': 2, 'stroke-linecap': 'round'});
  if (dark) {
    s('circle', {cx: 12, cy: 12, r: 4}, svg);
    ['M12 2v2', 'M12 20v2', 'M4.9 4.9l1.4 1.4', 'M17.7 17.7l1.4 1.4', 'M2 12h2', 'M20 12h2', 'M4.9 19.1l1.4-1.4', 'M17.7 6.3l1.4-1.4'].forEach(d => s('path', {d}, svg));
  } else s('path', {d: 'M20.5 14.5A8.5 8.5 0 1 1 9.5 3.5a7 7 0 0 0 11 11z'}, svg);
  themeBtn.replaceChildren(svg);
  themeBtn.setAttribute('aria-label', dark ? T('Φωτεινό θέμα', 'Light theme') : T('Σκοτεινό θέμα', 'Dark theme'));
  themeBtn.title = themeBtn.getAttribute('aria-label');
}
paintThemeButton();
themeBtn.addEventListener('click', () => {
  root.dataset.theme = currentTheme() === 'dark' ? 'light' : 'dark';
  store.set('gbl-theme', root.dataset.theme);
  paintThemeButton();
  drawCharts(app);
});
// Following the system: redraw the charts (their colours come from CSS) when it switches.
systemLight.addEventListener?.('change', () => { if (!root.dataset.theme) { paintThemeButton(); drawCharts(app); } });

// Refresh: sync + retrain + predict + rebuild through scripts/serve.py.
// The public site updates itself (GitHub Actions), so it has no Refresh button.
const refreshBtn = document.getElementById('refresh');
refreshBtn.hidden = PUBLIC;
const resetRefresh = () => { refreshBtn.disabled = false; refreshBtn.classList.remove('busy'); };
refreshBtn.addEventListener('click', async () => {
  if (!SERVED) {
    showToast(T(`Για να λειτουργήσει η Ανανέωση, ανοίξτε τη σελίδα από το εικονίδιο «${BRAND.name}» στην επιφάνεια εργασίας.`, `For Refresh to work, open the page from the "${BRAND.name}" icon on the desktop.`), 'bad', 9000);
    return;
  }
  refreshBtn.disabled = true; refreshBtn.classList.add('busy');
  showToast(SITE.cloud_sync
    ? T('Φέρνω τα νέα δεδομένα από το GitHub και εκπαιδεύω το μοντέλο… (~20 δευτερόλεπτα)', 'Fetching the new data from GitHub and training the model… (~20 seconds)')
    : T('Φέρνω νέα αποτελέσματα, εκπαιδεύω το μοντέλο και βγάζω προβλέψεις… (~20 δευτερόλεπτα)', 'Fetching new results, training the model and making predictions… (~20 seconds)'));
  try {
    const res = await fetch('/api/refresh', {method: 'POST', headers: {'X-GBL-Refresh': '1'}});
    const body = await res.json();
    if (body.ok) { showToast(T('Έτοιμο!\n', 'Done!\n') + body.message, 'good'); setTimeout(() => location.reload(), 1500); }
    else { showToast(T('Κάτι δεν πήγε καλά:\n', 'Something went wrong:\n') + body.message + T('\n\nΔείτε τις «Οδηγίες».', '\n\nSee "Help".'), 'bad'); resetRefresh(); }
  } catch {
    showToast(T(`Η εφαρμογή δεν μπορεί να συνδεθεί. Ανοίξτε ξανά το «${BRAND.name}» και δοκιμάστε πάλι.`, `The app couldn't connect to the local server. Reopen ${BRAND.name} and try again.`), 'bad');
    resetRefresh();
  }
});

// Preview links say so on every page, so a test build is never mistaken for the real site.
if (SITE.mode === 'preview') {
  document.querySelector('.viz-root').prepend(h('div', {class: 'preview-strip', role: 'note'},
    h('b', null, T('ΔΟΚΙΜΑΣΤΙΚΗ ΕΚΔΟΣΗ', 'TEST VERSION')), T(' · αλλαγές προς έγκριση, όχι το κανονικό site · τα μηνύματα της φόρμας πάνε σε δοκιμαστική συλλογή', ' · changes awaiting approval, not the real site · form messages go to a test collection')));
}

// ---------------------------------------------------------------- footer
(function buildFooter() {
  const col = (title, links) => h('div', {class: 'foot-col'}, h('h2', null, title), links.map(([href, t]) => h('a', {href}, t)));
  document.getElementById('foot').replaceChildren(
    h('div', {class: 'foot-inner'},
      h('div', {class: 'foot-col'},
        h('div', {class: 'foot-brand'}, h('img', {src: document.querySelector('.brand-badge img')?.src || '', alt: ''}), BRAND.name),
        h('p', {style: 'margin:0 0 6px;max-width:340px'}, h('b', null, BRAND.tagline), ' · ', BRAND.slogan),
        h('p', {style: 'margin:0;max-width:340px'}, T('Προβλέψεις, βαθμολογία και στατιστικά για τη Greek Basketball League. Κάθε πρόβλεψη καταγράφεται πριν από τον αγώνα και αξιολογείται με βάση το τελικό αποτέλεσμα.', 'Predictions, standings and statistics for the Greek Basketball League. Every prediction is recorded before the game and graded against the final result.'))),
      col(T('Σελίδες', 'Pages'), [[url('home'), T('Αρχική', 'Home')], [url('predictions'), T('Προβλέψεις', 'Predictions')], [url('standings'), T('Βαθμολογία', 'Standings')], [url('teams'), T('Ομάδες', 'Teams')], [url('schedule'), T('Πρόγραμμα', 'Schedule')]]),
      col(T('Μοντέλο', 'Model'), [[url('model'), T('Απόδοση', 'Performance')], [url('model', 'metrics'), T('Οδηγός δεικτών', 'Metrics guide')], [url('model', 'how'), T('Πώς δουλεύει', 'How it works')], [url('predictions', 'hits'), T('🔥 Επιτυχίες ≥80%', '🔥 Hits ≥80%')]]),
      col(T('Βοήθεια', 'Help'), [[url('help'), T('Οδηγίες', 'Help')], [url('about'), T('Σχετικά', 'About')], [url('contact'), T('Επικοινωνία', 'Contact')]])),
    h('div', {class: 'foot-bottom'},
      privacyLinks(),
      h('p', {class: 'foot-disclaimer'},
        T(`Οι προβλέψεις του ${BRAND.name} είναι αποτέλεσμα μαθηματικών υπολογισμών και στατιστικών αλγορίθμων· ένας τρόπος να διαβάσουμε το παιχνίδι μέσα από τους αριθμούς. `,
          `${BRAND.name}'s predictions come from mathematical calculations and statistical algorithms: a way to read the game through the numbers. `),
        h('b', null, T('Δεν αποτελούν σε καμία περίπτωση προτάσεις ή συμβουλές στοιχηματισμού.', 'They are in no way betting tips or betting advice.')))));
})();

// ---------------------------------------------------------------- scroll effects
const progress = document.getElementById('scroll-progress');
const toTop = document.getElementById('to-top');
toTop.addEventListener('click', () => window.scrollTo({top: 0, behavior: REDUCED_MOTION ? 'auto' : 'smooth'}));
let ticking = false;
addEventListener('scroll', () => {
  if (ticking) return;
  ticking = true;
  requestAnimationFrame(() => {
    const max = document.documentElement.scrollHeight - innerHeight;
    progress.style.transform = `scaleX(${max > 0 ? scrollY / max : 0})`;
    toTop.classList.toggle('show', scrollY > 600);
    ticking = false;
  });
}, {passive: true});

// ---------------------------------------------------------------- navigation
// Links to our own pages swap the content in place (no reload); the address,
// back/forward and "open in new tab" all behave like a normal site.
document.addEventListener('click', e => {
  const a = e.target.closest('a[href]');
  if (!a || e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
  if (a.target || a.hasAttribute('download') || a.hasAttribute('hreflang')) return;  // other language: a full page load
  const to = new URL(a.href, location.href);
  if (to.origin !== location.origin || /\.\w+$/.test(to.pathname)) return;  // other sites, files
  e.preventDefault();
  go(to.pathname);
});
addEventListener('popstate', () => route(true));

// Old links (#/standings, #/team/PAOK/results) from before the site had real addresses.
if (location.hash.startsWith('#/')) {
  const [p, a, b] = location.hash.slice(2).split('/').map(x => decodeURIComponent(x));
  const to = p === 'team' ? teamHref(a || '', b) : ROUTES.pages[p || 'home'] != null ? url(p || 'home', a) : '/';
  history.replaceState(null, '', to);
}

// ---------------------------------------------------------------- boot
// Installable app with an offline copy (sw.js): public site only. The desktop app must
// never cache, or Refresh would show stale pages.
if (PUBLIC && location.protocol === 'https:' && 'serviceWorker' in navigator) navigator.serviceWorker.register('/sw.js').catch(() => {});
// Phones fire 'resize' when the address bar hides or shows while scrolling: redraw (and
// replay the animations) only when the width really changed.
let resizeTimer, drawnWidth = innerWidth;
addEventListener('resize', () => {
  if (innerWidth === drawnWidth) return;
  clearTimeout(resizeTimer);
  resizeTimer = setTimeout(() => { drawnWidth = innerWidth; drawCharts(app); fitHeader(); }, 150);
});

/** Header too narrow for the menu (font, zoom, language)? Step down until it fits:
 *  fit-1 hides the small labels, fit-2 tightens the menu, fit-3 puts it on its own row. */
function fitHeader() {
  const head = document.querySelector('.site-head'), menu = head?.querySelector('nav');
  if (!menu) return;
  head.classList.remove('fit-1', 'fit-2', 'fit-3');
  for (const step of ['fit-1', 'fit-2', 'fit-3']) {
    if (menu.scrollWidth <= menu.clientWidth + 1 && head.scrollWidth <= head.clientWidth + 1) return;
    head.classList.add(step);
  }
}
fitHeader();
document.fonts?.ready.then(fitHeader);

// Cards catch a soft light under the mouse (app.css, hover devices only).
if (matchMedia('(hover: hover) and (pointer: fine)').matches) {
  document.addEventListener('pointermove', e => {
    const card = e.target.closest?.('.kpi, .card, .story-body');
    if (!card) return;
    const b = card.getBoundingClientRect();
    card.style.setProperty('--mx', `${e.clientX - b.left}px`);
    card.style.setProperty('--my', `${e.clientY - b.top}px`);
  }, {passive: true});
}
route(false);
initPrivacy();
