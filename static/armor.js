'use strict';
// The phone's way out of the welcome screen: it turns into gold armour plates that slide apart,
// either to the top and bottom or to the two sides, chosen at random. intro.js runs it.
// Drawn on a canvas, so the plates cost little to move and never show half-painted.
window.armor = (root, panel, axis = Math.random() < .5 ? 'x' : 'y') => {
  const CUT = .8, OPEN = 2.7, STEP = .11;
  const W = innerWidth, H = innerHeight, dpr = Math.min(devicePixelRatio || 1, 2), k = W / 360;
  const L = axis === 'y' ? H : W, C = axis === 'y' ? W : H; // along the split, across it
  const half = axis === 'y' ? 6 : 4, size = L / 2 / half, dip = (axis === 'y' ? 15 : 12) * k;
  const at = (u, v) => axis === 'y' ? [u, v] : [v, u];
  const clamp = v => Math.min(1, Math.max(0, v)), soft = v => v * v * (3 - 2 * v), ease = v => (1 - Math.cos(Math.PI * v)) / 2;

  const layer = (w, h, x = 0, y = 0) => {
    const c = document.createElement('canvas');
    c.width = Math.ceil(w * dpr);
    c.height = Math.ceil(h * dpr);
    const g = c.getContext('2d');
    g.setTransform(dpr, 0, 0, dpr, -x * dpr, -y * dpr); // draw in screen positions
    return { c, g, x, y, w, h };
  };
  const paint = (g, l, x = 0, y = 0) => g.drawImage(l.c, l.x + x, l.y + y, l.w, l.h);
  const fade = (g, from, to, stops) => {
    const f = g.createLinearGradient(...from, ...to);
    stops.forEach(([at_, colour]) => f.addColorStop(at_, colour));
    return f;
  };

  // A still copy of the welcome screen, exactly as it looks at this instant.
  const picture = () => {
    const scene = layer(W, H), g = scene.g;
    g.fillStyle = '#000';
    g.fillRect(0, 0, W, H);
    const bars = layer(W, H);
    for (const bar of panel.querySelector('.bars').children) {
      const r = bar.getBoundingClientRect();
      bars.g.fillStyle = fade(bars.g, [0, r.top], [0, r.bottom], [[0, '#ffce51'], [.3, '#b67b0b'], [1, '#513401']]);
      bars.g.fillRect(r.left, r.top, r.width, r.height);
      bars.g.fillStyle = '#ffdf85';
      bars.g.fillRect(r.left, r.top, r.width, 2);
    }
    bars.g.globalCompositeOperation = 'destination-in';
    bars.g.fillStyle = fade(bars.g, [0, H], [0, 0], [[0, 'transparent'], [.22, '#000'], [.85, '#000'], [1, 'transparent']]);
    bars.g.fillRect(0, 0, W, H);
    g.globalAlpha = .48;
    paint(g, bars);
    g.globalAlpha = 1;

    const main = panel.querySelector('main').getBoundingClientRect();
    g.save();
    g.translate(main.left + main.width / 2, main.top + main.height / 2);
    g.scale(main.width / 2, main.height / 2);
    const dark = g.createRadialGradient(0, 0, 0, 0, 0, 1);
    [[.26, '#000'], [.66, '#000b'], [1, '#0000']].forEach(([stop, colour]) => dark.addColorStop(stop, colour));
    g.fillStyle = dark;
    g.fillRect(-1, -1, 2, 2);
    g.restore();

    // Word by word, where the page put them: a long name may be on two lines.
    const range = document.createRange(), walker = document.createTreeWalker(panel.querySelector('main'), NodeFilter.SHOW_TEXT);
    g.textBaseline = 'middle';
    for (let node; (node = walker.nextNode());) {
      const look = getComputedStyle(node.parentElement);
      g.font = `${look.fontWeight} ${look.fontSize} ${look.fontFamily}`;
      g.fillStyle = look.color;
      g.letterSpacing = look.letterSpacing === 'normal' ? '0px' : look.letterSpacing;
      for (const word of node.data.matchAll(/\S+/g)) {
        range.setStart(node, word.index);
        range.setEnd(node, word.index + word[0].length);
        const r = range.getBoundingClientRect();
        g.fillText(look.textTransform === 'uppercase' ? word[0].toUpperCase() : word[0], r.left, r.top + r.height / 2);
      }
    }
    const brand = panel.querySelector('.brand');
    range.selectNodeContents(brand);
    const words = range.getBoundingClientRect();
    g.fillStyle = '#a58032';
    g.fillRect(words.left - 64, words.top + words.height / 2, 50, 1);
    g.fillRect(words.right + 14, words.top + words.height / 2, 50, 1);

    for (const gear of panel.querySelectorAll('.gears svg')) {
      const r = gear.getBoundingClientRect(), px = parseFloat(getComputedStyle(gear).width);
      g.save();
      g.translate(r.left + r.width / 2, r.top + r.height / 2);
      g.scale(px / 40, px / 40);
      g.fillStyle = g.strokeStyle = '#ffca44';
      for (const tooth of gear.querySelectorAll('rect')) {
        g.save();
        g.rotate(parseFloat(tooth.getAttribute('transform').slice(7)) * Math.PI / 180);
        g.fillRect(-2.5, -20, 5, 8);
        g.restore();
      }
      g.lineWidth = 9;
      g.beginPath();
      g.arc(0, 0, 11.5, 0, 7);
      g.stroke();
      g.restore();
    }
    return scene;
  };

  // One plate, prepared once: the picture it carries, its metal, its shadow and a soft copy for motion.
  const plate = (scene, rank, side) => {
    // the edges between plates are shallow points, mirrored on the middle axis
    const bend = u => side * dip * (1 - Math.abs(u / C * 2 - 1));
    const a = L / 2 + side * rank * size, z = L / 2 + side * (rank + 1) * size;
    const inner = u => a + (rank ? bend(u) : 0), outer = u => z + (rank < half - 1 ? bend(u) : 0) + side;
    const points = [0, C / 2, C];
    const outline = new Path2D();
    points.forEach((u, i) => outline[i ? 'lineTo' : 'moveTo'](...at(u, inner(u))));
    [...points].reverse().forEach(u => outline.lineTo(...at(u, outer(u))));
    outline.closePath();
    const spread = points.flatMap(u => [inner(u), outer(u)]), low = Math.min(...spread) - 4, high = Math.max(...spread) + 4;
    const box = (margin) => {
      const [x, y] = at(-margin, low - margin), [w, h] = at(C + 2 * margin, high - low + 2 * margin);
      return layer(w, h, x, y);
    };

    const face = box(0);
    face.g.save();
    face.g.clip(outline);
    paint(face.g, scene);
    face.g.restore();

    const metal = box(0), g = metal.g;
    g.save();
    g.clip(outline);
    g.fillStyle = fade(g, at(0, a), at(0, z), [[0, 'rgba(190,156,92,.3)'], [.18, 'rgba(120,94,48,.18)'], [.6, 'rgba(60,46,24,.14)'], [1, 'rgba(0,0,0,.66)']]);
    g.fillRect(0, 0, W, H);
    g.fillStyle = fade(g, at(0, 0), at(C, 0), [[0, 'rgba(0,0,0,.45)'], [.38, 'rgba(255,232,180,.07)'], [.5, 'rgba(0,0,0,0)'], [.62, 'rgba(255,232,180,.07)'], [1, 'rgba(0,0,0,.45)']]);
    g.fillRect(0, 0, W, H);
    g.restore();
    g.beginPath();
    points.forEach((u, i) => g[i ? 'lineTo' : 'moveTo'](...at(u, a + (rank ? bend(u) : 0) + side * .8)));
    g.strokeStyle = 'rgba(196,164,102,.85)';
    g.lineWidth = rank ? 1.3 : 1.6;
    g.stroke();
    for (const u of [17 * k, C - 17 * k]) {
      const [x, y] = at(u, a + side * size * .5 + bend(u));
      const dome = g.createRadialGradient(x - 1, y - 1, .5, x, y, 3.5);
      dome.addColorStop(0, '#d6b87c');
      dome.addColorStop(1, '#34260e');
      g.fillStyle = dome;
      g.beginPath();
      g.arc(x, y, 3, 0, 7);
      g.fill();
    }

    const shadow = box(24);
    shadow.g.shadowColor = 'rgba(0,0,0,.85)';
    shadow.g.shadowBlur = 14 * dpr;
    shadow.g.fillStyle = '#000';
    shadow.g.fill(outline);

    const smear = box(0);
    smear.g.filter = `blur(${1.5 * dpr}px)`;
    paint(smear.g, face);
    paint(smear.g, metal);
    return { face, metal, shadow, smear, rank, side };
  };

  const screen = layer(W, H), x = screen.g;
  screen.c.style.cssText = 'position:absolute;inset:0;width:100%;height:100%';
  let plates = [];

  return {
    cutAt: CUT,
    end: CUT + OPEN + (half - 1) * STEP,
    cut() {
      const scene = picture();
      plates = [];
      for (let rank = 0; rank < half; rank++) // inner plates first: they slide beneath the outer ones
        for (const side of [-1, 1]) plates.push(plate(scene, rank, side));
      root.append(screen.c);
      this.draw(0);
    },
    draw(t) {
      x.clearRect(0, 0, W, H);
      x.fillStyle = `rgba(0,0,0,${.35 * (1 - soft(clamp((t - CUT) / 2)))})`;
      x.fillRect(0, 0, W, H);
      for (const s of plates) {
        const p = clamp((t - CUT - s.rank * STEP) / OPEN);
        if (p >= 1) continue;
        const [dx, dy] = at(0, s.side * (L / 2 + dip * 2 + 20) * ease(p));
        const shine = soft(clamp((t - s.rank * .08) / CUT));
        x.globalAlpha = shine;
        paint(x, s.shadow, dx, dy);
        x.globalAlpha = 1;
        paint(x, s.face, dx, dy);
        x.globalAlpha = shine;
        paint(x, s.metal, dx, dy);
        if (p) {
          x.globalAlpha = ease(clamp(p * 2));
          paint(x, s.smear, dx, dy);
        }
        x.globalAlpha = 1;
      }
    },
  };
};
