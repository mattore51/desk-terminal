'use strict';
// Technical indicators for the price chart. Only arithmetic: nothing here touches the page.
// A bar is [time, open, high, low, close, volume, session]. Every line has one value per bar, null before it has enough history.

const sma = (values, n) => {
  let sum = 0, count = 0;
  return values.map((v, i) => {
    if (v != null) { sum += v; count++; }
    if (i >= n && values[i - n] != null) { sum -= values[i - n]; count--; }
    return count === n ? sum / n : null;
  });
};
// Starts from the simple average of the first n values. weight is 2/(n+1), or 1/n for Wilder's smoothing.
const ema = (values, n, weight = 2 / (n + 1)) => {
  let seed = 0, count = 0, last = null;
  return values.map(v => {
    if (v == null) return last;
    if (count < n) { seed += v; count++; if (count === n) last = seed / n; return last; }
    return last = last + (v - last) * weight;
  });
};
const closes = bars => bars.map(b => b[4]);
const bollinger = (bars, { period, dev }) => {
  const c = closes(bars), mid = sma(c, period);
  const spread = mid.map((m, i) => {
    if (m == null) return null;
    let s = 0;
    for (let j = i - period + 1; j <= i; j++) s += (c[j] - m) ** 2;
    return dev * Math.sqrt(s / period);
  });
  return [mid.map((m, i) => m == null ? null : m + spread[i]), mid, mid.map((m, i) => m == null ? null : m - spread[i])];
};
// Starts again at each session. A live candle that has no session yet belongs to the one before it.
const vwap = bars => {
  let session, money = 0, shares = 0;
  return [bars.map(b => {
    if (b[6] != null && b[6] !== session) { session = b[6]; money = shares = 0; }
    money += (b[2] + b[3] + b[4]) / 3 * (b[5] || 0); shares += b[5] || 0;
    return shares ? money / shares : null;
  })];
};
const rsi = (bars, { period }) => {
  const c = closes(bars);
  const up = ema(c.map((v, i) => i ? Math.max(v - c[i - 1], 0) : null), period, 1 / period);
  const down = ema(c.map((v, i) => i ? Math.max(c[i - 1] - v, 0) : null), period, 1 / period);
  return [up.map((u, i) => u == null ? null : u + down[i] ? 100 * u / (u + down[i]) : 50)];
};
const macd = (bars, { fast, slow, signal }) => {
  const c = closes(bars), a = ema(c, fast), b = ema(c, slow);
  const line = c.map((_, i) => a[i] == null || b[i] == null ? null : a[i] - b[i]);
  const sig = ema(line, signal);
  return [line, sig, line.map((v, i) => v == null || sig[i] == null ? null : v - sig[i])];
};

const column = (bars, i) => bars.map(b => b[i]);
const typical = bars => bars.map(b => (b[2] + b[3] + b[4]) / 3);
// The highest or lowest of the last n values.
const extreme = (values, n, pick) => values.map((_, i) => i < n - 1 ? null : pick(...values.slice(i - n + 1, i + 1)));
const highest = (bars, n) => extreme(column(bars, 2), n, Math.max);
const lowest = (bars, n) => extreme(column(bars, 3), n, Math.min);
const middle = (bars, n) => { const l = lowest(bars, n); return highest(bars, n).map((h, i) => h == null ? null : (h + l[i]) / 2); };
const trueRange = bars => bars.map((b, i) => i ? Math.max(b[2] - b[3], Math.abs(b[2] - bars[i - 1][4]), Math.abs(b[3] - bars[i - 1][4])) : b[2] - b[3]);
const atr = (bars, n) => ema(trueRange(bars), n, 1 / n);

