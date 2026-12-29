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

// fields: [key, label, standard value, lowest, highest, step]
const INDICATORS = {
  sma: { name: 'Moving average (SMA)', short: 'SMA', color: '#7ab8ff', fields: [['period', 'Period', 20, 2, 500, 1]], calc: (bars, p) => [sma(closes(bars), p.period)] },
  ema: { name: 'Exponential average (EMA)', short: 'EMA', color: '#ffd166', fields: [['period', 'Period', 20, 2, 500, 1]], calc: (bars, p) => [ema(closes(bars), p.period)] },
  bb: { name: 'Bollinger Bands', short: 'BB', color: '#5fd3c6', fields: [['period', 'Period', 20, 2, 500, 1], ['dev', 'Deviations', 2, .5, 5, .5]], calc: bollinger },
  vwap: { name: 'VWAP (minute and hour candles)', short: 'VWAP', color: '#ff8fab', fields: [], calc: vwap, intradayOnly: true },
  volume: { name: 'Volume', short: 'Volume', fields: [], single: true },
  rsi: { name: 'RSI', short: 'RSI', color: '#c792ea', pane: true, fields: [['period', 'Period', 14, 2, 100, 1], ['upper', 'Upper line', 70, 50, 99, 1], ['lower', 'Lower line', 30, 1, 50, 1]], calc: rsi },
  macd: { name: 'MACD', short: 'MACD', color: '#7ab8ff', color2: '#ffa028', pane: true, fields: [['fast', 'Fast', 12, 2, 200, 1], ['slow', 'Slow', 26, 3, 400, 1], ['signal', 'Signal', 9, 2, 100, 1]], calc: macd },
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
    if (!kind || out.length >= 12 || kind.single && out.some(y => y.t === x.t)) continue;
    const item = { t: x.t };
    for (const [key, , standard, min, max, step] of kind.fields) {
      const n = Number(x[key] ?? standard), safe = Number.isFinite(n) && x[key] !== '' ? Math.min(max, Math.max(min, n)) : standard;
      item[key] = step === 1 ? Math.round(safe) : safe;
    }
    if (kind.color) {
      item.color = /^#[0-9a-f]{6}$/i.test(x.color) ? x.color : kind.color;
      item.width = [1, 2, 3, 4].includes(Number(x.width)) ? Number(x.width) : 1;
    }
    if (kind.color2) item.color2 = /^#[0-9a-f]{6}$/i.test(x.color2) ? x.color2 : kind.color2;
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

if (typeof module !== 'undefined') module.exports = { INDICATORS, STANDARD_INDICATORS, cleanIndicators, indicatorLabel, indicatorShows, sma, ema };
