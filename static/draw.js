'use strict';
// Ruler, trend lines and boxes on the price chart, and a smoother mouse wheel.
// A point of a drawing is [seconds since 1970, price], so it stays in place when the period or the candle changes.

const DRAW_TOOLS = { ruler: 'Ruler', line: 'Line', rect: 'Box' };
const drawStyle = { line: { color: '#5cb3ff', opacity: 1 }, rect: { color: '#5cb3ff', opacity: .2 } };
try { Object.assign(drawStyle, JSON.parse(localStorage.getItem('desk.drawStyle'))); } catch { /* keep the standard */ }
let drawOpen = false, drawKeys = null;

// ---------- where a time is on screen, and back
// `times` are the candle times in seconds, `xs` their horizontal positions, both in order.
function lastAtOrBefore(list, v) {
  let lo = 0, hi = list.length;
  while (lo < hi) { const m = (lo + hi) >> 1; if (list[m] <= v) lo = m + 1; else hi = m; }
  return lo - 1;
}
function timeToX(t, times, xs, step, spacing) {
  const i = lastAtOrBefore(times, t), n = times.length - 1;
  if (i < 0) return xs[0] - (times[0] - t) / step * spacing;
  if (i >= n) return xs[n] + (t - times[n]) / step * spacing;
  return xs[i] + (t - times[i]) / (times[i + 1] - times[i]) * (xs[i + 1] - xs[i]);
}
// A new point always sits on a candle, or on an empty slot before the first or after the last one.
function xToTime(x, times, xs, step, spacing) {
  const n = times.length - 1;
  if (x <= xs[0]) return times[0] + Math.round((x - xs[0]) / spacing) * step;
  if (x >= xs[n]) return times[n] + Math.round((x - xs[n]) / spacing) * step;
  const i = lastAtOrBefore(xs, x);
  return x - xs[i] < xs[i + 1] - x ? times[i] : times[i + 1];
}
function spanText(seconds) {
  const s = Math.abs(Math.round(seconds)), d = Math.floor(s / 86400), h = Math.floor(s % 86400 / 3600), m = Math.floor(s % 3600 / 60);
  return d ? `${d}d${h ? ` ${h}h` : ''}` : h ? `${h}h${m ? ` ${m}m` : ''}` : `${m}m`;
}
function measure(a, b, bars) {
  const diff = b[1] - a[1], sign = diff > 0 ? '+' : diff < 0 ? '−' : '', size = Math.abs(diff);
  const places = Math.abs(a[1]) < 1 ? 4 : Math.abs(a[1]) < 10 ? 3 : 2;
  return { up: diff >= 0, price: `${sign}${size.toFixed(places)} (${sign}${(a[1] ? size / Math.abs(a[1]) * 100 : 0).toFixed(2)}%)`,
    time: `${bars} ${Math.abs(bars) === 1 ? 'bar' : 'bars'}, ${spanText(b[0] - a[0])}` };
}
function nearSegment(p, a, b) {
  const dx = b.x - a.x, dy = b.y - a.y, len = dx * dx + dy * dy;
  const k = len ? Math.max(0, Math.min(1, ((p.x - a.x) * dx + (p.y - a.y) * dy) / len)) : 0;
  return Math.hypot(p.x - a.x - k * dx, p.y - a.y - k * dy);
}
// What a press at `p` takes hold of: an end (0 or 1, corners 2 and 3 of a box), the whole shape ('all') or nothing.
function grab(type, a, b, p, reach, selected) {
  const ends = type === 'rect' ? [a, b, { x: a.x, y: b.y }, { x: b.x, y: a.y }] : [a, b];
  if (selected) { const i = ends.findIndex(e => Math.hypot(p.x - e.x, p.y - e.y) <= reach); if (i >= 0) return i; }
  if (type === 'line') return nearSegment(p, a, b) <= reach ? 'all' : null;
  const [c, d] = [ends[2], ends[3]];
  if ([[a, c], [c, b], [b, d], [d, a]].some(([m, n]) => nearSegment(p, m, n) <= reach)) return 'all';
  // The inside of a box moves it only once it is chosen, so that the chart can still be dragged through it.
  return selected && p.x >= Math.min(a.x, b.x) && p.x <= Math.max(a.x, b.x) && p.y >= Math.min(a.y, b.y) && p.y <= Math.max(a.y, b.y) ? 'all' : null;
}