const stochastic = (bars, { period, smooth, signal }) => {
  const h = highest(bars, period), l = lowest(bars, period);
  const k = sma(bars.map((b, i) => h[i] == null ? null : h[i] > l[i] ? 100 * (b[4] - l[i]) / (h[i] - l[i]) : 50), smooth);
  return [k, sma(k, signal)];
};
const adx = (bars, { period }) => {
  const moves = bars.map((b, i) => i ? [b[2] - bars[i - 1][2], bars[i - 1][3] - b[3]] : null);
  const smooth = values => ema(values, period, 1 / period);
  const range = smooth(trueRange(bars).map((v, i) => i ? v : null));
  const side = (mine, other) => smooth(moves.map(m => m == null ? null : m[mine] > m[other] && m[mine] > 0 ? m[mine] : 0)).map((v, i) => v == null ? null : range[i] ? 100 * v / range[i] : 0);
  const plus = side(0, 1), minus = side(1, 0);
  return [smooth(plus.map((p, i) => p == null ? null : p + minus[i] ? 100 * Math.abs(p - minus[i]) / (p + minus[i]) : 0)), plus, minus];
};
const obv = bars => {
  let total = 0;
  return [bars.map((b, i) => total += i ? Math.sign(b[4] - bars[i - 1][4]) * (b[5] || 0) : 0)];
};
const cci = (bars, { period }) => {
  const tp = typical(bars), mean = sma(tp, period);
  return [mean.map((m, i) => {
    if (m == null) return null;
    let spread = 0;
    for (let j = i - period + 1; j <= i; j++) spread += Math.abs(tp[j] - m);
    return spread ? (tp[i] - m) / (.015 * spread / period) : 0;
  })];
};
const mfi = (bars, { period }) => {
  const tp = typical(bars);
  // Added up window by window: a running sum would leave crumbs behind over candles without volume.
  return [bars.map((_, i) => {
    if (i < period) return null;
    let up = 0, down = 0;
    for (let j = i - period + 1; j <= i; j++) {
      const flow = tp[j] * (bars[j][5] || 0);
      if (tp[j] > tp[j - 1]) up += flow; else if (tp[j] < tp[j - 1]) down += flow;
    }
    return up + down ? 100 * up / (up + down) : null;
  })];
};
const williams = (bars, { period }) => {
  const h = highest(bars, period), l = lowest(bars, period);
  return [bars.map((b, i) => h[i] == null ? null : h[i] > l[i] ? -100 * (h[i] - b[4]) / (h[i] - l[i]) : -50)];
};
const donchian = (bars, { period }) => [highest(bars, period), middle(bars, period), lowest(bars, period)];
const keltner = (bars, { period, mult, range }) => {
  const mid = ema(closes(bars), period), a = atr(bars, range);
  const band = sign => mid.map((m, i) => m == null || a[i] == null ? null : m + sign * mult * a[i]);
  return [band(1), mid, band(-1)];
};
// The second list says which way each value points: 1 up (the line is under the price), -1 down.
const supertrend = (bars, { period, mult }) => {
  const a = atr(bars, period), line = [], way = [];
  let lower = null, upper = null, trend = -1;
  bars.forEach((b, i) => {
    if (a[i] == null) { line.push(null); way.push(null); return; }
    const centre = (b[2] + b[3]) / 2, low = centre - mult * a[i], high = centre + mult * a[i], before = i ? bars[i - 1][4] : b[4];
    const first = lower == null;
    lower = first || low > lower || before < lower ? low : lower;
    upper = first || high < upper || before > upper ? high : upper;
    if (!first) trend = trend < 0 ? b[4] > upper ? 1 : -1 : b[4] < lower ? -1 : 1;
    line.push(trend > 0 ? lower : upper); way.push(trend);
  });
  return [line, way];
};
// Wilder's stop and reverse.
const sar = (bars, { step, max }) => {
  const out = bars.map(() => null);
  if (bars.length < 2) return [out];
  let up = bars[1][4] >= bars[0][4], stop = up ? bars[0][3] : bars[0][2], far = up ? bars[1][2] : bars[1][3], speed = step;
  out[1] = stop;
  for (let i = 2; i < bars.length; i++) {
    const b = bars[i];
    stop += speed * (far - stop);
    stop = up ? Math.min(stop, bars[i - 1][3], bars[i - 2][3]) : Math.max(stop, bars[i - 1][2], bars[i - 2][2]);
    if (up ? b[3] < stop : b[2] > stop) {  // the price crossed it: it turns to the other side
      up = !up;  // from the furthest price reached, never inside the last two candles
      stop = up ? Math.min(far, bars[i - 1][3], b[3]) : Math.max(far, bars[i - 1][2], b[2]);
      far = up ? b[2] : b[3]; speed = step;
    } else if (up ? b[2] > far : b[3] < far) {
      far = up ? b[2] : b[3]; speed = Math.min(max, speed + step);
    }
    out[i] = stop;
  }
  return [out];
};
// Conversion, base, the two leading spans (drawn ahead of the price) and the lagging line (drawn behind).
const ichimoku = (bars, { conversion, base, span, shift }) => {
  const c = middle(bars, conversion), b = middle(bars, base), move = shift - 1;
  const ahead = values => Array(move).fill(null).concat(values);
  return [c, b, ahead(c.map((v, i) => v == null || b[i] == null ? null : (v + b[i]) / 2)), ahead(middle(bars, span)), bars.map((_, i) => bars[i + move]?.[4] ?? null)];
};

