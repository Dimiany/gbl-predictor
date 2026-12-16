// core — shared state, DOM builders, formatting, team helpers, motion, tooltip, toast.
// All modules are concatenated (in file-name order) into one strict-mode IIFE by
// src/web/render.py, so top-level declarations here are visible to later files.

/** Everything the pages show, from data.js (src/web/data.py + render.route_table). */
const D = window.TIPOFF_DATA;
const ENGLISH = D.lang === 'en';
/** Site name and lines (src/config.py SITE_*). */
const BRAND = D.brand || {name: 'TipOff', tagline: 'Greek Basketball Predictor', slogan: '', url: ''};
const NS = 'http://www.w3.org/2000/svg';
const REDUCED_MOTION = matchMedia('(prefers-reduced-motion: reduce)').matches;
const FINE_POINTER = matchMedia('(pointer: fine)').matches;

const DAYS = ENGLISH ? ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'] : ['Κυρ', 'Δευ', 'Τρι', 'Τετ', 'Πεμ', 'Παρ', 'Σαβ'];
const MONTHS = ENGLISH ? ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'] : ['Ιαν', 'Φεβ', 'Μαρ', 'Απρ', 'Μάι', 'Ιουν', 'Ιουλ', 'Αυγ', 'Σεπ', 'Οκτ', 'Νοε', 'Δεκ'];

/** A pick is a "hit" when the model gave the favourite at least this much and was right. */
const HIT_THRESHOLD = 0.8;
/** A pick is "sharp" when the predicted margin was within this many points. */
const SHARP_POINTS = 3;

const STANDING = Object.fromEntries(D.standings.map(r => [r.team, r]));
const TEAMS = D.standings.map(r => r.team);
/** Team colour from its crest (data.team_colour), or null for black-and-white crests. */
const teamColour = team => (D.colours || {})[team] || null;
/** style for a banner tinted with one or two team colours (.banner.tinted in app.css). */
function tintStyle(a, b = a) {
  // Black-and-white crests (PAOK) glow silver.
  const c1 = teamColour(a) || '#aab2c5', c2 = teamColour(b) || '#aab2c5';
  return `--c1:${c1};--c2:${c2}`;
}
const LOGOS = D.logos || {};
const season = D.season;
const played = D.games;
const seasonGames = played.filter(g => g.s === season);
/** Predictions logged before tip-off: the strict record. Retroactive rows are shown but not counted. */
const preGameLog = D.log.filter(r => !r.retro);
/** This season's graded predictions, retroactive ones included: they too saw only earlier games. */
const seasonLog = D.log.filter(r => r.s === season && r.ok !== null);
/** "2026/27" -> "2026/2027" */
const seasonFull = season ? season.replace(/\/(\d\d)$/, '/20$1') : '';
/** Number of the next round: the games each team in it has played, plus one (the most common
 *  value, so a postponed game doesn't throw it off). Midweek in a weekend round, the teams
 *  still to play haven't moved yet, so this stays right. Without fixtures: games played + 1. */
const roundNo = (() => {
  const gp = t => STANDING[t]?.gp ?? 0;
  const votes = {};
  D.next.forEach(p => [p.home, p.away].forEach(t => { votes[gp(t) + 1] = (votes[gp(t) + 1] || 0) + 1; }));
  const best = Object.entries(votes).sort((a, b) => b[1] - a[1] || a[0] - b[0])[0];
  return best ? +best[0] : Math.max(0, ...D.standings.map(r => r.gp)) + 1;
})();
/** "Σαβ 10/10 – Κυρ 11/10" ("Sat 10 Oct – Sun 11 Oct") for the next round (one day: just that day). */
const nextRoundDates = () => {
  if (!D.next.length) return '';
  const a = D.next[0].d, b = D.next[D.next.length - 1].d;
  return a === b ? dayLabel(a) : `${dayLabel(a)} – ${dayLabel(b)}`;
};

/** "2025/26" for an ISO date (August onward = new season, like features.season_of). */
const seasonOfDate = iso => {
  const y = +iso.slice(0, 4), start = +iso.slice(5, 7) >= 8 ? y : y - 1;
  return `${start}/${String(start + 1).slice(2)}`;
};
/** Which round a game day belongs to. The data has no round numbers, so they come from the
 *  calendar: game days at most 2 days apart are one round; a day or two with only a few games
 *  (a quarter of a full round or less) are rescheduled games; once every pair has met twice,
 *  the rest is playoffs. Checked on 2025/26 (13 teams, byes): 26 rounds, then playoffs.
 *  Returns {key, label}; the label names the season when it isn't the current one. */
