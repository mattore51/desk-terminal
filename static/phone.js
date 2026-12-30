'use strict';
// The layout of the Android app. It dresses the pages that app.js draws, without changing what they do.
// Loaded after app.js; in a browser, on the computer or through Tailscale, it does nothing.
(() => {
  if (!inApp) return;
  document.documentElement.classList.add('app');

  // ---------- icons, drawn on a 24 x 24 grid
  const ICON = {
    HOME: 'M3 11l9-7 9 7M5 10v10h5v-6h4v6h5V10',
    PORT: 'M4 8h16v11H4zM9 8V5h6v3M4 13h16', SINC: 'M12 7v5l3 2M4 12a8 8 0 1 0 2.5-5.800M4 4v4h4', DIV: 'M12 3v18M16 7.500C16 6 14.200 5 12 5S8 6 8 8s2 2.800 4 3.400 4 1.600 4 3.600-1.800 3-4 3-4-1-4-2.500',
    PIE: 'M12 3a9 9 0 1 0 9 9h-9zM15 2.500A9 9 0 0 1 21.500 9H15z', ALRT: 'M6 17v-6a6 6 0 0 1 12 0v6l2 1H4zM10 21h4', MON: 'M3 4h8v7H3zM13 4h8v7h-8zM3 13h8v7H3zM13 13h8v7h-8z',
    HEAT: 'M3 4h11v16H3zM14 4h7v9h-7zM14 13h7v7h-7z', MOV: 'M4 17 10 11l4 3 6-7M15 7h5v5', NEWS: 'M4 5h13v14H6a2 2 0 0 1-2-2zM17 9h3v8a2 2 0 0 1-3 1.700M7 9h7M7 12.500h7M7 16h4',
    VOL: 'M3 12h3l2-6 4 13 3-10 2 3h4', HOUR: 'M12 7v5h4M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18z', ECO: 'M4 6h16v14H4zM4 10h16M8 3v5M16 3v5', GP: 'M7 4v3M7 17v3M5 7h4v10H5zM17 3v4M17 14v4M15 7h4v7h-4z',
    IV: 'M3 18c4 0 5-12 9-12s5 12 9 12M3 21h18', DES: 'M5 21V4h10v17M15 9h4v12M3 21h18M8 8h4M8 12h4M8 16h4', FA: 'M4 20V10h4v10M10 20V4h4v16M16 20v-7h4v7', CN: 'M5 4h14v16H5zM8 8h8M8 12h8M8 16h5',
    IMPH: 'M6 3h8l4 4v14H6zM14 3v4h4M12 18v-7M9 14l3-3 3 3', CF: 'M6 3h8l4 4v14H6zM14 3v4h4M9 12h6M9 16h6', INS: 'M12 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM4 21c0-4 3.600-7 8-7s8 3 8 7', SRCH: 'M11 18a7 7 0 1 0 0-14 7 7 0 0 0 0 14zM16 16l5 5', SCR: 'M3 5h18l-7 8v6l-4 2v-8z',
    COMP: 'M3 20h18M4 16l5-7 4 4 7-9M4 11l5 2 4 5 7-6', RULE: 'M12 4v14M6 13l6 6 6-6M5 21h14', HOLD: 'M3 10l9-6 9 6zM5 10v8M10 10v8M14 10v8M19 10v8M3 21h18', SQL: 'M12 8c4.400 0 8-1.100 8-2.500S16.400 3 12 3 4 4.100 4 5.500 7.600 8 12 8zM4 5.500v13C4 19.900 7.600 21 12 21s8-1.100 8-2.500v-13M4 12c0 1.400 3.600 2.500 8 2.500s8-1.100 8-2.500',
    HELP: 'M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM9.500 9.500a2.500 2.500 0 1 1 3.500 2.300c-.700.300-1 .900-1 1.700M12 17h.010', board: 'M4 6h16M4 12h16M4 18h16', menu: 'M4 4h6v6H4zM14 4h6v6h-6zM4 14h6v6H4zM14 14h6v6h-6z',
    back: 'M15 5l-7 7 7 7', close: 'M6 6l12 12M18 6 6 18', inside: 'M12 3a9 9 0 1 0 9 9h-9z', changed: 'M4 12a8 8 0 0 1 14-5.300M20 4v4h-4M20 12a8 8 0 0 1-14 5.300M4 20v-4h4', save: 'M12 4v11M7 10l5 5 5-5M5 20h14', load: 'M12 15V4M7 9l5-5 5 5M5 20h14',
  };
  const icon = (k, size = 22) => `<svg viewBox="0 0 24 24" width="${size}" height="${size}" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${ICON[k] || ICON.menu}"/></svg>`;

  // ---------- the bar at the top: where you are, search, hide amounts, refresh, Customize
  const header = $('header');
  header.insertAdjacentHTML('afterbegin', `<div id="apptitle"><button id="back" type="button" aria-label="Back" hidden>${icon('back', 24)}</button><div><b></b><small></small></div></div><button id="find" type="button" aria-label="Search">${icon('SRCH')}</button>`);
  $('#command').insertAdjacentHTML('afterbegin', `<button id="unfind" type="button" aria-label="Close search">${icon('back', 24)}</button>`);
  cmd.placeholder = 'Company, symbol or function';
  const search = on => { document.body.classList.toggle('searching', on); if (on) { cmd.value = ''; cmd.focus(); } else cmd.blur(); };
  $('#find').onclick = () => search(true);
  $('#unfind').onclick = () => search(false);
  cmd.addEventListener('blur', () => setTimeout(() => { if (document.activeElement !== cmd) document.body.classList.remove('searching'); }, 200));

  const TITLE = { PORT: 'Portfolio', SINC: 'Changes', PIE: 'Breakdown', SET: 'Customize' };
  function paintTitle() {
    const f = FN[state.fn], company = !pane && f.sym;
    const title = pane === 'board' ? 'Prices' : pane === 'menu' ? 'More' : company ? code(state.symbol) : TITLE[state.fn] || f.name;
    $('#apptitle b').textContent = title;
    $('#apptitle small').textContent = company ? f.name : '';
    $('#back').hidden = !trail.length || pane !== '';
    document.body.dataset.fn = state.fn;
  }

  // ---------- the strips behind the phone's own bars follow the theme
  const paintColours0 = paintColours;
  const tint = () => window.DeskAndroid.tint?.(...getComputedStyle(header).backgroundColor.match(/\d+/g).slice(0, 3).map(Number));
  paintColours = () => { paintColours0(); tint(); };

  // ---------- going back, also with the phone's own back button
  const trail = [];
  const go0 = go, paintTabs0 = paintTabs;
  go = (fn, symbol = state.symbol, query = '') => {
    if (!pane && (fn !== state.fn || symbol !== state.symbol)) trail.push({ ...state });
    else if (pane) trail.length = 0;
    if (trail.length > 30) trail.shift();
    search(false);
    go0(fn, symbol, query);
  };
  paintTabs = () => { paintTabs0(); paintTitle(); };
  function back() {
    if (document.body.classList.contains('searching')) { search(false); return true; }
    if ($('#peek')) { closePeek(); return true; }
    if ($('#company')?.open) { $('#company').close(); return true; }
    if (pane) { pane = ''; paintTabs(); return true; }
    const last = trail.pop();
    if (!last) return false;
    go0(last.fn, last.symbol, last.query);
    return true;
  }
  window.phoneBack = back;
  $('#back').onclick = back;

  // ---------- the buttons at the bottom, and the page with everything else
  const GROUPS = [['My money', ['HOME', 'PORT', 'SINC', 'DIV', 'PIE', 'ALRT', 'IMPH']], ['Markets', ['MON', 'HEAT', 'MOV', 'NEWS', 'VOL', 'HOUR', 'ECO', 'RULE']], ['Company pages', ['GP', 'DES', 'FA', 'CN', 'IV', 'CF', 'INS']], ['Research', ['SRCH', 'SCR', 'COMP', 'HOLD', 'SQL', 'HELP']]];
  const paintMenu0 = paintMenu;
  paintMenu = () => {
    paintMenu0();
    document.querySelectorAll('#tabs button').forEach(b => {
      const k = b.dataset.tab, label = k === 'menu' ? 'More' : b.textContent;
      b.innerHTML = `<i>${icon(k)}</i><span>${esc(label)}</span>`;
    });
    const shown = arrange(PAGES, prefs.menu).filter(k => !prefs.menuOff.includes(k));
    $('#functions').innerHTML = GROUPS.map(([title, keys]) => {
      const mine = shown.filter(k => keys.includes(k));
      // A company page opened from here asks which company: the one on the chart is reached from the chart's tabs.
      const prices = title === 'Markets' && !prefs.appTabs.includes('board') ? `<button data-tab="board">${icon('board', 24)}<span>Prices</span></button>` : '';
      const tiles = mine.map(k => `<button ${FN[k].sym ? 'data-pick' : 'data-fn'}="${k}">${icon(k, 24)}<span>${esc(FN[k].name)}</span></button>`).join('');
      return prices || tiles ? `<section><h2>${esc(title)}</h2><div>${prices}${tiles}</div></section>` : '';
    }).join('');
    paintTitle();
  };

  // ---------- every page
  const render0 = render;
  render = quiet => {
    const done = render0(quiet);
    paintTitle();
    return done.then(tidy);
  };
  // The name of the page is already at the top: do not write it twice.
  function tidy() {
    const h = view.querySelector('h1');
    if (h && !pane && h.textContent.trim().toLowerCase() === $('#apptitle b').textContent.toLowerCase()) h.classList.add('said');
  }

  // ---------- which company: a company page opened from More starts empty
  let looking = 0, asked = 0;
  const found = list => list.length ? list.map(([s, name]) => `<button data-go="${esc(state.query)} ${esc(s)}"><b>${esc(code(s))}</b><span>${esc(name)}</span></button>`).join('') : '<p class="empty">Nothing found.</p>';
  FN.PICK = {
    name: 'Choose a company',
    run: async () => {
      if (!FN[state.query]?.sym) state.query = 'GP';
      view.innerHTML = `<h2>${esc(state.query === 'DES' ? 'Overview' : FN[state.query].name)}: which company?</h2><form class="find" id="pickform"><input id="pickq" aria-label="Company or symbol" placeholder="Company or symbol" autocomplete="off"></form><div id="picked" class="picklist"></div><div id="yours"></div>`;
      $('#pickform').onsubmit = e => { e.preventDefault(); $('#picked button')?.click(); };
      $('#pickq').oninput = e => {
        const q = e.target.value.trim(), turn = ++asked;
        clearTimeout(looking);
        if (!q) { $('#picked').innerHTML = ''; return; }
        looking = setTimeout(async () => {
          const list = await api('search?q=' + encodeURIComponent(q)).catch(() => []);
          if (turn === asked && $('#picked')) $('#picked').innerHTML = found(list.map(x => [x.symbol, x.name]));
        }, 250);
      };
      const layout = board || await api('board?layout=true').catch(() => null);
      const mine = new Map([...(layout?.portfolio || []), ...(layout?.watchlist || [])].map(r => [r.symbol, r.label]));
      if (mine.size && $('#yours')) $('#yours').innerHTML = `<h3>Yours and watched</h3><div class="picklist">${found([...mine])}</div>`;
    }
  };
  document.addEventListener('click', e => { const b = e.target.closest('[data-pick]'); if (b) go('PICK', state.symbol, b.dataset.pick); });

  // ---------- Portfolio and its breakdown, side by side
  const UNDER = [['PORT', 'Positions'], ['PIE', 'Breakdown']];
  for (const fn of ['PORT', 'PIE']) {
    const run0 = FN[fn].run;
    FN[fn].run = async (alive, quiet) => {
      await run0(alive, quiet);
      if (!alive() || imported || view.querySelector('.subtabs')) return;
      view.insertAdjacentHTML('afterbegin', `<div class="subtabs" role="tablist">${UNDER.map(([k, n]) => `<button role="tab" data-fn="${k}" aria-selected="${state.fn === k}">${n}</button>`).join('')}</div>`);
    };
  }

  // ---------- a company: its pages as tabs under the price
  const COMPANY = [['GP', 'Chart'], ['DES', 'Overview'], ['FA', 'Financials'], ['CN', 'News'], ['IV', 'Volatility']];
  const heading0 = heading;
  heading = async (...a) => (await heading0(...a)) + `<div class="subtabs" role="tablist">${COMPANY.filter(([k]) => !prefs.menuOff.includes(k)).map(([k, n]) => `<button role="tab" data-fn="${k}" aria-selected="${state.fn === k}">${n}</button>`).join('')}</div>`;

  // On the chart: the periods go under the drawing, candles and events fold away.
  let chartOptions = false;
  const chart0 = FN.GP.run;
  FN.GP.run = async (alive, quiet) => {
    await chart0(alive, quiet);
    if (quiet || !alive()) return;
    const periods = view.querySelector('.bar[aria-label="Time range"]'), rest = [...view.querySelectorAll('.bar.sizes')], drawing = $('#chart');
    if (!periods || !drawing) return;
    periods.classList.add('periods');
    drawing.after(periods);
    const box = Object.assign(document.createElement('details'), { className: 'fold', open: chartOptions });
    box.innerHTML = '<summary>Candles and events</summary>';
    box.append(...rest);
    box.ontoggle = () => { chartOptions = box.open; };
    periods.after(box);
  };

  // ---------- the portfolio
  const COLOURS = ['#5cb3ff', '#3ecf7a', '#b794f6', '#ffbd66', '#4fd1c5', '#64748b'];
  const FOLDS = ['Your entries', 'Closed gains and losses', 'Add a purchase or a sale', 'Cash, money market and other holdings', 'Correct a position, or add a certificate', 'Bring in a file', 'Start from zero'];
  const open = new Set();

  // What the money is in, largest first, as one bar.
  function mix(rows) {
    const by = new Map();
    for (const r of rows) if (r.kind !== 'closed' && r.value > 0) { const n = r.money ? 'Cash' : nameOf(r.symbol, r.name); by.set(n, (by.get(n) || 0) + r.value); }
    const all = [...by].sort((a, b) => b[1] - a[1]), total = all.reduce((a, [, v]) => a + v, 0);
    if (all.length < 2) return '';
    const top = all.slice(0, 5), others = all.slice(5).reduce((a, [, v]) => a + v, 0);
    if (others) top.push(['Others', others]);
    const share = v => v / total * 100;
    return `<button type="button" class="weights" data-fn="PIE" aria-label="Open the breakdown"><span class="strip">${top.map(([, v], i) => `<i style="flex:${share(v)};background:${COLOURS[i]}"></i>`).join('')}</span><span class="legend">${top.map(([n, v], i) => `<span><i style="background:${COLOURS[i]}"></i><b>${esc(n)}</b> ${fmt(share(v), 0)}%</span>`).join('')}</span></button>`;
  }

  function dressPortfolio() {
    const top = view.querySelector('.top');
    if (!top || top.classList.contains('hero')) return;
    top.classList.add('hero');
    if (!exampleOn) top.firstElementChild.classList.add('plain');
    const [value, ...others] = top.querySelectorAll(':scope > .price');
    if (value) value.classList.add('total');
    if (others.length) { const s = document.createElement('div'); s.className = 'stats'; others[0].before(s); s.append(...others); }
    const act = document.createElement('div');
    act.className = 'quick';
    for (const [sel, k, label] of [['[data-fn="PIE"]', 'inside', 'Inside'], ['[data-fn="SINC"]', 'changed', 'Changes'], ['[data-export]', 'save', 'Export'], ['[data-pickexport]', 'load', 'Import']]) {
      const b = top.querySelector(':scope > ' + sel);
      if (!b) continue;
      b.setAttribute('aria-label', b.textContent);
      b.className = '';
      b.innerHTML = `<i>${icon(k)}</i><span>${label}</span>`;
      act.append(b);
    }
    top.append(act);
    act.insertAdjacentHTML('beforebegin', mix(folio || []));

    for (const h of [...view.querySelectorAll('h2')]) {
      const title = h.textContent.trim();
      if (!FOLDS.includes(title)) continue;
      const box = Object.assign(document.createElement('details'), { className: 'fold', open: open.has(title) || (!folio?.length && title === 'Add a purchase or a sale') });
      const head = document.createElement('summary');
      h.before(box);
      head.append(h);
      box.append(head);
      while (box.nextSibling && !(box.nextSibling.nodeType === 1 && box.nextSibling.matches('h2, details'))) box.append(box.nextSibling);
      box.ontoggle = () => { if (box.open) open.add(title); else open.delete(title); };
    }
  }
  const portfolio0 = FN.PORT.run;
  FN.PORT.run = async (alive, quiet) => {
    await portfolio0(alive, quiet);
    if (alive() && !imported) dressPortfolio();
  };

  // "Edit" and "Buy/sell" fill a form further down: open its section first. A tap on a row opens its chart.
  document.addEventListener('click', e => {
    const b = e.target.closest('[data-edit], [data-hold], [data-buy]');
    if (b) {
      const form = $(b.dataset.buy != null ? '#trade' : b.dataset.hold != null ? '#holding' : '#pos');
      const box = form?.closest('details');
      if (box) box.open = true;
    }
    if (!e.target.closest('button, a, input, select, label')) e.target.closest('.folio.slim tbody tr:not(.sum):not(.head)')?.querySelector('td [data-go]')?.click();
  }, true);

  // Customize > News and widget: ask Android to put the news widget on the Home screen.
  document.addEventListener('click', e => { if (e.target.closest('[data-addwidget]')) window.DeskAndroid.addWidget?.(); });

  // A message written inside a closed section is also shown at the bottom of the screen.
  let toast = 0;
  new MutationObserver(() => {
    const note = $('#posmsg');
    if (!note || !note.closest('details:not([open])') || !/^(Added|Sold|Position)/.test(note.textContent)) return;
    let box = $('#toast');
    if (!box) { box = Object.assign(document.createElement('div'), { id: 'toast' }); box.setAttribute('role', 'status'); document.body.append(box); }
    box.textContent = note.textContent;
    box.hidden = false;
    clearTimeout(toast);
    toast = setTimeout(() => { box.hidden = true; }, 5000);
  }).observe(view, { childList: true, subtree: true, characterData: true });

  paintMenu();
})();
