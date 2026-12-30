'use strict';
// Home, the overview page of the Android app. Ported from the Home review (pull request 25).
// Loaded after phone.js. In a browser, on the computer or through Tailscale, it does nothing.
(() => {
  if (!inApp) return;

  const CARDS = { balance: 'Portfolio', sessions: 'US trading hours', moves: 'US movers', funds: 'US index ETFs', headlines: 'Headlines', watch: 'Watchlist' };
  const cardOrder = () => arrange(Object.keys(CARDS), prefs.homeCards);
  const shown = () => cardOrder().filter(k => !prefs.homeOff.includes(k));
  lists.home = {
    all: cardOrder, order: v => { prefs.homeCards = v; },
    off: k => prefs.homeOff.includes(k), flip: k => flip(prefs.homeOff, k), label: k => CARDS[k],
  };
  const onHome = id => state.fn === 'HOME' && $('#home-' + id);
  const cardTitle = (label, fn, more) => `<div class="cardTitle"><h2>${label}</h2><button class="linkish" data-fn="${fn}">${more} →</button></div>`;
  const newsPath = () => {
    const picked = topics.includes(prefs.newsTopic) ? prefs.newsTopic : prefs.newsTopic === 'My shares' ? 'My shares' : 'All';
    return picked === 'All' ? 'news' : picked === 'My shares' ? 'news/mine' : 'topic/' + picked;
  };
  const PATHS = { balance: () => 'portfolio', moves: () => 'movers', headlines: newsPath };

  // ---------- index ETFs and watchlist, filled from the prices the app already follows
  const rowsFor = key => !board ? [] : key === 'funds' ? board.markets.find(g => g.title === 'US index ETFs')?.rows || [] : board.watchlist.slice(0, 8);
  function paintQuotes() {
    if (!board) return;
    for (const key of ['funds', 'watch']) {
      const box = onHome(key);
      if (!box) continue;
      const rows = rowsFor(key);
      box.innerHTML = cardTitle(key === 'funds' ? 'US index ETFs · USD' : 'Watchlist', 'MON', 'Live wall')
        + '<div class="funds">' + rows.map(r => {
          const q = live.get(r.symbol) || r;
          return `<button data-go="${esc(r.symbol)} GP"><span class="fundName">${esc(nameOf(r.symbol, r.label))}</span>
            <span class="fundSymbol"><b class="tk">${esc(code(r.symbol))}</b>${spark(r.spark, q.pct >= 0, prefs.mini)}${ageTag(r)}</span>
            <span class="fundValue">${pxs(r.symbol, r.price)}${pcts(r.symbol, r.pct)}</span></button>`;
        }).join('') + '</div>' + (rows.length ? '' : '<p class="dim">No symbols to show.</p>');
    }
  }
  const visible0 = visibleSymbols;
  visibleSymbols = () => [...new Set([...visible0(), ...(state.fn === 'HOME' ? shown().filter(k => k === 'funds' || k === 'watch').flatMap(rowsFor).map(r => r.symbol) : [])])];
  const paintBoard0 = paintBoard;
  paintBoard = () => { paintBoard0(); paintQuotes(); };

  // ---------- US movers
  let moverTab = 0, movers = [];
  const moverRow = (r, active) => {
    const symbol = esc(r.symbol), company = esc(nameOf(r.symbol, r.name));
    const volume = active && r.volume != null ? `<small class="tradeVolume">Vol ${big(r.volume)}</small>` : '';
    return `<div class="moveRow">
      <button class="mover" data-go="${symbol} GP">
        <span class="moveName"><b class="tk">${esc(code(r.symbol))}</b><small>${company}</small></span>
        <span class="movePrice">${r.price == null ? '–' : '$' + px(r.price)}${volume}</span>
        <span class="moveChange ${tone(r.pct)}">${pct(r.pct)}</span>
      </button>
      <button class="stockMenu" aria-label="Pages for ${symbol}" aria-haspopup="dialog" data-stock="${symbol}" data-company="${company}">•••</button>
    </div>`;
  };
  function paintMovers() {
    const box = onHome('moves');
    if (!box) return;
    const groups = movers.slice(0, 3);
    box.innerHTML = cardTitle('US movers · last session', 'MOV', 'See all')
      + `<div class="moveTabs">${groups.map((g, i) => `<button class="btn" data-movers="${i}" aria-pressed="${i === moverTab}">${esc(g.title)}</button>`).join('')}</div>`
      + `<div class="moveGroups">${groups.map((g, i) => `<div class="${i === moverTab ? 'picked' : ''}">${g.rows.slice(0, 3).map(r => moverRow(r, g.title === 'Most active')).join('') || '<p class="dim">Unavailable</p>'}</div>`).join('')}</div>`
      + '<small class="dim">Yahoo Finance · quotes may be delayed</small>';
  }

  // ---------- US trading hours, 23 hours a day, 5 days a week
  let nyseReady = false;
  // Session times come from the New York calendar, short days included. The overnight
  // window starts the evening before: no US clock change falls inside it on a trading day.
  function tradingPhase(sessions, now) {
    const s = sessions.find(x => x.post > now);
    if (!s) return null;
    const night = s.pre - 7 * 3600;
    const stops = [night, s.pre, s.open, s.close, s.post, night + 86400];
    const labels = ['Overnight', 'Pre-market', 'Regular', 'After hours', 'Closed'];
    const index = stops.findIndex(t => t > now) - 1;
    if (index < 0) {
      const pause = night - now <= 3600 && sessions.some(x => x.post === night - 3600);
      return { phase: pause ? 'Daily pause' : 'Closed', end: night, next: 'Overnight', s, stops, labels, index };
    }
    return { phase: labels[index], end: stops[index + 1], next: index === 3 && sessions.some(x => x.pre === s.post + 8 * 3600) ? 'Daily pause' : labels[index + 1], s, stops, labels, index };
  }
  function paintSession() {
    const box = $('#sessionLine') || $('#home-sessions');
    if (!box) return;
    const now = Date.now() / 1000, p = nyse && tradingPhase(nyse.sessions, now);
    if (!p) {
      box.innerHTML = nyseReady ? '<button class="linkish" data-fn="HOUR">Schedule unavailable · check hours</button>' : wait('Checking US hours');
      return;
    }
    const clock = (t, date = false) => new Date(t * 1000).toLocaleTimeString('en-GB', { timeZone: NEWYORK, weekday: date ? 'short' : undefined, hour: '2-digit', minute: '2-digit' });
    const { phase, end, next, s, stops, labels, index } = p;
    const pause = phase === 'Daily pause';
    const position = (now - stops[0] + (pause ? 86400 : 0)) / 864;
    const previous = index < 0 && !pause && nyse.sessions.filter(x => x.post <= now).at(-1);
    const closed = previous ? `<div class="timeLine closed" aria-hidden="true"><span><small>${clock(previous.post, true)}</small></span><i style="left:${100 * (now - previous.post) / (end - previous.post)}%"></i><span><small>${clock(end, true)}</small></span></div>` : '';
    const line = index < 0 && !pause ? closed : `<div class="timeLine" aria-hidden="true">${labels.map((label, i) =>
      `<span class="${(pause ? i === 4 : i === index) ? 'current' : ''}" style="width:${(stops[i + 1] - stops[i]) / 864}%"><small>${clock(stops[i])}</small></span>`).join('')}<i style="left:${position}%"></i></div>`;
    const notice = nyse.days[new Date(now * 1000).toLocaleDateString('en-CA', { timeZone: NEWYORK })];
    const summary = notice?.closed ? 'NYSE closed · ' + esc(notice.name) : (index === 2 ? 'NYSE open' : 'NYSE closed') + (s.short && index >= 0 ? ' · Early close' : '');
    if (!$('.phaseBody', box)) box.innerHTML = (box.id === 'sessionLine' ? '' : cardTitle('US market · 23/5', 'HOUR', 'Hours')) + '<div class="phaseBody"></div>';
    $('.phaseBody', box).innerHTML = `<div class="phase"><span><strong>${phase}</strong> · ${clock(now, true)} ET</span><span>${next} ${clock(end, index < 0)} · in ${span_(end - now)}</span></div>
      ${line}<small class="dim">${summary} · ${nyse.sources[s.date.slice(0, 4)] === 'calculated' ? 'Estimated schedule' : 'Scheduled hours'}</small>`;
  }
  const loadNyse0 = loadNyse;
  loadNyse = async () => { await loadNyse0(); nyseReady = true; paintSession(); };
  setInterval(() => { if (!document.hidden) paintSession(); }, 10000);
  const hours0 = FN.HOUR.run;
  FN.HOUR.run = async (alive, quiet) => {
    await hours0(alive, quiet);
    const top = alive() && view.querySelector('.top');
    if (!top) return;
    nyseReady = true;
    top.insertAdjacentHTML('afterend', `<section id="sessionLine"></section><p class="note"><a href="https://www.nasdaq.com/23-5-trading" target="_blank" rel="noopener noreferrer">US 23/5 schedule</a> in New York time. Overnight starts at 21:00 before a trading day, pre-market at 04:00, regular trading at 09:30 and after hours at the close, with a break from 20:00 to 21:00. Holidays and early closes follow the NYSE calendar. Your venue or broker may differ.</p>`);
    paintSession();
  };

  // ---------- the page. A slow or missing feed only affects its own section.
  async function portfolioCard(get, alive) {
    const { rows, example } = await get('portfolio');
    const box = alive() && onHome('balance');
    if (!box) return;
    const s = folioSum(rows), none = s.missing === rows.length;
    box.innerHTML = `<button data-fn="PORT"><span>${example ? 'Example' : 'Portfolio'} →</span>${rows.length
      ? `<b data-f="hvalue">${none ? '–' : eur(s.value)}</b><span data-f="hday" class="${tone(s.day)}">${none ? 'Unavailable' : `${eurS(s.day)} last session (${pct(s.dayPct)})`}</span>`
      : 'Add holdings or try an example'}</button>${s.missing && rows.length ? `<small class="dim">Partial total · ${s.missing} without a price</small>` : ''}`;
    held = new Set(rows.filter(r => !r.kind).map(r => r.symbol));
    folio = rows;  // live prices keep the two figures moving
    follow(rows.filter(r => r.turbo).map(r => r.turbo.symbol), rows.filter(r => !r.manual).map(r => r.symbol));
  }
  async function moversCard(get, alive) {
    const data = await get('movers');
    if (!alive()) return;
    movers = data;
    if (!data[moverTab]?.rows.length) moverTab = Math.max(0, data.slice(0, 3).findIndex(g => g.rows.length));
    paintMovers();
  }
  async function newsCard(get, alive) {
    const d = await get(newsPath());
    const box = alive() && onHome('headlines');
    if (box) box.innerHTML = cardTitle('Headlines', 'NEWS', 'More news') + (withTicker(d.items).slice(0, 5).map(n => story(n, true)).join('') || '<p class="dim">No headlines right now.</p>');
  }
  const LOAD = { balance: portfolioCard, moves: moversCard, headlines: newsCard };
  const FAILED = {
    balance: '<button data-fn="PORT">Portfolio unavailable →</button>',
    moves: cardTitle('US movers', 'MOV', 'Open') + '<p class="dim">Rankings unavailable. Try again in a minute.</p>',
    headlines: cardTitle('Headlines', 'NEWS', 'Open') + '<p class="dim">Headlines unavailable.</p>',
  };

  window.showHome = async (alive, quiet) => {
    const get = reader(), keys = shown();  // taken before the first pause: see reader()
    if (!quiet && !$('#home')) {
      view.innerHTML = `<div id="home"><div class="cardTitle"><h1>Market overview</h1><button class="linkish" data-set-tab="home">Edit Home</button></div>
        ${keys.map(k => `<section id="home-${k}">${wait('Loading ' + CARDS[k].replace(/^(?!US)./, c => c.toLowerCase()))}</section>`).join('') || '<p>Choose sections in Edit Home.</p>'}</div>`;
      paintQuotes(); paintSession(); connect();
    }
    const done = await Promise.allSettled(keys.filter(k => LOAD[k]).map(k => LOAD[k](get, alive).catch(e => {
      const box = !quiet && alive() && onHome(k);
      if (box) box.innerHTML = FAILED[k];
      throw e;
    })));
    if (!quiet || !alive()) return;
    // The render function marks saved figures as not updated when this throws.
    if (done.some(x => x.status === 'rejected')) throw new Error('Not updated');
    $('.saved', view)?.remove();
  };
  // What must already be saved on the phone to draw the page at once.
  window.homeKept = () => {
    const paths = shown().filter(k => PATHS[k]).map(k => PATHS[k]());
    return paths.length ? paths : null;
  };

  // ---------- the three dots beside a mover: every page of that company
  const sheet = Object.assign(document.createElement('dialog'), { id: 'company' });
  sheet.setAttribute('aria-labelledby', 'companyTitle');
  document.body.append(sheet);
  function showCompany(symbol, name) {
    const pages = arrange(PAGES, prefs.menu).filter(k => FN[k].sym && !prefs.menuOff.includes(k));
    sheet.innerHTML = `<div class="cardTitle"><h1 id="companyTitle">${esc(code(symbol))}<small>${esc(name)}</small></h1><button class="btn" data-shut="1" aria-label="Close">✕</button></div>
      <div class="pageLinks">${pages.map(k => `<button class="btn" data-go="${esc(symbol)} ${k}">${esc(FN[k].name)}</button>`).join('')}</div>`;
    sheet.showModal();
  }
  document.addEventListener('click', e => {
    if (e.target === sheet) return sheet.close();  // a tap outside
    const b = e.target.closest('button');
    if (!b) return;
    if (b.dataset.stock) showCompany(b.dataset.stock, b.dataset.company);
    else if (b.dataset.shut || (b.dataset.go && sheet.contains(b))) sheet.close();
    else if (b.dataset.movers) {
      moverTab = +b.dataset.movers;
      paintMovers();
    }
  });

  // ---------- Customize > Home
  window.homeSettings = () => `<div class="bar"><button class="btn go" data-fn="HOME">View Home</button>${prefs.home === 'HOME' && !prefs.phonePrices
    ? '<span class="dim">Home opens when the app starts.</span>' : '<button class="btn" data-homestart="1">Open Home when the app starts</button>'}</div>
    <h2>Sections</h2><p class="note">Drag them or use the arrows. Hidden sections keep their place.</p>${sorter('home')}`;
  document.addEventListener('click', e => {
    if (!e.target.closest('[data-homestart]')) return;
    prefs.home = 'HOME'; prefs.phonePrices = false;
    savePrefs(); render();
  });
})();