let roundDays = null;
/** Headline for the next round: «9η αγωνιστική», «Playoffs» or «Αγώνες εξ αναβολής», from the
 *  same calendar rule as the history (counting games played would say «27η» in the playoffs). */
const nextRoundLabel = () => (D.next.length ? roundOf(D.next[0].d).label : T(`${roundNo}η αγωνιστική`, `Round ${roundNo}`));
function roundOf(iso) {
  if (!roundDays) {
    roundDays = {};
    const bySeason = {};
    [...played, ...D.upcoming].forEach(g => (bySeason[seasonOfDate(g.d)] ??= []).push(g));
    for (const [s, games] of Object.entries(bySeason)) {
      games.sort((a, b) => a.d.localeCompare(b.d));
      const teams = new Set(games.flatMap(g => [g.home, g.away])).size, regular = teams * (teams - 1);
      const regularEnd = games.length > regular ? games[regular - 1].d : null;
      const perDay = {};
      games.forEach(g => { perDay[g.d] = (perDay[g.d] || 0) + 1; });
      const clusters = [];
      Object.keys(perDay).sort().forEach((d, i, days) => {
        if (!i || (parse(d) - parse(days[i - 1])) / 864e5 > 2) clusters.push({days: [], games: 0});
        clusters[clusters.length - 1].days.push(d);
        clusters[clusters.length - 1].games += perDay[d];
      });
      let no = 0;
      roundDays[s] = new Map(clusters.flatMap(c => {
        let label;
        if (regularEnd && c.days[0] > regularEnd) label = 'Playoffs';
        else if (c.games <= Math.floor(teams / 2) / 2) label = T('Αγώνες εξ αναβολής', 'Rescheduled games');
        else { const k = ++no; label = T(`${k}η αγωνιστική`, `Round ${k}`); }
        return c.days.map(d => [d, label]);
      }));
    }
  }
  const s = seasonOfDate(iso), days = roundDays[s];
  if (!days) return {key: s, label: s};
  // A logged fixture can sit a day or two off the played date (rescheduled): take the nearest day.
  let label = days.get(iso);
  if (!label) {
    let best = Infinity;
    for (const [d, l] of days) { const gap = Math.abs(parse(d) - parse(iso)); if (gap < best) { best = gap; label = l; } }
  }
  return {key: `${s} ${label}`, label: s === season ? label : `${label} · ${s}`};
}

/** Page registry: pages[name] = ({tab, name}) => Node[]. Filled by the 1x-*.js files. */
const pages = {};

// ---------------------------------------------------------------- addresses
// Every page, tab and team has its own address (/standings, /teams/paok/results).
// The slugs and each address's title come from src/web/render.py (PAGE_SLUGS, TAB_SLUGS).
const ROUTES = D.routes || {pages: {}, tabs: {}, meta: {}};
/** Same rule as render.slug(): "AS Karditsas Iaponiki" -> "as-karditsas-iaponiki". */
const slugOf = t => t.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '');
const joinPath = (...parts) => '/' + [ROUTES.prefix, ...parts].filter(Boolean).join('/');
/** Address of a page and, optionally, one of its tabs: url('model', 'how') -> '/model/how-it-works'. */
const url = (page, tab) => joinPath(ROUTES.pages[page || 'home'], tab && ROUTES.tabs[page]?.[tab]);
/** Address of a team page (and tab). */
const teamHref = (t, tab) => joinPath(ROUTES.pages.teams, slugOf(t), tab && ROUTES.tabs.team?.[tab]);
/** Same rule as render.match_slug(): "2026-12-05-paok-promitheas-vikos-cola". */
const matchSlug = g => `${g.d}-${slugOf(g.home)}-${slugOf(g.away)}`;
/** Games with their own page (same rule as render.season_matches): this season's played
 *  games and the next round. slug -> {g: played game} or {p: next-round prediction}. */
const MATCHES = new Map([...seasonGames.map(g => [matchSlug(g), {g}]), ...D.next.map(p => [matchSlug(p), {p}])]);
/** Address of a game's page, or null when it has none (older seasons, later rounds). */
const matchHref = g => (MATCHES.has(matchSlug(g)) ? joinPath(ROUTES.pages.matches, matchSlug(g)) : null);
/** Tab key for an address part ('' = the first tab, which lives at the page's own address). */
const tabFromSlug = (group, part) => Object.keys(ROUTES.tabs[group] || {}).find(k => ROUTES.tabs[group][k] === (part || ''));