// ---------- the mouse wheel glides instead of jumping
function smoothWheel(chart, box, signal) {
  if (matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  const scale = chart.timeScale();
  let goal = null, frame = 0;
  const step = () => {
    frame = 0;
    const now = scale.getVisibleLogicalRange();
    if (!now || !goal || !box.isConnected) return void (goal = null);
    const from = now.from + (goal.from - now.from) * .28, to = now.to + (goal.to - now.to) * .28;
    const done = Math.abs(goal.from - from) + Math.abs(goal.to - to) < (goal.to - goal.from) * .002;
    scale.setVisibleLogicalRange(done ? goal : { from, to });
    if (done) goal = null; else frame = requestAnimationFrame(step);
  };
  box.addEventListener('wheel', e => {
    const x = e.clientX - box.getBoundingClientRect().left, width = scale.width();
    const now = goal || scale.getVisibleLogicalRange();
    if (!now || x > width || e.target.closest('.drawBar')) return;  // the price column keeps its own wheel
    e.preventDefault(); e.stopPropagation();
    const unit = e.deltaMode === 1 ? 33 : e.deltaMode === 2 ? width : 1;
    const span = now.to - now.from, dx = e.deltaX * unit, dy = e.deltaY * unit;
    if (Math.abs(dx) > Math.abs(dy)) { const by = dx / width * span; goal = { from: now.from + by, to: now.to + by }; }
    else {
      const next = Math.max(10, Math.min(span * Math.exp(Math.max(-240, Math.min(240, dy)) * .0016), width * 2));
      const anchor = now.from + span * x / width, from = anchor - (anchor - now.from) * next / span;
      goal = { from, to: from + next };
    }
    frame ||= requestAnimationFrame(step);
  }, { passive: false, capture: true, signal });
  box.addEventListener('pointerdown', () => { goal = null; }, { capture: true, signal });
  signal?.addEventListener('abort', () => { cancelAnimationFrame(frame); goal = null; });
}

// ---------- drawings
// `intraday`, `offset` and `step` (of minute and hour candles) come from the chart data; `load` and `save` keep the drawings of this symbol.
function drawLayer({ chart, series, box, intraday, offset, step, load, save }) {
  const scale = chart.timeScale(), stop = new AbortController(), { signal } = stop;
  smoothWheel(chart, box, signal);
  let shapes = [], selected = null, tool = null, draft = null, ruler = null, drag = null, mine = false, repaint = () => {};
  let changed = false, saving = 0;
  const seconds = t => typeof t === 'number' ? t - offset : typeof t === 'string' ? Date.parse(t) / 1000 : Date.UTC(t.year, t.month - 1, t.day) / 1000;
  const geometry = () => {
    const bars = series.data();
    if (!bars.length) return null;
    const times = bars.map(b => seconds(b.time)), n = times.length - 1;
    // An empty slot after the last daily, weekly or monthly candle lasts as long as a slot does on average, closed days included.
    return { times, xs: bars.map(b => scale.timeToCoordinate(b.time)), spacing: scale.options().barSpacing, step: intraday ? step : n ? (times[n] - times[0]) / n : 86400 };
  };
  const toXY = ([t, price], g) => ({ x: timeToX(t, g.times, g.xs, g.step, g.spacing), y: series.priceToCoordinate(price) });
  const toPoint = (p, g) => [xToTime(p.x, g.times, g.xs, g.step, g.spacing), series.coordinateToPrice(p.y)];
  const barsBetween = (a, b, g) => Math.round((timeToX(b[0], g.times, g.xs, g.step, g.spacing) - timeToX(a[0], g.times, g.xs, g.step, g.spacing)) / g.spacing);

  function paintShape(ctx, s, g, chosen) {
    const a = toXY(s.a, g), b = toXY(s.b, g);
    ctx.save();
    ctx.strokeStyle = ctx.fillStyle = s.color;
    ctx.lineWidth = 2;
    if (s.type === 'rect') {
      ctx.globalAlpha = s.opacity;
      ctx.fillRect(Math.min(a.x, b.x), Math.min(a.y, b.y), Math.abs(b.x - a.x), Math.abs(b.y - a.y));
      ctx.globalAlpha = Math.max(s.opacity, .6); ctx.lineWidth = 1;
      ctx.strokeRect(Math.min(a.x, b.x), Math.min(a.y, b.y), Math.abs(b.x - a.x), Math.abs(b.y - a.y));
    } else {
      ctx.globalAlpha = s.opacity;
      ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.lineTo(b.x, b.y); ctx.stroke();
    }
    if (chosen) {
      ctx.globalAlpha = 1; ctx.fillStyle = '#0a0e16'; ctx.lineWidth = 2;
      for (const p of s.type === 'rect' ? [a, b, { x: a.x, y: b.y }, { x: b.x, y: a.y }] : [a, b]) { ctx.beginPath(); ctx.arc(p.x, p.y, 5, 0, 7); ctx.fill(); ctx.stroke(); }
    }
    ctx.restore();
  }
  function paintRuler(ctx, r, g, size) {
    const a = toXY(r.a, g), b = toXY(r.b, g), m = measure(r.a, r.b, barsBetween(r.a, r.b, g)), color = m.up ? '#3b82f6' : '#ef4444';
    ctx.save();
    ctx.fillStyle = ctx.strokeStyle = color; ctx.lineWidth = 1.5;
    ctx.globalAlpha = .2; ctx.fillRect(Math.min(a.x, b.x), Math.min(a.y, b.y), Math.abs(b.x - a.x), Math.abs(b.y - a.y));
    ctx.globalAlpha = 1;
    const arrow = (x1, y1, x2, y2) => {
      const at = Math.atan2(y2 - y1, x2 - x1);
      ctx.beginPath(); ctx.moveTo(x1, y1); ctx.lineTo(x2, y2);
      if (Math.hypot(x2 - x1, y2 - y1) > 8) for (const turn of [2.6, -2.6]) { ctx.moveTo(x2, y2); ctx.lineTo(x2 + 7 * Math.cos(at + turn), y2 + 7 * Math.sin(at + turn)); }
      ctx.stroke();
    };
    arrow((a.x + b.x) / 2, a.y, (a.x + b.x) / 2, b.y);
    arrow(a.x, (a.y + b.y) / 2, b.x, (a.y + b.y) / 2);
    ctx.font = '13px Plex, sans-serif'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    const w = Math.max(ctx.measureText(m.price).width, ctx.measureText(m.time).width) + 18, h = 42;
    const x = Math.max(2, Math.min((a.x + b.x) / 2 - w / 2, size.width - w - 2));
    let y = m.up ? Math.min(a.y, b.y) - h - 8 : Math.max(a.y, b.y) + 8;
    y = Math.max(2, Math.min(y, size.height - h - 2));
    ctx.beginPath(); ctx.roundRect(x, y, w, h, 4); ctx.fill();
    ctx.fillStyle = '#fff'; ctx.fillText(m.price, x + w / 2, y + 13); ctx.fillText(m.time, x + w / 2, y + 30);
    ctx.restore();
  }
  const view = {
    zOrder: () => 'top',
    renderer: () => ({ draw: target => target.useMediaCoordinateSpace(({ context, mediaSize }) => {
      const g = geometry(); if (!g) return;
      for (const s of shapes) paintShape(context, s, g, s === selected);
      if (draft) paintShape(context, draft, g, false);
      if (ruler) paintRuler(context, ruler, g, mediaSize);
    }) }),
  };
  series.attachPrimitive({ attached: p => { repaint = p.requestUpdate; }, paneViews: () => [view] });

  const bar = document.createElement('div');
  bar.className = 'drawBar';
  box.append(bar);
  const active = () => selected || drawStyle[tool === 'rect' ? 'rect' : 'line'];
  function paintBar() {
    const style = active(), styled = selected || tool === 'line' || tool === 'rect';
    bar.innerHTML = `<button type="button" data-draw="open" aria-expanded="${drawOpen}">Draw ${drawOpen ? '◂' : '▸'}</button>` + (drawOpen ?
      Object.entries(DRAW_TOOLS).map(([k, n]) => `<button type="button" data-draw="${k}" aria-pressed="${tool === k}">${n}</button>`).join('')
      + (styled ? `<label>Colour<input type="color" data-drawstyle="color" value="${style.color}"></label><label>Opacity<input type="range" data-drawstyle="opacity" min="5" max="100" step="5" value="${Math.round(style.opacity * 100)}"></label>` : '')
      + (selected ? '<button type="button" data-draw="delete">Delete</button>' : '')
      + (shapes.length ? '<button type="button" data-draw="clear">Clear all</button>' : '') : '');
    box.classList.toggle('drawing', !!tool);
  }
  const keep = () => { changed = true; clearTimeout(saving); saving = setTimeout(() => save(shapes), 500); };
  const choose = s => { if (selected !== s) { selected = s; paintBar(); } repaint(); };
  const pick = next => { tool = next; draft = null; ruler = null; selected = null; paintBar(); repaint(); };
  const remove = () => { if (!selected) return; shapes = shapes.filter(s => s !== selected); selected = null; keep(); paintBar(); repaint(); };

  let armed = false;  // "Clear all" asks to be pressed twice
  bar.addEventListener('click', e => {
    const b = e.target.closest('[data-draw]'); if (!b) return;
    const what = b.dataset.draw;
    if (what === 'open') { drawOpen = !drawOpen; pick(null); }
    else if (what === 'delete') remove();
    else if (what === 'clear') {
      if (!armed) { armed = true; b.textContent = 'Press again to clear'; setTimeout(() => { armed = false; paintBar(); }, 3000); return; }
      armed = false; shapes = []; keep(); pick(null);
    } else pick(tool === what ? null : what);
  });
  bar.addEventListener('input', e => {
    const key = e.target.dataset.drawstyle; if (!key) return;
    const value = key === 'opacity' ? e.target.value / 100 : e.target.value;
    const type = selected ? selected.type : tool === 'rect' ? 'rect' : 'line';
    drawStyle[type] = { ...drawStyle[type], [key]: value };
    try { localStorage.setItem('desk.drawStyle', JSON.stringify(drawStyle)); } catch { /* private window */ }
    if (selected) { selected[key] = value; keep(); }
    repaint();
  });

  // Presses that draw, measure or move a shape are kept from the chart, so it does not scroll under them.
  const at = e => { const r = box.getBoundingClientRect(); return { x: e.clientX - r.left, y: e.clientY - r.top }; };
  const inside = p => { const pane = chart.paneSize(0); return p.x >= 0 && p.x <= pane.width && p.y >= 0 && p.y <= pane.height; };
  box.addEventListener('pointerdown', e => {
    mine = false;
    if (e.button || e.target.closest('.drawBar')) return;
    const p = at(e), g = geometry();
    if (!g || !inside(p)) return;
    if (draft || ruler?.live) { mine = true; finish(p, g); return; }
    if (ruler) { ruler = null; repaint(); }
    const kind = tool || (e.shiftKey ? 'ruler' : null);
    if (kind) {
      mine = true;
      const point = toPoint(p, g);
      if (kind === 'ruler') ruler = { a: point, b: point, live: true, from: p };
      else draft = { id: Date.now().toString(36), type: kind, a: point, b: point, ...drawStyle[kind], from: p };
      selected = null;
    } else {
      const reach = e.pointerType === 'touch' ? 18 : 8;
      for (const s of [...shapes].reverse()) {
        const part = grab(s.type, toXY(s.a, g), toXY(s.b, g), p, reach, s === selected);
        if (part === null) continue;
        mine = true; drag = { s, part, from: p, a: toXY(s.a, g), b: toXY(s.b, g), moved: false };
        choose(s);
        break;
      }
      if (!mine && selected) choose(null);
    }
    if (mine) { box.setPointerCapture(e.pointerId); repaint(); }
  }, { capture: true, signal });
  function finish(p, g) {
    if (ruler?.live) { ruler.b = toPoint(p, g); ruler.live = false; }
    else if (draft) {
      const { from, ...shape } = draft;
      shape.b = toPoint(p, g);
      shapes.push(shape); selected = shape; draft = null; keep();
    }
    tool = null; paintBar(); repaint();
  }
  box.addEventListener('pointermove', e => {
    const g = geometry(); if (!g) return;
    const p = at(e);
    if (draft) draft.b = toPoint(p, g);
    else if (ruler?.live) ruler.b = toPoint(p, g);
    else if (drag) {
      const dx = p.x - drag.from.x, dy = p.y - drag.from.y;
      if (!drag.moved && Math.hypot(dx, dy) < 3) return;
      drag.moved = true;
      const { s, part, a, b } = drag, move = q => toPoint({ x: q.x + dx, y: q.y + dy }, g);
      if (part === 'all') { s.a = move(a); s.b = move(b); }
      else {
        const end = toPoint(p, g);
        if (part === 0) s.a = end; else if (part === 1) s.b = end;
        else if (part === 2) { s.a = [end[0], s.a[1]]; s.b = [s.b[0], end[1]]; }
        else { s.b = [end[0], s.b[1]]; s.a = [s.a[0], end[1]]; }
      }
    } else return;
    repaint();
  }, { signal });
  const release = e => {
    const g = geometry(), start = draft?.from || (ruler?.live ? ruler.from : null);
    // Drag and release finishes at once; a plain click waits for the second point.
    if (g && start) { const p = at(e); if (Math.hypot(p.x - start.x, p.y - start.y) > 8) finish(p, g); }
    if (drag?.moved) keep();
    drag = null;
  };
  box.addEventListener('pointerup', release, { signal });
  box.addEventListener('pointercancel', () => { drag = null; draft = null; ruler = null; repaint(); }, { signal });
  for (const name of ['mousedown', 'touchstart']) box.addEventListener(name, e => { if (mine) { e.stopPropagation(); e.preventDefault(); } }, { capture: true, passive: false, signal });
  box.addEventListener('touchmove', e => { if (mine) e.preventDefault(); }, { capture: true, passive: false, signal });

  drawKeys = e => {
    if (!box.isConnected || /INPUT|TEXTAREA|SELECT/.test(document.activeElement?.tagName)) return;
    if (e.key === 'Escape' && (tool || draft || ruler || selected)) pick(null);
    else if ((e.key === 'Delete' || e.key === 'Backspace') && selected) { e.preventDefault(); remove(); }
  };
  paintBar();
  load().then(list => {
    if (changed) { shapes = [...list, ...shapes]; keep(); }  // drawn before the saved ones arrived
    else shapes = list;
    paintBar(); repaint();
  }, () => {});
  // Call before the chart or its candles are taken away.
  return () => {
    stop.abort(); drawKeys = null; box.classList.remove('drawing'); bar.remove();
    if (changed) { clearTimeout(saving); save(shapes); }
  };
}
if (typeof document !== 'undefined') document.addEventListener('keydown', e => drawKeys?.(e));
