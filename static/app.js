'use strict';
const $ = (s, r = document) => r.querySelector(s);
const view = $('#view'), cmd = $('#cmd'), suggest = $('#suggest');
const esc = v => String(v ?? '').replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
const inApp = 'DeskAndroid' in window;  // the Android app, where the terminal runs on the phone itself
const link = u => /^https?:\/\//i.test(u || '') ? esc(u) : '#';
const store = {
  get(k, d) { try { return JSON.parse(localStorage.getItem('desk.' + k)) ?? d; } catch { return d; } },
  set(k, v) { try { localStorage.setItem('desk.' + k, JSON.stringify(v)); } catch { /* private mode */ } },
};

async function api(path, body) {
  let r;
  try {
    r = await fetch('/api/' + path, { method: body ? 'POST' : 'GET', headers: { 'X-Desk': '1', ...(body && { 'Content-Type': 'application/json' }) }, body: body && JSON.stringify(body) });
  } catch { throw new Error(inApp ? 'The terminal is not answering. Close the app and open it again.' : 'The terminal is not answering. Open Desk Terminal on the computer.'); }
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw Object.assign(new Error(typeof data.detail === 'string' ? data.detail : 'Something went wrong. Try again.'), { status: r.status });
  return data;
}

// The app shows the last answers at once, while the new ones are on their way.
let useKept = false;  // set while a page is first drawn from what was kept
const clockTime = t => new Date(t).toLocaleString('en-GB', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });  // the phone's own time
function reader() {
  const kept = useKept;
  return async path => {
    const old = kept ? store.get('kept.' + path, null) : null;
    if (old) return old.data;
    const data = await api(path);
    if (inApp && !path.startsWith('newsearch')) store.set('kept.' + path, { at: Date.now(), data });
    return data;
  };
}

// Each startup region follows its own data arrival. Repainting resumes the
// existing sweep instead of replaying it on a live update or a later visit.
const openingTimes = new Map();
const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)');
function unveil(region, root, rows, parts) {
  if (!root || !Element.prototype.animate) return;
  if (window.introHold) return void window.introHold.set(region, () => unveil(region, root, rows, parts));
  const now = performance.now();
  if (!openingTimes.has(region)) openingTimes.set(region, now);
  const age = now - openingTimes.get(region);
  if (age > 1600 || reducedMotion.matches || document.hidden) return;
  const bounds = root.getBoundingClientRect();
  const bottom = Math.min(innerHeight, bounds.bottom);
  let index = 0;
  const batches = [];
  for (const row of root.querySelectorAll(rows)) {
    const rect = row.getBoundingClientRect();
    if (rect.top >= bottom && region !== 'page') break;
    if (!rect.width || rect.top >= bottom || rect.bottom < bounds.top || rect.left >= innerWidth) continue;
    const items = parts ? [...row.querySelectorAll(parts)] : [];
    batches.push(items.length ? items : [row]);
    if (batches.length >= 36) break;
  }
  for (const items of batches) {
    const stagger = Math.min(index++ * 35, 510);
    items.forEach((el, i) => {
      const delay = stagger + Math.min(i * 70, 315) - age;
      if (delay <= -760) return;
      const mask = 'linear-gradient(108deg, black 32%, transparent 68%)';
      const animation = el.animate([
        {maskImage:mask, maskSize:'360% 100%',maskPosition:'100% 0',opacity:0.1},
        {maskImage:mask, maskSize:'360% 100%',maskPosition:'0% 0',opacity:1}
      ], {duration:760, delay, fill:'backwards', easing:'cubic-bezier(.36,.1,.32,1)'});
      animation.id = 'startup-shadow';
    });
  }
}

// ---------- formatting
const fmt = (v, d = 2) => v == null ? '–' : v.toLocaleString('en-GB', { minimumFractionDigits: d, maximumFractionDigits: d });
const px = v => v == null ? '–' : fmt(v, Math.abs(v) < 10 ? (Math.abs(v) < 1 ? 4 : 3) : 2);
const signed = (v, d = 2) => v == null ? '–' : (v > 0 ? '+' : v < 0 ? '−' : '') + fmt(Math.abs(v), d);
const pct = v => v == null ? '–' : signed(v) + '%';
// Your own money and quantities turn into asterisks when hidden. Market prices and percentages stay.
const STARS = '*****';
const own = text => prefs.hideAmounts ? STARS : text;
const qty = v => own(v.toLocaleString('en-GB', { maximumFractionDigits: 6 }));
const eur = v => v == null ? '–' : prefs.hideAmounts ? '€' + STARS : (v < 0 ? '−' : '') + '€' + fmt(Math.abs(v));
const eurS = v => v == null ? '–' : (v > 0 && !prefs.hideAmounts ? '+' : '') + eur(v);
const big = v => { if (v == null) return '–'; const a = Math.abs(v); for (const [n, u] of [[1e12, 'T'], [1e9, 'B'], [1e6, 'M'], [1e3, 'K']]) if (a >= n) return fmt(v / n) + u; return fmt(v, a % 1 ? 2 : 0); };
const tone = v => v > 0 ? 'up' : v < 0 ? 'down' : '';
const day = s => s ? new Date(s + 'T12:00').toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' }) : '–';
const ago = t => { const m = Math.max(0, (Date.now() / 1000 - t) / 60); return m < 60 ? `${Math.round(m)} min ago` : m < 1440 ? `${Math.round(m / 60)} h ago` : `${Math.round(m / 1440)} d ago`; };
const num = s => { s = String(s).trim().replace(/[\s€$]/g, ''); if (!s) return null; const c = s.lastIndexOf(','), p = s.lastIndexOf('.'); return Number(c > p ? s.replace(/\./g, '').replace(',', '.') : s.replace(/,/g, '')); };
const miniStyles = [['line','Line'], ['area','Area'], ['bars','Bars'], ['step','Step line']];
function spark(a, up, style) {
  if (!a || a.length < 2) return '<span></span>';
  const lo = Math.min(...a), hi = Math.max(...a), colour = up ? 'var(--up)' : 'var(--down)';
  const height = v => hi === lo ? 8 : +(1 + 14 * (v - lo) / (hi - lo)).toFixed(2);
  const x = i => +(i * 46 / (a.length - 1)).toFixed(2);
  const path = a.map((v, i) => (i === 0 ? 'M0 ' : style === 'step' ? 'H' + x(i) + 'V' : 'L' + x(i) + ' ') + (16 - height(v))).join('');
  let shape = '<path d="' + path + '" fill="none" stroke="currentColor" stroke-width="1.3"/>';
  if (style === 'area') shape = '<path d="' + path + 'V16H0Z" fill="currentColor" opacity=".29"/>' + shape;
  if (style === 'bars') {
    const n = Math.min(16, a.length), w = 46 / n;
    shape = Array.from({length: n}, (_, i) => {
      const h = height(a[Math.round(i * (a.length - 1) / (n - 1))]);
      return '<rect x="' + i*w + '" y="' + (16-h) + '" width="' + (w-.8) + '" height="' + h + '" fill="currentColor"/>';
    }).join('');
  }
  return '<svg class="spark" viewBox="0 0 46 16" aria-hidden="true" style="color:' + colour + '">' + shape + '</svg>';
}
// The Android shell keeps its own tabs even in landscape.
const small = matchMedia(inApp ? 'all' : '(max-width: 820px)');
if (small.matches) $('#cmd').placeholder = 'Search';
const wait = t => `<p class="wait">${t}</p>`;
const symBtn = (s, fn = 'GP') => `<button class="linkish tk" data-go="${esc(s)} ${fn}">${esc(code(s))}</button>`;

// ---------- names: what you call a symbol, and a stand-in for the ones that are only an ISIN
const ISIN_LIKE = /^[A-Z]{2}[A-Z0-9]{9}[0-9](\.[A-Z]{1,3})?$/;
const ownName = s => prefs.names?.[s] || {};
// An asterisk marks the code of what the security follows, not its own ticker.
const code = s => ownName(s).code || board?.codes?.[s] || s;
const nameOf = (s, name) => ownName(s).name || name;

// ---------- functions
const FN = {
  // The overview page of the Android app: home.js draws it.
  ...(inApp && { HOME: { name: 'Home', run: (alive, quiet) => showHome(alive, quiet), live: 120, kept: () => homeKept() } }),
  PORT: { name: 'Portfolio', run: showPortfolio, live: 120, kept: () => imported ? null : ['portfolio', 'trades'] },
  SINC: { name: 'Since last visit', run: showSince, live: 120 },
  DIV: { name: 'Dividends', run: showDividends },
  PIE: { name: 'Breakdown', run: showBreakdown },
  ALRT: { name: 'Alerts', run: showAlerts },
  MON: { name: 'Live wall', run: showWall },
  HEAT: { name: 'Market map', run: showHeat, live: 90 },
  MOV: { name: 'Movers', run: showMovers, live: 120 },
  NEWS: { name: 'News', run: showNews, live: 60, ask: 1, kept: () => state.query ? null : [topic === 'My shares' ? 'news/mine' : 'topic/' + topic] },
  VOL: { name: 'Volatility', run: showVolatility },
  HOUR: { name: 'NYSE hours', run: showHours },
  ECO: { name: 'Calendar', run: showCalendar },
  GP: { name: 'Chart', sym: 1, run: showChart, live: 60 },
  IV: { name: 'Implied volatility', sym: 1, run: showImplied },
  DES: { name: 'Company', sym: 1, run: showProfile },
  FA: { name: 'Financials', sym: 1, run: showFinancials },
  CN: { name: 'Company news', sym: 1, run: showCompanyNews },
  CF: { name: 'SEC filings', sym: 1, run: showFilings },
  INS: { name: 'Insider trades', sym: 1, run: showInsiders },
  SRCH: { name: 'Research', run: showSearch, ask: 1 },
  SCR: { name: 'Screener', run: showScreener },
  COMP: { name: 'Compare', run: showCompare },
  RULE: { name: '−60% rule', run: showRule },
  HOLD: { name: 'Big holders', run: showHolders },
  SQL: { name: 'Database', run: showSql },
  IMPH: { name: 'Import help', run: showImportHelp },
  SET: { name: 'Customize', run: showCustomize },
  HELP: { name: 'Help', run: showHelp },
};

// ---------- preferences, shared by the computer and the phone
const NEWYORK = 'America/New_York', HERE_TZ = Intl.DateTimeFormat().resolvedOptions().timeZone;
const FAST = ['Commodity funds', 'US index ETFs'];
const OPTIONAL = ['Futures', 'US indices', 'Europe & Asia', 'Rates & FX'];
const DEFAULTS = { quoteLayout: 1, groupMenu: true, tucked: false, phonePrices: true, home: 'PORT', homeCards: [], homeOff: ['watch'], tz: NEWYORK, clocks: [HERE_TZ], menu: [], menuOff: [], panels: [...FAST], panelsOff: [...OPTIONAL], rows: {}, rowsOff: [], tape: true, board: true, news: true, appTabs: ['PORT', 'NEWS', 'GP', 'HEAT'], tabs: ['PORT', 'PIE', 'NEWS'], newsOff: [], newsSeen: [], newsPlan: 0,
  panelsOn: [], swap: false, boardW: 318, newsW: 350, greeting: 'Welcome', trader: 'Trader', boardPeriod: '1D', wallSymbols: [], wallCols: 'auto', mini: 'line', miniGroups: {}, qname: 'name', qspark: true, qprice: true, qpct: true,
  newsTopic: 'All', newsTagged: false, newsWords: {}, newsSource: true, newsTags: true, newsSize: 'normal', widgetNews: 'All', widgetText: 'normal', newsAlerts: false, newsAlertOff: [], newsAlertSince: 0,
  tapeMode: 'panels', tapeSets: [], tapeOff: [], tapeOwn: [], tapeSpeed: 'normal', tapePrice: true, tapePct: true, colours: 'gold', bgLight: '100', goldPlan: 0, qsub: 'other', names: {}, awayAfter: '30', dividendTax: '0', peek: true, hideAmounts: false, ruleDrop: '60', chartSource: 'desk', myPosition: true, chartSize: 'large', chartNews: false, volOff: [], keepVol: true, marks: [], insight: true, indicators: structuredClone(STANDARD_INDICATORS) };
// The line below the all-time high that each person chooses; 60% until they change it.
const ruleDrop = () => { const n = Number(String(prefs.ruleDrop).replace(',', '.')); return n >= 1 && n <= 99 ? n : 60; };
const ruleName = () => `−${ruleDrop()}%`;
const ruleForm = () => `<form class="edit ruleForm"><label>Your line: % below the all-time high<input data-pref="ruleDrop" inputmode="decimal" size="4" value="${ruleDrop()}"></label></form>`;
const MINE = 'My portfolio';  // a panel that stays off until it is switched on
let prefs = { ...DEFAULTS, ...store.get('prefs', {}) }, sources = [], sourceGroups = {}, topics = ['Markets'];
const takePrefs = d => { const p = d.prefs || {}; for (const k in DEFAULTS) prefs[k] = p[k] != null && typeof p[k] === typeof DEFAULTS[k] && Array.isArray(p[k]) === Array.isArray(DEFAULTS[k]) ? p[k] : structuredClone(DEFAULTS[k]); prefs.indicators = cleanIndicators(prefs.indicators); try { new Date().toLocaleString('en-GB', { timeZone: prefs.tz }); } catch { prefs.tz = NEWYORK; } sources = d.sources; sourceGroups = d.groups;
  // A new install of the app starts on Home. Whoever already used it keeps their first page.
  if (inApp && !p.newsPlan) { prefs.home = 'HOME'; prefs.phonePrices = false; }
  // Only the main news is on at the start. Sources that arrive later follow the same rule and never touch the choices already made.
  const fresh_ = sources.filter(x => !prefs.newsPlan || !prefs.newsSeen.includes(x.id));
  prefs.newsOff = [...new Set([...prefs.newsOff.filter(id => sources.some(x => x.id === id)), ...fresh_.filter(x => x.group !== 'main').map(x => x.id)])];
  // Migrate once without changing watchlists, alerts or holdings.
  const migrate = !p.quoteLayout;
  if (migrate) {
    prefs.panels = [...FAST, ...prefs.panels.filter(t => !FAST.includes(t))];
    prefs.panelsOff = [...new Set([...prefs.panelsOff, ...OPTIONAL])];
  }
  // Gold and black became the theme everyone starts on. Blue was the default until then, so it moves over once; Amber was always a choice.
  const toGold = !prefs.goldPlan;
  if (toGold) { if (prefs.colours === 'blue') prefs.colours = 'gold'; prefs.goldPlan = 1; }
  const save = toGold || migrate || !prefs.newsPlan || fresh_.length; prefs.newsPlan = 1; prefs.newsSeen = sources.map(x => x.id); if (save) savePrefs();
  topics = d.topics; store.set('prefs', prefs); };
let saving = Promise.resolve();
function savePrefs() { store.set('prefs', prefs); const copy = structuredClone(prefs); return saving = saving.catch(() => 0).then(() => api('ui', copy)).catch(e => { $('#status').textContent = 'Not saved: ' + e.message; }); }
// The saved order first, then whatever is new since then.
const arrange = (all, order) => [...order.filter(k => all.includes(k)), ...all.filter(k => !order.includes(k))];
const at = (t, o) => new Date(t * 1000).toLocaleString('en-GB', { timeZone: prefs.tz, ...o });
const city = z => z === 'UTC' ? 'UTC' : z.split('/').pop().replace(/_/g, ' ');
const zoneName = () => city(prefs.tz) + ' time';
const PAGES = Object.keys(FN).filter(k => k !== 'SET');  // Customize has its own button, always visible
// Related pages share one button. A page that is new and not listed here goes under More.
const GROUPS = [
  ['Portfolio', ['PORT', 'SINC', 'DIV', 'PIE', 'ALRT', 'IMPH']],
  ['Markets', ['MON', 'HEAT', 'MOV', 'VOL', 'HOUR', 'ECO', 'SCR', 'COMP', 'RULE']],
  ['Company', ['GP', 'DES', 'FA', 'CN', 'CF', 'INS', 'IV']],
  ['News & research', ['NEWS', 'SRCH', 'HOLD']],
  ['More', ['SQL', 'HELP']],
];
const groupOf = k => (GROUPS.find(g => g[1].includes(k)) || GROUPS.at(-1))[0];
const shownPages = () => arrange(PAGES, prefs.menu).filter(k => !prefs.menuOff.includes(k));
const pageButton = k => `<button data-fn="${k}"><b>${k}</b>${FN[k].name}</button>`;
// The phone menu and Help share categories. Only the open category needs its rows.
const phoneSections = [
  ['My money', 'PORT', ['HOME', 'PORT', 'SINC', 'DIV', 'PIE', 'ALRT', 'IMPH']],
  ['Markets', 'MOV', ['board', 'MON', 'HEAT', 'MOV', 'NEWS', 'VOL', 'HOUR', 'ECO', 'RULE']],
  ['Company pages', 'DES', ['GP', 'DES', 'FA', 'CN', 'IV', 'CF', 'INS']],
  ['Research', 'SRCH', ['SRCH', 'SCR', 'COMP', 'HOLD', 'SQL']],
  ['Settings', 'SET', ['SET']],
];
const phoneLabel = k => k === 'board' ? 'Prices' : FN[k].name;
function phoneDirectory(root, pages, row, icon = () => '') {
  const groups = phoneSections.map(([title, key, keys]) =>
    [title, key, pages.filter(k => keys.includes(k))]).filter(([, , items]) => items.length);
  root.innerHTML = groups.map(([title, key, items]) => {
    const hint = items.slice(0, 3).map(phoneLabel).join(' · ');
    const id = root.id + '-' + key;
    return `<section><button class="topic" aria-expanded="false" aria-controls="${id}">${icon(key)}<span>${title}<small>${esc(hint)}</small></span></button><div id="${id}" hidden></div></section>`;
  }).join('') + (pages.includes('HELP') ? row('HELP') : '');
  root.querySelectorAll('.topic').forEach((button, i) => {
    button.onclick = () => {
      const current = root.querySelector('.topic[aria-expanded=true]');
      if (current) {
        current.setAttribute('aria-expanded', 'false');
        current.nextElementSibling.hidden = true;
        current.nextElementSibling.replaceChildren();
      }
      if (current === button) return;
      button.setAttribute('aria-expanded', 'true');
      const list = button.nextElementSibling;
      list.innerHTML = groups[i][2].map(row).join('');
      list.hidden = false;
      if (root.id === 'functions') markMenu();
      button.scrollIntoView({ block: 'nearest' });
    };
  });
}
function phoneMenu(nav, row, icon) {
  const pages = shownPages();
  if (inApp && !prefs.appTabs.includes('board')) pages.unshift('board');
  nav.classList.add('directory');
  phoneDirectory(nav, pages, row, icon);
}
function markMenu() {
  for (const b of document.querySelectorAll('nav button, #gear, #menulist button')) {
    if (b.dataset.fn === state.fn || (b.dataset.menu && b.dataset.menu === groupOf(state.fn))) b.setAttribute('aria-current', 'page');
    else b.removeAttribute('aria-current');
  }
}
let openGroup = '';
function closeMenu() {
  openGroup = ''; $('#menulist').hidden = true;
  document.querySelectorAll('[data-menu]').forEach(b => b.setAttribute('aria-expanded', 'false'));
}
function openMenu(button) {
  closeMenu(); openGroup = button.dataset.menu; button.setAttribute('aria-expanded', 'true');
  const list = $('#menulist'), box = button.getBoundingClientRect();
  list.innerHTML = shownPages().filter(k => groupOf(k) === openGroup).map(pageButton).join('');
  list.hidden = false;
  list.style.top = box.bottom + 'px';
  list.style.left = Math.max(0, Math.min(box.left, innerWidth - list.offsetWidth - 4)) + 'px';
  markMenu();
}
function paintNav() {
  if (inApp) return;  // phone.js draws the app's own page of buttons
  const nav = $('#functions'), pages = shownPages(), phone = small.matches, inTop = prefs.groupMenu && innerWidth >= 1500;
  closeMenu();
  // A wide window has room for the menu beside the search box, which leaves the rows below to the page.
  if (inTop) $('header').insertBefore(nav, $('#command')); else $('#barsIn').prepend(nav);
  document.body.classList.toggle('navtop', inTop);
  nav.classList.remove('directory');
  if (phone && prefs.groupMenu) {
    phoneMenu(nav, pageButton);
    markMenu();
    return;
  }
  const groups = GROUPS.map(([name]) => [name, pages.filter(k => groupOf(k) === name)]).filter(g => g[1].length);
  nav.innerHTML = !prefs.groupMenu
    ? pages.map(k => `<button data-fn="${k}" draggable="true" data-drag="menu" data-key="${k}"><b>${k}</b>${FN[k].name}</button>`).join('')
    : groups.map(([name]) => `<button data-menu="${name}" aria-haspopup="true" aria-expanded="false">${name}<i aria-hidden="true">▾</i></button>`).join('');
  markMenu();
}
function paintTuck() {
  const on = prefs.tucked && !inApp, label = on ? 'Keep the menu and ticker on screen' : 'Tuck away the menu and ticker', b = $('#tuck');
  document.body.classList.toggle('tucked', on);
  b.setAttribute('aria-pressed', on); b.setAttribute('aria-label', label); b.title = label;
}
$('#tuck').onclick = () => { prefs.tucked = !prefs.tucked; savePrefs(); paintMenu(); };
document.addEventListener('pointerdown', e => { if (openGroup && !e.target.closest('#menulist, [data-menu]')) closeMenu(); });
document.addEventListener('keydown', e => { if (e.key === 'Escape' && openGroup) { const b = document.querySelector(`[data-menu="${openGroup}"]`); closeMenu(); b?.focus(); } });
$('#functions').addEventListener('pointerover', e => { const b = e.target.closest('[data-menu]'); if (b && openGroup && e.pointerType === 'mouse' && b.dataset.menu !== openGroup) openMenu(b); });
function paintMenu() {
  FN.RULE.name = `${ruleName()} rule`;
  paintNav(); paintTuck();
  const short = { PORT: 'Portfolio', PIE: 'Breakdown', NEWS: 'News', GP: 'Chart', board: 'Prices' };
  // The app has four buttons of its own choice and More; a browser has three, Prices and All.
  const keys = inApp ? prefs.appTabs.filter(k => k === 'board' || FN[k]).slice(0, 4) : [...prefs.tabs.filter(k => FN[k]).slice(0, 3), 'board'];
  $('#tabs').innerHTML = [...keys.map(k => `<button data-tab="${k}">${short[k] || FN[k].name}</button>`), `<button data-tab="menu">${inApp ? 'More' : 'All'}</button>`].join('');
  $('#tape').hidden = !prefs.tape; paintColumns(); paintEye(); paintColours();
}
function paintColours() {
  const root = document.documentElement, gold = prefs.colours === 'gold';
  for (const name of ['amber', 'gold']) root.classList.toggle(name, prefs.colours === name);
  // Background brightness: gold covers its picture with a darker veil, the plain themes shade their own colours.
  const light = ['100', '75', '50', '25', '0'].includes(prefs.bgLight) ? prefs.bgLight / 100 : 1;
  root.style.removeProperty('--bg'); root.style.removeProperty('--panel');
  root.style.setProperty('--veil', `rgb(5 4 3 / ${1 - light})`);
  if (!gold && light < 1) for (const v of ['--bg', '--panel']) {
    const hex = getComputedStyle(root).getPropertyValue(v).trim();
    root.style.setProperty(v, '#' + hex.slice(1).match(/../g).map(c => Math.round(parseInt(c, 16) * light).toString(16).padStart(2, '0')).join(''));
  }
  const bg = getComputedStyle(root).getPropertyValue('--bg').trim();
  // Gold lets its background show through the charts.
  LOOK.layout.background.color = gold ? 'transparent' : bg;
  LOOK.grid.vertLines.color = LOOK.grid.horzLines.color = gold ? '#ffce5114' : '#18181b';
  $('meta[name=theme-color]').content = bg;
}
function paintEye() {
  const b = $('#eye'), on = prefs.hideAmounts, label = on ? 'Show my amounts' : 'Hide my amounts';
  b.setAttribute('aria-pressed', on); b.setAttribute('aria-label', label); b.title = label;
  document.body.classList.toggle('veiled', on);
}
const wide = () => !inApp && innerWidth > 1250;
function paintColumns() {
  const b = $('#board'), n = $('#news'), grid = $('#grid'), phone = small.matches, showB = prefs.board, showN = prefs.news && wide() && (state.fn !== 'GP' || prefs.chartNews);
  b.hidden = !prefs.board && !phone; n.hidden = !prefs.news || (!phone && state.fn === 'GP' && !prefs.chartNews);
  $('[data-split=board]').hidden = phone || !showB; $('[data-split=news]').hidden = phone || !showN;
  const cols = [[prefs.qspark, phone ? 56 : 46], [prefs.qprice, phone ? 84 : 74], [prefs.qpct, phone ? 72 : 62]];
  b.style.setProperty('--cols', ['minmax(0,1fr)', ...cols.filter(c => c[0]).map(c => c[1] + 'px')].join(' '));
  b.className = [!prefs.qspark && 'nospark', !prefs.qprice && 'noprice', !prefs.qpct && 'nopct'].filter(Boolean).join(' ');
  n.className = 'size-' + prefs.newsSize;
  if (phone) { grid.style.gridTemplateColumns = ''; return; }
  const room = innerWidth - 400 - (showB ? 6 : 0) - (showN ? 6 : 0), fit = (w, other) => Math.round(Math.max(170, Math.min(w, room - other)));
  const bw = showB ? fit(Math.max(boardMinimum(),prefs.boardW), showN ? 170 : 0) : 0, nw = showN ? fit(prefs.newsW, bw) : 0;
  const left = showB ? [`${bw}px`, '6px'] : [], right = showN ? ['6px', `${nw}px`] : [];
  grid.style.gridTemplateColumns = (prefs.swap ? [...right.reverse(), 'minmax(0,1fr)', ...left.reverse()] : [...left, 'minmax(0,1fr)', ...right]).join(' ');
  const order = prefs.swap ? { board: 5, bs: 4, view: 3, ns: 2, news: 1 } : { board: 1, bs: 2, view: 3, ns: 4, news: 5 };
  b.style.order = order.board; $('[data-split=board]').style.order = order.bs; view.style.order = order.view; $('[data-split=news]').style.order = order.ns; n.style.order = order.news;
}
function boardMinimum() { return 94 + (prefs.qspark ? 53 : 0) + (prefs.qprice ? 81 : 0) + (prefs.qpct ? 69 : 0); }
function clampWidth(which, w) {
  const other = $('#' + (which === 'board' ? 'news' : 'board')).offsetWidth;
  const max = innerWidth - 400 - other - (other ? 12 : 6);
  return Math.round(Math.max(which === 'board' ? Math.max(170,boardMinimum()) : 190,Math.min(w,900,max)));
}
function setWidth(which, w) {
  prefs[which + 'W'] = clampWidth(which,w);
  paintColumns(); savePrefs();
}
// The keyboard and browser controls change height without changing the layout.
let menuWidth = innerWidth, phoneLayout = small.matches;
addEventListener('resize', () => {
  if (menuWidth === innerWidth) return;
  menuWidth = innerWidth;
  paintMenu(); paintTabs();
  if (phoneLayout !== small.matches) {
    phoneLayout = small.matches;
    if (board) paintBoard();
    if (state.fn === 'HELP') showHelp();
  }
});

let state = store.get('state', { fn: 'PORT', symbol: 'NVDA' });
if (!FN[state.fn]) state = { fn: 'PORT', symbol: 'NVDA' };
let pane = '', active = null, turn = 0, chart = null, held = new Set(), board = null;

let depth = history.state?.depth || 0;  // how many pages can be walked back
const remember = () => history.replaceState({ ...state, depth, y: view.scrollTop }, '');  // not used in the app: phone.js keeps its own trail
const paintBack = () => { $('#goback').disabled = !depth; };
function go(fn, symbol = state.symbol, query = '') {
  const moved = fn !== state.fn || symbol !== state.symbol || (query || '') !== (state.query || '');
  if (moved && !inApp) remember();
  pane = ''; state = { fn, symbol, query };
  if (moved && !inApp) { depth++; history.pushState({ ...state, depth }, ''); }
  store.set('state', state);
  paintBack(); render();
}
$('#goback').onclick = () => history.back();
history.scrollRestoration = 'manual';
addEventListener('popstate', async e => {
  const past = e.state;
  if (!past || !FN[past.fn]) return;
  pane = ''; depth = past.depth; state = { fn: past.fn, symbol: past.symbol, query: past.query };
  store.set('state', state); closeMenu(); paintBack();
  const shown = render(), mine = turn;
  await shown;
  if (mine === turn) view.scrollTop = past.y || 0;
});
let boardScroll = 0;
function paintTabs() {
  const previous = document.body.dataset.pane;
  if (small.matches && previous === 'board' && pane !== 'board') boardScroll = $('#board').scrollTop;
  document.body.dataset.pane = pane;
  if (board && previous !== pane) {
    if (small.matches && (pane === 'board' || previous === 'board')) paintBoard();
    if (small.matches && pane === 'board') $('#board').scrollTop = boardScroll;
    if (previous === 'menu') paintTape();
  }
  const bar = [...document.querySelectorAll('#tabs button')], keys = bar.map(b => b.dataset.tab);
  // A page without a button of its own lights its parent: the breakdown under Portfolio, a company under Chart.
  const here = keys.includes(state.fn) || !inApp ? state.fn : state.fn === 'PIE' ? 'PORT' : FN[state.fn]?.sym ? 'GP' : state.fn;
  const lit = pane ? (keys.includes(pane) ? pane : 'menu') : keys.includes(here) ? here : 'menu';
  bar.forEach(b => { const on = b.dataset.tab === lit; if (on) b.setAttribute('aria-current', 'page'); else b.removeAttribute('aria-current'); });
}
async function render(quiet) {
  const my = ++turn, f = FN[state.fn];
  const edit = state.fn === 'SET';
  document.body.classList.toggle('editing',edit);
  document.querySelectorAll('.split').forEach(bar => { bar.tabIndex = edit ? 0 : -1; bar.setAttribute('aria-disabled', String(!edit)); });
  $('#active').textContent = code(state.symbol);
  document.body.dataset.chartsize = prefs.chartSize; paintColumns();
  document.title = (f.sym ? code(state.symbol) + ' ' : '') + f.name + ' | Desk Terminal';
  closeMenu(); markMenu();
  paintTabs(); if (board && !small.matches) paintBoard();
  // Pressing something on the page that is already open keeps it on screen until the new figures arrive.
  const where = [state.fn, state.symbol, state.query].join('|'), moved = view.dataset.where !== where;
  const kept = !quiet && view.dataset.page === state.fn;
  if (!quiet) { view.dataset.page = state.fn; view.dataset.where = where; view.classList.toggle('busy', kept); }
  if (kept && moved) { active = null; refill = null; follow(f.sym ? [state.symbol] : []); view.scrollTop = 0; }
  if (!quiet && !kept) { heatCells.clear(); dropChart(); dropWall(); folio = null; follow(f.sym ? [state.symbol] : []); view.innerHTML = wait(f.wait || 'Loading ' + f.name.toLowerCase()); view.scrollTop = 0; }
  try {
    const alive = () => my === turn, paths = !quiet && !kept && inApp ? f.kept?.() : null, saved = paths?.map(path => store.get('kept.' + path, null));
    if (saved?.every(Boolean)) {
      useKept = true;
      const drawn = f.run(alive);  // the page takes its reader before its first pause
      useKept = false;
      try { await drawn; } catch { paths.forEach(path => store.set('kept.' + path, null)); if (alive()) { delete view.dataset.page; render(); } return; }
      if (!alive()) return;
      const when = clockTime(Math.min(...saved.map(k => k.at)));
      view.insertAdjacentHTML('afterbegin', `<p class="note saved" role="status">Saved ${when}. Updating…</p>`);
      try { await f.run(alive, true); } catch { if (alive()) $('.saved', view)?.replaceChildren(`Saved ${when}. Not updated.`); }
      return;
    }
    await f.run(alive, quiet);
    if (my === turn) view.classList.remove('busy');
    if (my === 1 && turn === my) {
      unveil('page', view, '.top, tbody tr, .stories .story, #wall section>button, #heat button, #heat .sec',
        ':scope > td:not(:has(button[data-edit])), :scope > b, :scope > i, :scope > span, :scope > div > h1, :scope > div > p, :scope > .price > *');
    }
  }
  catch (e) {
    if (my !== turn || quiet) return;
    view.classList.remove('busy'); delete view.dataset.page;
    dropChart();
    if (e.status === 428) return askContact(e.message);
    view.innerHTML = `<h1>${esc(f.sym ? state.symbol : f.name)}</h1><p class="empty">${esc(e.message)}</p><div><button class="btn" id="retry">Try again</button></div>`;
    $('#retry').onclick = () => render();
  }
}
let stopDrawing = () => {};  // takes the ruler and the drawings off the price chart
function dropChart() { active = null; redrawIndicators = null; stopDrawing(); stopDrawing = () => {}; if (chart) { chart.remove(); chart = null; } }

const chg = q => `${signed(q.change, Math.abs(q.price) < 10 ? 3 : 2)} (${pct(q.pct)})`;
// The price change over the period picked on the chart, measured from the close before it.
const sinceQuote = (price, base) => ({ price, change: price - base, pct: (price / base - 1) * 100 });
const periodChange = (price, p) => {
  const q = sinceQuote(price, p.base);
  return `<span class="fig"><b class="move">${q.pct > 0 ? '▲ ' : q.pct < 0 ? '▼ ' : ''}${fmt(Math.abs(q.pct))}%</b><span>${signed(q.change, Math.abs(q.price) < 10 ? 3 : 2)}</span></span> <span class="dim">${PERIODS[p.range]}, since ${day(p.since)}</span>`;
};
const totalChange = (price, p) => `<span class="dim">With dividends</span> <span class="${tone(price + p.dividends - p.base)}">${pct(((price + p.dividends) / p.base - 1) * 100)}</span>`;
const peekButton = s => prefs.peek ? `<button class="btn peek" data-peek="${esc(s)}" aria-expanded="false" aria-controls="peek">Details ▾</button>` : '';
async function heading(extra = '', period = null) {
  let q = await api('quote/' + encodeURIComponent(state.symbol)).catch(() => null);
  if (!q) return `<div class="top"><div class="who"><h1>${esc(code(state.symbol))}</h1>${peekButton(state.symbol)}</div>${extra}</div>`;
  if (isNewer(live.get(q.symbol), q)) q = {...q, ...live.get(q.symbol)};
  const watched = board?.watchlist.some(r => r.symbol === q.symbol);
  const p = await period;
  const day1 = `data-chg="${esc(q.symbol)}" class="${tone(q.pct)}">${chg(q)}`;
  const changes = p?.base && q.price != null
    ? `<small data-since="${esc(q.symbol)}" data-base="${p.base}" data-period="${p.range}" data-from="${p.since}" class="${tone(q.price - p.base)}">${periodChange(q.price, p)}</small>${p.dividends > 0 ? `<small data-total="${esc(q.symbol)}" data-base="${p.base}" data-dividends="${p.dividends}">${totalChange(q.price, p)}</small>` : ''}<small><span class="dim">Day</span> <span ${day1}</span></small>`
    : `<small ${day1}</small>`;
  return `<div class="top"><div class="who"><h1>${esc(nameOf(q.symbol, q.name))}</h1>${peekButton(q.symbol)}<p>${esc(code(q.symbol))}${code(q.symbol) === q.symbol ? '' : ` (${esc(q.symbol)})`}${ISIN_LIKE.test(q.symbol) ? ' <button class="linkish" data-set-tab="names">Rename</button>' : ''}, <span data-when="${esc(q.symbol)}">${when(q)}</span></p></div>
    <div class="price"><span data-px="${esc(q.symbol)}">${px(q.price)}</span> <small>${esc(q.currency || '')}</small>${changes}</div>
    <button class="btn" data-watch="${esc(q.symbol)}" data-remove="${watched ? 1 : ''}">${watched ? 'Remove from watchlist' : 'Add to watchlist'}</button><button class="btn" data-bell="${esc(q.symbol)}">Set an alert</button>${extra}</div>`;
}

