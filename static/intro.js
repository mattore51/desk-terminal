'use strict';
// The welcome screen opens onto the terminal: a curtain in the desktop window, which asks for it (app.py),
// armour plates (armor.js) in the Android app, once each time it starts.
(() => {
  const query = new URLSearchParams(location.search);
  const phone = !query.has('intro') && 'DeskAndroid' in window && !sessionStorage.getItem('intro');
  if (!query.has('intro') && !phone) return;
  if (phone) sessionStorage.setItem('intro', 'done');
  else history.replaceState(null, '', location.pathname + location.hash); // a reload does not replay it
  if (matchMedia('(prefers-reduced-motion: reduce)').matches) return;

  const host = document.createElement('div');
  const held = new Map();
  let raf, limit;
  const finish = () => {
    cancelAnimationFrame(raf);
    clearTimeout(limit);
    host.remove();
    removeEventListener('keydown', skip, true);
    removeEventListener('resize', resized);
    window.introRelease();
    window.introHold = null;
  };
  // app.js hands over the sweep of each region until the curtain lets it be seen.
  window.introHold = held;
  window.introRelease = () => {
    window.introHold = null;
    for (const replay of held.values()) replay();
    held.clear();
  };
  const skip = e => { e.preventDefault(); e.stopPropagation(); finish(); };
  // A phone's height moves by itself (system bars, keyboard); only a new width spoils the picture.
  const wide = innerWidth, resized = () => { if (!phone || innerWidth !== wide) finish(); };

  // Read at once: the first frame must already be the welcome screen.
  const read = path => {
    const request = new XMLHttpRequest();
    request.open('GET', path, false);
    request.setRequestHeader('X-Desk', '1');
    request.send();
    if (request.status !== 200) throw new Error('no welcome screen');
    return request.responseText;
  };

  try {
    const page = new DOMParser().parseFromString(read('welcome.html'), 'text/html');
    const root = host.attachShadow({ mode: 'open' });
    host.style.cssText = 'all:initial;position:fixed;inset:0;z-index:2147483647';
    const style = document.createElement('style');
    style.textContent = page.querySelector('style').textContent.replace(/^body\{/m, '.panel{position:absolute;top:0;width:100vw;') + `
      .wall{position:absolute;inset:0;background:#000}
      .dim{position:absolute;inset:0;background:#000;opacity:.3}
      .stage{position:absolute;inset:0;overflow:hidden;perspective:1400px}
      .strip{position:absolute;top:0;height:100%;overflow:hidden;will-change:transform,filter}
      .edge{position:absolute;top:0;width:2px;height:100%;background:linear-gradient(#fff3c4,#ffce51 40%,#8a5c08);box-shadow:0 0 12px #ffce51aa;transform-origin:top;opacity:0}
      .shade{position:absolute;inset:0;background:linear-gradient(90deg,#000c,transparent 30%,#ffce5122 55%,#000a);opacity:0}`;

    const panel = document.createElement('div');
    panel.className = 'panel';
    for (const node of page.body.children) if (node.tagName !== 'SCRIPT') panel.append(document.importNode(node, true));
    // The desktop window passes the greeting in the address; the phone asks for the saved choice.
    const saved = phone ? JSON.parse(read('/api/ui')).prefs : null;
    const greeting = phone ? saved.greeting || 'Welcome' : query.get('greeting');
    const name = phone ? saved.trader || 'Trader' : query.get('name');
    if (greeting && name) {
      const strong = document.createElement('strong');
      strong.textContent = name;
      panel.querySelector('h1').replaceChildren(greeting + ' ', strong);
    }
    // bars: kept identical in intro.js, so the curtain starts from the same picture.
    const bank=panel.querySelector('.bars');
    let seed=7;
    const random=()=>(seed=seed*16807%2147483647)/2147483647;
    for(let i=0;i<100;i++){
      const bar=document.createElement('span');
      const peak=31+26*Math.abs(Math.cos(i*.066))+14*Math.sin(i*.22)+22*random();
      const time=1.05+random()*1.85,shift=random()*6+Date.now()/1000%3600;
      bar.style.cssText='height:'+peak+'%;animation-duration:'+time+'s;animation-delay:-'+shift+'s';
      bank.append(bar);
    }
    // end of bars
    for(const teeth of [12,9]){
      let shape='';
      for(let i=0;i<teeth;i++)shape+='<rect x="17.5" y="0" width="5" height="8" rx="1" transform="rotate('+i*360/teeth+' 20 20)"/>';
      panel.querySelector('.gears').insertAdjacentHTML('beforeend','<svg viewBox="0 0 40 40" fill="currentColor">'+shape+'<circle cx="20" cy="20" r="11.5" stroke="currentColor" stroke-width="9" fill="none"/></svg>');
    }

    const make = className => Object.assign(document.createElement('div'), { className });
    const wall = make('wall'), dim = make('dim'), stage = make('stage');
    stage.append(panel);
    root.append(style, wall, dim, stage);
    document.body.append(host);

    const width = innerWidth, count = innerHeight > width ? 8 : 16, w = width / count;
    let strips = [];
    const cutUp = () => {
      const spans = [...panel.querySelector('.bars').children];
      const boxes = spans.map(s => [s.offsetLeft, s.offsetLeft + s.offsetWidth]);
      strips = Array.from({ length: count }, (_, i) => {
        const side = i < count / 2 ? -1 : 1, rank = side < 0 ? count / 2 - 1 - i : i - count / 2;
        const el = make('strip'), shade = make('shade'), edge = make('edge'), back = make('edge');
        el.style.cssText = `left:${i * w}px;width:${w + .6}px;z-index:${count - rank}`;
        const copy = panel.cloneNode(true);
        copy.style.left = -i * w + 'px';
        // Only the bars inside this strip are painted: 100 in all, not 100 per strip.
        [...copy.querySelector('.bars').children].forEach((bar, n) => {
          if (boxes[n][1] < i * w || boxes[n][0] > (i + 1) * w) { bar.style.visibility = 'hidden'; bar.style.animation = 'none'; }
        });
        edge.style[side < 0 ? 'right' : 'left'] = '0';
        back.style[side < 0 ? 'left' : 'right'] = '0';
        el.append(copy, shade, edge, back);
        stage.append(el);
        return { el, shade, edge, back, side, rank };
      });
      panel.remove();
      wall.remove();
    };

    const plates = phone ? window.armor(root, panel) : null;
    const CUT = plates ? plates.cutAt : 0.9, OPEN = 3.5, STEP = 0.07, END = plates ? plates.end : CUT + OPEN + 7 * STEP;
    const clamp = x => Math.min(1, Math.max(0, x));
    const soft = x => x * x * (3 - 2 * x);
    const draw = t => {
      for (const s of strips) {
        const cut = soft(clamp((t - s.rank * .05) / (CUT * .75)));
        const p = clamp((t - CUT - s.rank * STEP) / OPEN), move = (1 - Math.cos(Math.PI * p)) / 2;
        const turn = soft(clamp((t - CUT - s.rank * .035) / 1.3));
        const x = s.side * ((width / 2 + 1.2 * w) * move + s.rank * .45 * w * soft(clamp((t - CUT) / 1.6)));
        s.el.style.transform = `translateX(${x}px) translateZ(${60 * turn}px) rotateY(${-s.side * 55 * turn}deg)`;
        s.el.style.filter = turn ? `blur(${4 * turn}px)` : 'none';
        s.el.style.visibility = p >= 1 ? 'hidden' : 'visible';
        for (const line of [s.edge, s.back]) {
          line.style.transform = `scaleY(${cut})`;
          line.style.opacity = cut ? (line === s.back ? .55 : 1) : 0;
        }
        s.shade.style.opacity = turn;
      }
      dim.style.opacity = .3 * (1 - soft(clamp((t - CUT) / (OPEN + .5))));
    };

    // Hold the welcome screen until the first prices are on the page, then open.
    const shown = performance.now();
    let start;
    const tick = now => {
      const t = start === undefined ? 0 : (now - start) / 1000;
      if (start === undefined) {
        const age = now - shown;
        const ready = document.readyState === 'complete' && !document.querySelector('#board .wait');
        if ((age > 1200 && ready) || age > 6000) {
          start = now;
          if (plates) { plates.cut(); stage.remove(); wall.remove(); dim.remove(); } else cutUp();
        }
      } else {
        if (plates) plates.draw(t); else draw(t);
        if (window.introHold && t > CUT + .7) window.introRelease();
        if (t >= END) return finish();
      }
      raf = requestAnimationFrame(tick);
    };
    addEventListener('keydown', skip, true);
    addEventListener('resize', resized);
    host.addEventListener('pointerdown', finish);
    limit = setTimeout(finish, 15000); // the terminal is never left covered
    raf = requestAnimationFrame(tick);
  } catch (e) {
    console.error(e);
    finish();
  }
})();