/** Site text in the page's language: T('Βαθμολογία', 'Standings'). Both languages sit
 *  side by side at every call, so a page never mixes them. The Greek edition is the original. */
const T = (el, en) => ENGLISH ? en : el;
/** Display names: Greek in data.js (config.TEAM_NAMES_EL), English in data-en.js. The data and the
 *  addresses keep the canonical names; only the visible text changes. */
const TEAM_NAMES = D.team_names || {};
/** A team's name as shown on the page. */
const tn = t => TEAM_NAMES[t] || t;
/** A team's home arena, "arena, town" in the page's language ('' if not confirmed yet). */
const venueOf = t => (D.venues || {})[t] || '';
/** [team, shown name] for team pickers, sorted by the shown name. */
/** Dictionary order for the page's language: ignores case and accents (Άρης ~ Αρης). */
const collate = (a, b) => a.localeCompare(b, ENGLISH ? 'en' : 'el', {sensitivity: 'base'});
const teamOptions = (teams = TEAMS) => teams.map(t => [t, tn(t)]).sort((a, b) => collate(a[1], b[1]));
/** "1ος" / "1st". */
/** "1 αγώνας" / "3 αγώνες", "1 game" / "3 games". */
const nGames = n => ENGLISH ? `${n} game${n === 1 ? '' : 's'}` : `${n} ${n === 1 ? 'αγώνας' : 'αγώνες'}`;
const ordinal = n => ENGLISH ? n + ({1: 'st', 2: 'nd', 3: 'rd'}[n % 100 > 10 && n % 100 < 14 ? 0 : n % 10] || 'th') : `${n}ος`;

/** Title, description and canonical for the current address (the static <head> of every
 *  page has them too; this keeps them right as the visitor moves around). */
function applyMeta(fallbackTitle) {
  const [title, desc] = ROUTES.meta[location.pathname] || [fallbackTitle, null];
  if (title) document.title = title;
  if (desc) document.querySelector('meta[name="description"]')?.setAttribute('content', desc);
  const canonical = document.querySelector('link[rel="canonical"]');
  if (canonical) canonical.href = BRAND.url + (location.pathname === '/' ? '/' : location.pathname);
}

/** localStorage that never throws: blocked storage (privacy settings, sandboxed embeds) must
 *  not leave the page empty. Falls back to memory for this visit. */
const store = (() => {
  const mem = {};
  return {
    get: k => { try { return localStorage.getItem(k); } catch { return mem[k] ?? null; } },
    remove: k => { delete mem[k]; try { localStorage.removeItem(k); } catch { /* memory only */ } },
    set: (k, v) => { mem[k] = String(v); try { localStorage.setItem(k, String(v)); } catch { /* memory only */ } },
  };
})();
const state = {
  focus: STANDING[store.get('gbl-focus')] ? store.get('gbl-focus') : D.focus,
  tabs: {},            // last selected tab per tab group
  flashMetric: null,   // metric card to highlight after navigating to the guide
};

// ---------------------------------------------------------------- DOM builders
/** Create an HTML element. Strings become text nodes: CSV/API names never touch innerHTML. */
function h(tag, props, ...kids) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(props || {})) {
    if (v == null || v === false) continue;
    if (k === 'class') n.className = v;
    else if (k === 'style' && typeof v === 'object') Object.assign(n.style, v);
    else if (k.startsWith('on')) n.addEventListener(k.slice(2), v);
    else n.setAttribute(k, v === true ? '' : v);
  }
  for (const c of kids.flat(Infinity)) if (c != null && c !== false && c !== '') n.append(c instanceof Node ? c : String(c));
  return n;
}
/** Create an SVG element, optionally appending it to `parent`. */
function s(tag, attrs, parent) {
  const n = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs || {})) n.setAttribute(k, v);
  if (parent) parent.appendChild(n);
  return n;
}
function stext(parent, x, y, str, attrs) { const t = s('text', {x, y, ...(attrs || {})}, parent); t.textContent = str; return t; }
const css = name => getComputedStyle(document.querySelector('.viz-root')).getPropertyValue(name).trim();