// ---------- events on the chart
const MARKS = { trades: ['My trades', 'T', '#ffa028'], earnings: ['Earnings', 'E', '#c792ea'], filings: ['Filings', 'F', '#7ab8ff'], news: ['News', 'N', '#e8e4da'] };
const markButtons = () => Object.entries(MARKS).map(([k, [n]]) => `<button class="btn" data-mark="${k}" aria-pressed="${prefs.marks.includes(k)}">${n}</button>`).join('');
const stampOf = (t, zone) => new Date(t * 1000).toLocaleString('en-GB', { timeZone: zone, weekday: 'short', day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' });

// The candle an event belongs to. Outside trading hours it keeps a slot of its own at its real time.
function slotOf(e, d) {
  if (!d.intraday) {
    if (d.size === '1mo') return e.day.slice(0, 8) + '01';
    if (d.size === '1w') { const w = new Date(e.day); w.setUTCDate(w.getUTCDate() - (w.getUTCDay() + 6) % 7); return w.toISOString().slice(0, 10); }
    return e.day;
  }
  if (e.at == null) return null;  // a date without a time is never given one
  const now = e.at + d.offset, b = d.bars;
  if (now < b[0][0] - 43200) return null;  // before the period shown
  let lo = 0, hi = b.length;
  while (lo < hi) { const m = (lo + hi) >> 1; if (b[m][0] <= now) lo = m + 1; else hi = m; }
  const at = b[lo - 1]?.[0], slot = Math.floor(now / d.step) * d.step;
  if (at != null && now < at + d.step) return at;
  return at == null ? slot : Math.max(slot, at + d.step);
}

// Markers sit on a line of their own under the candles, so an event after the close widens the time axis.
function eventLayer(d, box) {
  const L = LightweightCharts, on = chart;
  const rail = on.addSeries(L.LineSeries, { priceScaleId: 'events', lineVisible: false, lastValueVisible: false, priceLineVisible: false, crosshairMarkerVisible: false });
  rail.priceScale().applyOptions({ scaleMargins: { top: .76, bottom: .2 } });
  const markers = L.createSeriesMarkers(rail, []);
  let found = { items: [], notes: [] }, slots = new Map(), undated = [], picked = null, extra = [];
  const first = () => d.intraday ? new Date(d.bars[0][0] * 1000).toISOString().slice(0, 10) : d.bars[0][0];
  // The user's own amounts follow the eye at the top.
  const title = e => e.kind === 'trades' ? `${e.side === 'buy' ? 'Bought' : 'Sold'} ${qty(e.quantity)}${e.euro == null ? '' : ` for ${eur(e.euro)}`}` : e.title;
  const line = e => `<li><span class="kind" style="color:${MARKS[e.kind][2]}">${MARKS[e.kind][0]}</span><time>${e.at == null ? `${day(e.day)}, no time recorded` : `${stampOf(e.at, prefs.tz)} ${esc(zoneName())}`}</time><p>${e.url ? `<a href="${link(e.url)}" target="_blank" rel="noopener noreferrer">${esc(title(e))}</a>` : esc(title(e))}<small>Source: ${e.kind === 'trades' ? `your entries, ${esc(e.source)}` : esc(e.source)}${e.detail ? `. ${esc(e.detail)}` : ''}</small></p></li>`;
  const panel = () => {
    const list = picked == null ? [] : slots.get(picked) || [];
    box.innerHTML = found.notes.map(n => `<p class="note">${esc(n)}</p>`).join('')
      + (list.length ? `<div class="bar"><b>${list.length === 1 ? '1 event' : list.length + ' events'} on this candle</b><button class="btn" data-marks-close="1">Close</button></div><ul class="events">${list.map(line).join('')}</ul>`
        : `<p class="note">${slots.size ? 'Press a marker to see what happened and where it comes from. T trade, E earnings, F filing, N news.' : 'No marked events in this period.'}</p>`)
      + (undated.length ? `<details><summary>${undated.length} with a date and no time, not placed on these candles</summary><ul class="events">${undated.map(line).join('')}</ul></details>` : '');
  };
  const draw = () => {
    slots = new Map(); undated = [];
    for (const e of found.items) {
      const k = slotOf(e, d);
      if (k == null) { if (e.at == null && e.day >= first()) undated.push(e); }
      else if (d.intraday || k >= d.bars[0][0]) slots.set(k, [...(slots.get(k) || []), e]);
    }
    const keys = [...slots.keys()].sort((a, b) => a < b ? -1 : 1), have = new Set(d.bars.map(b => b[0]));
    // Keep the same candles on screen while slots are added to the time axis.
    const view = on.timeScale().getVisibleLogicalRange(), times = [...new Set([...d.bars.map(b => b[0]), ...extra])].sort((a, b) => a < b ? -1 : 1);
    const from = view && times[Math.max(0, Math.ceil(view.from))], to = view && (view.to < times.length - 1 ? times[Math.floor(view.to)] : null);
    const added = keys.filter(k => !have.has(k) && !extra.includes(k));
    rail.setData(keys.map(time => ({ time, value: 0 })));
    markers.setMarkers(keys.map(time => {
      const kinds = [...new Set(slots.get(time).map(e => e.kind))];
      return { time, position: 'inBar', shape: 'circle', color: MARKS[kinds[0]][2], text: kinds.map(k => MARKS[k][1]).join('') };
    }));
    extra = keys.filter(k => !have.has(k));
    if (view && added.length) {
      const before = added.filter(k => k < from).length, inside = added.filter(k => k >= from && (to == null || k <= to)).length;
      on.timeScale().setVisibleLogicalRange({ from: view.from + before, to: view.to + before + inside });
    }
    panel();
  };
  const pressed = p => {
    if (!p.point) return;
    const x = on.timeScale();
    let best = null, gap = 14;  // a finger does not need to hit the exact column
    for (const k of slots.keys()) { const at = x.timeToCoordinate(k); if (at != null && Math.abs(at - p.point.x) < gap) { best = k; gap = Math.abs(at - p.point.x); } }
    if (best != null) { picked = best; panel(); box.scrollIntoView({ block: 'nearest', behavior: 'smooth' }); }
  };
  on.subscribeClick(pressed);
  forgetChartClicks.push(() => on.unsubscribeClick(pressed));
  box.onclick = e => { if (e.target.closest('[data-marks-close]')) { picked = null; panel(); } };
  box.innerHTML = '<p class="note">Loading events…</p>';
  api(`events/${encodeURIComponent(state.symbol)}?kinds=${prefs.marks.join(',')}`)
    .then(x => { if (chart !== on || !box.isConnected) return; found = x; draw(); })
    .catch(e => { if (chart === on) box.innerHTML = `<p class="note">Events: ${esc(e.message)}</p>`; });
  return bars => { d.bars = bars; if (found.items.length) draw(); };
}

// ---------- market insight
const insights = new Map();  // symbol: what was last shown, so that changing period does not blank it
let insightOpen = false;
function insightBody(d) {
  const item = n => `<li>${n.url ? `<a href="${link(n.url)}" target="_blank" rel="noopener noreferrer">${esc(n.title)}</a>` : esc(n.title)}<small><span class="src">${esc(n.source)}</span>, ${ago(n.time)}</small></li>`;
  const move = d.move ? `<p><b>Biggest day of the month:</b> <span class="${tone(d.move.pct)}">${pct(d.move.pct)}</span> on ${day(d.move.day)}.${d.move.items.length ? ' Headlines around that day:' : ' No headline found around that day.'}</p>${d.move.items.length ? `<ul>${d.move.items.map(item).join('')}</ul>` : ''}` : '';
  const more = (d.event ? `<p><b>Company event, ${day(d.event.date)}:</b> ${esc(d.event.title)}</p>` : '') + d.facts.map(f => `<p>${esc(f)}</p>`).join('') + move
    + (d.items.length ? `<p><b>Recent headlines</b></p><ul>${d.items.map(item).join('')}</ul>` : '');
  const lead = d.summary.join(' ') || (d.event ? d.event.title : d.items[0]?.title);
  if (!lead) return '';
  return `<p><b class="tag">Market insight</b> ${esc(lead)}${more ? ` <button class="linkish" data-insight="1" aria-expanded="${insightOpen}">${insightOpen ? 'Less' : 'More'}</button>` : ''}</p>`
    + (more ? `<div class="more" ${insightOpen ? '' : 'hidden'}>${more}<p class="note">Put together from free data (Yahoo Finance and Google News), not written by AI. A headline near a price move does not prove it caused it.</p></div>` : '');
}
function showInsight() {
  const box = $('#insight'), s = state.symbol;
  if (!box) return;
  const paint = d => { if ($('#insight') === box && state.symbol === s) { box.innerHTML = insightBody(d); box.hidden = !box.innerHTML; } };
  if (insights.has(s)) paint(insights.get(s));
  api('insight/' + encodeURIComponent(s)).then(d => { if (JSON.stringify(d) !== JSON.stringify(insights.get(s))) { insights.set(s, d); paint(d); } }, () => {});
}

// ---------- indicators on the chart
const TRADINGVIEW = 'Charts by TradingView Lightweight Charts™, © TradingView, Inc. <a href="https://www.tradingview.com/" target="_blank" rel="noopener noreferrer" style="color:var(--accent)">tradingview.com</a>';
let redrawIndicators = null;
const indicatorsButton = () => `Indicators (${prefs.indicators.length}) ${indicatorsOpen ? '▴' : '▾'}`;
const indicatorTitle = x => `${x.color ? `<span style="color:${x.color}">■</span> ` : ''}${indicatorLabel(x)}`;
function indicatorPanel() {
  const rows = prefs.indicators.map((x, i) => {
    const k = INDICATORS[x.t];
    const number = ([key, label, , min, max, step]) => `<label>${label}<input type="number" data-ind="${i}" data-key="${key}" value="${x[key]}" min="${min}" max="${max}" step="${step}"></label>`;
    const colour = ([key, label]) => `<label>${label}<input type="color" data-ind="${i}" data-key="${key}" value="${x[key]}"></label>`;
    return `<details${i === indicatorEdited ? ' open' : ''} data-indbox="${i}"><summary>${indicatorTitle(x)}</summary><div>${k.fields.map(number).join('')}${(k.colors || []).map(colour).join('')}${k.colors ? `<label>Thickness<select data-ind="${i}" data-key="width">${[1, 2, 3, 4].map(n => `<option${n === x.width ? ' selected' : ''}>${n}</option>`).join('')}</select></label>` : ''}${k.intradayOnly || x.t === 'volume' ? '' : `<label class="tick"><input type="checkbox" data-ind="${i}" data-key="short"${x.long ? '' : ' checked'}>On minute and hour candles</label>`}<button class="btn" data-indremove="${i}">Remove</button></div></details>`;
  }).join('');
  const free = Object.entries(INDICATORS).filter(([t, k]) => !k.single || !prefs.indicators.some(x => x.t === t));
  const group = (label, own) => `<optgroup label="${label}">${free.filter(([, k]) => !!k.pane === own).map(([t, k]) => `<option value="${t}">${k.name}</option>`).join('')}</optgroup>`;
  return `${rows}<div class="bar"><label>Add<select data-indadd="1"><option value="">Choose an indicator</option>${group('On the price', false)}${group('In their own panel', true)}</select></label><button class="btn" data-indreset="1">Back to the standard chart</button></div>`;
}
function changeIndicators(list, repaint) {
  prefs.indicators = cleanIndicators(list); savePrefs(); redrawIndicators?.();
  if (repaint && $('#indicators')) { $('#indicators').innerHTML = indicatorPanel(); $('[data-indopen]').textContent = indicatorsButton(); }
}
// One set of settings open at a time, so that the chart stays in sight.
document.addEventListener('toggle', e => {
  const box = e.target; if (box.dataset?.indbox === undefined) return;
  if (box.open) { indicatorEdited = +box.dataset.indbox; document.querySelectorAll('[data-indbox]').forEach(x => { if (x !== box) x.open = false; }); }
  else if (indicatorEdited === +box.dataset.indbox) indicatorEdited = -1;
}, true);
// Draws the chosen indicators under and over the candles, and keeps them in step with the last one.
function indicatorLayer(price, d) {
  const L = LightweightCharts, on = chart, intraday = d.intraday;
  let bars = d.bars.slice(), before = [], asked = false, drawn = [], waiting = 0, ahead = 0;
  const points = () => {
    const all = before.filter(b => b[0] < bars[0][0]).concat(bars), skip = all.length - bars.length;
    const later = ahead ? futureTimes(bars, ahead, d) : [];
    return drawn.map(({ x, series }) => {
      if (x.t === 'volume') return [bars.map(b => ({ time: b[0], value: b[5] || 0, color: b[4] >= b[1] ? '#3ecf7a55' : '#ff625755' }))];
      const lines = INDICATORS[x.t].calc(all, x);
      return series.map((_, n) => {
        const line = lines[n], out = [];
        for (let i = skip; i < line.length; i++) {
          if (line[i] == null) continue;
          const point = { time: i < all.length ? all[i][0] : later[i - all.length], value: line[i] };
          if (x.t === 'macd' && n === 2) point.color = line[i] >= 0 ? '#3ecf7a88' : '#ff625788';
          // Supertrend is one line that changes colour, without the jump from one side to the other.
          if (INDICATORS[x.t].turns) point.color = lines[1][i] !== lines[1][i - 1] ? 'transparent' : lines[1][i] > 0 ? x.color : x.color2;
          out.push(point);
        }
        return out;
      });
    });
  };
  const fill = () => points().forEach((lines, i) => lines.forEach((l, n) => drawn[i].series[n].setData(l)));
  const draw = () => {
    if (chart !== on) return;
    const view = on.timeScale().getVisibleLogicalRange();
    for (const { series } of drawn) series.forEach(s => on.removeSeries(s));
    while (on.panes().length > 1) on.removePane(on.panes().length - 1);
    const list = prefs.indicators.filter(x => indicatorShows(x, intraday));
    const volume = list.some(x => x.t === 'volume');
    price.priceScale().applyOptions({ scaleMargins: { top: .06, bottom: volume ? .22 : .06 } });
    let pane = 0;
    const titles = [], was = ahead;
    ahead = Math.max(0, ...list.map(x => INDICATORS[x.t].ahead?.(x) || 0));
    drawn = list.map(x => {
      const k = INDICATORS[x.t];
      if (x.t === 'volume') {
        const v = on.addSeries(L.HistogramSeries, { priceScaleId: 'vol', priceFormat: { type: 'volume' }, lastValueVisible: false, priceLineVisible: false });
        v.priceScale().applyOptions({ scaleMargins: { top: .84, bottom: 0 } });
        return { x, series: [v] };
      }
      const at = k.pane ? ++pane : 0;
      const series = (k.lines || [['color']]).map(([color, style]) => {
        const common = { lastValueVisible: !!k.pane, priceLineVisible: false, ...(x.t === 'obv' ? { priceFormat: { type: 'volume' } } : {}) };
        if (style === 'bars') return on.addSeries(L.HistogramSeries, { ...common, lastValueVisible: false }, at);
        return on.addSeries(L.LineSeries, { ...common, color: x[color], lineWidth: x.width, crosshairMarkerVisible: false, lineStyle: style === 'dashed' ? 2 : 0, ...(style === 'dots' ? { lineVisible: false, pointMarkersVisible: true, pointMarkersRadius: x.width + .5 } : {}) }, at);
      });
      for (const level of k.guides?.(x) || []) series[0].createPriceLine({ price: level, color: '#6b7a93', lineWidth: 1, lineStyle: 2, axisLabelVisible: false });
      if (k.pane) titles.push(indicatorLabel(x));
      return { x, series };
    });
    fill();
    on.panes().forEach((p, i) => {
      p.setStretchFactor(i ? 1 : 3);
      if (i) L.createTextWatermark(p, { horzAlign: 'left', vertAlign: 'top', lines: [{ text: titles[i - 1], color: '#9aa9c0', fontSize: 12 }] });
    });
    $('#chart').style.minHeight = pane ? `max(var(--chart-h), ${320 + pane * 130}px)` : '';
    // What is drawn ahead of the last candle needs room, when the view already reaches it.
    if (view) on.timeScale().setVisibleLogicalRange(ahead > was && view.to >= bars.length - 1 ? { from: view.from, to: view.to + ahead - was } : view);
    const named = list.filter(x => x.t !== 'volume' && !INDICATORS[x.t].pane);
    $('#legend').innerHTML = named.map(x => `<span style="color:${x.color}">■ ${indicatorLabel(x)}</span>`).join(' &nbsp; ');
    // A long average needs candles from before the period shown.
    if (intraday && !asked && list.some(x => INDICATORS[x.t].calc)) {
      asked = true;
      api(chartUrl() + '&warm=1').then(x => { if (chart === on && x.before) { before = x.before; fill(); } }).catch(() => { asked = false; });
    }
  };
  redrawIndicators = draw;
  draw();
  return {
    get ahead() { return ahead; },
    set(next) { bars = next.slice(); fill(); },
    tick(bar) {
      const last = bars.at(-1);
      if (bar[0] === last[0]) bars[bars.length - 1] = [...bar.slice(0, 6), last[6]];
      else if (bar[0] > last[0]) bars.push([...bar.slice(0, 6), last[6]]);
      else return;
      // Prices can arrive many times a second: work them out twice a second at most.
      waiting ||= setTimeout(() => {
        waiting = 0;
        if (chart !== on) return;
        points().forEach((lines, i) => lines.forEach((l, n) => {  // a line shifted in time changes in the middle too
          if (INDICATORS[drawn[i].x.t].ahead) drawn[i].series[n].setData(l); else if (l.length) drawn[i].series[n].update(l.at(-1));
        }));
      }, 500);
    },
  };
}

// ---------- your position on the charts
const BREAKEVEN = '#e6d36a';
// The line is taken into the price scale only when it is near, so a distant one never flattens the candles.
function breakevenLine(series, level) {
  series.applyOptions({ autoscaleInfoProvider: original => {
    const r = original();
    if (!r?.priceRange) return r;
    const { minValue: low, maxValue: high } = r.priceRange, room = high - low;
    if (level < low && low - level <= room) r.priceRange.minValue = level;
    if (level > high && level - high <= room) r.priceRange.maxValue = level;
    return r;
  } });
  series.createPriceLine({ price: level, color: BREAKEVEN, lineWidth: 2, lineStyle: 0, title: 'Break-even' });
}
// An arrow on the candle of each day you bought or sold.
function tradeMarks(d, trades) {
  const marks = new Map(), days = d.bars.map(b => d.intraday ? new Date((b[6] - 719163) * 864e5).toISOString().slice(0, 10) : b[0]);
  for (const [day, side] of trades) {
    let i = -1;
    if (d.intraday) i = days.indexOf(day);
    else if (day >= days[0]) while (i + 1 < days.length && days[i + 1] <= day) i++;  // a week or month candle holds its days
    if (i < 0) continue;
    const buy = side === 'buy';
    marks.set(`${i} ${side}`, { i, time: d.bars[i][0], position: buy ? 'belowBar' : 'aboveBar', shape: buy ? 'arrowUp' : 'arrowDown', color: BREAKEVEN, text: buy ? 'Buy' : 'Sell' });
  }
  return [...marks.values()].sort((a, b) => a.i - b.i).map(({ i, ...mark }) => mark);
}
const breakevens = symbols => prefs.myPosition && !prefs.hideAmounts && symbols.length ? api('breakeven?symbols=' + encodeURIComponent(symbols.join())).catch(() => ({})) : Promise.resolve({});

// ---------- chart
let range = store.get('range2', 'LIVE');
let size = store.get('candle', 'auto');  // the length of one candle, chosen by hand or by the terminal
const SIZES = { auto: 'Auto', '1m': '1 min', '2m': '2 min', '5m': '5 min', '15m': '15 min', '30m': '30 min', '1h': '1 hour', '4h': '4 hours', '1d': '1 day', '1w': '1 week', '1mo': '1 month' };
const FITS = {  // the sizes that the data source has for each period, the same as CANDLES in server.py
  LIVE: ['1m', '2m', '5m', '15m', '30m'], '1D': ['1m', '2m', '5m', '15m', '30m', '1h'], '5D': ['1m', '2m', '5m', '15m', '30m', '1h', '4h'], '1M': ['5m', '15m', '30m', '1h', '4h', '1d'],
  '6M': ['1h', '4h', '1d', '1w'], YTD: ['1h', '4h', '1d', '1w'], '1Y': ['1h', '4h', '1d', '1w'], '5Y': ['1d', '1w', '1mo'], MAX: ['1d', '1w', '1mo'],
};
const NORMAL = { LIVE: '1m', '1D': '5m', '5D': '15m', '1M': '1h' };  // what Auto means, one day elsewhere
const RANGES = { 'LIVE': 0, '1D': 0, '5D': 0, '1M': 31, '6M': 182, 'YTD': -1, '1Y': 365, '5Y': 1826, 'MAX': 99999 };
const PERIODS = { LIVE: 'Live', '1D': '1 day', '5D': '5 days', '1M': '1 month', '6M': '6 months', YTD: 'Year to date', '1Y': '1 year', '5Y': '5 years', MAX: 'All history' };
let refill = null;
const chartUrl = () => `chart/${encodeURIComponent(state.symbol)}?range=${range}&candle=${size}&tz=${encodeURIComponent(prefs.tz)}`;
let indicatorsOpen = false, indicatorEdited = -1;  // the list, and the one whose settings are shown
let chartViewOpen = false, forgetChartClicks = [];
const CHART_SIZES = [['standard', 'Standard'], ['large', 'Large'], ['full', 'Extra tall']];
const CHART_SOURCES = [['desk', 'Desk Terminal'], ['tradingview', 'TradingView']];
// In the Android app this page can call the phone, and so could any frame in it: there TradingView opens on a screen
// of its own and the Chart page always has the Desk Terminal chart, also when an imported file says otherwise.
const chartSource = () => inApp ? 'desk' : prefs.chartSource;
const sourceSwitch = () => `<div class="seg" role="group" aria-label="Which chart">${CHART_SOURCES.map(([k, n]) => `<button type="button" class="btn" data-source="${k}" aria-pressed="${chartSource() === k}">${n}</button>`).join('')}</div>`;
const chartViewFields = () => `${inApp ? '' : `<label>Chart<select data-view="chartSource">${CHART_SOURCES.map(([k, n]) => `<option value="${k}"${k === prefs.chartSource ? ' selected' : ''}>${n}</option>`).join('')}</select></label>`}<label>Height<select data-view="chartSize">${CHART_SIZES.map(([k, n]) => `<option value="${k}"${k === prefs.chartSize ? ' selected' : ''}>${n}</option>`).join('')}</select></label><label class="tick wideOnly"><input type="checkbox" data-view="chartNews" ${prefs.chartNews ? 'checked' : ''}> News column beside the chart</label><label class="tick"><input type="checkbox" data-view="myPosition" ${prefs.myPosition ? 'checked' : ''}> My break-even line and trades</label>`;
// Takes everything off the chart but keeps the chart itself on screen, so that a change does not flash.
function clearChart() {
  active = null; redrawIndicators = null;
  stopDrawing(); stopDrawing = () => {};
  forgetChartClicks.forEach(off => off()); forgetChartClicks = [];
  for (const pane of chart.panes()) for (const s of pane.getSeries()) chart.removeSeries(s);
  while (chart.panes().length > 1) chart.removePane(chart.panes().length - 1);
  chart.priceScale('right').applyOptions({ autoScale: true });
  $('#chart').style.minHeight = '';
}
function pickRange(r) { range = r; if (size !== 'auto' && !FITS[r].includes(size)) size = 'auto'; store.set('range2', range); store.set('candle', size); }
function pickSize(x) {  // a size that does not fit moves to the closest period that has it
  size = x;
  if (x !== 'auto' && !FITS[range].includes(x)) {
    const all = Object.keys(RANGES), at = all.indexOf(range);
    range = all.filter(r => FITS[r].includes(x)).sort((a, b) => Math.abs(all.indexOf(a) - at) - Math.abs(all.indexOf(b) - at))[0];
  }
  store.set('range2', range); store.set('candle', size);
}
// TradingView's own chart, in a frame of theirs: they see which symbol is shown, and nothing else of yours.
const tradingviewUrl = symbol => 'https://s.tradingview.com/widgetembed/?' + new URLSearchParams({ symbol, interval: 'D', theme: 'dark', style: '1', locale: 'en', timezone: prefs.tz, hidesidetoolbar: '0', withdateranges: '1', symboledit: '0', saveimage: '0' });
// Draws the chart page with TradingView's chart. False when their free chart does not carry the symbol.
async function showTradingView(alive) {
  const found = await api('tradingview/' + encodeURIComponent(state.symbol)).catch(e => ({ symbol: null, note: e.message }));
  if (!alive()) return true;
  if (!found.symbol) return found.note;
  const head = await heading();
  if (!alive()) return true;
  const url = tradingviewUrl(found.symbol), old = $('#tv');
  const about = prefs.insight ? '<aside id="insight" aria-label="Market insight" hidden></aside>' : '';
  const html = head + `<div class="bar chartTools">${sourceSwitch()}</div><div id="tv"></div><p class="note">${esc(found.note)} Chart and data by <a href="https://www.tradingview.com/" target="_blank" rel="noopener noreferrer" style="color:var(--accent)">TradingView</a>. Your break-even line, indicators and drawings are on the Desk Terminal chart; what you draw here is not saved.</p>${about}`;
  if (old?.firstElementChild?.getAttribute('src') === url) {  // moving a frame reloads it: swap what is around it
    const next = document.createElement('div'); next.innerHTML = html;
    const slot = next.querySelector('#tv');
    while (old.previousSibling) old.previousSibling.remove();
    while (old.nextSibling) old.nextSibling.remove();
    while (next.firstChild !== slot) view.insertBefore(next.firstChild, old);
    slot.remove(); view.append(...next.childNodes);
  } else {
    dropChart();
    view.innerHTML = html;
    const frame = Object.assign(document.createElement('iframe'), { src: url, title: 'TradingView chart', referrerPolicy: 'no-referrer' });
    $('#tv').append(frame);
  }
  showInsight();
  return true;
}
async function openTradingView() {
  const say = text => {  // inside the bar of the switch, which the next drawing of the page replaces
    $('#tvnote')?.remove();
    $('.chartTools')?.insertAdjacentHTML('beforeend', `<p class="note" id="tvnote" role="status" style="flex:1 1 100%">${esc(text)}</p>`);
  };
  try {
    const found = await api('tradingview/' + encodeURIComponent(state.symbol));
    if (found.symbol) window.DeskAndroid.tradingview?.(found.symbol, prefs.tz); else say(found.note);
  } catch (e) { say(e.message); }
}
document.addEventListener('click', async e => {
  const source = e.target.closest?.('[data-source]')?.dataset.source;
  if (!source || source === chartSource()) return;
  if (inApp) return openTradingView();
  prefs.chartSource = source; savePrefs(); await render(); $(`[data-source="${source}"]`)?.focus({ preventScroll: true });
});
async function showChart(alive, quiet) {
  if (quiet) return refill?.();
  let instead = '';
  if (chartSource() === 'tradingview') {
    refill = null;
    const shown = await showTradingView(alive);
    if (shown === true) return;
    instead = shown;
  }
  const shown = range, data = api(chartUrl()).catch(e => e);
  const [head, d] = await Promise.all([heading('', data.then(x => ({ ...x, range: shown }))), data]);
  const mineNow = d instanceof Error ? {} : await breakevens([state.symbol]);
  if (!alive()) return;
  const reuse = !(d instanceof Error) && chart && $('#chart');
  if (reuse) { clearChart(); refill = null; } else { dropChart(); refill = null; }
  const pick = (name, label, options, chosen) => `<label>${label}<select data-pick="${name}">${options.map(([k, n]) => `<option value="${k}"${k === chosen ? ' selected' : ''}>${n}</option>`).join('')}</select></label>`;
  const bar = (instead ? `<p class="note">${esc(instead)}</p>` : '') + `<div class="bar chartTools">${sourceSwitch()}${pick('range', 'Period', Object.entries(PERIODS), range)}${pick('size', 'Candle', Object.entries(SIZES).map(([k, n]) => [k, k === 'auto' || FITS[range].includes(k) ? n : `${n} (changes period)`]), size)}<button class="btn" data-indopen="1" aria-expanded="${indicatorsOpen}" aria-controls="indicators">${indicatorsButton()}</button><button class="btn" data-viewopen="1" aria-expanded="${chartViewOpen}" aria-controls="chartview">Chart view ${chartViewOpen ? '▴' : '▾'}</button></div><div id="chartview" class="edit" ${chartViewOpen ? '' : 'hidden'}>${chartViewFields()}</div>`;
  if (d instanceof Error) { view.innerHTML = head + bar + `<p class="empty">${esc(d.message)}</p>`; return; }
  const about = prefs.insight ? '<aside id="insight" aria-label="Market insight" hidden></aside>' : '';
  const mine0 = mineNow[state.symbol];
  const html = head + bar + `<div id="indicators" ${indicatorsOpen ? '' : 'hidden'}>${indicatorPanel()}</div><div id="chart"></div><p class="note" id="legend"></p>` + (mine0 ? `<p class="note" id="mine"><span style="color:${BREAKEVEN}">■</span> Your break-even is ${px(mine0.price)} ${esc(mine0.currency)} a share: what you paid in euro, at today's exchange rate. <span data-even="${mine0.price}"></span></p>` : '') + about + (prefs.marks.length ? '<div id="events"></div>' : '') + (d.intraday ? `<p class="note">One candle is ${SIZES[size === 'auto' ? NORMAL[range] : size]}. ${range === 'LIVE' ? 'Includes trading before and after hours. The last candle moves with every price. ' : ''}Times are ${zoneName()}.</p>`
    : `<p class="note">All-time high ${px(d.ath)} on ${day(d.ath_date)}. The ${ruleName()} level is ${px(d.ath * (1 - ruleDrop() / 100))}.</p>${ruleForm()}`) + `<p class="note">${TRADINGVIEW}</p>`;
  const L = LightweightCharts;
  if (reuse) {  // swap everything around the chart, which stays where it is
    const next = document.createElement('div'); next.innerHTML = html;
    const slot = next.querySelector('#chart');
    while (reuse.previousSibling) reuse.previousSibling.remove();
    while (reuse.nextSibling) reuse.nextSibling.remove();
    while (next.firstChild !== slot) view.insertBefore(next.firstChild, reuse);
    slot.remove(); view.append(...next.childNodes);
    chart.timeScale().applyOptions({ timeVisible: d.intraday });
  } else {
    view.innerHTML = html;
    chart = L.createChart($('#chart'), {
      ...LOOK, autoSize: true,
      timeScale: { borderColor: '#2b2b31', timeVisible: d.intraday, secondsVisible: false, rightOffset: 4 },
      kineticScroll: { mouse: true, touch: true },  // let go while dragging and the chart glides on
    });
  }
  const last = d.bars.at(-1)[4], prec = last < 1 ? 4 : last < 10 ? 3 : 2;
  const c = chart.addSeries(L.CandlestickSeries, { upColor: '#3ecf7a', downColor: '#ff6257', borderVisible: false, wickUpColor: '#3ecf7a', wickDownColor: '#ff6257', priceFormat: { type: 'price', precision: prec, minMove: 10 ** -prec } });
  c.setData(d.bars.map(candle));
  let against = () => {};
  if (mine0) {
    breakevenLine(c, mine0.price);
    if (!prefs.marks.includes('trades')) L.createSeriesMarkers(c, tradeMarks(d, mine0.trades));  // otherwise the T events already show them
    against = price => { const e = $('[data-even]'); if (e) { const g = (price / +e.dataset.even - 1) * 100; e.textContent = `The price is ${fmt(Math.abs(g))}% ${g >= 0 ? 'above' : 'below'} it.`; } };
    against(last);
  }
  const layer = indicatorLayer(c, d);
  const wire = x => { active = mover(c, x.bars, { ...x, range }, candle, bar => { layer.tick(bar); against(bar[4]); }); const t = live.get(state.symbol); if (t) active.tick(t); };
  wire(d);
  const mine = turn;
  let place = null;
  if (d.intraday) refill = async () => {  // volumes and any missed minute, without losing the zoom
    const x = await api(chartUrl()).catch(() => null);
    if (!x || !chart || !x.intraday || state.fn !== 'GP' || turn < mine) return;
    c.setData(x.bars.map(candle)); layer.set(x.bars); wire(x); place?.(x.bars);
  };
  if (!d.intraday) {
    c.createPriceLine({ price: d.ath * (1 - ruleDrop() / 100), color: '#ffa028', lineWidth: 1, lineStyle: 2, title: ruleName() });
    const back = RANGES[range], end = d.bars.at(-1)[0];
    const from = back < 0 ? end.slice(0, 4) + '-01-01' : new Date(Date.parse(end) - back * 864e5).toISOString().slice(0, 10);
    const i = d.bars.findIndex(b => b[0] >= from);
    if (i > 0) chart.timeScale().setVisibleLogicalRange({ from: i, to: d.bars.length + 2 + layer.ahead }); else chart.timeScale().fitContent();
  } else if (range === 'LIVE' && d.step <= 120) chart.timeScale().setVisibleLogicalRange({ from: d.bars.length - 120, to: d.bars.length + 4 + layer.ahead });
  else chart.timeScale().fitContent();
  if (prefs.marks.length) place = eventLayer({ ...d }, $('#events'));
  const drawn = 'drawings/' + encodeURIComponent(state.symbol);
  stopDrawing = drawLayer({ chart, series: c, box: $('#chart'), intraday: d.intraday, offset: d.offset || 0, step: d.step,
    load: () => api(drawn).then(x => x.shapes), save: shapes => api(drawn, { shapes }).catch(e => { $('#status').textContent = 'Drawing not saved: ' + e.message; }) });
  showInsight();
}

// ---------- live prices
const live = new Map();
let tapeFrame = 0;
function isNewer(next, old) {
  if (!next || next.price == null) return false;
  if (!old || old.price == null) return true;
  if ((next.time || 0) !== (old.time || 0)) return (next.time || 0) > (old.time || 0);
  return next.how === 'stream' || old.how !== 'stream';
}
// Age uses the source timestamp, never packet arrival or the last screen refresh.
function quoteAge(symbol, stamp) {
  const lag = Date.now()/1000 - clockGap - Number(stamp);
  const known = Number(stamp) > 0 && Number.isFinite(lag) && lag >= -3;
  const seconds = Math.max(0, Math.floor(lag));
  const age = !known ? '—' : seconds < 60 ? seconds + 's' : seconds < 3600 ? Math.floor(seconds/60) + 'm' : seconds < 86400 ? Math.floor(seconds/3600) + 'h' : Math.floor(seconds/86400) + 'd';
  const deferred = symbol.endsWith('=F');
  return {text: (deferred ? 'DLY ' : '') + age,
    level: deferred ? 'late' : !known ? 'unknown' : seconds <= 10 ? 'fresh' : seconds < 60 ? 'aging' : 'old'};
}
function ageTag(row) {
  const t = isNewer(live.get(row.symbol),row) ? live.get(row.symbol) : row;
  const a = quoteAge(row.symbol, t.time);
  return `<small data-age="${esc(row.symbol)}" data-stamp="${Number(t.time)||0}" data-level="${a.level}" title="Age of the last trade. DLY means delayed.">${a.text}</small>`;
}
function refreshAge(symbol) {
  const selector = symbol ? `[data-age="${CSS.escape(symbol)}"]` : '[data-age]';
  for (const e of document.querySelectorAll(selector)) {
    const s = e.dataset.age, t = live.get(s);
    if (t?.time > Number(e.dataset.stamp)) e.dataset.stamp = t.time;
    const a = quoteAge(s, e.dataset.stamp);
    if (e.textContent !== a.text) e.textContent = a.text;
    if (e.dataset.level !== a.level) e.dataset.level = a.level;
  }
}
let feed = null, feedKey = '', lastPush = 0, lastTick = 0, clockGap = 0, stamps = [], extra = [], focusSet = [];
function follow(focus = [], more = []) { focusSet = focus; extra = more; connect(); }
async function connect() {
  const tiles = state.fn === 'HEAT' ? extra : [];
  const mine = [...new Set([...(board ? visibleSymbols() : []), ...(tiles.length ? [] : extra)])];
  const focus = [...new Set(focusSet)], key = [...mine].sort() + '|' + [...focus].sort() + '|' + tiles.join();
  if (key === feedKey) return;
  feedKey = key; feed?.abort();
  const me = feed = new AbortController();
  while (me === feed) {
    try {
      const r = await fetch(`/api/stream?symbols=${encodeURIComponent(mine.join())}&focus=${encodeURIComponent(focus.join())}&tiles=${encodeURIComponent(tiles.join())}`, { headers: { 'X-Desk': '1' }, signal: me.signal });
      const read = r.body.pipeThrough(new TextDecoderStream()).getReader();
      let rest = '';
      for (;;) {
        const { value, done } = await read.read();
        if (done) break;
        const parts = (rest + value).split('\n'); rest = parts.pop();
        for (const p of parts) if (p) { const m = JSON.parse(p); clockGap = Date.now() / 1000 - m.now; lastPush = m.push; m.ticks.forEach(onTick); m.alerts?.forEach(onAlert); }
      }
    } catch { if (me.signal.aborted) return; }
    lastPush = 0; await new Promise(ok => setTimeout(ok, 2000));
  }
}
document.addEventListener('animationend', e => {
  if (e.target.matches('[data-px]')) e.target.classList.remove('flash-up', 'flash-down');
});
function onTick(t) {
  const old = live.get(t.symbol);
  if (!isNewer(t, old)) return;
  live.set(t.symbol, t);
  if (board && old?.price == null && !tapeFrame) {
    tapeFrame = requestAnimationFrame(() => { tapeFrame = 0; paintTape(); });
  }
  refreshAge(t.symbol);
  if (old) { lastTick = Date.now(); stamps.push(lastTick); }
  const way = old && t.price !== old.price ? (t.price > old.price ? 'flash-up' : 'flash-down') : '';
  document.querySelectorAll(`[data-px="${CSS.escape(t.symbol)}"]`).forEach(e => {
    e.textContent = px(t.price);
    if (!way || reducedMotion.matches) return;
    // Let a running flash finish instead of forcing layout for every copy of a price.
    e.classList.remove(way === 'flash-up' ? 'flash-down' : 'flash-up');
    e.classList.add(way);
  });
  document.querySelectorAll(`[data-pct="${CSS.escape(t.symbol)}"]`).forEach(e => { e.textContent = pct(t.pct); e.classList.remove('up', 'down'); if (tone(t.pct)) e.classList.add(tone(t.pct)); });
  document.querySelectorAll(`[data-chg="${CSS.escape(t.symbol)}"]`).forEach(e => { e.textContent = chg(t); e.classList.remove('up', 'down'); if (tone(t.pct)) e.classList.add(tone(t.pct)); });
  document.querySelectorAll(`[data-total="${CSS.escape(t.symbol)}"]`).forEach(e => { e.innerHTML = totalChange(t.price, { base: +e.dataset.base, dividends: +e.dataset.dividends }); });
  document.querySelectorAll(`[data-since="${CSS.escape(t.symbol)}"]`).forEach(e => { const p = { base: +e.dataset.base, range: e.dataset.period, since: e.dataset.from }; e.innerHTML = periodChange(t.price, p); e.classList.remove('up', 'down'); const way = tone(t.price - p.base); if (way) e.classList.add(way); });
  document.querySelectorAll(`[data-when="${CSS.escape(t.symbol)}"]`).forEach(e => { e.textContent = when(t); });
  if (state.fn === 'HEAT') updateCell(t);
  const mini = document.querySelectorAll(`#board [data-px="${CSS.escape(t.symbol)}"]`);
  for (const el of mini) {
    const row = el.closest('.q'), svg = $('.spark',row);
    if (!svg) continue;
    const base = $('[data-base]', row)?.dataset.base;
    if (prefs.boardPeriod === '1D' || base) svg.style.color = (base ? t.price - +base : t.pct) >= 0 ? 'var(--up)' : 'var(--down)';
  }
  if (prefs.boardPeriod !== '1D') {
    for (const el of document.querySelectorAll(`[data-trailing="${CSS.escape(t.symbol)}"]`)) {
      const percent = (t.price / +el.dataset.base - 1) * 100;
      el.textContent = pct(percent); el.className = tone(percent);
    }
  }
  if (active && state.symbol === t.symbol) active.tick(t);
  walls.get(t.symbol)?.tick(t);
  if (folio) folioTick(t);
}
const when = t => t.time ? `${t.symbol.endsWith('=F') ? 'delayed future' : t.how === 'stream' ? 'stream' : 'snapshot'}, last trade ${at(t.time, { weekday: 'short', hour: '2-digit', minute: '2-digit', second: '2-digit' })} ${city(prefs.tz)}${t.session && t.session !== 'regular' ? `, ${t.session}` : ''}` : '';
function pulse() {
  if (!document.hidden) refreshAge();
  const now = Date.now(); stamps = stamps.filter(x => now - x < 60000);
  const quiet = lastPush ? now / 1000 - clockGap - lastPush : Infinity, on = quiet < 60;
  $('#live').className = on ? 'on' : '';
  $('#live').innerHTML = on ? `<b>STREAM</b> ${stamps.length} updates in the last minute` : `<b>${lastPush ? 'QUIET' : 'CONNECTING'}</b> ${lastPush ? 'no recent stream messages' : 'waiting for prices'}`;
}
const pxs = (s, v) => `<span data-px="${esc(s)}">${px(live.get(s)?.price ?? v)}</span>`;
const pcts = (s, v) => { const p = live.get(s)?.pct ?? v; return `<span data-pct="${esc(s)}" class="${tone(p)}">${pct(p)}</span>`; };

// Keeps the last candle of a chart moving with each price.
function mover(series, bars, meta, shape, onBar) {
  let last = bars.at(-1).slice();
  return {
    tick(t) {
      if (!t.time) return;
      if (meta.intraday) {
        if (meta.range !== 'LIVE' && t.session !== 'regular') return;
        const now = t.time + meta.offset;
        const slot = meta.step > 300 && now >= last[0] ? last[0] + Math.floor((now - last[0]) / meta.step) * meta.step : Math.floor(now / meta.step) * meta.step;
        if (slot < last[0] - meta.step) return;
        if (slot > last[0] && (meta.step <= 300 || slot - last[0] >= meta.step)) last = [slot, t.price, t.price, t.price, t.price, 0];
      } else {
        if (t.session !== 'regular') return;
        let d = new Date(t.time * 1000).toISOString().slice(0, 10);
        if (meta.size === '1mo') d = d.slice(0, 8) + '01';
        if (meta.size === '1w') { const w = new Date(d); w.setUTCDate(w.getUTCDate() - (w.getUTCDay() + 6) % 7); d = w.toISOString().slice(0, 10); }
        if (d < last[0]) return;
        if (d > last[0]) last = [d, t.price, t.price, t.price, t.price, 0];
      }
      last[2] = Math.max(last[2], t.price); last[3] = Math.min(last[3], t.price); last[4] = t.price;
      series.update(shape(last));
      onBar?.(last);
    },
  };
}
const candle = ([time, open, high, low, close]) => ({ time, open, high, low, close });
const LOOK = { layout: { background: { color: '#0a0e16' }, textColor: '#9aa9c0', fontFamily: 'Plex, sans-serif', fontSize: 13, attributionLogo: false }, grid: { vertLines: { color: '#18181b' }, horzLines: { color: '#18181b' } }, rightPriceScale: { borderColor: '#2b2b31' }, crosshair: { mode: 0 }, localization: { locale: 'en-GB' }, handleScroll: { vertTouchDrag: false } };

// ---------- live wall
let walls = new Map(), wallCharts = [], group = store.get('group', 'Commodity funds');
let wallObserver;
const dropWall = () => { wallObserver?.disconnect(); wallCharts.forEach(c => c.remove()); wallCharts = []; walls = new Map(); };
async function showWall(alive) {
  if (!board) board = await api('board?layout=true');
  if (!folio && !held.size) held = new Set((await api('portfolio')).rows.filter(r => !r.manual).map(r => r.symbol));
  const market = n => board.markets.find(g => g.title === n)?.rows.map(r => r.symbol) || [];
  const groups = { ...Object.fromEntries(FAST.map(t => [t,market(t)])), 'My wall': prefs.wallSymbols, Watchlist: board.watchlist.map(r => r.symbol), 'My portfolio': [...held].filter(s => !/^DE0|\.SG$/.test(s)), Indices: [...market('US indices'), ...market('Europe & Asia')], Futures: market('Futures'), 'FX & crypto': [...market('Crypto'), 'EURUSD=X', 'BTC-EUR', 'GBPUSD=X', 'USDJPY=X'] };
  if (!groups[group]) group = 'Watchlist';
  const list = groups[group].slice(0, 12), d = await api('multi?symbols=' + encodeURIComponent(list.join()) + '&tz=' + encodeURIComponent(prefs.tz));
  const mine = await breakevens(list);
  if (!alive()) return;
  dropWall(); follow(list);
  view.innerHTML = `<div class="top"><div><h1>Live wall</h1><p>One-minute charts · Change from previous close · Age of last trade. Futures may be delayed.</p></div></div><div class="bar">${Object.keys(groups).map(g => `<button class="btn" data-group="${esc(g)}" aria-pressed="${g === group}">${esc(g)}</button>`).join('')}</div>
    <form class="edit" id="wallForm"><label>My wall · up to 12 symbols<input id="wallSymbols" placeholder="NVDA, AMD, AAPL" value="${esc(prefs.wallSymbols.join(', '))}" size="32"></label><button class="btn go">Show side by side</button>
    <label>Columns<select id="wallCols">${['auto','2','3','4'].map(n => `<option value="${n}" ${prefs.wallCols === n ? 'selected' : ''}>${n === 'auto' ? 'Auto' : n}</option>`).join('')}</select></label></form>
    <p id="wallNote" class="note" role="status">${!list.length ? 'Enter symbols separated by commas, or choose another group.' : 'Each chart has its own price scale. Times in ' + esc(city(prefs.tz)) + '.'}</p>
    <div id="wall">${d.map(s => `<section><button data-go="${esc(s.symbol)} GP"><b title="${esc(nameOf(s.symbol, s.name))}">${esc(code(s.symbol))}</b>${ageTag(s)}${s.price != null ? `${pxs(s.symbol, s.price)}${pcts(s.symbol, s.pct)}` : ''}${mine[s.symbol] ? `<small style="color:${BREAKEVEN}">Break-even ${px(mine[s.symbol].price)}</small>` : ''}</button><div class="mini" data-mini="${esc(s.symbol)}">${s.bars.length ? '' : '<p class="empty">No minute data for this listing.</p>'}</div></section>`).join('')}</div>`;
  const sizeWall = () => {
    const width = $('#wall').clientWidth, pick = Number(prefs.wallCols);
    const cols = small.matches ? 1 : Math.max(1, Math.min(d.length, Math.floor(width / 224), pick || Math.max(2,Math.floor(width/300))));
    $('#wall').style.gridTemplateColumns = `repeat(${cols},minmax(0,1fr))`;
  };
  sizeWall();
  wallObserver = new ResizeObserver(() => {
    if (!$('#wall')) return;
    sizeWall();
    requestAnimationFrame(() => wallCharts.forEach(c => c.timeScale().fitContent()));
  });
  wallObserver.observe($('#wall'));
  $('#wallCols').onchange = e => { prefs.wallCols = e.target.value; sizeWall(); savePrefs(); };
  $('#wallForm').onsubmit = e => {
    e.preventDefault();
    const list = [...new Set($('#wallSymbols').value.trim().toUpperCase().split(/[\s,;]+/).filter(Boolean))];
    if (!list.length || list.length > 12 || list.some(x => !/^[A-Z0-9^][A-Z0-9.\-=^]{0,19}$/.test(x))) {
      $('#wallNote').textContent = 'Enter 1 to 12 valid symbols, separated by commas.'; return;
    }
    prefs.wallSymbols = list; group = 'My wall'; store.set('group', group); savePrefs(); render();
  };
  for (const s of d) {
    if (!s.bars.length) continue;
    const c = LightweightCharts.createChart(view.querySelector(`[data-mini="${CSS.escape(s.symbol)}"]`), { ...LOOK, autoSize: true, layout: { ...LOOK.layout, fontSize: 12 }, timeScale: { borderColor: '#2b2b31', timeVisible: true, secondsVisible: false }, handleScroll: false, handleScale: false });
    const p = s.price < 1 ? 4 : s.price < 10 ? 3 : 2;
    const line = c.addSeries(LightweightCharts.BaselineSeries, { baseValue: { type: 'price', price: s.prev }, topLineColor: '#3ecf7a', topFillColor1: '#3ecf7a44', topFillColor2: '#3ecf7a08', bottomLineColor: '#ff6257', bottomFillColor1: '#ff625708', bottomFillColor2: '#ff625744', lineWidth: 2, priceFormat: { type: 'price', precision: p, minMove: 10 ** -p } });
    line.setData(s.bars.map(([time, value]) => ({ time, value })));
    if (mine[s.symbol]) breakevenLine(line, mine[s.symbol].price);
    c.timeScale().fitContent();
    c.timeScale().subscribeSizeChange(() => c.timeScale().fitContent());
    wallCharts.push(c);
    walls.set(s.symbol, mover(line, s.bars.map(b => [b[0], b[1], b[1], b[1], b[1]]), { intraday: true, range: 'LIVE', offset: s.offset, step: s.step }, b => ({ time: b[0], value: b[4] })));
    if (live.get(s.symbol)) walls.get(s.symbol).tick(live.get(s.symbol));
  }
}

// ---------- news and research
let topic = store.get('topic', 'Markets');
const stories = items => items.length ? `<div class="stories">${items.map(n => story(n)).join('')}</div>` : '<p class="empty">Nothing found. Try fewer or different words, or a longer period.</p>';
async function showNews(alive, quiet) {
  const names = [...topics, 'My shares'];
  if (!names.includes(topic)) topic = 'Markets';
  if (quiet && view.contains(document.activeElement) && document.activeElement.name === 'q') return;
  const get = reader(), q = state.query, d = await get(q ? `newsearch?days=30&q=${encodeURIComponent(q)}` : topic === 'My shares' ? 'news/mine' : 'topic/' + topic);
  if (!alive()) return;
  if (d.late && !quiet) setTimeout(() => { if (alive()) render(true); }, 8000);  // the slower sources, once they are in
  const top = view.scrollTop, shown = withTicker(d.items);
  view.innerHTML = `<div class="top"><h1>${q ? `News about ${esc(q)}` : 'News'}</h1></div><form class="find" data-find="NEWS"><input name="q" value="${esc(q || '')}" aria-label="Search the news" placeholder="Search the news of the last 30 days"><button class="btn go">Search</button></form>
    <div class="bar">${inApp ? tickerSwitch('btn') : ''}${names.map(n => `<button class="btn" data-topic="${n}" aria-pressed="${!q && n === topic}">${n}</button>`).join('')}<button class="btn" data-sources="1" aria-expanded="${srcOpen}">Sources: ${sources.length - prefs.newsOff.length} of ${sources.length} on</button>${inApp ? '<button class="btn" data-set-tab="news">Notifications</button>' : tickerSwitch('btn')}</div><div id="sources" ${srcOpen ? '' : 'hidden'}>${srcOpen ? sourceList() : ''}</div>${d.items.length && !shown.length ? NO_TICKER : q || d.items.length ? stories(shown) : `<p class="empty">${topic === 'My shares' ? 'No recent headline names your shares. Add positions on the PORT page or symbols to the watchlist.' : ''}</p>${topic === 'My shares' ? '' : noNews(topic)}`}`;
  if (quiet) view.scrollTop = top;
}
let srcOpen = false;
const mainOnly = () => { prefs.newsOff = sources.filter(x => x.group !== 'main').map(x => x.id); prefs.newsSeen = sources.map(x => x.id); prefs.newsPlan = 1; };
const sourceList = () => `<p class="note" style="margin:0 0 8px">At the start only the main news is on. Headlines from other languages are translated into English, and their articles open translated.</p><div class="bar"><button class="btn" data-srcall="main">Main news only</button><button class="btn" data-srcall="on">All on</button><button class="btn" data-srcall="off">All off</button></div>${Object.entries(sourceGroups).map(([g, title]) => { const l = sources.filter(x => x.group === g), on = l.filter(x => !prefs.newsOff.includes(x.id)).length; return `<fieldset class="srcs ${g === 'main' ? 'main' : ''}"><legend>${esc(title)} <small>${on} of ${l.length} on</small><button type="button" class="linkish" data-srcgroup="${g}">${on === l.length ? 'Switch all off' : 'Switch all on'}</button></legend><div>${l.map(x => `<label><input type="checkbox" data-src="${esc(x.id)}" ${prefs.newsOff.includes(x.id) ? '' : 'checked'}><span>${esc(x.name)}</span><small>${x.bad ? 'not answering now' : [x.country !== 'United States' && x.country, x.language && 'translated'].filter(Boolean).map(esc).join(', ')}</small></label>`).join('')}</div></fieldset>`; }).join('')}`;
function noNews(t) {
  const able = sources.filter(x => x.topics.includes(t) || (t === 'World' && x.country !== 'United States')), off = able.filter(x => prefs.newsOff.includes(x.id));
  return off.length ? `<p class="empty">${off.length === able.length ? 'The sources on this topic are switched off.' : 'No headlines from the sources that are on.'}</p><div class="bar"><button class="btn go" data-srctopic="${esc(t)}">Switch on ${esc(off.slice(0, 3).map(x => x.name).join(', '))}</button></div>` : '<p class="empty">No headlines here right now. Wait a minute.</p>';
}
async function sourcesChanged() {
  ++newsRequest;
  $('#news').innerHTML = wait('Updating sources');
  await savePrefs(); known = null; loadNews(); if (['NEWS', 'SET'].includes(state.fn)) { const y = view.scrollTop; await render(true); view.scrollTop = y; } }
let sec = { form: '', days: 365 };
async function showSearch(alive) {
  const q = state.query || '';
  const form = `<div class="top"><div><h1>Research</h1><p>Companies, news and every word of the documents filed with the SEC</p></div></div><form class="find" data-find="SRCH"><input name="q" value="${esc(q)}" aria-label="What to research" placeholder='A product, a person, a company or an exact phrase in "quotes"'><button class="btn go">Search</button></form>`;
  if (!q) { view.innerHTML = form + '<p class="empty">Try "print services" cyberattack, solid state battery, or the name of a supplier. You can also type SRCH and your words in the command line.</p>'; $('.find input').focus(); return; }
  view.innerHTML = form + `<section id="r-co"><h2>Companies and listings</h2>${wait('Searching')}</section><div class="cols"><section id="r-news"><h2>News, last 30 days</h2>${wait('Searching')}</section><section id="r-sec"></section></div>`;
  const put = (id, title, html) => { if (alive()) $(id).innerHTML = `<h2>${title}</h2>${html}`; };
  const fail = e => `<p class="empty">${esc(e.message)}</p>`;
  api('search?q=' + encodeURIComponent(q.replace(/"/g, ''))).then(l => put('#r-co', 'Companies and listings', l.length ? `<table><tbody>${l.map(x => `<tr><td>${symBtn(x.symbol)}</td><td>${esc(x.name)}</td><td class="dim">${esc(x.type)} ${esc(x.exchange)}</td><td>${symBtn(x.symbol, 'DES').replace(/>[^<]*</, '>Company<')}</td></tr>`).join('')}</tbody></table>` : '<p class="empty">No listed company with this name.</p>'), e => put('#r-co', 'Companies and listings', fail(e)));
  api('newsearch?days=30&q=' + encodeURIComponent(q)).then(d => put('#r-news', 'News, last 30 days', stories(d.items.slice(0, 25))), e => put('#r-news', 'News, last 30 days', fail(e)));
  secPart(alive, q);
}
async function secPart(alive, q) {
  const box = $('#r-sec');
  const tools = `<h2>SEC documents</h2><div class="bar"><label>Type <select data-sec="form">${[['', 'All'], ['8-K', 'Company events'], ['10-K', 'Annual reports'], ['10-Q', 'Quarterly reports'], ['S-1', 'New listings'], ['20-F', 'Foreign annual reports'], ['6-K', 'Foreign updates']].map(([v, n]) => `<option value="${v}" ${v === sec.form ? 'selected' : ''}>${n}</option>`).join('')}</select></label><label>Period <select data-sec="days">${[[30, 'Last month'], [365, 'Last year'], [1826, 'Last 5 years'], [0, 'Since 2001']].map(([v, n]) => `<option value="${v}" ${v === sec.days ? 'selected' : ''}>${n}</option>`).join('')}</select></label></div>`;
  box.innerHTML = tools + wait('Reading the SEC archive');
  let html;
  try {
    const d = await api(`secsearch?q=${encodeURIComponent(q)}&form=${sec.form}&days=${sec.days}`);
    html = d.rows.length ? `<p class="dim">${d.more ? 'More than ' : ''}${fmt(d.total, 0)} documents. These match best.</p><table><tbody>${d.rows.slice(0, 40).map(r => `<tr><td class="nw">${day(r.date)}</td><td>${r.symbol ? symBtn(r.symbol) : ''}</td><td>${esc(r.company)}</td><td class="nw">${esc(r.form)}</td><td><a href="${link(r.url)}" target="_blank" rel="noopener noreferrer">Read</a></td></tr>`).join('')}</tbody></table>` : '<p class="empty">No document contains these words. Try fewer words or a longer period.</p>';
  } catch (e) { html = `<p class="empty">${esc(e.message)}</p>${e.status === 428 ? '<button class="btn go" data-contact="1">Add your email</button>' : '<button class="btn" data-secretry="1">Try again</button>'}`; }
  if (alive()) box.innerHTML = tools + html;
}

// ---------- screener
const SECT = ['Technology', 'Financial Services', 'Communication Services', 'Consumer Cyclical', 'Healthcare', 'Industrials', 'Consumer Defensive', 'Energy', 'Basic Materials', 'Utilities', 'Real Estate'];
const PRESETS = { 'Fallen 60% or more': { region: 'us', cap_min: 300, drop_min: 60 }, 'Cheap and growing': { region: 'us', cap_min: 300, pe_max: 15, growth_min: 15 }, 'Small and heavily shorted': { region: 'us', cap_min: 50, cap_max: 2000, short_min: 20 }, 'Under $5, over $300M': { region: 'us', cap_min: 300, price_max: 5 }, 'Italian large caps': { region: 'it', cap_min: 5000 } };
let filt = store.get('filt', PRESETS['Fallen 60% or more']);
async function showScreener(alive) {
  const f = (k, l) => `<label>${l}<input name="${k}" inputmode="decimal" size="8" value="${filt[k] ?? ''}"></label>`;
  view.innerHTML = `<div class="top"><div><h1>Screener</h1><p>Find shares by numbers. Leave a box empty to ignore it.</p></div></div><div class="bar">${Object.keys(PRESETS).map(p => `<button class="btn" data-preset="${esc(p)}">${esc(p)}</button>`).join('')}</div>
    <form class="edit" id="scr"><label>Market<select name="region">${[['us', 'United States'], ['it', 'Italy'], ['de', 'Germany'], ['fr', 'France'], ['gb', 'United Kingdom'], ['nl', 'Netherlands'], ['es', 'Spain'], ['hk', 'Hong Kong'], ['jp', 'Japan']].map(([v, n]) => `<option value="${v}" ${v === filt.region ? 'selected' : ''}>${n}</option>`).join('')}</select></label>
    <label>Sector<select name="sector"><option value="">All</option>${SECT.map(s => `<option ${s === filt.sector ? 'selected' : ''}>${s}</option>`).join('')}</select></label>${f('cap_min', 'Value from (millions)')}${f('cap_max', 'Value up to (millions)')}${f('price_max', 'Price up to')}${f('drop_min', 'Below 1-year high by %')}${f('pe_max', 'P/E up to')}${f('growth_min', 'Sales growth from %')}${f('short_min', 'Sold short from %')}<button class="btn go">Find shares</button></form><div id="out" style="margin-top:14px"></div>`;
  $('#scr').onsubmit = e => { e.preventDefault(); const b = Object.fromEntries(new FormData(e.target)); for (const k in b) if (!['region', 'sector'].includes(k)) { b[k] = num(b[k]); if (b[k] == null) delete b[k]; } filt = b; store.set('filt', filt); find(); };
  const find = async () => {
    $('#out').innerHTML = wait('Checking thousands of shares');
    try {
      const d = await api('screener', filt);
      if (!alive()) return;
      $('#out').innerHTML = d.rows.length ? `<p class="dim" style="padding-bottom:8px">${fmt(d.found, 0)} shares found${d.rows.length < d.found ? `, the ${d.rows.length} largest are shown` : ''}.${filt.drop_min && d.checked < d.total ? ` The fall was checked on the ${fmt(d.checked, 0)} largest of ${fmt(d.total, 0)}.` : ''}</p><div class="scroll"><table><thead><tr><th>Symbol</th><th>Name</th><th class="n">Price</th><th class="n">Day %</th><th class="n">From 1-year high</th><th class="n">P/E</th><th class="n">Market value</th><th class="n">Volume</th></tr></thead><tbody>${d.rows.map(r => `<tr><td>${symBtn(r.symbol)}</td><td>${esc(r.name)} ${held.has(r.symbol) ? '<span class="chip">held</span>' : ''}</td><td class="n">${px(r.price)} ${esc(r.currency)}</td><td class="n ${tone(r.pct)}">${pct(r.pct)}</td><td class="n">${pct(r.from_high)}</td><td class="n">${r.pe ? fmt(r.pe, 1) : '–'}</td><td class="n">${big(r.cap)}</td><td class="n">${big(r.volume)}</td></tr>`).join('')}</tbody></table></div>` : '<p class="empty">No share passes all these filters. Loosen one of them.</p>';
    } catch (e) { if (alive()) $('#out').innerHTML = `<p class="empty">${esc(e.message)}</p>`; }
  };
  await find();
}

// ---------- heat map
function squarify(items, x, y, w, h) {
  const out = []; let total = items.reduce((a, i) => a + i.size, 0), list = [...items];
  while (list.length && total > 0) {
    const side = Math.min(w, h), k = w * h / total; let row = [], sum = 0, best = Infinity;
    for (const it of list) {
      const s = sum + it.size, thick = s * k / side, all = [...row, it];
      const worst = Math.max(...all.map(r => { const len = r.size * k / thick; return Math.max(len / thick, thick / len); }));
      if (row.length && worst > best) break;
      row = all; sum = s; best = worst;
    }
    const thick = sum * k / side; let at = 0;
    for (const r of row) { const len = r.size * k / thick; out.push(w >= h ? { ...r, x, y: y + at, w: thick, h: len } : { ...r, x: x + at, y, w: len, h: thick }); at += len; }
    if (w >= h) { x += thick; w -= thick; } else { y += thick; h -= thick; }
    total -= sum; list = list.slice(row.length);
  }
  return out;
}
const heatCells = new Map();
const shade = p => { const a = Math.min(1, Math.abs(p) / 4); return p >= 0 ? `rgb(${24 - 8 * a},${46 + 84 * a},${36 + 32 * a})` : `rgb(${54 + 126 * a},${34 + 4 * a},${34 + 4 * a})`; };
function updateCell(t, previous) {
  const cell = heatCells.get(t.symbol);
  if (!cell || !Number.isFinite(t.pct)) return;
  const {node, name} = cell, old = previous || cell;
  if (old.time && t.time && t.time < old.time) return;
  const delta = Number.isFinite(t.price) && Number.isFinite(old.price) ? t.price - old.price : t.pct - old.pct;
  cell.pct = t.pct; cell.price = t.price; cell.time = t.time || old.time;
  node.style.backgroundColor = shade(t.pct);
  node.title = name + ' · ' + px(t.price) + ' · ' + pct(t.pct);
  node.setAttribute('aria-label', t.symbol + ' ' + node.title);
  const label = $('i', node);
  if (label) label.textContent = pct(t.pct);
  if (delta && !matchMedia('(prefers-reduced-motion: reduce)').matches) {
    const color = delta > 0 ? '#60ffa2' : '#ff766b';
    cell.flash?.cancel();
    cell.flash = node.animate([{boxShadow:'inset 0 0 0 2px '+color+', inset 0 0 26px '+color+'aa',filter:'brightness(1.55)'}, {boxShadow:'none',filter:'brightness(1)'}], {duration:640,easing:'ease-out'});
  }
}
async function showHeat(alive) {
  const d = await api('heat');
  if (!alive()) return;
  if (!$('#heat')) view.innerHTML = '<div class="top"><div><h1>Market map</h1><p>Size reflects market value. Colour shows daily change. Green and red flashes mark price moves. Data may be delayed.</p></div></div><div id="heat"></div>';
  const box = $('#heat'), W = box.clientWidth, H = small.matches ? 1150 : Math.max(460, box.clientHeight);
  const rows = d.flatMap(s => s.rows).sort((a,b) => b.cap - a.cap);
  const previous = new Map(heatCells);
  heatCells.clear();
  follow([], rows.map(r => r.symbol));
  const secs = d.map(s => ({ ...s, size: s.rows.reduce((a, r) => a + r.cap ** .7, 0) })).sort((a, b) => b.size - a.size);
  box.innerHTML = squarify(secs, 0, 0, W, H).map(s => `<div class="sec" style="left:${s.x}px;top:${s.y}px;width:${s.w}px;height:${s.h}px"><span>${esc(s.sector)}</span></div>` + squarify(s.rows.map(r => ({ ...r, size: r.cap ** .7 })), s.x + 1, s.y + 19, Math.max(1, s.w - 2), Math.max(1, s.h - 20)).map(r => `<button data-cell="${esc(r.symbol)}" data-go="${esc(r.symbol)} GP" title="${esc(r.name)} ${pct(r.pct)}" style="left:${r.x}px;top:${r.y}px;width:${r.w}px;height:${r.h}px;background:${shade(r.pct)};font-size:${Math.max(11, Math.min(26, r.w / 4.2))}px">${r.w > 38 && r.h > 20 ? `<b>${esc(r.symbol)}</b>` : ''}${r.w > 46 && r.h > 42 ? `<i>${pct(r.pct)}</i>` : ''}</button>`).join('')).join('');
  const bySymbol = new Map(rows.map(r => [r.symbol,r]));
  for (const node of box.querySelectorAll('[data-cell]')) {
    const r = bySymbol.get(node.dataset.cell), t = live.get(r.symbol);
    const recent = t && (r.time ? t.time >= r.time : Date.now()/1000 - clockGap - (t.seen || t.time) < 90);
    const latest = recent && Number.isFinite(t.pct) ? t : r;
    heatCells.set(r.symbol, {node, name:r.name});
    updateCell(latest, previous.get(r.symbol));
  }
}

// ---------- holders, comparison, calendar
let holder = null;
async function showHolders(alive) {
  const g = await api('holders'), all = g.flatMap(x => x.rows);
  holder = all.find(h => h.cik === holder?.cik) || all[0];
  const d = await api('holdings/' + holder.cik);
  if (!alive()) return;
  view.innerHTML = `<div class="top"><div><h1>What the big ones own</h1><p>US shares held by conglomerates and large funds, from their SEC reports</p></div></div>${g.map(x => `<div class="bar"><span class="dim" style="width:104px">${x.title}</span>${x.rows.map(h => `<button class="btn" data-holder="${h.cik}" aria-pressed="${h.cik === holder.cik}">${esc(h.name)}</button>`).join('')}</div>`).join('')}
    <p class="text">${esc(holder.name)} held ${d.count} US shares worth $${big(d.total)} on ${day(d.date)}. <a class="linkish" href="${link(d.url)}" target="_blank" rel="noopener noreferrer">Original report</a></p>
    <div class="scroll"><table><thead><tr><th>Symbol</th><th>Company</th><th class="n">Weight</th><th></th><th class="n">Value $</th><th class="n">Since last report</th></tr></thead><tbody>${d.rows.map(r => `<tr><td>${r.symbol ? symBtn(r.symbol) : ''}</td><td>${esc(r.name)}</td><td class="n">${fmt(r.weight, 1)}%</td><td><span class="range" style="--w:${Math.min(100, r.weight / d.rows[0].weight * 100)}%;--c:var(--blue)"></span></td><td class="n">${big(r.value)}</td><td class="n">${r.move === 'new' ? '<span class="chip">new</span>' : r.move == null ? '–' : Math.abs(r.move) < .5 ? '<span class="dim">unchanged</span>' : `<span class="${tone(r.move)}">${signed(r.move, 0)}% shares</span>`}</td></tr>`).join('')}</tbody></table></div>
    ${d.sold.length ? `<p class="note">Sold completely: ${d.sold.map(s => esc(s.name)).join(', ')}.</p>` : ''}<p class="note">These reports come out up to 45 days after the quarter ends (this one on ${day(d.filed)}), so the holder may have changed its mind since. They leave out companies it owns entirely and most shares listed abroad.</p>`;
}
let cmp = store.get('cmp', 'NVDA,INTC,ANT'), span = 365;
const SETS = { Conglomerates: 'BRK-B,HON,MMM,GE,EXO.AS,SIE.DE,8058.T', 'Chip makers': 'NVDA,INTC,AMD,TSM,ASML.AS,AVGO', 'Space and defence': 'SPCX,RKLB,LMT,LDO.MI,RHM.DE', 'Video games': 'UBI.PA,EA,TTWO,NTDOY,CDR.WA' };
const HUES = ['#ffa028', '#7ab8ff', '#3ecf7a', '#ff6257', '#c792ea', '#f4e04d', '#4dd8d8', '#ff8fc7'];
async function showCompare(alive) {
  const d = await api('compare?symbols=' + encodeURIComponent(cmp)), ok = d.filter(s => s.bars.length), no = d.filter(s => !s.bars.length);
  if (!alive()) return;
  dropChart(); follow(ok.map(s => s.symbol));
  const share = v => v == null ? '–' : fmt(v * 100, 1) + '%', rows = [['Market value', s => big(s.market_cap)], ['Price / earnings', s => s.pe_ratio ? fmt(s.pe_ratio, 1) : '–'], ['Forward P/E', s => s.forward_pe ? fmt(s.forward_pe, 1) : '–'], ['Sales growth', s => share(s.revenue_growth)], ['Gross margin', s => share(s.gross_margin)], ['Net margin', s => share(s.profit_margin)], ['Return on equity', s => share(s.return_on_equity)], ['Debt / equity', s => s.debt_to_equity == null ? '–' : fmt(s.debt_to_equity, 0) + '%']];
  view.innerHTML = `<div class="top"><h1>Compare</h1></div><form class="find" id="cmpf"><input name="q" value="${esc(cmp.replace(/,/g, ', '))}" aria-label="Symbols to compare" placeholder="Symbols separated by commas"><button class="btn go">Compare</button></form><div class="bar">${Object.keys(SETS).map(k => `<button class="btn" data-set="${k}">${k}</button>`).join('')}<span style="width:20px"></span>${[[91, '3M'], [182, '6M'], [365, '1Y'], [1100, '3Y']].map(([n, l]) => `<button class="btn" data-span="${n}" aria-pressed="${n === span}">${l}</button>`).join('')}</div>
    ${ok.length ? `<div id="chart" style="max-height:480px"></div><div class="scroll"><table><thead><tr><th></th>${ok.map((s, i) => `<th class="n"><span style="color:${HUES[i]}">■</span> ${symBtn(s.symbol)}</th>`).join('')}</tr></thead><tbody><tr><td>Price</td>${ok.map(s => `<td class="n">${pxs(s.symbol, s.price)} ${esc(s.currency)}</td>`).join('')}</tr><tr><td>Day %</td>${ok.map(s => `<td class="n">${pcts(s.symbol, s.pct)}</td>`).join('')}</tr><tr id="grew"></tr>${rows.map(([n, f]) => `<tr><td>${n}</td>${ok.map(s => `<td class="n">${f(s)}</td>`).join('')}</tr>`).join('')}</tbody></table></div><p class="note">The chart shows the price change in % from the start of the period, each in its own currency. Dividends are not included.</p>` : ''}${no.length ? `<p class="empty">No data for ${no.map(s => esc(s.symbol)).join(', ')}. Check the symbol from the command line.</p>` : ''}`;
  $('#cmpf').onsubmit = e => { e.preventDefault(); cmp = e.target.q.value.toUpperCase().split(/[\s,;]+/).filter(Boolean).join(','); store.set('cmp', cmp); render(); };
  if (!ok.length) return;
  chart = LightweightCharts.createChart($('#chart'), { ...LOOK, autoSize: true, timeScale: { borderColor: '#2b2b31' } });
  const from = new Date(Date.now() - span * 864e5).toISOString().slice(0, 10), grew = [];
  ok.forEach((s, i) => { const b = s.bars.filter(x => x[0] >= from), base = b[0]?.[1]; grew.push(base ? (b.at(-1)[1] / base - 1) * 100 : null); chart.addSeries(LightweightCharts.LineSeries, { color: HUES[i], lineWidth: 2, priceLineVisible: false, title: s.symbol, priceFormat: { type: 'custom', formatter: v => signed(v, 1) + '%', minMove: .01 } }).setData(b.map(([time, v]) => ({ time, value: (v / base - 1) * 100 }))); });
  chart.timeScale().fitContent();
  $('#grew').innerHTML = `<td>Change in the period</td>${grew.map(v => `<td class="n ${tone(v)}">${pct(v)}</td>`).join('')}`;
}
async function showCalendar(alive) {
  const d = await api('calendar');
  if (!alive()) return;
  const n = v => v == null ? '–' : v.toLocaleString('en-GB'), where = { US: 'United States', EU: 'Euro area', EZ: 'Euro area', EMU: 'Euro area', DE: 'Germany', IT: 'Italy', FR: 'France', GB: 'United Kingdom', CN: 'China', JP: 'Japan' };
  let last = '';
  view.innerHTML = `<h1>Calendar</h1><h2>Results of your shares and watchlist</h2>${d.earnings.length ? `<table><thead><tr><th>Date</th><th>Symbol</th><th>Company</th><th class="n">Expected profit per share</th><th class="n">Expected sales</th></tr></thead><tbody>${d.earnings.map(r => `<tr><td>${day(r.date)}</td><td>${symBtn(r.symbol)}</td><td>${esc(r.name)}</td><td class="n">${r.eps == null ? '–' : fmt(r.eps)}</td><td class="n">${big(r.revenue)}</td></tr>`).join('')}</tbody></table><p class="note">Dates further away are estimates and can move.</p>` : '<p class="empty">Yahoo has no result dates for your shares right now.</p>'}
    <h2>Economic data, next 10 days (${zoneName()})</h2>${d.events == null ? '<p class="empty">Yahoo did not send the economic calendar. Try again in a minute.</p>' : d.events.length ? `<table><thead><tr><th>Time</th><th>Area</th><th>Figure</th><th class="n">Expected</th><th class="n">Previous</th><th class="n">Actual</th></tr></thead><tbody>${d.events.map(e => { const k = at(e.time, { weekday: 'long', day: 'numeric', month: 'long' }), h = k === last ? '' : `<tr class="head"><td colspan="6">${k}</td></tr>`; last = k; return h + `<tr><td>${e.timed ? at(e.time, { hour: '2-digit', minute: '2-digit' }) : '<span class="dim">no time</span>'}</td><td>${where[e.region] || esc(e.region)}</td><td>${esc(e.event)} <span class="dim">${esc(e.period)}</span></td><td class="n">${n(e.expected)}</td><td class="n">${n(e.last)}</td><td class="n">${n(e.actual)}</td></tr>`; }).join('')}</tbody></table>` : '<p class="empty">No important figures in the next 10 days.</p>'}`;
}

// ---------- breakdown
const clip = t => t.length > 19 ? t.slice(0, 18) + '…' : t;
const SLICE = ['#ffa028', '#7ab8ff', '#3ecf7a', '#c792ea', '#ff6257', '#f4e04d', '#4dd8d8', '#ff8fc7', '#a3b86c', '#b08968', '#6f7fe8', '#e8c7a0'];
let xr = null, xrPlat = '', xrPick = null, xrShow = 100, xrFind = '';
function donut(id, title, rows, total, max = 11) {
  const special = r => ['Unknown', 'Not broken down'].includes(r[0]);
  const top = rows.slice(0, rows.length > max + 1 ? max : rows.length), rest = rows.slice(top.length);
  const list = top.map((r, i) => ({ name: r[0], value: r[1], color: special(r) ? '#77747c' : SLICE[i % SLICE.length], pick: 1 }));
  if (rest.length) list.push({ name: `${fmt(rest.length, 0)} others`, value: rest.reduce((a, r) => a + r[1], 0), color: '#4a484f' });
  let at = 0; const R = 80, C = 2 * Math.PI * R;
  const arcs = list.map((s, i) => { const len = s.value / total * C, gap = list.length > 1 && len > 3 ? 1.5 : 0, a = `<circle r="${R}" cx="110" cy="110" fill="none" stroke="${s.color}" stroke-width="42" stroke-dasharray="${Math.max(.1, len - gap)} ${C}" stroke-dashoffset="${-at}" data-slice="${id}-${i}"><title>${esc(s.name)} ${fmt(s.value / total * 100, 1)}%</title></circle>`; at += len; return a; }).join('');
  const lead = list[0];
  return `<section class="pie" data-pie="${id}"><h2>${title}</h2><div><svg viewBox="0 0 220 220" role="img" aria-label="${title}: ${list.slice(0, 5).map(s => `${esc(s.name)} ${fmt(s.value / total * 100, 1)}%`).join(', ')}"><g transform="rotate(-90 110 110)">${arcs}</g><text x="110" y="106" data-mid="1">${fmt(lead.value / total * 100, 1)}%</text><text x="110" y="126" class="s" data-sub="1">${esc(clip(lead.name))}</text></svg>
    <ul>${list.map((s, i) => `<li data-row="${id}-${i}" data-name="${esc(s.name)}" data-share="${fmt(s.value / total * 100, 1)}%"><${s.pick && (id === 'sector' || id === 'country') ? `button data-xpick="${id}|${esc(s.name)}"` : 'span'}><i style="background:${s.color}"></i><b>${esc(s.name)}</b><em>${fmt(s.value / total * 100, 1)}%</em><u>${eur(s.value)}</u></${s.pick && (id === 'sector' || id === 'country') ? 'button' : 'span'}></li>`).join('')}</ul></div></section>`;
}
async function showBreakdown(alive) {
  if (!view.classList.contains('busy')) view.innerHTML = wait('Opening every fund to see what it holds');
  xr = await api('xray?platform=' + encodeURIComponent(xrPlat));
  if (!alive()) return;
  if (!xr.items.length) { view.innerHTML = '<h1>Breakdown</h1><p class="empty">Add your positions on the PORT page first.</p><div><button class="btn go" data-fn="PORT">Open the portfolio</button></div>'; return; }
  const comp = xr.items.filter(x => /^Shares/.test(x.kind)), T = xr.total, inShares = comp.reduce((a, x) => a + x.value, 0), top10 = comp.slice(0, 10).reduce((a, x) => a + x.value, 0);
  const both = comp.filter(x => x.via.length > 1).length;
  view.innerHTML = `<div class="top"><div><h1>What you really own</h1><p>Every fund opened up and added to your single shares, crypto, metals and cash</p></div><div class="price">${eur(T)}</div></div>
    <div class="bar">${['', ...xr.platforms].map(p => `<button class="btn" data-xplat="${esc(p)}" aria-pressed="${p === xrPlat}">${esc(p || 'All platforms')}</button>`).join('')}</div>
    <dl class="facts"><div><dt>Companies</dt><dd>${fmt(comp.length, 0)}</dd></div><div><dt>In shares</dt><dd>${fmt(inShares / T * 100, 1)}%</dd></div><div><dt>Ten largest companies</dt><dd>${fmt(top10 / T * 100, 1)}%</dd></div><div><dt>Held in more than one way</dt><dd>${fmt(both, 0)}</dd></div></dl>
    ${xr.missing.length ? `<p class="note">Not opened up: ${[...new Set(xr.missing)].map(esc).join(', ')}. They count as one block, marked as unknown.</p>` : ''}
    <div class="pies">${donut('company', 'Companies and assets', xr.items.map(x => [x.name, x.value]), T, 14)}${donut('sector', 'Sectors', xr.sectors, T, 14)}${donut('country', 'Countries', xr.countries, T, 12)}${donut('kind', 'Types of investment', xr.kinds, T)}</div>
    <h2 id="xall">Every holding</h2><div class="bar"><input id="xfind" class="field" placeholder="Search a company" aria-label="Search a company" value="${esc(xrFind)}"><span id="xsel"></span></div><div class="scroll" id="xtable"></div>
    ${xr.funds.length ? `<h2>Your funds, ten largest holdings each</h2><div class="cards">${xr.funds.map(f => `<section><h3><button class="linkish" data-go="${esc(f.symbol)} GP">${esc(f.name)}</button></h3><p class="dim">${eur(f.value)}, ${f.count ? fmt(f.count, 0) + ' companies' : 'only its ten largest are public here'}</p><table><tbody>${f.top.map(h => `<tr><td>${esc(h[0])}</td><td><span class="range" style="width:60px;--w:${h[1] / f.top[0][1] * 100}%;--c:var(--blue)"></span></td><td class="n">${fmt(h[1])}%</td></tr>`).join('')}<tr class="sum"><td colspan="2">Ten largest</td><td class="n">${fmt(f.top.reduce((a, h) => a + h[1], 0), 1)}%</td></tr></tbody></table><p class="dim">Source: ${esc(f.issuer)}${f.date ? `, ${esc(f.date)}` : ''}</p></section>`).join('')}</div>` : ''}
    <p class="note">Holdings come from the fund companies and change every day, so small differences are normal. Sectors that VanEck and Global X do not publish come from Yahoo. Countries follow each fund company's own classification.</p>`;
  $('#xfind').oninput = e => { xrFind = e.target.value; xrShow = 100; paintHoldings(); };
  view.querySelectorAll('.pie').forEach(p => {
    const mid = p.querySelector('[data-mid]'), sub = p.querySelector('[data-sub]'), keep = [mid.textContent, sub.textContent];
    const on = k => { const li = p.querySelector(`[data-row="${k}"]`); mid.textContent = li.dataset.share; sub.textContent = clip(li.dataset.name); p.classList.add('hot'); p.querySelectorAll('.lit').forEach(x => x.classList.remove('lit')); li.classList.add('lit'); p.querySelector(`[data-slice="${k}"]`).classList.add('lit'); };
    p.onmouseover = e => { const k = e.target.closest('[data-slice]')?.dataset.slice || e.target.closest('[data-row]')?.dataset.row; if (k) on(k); };
    p.onmouseleave = () => { p.classList.remove('hot'); [mid.textContent, sub.textContent] = keep; p.querySelectorAll('.lit').forEach(x => x.classList.remove('lit')); };
  });
  paintHoldings();
}
function paintHoldings() {
  const q = xrFind.trim().toLowerCase(), l = xr.items.map((x, i) => ({ ...x, rank: i + 1 })).filter(x => (!q || x.name.toLowerCase().includes(q)) && (!xrPick || x[xrPick[0]] === xrPick[1]));
  const sum = l.reduce((a, x) => a + x.value, 0);
  $('#xsel').innerHTML = `${xrPick ? `<button class="btn" data-xclear="1">${esc(xrPick[1])} ×</button> ` : ''}<span class="dim">${fmt(l.length, 0)} holdings, ${eur(sum)}, ${fmt(sum / xr.total * 100, 1)}% of the total</span>`;
  $('#xtable').innerHTML = l.length ? `<table><thead><tr><th class="n">#</th><th>Name</th><th class="n">Weight</th><th></th><th class="n">Value</th><th>Sector</th><th>Country</th><th>Through</th></tr></thead><tbody>${l.slice(0, xrShow).map(x => `<tr><td class="n dim">${x.rank}</td><td>${x.symbol ? `<button class="linkish" data-go="${esc(x.symbol)} GP">${esc(x.name)}</button>` : esc(x.name)}</td><td class="n">${fmt(x.value / xr.total * 100, x.value / xr.total < .001 ? 3 : 2)}%</td><td><span class="range" style="width:80px;--w:${x.value / l[0].value * 100}%;--c:var(--amber)"></span></td><td class="n">${eur(x.value)}</td><td>${esc(x.sector)}</td><td>${esc(x.country)}</td><td class="dim">${x.via.map(v => `${esc(v[0])}${x.via.length > 1 ? ` ${eur(v[1])}` : ''}`).join(', ')}</td></tr>`).join('')}</tbody></table>${l.length > xrShow ? `<p style="padding-top:10px"><button class="btn" data-xmore="1">Show 200 more</button></p>` : ''}` : '<p class="empty">Nothing matches. Clear the search or the filter.</p>';
}

// ---------- implied volatility
const VOL_INDICES = [['^VIX', 'VIX, US shares'], ['^VXN', 'VXN, Nasdaq 100'], ['V2TX', 'VSTOXX, euro area'], ['V1X', 'VDAX-NEW, Germany'], ['^GVZ', 'GVZ, gold'], ['^OVX', 'OVX, oil'], ['^MOVE', 'MOVE, US bonds'], ['^VVIX', 'VVIX, the VIX itself'], ['^SKEW', 'SKEW, fear of a crash']];
const TWO = ['#3d8fe0', '#d97f16'];  // checked together for colour blindness on the dark background
let volSpan = store.get('volSpan', 365), volSort = ['iv30', -1], volData = null, volRows = null;
const share1 = v => v == null ? '–' : fmt(v * 100, 1) + '%';
const level = p => p < 20 ? 'Low' : p < 50 ? 'Below usual' : p < 80 ? 'Above usual' : 'High';
const standingBar = p => p.rank == null ? '' : `<span class="range" style="width:100%;--w:${p.rank}%;--c:${TWO[0]}" title="Between the lowest and the highest of the last year"></span>`;
const key2 = names => `<div class="bar">${names.map((n, i) => `<span class="key"><i style="background:${TWO[i]}"></i>${n}</span>`).join('')}</div>`;
// A small line chart on a numeric axis. lines: [{ name, points: [[x, y]] }]. Touching or hovering reads the values.
let plots = [];
function plot(lines, { label, x, y, ticks, mark }) {
  const W = 460, H = 220, L = 44, R = 12, T = 12, B = 28, all = lines.flatMap(l => l.points), xs = all.map(p => p[0]), ys = all.map(p => p[1]);
  const x0 = Math.min(...xs), x1 = Math.max(...xs), room = (Math.max(...ys) - Math.min(...ys)) * .12 || 1, y0 = Math.max(0, Math.min(...ys) - room), y1 = Math.max(...ys) + room;
  const X = v => L + (v - x0) / (x1 - x0 || 1) * (W - L - R), Y = v => T + (y1 - v) / (y1 - y0) * (H - T - B);
  const grid = [0, 1, 2, 3].map(i => y0 + (y1 - y0) * i / 3);
  plots.push({ lines, X, x, y });
  return `<div class="plot" data-plot="${plots.length - 1}"><p class="read dim" aria-live="off">${label}</p><svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(label)}">
    ${grid.map(v => `<path d="M${L} ${Y(v)}H${W - R}" class="g"/><text x="${L - 6}" y="${Y(v) + 4}" text-anchor="end">${fmt(v, 0)}%</text>`).join('')}
    ${ticks.filter(t => t >= x0 && t <= x1).map(t => `<text x="${X(t)}" y="${H - 8}" text-anchor="middle">${x(t)}</text>`).join('')}
    ${mark && mark >= x0 && mark <= x1 ? `<path d="M${X(mark)} ${T}V${H - B}" class="m"/>` : ''}
    ${lines.map((l, i) => `<path d="${l.points.map((p, n) => (n ? 'L' : 'M') + X(p[0]).toFixed(1) + ' ' + Y(p[1]).toFixed(1)).join('')}" fill="none" stroke="${TWO[i]}" stroke-width="2"${l.dash ? ' stroke-dasharray="5 4"' : ''}/>${l.points.length < 12 ? l.points.map(p => `<circle cx="${X(p[0])}" cy="${Y(p[1])}" r="4" fill="${TWO[i]}"/>`).join('') : ''}`).join('')}
    <path class="cross" d="" /></svg></div>`;
}
function readPlots() {
  view.querySelectorAll('.plot').forEach(box => {
    const p = plots[box.dataset.plot], svg = $('svg', box), read = $('.read', box), rest = read.textContent;
    svg.onpointermove = svg.onpointerdown = e => {
      const at = (e.clientX - svg.getBoundingClientRect().left) / svg.getBoundingClientRect().width * 460;
      const near = l => l.points.reduce((a, b) => Math.abs(p.X(b[0]) - at) < Math.abs(p.X(a[0]) - at) ? b : a), first = near(p.lines[0]);
      $('.cross', svg).setAttribute('d', `M${p.X(first[0])} 12V192`);
      read.textContent = `${p.x(first[0], true)}: ${p.lines.map(l => (p.lines.length > 1 ? l.name + ' ' : '') + fmt((l.points.find(q => q[0] === first[0]) || near(l))[1], 1) + '%').join(', ')}`;
    };
    svg.onpointerleave = () => { $('.cross', svg).setAttribute('d', ''); read.textContent = rest; };
  });
}
function lineChart(box, lines, format) {
  const c = LightweightCharts.createChart(box, { ...LOOK, autoSize: true, timeScale: { borderColor: '#2b2b31' } });
  wallCharts.push(c);
  for (const l of lines) c.addSeries(LightweightCharts.LineSeries, { color: l.color, lineWidth: 2, lineStyle: l.dash ? 2 : 0, priceLineVisible: false, lastValueVisible: l.last !== false, priceFormat: { type: 'custom', formatter: format, minMove: .01 } }).setData(l.points.map(([time, value]) => ({ time, value })));
  c.timeScale().fitContent();
}
function sourceNote(d) {
  const o = d.options, s = d.source && esc(d.source);
  if (o) return `${d.how === 'us' ? `European options have no free prices. These are the options of <b>${s}</b>, the same company listed in New York.` : d.how === 'follows' ? `This has no options of its own that we can read. These are the options of <b>${s}</b>, which follows the same market.` : 'Worked out by Desk Terminal from the option prices on Yahoo Finance.'} ${o.estimated ? '<b>Estimated:</b> there were no live quotes, so the last trades were used. ' : ''}Delayed about 15 minutes, last update ${at(o.time, { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })}.`;
  const mute = 'Yahoo did not send the option prices. Try again in a minute. ';
  if (d.iv30) return `${d.silent ? mute : 'There are no free option prices for this. '}The figure is the official index <b>${esc(d.index)}</b>, at the close of ${day(d.history.at(-1)[0])}.`;
  if (d.silent) return mute + 'Below is only how much it really moved.';
  return d.source ? `The options of ${s} are traded too little today to give a reliable figure.` : 'Nobody gives option prices for this for free. That is true for most European shares and funds. Below is only how much it really moved.';
}
const rankText = (d, least) => d.place.rank == null ? `<span class="dim">${d.source ? `${d.place.count} of ${least} days saved` : '–'}</span>` : `${fmt(d.place.rank, 0)} of 100`;
function impliedFacts(d) {
  const o = d.options || {}, gap = d.iv30 && d.realised ? (d.iv30 - d.realised) * 100 : null;
  return `<h2>Implied volatility</h2><dl class="facts"><div><dt>Expected, next 30 days</dt><dd>${share1(d.iv30)}</dd></div><div><dt>Expected move in 30 days</dt><dd>${d.move ? '±' + share1(d.move) : '–'}</dd></div><div><dt>Real, last 20 days</dt><dd>${share1(d.realised)}</dd></div>
    <div><dt>Expected minus real</dt><dd>${gap == null ? '–' : signed(gap, 1) + ' points'}</dd></div><div><dt>Rank in the last year${d.place.rank != null && d.index ? ` (${esc(d.index)})` : ''}</dt><dd>${rankText(d, d.least)}</dd></div>${o.skew == null ? '' : `<div><dt>Extra cost of protection</dt><dd>${signed(o.skew * 100, 1)} points</dd></div>`}${o.results ? `<div><dt>Next results</dt><dd>${day(o.results)}${o.results_estimated ? ' (estimate)' : ''}</dd></div>` : ''}</dl>
    <p class="note" style="margin-top:0">${sourceNote(d)}${state.fn === 'IV' ? '' : ` <button class="linkish" data-go="${esc(d.symbol)} IV">Open the charts</button>`}</p>`;
}
async function showImplied(alive) {
  const [head, d] = await Promise.all([heading(), api('volatility/' + encodeURIComponent(state.symbol))]);
  if (!alive()) return;
  dropWall(); plots = [];
  const o = d.options, last = d.closes.at(-1), terms = o ? o.terms : [], smile = terms.find(t => t.date === o.smile_date);
  const when_ = n => new Date(Date.parse(last[0]) + n * 864e5).toISOString().slice(0, 10), gone = d.history.length > 1;
  // One point for each weekday, as in the price line, so that the month ahead keeps its true width.
  const cone = d.iv30 ? Array.from({ length: 31 }, (_, n) => [when_(n), d.iv30 * Math.sqrt(n / 365)]).filter(([t], n) => !n || n === 30 || new Date(t).getUTCDay() % 6) : [];
  const after = o?.results && terms.find(t => t.date >= o.results);
  view.innerHTML = head + (d.move ? `<p class="text">Options expect a move of about <b>${share1(d.move)}</b> up or down in the next 30 days, so between <b>${px(last[1] * (1 - d.move))}</b> and <b>${px(last[1] * (1 + d.move))}</b>. The price should stay inside about two times out of three. It says how far, not in which direction.</p>` : '') + impliedFacts(d)
    + (cone.length ? `<h2>Expected range</h2>${key2(['Price, last four months', 'Expected range, next 30 days'])}<div class="volchart" id="cone"></div><p class="note">A bigger surprise is always possible.</p>` : '')
    + `<h2>${gone ? 'Expected against real, last year' : 'Real volatility, last year'}</h2>${gone ? key2([d.index ? `Expected (${esc(d.index)})` : 'Expected, from the days saved here', 'Real, 20 days']) : key2(['Real, 20 days'])}<div class="volchart" id="past"></div>
    <p class="note">${!gone && d.source ? 'Nobody gives the past implied volatility of single shares for free. The terminal saves one reading a day while it is open, and the line appears here. ' : ''}${gone ? 'When expected is above real, options are paying for more movement than there has been. ' : ''}${d.index && o ? `${esc(d.index)} is the official index and also counts options far from the price, so it is usually a little above our figure.` : ''}</p>`
    + (terms.length > 1 ? `<div class="cols"><section><h2>By expiry date</h2>${plot([{ name: 'Expected', points: terms.map(t => [Math.sqrt(t.days), t.vol * 100]) }], { label: 'Touch a point to read it', x: (v, full) => { const n = Math.round(v * v); return full ? `${n} days` : n < 60 ? n + 'd' : Math.round(n / 30.4) + 'm'; }, ticks: [7, 30, 91, 182, 365].map(Math.sqrt), mark: after && Math.sqrt(after.days) })}<p class="note">Normally it rises with time. When the near dates are higher, the market fears something close.${after ? ` The dashed line is the first date after the results (${day(o.results)}).` : ''}</p></section>
      ${smile && smile.smile.length > 2 ? `<section><h2>By strike price, ${day(smile.date)}</h2>${plot([{ name: 'Expected', points: smile.smile.map(([k, v]) => [(k / smile.forward - 1) * 100, v * 100]) }], { label: 'Touch the line to read it', x: (v, full) => full ? `${signed(v, 1)}% from the price` : signed(v, 0) + '%', ticks: [-40, -30, -20, -10, 0, 10, 20, 30, 40].filter((t, i, a) => { const w = Math.max(...smile.smile.map(([k]) => Math.abs(k / smile.forward - 1) * 100)); return w < 25 || t % 20 === 0; }), mark: null })}<p class="note">Left is protection from a fall, right is a bet on a rise. A higher left side means that investors pay more to protect themselves.</p></section>` : ''}</div>
      <div class="scroll" id="terms"><table><thead><tr><th>Until</th><th class="n">Days</th><th class="n">Implied volatility</th><th class="n">Expected move</th><th class="n">From</th><th class="n">To</th></tr></thead><tbody>${terms.map(t => { const m = t.vol * Math.sqrt(t.days / 365); return `<tr><td>${day(t.date)}${[t === after && 'first after the results', t.estimated && 'estimated from last trades'].filter(Boolean).map(x => `<small class="dim">${x}</small>`).join('')}</td><td class="n">${fmt(t.days, 0)}</td><td class="n">${share1(t.vol)}</td><td class="n">±${share1(m)}</td><td class="n">${px(last[1] * Math.max(0, 1 - m))}</td><td class="n">${px(last[1] * (1 + m))}</td></tr>`; }).join('')}</tbody></table></div>` : '');
  if (cone.length) lineChart($('#cone'), [{ color: TWO[0], points: d.closes.filter(p => p[0] >= when_(-120)) }, { color: TWO[1], dash: 1, points: cone.map(([t, m]) => [t, last[1] * (1 + m)]) }, { color: TWO[1], dash: 1, points: cone.map(([t, m]) => [t, last[1] * (1 - m)]) }], px);
  const from = when_(-365), cut = l => l.filter(p => p[0] >= from).map(([t, v]) => [t, v * 100]);
  lineChart($('#past'), [...(gone ? [{ color: TWO[0], points: cut(d.history) }] : []), { color: TWO[gone ? 1 : 0], points: cut(d.past) }], v => fmt(v, 1) + '%');
  readPlots();
}
function paintVolLines() {
  const box = $('#vollines'); if (!box) return;
  dropWall();
  view.querySelectorAll('[data-vspan]').forEach(b => b.setAttribute('aria-pressed', +b.dataset.vspan === volSpan));
  const from = new Date(Date.now() - volSpan * 864e5).toISOString().slice(0, 10);
  lineChart(box, Object.values(volData.lines).map((l, i) => ({ color: TWO[i], points: l.filter(p => p[0] >= from) })), v => fmt(v, 1));
}
function paintVolRows() {
  const box = $('#volrows'); if (!box) return;
  const cols = [['name', 'Name'], ['iv30', 'Expected, 30 days'], ['realised', 'Real, 20 days'], ['gap', 'Difference'], ['rank', 'Rank, 1 year'], ['move', 'Expected move'], ['euro', 'On your position'], ['results', 'Next results']];
  const l = volRows.rows.filter(r => !r.failed).map(r => ({ ...r, name: nameOf(r.symbol, r.name), gap: r.iv30 && r.realised ? r.iv30 - r.realised : null, rank: r.place.rank, euro: r.value && r.move ? r.value * r.move : null })), [k, way] = volSort;
  l.sort((a, b) => (a[k] == null) - (b[k] == null) || (a[k] == null ? 0 : (typeof a[k] === 'string' ? a[k].localeCompare(b[k]) : a[k] - b[k]) * way));
  const failed = volRows.rows.filter(r => r.failed || r.silent).length, tag = r => r.how === 'us' || r.how === 'follows' ? `<span class="dim"> from ${esc(r.source)}</span>` : r.from_index ? `<span class="dim"> ${esc(r.index)}</span>` : '';
  box.innerHTML = l.length ? `<div class="scroll"><table><thead><tr>${cols.map(([c, t]) => `<th class="${['name', 'results'].includes(c) ? '' : 'n'}" aria-sort="${c === k ? way > 0 ? 'ascending' : 'descending' : 'none'}"><button data-vsort="${c}">${t}${c === k ? way > 0 ? ' ▴' : ' ▾' : ''}</button></th>`).join('')}</tr></thead><tbody>${l.map(r => `<tr><td>${symBtn(r.symbol, 'IV')}<small>${esc(r.name)}${tag(r)}${r.estimated ? ' <span class="dim">(estimated)</span>' : ''}</small></td><td class="n">${share1(r.iv30)}</td><td class="n">${share1(r.realised)}</td><td class="n">${r.gap == null ? '–' : signed(r.gap * 100, 1)}</td><td class="n">${rankText(r, volRows.least)}</td><td class="n">${r.move ? '±' + share1(r.move) : '–'}</td><td class="n">${r.euro ? '±' + eur(r.euro) : '–'}</td><td>${r.results ? day(r.results) + (r.results_estimated ? '<small class="dim">estimate</small>' : '') : '–'}</td></tr>`).join('')}</tbody></table></div>
    <p class="note">Expected is what options say about the next 30 days, real is what happened in the last 20 trading days, both on a yearly scale. A dash means that nobody gives its option prices for free, as for most European shares and funds, or that its options are traded too little today. The moves of single positions cannot be added up, because they do not all happen together.${failed ? ` No answer from Yahoo for ${failed} of them: try again in a minute.` : ''}</p>` : '<p class="empty">Add positions on PORT or shares to your watchlist, and they appear here.</p>';
}
async function showVolatility(alive) {
  const d = await api('volatility');
  if (!alive()) return;
  volData = d; plots = [];
  const g = d.gauges.filter(x => !prefs.volOff.includes(x.symbol)), curve = d.curve, vix = d.gauges[0], back = curve.length > 2 && curve.find(c => c.days === 30)?.now > curve.find(c => c.days === 91)?.now;
  const month = curve.every(c => c.before);
  view.innerHTML = `<div class="top"><div><h1>Volatility</h1><p>How much movement investors are paying to be protected from</p></div></div>
    ${g.length ? `<div class="gauges">${g.map(x => `<section><h3>${x.name}</h3><p class="dim">${x.about}</p>${x.value == null ? `<p class="dim">${x.source} did not answer. Try again in a minute.</p>` : `<div class="val"><b>${fmt(x.value, 1)}</b><span>${x.change == null ? '' : signed(x.change, 1) + ' in the day'}</span>${spark(x.spark, true).replace('var(--up)', TWO[0])}</div>${standingBar(x)}<p>${x.rank == null ? '' : `<b>${level(x.percentile)}</b>: ${x.percentile < .5 ? 'the lowest of the last year' : `above ${fmt(x.percentile, 0)}% of the last year`} (${fmt(x.low, 1)} to ${fmt(x.high, 1)})`}</p><p class="dim">${x.source}, ${day(x.date)}</p>`}</section>`).join('')}</div>` : '<p class="empty">Every index is hidden. Switch them on in Customize, Volatility.</p>'}
    ${vix.value ? `<p class="text">A VIX of ${fmt(vix.value, 1)} means that options expect the S&amp;P 500 to move about ${fmt(vix.value * Math.sqrt(30 / 365), 1)}% up or down in a month.</p>` : ''}
    <h2>Your shares and watchlist</h2><div id="volrows">${wait('Reading the options of each one')}</div>
    <div class="cols">${!Object.keys(d.lines).length ? '' : `<section><h2>United States and Europe</h2><div class="bar">${[[365, '1Y'], [1095, '3Y'], [1826, '5Y']].map(([n, t]) => `<button class="btn" data-vspan="${n}">${t}</button>`).join('')}</div>${key2(Object.keys(d.lines))}<div class="volchart" id="vollines"></div></section>`}
    ${curve.length > 2 ? `<section><h2>What is expected further ahead</h2>${key2(month ? ['Now', 'A month ago'] : ['Now'])}${plot([{ name: 'Now', points: curve.map(c => [Math.sqrt(c.days), c.now]) }, ...(month ? [{ name: 'A month ago', dash: 1, points: curve.map(c => [Math.sqrt(c.days), c.before]) }] : [])], { label: 'Touch a point to read it', x: (v, full) => { const n = Math.round(v * v); return full ? `Next ${n} days` : n < 60 ? n + 'd' : Math.round(n / 30.4) + 'm'; }, ticks: [9, 30, 91, 182, 365].map(Math.sqrt) })}<p class="note">${back ? '<b>Upside down:</b> the next month is more feared than the next three. It happens in tense moments.' : '<b>Normal:</b> the near months are calmer than the far ones.'} S&amp;P 500, from the VIX family of Cboe.</p></section>` : ''}</div>
    <p class="note">US indices come from Yahoo Finance, delayed. VSTOXX and VDAX-NEW are the closes that STOXX publishes once a day. Choose what to show in <button class="linkish" data-set-tab="vol">Customize</button>. High volatility is not a signal to buy or sell.</p>`;
  paintVolLines(); readPlots();
  try { volRows = await api('volatility/mine'); } catch (e) { if (alive()) $('#volrows').innerHTML = `<p class="empty">${esc(e.message)}</p>`; return; }
  if (alive()) paintVolRows();
}

// ---------- alerts
let alertFor = '';
async function showAlerts(alive) {
  const d = await api('alerts');
  if (!alive()) return;
  follow([], d.map(a => a.symbol));
  const cond = a => a.kind === 'move' ? `moves ${fmt(a.level, 1)}% or more in a day` : `${a.kind === 'above' ? 'rises to' : 'falls to'} ${px(a.level)}`;
  const wait_ = d.filter(a => !a.fired), done = d.filter(a => a.fired), perm = inApp ? (window.DeskAndroid.canNotify?.() === false ? 'default' : 'none') : 'Notification' in window ? Notification.permission : 'denied';
  view.innerHTML = `<div class="top"><div><h1>Alerts</h1><p>${inApp ? 'A phone notification' : 'A sound and a notification'} when a price arrives where you want</p></div>${perm === 'default' ? '<button class="btn go" data-perm="1">Turn on notifications</button>' : perm === 'granted' || inApp ? '<button class="btn" data-ring="1">Try the sound</button>' : ''}</div>${perm === 'denied' ? '<p class="note">The browser is blocking notifications for this page. The sound and the yellow bar still work.</p>' : ''}
    <form class="edit" id="alert"><label>Symbol<input name="symbol" required size="12" value="${esc(alertFor || state.symbol)}"></label><label>Tell me when it<select name="kind"><option value="below">falls to</option><option value="above">rises to</option><option value="move">moves in a day by %</option><option value="rule">is ${ruleDrop()}% below its all-time high</option></select></label><label>Number<input name="level" inputmode="decimal" size="10"></label><button class="btn go">Add alert</button><button class="btn" type="button" data-allrule="1">Add the −60% rule to my whole watchlist</button></form><p class="note" id="amsg" role="status"></p>
    <h2>Waiting</h2>${wait_.length ? `<table><thead><tr><th>Symbol</th><th>Name</th><th>When it</th><th class="n">Price now</th><th class="n">Distance</th><th></th></tr></thead><tbody>${wait_.map(a => `<tr><td>${symBtn(a.symbol)}</td><td>${esc(a.name)}</td><td>${cond(a)}${a.note ? ` <span class="dim">(${esc(a.note)})</span>` : ''}</td><td class="n">${pxs(a.symbol, a.price)} ${esc(a.currency)}</td><td class="n">${a.kind === 'move' || !a.price ? '–' : pct((a.level / a.price - 1) * 100)}</td><td><button class="linkish" data-adel="${a.id}">Delete</button></td></tr>`).join('')}</tbody></table>` : '<p class="empty">No alerts yet. Add one above.</p>'}
    ${done.length ? `<h2>Already rung</h2><table><tbody>${done.map(a => `<tr><td>${symBtn(a.symbol)}</td><td>${esc(a.name)}</td><td>${cond(a)}</td><td>at ${px(a.fired_price)}, ${at(a.fired, { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })}</td><td><button class="linkish" data-adel="${a.id}">Delete</button></td></tr>`).join('')}</tbody></table>` : ''}
    <p class="note">${inApp ? 'An alert reaches you as a phone notification, also when the app is closed. While it is closed the prices are checked about every 15 minutes: a notification can come late, and a price that is touched and left between two checks is missed. Some phones delay the checks to save battery. Each alert rings once.' : 'Alerts are checked every second while Desk Terminal is open on the computer. The phone rings only while the terminal is open on its screen. If this page is closed they ring as soon as you open it again. With the computer off or asleep they do not work. Each alert rings once.'}</p>`;
  const kind = $('#alert').kind, level = $('#alert').level, sync = () => { level.disabled = kind.value === 'rule'; level.required = !level.disabled; }; kind.onchange = sync; sync();
  $('#alert').onsubmit = async e => { e.preventDefault(); const f = e.target; try { await api('alert', { symbol: f.symbol.value, kind: f.kind.value, level: num(f.level.value) }); phoneWatch(true); alertFor = ''; await render(); $('#amsg').textContent = 'Alert added.'; } catch (x) { $('#amsg').textContent = x.message; } };
}
// The Android app: have it look at the alerts and the news now, and ask to show notifications if it may not yet.
function phoneWatch(ask) {
  if (!inApp) return;
  if (ask && window.DeskAndroid.canNotify?.() === false) window.DeskAndroid.askNotify();
  window.DeskAndroid.watch?.();
}
// What a tapped notification asks for, such as "GP AAPL" or "NEWS".
function phoneOpen(wanted) {
  const [fn, symbol] = String(wanted || '').split(' ');
  if (FN[fn]) go(fn, symbol || state.symbol);
}
// Android says that the permission may have changed.
function notifyChanged() { if (['ALRT', 'SET'].includes(state.fn) && !document.activeElement?.matches('input, select')) render(true); }
const newsNotify = list => {
  const off = new Set(prefs.newsAlertOff), on = list.filter(x => !off.has(x.symbol)).length;
  return `<h2>News notifications</h2><p class="note" style="margin:0 0 8px">A notification when a new headline names one of your shares. With the app closed it checks about every 15 minutes.</p><div class="ticks"><label class="tick"><input type="checkbox" data-pref="newsAlerts" ${prefs.newsAlerts ? 'checked' : ''}> Notify me about news</label></div>
    ${!prefs.newsAlerts ? '' : `${window.DeskAndroid.canNotify?.() === false ? '<div class="bar"><button type="button" class="btn go" data-perm="1">Turn on notifications</button></div><p class="note">Android is not letting Desk Terminal show notifications yet.</p>' : ''}
    ${list.length ? `<fieldset class="srcs"><legend>Shares <small>${on} of ${list.length} on</small><button type="button" class="linkish" data-picknews="all">All</button><button type="button" class="linkish" data-picknews="none">None</button></legend><div>${list.map(x => `<label><input type="checkbox" data-newspick="${esc(x.symbol)}" ${off.has(x.symbol) ? '' : 'checked'}><span>${esc(x.name)}</span><small>${esc(x.symbol)}</small></label>`).join('')}</div></fieldset>` : '<p class="note">Add shares to your portfolio or watchlist to get their news.</p>'}`}`;
};
async function setNewsNotify(change) {
  Object.assign(prefs, change);
  await savePrefs(); phoneWatch('newsAlerts' in change && prefs.newsAlerts);
  const y = view.scrollTop; await render(true); view.scrollTop = y;
}
let audio = null;
function ring() {
  try {
    audio ??= new AudioContext(); audio.resume();
    [880, 1175, 880, 1175].forEach((f, i) => { const o = audio.createOscillator(), g = audio.createGain(), t = audio.currentTime + i * .18; o.frequency.value = f; g.gain.setValueAtTime(.0001, t); g.gain.exponentialRampToValueAtTime(.25, t + .02); g.gain.exponentialRampToValueAtTime(.0001, t + .17); o.connect(g).connect(audio.destination); o.start(t); o.stop(t + .18); });
  } catch { /* the browser wants one click on the page before any sound */ }
}
const rung = new Set();
let worker = null;
if ('serviceWorker' in navigator && location.protocol === 'https:') navigator.serviceWorker.register('sw.js').then(() => navigator.serviceWorker.ready).then(r => { worker = r; }).catch(() => {});
function onAlert(a) {
  if (rung.has(a.id)) return; rung.add(a.id);
  const text = `${a.name} ${a.kind === 'move' ? 'is moving a lot' : a.kind === 'above' ? 'rose to' : 'fell to'} ${px(a.fired_price)}${a.note ? `, ${a.note}` : ''}`;
  $('#bells').insertAdjacentHTML('beforeend', `<div role="alert"><b>ALERT</b><span>${esc(text)}</span><button data-go="${esc(a.symbol)} GP">Open chart</button><button data-aseen="${a.id}">OK</button></div>`);
  ring();
  if (inApp) phoneWatch();  // the Android app posts the notification itself
  else if (worker && Notification.permission === 'granted') worker.showNotification('Desk Terminal', { body: text, tag: 'desk' + a.id, icon: 'icon-192.png', vibrate: [200, 100, 200] });
  else if ('Notification' in window && Notification.permission === 'granted') { const n = new Notification('Desk Terminal', { body: text, tag: 'desk' + a.id, requireInteraction: true }); n.onclick = () => { window.focus(); go('GP', a.symbol); n.close(); }; }
}

// ---------- company
// The figures of one company, without the ones Yahoo did not send.
function companyFacts(p) {
  const share = v => v == null ? null : fmt(v * 100, 1) + '%';
  return [['Market value', p.market_cap && big(p.market_cap)], ['Price / earnings', p.pe_ratio && fmt(p.pe_ratio, 1)], ['Forward P/E', p.forward_pe && fmt(p.forward_pe, 1)], ['Price / book', p.price_to_book && fmt(p.price_to_book, 1)],
    ['Revenue growth', share(p.revenue_growth)], ['Earnings growth', share(p.earnings_growth)], ['Gross margin', share(p.gross_margin)], ['Net margin', share(p.profit_margin)], ['Return on equity', share(p.return_on_equity)],
    ['Debt / equity', p.debt_to_equity != null ? fmt(p.debt_to_equity, 0) + '%' : null], ['Current ratio', p.current_ratio && fmt(p.current_ratio, 1)], ['Beta', p.beta && fmt(p.beta, 2)], ['Shares sold short', p.shares_short && big(p.shares_short)],
    ['Short, of free float', p.shares_short && p.shares_float ? fmt(p.shares_short / p.shares_float * 100, 1) + '%' : null], ['Employees', p.employees && fmt(p.employees, 0)]].filter(x => x[1]);
}
async function showProfile(alive) {
  const paying = api('dividends/' + encodeURIComponent(state.symbol)).catch(() => null);
  const [head, p] = await Promise.all([heading(), api('profile/' + encodeURIComponent(state.symbol))]);
  if (!alive()) return;
  paying.then(d => { if (alive() && $('#paid')) $('#paid').innerHTML = companyDividends(d); });
  const facts = companyFacts(p);
  api('volatility/' + encodeURIComponent(state.symbol)).then(v => { if (alive() && $('#ivbox')) $('#ivbox').innerHTML = impliedFacts(v); }).catch(() => { $('#ivbox')?.remove(); });
  view.innerHTML = head + `<p class="dim">${[p.sector, p.industry_category, p.hq_country].filter(Boolean).map(esc).join(', ')}</p><dl class="facts">${facts.map(([k, v]) => `<div><dt>${k}</dt><dd>${v}</dd></div>`).join('')}</dl><div id="ivbox"><h2>Implied volatility</h2>${wait('Reading the options')}</div><div id="paid"><h2>Dividends</h2>${wait('Reading the dividends')}</div>
    <p class="text">${esc(p.long_description || 'Yahoo did not send the description. Open this page again in a minute.')}</p>${p.targets ? `<h2>What analysts expect in a year</h2><dl class="facts"><div><dt>Lowest target</dt><dd>${px(p.targets.low)}</dd></div><div><dt>Average target</dt><dd>${px(p.targets.mean)}</dd></div><div><dt>Highest target</dt><dd>${px(p.targets.high)}</dd></div>${p.targets.current ? `<div><dt>Average against price</dt><dd class="${tone(p.targets.mean - p.targets.current)}">${pct((p.targets.mean / p.targets.current - 1) * 100)}</dd></div>` : ''}</dl><p class="note">Targets are opinions and are often wrong.</p>` : ''}${p.holders ? `<h2>Largest shareholders</h2><table><tbody>${p.holders.map(h => `<tr><td>${esc(h.name)}</td><td class="n">${fmt(h.pct, 1)}%</td><td class="n">$${big(h.value)}</td></tr>`).join('')}</tbody></table>` : ''}${p.company_url ? `<p class="note"><a class="linkish" href="${link(p.company_url)}" target="_blank" rel="noopener noreferrer">${esc(p.company_url)}</a></p>` : ''}`;
}

// ---------- quick details next to a name
const factList = l => `<dl class="facts">${l.map(([k, v]) => `<div><dt>${k}</dt><dd>${v}</dd></div>`).join('')}</dl>`;
const shareRows = l => `<table><tbody>${l.map(h => `<tr><td>${esc(h.name)}</td><td class="n">${fmt(h.pct, 1)}%</td></tr>`).join('')}</tbody></table>`;
const money = (euro, raw, currency) => euro ? '€' + big(euro) : raw && `${big(raw)} ${esc(currency || '')}`;
function peekBody(s, p) {
  if (p.kind === 'other') return `<p class="note">${esc(p.about)}</p>`;
  if (p.kind === 'fund') {
    const h = p.holdings;
    const facts = [['Fund size', money(p.assets_eur, p.assets, p.currency)], ['Yearly cost', p.cost != null && fmt(p.cost, 2) + '%'], ['Category', p.category && esc(p.category)], ['Provider', p.family && esc(p.family)]].filter(x => x[1]);
    return `${facts.length ? '<h3>Figures</h3>' + factList(facts) : ''}<h3>What the fund holds</h3>${h ? `<table><tbody>${h.rows.map(r => `<tr><td>${r.symbol ? `<button class="linkish" data-go="${esc(r.symbol)} GP">${esc(r.name)}</button>` : esc(r.name)}</td><td class="n">${fmt(r.weight, 1)}%</td></tr>`).join('')}</tbody></table>
      <p class="note">Ten largest${h.count ? ` of ${fmt(h.count, 0)}` : ''}. Source: ${esc(h.issuer)}${h.date ? `, ${esc(h.date)}` : ''}.</p>` : '<p class="note">The list of holdings is not available right now.</p>'}`;
  }
  const facts = companyFacts({ ...p, market_cap: null });
  const value = money(p.market_cap_eur, p.market_cap, p.currency);
  if (value) facts.unshift(['Market value', value]);
  const owned = [['Company insiders', p.insiders_pct], ['Institutions', p.institutions_pct]].filter(x => x[1] != null).map(([k, v]) => [k, fmt(v, 1) + '%']);
  return `<h3>Figures</h3>${facts.length ? factList(facts) : '<p class="note">Yahoo did not send the figures.</p>'}<h3>Who holds the shares</h3>${owned.length ? factList(owned) : ''}
    ${p.institutions.length ? '<h4>Largest institutions</h4>' + shareRows(p.institutions) : ''}${p.funds.length ? '<h4>Largest funds</h4>' + shareRows(p.funds) : ''}
    ${p.institutions.length || p.funds.length ? '<p class="note">From Yahoo Finance, based on reports that can be some months old.</p>' : '<p class="note">Yahoo has no list of shareholders for this company.</p>'}
    <p><button class="linkish" data-go="${esc(s)} DES">Open the company page</button></p>`;
}
function closePeek() {
  $('#peek')?.remove();
  view.querySelector('[data-peek]')?.setAttribute('aria-expanded', 'false');
}
async function togglePeek(b) {
  if ($('#peek')) return closePeek();
  const s = b.dataset.peek, box = document.createElement('div');
  box.id = 'peek'; box.setAttribute('role', 'dialog'); box.setAttribute('aria-label', 'Details of ' + s);
  box.innerHTML = wait('Loading details'); b.parentElement.append(box); b.setAttribute('aria-expanded', 'true');
  let html;
  try { html = peekBody(s, await api('peek/' + encodeURIComponent(s))); } catch (e) { html = `<p class="note">${esc(e.message)}</p>`; }
  if (box.isConnected) box.innerHTML = html;
}
// A click elsewhere or Escape closes the panel.
document.addEventListener('pointerdown', e => { if (!e.target.closest('#peek, [data-peek]')) closePeek(); });
document.addEventListener('keydown', e => { if (e.key === 'Escape' && $('#peek')) { closePeek(); view.querySelector('[data-peek]')?.focus(); } });

// ---------- dividends
let divs = null;  // the last report, so the portfolio does not flicker while it is read again
let notesOpen = false;  // the page is redrawn often: keep the notes as the user left them
// Everything that keeps a dividend out of the total, in one closed box and grouped by what to do about it.
function dividendNotes(d, onDividends) {
  const groups = [
    [d.undated, 'No purchase date', onDividends ? 'Write since when you have held them in the table below.' : 'Open Dividends and write since when you have held them.', true],
    [d.failed, 'No answer from Yahoo right now', 'They are read again later.', true],
    [d.unlisted, 'No dividend history on Yahoo', 'Usual for turbos, certificates and many ETPs, which pay none: nothing to fix. If one of them does pay, it is not in the total.', false],
  ].filter(g => g[0].length);
  if (!groups.length) return '';
  const count = l => l.reduce((a, g) => a + g[0].length, 0), check = count(groups.filter(g => g[3]));
  return `<details class="dnotes${check ? ' check' : ''}" ${notesOpen ? 'open' : ''}><summary>${check ? `Dividends incomplete: ${check} to check` : `Dividend notes: ${count(groups)} with nothing to read`}</summary>${groups.map(([list, title, text]) => `<h3>${title} (${list.length})</h3><p>${text}</p><ul>${list.map(x => `<li>${esc(nameOf(x.symbol, x.name) || code(x.symbol))}</li>`).join('')}</ul>`).join('')}</details>`;
}
document.addEventListener('toggle', e => { if (e.target.classList?.contains('dnotes')) notesOpen = e.target.open; }, true);
const perShare = (v, c) => `${fmt(v, v < 1 ? 4 : 2)} ${esc(c)}`;
const taxNote = tax => tax ? `Shown after ${fmt(tax, tax % 1 ? 2 : 0)}% tax, as set in Customize.` : 'Shown before tax. You can set the tax withheld in Customize.';
const PAID = { paid: 'Paid', passed: 'Ex-date passed', due: 'Due', announced: 'Announced' };
function companyDividends(d) {
  if (!d) return '<h2>Dividends</h2><p class="empty">Yahoo did not send the dividends. Open this page again in a minute.</p>';
  if (!d.payments.length) return '<h2>Dividends</h2><p class="empty">No dividend on record. Some companies pay none, and accumulating funds reinvest them.</p>';
  const m = d.mine, fact = (k, v) => `<div><dt>${k}</dt><dd>${v}</dd></div>`;
  return `<h2>Dividends</h2><dl class="facts">${fact('Per share, last 12 months', perShare(d.year_per_share, d.currency))}${d.yield == null ? '' : fact('Yield at this price', fmt(d.yield) + '%')}${d.next_ex ? fact('Next ex-date', day(d.next_ex)) : ''}${d.pay_date ? fact('Next payment', day(d.pay_date)) : ''}${m ? fact('You received', eur(m.received)) + fact('Still to come to you', eur(m.pending)) + fact('About per year', eur(m.yearly)) : ''}</dl>
    ${m?.needs_date ? '<p class="note">Some of your shares have no purchase date, so what they received is not counted. <button class="linkish" data-fn="DIV">Add the date</button></p>' : ''}
    <div class="bar"><table><thead><tr><th>Year</th><th class="n">Per share</th></tr></thead><tbody>${d.years.map(([y, v]) => `<tr><td>${y}</td><td class="n">${perShare(v, d.currency)}</td></tr>`).join('')}</tbody></table><table><thead><tr><th>Ex-date</th><th class="n">Per share</th></tr></thead><tbody>${d.payments.map(([x, v]) => `<tr><td class="nw">${day(x)}</td><td class="n">${perShare(v, d.currency)}</td></tr>`).join('')}</tbody></table></div>
    <p class="note">Per share amounts are adjusted for splits. You must own a share before its ex-date to receive the dividend.${m ? ' ' + taxNote(m.tax) : ''}</p>`;
}
async function showDividends(alive, quiet) {
  if (!quiet && !view.classList.contains('busy')) view.innerHTML = '<h1>Dividends</h1>' + wait('Reading the dividends of your positions');
  const d = await api('dividends');
  if (!alive()) return;
  divs = d;
  const example = !$('#demo').hidden;
  const coming = d.payments.filter(p => p.status === 'due' || p.status === 'announced').reverse(), past = d.payments.filter(p => p.status === 'paid' || p.status === 'passed');
  const list = l => `<div class="scroll"><table class="since"><thead><tr><th>Ex-date</th><th>Position</th><th class="n">Shares then</th><th class="n">Per share</th><th class="n">In euro</th><th>Status</th></tr></thead><tbody>${l.map(p => `<tr><td class="nw">${day(p.ex)}</td><td>${esc(p.name)} <span class="dim">${esc(p.platform)}</span></td><td class="n">${qty(p.shares)}</td><td class="n">${perShare(p.per_share, p.currency)}</td><td class="n">${p.estimated ? '≈ ' : ''}${eur(p.euro)}</td><td class="nw">${PAID[p.status]}${p.pay ? ` ${day(p.pay)}` : ''}</td></tr>`).join('')}</tbody></table></div>`;
  view.innerHTML = `<div class="top"><div><h1>Dividends</h1><p>${taxNote(d.tax)}</p></div>
    <div class="price"><span>${eur(d.received)}</span><small>received so far</small></div>
    <div class="price"><span>${eur(d.pending)}</span><small>still to come${coming.some(p => p.estimated) ? ', partly estimated' : ''}</small></div>
    <div class="price"><span>${eur(d.yearly)}</span><small>about per year, at the last 12 months' rate</small></div></div>
    ${dividendNotes(d, true)}
    ${!d.rows.length ? '<p class="empty">None of your positions has paid a dividend on record. Accumulating funds reinvest them instead.</p>' : `<h2>By position</h2><div class="scroll"><table class="since"><thead><tr><th>Position</th><th class="n">Received</th><th class="n">To come</th><th class="n">Per year</th><th>Shares without a purchase: held since</th></tr></thead><tbody>${d.rows.map(r => `<tr><td>${symBtn(r.symbol, 'DES')} ${esc(nameOf(r.symbol, r.name))} <span class="dim">${esc(r.platform)}${r.quantity ? '' : ', sold'}</span>${r.check_split ? ' <span class="chip">split: check the quantity of this position</span>' : ''}</td><td class="n">${eur(r.received)}</td><td class="n">${eur(r.pending)}</td><td class="n">${eur(r.yearly)}</td><td class="nw">${example || !r.untraced ? '–' : `<input type="date" aria-label="${esc(r.name)}: held since" data-since-of="${esc(r.symbol)}" data-platform="${esc(r.platform)}" value="${r.since || ''}" max="${new Date().toLocaleDateString('en-CA')}"> <span class="dim">${qty(r.untraced)} shares</span>`}</td></tr>`).join('')}</tbody></table></div>`}
    <p class="note" id="divmsg" role="status"></p>
    ${coming.length ? `<h2>Announced, not yet paid</h2>${list(coming)}<p class="note">≈ is an estimate: the new amount is not published here, so the one of the same time last year, or the latest, is used.</p>` : ''}
    ${past.length ? `<h2>Every dividend</h2>${list(past.slice(0, 200))}` : ''}
    <p class="note">Worked out from Yahoo Finance: amount per share times the shares you held before the ex-date, turned into euro at that day's rate. Your bank can differ: it pays days or weeks later, at its own rate, and takes its own taxes. Dividends in the files you import are not read.</p>`;
  view.querySelectorAll('[data-since-of]').forEach(i => { i.onchange = async () => {
    try { await api('dividends/since', { platform: i.dataset.platform, symbol: i.dataset.sinceOf, since: i.value }); await render(true); }
    catch (x) { $('#divmsg').textContent = x.message; }
  }; });
}
// The dividends of the portfolio page arrive after the prices: fill them in and close the sum.
function paintDividends(rows, realised) {
  if (!divs || !$('[data-f="dtotal"]')) return;
  const of = l => divs.rows.filter(l), sum = l => l.reduce((a, r) => a + r.received, 0);
  rows.forEach((r, k) => { const m = of(x => x.platform === r.platform && x.symbol === r.symbol)[0]; setCell(`div${k}`, m?.needs_date && !m.received ? 'add date' : m ? eur(m.received) : '–'); });
  for (const p of new Set(rows.map(r => r.platform))) setCell(`sdiv${p}`, eur(sum(of(x => x.platform === p))));
  setCell('sdiv*', eur(divs.received));
  const gain = folioSum(rows).gain, closed = folioSum(rows).closed, total = gain + realised + closed + divs.received;
  setCell('dtotal', eurS(total), total);
  $('#dsum').innerHTML = `Open gain ${eurS(gain)} + sales ${eurS(realised)} +${closed ? ` closed results ${eurS(closed)} +` : ''} dividends ${eurS(divs.received)} = <b class="${tone(total)}">${eurS(total)}</b>. ${divs.pending ? `Dividends announced but not yet paid, not in the total: ${eur(divs.pending)}. ` : ''}<button class="linkish" data-fn="DIV">See every dividend</button>`;
  $('#dnotes').innerHTML = dividendNotes(divs);
}
let kind = 'income';
async function showFinancials(alive) {
  const [head, d] = await Promise.all([heading(), api(`financials/${encodeURIComponent(state.symbol)}?kind=${kind}`)]);
  if (!alive()) return;
  const val = v => v == null ? '' : `<span class="${v < 0 ? 'down' : ''}">${Math.abs(v) < 1000 ? fmt(v) : big(v)}</span>`;
  view.innerHTML = head + `<div class="bar">${[['income', 'Income'], ['balance', 'Balance sheet'], ['cash', 'Cash flow']].map(([k, n]) => `<button class="btn" data-kind="${k}" aria-pressed="${k === kind}">${n}</button>`).join('')}</div>
    <div class="scroll"><table><thead><tr><th>Year ending</th>${d.cols.map(c => `<th class="n">${day(c)}</th>`).join('')}</tr></thead><tbody>${d.rows.map(r => `<tr class="${r.head ? 'head' : ''}"><td style="padding-left:${9 + Math.min(r.level, 5) * 9}px">${esc(r.label)}</td>${r.values.map(v => `<td class="n">${val(v)}</td>`).join('')}</tr>`).join('')}</tbody></table></div><p class="note">Source: ${esc(d.source)}. Amounts are in the currency the company reports in.</p>`;
}
async function showFilings(alive) {
  const [head, d] = await Promise.all([heading(), api('filings/' + encodeURIComponent(state.symbol))]);
  if (!alive()) return;
  view.innerHTML = head + `<div class="scroll"><table><thead><tr><th>Date</th><th>Type</th><th>What it is</th><th>Document</th></tr></thead><tbody>${d.rows.map(r => `<tr><td>${day(r.date)}</td><td>${esc(r.form)}</td><td>${esc(r.what)}</td><td><a href="${link(r.url)}" target="_blank" rel="noopener noreferrer">Open on SEC.gov</a></td></tr>`).join('')}</tbody></table></div>`;
}
async function showInsiders(alive) {
  if (!view.classList.contains('busy')) view.innerHTML = wait('Reading insider reports from the SEC, about 20 seconds the first time');
  const [head, d] = await Promise.all([heading(), api('insiders/' + encodeURIComponent(state.symbol))]);
  if (!alive()) return;
  const sum = c => d.rows.filter(r => r.code === c).reduce((a, r) => a + (r.value || 0), 0);
  view.innerHTML = head + (d.rows.length ? `<dl class="facts"><div><dt>Bought on the market</dt><dd class="up">$${big(sum('P'))}</dd></div><div><dt>Sold on the market</dt><dd class="down">$${big(sum('S'))}</dd></div></dl>
    <div class="scroll"><table><thead><tr><th>Date</th><th>Person</th><th>Operation</th><th class="n">Shares</th><th class="n">Price $</th><th class="n">Value $</th><th>Document</th></tr></thead><tbody>${d.rows.map(r => `<tr><td>${day(r.date?.slice(0, 10))}</td><td>${esc(r.insider)}<br><span class="dim">${esc(r.position)}</span></td><td class="${r.code === 'P' ? 'up' : r.code === 'S' ? 'down' : ''}">${esc(r.what || r.code)}</td><td class="n">${fmt(r.shares, 0)}</td><td class="n">${r.price ? fmt(r.price) : '–'}</td><td class="n">${r.value ? big(r.value) : '–'}</td><td><a href="${link(r.url)}" target="_blank" rel="noopener noreferrer">Open</a></td></tr>`).join('')}</tbody></table></div>` : '<p class="empty">No insider trades found in the latest reports. Many foreign companies are exempt.</p>')
    + `<p class="note">Covers the latest 20 reports. Sales are often scheduled in advance; purchases on the market are rarer.${d.failed ? ` ${d.failed} reports could not be read.` : ''}</p>`;
}
const story = (n, side) => `<a class="story ${fresh.has(n.url) ? 'fresh' : ''}" href="${link(n.url)}" target="_blank" rel="noopener noreferrer"><span class="t">${side === true && !prefs.newsTags ? '' : n.symbols.slice(0, 6).map(s => `<i class="${held.has(s) ? 'mine' : ''}">${esc(s)}</i>`).join('')}${esc(n.title)}</span>${side === true && !prefs.newsSource ? '' : `<small><span class="src">${esc(n.source)}</span>, ${ago(n.time)}${n.from ? `, translated from ${esc(n.from)}` : ''}</small>`}</a>`;
let known = null, fresh = new Set();
// Headlines that name none of your symbols can be hidden.
const withTicker = items => prefs.newsTagged ? items.filter(n => n.symbols.length) : items;
const tickerSwitch = css => `<button class="${css}" data-tagged="1" aria-pressed="${prefs.newsTagged}" title="Show only the headlines that name one of your symbols">${prefs.newsTagged ? 'Show all news' : 'Only with a ticker'}</button>`;
const NO_TICKER = '<p class="empty">No headline here names one of your symbols. Show all news to read the others.</p>';
async function showCompanyNews(alive) {
  const [head, d] = await Promise.all([heading(), api('news/' + encodeURIComponent(state.symbol))]);
  if (alive()) view.innerHTML = head + d.items.map(n => story(n)).join('');
}

// ---------- screens
async function showMovers(alive) {
  const d = await api('movers');
  if (!alive()) return;
  view.innerHTML = `<h1>Movers on the US market</h1><div class="cols">${d.map(g => `<section><h2>${g.title}</h2><table><thead><tr><th>Symbol</th><th>Company</th><th class="n">Price $</th><th class="n">Day %</th><th class="n">Volume</th></tr></thead><tbody>${g.rows.map(r => `<tr><td>${symBtn(r.symbol)}</td><td>${esc(r.name)}</td><td class="n">${px(r.price)}</td><td class="n ${tone(r.pct)}">${pct(r.pct)}</td><td class="n">${big(r.volume)}</td></tr>`).join('')}</tbody></table></section>`).join('')}</div>`;
}
async function showRule(alive) {
  if (!view.classList.contains('busy')) view.innerHTML = wait('Reading the full price history of your shares');
  const d = await api('rule');
  if (!alive()) return;
  const ok = d.filter(r => r.price != null), no = d.filter(r => r.price == null), drop = ruleDrop(), hit = ok.filter(r => r.down <= -drop).length;
  view.innerHTML = `<div class="top"><div><h1>The ${ruleName()} rule</h1><p>${hit} of ${ok.length} are at least ${drop}% below their all-time high.</p></div></div>
    <p class="text">You can change this line: write your own percentage. A line like this shows at a glance which shares have fallen far from their highest price, so you decide in advance when one is worth a closer look. It is used here, on the daily price charts and in new rule alerts. Alerts already set keep their level.</p>${ruleForm()}
    <div class="scroll"><table><thead><tr><th>Symbol</th><th>Name</th><th class="n">Price</th><th class="n">All-time high</th><th>Reached on</th><th class="n">From high</th><th></th><th class="n">${ruleName()} level</th><th class="n">Still to fall</th></tr></thead><tbody>${ok.map(r => `<tr><td>${symBtn(r.symbol)}</td><td>${esc(r.name)} ${r.held ? '<span class="chip">held</span>' : ''}</td><td class="n">${px(r.price)} ${esc(r.currency)}</td><td class="n">${px(r.ath)}</td><td>${day(r.ath_date)}</td><td class="n">${pct(r.down)}</td><td><span class="range" style="--w:${Math.min(100, -r.down * 100 / drop).toFixed(0)}%;--c:var(--${r.down <= -drop ? 'accent' : 'blue'})"></span></td><td class="n">${px(r.target)}</td><td class="n">${r.down <= -drop ? '<span class="chip">below level</span>' : pct(r.gap)}</td></tr>`).join('')}</tbody></table></div>
    <p class="note">Highs are the highest traded price Yahoo has, adjusted for share splits. A big fall alone does not mean a share is cheap.${no.length ? ' No price history for: ' + no.map(r => esc(r.name)).join(', ') + '.' : ''}</p>`;
}
let folio = null;
const folioSum = l => { const ok = l.filter(r => r.value != null), s = k => ok.reduce((a, r) => a + (r[k] || 0), 0), value = s('value'), cost = s('cost'), d = s('day'), still = ok.filter(r => ['cash', 'deposit'].includes(r.kind) && r.currency === 'EUR').reduce((a, r) => a + r.cost, 0); return { value, cost, day: d, gain: value - cost, pct: cost - still ? (value - cost) / (cost - still) * 100 : null, closed: s('result'), dayPct: value - d ? d / (value - d) * 100 : null, missing: l.length - ok.length }; };
const setCell = (k, text, sign) => { const e = view.querySelector(`[data-f="${CSS.escape(k)}"]`); if (!e || e.textContent === text) return; e.textContent = text; if (sign !== undefined) { e.classList.remove('up', 'down'); if (tone(sign)) e.classList.add(tone(sign)); } };
function folioTick(t) {
  const hit = folio.filter(r => (r.manual ? r.turbo?.symbol === t.symbol : r.symbol === t.symbol) && r.value != null);
  if (!hit.length) return;
  for (const r of hit) {
    const k = folio.indexOf(r);
    if (r.turbo) { r.price = Math.max(0, r.manual_price + r.turbo.side * (t.price - r.turbo.start) * r.turbo.ratio * r.turbo.rate); r.value = r.quantity * r.price; setCell(`price${k}`, px(r.price)); }
    else { r.price = t.price; r.value = r.quantity * t.price * r.rate; r.day = r.quantity * t.change * r.rate; }
    const g = r.value - r.cost;
    setCell(`day${k}`, eurS(r.day), r.day); setCell(`value${k}`, eur(r.value)); setCell(`gain${k}`, eurS(g), g); setCell(`gp${k}`, pct(r.cost ? g / r.cost * 100 : null), g);
  }
  for (const p of [...new Set(hit.map(r => r.platform)), '*']) {
    const s = folioSum(p === '*' ? folio : folio.filter(r => r.platform === p));
    setCell(`sday${p}`, eurS(s.day), s.day); setCell(`svalue${p}`, eur(s.value)); setCell(`sgain${p}`, eurS(s.gain), s.gain); setCell(`sgp${p}`, pct(s.pct), s.gain);
    if (p === '*') { setCell('hvalue', eur(s.value)); setCell('hday', `${eurS(s.day)} last session (${pct(s.dayPct)})`, s.day); setCell('hgain', eurS(s.gain), s.gain); setCell('hgp', `${pct(s.pct)} since purchase`, s.gain); }
  }
  paintDividends(folio, realisedShown);
}
// ---------- files from banks, and example portfolios
let imported = null, examples = null, exampleOn = null;
async function changedFolio() { held = new Set(); xrPlat = ''; await loadBoard(); await render(); loadNews(); }
function paintDemo(name) {
  const el = $('#demo'); el.hidden = !name;
  el.innerHTML = name ? `<span>You are looking at an example: <b>${esc(name)}</b>. It is not your money.</span><button class="btn" data-example="">Back to my portfolio</button>` : '';
}
const importBox = () => `<div id="drop"><b>Bring in a file from your bank or broker</b><p>Download your operations or your positions as CSV, Excel (.xlsx) or text, then choose the file here or drop it on this box. You see everything before it is added, and the file stays on this ${inApp ? 'phone' : 'computer'}.</p><button class="btn go" data-pickfile="1">Choose a file</button> <button class="linkish" data-fn="IMPH">How to prepare the file, by hand or with your AI</button><input id="file" type="file" accept=".csv,.txt,.tsv,.xlsx,.xls,.html,.htm" hidden></div><p class="note" id="folmsg" role="status"></p>`;
const exampleYears = () => [1, 5, 10].includes(store.get('exyears', 1)) ? store.get('exyears', 1) : 1;
const yearPick = () => `<div class="bar" role="group" aria-label="Invested how long ago">${[1, 5, 10].map(n => `<button class="btn ${n === exampleYears() ? 'go' : ''}" data-exyears="${n}" aria-pressed="${n === exampleYears()}">${n} year${n > 1 ? 's' : ''}</button>`).join('')}</div>`;
const yearsAgo = () => exampleYears() > 1 ? `${exampleYears()} years` : 'one year';
// Only the buttons and the note change while your own portfolio is on screen, so the list of examples stays open.
function paintYears() {
  view.querySelectorAll('[data-exyears]').forEach(b => { const on = +b.dataset.exyears === exampleYears(); b.classList.toggle('go', on); b.setAttribute('aria-pressed', on); });
  view.querySelectorAll('.exago').forEach(el => { el.textContent = yearsAgo(); });
}
const exampleCards = (current, years) => `<p class="dim">Invested how long ago?</p>${yearPick()}<div class="examples">${(examples || []).map(x => `<article><h3>${esc(x.name)}</h3><p>${esc(x.about)}</p><div class="mix" aria-hidden="true">${x.parts.map(([n, w], i) => `<i class="m${i}" style="flex:${w}"></i>`).join('')}</div><ul>${x.parts.map(([n, w], i) => `<li><i class="m${i}"></i>${esc(n)}<b>${w}%</b></li>`).join('')}</ul><button class="btn ${x.id === current && years === exampleYears() ? '' : 'go'}" data-example="${x.id}" ${x.id === current && years === exampleYears() ? 'disabled' : ''}>${x.id === current && years === exampleYears() ? 'On screen now' : 'Try it'}</button></article>`).join('')}</div><p class="note">Each one is €10,000 invested <span class="exago">${yearsAgo()}</span> ago at real prices, in European funds listed in euro. For dates before a fund existed, a similar older one takes its place. Your own portfolio is not touched. Dividends that a fund paid out are counted in the total with dividends. These are examples, not advice.</p>`;
// The prompt follows the column names that importer.py knows: tests/test_guide.py keeps them together.
const AI_PROMPT = `Turn my bank or broker documents into CSV files that the Desk Terminal app can import.

Rules:
1. One CSV file for each broker, with exactly this header:
date,time,type,isin,symbol,name,quantity,amount eur,order id
2. One row for each executed purchase or sale, starting from my very first one. Never merge or summarise rows.
3. date is YYYY-MM-DD. time is HH:MM, or empty.
4. type is buy or sell. A savings plan execution is a buy.
5. isin: the 12 characters printed in my document. symbol: only if my document prints a ticker, otherwise empty.
6. quantity: positive, with every decimal, a point for decimals and no thousands separator.
7. amount eur: the total in euro that left or reached my account for that row, fees and taxes included, positive, written like 1234.56. If a certificate was knocked out and paid nothing, write 0.01.
8. order id: the order or execution number in my document, or empty.
9. Put a text that contains a comma between double quotes.
10. Leave out dividends, interest, cash deposits and withdrawals, cancelled or pending orders, and futures.
11. Never invent or guess a value. If something is missing or unclear, leave that row out.
12. Outside the CSV, list what you left out and why, shares that arrived without a purchase (transfer, split, gift), and the quantity of each instrument still held, so that I can compare.`;
function showImportHelp() {
  view.innerHTML = `<div class="top"><div><h1>Import help</h1><p>How to bring your portfolio in without surprises</p></div><button class="btn" data-fn="PORT">Open the portfolio</button></div>
    <div class="guide"><h2>By hand</h2><ol>
      <li>From each bank or broker, download the <b>list of all operations since your first purchase</b>, as CSV or Excel (.xlsx). PDF files cannot be read.</li>
      <li>On the Portfolio page choose the file, and write the broker's name. Use the same name every time.</li>
      <li>Look at the rows marked "check this one" or "not found", then press <b>Check the result</b>.</li>
      <li>Compare the quantities with your broker's statement, then press <b>Add to my portfolio</b>.</li></ol>
    <p>A list of positions works too, but it has no purchase dates: the dividends then need a "held since" date on the Dividends page.</p>
    <p>Not read from files: dividends (the app works them out), deposits and futures. Add your cash, and the result of closed futures, under "Cash, money market and other holdings".</p>
    <p>Importing the same operations again does not count them twice when broker, date and quantity match: doubtful ones are shown before anything is added. To undo, use "Bring back the copy" at the bottom of the Portfolio page.</p>
    <h2>After the import</h2><p>Under the totals, a single line says if some dividends are missing. Open it to see which ones: a missing purchase date is yours to fill in, no answer from Yahoo passes by itself, and no dividend history is usual for turbos and certificates.</p>
    <h2>With your AI</h2><p>If your broker has no usable file, copy this prompt into your AI assistant together with your statements. It returns a CSV to import here. That service will see what you give it, so hide your name and account numbers first. Always check the result.</p>
    <div class="bar"><button class="btn go" data-copyprompt="1">Copy the prompt</button><span id="copymsg" role="status" class="dim"></span></div>
    <pre id="aiprompt">${esc(AI_PROMPT)}</pre></div>`;
}
async function copyPrompt() {
  const say = t => { if ($('#copymsg')) $('#copymsg').textContent = t; };
  if (window.DeskAndroid?.copy) { window.DeskAndroid.copy(AI_PROMPT); return say('Copied'); }  // the Android app
  try { await navigator.clipboard.writeText(AI_PROMPT); say('Copied'); }
  catch {
    const range = document.createRange(); range.selectNodeContents($('#aiprompt'));
    getSelection().removeAllRanges(); getSelection().addRange(range);
    say(document.execCommand('copy') ? 'Copied' : 'Selected: copy it from the menu');
  }
}
async function readFile(file) {
  const m = $('#folmsg'), say = (t, bad) => { if (m) { m.textContent = t; m.className = 'note' + (bad ? ' down' : ''); } };
  if (!file) return;
  if (file.size > 8e6) return say('The file is larger than 8 MB. Export a shorter period.', true);
  say('Reading the file and looking for each company');
  try {
    const data = await new Promise((ok, no) => { const r = new FileReader(); r.onload = () => ok(r.result.split(',')[1] || ''); r.onerror = () => no(new Error('This file cannot be opened.')); r.readAsDataURL(file); });
    imported = await api('import/read', { data }); imported.file = file.name; await render(); view.scrollTop = 0;
  } catch (x) { say(x.message, true); }
}
function showImport() {
  const d = imported, none = !d.assets.length, need = d.kind === null;
  const cols = f => `<option value="">Not in the file</option>${d.headers.map((h, i) => `<option value="${i}" ${d.columns[f] === i ? 'selected' : ''}>${esc(h)}</option>`).join('')}`;
  const own = d.platform ?? d.platforms.find(p => d.file.toLowerCase().includes(p.toLowerCase())) ?? '';
  view.innerHTML = `<h1>Check before adding</h1><p>${esc(d.file)}: ${none ? 'nothing to add was found yet' : `${fmt(d.count, 0)} ${d.kind === 'holdings' ? 'positions' : 'purchases and sales'}${d.from ? `, from ${day(d.from)} to ${day(d.to)}` : ''}`}. Nothing has been saved.</p>
    ${none ? '' : `<form class="edit" id="imp"><label>Bank or broker<input name="platform" list="implat" required size="18" maxlength="40" value="${esc(own)}" placeholder="Its name"><datalist id="implat">${d.platforms.map(p => `<option value="${esc(p)}">`).join('')}</datalist></label><label>If it is already in the portfolio<select name="mode"><option value="add">${d.kind === 'holdings' ? 'Update the positions in the file' : 'Add only what is new'}</option><option value="replace">Replace everything of this broker</option></select></label></form>
    <div class="scroll"><table class="imp"><thead><tr><th>Add</th><th>In the file</th><th>Symbol for live prices</th><th class="n">${d.kind === 'holdings' ? 'Quantity' : 'Held at the end'}</th>${d.kind === 'holdings' ? '' : '<th class="n">Purchases</th><th class="n">Sales</th>'}</tr></thead><tbody>${d.assets.map((a, i) => `<tr><td><input type="checkbox" data-imp="${i}" checked aria-label="Add ${esc(a.name)}"></td><td>${esc(a.name)}${a.isin && a.isin !== a.name ? ` <span class="dim">${esc(a.isin)}</span>` : ''}${a.guessed ? ' <span class="chip">cost missing, today\'s value used</span>' : ''}</td><td><input class="field" data-impsym="${i}" value="${esc(a.symbol || '')}" size="12" placeholder="none" aria-label="Symbol of ${esc(a.name)}"> <span class="dim">${a.symbol ? esc(a.found || '') : 'not found: the last price in the file is used'}</span>${a.symbol && !a.sure ? ' <span class="chip">check this one</span>' : ''}</td><td class="n ${a.quantity < 0 ? 'down' : ''}">${qty(a.quantity)}</td>${d.kind === 'holdings' ? '' : `<td class="n">${a.buys}</td><td class="n">${a.sells}</td>`}</tr>`).join('')}</tbody></table></div>
    ${d.assets.some(a => a.quantity < 0) ? '<p class="note down">Some shares were sold without their purchase in the file, so those sales are left out. Export a longer period if you can.</p>' : ''}`}
    ${d.skipped.length ? `<p class="note">Left out: ${d.skipped.map(([t, n]) => `${esc(t.toLowerCase())} (${n})`).join('; ')}.</p>` : ''}
    <div class="bar">${none ? '' : '<button class="btn go" data-impcheck="1">Check the result</button>'}<button class="btn" data-impcancel="1">Cancel</button></div><p class="note" id="folmsg" role="status"></p><div id="impresult"></div>
    <details ${none || need ? 'open' : ''}><summary>Something looks wrong? Say what each column is</summary><form class="edit" id="impcols">${Object.entries(d.labels).map(([f, n]) => `<label>${n}<select name="${f}">${cols(f)}</select></label>`).join('')}<label>Dates like 03/04<select name="month_first"><option value="">Day first</option><option value="1" ${d.month_first ? 'selected' : ''}>Month first</option></select></label><button class="btn go">Read again</button></form>
    <div class="scroll"><table class="sample"><thead><tr>${d.headers.map(h => `<th>${esc(h)}</th>`).join('')}</tr></thead><tbody>${d.sample.map(r => `<tr>${d.headers.map((_, i) => `<td class="nw">${esc(r[i] || '')}</td>`).join('')}</tr>`).join('')}</tbody></table></div></details>`;
  $('#impcols').onsubmit = async e => {
    e.preventDefault(); const f = Object.fromEntries(new FormData(e.target)), month_first = !!f.month_first; delete f.month_first;
    const columns = Object.fromEntries(Object.entries(f).filter(([, v]) => v !== '').map(([k, v]) => [k, +v])), platform = $('#imp')?.platform.value;
    $('#folmsg').textContent = 'Reading the file again';
    try { imported = { ...await api('import/read', { id: d.id, columns, month_first }), file: d.file, platform }; await render(); } catch (x) { $('#folmsg').textContent = x.message; $('#folmsg').className = 'note down'; }
  };
  if ($('#imp')) $('#imp').onsubmit = e => { e.preventDefault(); checkImport($('[data-impcheck]')); };
  // A result on screen is only good for the choices it was made with.
  const forget = e => { if (e.target.closest('#imp, .imp')) { imported.seen = null; imported.decisions = {}; $('#impresult').innerHTML = ''; } };
  view.oninput = view.onchange = forget;
}
function importChoices() {
  const f = $('#imp'), symbols = {};
  imported.assets.forEach((a, i) => { if ($(`[data-imp="${i}"]`).checked) symbols[a.key] = $(`[data-impsym="${i}"]`).value.trim().toUpperCase(); });
  return { id: imported.id, platform: f.platform.value, mode: f.mode.value, symbols, decisions: imported.decisions || {} };
}
async function checkImport(b) {
  const f = $('#imp'), m = $('#folmsg'), file = imported; if (!f.reportValidity()) return;
  if (b) b.disabled = true;
  m.className = 'note'; m.textContent = 'Working out the result';
  const sent = importChoices(), asked = file.asked = (file.asked || 0) + 1;
  try {
    const r = await api('import/preview', sent);
    if (file !== imported || asked !== file.asked || !m.isConnected) return;
    file.seen = { stamp: r.stamp, sent: JSON.stringify(sent) }; m.textContent = '';
    showResult(r);
  } catch (x) { if (asked === file.asked) { m.textContent = x.message; m.className = 'note down'; } }
  finally { if (b) b.disabled = false; }
}
function showResult(r) {
  const maybe = r.matches.filter(x => x.state === 'maybe'), sure = r.matches.filter(x => x.state === 'same');
  const money = x => `${own(fmt(x.amount))} ${esc(x.currency)}${x.time ? ` at ${esc(x.time)}` : ''}`;
  const list = rows => rows.map(x => `<div class="match"><p><b>${x.side === 'buy' ? 'Purchase' : 'Sale'} of ${qty(x.quantity)} ${esc(x.name)}</b>, ${day(x.date)}</p><p>In the file: ${money(x)}. Already saved: ${money(x.saved)}.</p><p class="dim">${esc(x.reason)}</p><select class="field" data-impdecide="${x.i}" aria-label="Choice for ${esc(x.name)}"><option value="keep" ${x.choice === 'keep' ? 'selected' : ''}>Keep both</option><option value="skip" ${x.choice === 'skip' ? 'selected' : ''}>Skip</option></select></div>`).join('');
  const left = Object.entries(r.notes).filter(([k]) => k !== 'operations' && k !== 'positions').map(([k, n]) => `${n} ${esc(k)}`).join(', ');
  $('#impresult').innerHTML = `${maybe.length ? `<h2>Check these: they may already be saved</h2><p class="note">Keep both adds the operation of the file. Skip leaves it out.</p>${list(maybe)}` : ''}
    ${sure.length ? `<details ${sure.some(x => x.choice === 'keep') ? 'open' : ''}><summary>Already saved (${sure.length})</summary>${list(sure)}</details>` : ''}
    <h2>Result for ${esc($('#imp').platform.value.trim())}</h2><p class="note">Compare these with a statement from your broker before adding.${left ? ` Not added: ${left}.` : ''}</p>
    <div class="scroll"><table><thead><tr><th>Instrument</th><th class="n">Quantity now</th><th class="n">Quantity after</th><th class="n">Cost now</th><th class="n">Cost after</th></tr></thead><tbody>${r.result.map(x => `<tr><td>${esc(nameOf(x.symbol, x.name))} <span class="dim">${esc(code(x.symbol))}</span></td><td class="n">${qty(x.qty_before)}</td><td class="n">${qty(x.qty)}</td><td class="n">${eur(x.cost_before)}</td><td class="n">${eur(x.cost)}</td></tr>`).join('')}</tbody></table></div>
    <div class="bar"><button class="btn go" data-impapply="1">Add to my portfolio</button></div>`;
  $('#impresult').querySelectorAll('[data-impdecide]').forEach(el => el.onchange = () => { (imported.decisions ||= {})[el.dataset.impdecide] = el.value; checkImport(); });
}
async function applyImport(b) {
  const f = $('#imp'), m = $('#folmsg'); if (!f.reportValidity()) return;
  const sent = importChoices();
  if (imported.seen?.sent !== JSON.stringify(sent)) return checkImport();
  if (f.mode.value === 'replace' && !confirm(`Remove everything under ${f.platform.value.trim()} and put this file in its place? A copy is kept.`)) return;
  b.disabled = true; m.className = 'note'; m.textContent = 'Adding';
  try {
    const { notes } = await api('import/apply', { ...sent, stamp: imported.seen.stamp });
    imported = null; await changedFolio();
    const t = Object.entries(notes).map(([k, n]) => `${n} ${k}`).join(', ');
    if ($('#folmsg')) { $('#folmsg').textContent = `Done: ${t}. A copy of the portfolio as it was before is at the bottom of this page.`; $('#folmsg').className = 'note up'; $('#folmsg').scrollIntoView({ block: 'center' }); }
  } catch (x) { m.textContent = x.message; m.className = 'note down'; b.disabled = false; }
}
document.addEventListener('change', e => { if (e.target.id === 'file') readFile(e.target.files[0]); });
document.addEventListener('dragover', e => { if (state.fn === 'PORT' && e.dataTransfer?.types.includes('Files')) { e.preventDefault(); $('#drop')?.classList.add('over'); } });
document.addEventListener('dragleave', () => $('#drop')?.classList.remove('over'));
document.addEventListener('drop', e => { if (!e.dataTransfer?.files.length) return; e.preventDefault(); $('#drop')?.classList.remove('over'); if ($('#drop')) readFile(e.dataTransfer.files[0]); });

let realisedShown = 0;
const HOLDINGS = { cash: 'Cash', money: 'Money market', deposit: 'Deposit account', bond: 'Bond', pension: 'Pension fund', other: 'Other, still held (derivatives that can\'t be priced automatically)', closed: 'Closed gain or loss (turbos, futures, derivatives)' };
const currencyOptions = () => ['EUR', 'USD', 'GBP', 'CHF', 'JPY', 'CAD', 'AUD', 'HKD', 'SEK', 'NOK', 'DKK', 'PLN'].map(c => `<option>${c}</option>`).join('');
async function showPortfolio(alive, quiet) {
  if (imported) return quiet ? undefined : showImport();
  if (quiet && $('details.more[open]')?.contains(document.activeElement)) return;
  if (quiet && view.contains(document.activeElement) && document.activeElement.closest('form')) return;
  const get = reader();
  const [{ rows, example }, tr] = await Promise.all([get('portfolio'), get('trades'), examples || api('examples').then(x => { examples = x; }).catch(() => 0)]);
  if (!alive()) return;
  folio = rows; follow(rows.filter(r => r.turbo).map(r => r.turbo.symbol), rows.filter(r => !r.manual).map(r => r.symbol)); held = new Set(rows.filter(r => !r.kind).map(r => r.symbol));
  const cash = rows.filter(r => r.money);
  const total = folioSum;
  const all = total(rows), names = [...new Set(rows.filter(r => r.kind !== 'closed').map(r => r.platform))], closed = rows.filter(r => r.kind === 'closed');
  const slim = small.matches && !store.get('wide', false);
  const line = (t, label, k) => `<tr class="sum"><td colspan="${slim ? 1 : 4}">${label}${t.missing ? ` <span class="dim">(${t.missing} without price, not counted)</span>` : ''}</td><td class="n ${tone(t.day)}" data-f="sday${esc(k)}">${eurS(t.day)}</td><td class="n" data-f="svalue${esc(k)}">${eur(t.value)}</td><td class="n">${eur(t.cost)}</td><td class="n ${tone(t.gain)}" data-f="sgain${esc(k)}">${eurS(t.gain)}</td><td class="n ${tone(t.gain)}" data-f="sgp${esc(k)}">${pct(t.pct)}</td><td class="n" data-f="sdiv${esc(k)}">–</td><td></td></tr>`;
  const exampleHead = `${importBox()}<h2>Or look around with a famous portfolio</h2>`;
  if (example) store.set('exyears', example.years);  // the period on screen, also when it was picked on another device
  view.innerHTML = `<div class="top"><div><h1>${example ? esc(example.name) : 'Portfolio'}</h1><p>${example ? `${esc(example.about)} €10,000 invested on ${day(example.date)}.` : rows.length ? 'All platforms, in euro' : 'Empty for now. Bring in a file, add a purchase by hand, or look at an example.'}</p></div>
    <div class="price"><span data-f="hvalue">${eur(all.value)}</span><small data-f="hday" class="${tone(all.day)}">${eurS(all.day)} last session (${pct(all.dayPct)})</small></div>
    <div class="price"><span data-f="hgain" class="${tone(all.gain)}">${eurS(all.gain)}</span><small data-f="hgp" class="${tone(all.gain)}">${pct(all.pct)} since purchase</small></div>${cash.length ? `<div class="price"><span>${eur(folioSum(cash).value)}</span><small>cash and money market, included</small></div>` : ''}${rows.length ? `<div class="price"><span data-f="dtotal">–</span><small>total with dividends and sales${closed.length ? ', closed results included' : ''}</small></div>` : ''}${rows.length ? `<button class="btn go" data-fn="PIE">See what is inside</button>${example ? '' : '<button class="btn" data-fn="SINC">What changed</button>'}` : ''}<button class="btn" data-export="1">${example ? 'Export my portfolio' : 'Export portfolio'}</button><button class="btn" data-pickexport="1">Import export file</button>${inApp && window.DeskAndroid.portfolioSync ? '<button class="btn" data-github-sync="1">GitHub sync</button>' : ''}<input id="exportfile" type="file" accept=".json,application/json" hidden></div>
    <p class="note" id="exportmsg" role="status"></p>
    ${example ? yearPick() : ''}
    ${rows.length ? '<p class="note" id="dsum">Reading the dividends</p><div id="dnotes"></div>' : ''}
    ${!rows.length ? '' : small.matches ? `<div class="bar"><button class="btn" data-wide="1">${slim ? 'Show all columns and Edit' : 'Show fewer columns'}</button></div>` : ''}<div class="scroll" ${rows.length ? '' : 'hidden'}><table class="folio ${slim ? 'slim' : ''}"><thead><tr><th>Position</th><th class="n">Quantity</th><th class="n">Price</th><th class="n">Day %</th><th class="n">Day €</th><th class="n">Value</th><th class="n">Paid</th><th class="n">Gain</th><th class="n">Gain %</th><th class="n">Dividends</th><th></th></tr></thead><tbody>${names.map(p => { const l = rows.filter(r => r.platform === p && r.kind !== 'closed').sort((a, b) => (b.value ?? 0) - (a.value ?? 0)); return `<tr class="head"><td colspan="11">${esc(p)}</td></tr>` + l.map(r => { const g = r.value == null ? null : r.value - r.cost, k = rows.indexOf(r); return `<tr><td>${r.kind ? `${esc(r.name)} <span class="chip">${esc(r.label)}, ${day(r.manual_date)}</span>` : r.manual ? esc(nameOf(r.symbol, r.name)) : `<button class="linkish" data-go="${esc(r.symbol)} GP">${esc(nameOf(r.symbol, r.name))}</button>`} ${r.manual && !r.kind ? `<span class="chip">${r.turbo ? (r.price > 0 ? 'estimated from' : 'may be knocked out, check') : 'price typed'} ${day(r.manual_date)}</span>` : ''}</td><td class="n">${qty(r.quantity)}</td><td class="n">${r.kind ? '' : r.manual ? `<span data-f="price${k}">${px(r.price)}</span>` : pxs(r.symbol, r.price)} ${esc(r.currency)}</td><td class="n">${r.manual ? '–' : pcts(r.symbol, r.pct)}</td><td class="n ${tone(r.day)}" data-f="day${k}">${eurS(r.day)}</td><td class="n" data-f="value${k}">${eur(r.value)}</td><td class="n">${eur(r.cost)}</td><td class="n ${tone(g)}" data-f="gain${k}">${eurS(g)}</td><td class="n ${tone(g)}" data-f="gp${k}">${pct(g == null || !r.cost ? null : g / r.cost * 100)}</td><td class="n" data-f="div${k}">–</td><td class="acts">${example ? '' : r.kind ? `<button class="linkish" data-hold="${k}">Edit</button>` : `${r.manual ? '' : `<button class="linkish" data-buy="${k}">Buy/sell</button> `}<button class="linkish" data-edit="${k}">Edit</button>`}</td></tr>`; }).join('') + line(total(l), esc(p) + ' total', p); }).join('')}${line(all, 'Total of all platforms', '*')}</tbody></table></div>
    ${closed.length ? `<h2>Closed gains and losses</h2><p class="note" style="margin-top:0">Already in your accounts, so not added to the value. Counted in the total gain: <b class="${tone(all.closed)}">${eurS(all.closed)}</b></p><div class="scroll"><table><thead><tr><th>Name</th><th>Platform</th><th>Recorded</th><th class="n">Result €</th><th></th></tr></thead><tbody>${closed.map(r => `<tr><td>${esc(r.name)}</td><td>${esc(r.platform)}</td><td class="nw">${day(r.manual_date)}</td><td class="n ${tone(r.result)}">${eurS(r.result)}</td><td><button class="linkish" data-hold="${rows.indexOf(r)}">Edit</button></td></tr>`).join('')}</tbody></table></div>` : ''}
    ${rows.length ? '' : exampleHead + exampleCards()}<div ${example ? 'hidden' : ''}><h2>Add a purchase or a sale</h2><form class="edit" id="trade"><label>Operation<select name="side"><option value="buy">Purchase</option><option value="sell">Sale</option></select></label><label>Company, fund or symbol<input name="symbol" list="found" required size="22" autocomplete="off" placeholder="Apple, VWCE.DE, Bitcoin"><datalist id="found"></datalist></label><label>Platform<input name="platform" list="platforms" required size="14"></label><label>Quantity<input name="quantity" inputmode="decimal" required size="9"></label><label>Price (empty: that day's market price)<input name="amount" inputmode="decimal" size="12"></label><label>That price is<select name="per"><option value="share">per share</option><option value="total">the total</option></select></label><label>Currency<select name="currency">${currencyOptions()}</select></label><label>Date<input name="date" type="date" value="${new Date().toLocaleDateString('en-CA')}" max="${new Date().toLocaleDateString('en-CA')}"></label><button class="btn go">Add</button></form>
    <p class="note" id="posmsg" role="status">A purchase is added to what you already hold. Other currencies are turned into euro at that day's rate. From then on the gain follows live prices.</p>
    ${tr.rows.length ? `<h2>Your entries</h2>${tr.rows.some(t => t.side === 'sell') ? `<p>Gain already cashed in: <b class="${tone(tr.realised)}">${eurS(tr.realised)}</b></p>` : ''}<div class="scroll"><table><thead><tr><th>Date</th><th>Operation</th><th>Name</th><th>Platform</th><th class="n">Quantity</th><th class="n">Amount</th><th class="n">In euro</th><th class="n">Gain</th><th></th></tr></thead><tbody>${tr.rows.map(t => `<tr><td class="nw">${day(t.date)}</td><td>${t.side === 'buy' ? 'Purchase' : 'Sale'}</td><td>${esc(t.name)}</td><td>${esc(t.platform)}</td><td class="n">${qty(t.quantity)}</td><td class="n">${own(fmt(t.amount))} ${esc(t.currency)}</td><td class="n">${eur(t.euro)}</td><td class="n ${t.side === 'sell' ? tone(t.euro - t.cost) : ''}">${t.side === 'sell' ? eurS(t.euro - t.cost) : '–'}</td><td><button class="linkish" data-trundo="${t.id}">Delete</button></td></tr>`).join('')}</tbody></table></div>` : ''}
    <h2 id="holdh">Cash, money market and other holdings</h2>
    <form class="edit" id="holding"><input type="hidden" name="id"><label>Type<select name="kind">${Object.entries(HOLDINGS).map(([k, n]) => `<option value="${k}">${n}</option>`).join('')}</select></label><label>Platform or bank<input name="platform" list="platforms" required size="14"></label><label>Name (optional)<input name="name" size="20"></label><label>Value now, or result<input name="amount" required size="10"></label><label>Currency<select name="currency">${currencyOptions()}</select></label><label>Paid in € (optional, not for cash or deposits)<input name="cost" inputmode="decimal" size="10"></label><button class="btn go">Save holding</button><button class="btn" type="button" id="holdnew" hidden>Cancel</button><button class="btn" type="button" id="holddel" hidden>Delete</button></form>
    <p class="note" id="holdmsg" role="status">For what has no market price: change the value here when it moves. A listed money market fund (for example XEON) or any fund or bond found by name or ISIN follows live prices: add it above as a purchase. Other and Closed accept a minus sign. A turbo you still hold goes in Other (what it is worth now, what you paid). A turbo already closed goes in Closed: your cash already reflects it, so it only changes the total gain.</p>
    <h2 id="edith">Correct a position, or add a certificate</h2>
    <form class="edit" id="pos"><label>Platform<input name="platform" list="platforms" required size="14"><datalist id="platforms">${names.map(p => `<option value="${esc(p)}">`).join('')}</datalist></label><label>Symbol<input name="symbol" required size="13"></label><label>Name (optional)<input name="name" size="20"></label><label>Quantity<input name="quantity" inputmode="decimal" required size="10"></label><label>Total paid €<input name="cost" inputmode="decimal" required size="10"></label><label>Turbo: its price now €<input name="manual" inputmode="decimal" size="10"></label><label>Turbo follows<input name="under" list="unders" size="11" placeholder="NQ=F"><datalist id="unders"><option value="NQ=F">Nasdaq 100</option><option value="ES=F">S&P 500</option><option value="NVDA">NVIDIA</option><option value="GC=F">Gold</option><option value="CL=F">Oil</option></datalist></label><label>Direction<select name="side"><option value="-1">Short</option><option value="1">Long</option></select></label><label>Ratio<input name="ratio" inputmode="decimal" size="6" placeholder="0.01"></label><button class="btn go">Save position</button><button class="btn" type="button" id="del" hidden>Delete</button></form>
    <p class="note">This list does not update from your brokers: change it here when you buy or sell. A turbo has no free price feed: type its price once, say what it follows, its direction and its ratio (often 0.01 for an index, 0.1 for a share), and the terminal estimates it live. The estimate drifts by a few cents a day and does not suit factor certificates (such as 5x), so check your broker before selling.</p>
    ${rows.length && !example ? `<h2>Bring in a file</h2>${importBox()}<details class="more"><summary>Look at famous example portfolios</summary>${exampleCards()}</details>` : ''}
    <h2>Start from zero</h2><p class="note" style="margin-top:0">Empties the portfolio so that anyone can enter their own. A copy is kept and can come back.</p><div class="bar" style="margin-top:10px"><button class="btn" data-preset2="reset">Empty the portfolio</button>${tr.backup ? `<button class="btn" data-restore="1">Bring back the copy of ${at(tr.backup, { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })}</button>` : ''}</div>
    <div id="resetbox" hidden><p>This removes all ${fmt(rows.length, 0)} positions and ${fmt(tr.rows.length, 0)} entries from this terminal. Your brokers are not touched.</p><label class="tick"><input type="checkbox" id="resetwatch"> Empty the watchlist too</label><p style="padding-top:8px"><button class="btn go" data-resetgo="1">Yes, empty it</button></p></div></div>${example ? `<h2>Other examples</h2>${exampleCards(example.id, example.years)}<h2>${example.own ? 'Add to your own portfolio' : 'Ready to use yours?'}</h2>${importBox()}` : ''}`;
  exampleOn = example?.id || null;
  realisedShown = example ? 0 : tr.realised;
  if (divs?.example !== !!example) divs = null;
  paintDividends(rows, realisedShown);
  api('dividends').then(d => { if (alive()) { divs = { ...d, example: !!example }; paintDividends(rows, realisedShown); } }).catch(() => { if (alive() && $('#dsum')) $('#dsum').textContent = 'The dividends could not be read. They will be tried again shortly.'; });
  const buy = $('#trade'); let look, foundList = [];
  buy.symbol.oninput = () => { delete buy.dataset.name; clearTimeout(look); const q = buy.symbol.value.trim(); if (q.length > 1) look = setTimeout(async () => { foundList = await api('search?q=' + encodeURIComponent(q)).catch(() => []); $('#found').innerHTML = foundList.map(x => `<option value="${esc(x.symbol)}">${esc(x.name)} (${esc(x.type)}, ${esc(x.exchange)})</option>`).join(''); }, 250); };
  buy.onsubmit = async e => {
    e.preventDefault(); const f = Object.fromEntries(new FormData(buy)), say = (t, bad) => { const m = $('#posmsg'); m.textContent = t; m.className = 'note' + (bad ? ' down' : ' up'); };
    f.quantity = num(f.quantity); f.amount = num(f.amount); let name = buy.dataset.name || '';
    try {
      const s = f.symbol.trim().toUpperCase(), mine = rows.find(r => r.symbol === s && r.platform === f.platform.trim());
      if (!mine) {
        const l = await api('search?q=' + encodeURIComponent(f.symbol.trim())), hit = l.find(x => x.symbol === s) || l[0];
        if (!hit) throw new Error(`Nothing found for "${f.symbol}". Try the full name or the symbol used by Yahoo Finance. If it has no market price, add it under Cash, money market and other holdings.`);
        if (hit.symbol !== s && !confirm(`Do you mean ${hit.name} (${hit.symbol}, ${hit.exchange})?`)) return;
        f.symbol = hit.symbol; name = hit.name;
      }
      const d = await api('trade', { ...f, name });
      document.activeElement.blur(); await render(true); loadNews();
      say(`${f.side === 'buy' ? 'Added' : 'Sold'}: ${qty(f.quantity)} ${name || f.symbol} at ${px(d.unit)} ${d.currency}, ${eur(d.euro)} in all.${d.gain != null ? ` Gain ${eurS(d.gain)}.` : ''}`);
    } catch (x) { say(prefs.hideAmounts && x.message.startsWith('You have ') ? 'You cannot sell more than you hold.' : x.message, true); }
  };
  const keep = $('#holding'), note = $('#holdmsg');
  const hold = async (body, done) => { try { await api('holding', body); document.activeElement.blur(); await render(true); $('#holdmsg').textContent = done; } catch (e) { note.textContent = e.message; note.className = 'note down'; } };
  keep.onsubmit = e => {
    e.preventDefault();
    const b = Object.fromEntries(new FormData(keep)); b.amount = num(b.amount); b.cost = num(b.cost);
    hold(b, 'Holding saved.');
  };
  $('#holdnew').onclick = () => { keep.reset(); keep.elements.id.value = ''; $('#holddel').hidden = $('#holdnew').hidden = true; };
  $('#holddel').onclick = () => { if (confirm(`Delete this holding from ${keep.platform.value}?`)) hold({ id: keep.elements.id.value, remove: true }, 'Holding deleted.'); };
  const form = $('#pos'), msg = $('#posmsg');
  const send = async (body, done) => { try { await api('position', body); await render(true); $('#posmsg').textContent = done; loadNews(); } catch (e) { msg.textContent = e.message; msg.className = 'note down'; } };
  form.onsubmit = e => {
    e.preventDefault();
    const b = Object.fromEntries(new FormData(form)); b.quantity = num(b.quantity); b.cost = num(b.cost); b.manual = num(b.manual); b.side = +b.side; b.ratio = num(b.ratio);
    document.activeElement.blur(); send(b, 'Position saved.');
  };
  $('#del').onclick = () => { if (confirm(`Delete ${form.symbol.value} from ${form.platform.value}?`)) { document.activeElement.blur(); send({ platform: form.platform.value, symbol: form.symbol.value, remove: true }, 'Position deleted.'); } };
}
if (inApp) window.portfolioSynced = () => {
  // Avoid discarding a draft in a form when a foreground check finishes.
  held = new Set();
  xrPlat = '';
  if (document.activeElement?.matches('input, textarea, select, [contenteditable]')) return;
  if (state.fn === 'PORT' || state.fn === 'HOME') changedFolio();
};

async function exportPortfolio(button) {
  const say = text => { if ($('#exportmsg')) $('#exportmsg').textContent = text; };
  button.disabled = true;
  try {
    const data = await api('export'), name = `desk-terminal-export-${data.exported_at.slice(0, 10)}.json`;
    const text = JSON.stringify(data, null, 1);
    if (window.DeskAndroid) {  // the Android app asks where to save it
      window.DeskAndroid.save(name, text);
      say(`Choose where to save ${name}. It holds your real amounts: keep it private.`);
      button.disabled = false;
      return;
    }
    const url = URL.createObjectURL(new Blob([text], { type: 'application/json' }));
    const a = Object.assign(document.createElement('a'), { href: url, download: name });
    document.body.append(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 60000);
    say(`Saving ${name}. It holds your real amounts, even when they are hidden on screen: keep it private.`);
  } catch (e) { say(e.message); }
  button.disabled = false;
}
async function importExport(input) {
  const file = input.files[0], say = text => { if ($('#exportmsg')) $('#exportmsg').textContent = text; };
  input.value = '';
  if (!file) return;
  if (file.size > 8e6) return say('The file is larger than 8 MB.');
  if (!confirm('Replace the portfolio, watchlist, alerts and matched symbols, and apply the file preferences? A complete safety copy is kept.')) return;
  try {
    let content;
    try { content = JSON.parse(await file.text()); } catch { throw new Error('This is not a Desk Terminal export file.'); }
    await api('export/restore', content);
    location.reload();  // preferences and lists are read again from the start
  } catch (e) { say(e.message); }
}
document.addEventListener('change', e => { if (e.target.id === 'exportfile') importExport(e.target); });

// ---------- since the last visit
const AWAY = [['15', '15 minutes'], ['30', '30 minutes'], ['120', '2 hours'], ['480', '8 hours'], ['1440', '1 day']];
let lastInput = Date.now(), lastVisit = 0;
for (const e of ['pointerdown', 'keydown', 'wheel', 'touchstart']) addEventListener(e, () => { lastInput = Date.now(); }, { passive: true });
function markVisit(force) {  // only while someone is here: a window left open is not a visit
  if (document.hidden || (!force && (Date.now() - lastInput > 3e5 || Date.now() - lastVisit < 12e4))) return Promise.resolve();
  lastVisit = Date.now();
  return api('visit', {}).catch(() => {});
}
async function showSince(alive, quiet) {
  if (!quiet) await markVisit(true);
  const d = await api('since');
  if (!alive()) return;
  const when_ = t => at(t, { weekday: 'short', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });
  const head = sub => `<div class="top"><div><h1>Since last visit</h1><p>${sub}</p></div>`;
  if (!d.then) {
    view.innerHTML = `${head(d.positions ? 'First visit' : 'Your portfolio is empty')}</div><p class="empty">${d.positions ? `Nothing to compare yet. The terminal now remembers your portfolio while you use it. Come back after at least ${esc(AWAY.find(a => a[0] === prefs.awayAfter)?.[1] || '30 minutes')} to see what changed.` : 'Add your positions first. This page then shows what changed while you were away.'}</p><button class="btn go" data-fn="PORT">Open the portfolio</button>`;
    return;
  }
  const chips = r => r.notes.map(n => ` <span class="chip">${esc(n)}</span>`).join('') + (Math.abs(r.pct ?? 0) >= 40 ? ' <span class="chip">very large, check for a split</span>' : '');
  const table = (title, rows, none) => `<h2>${title}</h2>${rows.length ? `<div class="scroll"><table class="since moves"><thead><tr><th>Position</th><th class="n">Move</th><th class="n">Move €</th><th class="n">of which FX</th></tr></thead><tbody>${rows.map(r => `<tr><td>${esc(nameOf(r.symbol, r.name))} <span class="dim">${esc(code(r.symbol))}</span>${chips(r)}</td><td class="n ${tone(r.eur)}">${pct(r.pct)}</td><td class="n ${tone(r.eur)}">${eurS(r.eur)}</td><td class="n ${tone(r.fx)}">${eurS(r.fx)}</td></tr>`).join('')}</tbody></table></div>` : `<p class="empty">${none}</p>`}`;
  const activity = d.trades.length || d.deleted.length || d.unexplained.length;
  const names = l => l.map(m => `${esc(m.name)} (${esc(m.platform)})`).join(', ');
  const example = $('#demo').hidden ? '' : '<p class="note">This page is about your own portfolio, not the example on screen.</p>';
  view.innerHTML = `${head(`From ${when_(d.then)} to ${when_(d.now)}, ${city(prefs.tz)} time`)}
      <div class="price"><span class="${tone(d.move)}">${eurS(d.move)}</span><small class="${tone(d.move)}">${pct(d.pct)} market move</small></div></div>${example}
    <p>Prices ${eurS(d.price)}, exchange rates ${eurS(d.fx)}. Value ${eur(d.start)} then, ${eur(d.end)} now${Math.abs(d.flow) > 0.005 ? `, of which ${eurS(d.flow)} from purchases, sales and other changes` : ''}.</p>
    <p class="note">${d.counted} of ${d.held} positions held at both times are compared.${d.missing.length ? ` <span class="down">No quote, left out: ${names(d.missing)}.</span>` : ''} Some prices are delayed. ${d.dividends == null ? 'Dividends could not be read.' : d.dividends > 0 ? `Not in the figures above: ${eur(d.dividends)} of dividends went ex in this time.` : 'No dividend of yours went ex in this time.'}</p>
    ${table('Added the most', d.up, 'Nothing went up.')}${table('Took away the most', d.down, 'Nothing went down.')}
    <h2>Your activity</h2>${!activity ? '<p class="empty">No purchases, sales or changes.</p>' : `<p class="note" style="margin-top:0">Money moved in or out is not a gain or a loss.</p>${d.trades.length ? `<div class="scroll"><table class="since"><thead><tr><th>Date</th><th>Operation</th><th class="n">Quantity</th><th class="n">In euro</th></tr></thead><tbody>${d.trades.slice(0, 50).map(t => `<tr><td class="nw">${day(t.date)}</td><td>${t.side === 'buy' ? 'Purchase' : 'Sale'}: ${esc(t.name)}</td><td class="n">${qty(t.quantity)}</td><td class="n">${eur(t.euro)}</td></tr>`).join('')}</tbody></table></div>${d.trades.length > 50 ? `<p class="note">And ${d.trades.length - 50} older entries.</p>` : ''}` : ''}${d.deleted.length ? `<p class="note">${d.deleted.length} ${d.deleted.length === 1 ? 'entry was' : 'entries were'} deleted.</p>` : ''}${d.unexplained.map(u => `<p class="note">${esc(u.name)} (${esc(u.platform)}): quantity ${u.quantity > 0 ? 'up' : 'down'} by ${qty(Math.abs(u.quantity))} without a purchase or sale entry.</p>`).join('')}`}`;
}
async function showSql() {
  view.innerHTML = `<h1>Database</h1><p class="note" style="margin:6px 0 12px">For the curious: ask questions in SQL about the data saved on this ${inApp ? 'phone' : 'computer'}. Tables: positions, watchlist, prices (every chart you open), insider_trades (every INS page you open).</p>
    <form id="sql"><textarea name="q" aria-label="SQL question" spellcheck="false">select symbol, count(*) as days, min(date) as first_day, max(high) as highest from prices group by symbol order by days desc</textarea><button class="btn go">Run</button></form><div id="out" class="scroll" style="margin-top:14px"></div>`;
  $('#sql').onsubmit = async e => {
    e.preventDefault();
    try {
      const d = await api('sql', { query: e.target.q.value });
      $('#out').innerHTML = d.rows.length ? `<table><thead><tr>${d.cols.map(c => `<th>${esc(c)}</th>`).join('')}</tr></thead><tbody>${d.rows.map(r => `<tr>${r.map(v => `<td>${esc(v)}</td>`).join('')}</tr>`).join('')}</tbody></table>` : '<p class="empty">No rows. Open a few charts first, then run this again.</p>';
    } catch (x) { $('#out').innerHTML = `<p class="empty">${esc(x.message)}</p>`; }
  };
}
async function showHelp() {
  const what = { ...(inApp && { HOME: 'Your portfolio, US trading hours, movers, index ETFs and headlines' }), PORT: 'All your positions, cash and money market funds, with totals. Bring in a file from your bank, add purchases by hand, or try a famous example', DIV: 'Dividends received, announced and expected from your positions', SINC: 'What moved your portfolio while you were away, with currency effects and your own purchases and sales apart', SET: 'Order, hide, first page, time zone, clocks and version', HOUR: 'When the New York Stock Exchange is open or closed, day by day', PIE: 'Your whole portfolio in pie charts, with every company inside your funds', MON: 'Up to 12 charts moving at once', NEWS: 'News by topic, with search and a switch for every source', SRCH: 'Search companies, news and SEC documents for any words', HEAT: 'The US market at a glance', RULE: `How far each share is from ${ruleDrop()}% below its all-time high. You can change the percentage`, GP: 'Price chart, with candles from 1 minute to 1 month. Marks for trades, earnings, filings and news can be switched on in Customize', DES: 'What the company does and its key numbers', FA: 'Income, balance sheet and cash flow', CF: 'Official documents filed with the SEC', INS: 'Managers buying or selling their own shares', CN: 'Latest headlines about one company', MOV: 'Biggest rises and falls in the latest US session', SCR: 'Find shares by size, price, fall, growth and more', COMP: 'Several companies on one chart, side by side', HOLD: 'What Berkshire and others own, and what they bought or sold', ECO: 'Coming results and economic data', VOL: 'How nervous the markets are, and how far your shares are expected to move', IV: 'How far options expect one share or index to move, by date', ALRT: 'A sound and a notification when a price is reached', SQL: 'Query the saved data', IMPH: 'How to prepare a file from your bank, by hand or with your AI' };
  if (small.matches) {
    view.innerHTML = `<h1>How to use it</h1>
      <p class="helpIntro">${inApp ? 'Tap the search icon' : 'Use the search bar'} to find a company or enter a command like <b>NVDA GP</b>. Tap a symbol to open its chart.</p>
      <div id="helpTopics" class="directory"></div>`;
    phoneDirectory($('#helpTopics'), Object.keys(what), k => {
      const command = (FN[k].sym ? 'NVDA ' : '') + k;
      return `<button class="helpLink" data-go="${command}"><span>${esc(FN[k].name)}<small>${esc(what[k])}</small></span><b>${command}</b></button>`;
    });
    return;
  }
  view.innerHTML = `<h1>How to use it</h1><p class="text" style="margin:8px 0 14px">Press / to jump to the command line. Type a company name and choose it, or type a symbol and a function together, such as <b>IONQ INS</b>. For a search, start with the function: <b>SRCH solid state battery</b> or <b>COMP NVDA INTC</b>. Click any symbol to open its chart.</p>
    <table><thead><tr><th>Function</th><th>What it shows</th><th>Try it</th></tr></thead><tbody>${Object.entries(what).map(([k, t]) => `<tr><td><b>${k}</b></td><td>${t}</td><td><button class="linkish" data-go="${FN[k].sym ? 'NVDA ' : ''}${k}">${FN[k].sym ? 'NVDA ' : ''}${k}</button></td></tr>`).join('')}</tbody></table>`;
}
function askContact(why) {
  view.innerHTML = `<h1>One thing before reading the SEC archive</h1><p class="text" style="margin:8px 0 14px">${esc(why)} Yours is saved on this ${inApp ? 'phone' : 'computer'} and sent only to SEC.gov. You do this once.</p><form class="edit" id="contact"><label>Your email<input name="email" type="email" required size="32" autocomplete="email"></label><button class="btn go">Save and continue</button></form><p class="note" id="cmsg" role="status"></p>`;
  $('#contact').onsubmit = async e => { e.preventDefault(); try { await api('contact', { email: e.target.email.value }); render(); } catch (x) { $('#cmsg').textContent = x.message; } };
}

// ---------- side panels
const periods = [['1D','Day'], ['1W','Week'], ['1M','Month']];
const periodName = () => periods.find(([k]) => k === prefs.boardPeriod)?.[1] || 'Day';
let trends = {}, trendRequest = 0, trendsPeriod = '', trendsPending = false;
async function getTrends() {
  const request = ++trendRequest, period = prefs.boardPeriod;
  trendsPending = !!board && period !== '1D' && small.matches && pane !== 'board';
  if (!board || period === '1D' || trendsPending) return;
  const symbols = [...new Set(shownPanels().flatMap(p => p.rows.map(r => r.symbol)).filter(s => !prefs.rowsOff.includes(s)))];
  const result = {};
  for (let i=0; i<symbols.length; i+=80) {
    const data = await api(`trends?period=${period}&symbols=${encodeURIComponent(symbols.slice(i,i+80).join())}`).catch(() => ({}));
    if (request !== trendRequest || period !== prefs.boardPeriod) return;
    Object.assign(result,data);
  }
  trends = result; trendsPeriod = period; paintBoard();
}
const qrow = (r, group) => {
  const fund = FAST.includes(group);
  const day = prefs.boardPeriod === '1D', tick = live.get(r.symbol);
  const recent = isNewer(tick, r) ? tick : r;
  const trend = trendsPeriod === prefs.boardPeriod && trends[r.symbol];
  const points = day ? r.spark : trend?.values?.slice();
  if (!day && points?.length && recent.price != null) points[points.length-1] = recent.price;
  const change = day ? recent.pct : points?.[0] && recent.price != null ? (recent.price / points[0] - 1) * 100 : null;
  const percent = day ? pcts(r.symbol, r.pct) : change == null ? '<span class="missing" title="No historical reference">—</span>' :
    `<span class="${tone(change)}" data-trailing="${esc(r.symbol)}" data-base="${points[0]}">${pct(change)}</span>`;
  const ref = day ? 'Previous close · intraday chart' : trend ? 'Close on ' + trend.start + ' · daily chart' : 'History unavailable';
  const bySymbol = prefs.qname === 'symbol', label = nameOf(r.symbol, r.label);
  const name = bySymbol ? `<b>${esc(code(r.symbol))}</b>` : esc(label);
  // The line underneath: the name or the symbol, the age of the price, or nothing. A delayed future always says so.
  const under = prefs.qsub === 'other' ? (bySymbol ? `<em>${esc(label)}</em>` : `<b>${esc(code(r.symbol))}</b>`) : '';
  const age = prefs.qsub === 'age' ? ageTag(recent) : r.symbol.endsWith('=F') ? '<i>DLY</i>' : '';
  return `<button class="q" data-go="${esc(r.symbol)} GP" ${r.symbol === state.symbol && FN[state.fn].sym ? 'aria-current="true"' : ''} title="${esc(label)} · ${esc(r.symbol)} · ${esc(r.currency || '')} · ${esc(ref)} · ${fund ? 'USD per fund share' : r.symbol.endsWith('=F') ? 'Delayed futures contract' : 'Check last trade age'}"><span class="instrument">${name}${under || age ? `<small class="ageLine">${under}${age}</small>` : ''}</span>${spark(points, change >= 0, prefs.miniGroups[group] || prefs.mini)}${pxs(r.symbol, recent.price)}${prefs.qpct ? percent : ''}</button>`;
};
function panels() {
  const all = [{ title: 'Watchlist', rows: board.watchlist }, ...board.markets, { title: MINE, rows: board.portfolio || [] }];
  return arrange(all.map(p => p.title), prefs.panels).map(t => all.find(p => p.title === t)).map(p => ({ title: p.title, rows: arrange(p.rows.map(r => r.symbol), prefs.rows[p.title] || []).map(s => p.rows.find(r => r.symbol === s)) }));
}
const panelOff = t => t === MINE ? !prefs.panelsOn.includes(MINE) : prefs.panelsOff.includes(t);
const shownPanels = () => panels().filter(p => !panelOff(p.title));
function feedButtons() {
  return `<div class="feedPick"><span>Also show</span>${['Futures','US indices'].map(t => `<button data-optional="${t}" aria-pressed="${!panelOff(t)}">${t === 'Futures' ? 'Futures · DLY' : t}</button>`).join('')}</div>`;
}
function paintBoard() {
  // Keep the data and live subscription, but no off-screen price rows to update on each tick.
  if (small.matches && pane !== 'board') {
    const box = $('#board');
    if (box.firstChild) box.replaceChildren();
    return;
  }
  if (trendsPending) getTrends();
  const period = prefs.boardPeriod;
  const header = `<div class="boardHead">${feedButtons()}<div class="boardTools"><button class="linkish" data-set-tab="prices">Charts</button><div>${periods.map(([k,label]) => `<button data-period="${k}" title="${label}" aria-pressed="${period === k}">${k}</button>`).join('')}</div></div>
    <div class="quoteHead"><span>${prefs.qname === 'symbol' ? 'Symbol' : 'Name'}</span>${prefs.qspark ? `<span>${period} chart</span>` : ''}${prefs.qprice ? '<span>Last price</span>' : ''}${prefs.qpct ? `<span>${periodName()} %</span>` : ''}</div></div>`;
  const behind = keptPrices.size && visibleSymbols().some(s => keptPrices.has(s)), saved = behind ? `<p class="note saved" role="status">${keptBusy ? `Prices saved ${clockTime(keptAt)}. Updating…` : `Some prices are from ${clockTime(keptAt)} or earlier: not updated.`}</p>` : '';
  $('#board').innerHTML = header + saved + shownPanels().map(p => `<h2 data-panel="${esc(p.title)}">${esc(p.title)}${FAST.includes(p.title) ? '<small>USD / share</small>' : p.title === 'Futures' ? '<small>Delayed</small>' : ''}</h2>${p.rows.filter(r => !prefs.rowsOff.includes(r.symbol)).map(r => qrow(r, p.title)).join('') || `<p class="empty">${p.title === 'Watchlist' ? 'Open a chart and press Add to watchlist.' : 'Nothing to show here.'}</p>`}`).join('') + '<p class="empty"><button class="linkish" data-set-tab="prices">Change this column</button></p>';
  if ($('#board .q')) unveil('board', $('#board'), '.q, h2, .quoteHead', ':scope > *');
}
const SPEEDS = { slow: 7, normal: 4, fast: 2 };
const tapeGroups = () => arrange([MINE, 'Watchlist', ...board.markets.map(g => g.title)], prefs.tapeSets);
function tapeRows(all = false) {
  const rows = prefs.tapeMode === 'own'
    ? [...(board.own || []), ...tapeGroups().filter(t => prefs.tapeSets.includes(t) && !prefs.tapeOff.includes(t)).flatMap(t => panels().find(p => p.title === t).rows)]
    : shownPanels().flatMap(p => p.rows).filter(r => !prefs.rowsOff.includes(r.symbol));
  const seen = new Set();
  return rows.filter(r => {
    if (seen.has(r.symbol)) return false;
    seen.add(r.symbol);
    return all || r.price != null || live.get(r.symbol)?.price != null;
  });
}
function visibleSymbols() {
  const rows = shownPanels().flatMap(p => p.rows).filter(r => !prefs.rowsOff.includes(r.symbol));
  return [...new Set([...rows, ...(prefs.tape ? tapeRows(true) : [])].map(r => r.symbol))];
}
// Recheck the loop when a tucked desktop ticker opens or the phone rotates.
new ResizeObserver(([entry]) => {
  if (board && entry.contentRect.width) paintTape();
}).observe($('#tape'));
function paintTape() {
  const run = $('#tape');
  if (!prefs.tape) {
    if (run.firstChild) run.replaceChildren();
    delete run.dataset.key;
    return;
  }
  // The menu hides the tape. Wait until it has a real width before sizing its loop.
  if (small.matches && pane === 'menu') return;
  if (!inApp && prefs.tucked && !run.clientWidth) return;
  const l = tapeRows(), key = JSON.stringify(l.map(r => [r.symbol,r.label,code(r.symbol)])) + prefs.tapeSpeed + prefs.tapePrice + prefs.tapePct + innerWidth;
  if (run.dataset.key === key) return;
  const strip = h => `<div ${h ? 'aria-hidden="true"' : ''}>${l.map(r => `<button data-go="${esc(r.symbol)} GP" ${h ? 'tabindex="-1"' : ''}><b>${esc(code(r.symbol))}</b>${ageTag(r)}${prefs.tapePrice ? pxs(r.symbol, r.price) : ''}${prefs.tapePct ? pcts(r.symbol, r.pct) : ''}</button>`).join('')}</div>`;
  run.dataset.key = key;
  if (!l.length) { run.innerHTML = '<div><button data-set-tab="ticker">The ticker is empty. Choose what it shows.</button></div>'; return; }
  run.innerHTML = '<div class="run">' + strip(0) + '</div>';
  // Repeat a short list until it fills the screen, so that the movement has no gaps.
  const unit = run.firstChild.scrollWidth;
  if (!unit) { delete run.dataset.key; return; }
  const copies = Math.max(1, Math.ceil(innerWidth / unit));
  run.innerHTML = `<div class="run" style="animation-duration:${Math.max(8, l.length * copies * SPEEDS[prefs.tapeSpeed])}s">${strip(0)}${strip(1).repeat(copies * 2 - 1)}</div>`;
  unveil('tape', run, 'button', ':scope > *');
}
let boardRequest = 0, quoteRequest = 0;
const allBoardRows = () => [...board.markets.flatMap(g => g.rows),...board.watchlist,...board.portfolio,...board.own];
let keptPrices = new Set(), keptAt = 0, keptBusy = false;  // prices of the last time, not yet renewed
async function fillBoard() {
  const id = ++quoteRequest, list = visibleSymbols();
  const batches = [];
  for (let i=0; i<list.length;) {
    const chunk = list.slice(i, i + (i ? 32 : 12)); i += chunk.length;
    batches.push(api('board-quotes?symbols=' + encodeURIComponent(chunk.join())).then(book => {
      if (id !== quoteRequest) return;
      for (const r of allBoardRows()) {
        const q = book[r.symbol];
        if (!q) continue;
        keptPrices.delete(r.symbol);
        Object.assign(r, q);
        if (isNewer(q,live.get(r.symbol))) {
          live.set(r.symbol,q);
          const cells = '#tape [data-px="' + CSS.escape(r.symbol) + '"]';
          for (const cell of document.querySelectorAll(cells)) cell.textContent = px(q.price);
          for (const cell of document.querySelectorAll(cells.replace('data-px','data-pct'))) {
            cell.className = tone(q.pct);
            cell.textContent = pct(q.pct);
          }
        }
      }
      paintBoard();
      refreshAge();
      paintTape();
    }));
  }
  const results = await Promise.allSettled(batches);
  if (id === quoteRequest) {
    const shown = keptBusy;
    keptBusy = false;
    if (inApp) store.set('kept.quotes', { at: keptPrices.size ? keptAt : Date.now(), data: allBoardRows().filter(r => r.price != null) });
    if (shown) paintBoard();
  }
  if (id === quoteRequest) $('#status').textContent = results.some(x => x.status === 'rejected') ?
    'Some requests failed. Check trade ages.' : 'Last trade age · s seconds / m minutes / h hours / d days · DLY delayed';
}
async function loadBoard() {
  const id = ++boardRequest;
  try {
    const layout = await api('board?layout=true');
    if (id !== boardRequest) return;
    const kept = !board && inApp ? store.get('kept.quotes', null) : null;
    if (kept) { keptPrices = new Set(kept.data.map(r => r.symbol)); keptAt = kept.at; keptBusy = true; }
    const old = new Map((board ? allBoardRows() : kept?.data || []).map(r => [r.symbol, r]));
    board = layout;
    // The phone already has the symbols for search and news tags in its layout.
    if (small.matches && !held.size) held = new Set(layout.portfolio.map(r => r.symbol));
    for (const r of allBoardRows()) {
      if (old.has(r.symbol)) Object.assign(r,old.get(r.symbol),{label:r.label});
    }
    const top = $('#board').scrollTop; paintBoard(); $('#board').scrollTop = top;
    paintDemo(layout.example); connect(); paintTape(); getTrends(); await fillBoard();
  } catch (e) { $('#status').textContent = e.message; if (!board) $('#board').innerHTML = `<p class="empty">${esc(e.message)}</p>`; }
}
let newsRequest = 0;
async function loadNews() {
  const request = ++newsRequest;
  if (small.matches) return;
  try {
    if (!held.size) held = new Set((await api('portfolio')).rows.map(r => r.symbol));
    if (!wide() || !prefs.news) return;  // the column is not on the screen: nothing to ask for
    const pickd = topics.includes(prefs.newsTopic) ? prefs.newsTopic : prefs.newsTopic === 'My shares' ? 'My shares' : 'All';
    const d = await api(pickd === 'All' ? 'news' : pickd === 'My shares' ? 'news/mine' : 'topic/' + pickd), top = $('#news').scrollTop, urls = d.items.map(n => n.url);
    if (request !== newsRequest) return;
    fresh = new Set(known ? urls.filter(u => !known.has(u)) : []); known = new Set([...(known || []), ...urls]);
    $('#news').innerHTML = `<h2>News${pickd === 'All' ? '' : ': ' + esc(pickd)}<span>${tickerSwitch('linkish')} <button class="linkish" data-set-tab="news">Change</button></span></h2>${withTicker(d.items).map(n => story(n, true)).join('') || (d.items.length ? NO_TICKER : '<p class="empty">No headlines right now.</p>')}`; $('#news').scrollTop = top;
    if (d.items.length) unveil('headlines', $('#news'), 'h2, .story');
  } catch (e) { if (request === newsRequest && !$('#news .story')) $('#news').innerHTML = `<h2>News</h2><p class="empty">${esc(e.message)}</p>`; }
}
// ---------- New York Stock Exchange
let nyse = null;
async function loadNyse() { try { nyse = await api('nyse'); store.set('nyse', nyse); } catch { nyse ??= store.get('nyse', null); } clocks(); }
const span_ = s => { const m = Math.max(1, Math.ceil(s / 60)), d = Math.floor(m / 1440), h = Math.floor(m % 1440 / 60); return [d && `${d} d`, h && `${h} h`, !d && m % 60 && `${m % 60} min`].filter(Boolean).join(' ') || '1 min'; };
function nyseNow() {
  if (!nyse) return null;
  const now = Date.now() / 1000, s = nyse.sessions.find(x => x.post > now);
  if (!s) return null;
  const today = new Date().toLocaleDateString('en-CA', { timeZone: NEWYORK }), info = nyse.days[today];
  if (now >= s.open && now < s.close) return { open: 1, text: `NYSE open, closes in ${span_(s.close - now)}${s.short ? ' (early close)' : ''}`, s };
  const next = now < s.open ? s : nyse.sessions.find(x => x.open > now);
  const why = now >= s.pre && now < s.open ? 'NYSE pre-market' : now >= s.close ? 'NYSE after hours' : info?.closed ? `NYSE closed for ${info.name}` : 'NYSE closed';
  return { open: 0, text: `${why}, opens in ${span_(next.open - now)}`, s: next };
}
function clocks() {
  const t = tz => new Date().toLocaleTimeString('en-GB', { timeZone: tz, hour: '2-digit', minute: '2-digit' }), n = nyseNow();
  $('#clocks').innerHTML = `<button data-fn="HOUR" class="${n?.open ? 'open' : ''}">${n ? esc(n.text) : 'NYSE hours'}</button>` + [...new Set([prefs.tz, NEWYORK, ...prefs.clocks])].slice(0, 5).map(z => `<span>${esc(city(z))} <b>${t(z)}</b></span>`).join('');
  const box = $('#nysenow'); if (box && n) { box.textContent = n.text; box.className = n.open ? 'up' : ''; }
}
let nyYear = 0;
async function showHours(alive) {
  nyse = await api('nyse');
  if (!alive()) return;
  const years = Object.keys(nyse.sources).map(Number), today = new Date().toLocaleDateString('en-CA', { timeZone: NEWYORK });
  if (!years.includes(nyYear)) nyYear = +today.slice(0, 4);
  const mine = prefs.tz !== NEWYORK ? prefs.tz : HERE_TZ, both = mine !== NEWYORK, hm = (x, z) => new Date(x * 1000).toLocaleTimeString('en-GB', { timeZone: z, hour: '2-digit', minute: '2-digit' });
  const s = nyse.sessions.find(x => x.post > Date.now() / 1000), list = nyse.sessions.filter(x => x.post > Date.now() / 1000).slice(0, 7);
  const long = d => new Date(d + 'T12:00').toLocaleDateString('en-GB', { weekday: 'long', day: 'numeric', month: 'long' });
  const month = m => { const first = new Date(Date.UTC(nyYear, m, 1)), lead = (first.getUTCDay() + 6) % 7, n = new Date(Date.UTC(nyYear, m + 1, 0)).getUTCDate();
    return `<section><h3>${first.toLocaleDateString('en-GB', { month: 'long', timeZone: 'UTC' })}</h3><div class="cal">${['M', 'T', 'W', 'T', 'F', 'S', 'S'].map(x => `<i>${x}</i>`).join('')}${'<span></span>'.repeat(lead)}${Array.from({ length: n }, (_, k) => { const d = `${nyYear}-${String(m + 1).padStart(2, '0')}-${String(k + 1).padStart(2, '0')}`, x = nyse.days[d], we = (lead + k) % 7 > 4; return `<span class="${x ? (x.closed ? 'shut' : 'early') : we ? 'we' : ''}${d === today ? ' today' : ''}" ${x ? `title="${esc(x.name)}"` : ''}>${k + 1}</span>`; }).join('')}</div></section>`; };
  const days = Object.entries(nyse.days).filter(([d]) => d.startsWith(nyYear));
  view.innerHTML = `<div class="top"><div><h1>New York Stock Exchange</h1><p id="nysenow"></p></div></div>
    <h2>Next trading days</h2><div class="scroll"><table><thead><tr><th>Day</th><th>New York</th>${both ? `<th>${esc(city(mine))}</th>` : ''}<th>Pre-market from</th><th>After hours until</th></tr></thead><tbody>${list.map(x => `<tr><td>${small.matches ? new Date(x.date + 'T12:00').toLocaleDateString('en-GB', { weekday: 'short', day: 'numeric', month: 'short' }) : long(x.date)}${x.short ? ' <span class="chip">early close</span>' : ''}</td><td><b>${hm(x.open, NEWYORK)}–${hm(x.close, NEWYORK)}</b></td>${both ? `<td>${hm(x.open, mine)}–${hm(x.close, mine)}</td>` : ''}<td>${hm(x.pre, NEWYORK)}</td><td>${hm(x.post, NEWYORK)}</td></tr>`).join('')}</tbody></table></div>
    <p class="note">Pre-market and after hours are in New York time and are the hours of NYSE Arca. Your broker may offer fewer.</p>
    <h2>Calendar</h2><div class="bar">${years.map(y => `<button class="btn" data-nyyear="${y}" aria-pressed="${y === nyYear}">${y}</button>`).join('')}<span class="key"><i class="shut"></i>closed</span><span class="key"><i class="early"></i>closes at 13:00 New York</span></div><div class="year">${Array.from({ length: 12 }, (_, m) => month(m)).join('')}</div>
    <h2>Closed days and early closes in ${nyYear}</h2><table><tbody>${days.map(([d, x]) => `<tr class="${d < today ? 'dim' : ''}"><td>${long(d)}</td><td>${x.closed ? `Closed, ${esc(x.name)}` : 'Closes at 13:00 New York'}</td></tr>`).join('')}</tbody></table>
    <p class="note">${nyse.sources[nyYear] === 'nyse.com' ? 'Read today from the official calendar on' : 'Calculated from the exchange\'s rules, because the official page did not answer. Check it on'} <a class="linkish" href="${link(nyse.page)}" target="_blank" rel="noopener noreferrer">nyse.com</a>. It is checked again every day.</p>`;
  clocks();
}

// ---------- customize
const ZONES = [NEWYORK, 'Europe/Rome', 'Europe/London', 'Europe/Berlin', 'Europe/Zurich', 'America/Chicago', 'America/Los_Angeles', 'America/Sao_Paulo', 'Asia/Dubai', 'Asia/Kolkata', 'Asia/Hong_Kong', 'Asia/Shanghai', 'Asia/Tokyo', 'Australia/Sydney', 'UTC'];
const allZones = () => [...new Set([prefs.tz, ...ZONES, ...(Intl.supportedValuesOf?.('timeZone') || [])])];
const flip = (list, k) => { const i = list.indexOf(k); if (i < 0) list.push(k); else list.splice(i, 1); };
const lists = {
  menu: { all: () => arrange(PAGES, prefs.menu), order: v => { prefs.menu = v; }, off: k => prefs.menuOff.includes(k), flip: k => flip(prefs.menuOff, k), label: k => `<b>${k}</b> ${FN[k].name}` },
  panels: { all: () => panels().map(p => p.title), order: v => { prefs.panels = v; }, off: panelOff, flip: k => flip(k === MINE ? prefs.panelsOn : prefs.panelsOff, k), label: k => esc(k) },
  // A group is in the ticker when it is in tapeSets and not in tapeOff: the order survives switching it off.
  tape: { all: tapeGroups, order: v => { prefs.tapeOff = v.filter(k => lists.tape.off(k)); prefs.tapeSets = v; }, off: k => !prefs.tapeSets.includes(k) || prefs.tapeOff.includes(k), flip: k => { const on = lists.tape.off(k); lists.tape.order(tapeGroups()); prefs.tapeOff = prefs.tapeOff.filter(x => x !== k); if (!on) prefs.tapeOff.push(k); }, label: k => esc(k) },
  own: { all: () => prefs.tapeOwn.map(x => x[0]), order: v => { prefs.tapeOwn = v.map(k => prefs.tapeOwn.find(x => x[0] === k)); if (board.own) board.own = v.map(k => board.own.find(r => r.symbol === k)).filter(Boolean); }, off: () => false, flip: k => { prefs.tapeOwn = prefs.tapeOwn.filter(x => x[0] !== k); board.own = (board.own || []).filter(r => r.symbol !== k); }, label: k => `<b>${esc(k)}</b> ${esc(prefs.tapeOwn.find(x => x[0] === k)[1])}`, words: ['Remove', 'Remove'] },
};
const rowList = t => ({ all: () => panels().find(p => p.title === t).rows.map(r => r.symbol), order: v => { prefs.rows[t] = v; }, off: k => prefs.rowsOff.includes(k), flip: k => flip(prefs.rowsOff, k), label: k => { const r = panels().find(p => p.title === t).rows.find(x => x.symbol === k); return `<b>${esc(k)}</b> ${esc(r.label)}`; } });
const listOf = id => lists[id] || rowList(id.slice(4));
function sorter(id) {
  const l = listOf(id), all = l.all();
  return `<ol class="sorter" data-list="${esc(id)}">${all.map((k, i) => { const off = l.off(k), words = l.words || ['Shown', 'Hidden']; return `<li draggable="true" data-drag="${esc(id)}" data-key="${esc(k)}" class="${off ? 'off' : ''}"><span>${l.label(k)}</span><button class="btn" data-mv="-1" aria-label="Move ${esc(k)} up" ${i ? '' : 'disabled'}>↑</button><button class="btn" data-mv="1" aria-label="Move ${esc(k)} down" ${i < all.length - 1 ? '' : 'disabled'}>↓</button><button class="btn" data-hide="1" ${l.words ? '' : `aria-pressed="${!off}"`}>${words[+off]}</button></li>`; }).join('')}</ol>`;
}
function moveItem(id, key, to) { const l = listOf(id), all = l.all().filter(k => k !== key); all.splice(Math.max(0, Math.min(all.length, to)), 0, key); l.order(all); layoutChanged(id); }
function layoutChanged(id) {
  savePrefs(); paintMenu(); if (board) { paintBoard(); paintTape(); connect(); } clocks(); paintTabs();
  document.querySelectorAll('nav button, #gear').forEach(b => b.dataset.fn === state.fn && b.setAttribute('aria-current', 'page'));
  const box = id && view.querySelector(`[data-list="${CSS.escape(id)}"]`); if (box) box.outerHTML = sorter(id);
  if (board && (id === 'panels' || id?.startsWith('row:') || id === 'tape' || !id)) {
    getTrends();
    if (visibleSymbols().some(s => !live.has(s))) fillBoard();
  }
  if (id === 'panels' && $('#rowlists')) $('#rowlists').innerHTML = rowLists();
}
const rowLists = () => panels().map(p => `<details><summary>${esc(p.title)}: order and hide its symbols</summary>${p.rows.length ? sorter('row:' + p.title) : '<p class="empty">Empty for now.</p>'}</details>`).join('');
function androidVersion(v) {
  const build = window.DeskAndroid.stableBuild?.();
  const version = `<h2>Version</h2><p>Desk Terminal ${esc(v.version || '')}`;
  if (!build) return version + '</p><p class="note">This build uses manual Android updates.</p>';
  return `${version} · Android build ${esc(build)}</p>
    <p class="note">Desk checks GitHub daily while open and downloads updates on unmetered networks. You choose when to install.</p>
    <div class="bar"><button class="btn go" data-check-android>Check for updates</button>
    <button class="btn" data-backup-android>Save update backup</button></div>
    <p class="note">Before each update Desk saves a private portfolio copy. Save a copy outside the app before uninstalling. To restore it, use Import on Portfolio.</p>`;
}
document.addEventListener('click', e => {
  if (!inApp) return;
  if (e.target.closest?.('[data-check-android]')) window.DeskAndroid.checkUpdates(true);
  if (e.target.closest?.('[data-backup-android]')) window.DeskAndroid.exportUpdateBackup();
});
async function showCustomize(alive) {
  if (!board) board = await api('board?layout=true');
  const v = await api('version').catch(() => ({}));
  if (!alive()) return;
  const opts = (l, pick) => l.map(([k, t]) => `<option value="${esc(k)}" ${k === pick ? 'selected' : ''}>${esc(t)}</option>`).join('');
  const fnOpts = pick => opts(Object.entries(FN).filter(([k]) => k !== 'PICK').map(([k, f]) => [k, f.name]), pick), zoneOpts = pick => opts(allZones().map(z => [z, z.replace(/_/g, ' ')]), pick);
  const tick = (k, t) => `<label class="tick"><input type="checkbox" data-pref="${k}" ${prefs[k] ? 'checked' : ''}> ${t}</label>`;
  const width = k => `<div class="widthHint">Drag the gold divider beside the column. Release to apply. <button class="linkish" data-reset-width="${k}">Reset width</button></div>`;
  const hint = t => `<p class="note" style="margin:0 0 8px">${t}</p>`;
  const miniSelect = (title, key, values, current) => `<label>${esc(title)}<select ${key}>${opts(values, current)}</select></label>`;
  // Yours first, the ones known only by an ISIN at the top.
  const mine = setTab === 'names' ? (await api('portfolio')).rows.filter(r => !r.kind) : [];
  if (!alive()) return;
  const followedNow = inApp && setTab === 'news' ? await api('followed') : [];
  if (!alive()) return;
  const named = [...new Map([...mine.map(r => [r.symbol, r.name]), ...[...board.watchlist, ...board.own].map(r => [r.symbol, r.label])])].sort((a, b) => ISIN_LIKE.test(b[0]) - ISIN_LIKE.test(a[0]) || a[0].localeCompare(b[0]));
  const tagWords = setTab === 'news' ? await api('newstags').catch(() => []) : [];
  if (!alive()) return;
  const wordList = () => `<h2>Which headlines get a ticker</h2>${hint('A headline gets the ticker when it, or the first lines of the article, name the symbol, the company, a brand or a person who leads it. Add your own words for any symbol, separated by commas.')}${tagWords.length ? `<div class="scroll"><table class="names"><thead><tr><th>Symbol</th><th>Recognised now</th><th>Your words</th></tr></thead><tbody>${tagWords.map(t => `<tr><td class="dim">${esc(t.symbol)}</td><td class="dim">${esc(t.words.join(', ') || t.name)}</td><td><input class="field" data-newsword="${esc(t.symbol)}" maxlength="200" value="${esc(prefs.newsWords[t.symbol] || '')}" aria-label="Your words for ${esc(t.symbol)}"></td></tr>`).join('')}</tbody></table></div>` : '<p class="empty">Add a position or a symbol to your watchlist first.</p>'}`;
  const tabs = {
    general: ['General', () => `<h2>${inApp ? 'Start screen' : 'Desktop welcome'}</h2><form class="edit" id="welcomeForm"><label>Opening phrase<input data-pref="greeting" maxlength="48" placeholder="Welcome" value="${esc(prefs.greeting)}"></label><label>Display name<input data-pref="trader" maxlength="32" placeholder="Trader" value="${esc(prefs.trader)}"></label><button class="btn" type="submit">Save greeting</button></form>
      <p class="note" id="greetStatus" role="status">Shown next time you open the ${inApp ? '' : 'desktop '}app. Clear both fields to restore Welcome Trader.</p>
      <h2>Dividends</h2><form class="edit"><label>Tax withheld on dividends (%)<input data-pref="dividendTax" inputmode="decimal" size="6" value="${esc(prefs.dividendTax)}"></label></form>
      <p class="note">0 shows them before tax. In Italy the tax is 26%, plus a foreign tax on some shares.</p>
      <h2>Line below the all-time high</h2>${ruleForm()}<p class="note">Change it as you like: it marks on the charts and on RULE the price where a share has fallen this much from its highest.</p>
      <h2>Start and time</h2><form class="edit"><label>First page when it opens<select data-pref="home"><option value="last" ${prefs.home === 'last' ? 'selected' : ''}>The last page I used</option>${fnOpts(prefs.home)}</select></label><label>A new visit starts after<select data-pref="awayAfter">${opts(AWAY.map(([k, t]) => [k, t + ' away']), prefs.awayAfter)}</select></label><label>Time used everywhere<select data-pref="tz">${zoneOpts(prefs.tz)}</select></label>${[0, 1, 2].map(i => `<label>Extra clock ${i + 1}<select data-clock="${i}"><option value="">None</option>${zoneOpts(prefs.clocks[i])}</select></label>`).join('')}</form>
      <h2>Price chart</h2><form class="edit">${chartViewFields()}</form><p class="note">The yellow line is the price at which a share you hold gets back what it cost you.</p>
      <h2>Events on the price chart</h2><div class="bar">${markButtons()}</div><p class="note">Marks on GP for your trades, earnings results, SEC filings and news. All off at first. Filings cover US companies and need a contact email.</p>
      <h2>Parts of the screen</h2><div class="ticks">${tick('board', 'Prices column')}${tick('news', 'News column')}${tick('tape', 'Moving ticker')}${inApp ? '' : tick('tucked', 'Tuck away menu and ticker')}${tick('swap', 'Swap the two columns')}${tick('phonePrices', 'Open Prices first on phones')}${tick('peek', 'Details button next to names')}${tick('insight', 'Market insight on the chart')}${tick('hideAmounts', 'Hide my amounts (the eye at the top)')}</div>
      <h2>Colours</h2><form class="edit"><label>Theme<select data-pref="colours">${opts([['gold', 'Gold and black'], ['blue', 'Blue'], ['amber', 'Amber (the old look)']], prefs.colours)}</select></label><label>Background brightness<select data-pref="bgLight">${opts([['100', 'Full'], ['75', 'High'], ['50', 'Medium'], ['25', 'Low'], ['0', 'Off (plain dark)']], prefs.bgLight)}</select></label></form>
      <h2>Buttons at the bottom of the ${inApp ? 'screen' : 'phone'}</h2><form class="edit">${(inApp ? prefs.appTabs : prefs.tabs).slice(0, inApp ? 4 : 3).map((pick, i) => `<label>Button ${i + 1}<select data-tabpick="${i}">${inApp ? opts([['board', 'Prices'], ...Object.entries(FN).filter(([k]) => k !== 'PICK').map(([k, f]) => [k, f.name])], pick) : fnOpts(pick)}</select></label>`).join('')}</form>${inApp ? hint('More is always the last button.') : ''}
      ${inApp ? androidVersion(v) : `<h2>Version</h2><p>Desk Terminal ${esc(v.version || '')}${v.new ? `. Version ${esc(v.new)} is ready.` : v.online ? ', up to date.' : '. GitHub is private or not reachable: new versions arrive directly in the program folder.'}</p>${v.note ? `<p class="note">${esc(v.note)}</p>` : ''}${v.new ? `<p style="padding-top:8px">${v.can_restart ? '<button class="btn go" data-update="1">Update and reopen</button>' : 'Close and reopen Desk Terminal to install it.'}</p>` : ''}<p class="note">An update never changes your portfolio or what you choose here.</p>`}<p class="note">${TRADINGVIEW}</p>
      <p style="padding-top:14px"><button class="btn" data-defaults="1">Back to the original layout</button></p>`],
    menu: ['Menu', () => `<h2>Pages in the menu</h2>${inApp ? '' : `<div class="ticks">${tick('groupMenu', 'Group related pages under one button')}</div>`}${hint('Drag, or use the arrows: inside a group the pages follow this order. With grouping off you can also drag the buttons in the menu itself. A hidden page still opens by typing its code.')}${sorter('menu')}`],
    prices: ['Prices column', () => `<h2>Quote timing</h2>
      <p class="note">US funds show dollars per share. Their returns can differ from spot prices and futures. UNG tracks US natural gas. DBA covers a basket of crops. For contracts, turn on Futures below.</p>
      <p class="note">With Age of the price under each line: green up to 10 seconds, white under a minute, amber from one minute, — unknown. DLY means delayed. A quiet or closed market can show an old trade even when connected. STREAM is the connection status.</p><h2>Small charts</h2><form class="edit">${miniSelect('Default style', 'data-pref="mini"', miniStyles, prefs.mini)}${miniSelect('Chart and change period', 'data-pref="boardPeriod"',periods.map(([k,label]) => [k,k + ' · ' + label]),prefs.boardPeriod)}</form>
      <p class="note">1D shows the latest session and change from the previous close. 1W and 1M use daily prices and compare with the close on or before the same date a week or month ago. Hover a row for its reference.</p>
      <div class="samples">${miniStyles.map(([key, name]) => `<button type="button" class="btn" data-mini="${key}" aria-pressed="${key === prefs.mini}">${spark([1,4,3,7,6,9,5,4,6,9,8,11],true,key)}${name}</button>`).join('')}</div>
      <form class="edit">${panels().map(p => miniSelect(p.title, `data-group-chart="${esc(p.title)}"`, [['','Use default'], ...miniStyles], prefs.miniGroups[p.title] || '')).join('')}</form>
      <h2>What each line shows</h2><form class="edit"><label>Name<select data-pref="qname">${opts([['name', 'Name'], ['symbol', 'Symbol'], ['both', 'Symbol and name']], prefs.qname)}</select></label><label>Line underneath<select data-pref="qsub">${opts([['other', 'Name or symbol'], ['age', 'Age of the price'], ['none', 'Nothing']], prefs.qsub)}</select></label></form><div class="ticks" style="padding-top:10px">${tick('qspark', 'Small chart')}${tick('qprice', 'Price')}${tick('qpct', 'Period change (%)')}</div>${small.matches ? '' : `<h2>Width</h2>${width('board')}`}
      <h2>Groups</h2>${sorter('panels')}<h2>Symbols inside each group</h2><div id="rowlists">${rowLists()}</div>`],
    vol: ['Volatility', () => `<h2>Indices on the VOL page</h2><div class="ticks">${VOL_INDICES.map(([k, t]) => `<label class="tick"><input type="checkbox" data-gauge="${k}" ${prefs.volOff.includes(k) ? '' : 'checked'}> ${t}</label>`).join('')}</div>
      <h2>History</h2><div class="ticks">${tick('keepVol', 'Save the implied volatility of my shares once a day')}</div><p class="note">Nobody gives the past of single shares for free, so the terminal builds it while it is open. After 60 trading days it can say whether today is high or low. It stays on this computer.</p>`],
    names: ['Names', () => `<h2>Your names</h2>${hint('Write your own short code and name for anything you follow. Leave a box empty to use the usual one. A code with * is what the security follows, not its own ticker.')}${named.length ? `<div class="scroll"><table class="names"><thead><tr><th>Symbol</th><th>Short code</th><th>Name</th></tr></thead><tbody>${named.map(([s, n]) => `<tr><td class="dim">${esc(s)}</td><td><input class="field" data-nick="code" data-sym="${esc(s)}" maxlength="12" size="8" value="${esc(ownName(s).code || '')}" placeholder="${esc(board.codes?.[s] || s)}" aria-label="Short code of ${esc(s)}"></td><td><input class="field" data-nick="name" data-sym="${esc(s)}" maxlength="40" value="${esc(ownName(s).name || '')}" placeholder="${esc(n)}" aria-label="Name of ${esc(s)}"></td></tr>`).join('')}</tbody></table></div>` : '<p class="empty">Nothing to name yet. Add a position or a symbol to your watchlist.</p>'}`],
    news: inApp ? ['News and widget', () => `${newsNotify(followedNow)}<h2>Home screen widget</h2>${hint('The headlines on the Home screen of your phone. Touch and hold the widget to stretch it, up to the whole screen. It updates about every 30 minutes, when you close the app, and with its refresh button.')}<div class="bar"><button type="button" class="btn go" data-addwidget="1">Add the widget</button></div><form class="edit"><label>Headlines<select data-pref="widgetNews">${opts([['All', 'All topics'], ['My shares', 'Only my shares'], ...topics.map(t => [t, t])], prefs.widgetNews)}</select></label><label>Text<select data-pref="widgetText">${opts([['small', 'Small'], ['normal', 'Normal'], ['large', 'Large']], prefs.widgetText)}</select></label></form>
      <h2>Sources: ${sources.length - prefs.newsOff.length} of ${sources.length} on</h2>${sourceList()}
      ${wordList()}`]
      : ['News column', () => `<h2>What it shows</h2><form class="edit"><label>Headlines<select data-pref="newsTopic">${opts([['All', 'All topics'], ['My shares', 'Only my shares'], ...topics.map(t => [t, t])], prefs.newsTopic)}</select></label><label>Text<select data-pref="newsSize">${opts([['small', 'Small'], ['normal', 'Normal'], ['large', 'Large']], prefs.newsSize)}</select></label></form><div class="ticks" style="padding-top:10px">${tick('newsSource', 'Publisher and time')}${tick('newsTags', 'Symbols of the shares named')}${tick('newsTagged', 'Only headlines with a ticker')}</div>${small.matches ? '<p class="note">This column appears on the computer. On the phone use the NEWS page.</p>' : `<h2>Width</h2>${width('news')}${wide() ? '' : '<p class="note">The window is too narrow for this column now. Make it wider to see it.</p>'}`}
      ${wordList()}
      <h2>Sources: ${sources.length - prefs.newsOff.length} of ${sources.length} on</h2>${sourceList()}`],
    ticker: ['Ticker', () => `<div class="ticks" style="padding-top:14px">${tick('tape', 'Show the ticker')}${tick('tapePrice', 'Price')}${tick('tapePct', 'Change of the day')}</div><form class="edit" style="padding-top:12px"><label>What runs in it<select data-pref="tapeMode">${opts([['panels', 'The same as the prices column'], ['own', 'What I choose here']], prefs.tapeMode)}</select></label><label>Speed<select data-pref="tapeSpeed">${opts([['slow', 'Slow'], ['normal', 'Normal'], ['fast', 'Fast']], prefs.tapeSpeed)}</select></label></form>
      ${prefs.tapeMode === 'own' ? `<h2>Groups</h2>${sorter('tape')}<h2>Single shares, indices, funds or coins</h2>${hint('They run before the groups.')}<form class="edit" id="tapeadd"><label>Company, index or symbol<input name="q" required size="26" autocomplete="off" placeholder="Apple, FTSE MIB, BTC-EUR"></label><button class="btn go">Add</button></form><p class="note" id="tapemsg" role="status"></p>${prefs.tapeOwn.length ? sorter('own') : ''}` : ''}`],
  };
  if (inApp) tabs.home = ['Home', homeSettings];
  if (!tabs[setTab]) setTab = 'general';
  view.innerHTML = `<div class="top"><div><h1>Customize</h1><p>${inApp ? 'Saved by itself on this phone' : 'Saved by itself, and the same on the computer and on the phone'}</p></div></div><div class="bar" role="group" aria-label="What to customize">${Object.entries(tabs).map(([k, t]) => `<button class="btn" data-set-tab="${k}" aria-pressed="${k === setTab}">${t[0]}</button>`).join('')}</div><div id="setbody">${tabs[setTab][1]()}</div>`;
  if ($('#welcomeForm')) $('#welcomeForm').onsubmit = async e => {
    e.preventDefault();
    const status = $('#greetStatus');
    for (const key of ['greeting','trader']) {
      const el = $('#welcomeForm [data-pref=' + key + ']');
      prefs[key] = el.value = el.value.trim() || DEFAULTS[key];
    }
    const ok = await savePrefs();
    status.textContent = ok ? 'Saved for next launch: ' + prefs.greeting + ' ' + prefs.trader : 'Saving failed. Please try again.';
  };
  if ($('#tapeadd')) $('#tapeadd').onsubmit = async e => {
    e.preventDefault(); const q = e.target.q.value.trim(), say = t => { if ($('#tapemsg')) $('#tapemsg').textContent = t; };
    try {
      const l = await api('search?q=' + encodeURIComponent(q)), hit = l.find(x => x.symbol === q.toUpperCase()) || l[0];
      if (!hit) return say(`Nothing found for "${q}".`);
      if (prefs.tapeOwn.some(x => x[0] === hit.symbol)) return say(`${hit.name} is already there.`);
      if (prefs.tapeOwn.length >= 40) return say('The ticker holds up to 40 single symbols. Remove one first.');
      prefs.tapeOwn.push([hit.symbol, hit.name || hit.symbol]); await savePrefs(); await loadBoard(); await render(true); say(`Added: ${hit.name} (${hit.symbol}, ${hit.exchange}).`);
    } catch (x) { say(x.message); }
  };
}
let setTab = 'general';
document.querySelectorAll('.split').forEach(bar => {
  const which = bar.dataset.split, sign = () => (which === 'board') !== prefs.swap ? 1 : -1;
  bar.onpointerdown = e => {
    if (state.fn !== 'SET' || e.button !== 0 || !e.isPrimary) return;
    e.preventDefault(); bar.setPointerCapture(e.pointerId);
    const x = e.clientX, w = $('#' + which).offsetWidth, rect = bar.getBoundingClientRect();
    const guide = document.createElement('div');
    guide.className = 'resizeGuide';
    guide.style.top = rect.top + 'px'; guide.style.height = rect.height + 'px';
    document.body.append(guide); document.body.classList.add('resizing');
    let next = w;
    const move = m => {
      next = clampWidth(which, w + (m.clientX - x) * sign());
      guide.style.left = rect.left + rect.width/2 + (next - w) * sign() + 'px';
      guide.dataset.size = next + ' px';
    };
    const stop = m => {
      if (m.type === 'pointerup') move(m);
      bar.onpointermove = bar.onpointerup = bar.onpointercancel = bar.onlostpointercapture = null;
      guide.remove(); document.body.classList.remove('resizing');
      if (m.type === 'pointerup' && state.fn === 'SET' && next !== w) setWidth(which,next);
    };
    bar.onpointermove = move; bar.onpointerup = bar.onpointercancel = bar.onlostpointercapture = stop; move(e);
  };
  bar.ondblclick = () => { if (state.fn === 'SET') setWidth(which, DEFAULTS[which + 'W']); };
  bar.onkeydown = e => {
    if (state.fn === 'SET' && ['ArrowLeft','ArrowRight'].includes(e.key)) {
      e.preventDefault(); setWidth(which, $('#' + which).offsetWidth + (e.key === 'ArrowRight' ? 10 : -10) * sign());
    }
  };
});
let dragged = null;
document.addEventListener('dragstart', e => { const li = e.target.closest?.('[data-drag]'); if (li) { dragged = { id: li.dataset.drag, key: li.dataset.key }; e.dataTransfer.effectAllowed = 'move'; e.dataTransfer.setData('text/plain', li.dataset.key); } });
document.addEventListener('dragover', e => { const li = e.target.closest?.('[data-drag]'); document.querySelectorAll('.over').forEach(x => x.classList.remove('over')); if (dragged && li?.dataset.drag === dragged.id) { e.preventDefault(); li.classList.add('over'); } });
document.addEventListener('drop', e => { const li = e.target.closest?.('[data-drag]'); if (dragged && li?.dataset.drag === dragged.id) { e.preventDefault(); const all = listOf(dragged.id).all(); moveItem(dragged.id, dragged.key, all.indexOf(li.dataset.key)); } });
document.addEventListener('dragend', () => { dragged = null; document.querySelectorAll('.over').forEach(x => x.classList.remove('over')); });
async function checkVersion() { if (inApp) return window.DeskAndroid.checkUpdates?.(false); const v = await api('version').catch(() => null); if (v?.new && !$('#upd')) $('#bells').insertAdjacentHTML('beforeend', `<div id="upd"><b>UPDATE</b><span>Version ${esc(v.new)} is ready${v.can_restart ? '' : '. It installs when you close and reopen Desk Terminal'}.</span>${v.can_restart ? '<button data-update="1">Update and reopen</button>' : ''}<button data-later="1">Later</button></div>`); }

// ---------- command line
let options = [], pick = -1, timer, asked = 0;
const closeList = () => { suggest.hidden = true; options = []; pick = -1; cmd.setAttribute('aria-expanded', 'false'); };
function paintList() {
  suggest.innerHTML = options.map((o, i) => `<li role="option" data-i="${i}" aria-selected="${i === pick}"><b>${esc(o.key)}</b><span>${esc(o.name)}</span><span>${esc(o.info)}</span></li>`).join('');
  suggest.hidden = !options.length; cmd.setAttribute('aria-expanded', String(!!options.length));
}
function split(text) {
  const w = text.trim().split(/\s+/).filter(Boolean);
  const i = w.findIndex((x, n) => FN[x.toUpperCase()] && (w.length > 1 ? n === 0 || n === w.length - 1 : true));
  if (w.length > 1 && FN[w[0].toUpperCase()]?.ask) return { fn: w[0].toUpperCase(), rest: w.slice(1).join(' '), ask: 1 };
  const fn = i >= 0 ? w.splice(i, 1)[0].toUpperCase() : null;
  return { fn, rest: w.join(' ') };
}
function open(symbol, fn) {
  closeList(); cmd.value = ''; cmd.blur();
  if (fn === 'COMP') { cmp = symbol.toUpperCase().split(/[\s,]+/).join(','); store.set('cmp', cmp); return go('COMP'); }
  go(fn || (FN[state.fn].sym ? state.fn : 'GP'), symbol.toUpperCase());
}
async function submit() {
  const { fn, rest, ask } = split(cmd.value);
  if (ask) { closeList(); cmd.value = ''; cmd.blur(); return go(fn, state.symbol, rest); }
  if (pick >= 0) { const o = options[pick]; return o.fn ? (closeList(), cmd.value = '', cmd.blur(), go(o.fn)) : open(o.key, fn); }
  if (!rest) { if (fn) { closeList(); cmd.value = ''; cmd.blur(); go(fn); } return; }
  if (fn === 'COMP') return open(rest, fn);
  const known = [...held, ...(board?.watchlist.map(r => r.symbol) || [])];
  if (known.includes(rest.toUpperCase())) return open(rest, fn);
  $('#status').textContent = `Looking for ${rest}`;
  try {
    const found = await api('search?q=' + encodeURIComponent(rest));
    const best = found.find(x => x.symbol === rest.toUpperCase()) || found[0];
    if (!best) throw new Error(`Nothing found for "${rest}". Try the company name.`);
    $('#status').textContent = `${best.symbol}: ${best.name}`;
    open(best.symbol, fn);
  } catch (e) { $('#status').textContent = e.message; }
}
cmd.oninput = () => {
  clearTimeout(timer); pick = -1;
  const { rest, ask } = split(cmd.value), text = cmd.value.trim().toUpperCase(), my = ++asked;
  const fns = text ? Object.entries(FN).filter(([k]) => k.startsWith(text)).map(([k, f]) => ({ key: k, fn: k, name: f.name, info: 'Function' })) : [];
  options = fns; paintList();
  if (rest && !ask) timer = setTimeout(async () => {
    const found = await api('search?q=' + encodeURIComponent(rest)).catch(() => []);
    if (my === asked && document.activeElement === cmd) { options = [...fns, ...found.map(x => ({ key: x.symbol, name: x.name, info: `${x.type} ${x.exchange}` }))]; paintList(); }
  }, 220);
};
cmd.onkeydown = e => {
  if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { if (options.length) { e.preventDefault(); pick = (pick + (e.key === 'ArrowDown' ? 1 : pick < 0 ? 0 : -1) + options.length) % options.length; paintList(); } }
  else if (e.key === 'Escape') { asked++; closeList(); cmd.value = ''; cmd.blur(); }
};
cmd.onblur = () => setTimeout(closeList, 150);
suggest.onmousedown = e => { const li = e.target.closest('li'); if (li) { e.preventDefault(); pick = +li.dataset.i; submit(); } };
$('#command').onsubmit = e => { e.preventDefault(); asked++; clearTimeout(timer); submit(); };
document.addEventListener('keydown', e => { if (e.key === '/' && !/INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName)) { e.preventDefault(); cmd.focus(); } });
document.addEventListener('click', async e => {
  const b = e.target.closest('button'); if (!b) return; const d = b.dataset;
  if (d.menu) { if (openGroup === d.menu) return closeMenu(); openMenu(b); if (!e.detail) $('#menulist button')?.focus(); return; }  // no mouse: go into the list
  if (d.peek) return togglePeek(b);
  if (d.insight) { insightOpen = !insightOpen; $('#insight .more').hidden = !insightOpen; b.textContent = insightOpen ? 'Less' : 'More'; b.setAttribute('aria-expanded', insightOpen); return; }
  if (d.resetWidth && state.fn === 'SET') { setWidth(d.resetWidth, DEFAULTS[d.resetWidth+'W']); return; }
  if (d.span || d.group) b.parentElement.querySelectorAll('[aria-pressed]').forEach(x => x.setAttribute('aria-pressed', String(x === b)));
  if (d.viewopen) { chartViewOpen = !chartViewOpen; $('#chartview').hidden = !chartViewOpen; b.setAttribute('aria-expanded', chartViewOpen); b.textContent = `Chart view ${chartViewOpen ? '▴' : '▾'}`; return; }
  if (d.indopen) { indicatorsOpen = !indicatorsOpen; $('#indicators').hidden = !indicatorsOpen; b.setAttribute('aria-expanded', indicatorsOpen); b.textContent = indicatorsButton(); return; }
  if (d.indremove) { indicatorEdited = -1; return changeIndicators(prefs.indicators.filter((_, i) => i !== +d.indremove), true); }
  if (d.indreset) { indicatorEdited = -1; return changeIndicators(structuredClone(STANDARD_INDICATORS), true); }
  if (d.mark) { flip(prefs.marks, d.mark); savePrefs(); const y = view.scrollTop; await render(true); view.scrollTop = y; return; }
  if (d.optional) {
    flip(prefs.panelsOff,d.optional);
    layoutChanged('panels');
    const box = $('#board'), h = box.querySelector(`[data-panel="${CSS.escape(d.optional)}"]`);
    box.scrollTop = h ? h.getBoundingClientRect().top - box.getBoundingClientRect().top + box.scrollTop - $('.boardHead', box).offsetHeight : 0;
    return;
  }
  if (d.period) {
    if (d.period === prefs.boardPeriod) return;
    prefs.boardPeriod = d.period;
    paintBoard(); savePrefs(); getTrends();
    const field = $('[data-pref=boardPeriod]'); if (field) field.value = d.period;
    return;
  }
  if (d.mini && b.closest('.samples')) { const field = $('[data-pref=mini]'); field.value = d.mini; field.dispatchEvent(new Event('change', {bubbles:true})); return; }
  if (d.tab) { if (['board', 'menu'].includes(d.tab)) { pane = pane === d.tab ? '' : d.tab; paintTabs(); scrollTo(0, 0); } else go(d.tab); }
  else if (d.wide) { store.set('wide', !store.get('wide', false)); render(); }
  else if (d.fn) go(d.fn);
  else if (d.go) { const { fn, rest } = split(d.go); go(fn, rest || state.symbol); }
  else if (d.mv) { const li = b.closest('li'), id = li.dataset.drag, key = li.dataset.key; moveItem(id, key, listOf(id).all().indexOf(key) + +d.mv); [...view.querySelectorAll(`[data-list="${CSS.escape(id)}"] li`)].find(x => x.dataset.key === key)?.querySelector(`[data-mv="${d.mv}"]:not(:disabled), .btn:not(:disabled)`)?.focus(); }
  else if (d.hide) { const li = b.closest('li'), id = li.dataset.drag; listOf(id).flip(li.dataset.key); layoutChanged(id); }
  else if (d.defaults) { if (confirm('Put the menu, panels, clocks and news sources back as they were at the start? Your portfolio does not change.')) { prefs = { ...structuredClone(DEFAULTS), hideAmounts: prefs.hideAmounts, names: prefs.names, newsWords: prefs.newsWords, ruleDrop: prefs.ruleDrop, goldPlan: prefs.goldPlan }; mainOnly(); layoutChanged(); render(); loadNews(); } }
  else if (d.tagged) { prefs.newsTagged = !prefs.newsTagged; savePrefs(); loadNews(); if (state.fn === 'NEWS') render(true); }
  else if (d.sources) { srcOpen = !srcOpen; if (srcOpen) sources = (await api('ui')).sources; render(true); }
  else if (d.opensources) { srcOpen = true; sources = (await api('ui')).sources; go('NEWS'); }
  else if (d.picknews) return setNewsNotify({ newsAlertOff: d.picknews === 'all' ? [] : [...view.querySelectorAll('[data-newspick]')].map(x => x.dataset.newspick) });
  else if (d.srcall) { if (d.srcall === 'main') mainOnly(); else prefs.newsOff = d.srcall === 'on' ? [] : sources.map(x => x.id); sourcesChanged(); }
  else if (d.srcgroup) { const l = sources.filter(x => x.group === d.srcgroup).map(x => x.id), all = l.every(x => !prefs.newsOff.includes(x)); prefs.newsOff = all ? [...prefs.newsOff, ...l] : prefs.newsOff.filter(x => !l.includes(x)); sourcesChanged(); }
  else if (d.srctopic) { const l = sources.filter(x => prefs.newsOff.includes(x.id) && (x.topics.includes(d.srctopic) || (d.srctopic === 'World' && x.country !== 'United States'))).slice(0, 3).map(x => x.id); prefs.newsOff = prefs.newsOff.filter(x => !l.includes(x)); sourcesChanged(); }
  else if (d.nyyear) { nyYear = +d.nyyear; const y = view.scrollTop; await render(true); view.scrollTop = y; }
  else if (d.later) b.closest('div').remove();
  else if (d.update) { b.disabled = true; try { await api('update', {}); $('#bells').innerHTML = '<div><b>UPDATE</b><span>Desk Terminal is reopening. This can take a minute.</span></div>'; if (small.matches || !window.pywebview) setTimeout(() => location.reload(), 45000); } catch (x) { $('#status').textContent = x.message; b.disabled = false; } }
  else if (d.trundo) { if (confirm('Delete this entry and take it out of the position?')) try { await api('trade/undo/' + d.trundo, {}); await render(); loadNews(); } catch (x) { $('#posmsg').textContent = x.message; $('#posmsg').className = 'note down'; } }
  else if (d.buy) { const r = folio[+d.buy], f = $('#trade'); f.platform.value = r.platform; f.symbol.value = r.symbol; f.dataset.name = r.name; f.scrollIntoView({ block: 'center' }); f.quantity.focus(); }
  else if (d.hold) { const r = folio[+d.hold], f = $('#holding'); f.elements.id.value = r.id; f.elements.kind.value = r.kind; f.platform.value = r.platform; f.elements.name.value = r.name; f.amount.value = prefs.hideAmounts ? '' : r.quantity; f.currency.value = r.currency; f.cost.value = prefs.hideAmounts || ['cash', 'deposit', 'closed'].includes(r.kind) ? '' : +r.cost.toFixed(2); $('#holddel').hidden = $('#holdnew').hidden = false; f.scrollIntoView({ block: 'center' }); f.amount.focus(); }
  else if (d.preset2 === 'reset') { $('#resetbox').hidden = false; }
  else if (d.resetgo) { try { await api('portfolio/reset', { confirm: true, watchlist: $('#resetwatch').checked }); held = new Set(); xrPlat = ''; await loadBoard(); await render(); loadNews(); $('#posmsg').textContent = 'The portfolio is empty. Add your first purchase, or bring the old one back below.'; } catch (x) { $('#posmsg').textContent = x.message; } }
  else if (d.export) exportPortfolio(b);
  else if (d.githubSync && inApp) window.DeskAndroid.portfolioSync();
  else if (d.pickexport) $('#exportfile').click();
  else if (d.copyprompt) copyPrompt();
  else if (d.restore) { if (confirm('Swap the present data with the last saved copy? A complete import backup also restores alerts, matched symbols and preferences.')) { try { await api('portfolio/restore', {}); location.reload(); } catch (x) { const msg = $('#posmsg'); if (msg) msg.textContent = x.message; } } }
  else if (d.setTab) { setTab = d.setTab; pane = ''; if (setTab === 'news') sources = (await api('ui').catch(() => ({ sources }))).sources; go('SET'); }
  else if (d.exyears) {
    store.set('exyears', +d.exyears);
    const on = !$('#demo').hidden && exampleOn;
    if (!on) { paintYears(); return; }
    b.disabled = true;
    try { await api('example', { id: on, years: +d.exyears }); await changedFolio(); } catch (x) { $('#status').textContent = x.message; b.disabled = false; }
  }
  else if (d.example !== undefined) { const m = $('#folmsg'); b.disabled = true; if (m && d.example) m.textContent = 'Reading the old prices'; try { await api('example', { id: d.example, years: exampleYears() }); await changedFolio(); if (d.example && state.fn !== 'PORT') go('PORT'); } catch (x) { (m || $('#status')).textContent = x.message; b.disabled = false; } }
  else if (d.pickfile) $('#file').click();
  else if (d.impcancel) { imported = null; render(); }
  else if (d.impcheck) checkImport(b);
  else if (d.impapply) applyImport(b);
  else if (d.xplat !== undefined) { xrPlat = d.xplat; xrPick = null; render(); }
  else if (d.xpick) { xrPick = d.xpick.split('|'); xrShow = 100; paintHoldings(); $('#xall').scrollIntoView({ block: 'start' }); }
  else if (d.xclear) { xrPick = null; paintHoldings(); }
  else if (d.xmore) { xrShow += 200; paintHoldings(); }
  else if (d.perm) { if (inApp) return window.DeskAndroid.askNotify(); await Notification.requestPermission(); ring(); render(); }
  else if (d.ring) ring();
  else if (d.bell) { alertFor = d.bell; go('ALRT'); }
  else if (d.adel) { await api('alert/delete/' + d.adel, {}); phoneWatch(); render(); }
  else if (d.aseen) { b.closest('div').remove(); await api('alert/seen/' + d.aseen, {}).catch(() => 0); }
  else if (d.allrule) {
    b.disabled = true; $('#amsg').textContent = 'Reading the all-time highs'; let ok = 0; const no = [];
    for (const w of board?.watchlist || []) try { await api('alert', { symbol: w.symbol, kind: 'rule' }); ok++; } catch { no.push(w.label); }
    phoneWatch(true);
    await render(); $('#amsg').textContent = `${ok} alerts added.${no.length ? ` Skipped, because already below that level or already in the list: ${no.join(', ')}.` : ''}`;
  }
  else if (d.group) { group = d.group; store.set('group', group); render(); }
  else if (d.topic) { topic = d.topic; store.set('topic', topic); go('NEWS'); }
  else if (d.holder) { holder = { cik: d.holder }; render(); }
  else if (d.set) { cmp = SETS[d.set]; store.set('cmp', cmp); render(); }
  else if (d.span) { span = +d.span; render(); }
  else if (d.vspan) { volSpan = +d.vspan; store.set('volSpan', volSpan); paintVolLines(); }
  else if (d.vsort) { volSort = volSort[0] === d.vsort ? [d.vsort, -volSort[1]] : [d.vsort, d.vsort === 'name' ? 1 : -1]; paintVolRows(); }
  else if (d.preset) { filt = { ...PRESETS[d.preset] }; store.set('filt', filt); render(); }
  else if (d.contact) askContact('The SEC asks every program that reads its archive to give a contact email.');
  else if (d.secretry) secPart(() => state.fn === 'SRCH', state.query);
  else if (d.kind) { kind = d.kind; render(); }
  else if (d.edit) { const r = folio[+d.edit], f = $('#pos'); for (const k of ['platform', 'symbol', 'name', 'quantity', 'cost']) f[k].value = r[k]; f.manual.value = r.manual_price ?? ''; f.under.value = r.turbo?.symbol ?? ''; f.side.value = r.turbo?.side ?? -1; f.ratio.value = r.turbo?.ratio ?? ''; $('#del').hidden = false; f.scrollIntoView({ block: 'center' }); f.quantity.focus(); }
  else if (d.watch) { b.disabled = true; try { await api('watch', { symbol: d.watch, remove: !!d.remove }); await loadBoard(); d.remove = d.remove ? '' : '1'; b.textContent = d.remove ? 'Remove from watchlist' : 'Add to watchlist'; } catch (x) { $('#status').textContent = x.message; } b.disabled = false; }
});

document.addEventListener('submit', e => { if (e.target.classList.contains('ruleForm')) e.preventDefault(); });  // Enter saves through the change event
document.addEventListener('submit', e => { const f = e.target.dataset?.find; if (f) { e.preventDefault(); go(f, state.symbol, e.target.q.value.trim()); } });
document.addEventListener('change', e => {
  const el = e.target, d = el.dataset || {};
  if (d.indadd && el.value) {  // a new line starts with a colour that is not in use yet
    const used = new Set(prefs.indicators.map(x => x.color)), kind = INDICATORS[el.value];
    const color = kind.colors?.length === 1 && [kind.colors[0][2], ...HUES].find(c => !used.has(c));
    indicatorEdited = el.value === 'volume' ? -1 : prefs.indicators.length;
    changeIndicators([...prefs.indicators, { t: el.value, ...(color ? { color } : {}) }], true);
    return;
  }
  if (d.ind === undefined) return;
  const list = structuredClone(prefs.indicators), x = list[+d.ind];
  if (d.key === 'short') x.long = !el.checked; else x[d.key] = el.value;
  changeIndicators(list);
  const title = el.closest('details').querySelector('summary'), now = prefs.indicators[+d.ind];
  title.innerHTML = indicatorTitle(now);
  if (el.type === 'number') el.value = prefs.indicators[+d.ind][d.key];  // shows the value as it was accepted
});
document.addEventListener('change', async e => {
  const el = e.target, k = el.dataset?.view; if (!k) return;
  prefs[k] = el.type === 'checkbox' ? el.checked : el.value; savePrefs();
  document.body.dataset.chartsize = prefs.chartSize; paintColumns();
  if ((k === 'myPosition' || k === 'chartSource') && state.fn === 'GP') { await render(); $(`[data-view="${k}"]`)?.focus({ preventScroll: true }); }
});
document.addEventListener('change', async e => {
  const name = e.target.dataset?.pick; if (!name) return;
  (name === 'range' ? pickRange : pickSize)(e.target.value);
  await render(); $(`[data-pick="${name}"]`)?.focus({ preventScroll: true });  // the keyboard stays on the same menu
});
document.addEventListener('change', async e => {
  const s = e.target.dataset?.newsword;
  if (!s) return;
  const value = e.target.value.trim();
  if (value) prefs.newsWords = { ...prefs.newsWords, [s]: value }; else delete prefs.newsWords[s];
  await savePrefs(); known = null; loadNews();
});
document.addEventListener('change', e => { const k = e.target.dataset?.sec; if (k) { sec[k] = k === 'days' ? +e.target.value : e.target.value; secPart(() => state.fn === 'SRCH', state.query); } });

document.addEventListener('change', async e => {
  const el = e.target, d = el.dataset || {};
  if (d.src) { prefs.newsOff = el.checked ? prefs.newsOff.filter(x => x !== d.src) : [...prefs.newsOff, d.src]; return sourcesChanged(); }
  if (d.groupChart) {
    prefs.miniGroups[d.groupChart] = el.value;
    if (el.value) prefs.qspark = $('[data-pref=qspark]').checked = true;
    return layoutChanged();
  }
  if (d.gauge) { flip(prefs.volOff, d.gauge); savePrefs(); return; }
  if (d.nick) {
    const own = { ...ownName(d.sym) }, value = el.value.trim();
    if (value) own[d.nick] = value; else delete own[d.nick];
    prefs.names = { ...prefs.names, [d.sym]: own };
    if (!own.code && !own.name) delete prefs.names[d.sym];
    savePrefs(); paintBoard(); paintTape(); return;
  }
  if (d.pref === 'ruleDrop') {
    const n = Number(el.value.trim().replace(',', '.'));
    if (!(n >= 1 && n <= 99)) { el.value = ruleDrop(); $('#status').textContent = 'Write a number from 1 to 99.'; return; }
    prefs.ruleDrop = String(n); $('#status').textContent = ''; paintMenu(); await savePrefs(); return render();
  }
  if (d.newspick) { const off = new Set(prefs.newsAlertOff); if (el.checked) off.delete(d.newspick); else off.add(d.newspick); return setNewsNotify({ newsAlertOff: [...off] }); }
  if (d.pref === 'newsAlerts') return setNewsNotify({ newsAlerts: el.checked, ...(el.checked ? { newsAlertSince: Math.floor(Date.now() / 1000) } : {}) });
  if (d.pref) {
    if (d.pref === 'mini') {
      prefs.qspark = $('[data-pref=qspark]').checked = true;
      view.querySelectorAll('[data-mini]').forEach(b => b.setAttribute('aria-pressed', b.dataset.mini === el.value));
    }
    prefs[d.pref] = el.type === 'checkbox' ? el.checked : el.value;
    if (d.pref === 'tapeMode' && el.value === 'own' && !prefs.tapeSets.length) prefs.tapeSets = [MINE];
    if (d.pref.startsWith('news')) { if (d.pref === 'newsTopic') $('#news').innerHTML = wait('Updating headlines'); known = null; layoutChanged(); return loadNews(); }
    if (d.pref === 'tapeMode') { layoutChanged(); return render(true); }
  }
  else if (d.clock) { const c = [0, 1, 2].map(i => $(`[data-clock="${i}"]`).value).filter(Boolean); prefs.clocks = [...new Set(c)]; }
  else if (d.tabpick) prefs[inApp ? 'appTabs' : 'tabs'] = [...document.querySelectorAll('[data-tabpick]')].map(el => el.value);
  else return;
  layoutChanged();
});

$('#eye').onclick = async () => {
  prefs.hideAmounts = !prefs.hideAmounts;
  savePrefs(); paintEye();
  const y = view.scrollTop;
  await render();
  view.scrollTop = y;
};
$('#refresh').onclick = async function () {
  this.disabled = true;
  this.setAttribute('aria-busy','true');
  try {
    await saving;
    await api('refresh', {});
    known = null;
    feedKey = ''; connect();
    const y = view.scrollTop;
    const here = state.fn;
    await Promise.all([loadBoard(), loadNews(), render(), loadNyse()]);
    if (state.fn === here) view.scrollTop = y;
  } catch (e) { $('#status').textContent = e.message; }
  finally { this.disabled = false; this.removeAttribute('aria-busy'); }
};

// ---------- start
paintMenu(); clocks(); setInterval(clocks, 10000); setInterval(pulse, 1000);
(async () => {
  // phone.js, loaded after this file, must be in place before the first page is drawn.
  if (document.readyState === 'loading') await new Promise(done => addEventListener('DOMContentLoaded', done, { once: true }));
  try { takePrefs(await api('ui')); } catch { /* the pages below say what is wrong */ }
  if (prefs.home !== 'last' && FN[prefs.home]) state = { ...state, fn: prefs.home, query: '' };
  if (small.matches && prefs.phonePrices) pane = 'board';
  const [wanted, wantedSymbol] = inApp ? String(window.DeskAndroid.takeOpen?.() || '').split(' ') : [];
  if (FN[wanted]) { state = { ...state, fn: wanted, symbol: wantedSymbol || state.symbol, query: '' }; pane = ''; }
  paintMenu(); markVisit(true); render(); loadBoard(); loadNews(); loadNyse(); setTimeout(checkVersion, 8000);
})();
setInterval(loadNyse, 36e5); setInterval(checkVersion, 36e5); setInterval(markVisit, 60000);
document.addEventListener('visibilitychange', () => {  // a phone freezes hidden pages: catch up at once
  if (document.hidden || !small.matches) return;
  feedKey = ''; loadBoard().then(connect); loadNews(); if (FN[state.fn].live) render(true);
});
let ticks = 0;
setInterval(() => {
  if (document.hidden) return;
  ticks += 30; if (ticks % 60 === 0) { loadBoard(); loadNews(); }
  const every = FN[state.fn].live; if (every && ticks % every === 0) render(true);
}, 30000);