// The times of the candles that have not happened yet, for what is drawn ahead of the price.
const futureTimes = (bars, count, { intraday, step, size }) => {
  const last = bars.at(-1)[0];
  if (intraday) return Array.from({ length: count }, (_, i) => last + step * (i + 1));
  const weekend = d => d.getUTCDay() % 6 === 0, everyDay = bars.slice(-30).some(b => weekend(new Date(b[0])));
  const day = new Date(last), out = [];
  while (out.length < count) {
    if (size === '1mo') day.setUTCMonth(day.getUTCMonth() + 1, 1);
    else day.setUTCDate(day.getUTCDate() + (size === '1w' ? 7 : 1));
    if (size !== '1d' || everyDay || !weekend(day)) out.push(day.toISOString().slice(0, 10));
  }
  return out;
};

// fields: [key, label, standard value, lowest, highest, step]. colors: [key, label, standard colour].
// lines: what is drawn, in the order calc returns it: the colour key, and 'dashed', 'dots' or 'bars'.
const one = color => [['color', 'Colour', color]];
const channel = [['color'], ['color', 'dashed'], ['color']];
const period = (standard, max = 500) => ['period', 'Period', standard, 2, max, 1];
const INDICATORS = {
  sma: { name: 'Moving average (SMA)', short: 'SMA', colors: one('#7ab8ff'), fields: [period(20)], calc: (bars, p) => [sma(closes(bars), p.period)] },
  ema: { name: 'Exponential average (EMA)', short: 'EMA', colors: one('#ffd166'), fields: [period(20)], calc: (bars, p) => [ema(closes(bars), p.period)] },
  bb: { name: 'Bollinger Bands', short: 'BB', colors: one('#5fd3c6'), lines: channel, fields: [period(20), ['dev', 'Deviations', 2, .5, 5, .5]], calc: bollinger },
  donchian: { name: 'Donchian Channels', short: 'DC', colors: one('#8cc8ff'), lines: channel, fields: [period(20)], calc: donchian },
  keltner: { name: 'Keltner Channels', short: 'KC', colors: one('#d8a0ff'), lines: channel, fields: [period(20), ['mult', 'Multiplier', 2, .5, 10, .5], ['range', 'Range period', 10, 2, 200, 1]], calc: keltner },
  supertrend: { name: 'Supertrend', short: 'ST', colors: [['color', 'Rising', '#3ecf7a'], ['color2', 'Falling', '#ff6257']], fields: [period(10, 200), ['mult', 'Multiplier', 3, .5, 20, .5]], calc: supertrend, turns: true },
  sar: { name: 'Parabolic SAR', short: 'SAR', colors: one('#f4e04d'), lines: [['color', 'dots']], fields: [['step', 'Step', .02, .001, .2, .001], ['max', 'Maximum', .2, .01, 1, .01]], calc: sar },
  ichimoku: { name: 'Ichimoku Cloud', short: 'Ichimoku', colors: [['color', 'Conversion', '#4dd8d8'], ['color2', 'Base', '#ff8fc7'], ['color3', 'Span A', '#3ecf7a'], ['color4', 'Span B', '#ff6257'], ['color5', 'Lagging', '#c792ea']], lines: [['color'], ['color2'], ['color3'], ['color4'], ['color5', 'dashed']], fields: [['conversion', 'Conversion', 9, 2, 200, 1], ['base', 'Base', 26, 2, 200, 1], ['span', 'Span B', 52, 2, 400, 1], ['shift', 'Shift', 26, 2, 100, 1]], calc: ichimoku, ahead: x => x.shift - 1 },
  vwap: { name: 'VWAP (minute and hour candles)', short: 'VWAP', colors: one('#ff8fab'), fields: [], calc: vwap, intradayOnly: true },
  volume: { name: 'Volume', short: 'Volume', fields: [], single: true },
  rsi: { name: 'RSI', short: 'RSI', colors: one('#c792ea'), pane: true, fields: [period(14, 100), ['upper', 'Upper line', 70, 50, 99, 1], ['lower', 'Lower line', 30, 1, 50, 1]], guides: x => [x.upper, x.lower], calc: rsi },
  macd: { name: 'MACD', short: 'MACD', colors: [['color', 'MACD line', '#7ab8ff'], ['color2', 'Signal line', '#ffa028']], lines: [['color'], ['color2'], [null, 'bars']], pane: true, fields: [['fast', 'Fast', 12, 2, 200, 1], ['slow', 'Slow', 26, 3, 400, 1], ['signal', 'Signal', 9, 2, 100, 1]], calc: macd },
  stoch: { name: 'Stochastic', short: 'Stoch', colors: [['color', '%K line', '#7ab8ff'], ['color2', '%D line', '#ffa028']], lines: [['color'], ['color2']], pane: true, fields: [period(14, 200), ['smooth', 'Smoothing', 3, 1, 50, 1], ['signal', '%D', 3, 1, 50, 1]], guides: () => [80, 20], calc: stochastic },
  atr: { name: 'Average True Range (ATR)', short: 'ATR', colors: one('#ffbd66'), pane: true, fields: [period(14, 200)], calc: (bars, p) => [atr(bars, p.period)] },
  adx: { name: 'ADX and DI', short: 'ADX', colors: [['color', 'ADX', '#f4e04d'], ['color2', '+DI', '#3ecf7a'], ['color3', '-DI', '#ff6257']], lines: [['color'], ['color2'], ['color3']], pane: true, fields: [period(14, 100)], calc: adx },
  obv: { name: 'On Balance Volume (OBV)', short: 'OBV', colors: one('#4dd8d8'), pane: true, fields: [], calc: obv, volumes: true },
  cci: { name: 'Commodity Channel Index (CCI)', short: 'CCI', colors: one('#8cc8ff'), pane: true, fields: [period(20, 200)], guides: () => [100, -100], calc: cci },
  mfi: { name: 'Money Flow Index (MFI)', short: 'MFI', colors: one('#5fd9c5'), pane: true, fields: [period(14, 100)], guides: () => [80, 20], calc: mfi },
  willr: { name: 'Williams %R', short: '%R', colors: one('#ff8fc7'), pane: true, fields: [period(14, 200)], guides: () => [-20, -80], calc: williams },
};