// ---------------------------------------------------------------- formatting
const parse = iso => new Date(iso + 'T12:00:00');
const pad2 = n => String(n).padStart(2, '0');
const dayLabel = iso => { const d = parse(iso); return ENGLISH ? `${DAYS[d.getDay()]} ${d.getDate()} ${MONTHS[d.getMonth()]}` : `${DAYS[d.getDay()]} ${pad2(d.getDate())}/${pad2(d.getMonth() + 1)}`; };
const fullDate = iso => { const d = parse(iso); return `${DAYS[d.getDay()]} ${d.getDate()} ${MONTHS[d.getMonth()]} ${d.getFullYear()}`; };
const pct = x => x == null ? '–' : Math.round(x * 100) + '%';
/** A model probability for display: never claims certainty (99.6% shows as 99%). */
const pctProb = x => x == null ? '–' : Math.min(99, Math.max(1, Math.round(x * 100))) + '%';
const fx = (x, n = 3) => x == null ? '–' : x.toFixed(n);
const signed = x => (x > 0 ? '+' : '') + x;
const streakGr = st => ENGLISH ? st : st.replace('W', 'Ν').replace('L', 'Η');

// ---------------------------------------------------------------- teams & picks
const isFocus = (...teams) => teams.includes(state.focus);
const record = t => STANDING[t] ? `${STANDING[t].w}-${STANDING[t].l}` : '';
const winnerOf = g => g.hs > g.as ? g.home : g.away;
const favProb = pk => Math.max(pk.p, 1 - pk.p);
/** [home %, away %] as whole numbers that add up to 100. The favourite's share is rounded
 *  first, so it matches pct(favProb(...)) everywhere else (p = 0.125 is 88%, never 87%). */
const splitPct = p => { const fav = Math.round(Math.max(p, 1 - p) * 100); return p >= 0.5 ? [fav, 100 - fav] : [100 - fav, fav]; };
const marginErr = (pk, hs, as) => Math.abs((pk.phs - pk.pas) - (hs - as));

/** Grade a played game's pick: correct? confident hit? sharp margin? */
function outcome(g) {
  const pk = g.pick;
  if (!pk) return null;
  const ok = pk.w === winnerOf(g), prob = favProb(pk), err = marginErr(pk, g.hs, g.as);
  return {ok, prob, err, hit: ok && prob >= HIT_THRESHOLD, sharp: ok && err <= SHARP_POINTS};
}

/** The same crest on two pages (team tile -> team banner) glides between them on navigation
 *  (View Transitions). Only for elements a page shows once per team. */
function morph(el, team) {
  if (el) el.style.viewTransitionName = `crest-${slugOf(team)}`;
  return el;
}

function crest(team, size = 20) {
  const style = `width:${size}px;height:${size}px`;
  if (LOGOS[team]) return h('img', {class: 'crest', src: LOGOS[team], alt: '', 'aria-hidden': 'true', style, decoding: 'async'});
  const initials = team.split(/\s+/).map(w => w[0]).join('').slice(0, 2).toUpperCase();
  return h('span', {class: 'crest crest-fallback', 'aria-hidden': 'true', style: `${style};font-size:${Math.round(size * 0.4)}px`}, initials);
}
const tlink = (t, size = 18) => h('a', {class: 'tlink', href: teamHref(t), title: tn(t)}, crest(t, size), h('span', {class: 'tname'}, tn(t)));

// ---------------------------------------------------------------- motion
let revealObserver = null;
/** Fade/slide elements in as they scroll into view, staggered within each group. */
function revealIn(root) {
  const groups = ['.kpis', '.cards', '.hof', '.team-grid', '.timeline', '.grid-3'];
  root.querySelectorAll(groups.map(g => g + ' > *').join(',')).forEach(el => {
    el.classList.add('reveal');
    el.style.setProperty('--d', `${Math.min([...el.parentNode.children].indexOf(el), 12) * 45}ms`);
  });
  root.querySelectorAll(':scope > section:not(.banner), :scope > div, :scope > details').forEach(el => el.classList.add('reveal'));
  if (REDUCED_MOTION || !('IntersectionObserver' in window)) {
    root.querySelectorAll('.reveal').forEach(el => el.classList.add('in'));
    return;
  }
  revealObserver?.disconnect();
  revealObserver = new IntersectionObserver(entries => entries.forEach(e => {
    if (e.isIntersecting) { e.target.classList.add('in'); revealObserver.unobserve(e.target); }
  }), {rootMargin: '0px 0px -40px 0px'});
  root.querySelectorAll('.reveal').forEach(el => revealObserver.observe(el));
}

/**
 * Endless, self-scrolling strip that can also be dragged with the mouse.
 * The items are cloned once so the loop is seamless. Scrolling pauses while
 * the pointer is over it, while dragging or touching, while it has keyboard
 * focus, when it's off-screen and when the tab is hidden. Reduced motion:
 * no auto-scroll and no clones (it's then a plain scrollable strip).
 */
function autoScroll(strip, speed = 32 /* px per second */) {
  const originals = [...strip.children];
  if (REDUCED_MOTION || originals.length < 2) return strip;
  originals.forEach(n => {
    const c = n.cloneNode(true);
    c.setAttribute('aria-hidden', 'true');
    c.tabIndex = -1;
    strip.append(c);
  });
  // Width of one full set = where the first clone starts. Measured only when the strip
  // resizes: reading layout inside the animation frame forced a full page layout 60 times
  // a second (Lighthouse: ~0.8 s of blocked main thread on the home page).
  let loopW = 0;
  const measure = () => { loopW = strip.children[originals.length].offsetLeft - strip.children[0].offsetLeft; };
  if ('ResizeObserver' in window) new ResizeObserver(measure).observe(strip);
  const wrap = x => { if (!loopW) measure(); return loopW > 0 ? ((x % loopW) + loopW) % loopW : x; };

  let pos = 0, last = 0, hovering = false, focused = false, visible = true, holdUntil = 0, drag = null;
  const hold = ms => { holdUntil = performance.now() + ms; };
  hold(2500);  // let the page finish loading before the strip starts moving
  // Scrolled by hand (touch, wheel, keyboard): carry on from there. Our own writes also fire
  // 'scroll', but then scrollLeft matches pos.
  strip.addEventListener('scroll', () => {
    if (drag || Math.abs(strip.scrollLeft - pos) <= 2) return;
    pos = wrap(strip.scrollLeft);
    if (Math.abs(strip.scrollLeft - pos) > 2) strip.scrollLeft = pos;
  }, {passive: true});

  // Mouse drag; touch and pens scroll natively.
  strip.addEventListener('pointerdown', e => {
    if (e.pointerType !== 'mouse' || e.button !== 0) return;
    drag = {x: e.clientX, start: strip.scrollLeft, moved: false};
  });
  const onMove = e => {
    if (!drag) return;
    const dx = e.clientX - drag.x;
    if (!drag.moved && Math.abs(dx) > 4) { drag.moved = true; strip.classList.add('dragging'); }
    if (drag.moved) { pos = wrap(drag.start - dx); strip.scrollLeft = pos; }
  };
  const onUp = () => {
    if (!drag) return;
    // A drag is not a click: swallow the click that ends it.
    if (drag.moved) strip.addEventListener('click', e => { e.preventDefault(); e.stopPropagation(); }, {capture: true, once: true});
    strip.classList.remove('dragging');
    drag = null;
    hold(1500);
  };
  addEventListener('pointermove', onMove);
  addEventListener('pointerup', onUp);
  strip.addEventListener('pointerenter', e => { if (e.pointerType === 'mouse') hovering = true; });
  strip.addEventListener('pointerleave', () => { hovering = false; });
  strip.addEventListener('touchstart', () => hold(4000), {passive: true});
  strip.addEventListener('wheel', () => hold(2500), {passive: true});
  strip.addEventListener('focusin', () => { focused = true; });
  strip.addEventListener('focusout', () => { focused = false; });
  if ('IntersectionObserver' in window) new IntersectionObserver(([e]) => { visible = e.isIntersecting; }).observe(strip);

  const step = now => {
    if (last && !strip.isConnected) {  // the page changed: clean up and stop
      removeEventListener('pointermove', onMove);
      removeEventListener('pointerup', onUp);
      return;
    }
    const dt = last ? Math.min(now - last, 64) : 0;
    last = now;
    if (!drag && !hovering && !focused && visible && !document.hidden && now > holdUntil) {
      pos = wrap(pos + speed * dt / 1000);
      strip.scrollLeft = pos;
    }
    requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
  return strip;
}

/** Animate probability bars / meters from 0 to their target width. */
function growBars(root) {
  const targets = root.querySelectorAll('[data-w]');
  requestAnimationFrame(() => requestAnimationFrame(() => targets.forEach(el => { el.style.width = el.dataset.w; })));
}

let countObserver = null;

/** Count KPI numbers up from zero once they scroll into view. data-count = target,
 *  data-dec = decimals, data-fmt = pct|pm|plain, data-of = denominator ("88/121"). */
function countUp(root) {
  const run = el => {
    const to = +el.dataset.count, dec = +(el.dataset.dec || 0), fmt = el.dataset.fmt || 'plain';
    const show = v => {
      const n = v.toFixed(dec);
      el.textContent = fmt === 'pct' ? `${n}%` : fmt === 'pm' ? `±${n}` : el.dataset.of ? `${n}/${el.dataset.of}` : n;
    };
    const t0 = performance.now(), dur = 1200;
    const step = now => {
      const k = Math.min(1, Math.max(0, (now - t0) / dur)), eased = 1 - Math.pow(1 - k, 3);
      show(to * eased);
      if (k < 1) requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  };
  // Reduced motion / old browsers: the final value is already the element's text.
  if (REDUCED_MOTION || !('IntersectionObserver' in window)) return;
  countObserver ??= new IntersectionObserver(entries => entries.forEach(e => {
    if (e.isIntersecting) { countObserver.unobserve(e.target); run(e.target); }
  }), {rootMargin: '0px 0px -40px 0px'});
  root.querySelectorAll('[data-count]').forEach(el => {
    el.textContent = el.textContent.replace(/[\d.]+/, '0');  // "73%" -> "0%", "88/121" -> "0/121"
    countObserver.observe(el);
  });
}

/** Subtle 3D tilt that follows the pointer (desktop only, off with reduced motion). */
function tilt(el, max = 5) {
  if (REDUCED_MOTION || !FINE_POINTER) return el;
  el.addEventListener('pointermove', e => {
    const b = el.getBoundingClientRect(), x = (e.clientX - b.left) / b.width - 0.5, y = (e.clientY - b.top) / b.height - 0.5;
    el.style.transform = `perspective(900px) rotateX(${(-y * max).toFixed(2)}deg) rotateY(${(x * max).toFixed(2)}deg) translateY(-2px)`;
  });
  el.addEventListener('pointerleave', () => { el.style.transform = ''; });
  return el;
}

// ---------------------------------------------------------------- tooltip
const tip = document.getElementById('tip');
function showTip(evt, rows) {
  tip.replaceChildren(...rows.map((r, i) => {
    const d = h('div', {class: r.cls || (i === 0 ? 't-val' : 't-sub')});
    if (r.key) { d.classList.add('t-row'); d.append(h('span', {class: 'key', style: `background:${r.key}`})); }
    d.append(r.text);
    return d;
  }));
  tip.hidden = false;
  const pad = 14, w = tip.offsetWidth, ht = tip.offsetHeight;
  let x = evt.clientX + pad, y = evt.clientY + pad;
  if (x + w > innerWidth - 8) x = evt.clientX - w - pad;
  if (y + ht > innerHeight - 8) y = evt.clientY - ht - pad;
  tip.style.left = x + 'px'; tip.style.top = y + 'px';
}
const hideTip = () => { tip.hidden = true; };
/** Attach the same tooltip to hover and keyboard focus. */
function hover(node, rowsFn) {
  node.addEventListener('pointermove', e => showTip(e, rowsFn()));
  node.addEventListener('pointerleave', hideTip);
  node.addEventListener('focus', () => { const b = node.getBoundingClientRect(); showTip({clientX: b.left + b.width / 2, clientY: b.bottom}, rowsFn()); });
  node.addEventListener('blur', hideTip);
  return node;
}

// ---------------------------------------------------------------- toast
const toastEl = document.getElementById('toast');
let toastTimer;
function showToast(msg, kind, ms) {
  toastEl.textContent = msg;
  toastEl.className = 'toast' + (kind ? ' ' + kind : '');
  toastEl.hidden = false;
  clearTimeout(toastTimer);
  if (ms) toastTimer = setTimeout(() => { toastEl.hidden = true; }, ms);
}

// ---------------------------------------------------------------- site mode
/** Which build this is: 'local' (desktop app), 'live' (public site) or 'preview' (test link). */
const SITE = D.site || {mode: 'local', cloud_sync: false, firestore: null};
const PUBLIC = SITE.mode !== 'local';
/** True when the page is served by scripts/serve.py (Refresh / local contact form work). */
const SERVED = !PUBLIC && location.protocol.startsWith('http');