// The chart as it always was: volume, and two averages on candles of one day or longer.
const STANDARD_INDICATORS = [
  { t: 'volume' },
  { t: 'sma', period: 50, color: '#7ab8ff', width: 1, long: true },
  { t: 'sma', period: 200, color: '#c792ea', width: 1, long: true },
];

// Makes a saved or edited list safe to draw.
function cleanIndicators(list) {
  const out = [];
  for (const x of list) {
    const kind = x && Object.hasOwn(INDICATORS, x.t) ? INDICATORS[x.t] : null;
    if (!kind || out.length >= 24 || kind.single && out.some(y => y.t === x.t)) continue;
    const item = { t: x.t };
    for (const [key, , standard, min, max, step] of kind.fields) {
      const n = Number(x[key] ?? standard), safe = Number.isFinite(n) && x[key] !== '' ? Math.min(max, Math.max(min, n)) : standard;
      item[key] = step === 1 ? Math.round(safe) : safe;
    }
    for (const [key, , standard] of kind.colors || []) item[key] = /^#[0-9a-f]{6}$/i.test(x[key]) ? x[key] : standard;
    if (kind.colors) item.width = [1, 2, 3, 4].includes(Number(x.width)) ? Number(x.width) : 1;
    if (x.long && !kind.intradayOnly && x.t !== 'volume') item.long = true;
    out.push(item);
  }
  return out;
}
const indicatorLabel = x => {
  const k = INDICATORS[x.t], values = k.fields.filter(f => !['upper', 'lower'].includes(f[0])).map(f => x[f[0]]);
  return [k.short, values.join(' ')].filter(Boolean).join(' ');
};
const indicatorShows = (x, intraday) => intraday ? !x.long : !INDICATORS[x.t].intradayOnly;

if (typeof module !== 'undefined') module.exports = { INDICATORS, STANDARD_INDICATORS, cleanIndicators, indicatorLabel, indicatorShows, futureTimes, sma, ema };
