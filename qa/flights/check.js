// The flights layer's faults over a whole recorded day, measured with the page's own placement code (the flights core of
// web/flights.js, run here in node). Every second of the replay, every plane shown is placed as the page would place it, and
// what a visitor would see as wrong is counted:
//   overlap    two planes' outlines (fuselage and wings, in metres) cross, both on the ground or within 15 m of height
//   reverse    on the ground, moving tail first (over 120 degrees off its nose) at over 1.5 m/s. A pushback is allowed: from
//              where the plane stood for a minute (or came into view), under 4 m/s, within 400 m and 15 minutes, and before
//              it first taxis nose first. Anything else is a fault
//   sideways   on the ground, moving over 50 degrees off its nose at over 1.5 m/s, outside a pushback
//   spin       on the ground, the nose turns over 40 degrees in a second
//   jump       on the ground, over 110 m in a second
//   backtrack  on the ground at over 3 m/s, the direction of travel turns round (over 150 degrees) within 6 s
//   grass      on the ground and moving at over 1 m/s, with its middle on the airfield's grass (out/flights/ground.bin, from the art's ground classes)
// A live file (tools/flights_live_sim.py in the app: {t0, t1, segments: [{from, to, a: one answer of /api/flights}]}) is played
// as a page plays it: each second from the answer the page holds then, switching answer once a minute. Three more faults:
//   switch     at a switch, a plane is over 3 m from where the answer before had it that second
//   blink      at a switch, a plane the answer before showed is gone at once
//   pop        at a switch, a plane appears at once, not fading in
// usage (repo root): node qa/flights/check.js [out/flights/replay_2026-12-08.json] [--list N=8]   -> prints the counts and the worst
//                    of each; all episodes go to out/flights/check.json. Exit 1 when any fault is left.
const fs = require('fs'), path = require('path');
const args = process.argv.slice(2), li = args.indexOf('--list'), LIST = li >= 0 ? +args[li + 1] : 8;
const FILE = args.find((a, i) => !a.startsWith('--') && i !== li + 1) || 'out/flights/replay_2026-12-08.json';
const src = fs.readFileSync(path.join(__dirname, 'web/flights.js'), 'utf8');
const core = new Function(src.slice(src.indexOf('// flights core'), src.indexOf('// end of flights core')) + '; return { prep, where, toM, wrap };')();
const D = JSON.parse(fs.readFileSync(FILE, 'utf8')), LIVE = !!D.segments;
if (LIVE) for (const s of D.segments) core.prep(s.a); else core.prep(D);
const G = JSON.parse(fs.readFileSync('out/flights/ground.json', 'utf8')), grid = fs.readFileSync('out/flights/ground.bin');
const ground = (x, y) => { const c = Math.floor((x - G.x) / G.cell), r = Math.floor((y - G.y) / G.cell); return c < 0 || r < 0 || c >= G.w || r >= G.h ? 0 : grid[r * G.w + c]; };
const clock = t => new Date((D.t0 + t + 19800) * 1000).toISOString().slice(11, 19);        // Chennai time
const rad = d => d * Math.PI / 180, K = 8;

// a plane's outline on the ground: two rectangles (fuselage, wings), as corner lists in metres east, north of the art's origin
function rects(o) {
  const T = o.T, L = T.L, S = T.S, r = L > 60 ? 3.1 : L > 50 ? 2.8 : L > 30 ? 2 : 1.3, sh = Math.sin(rad(o.hd)), ch = Math.cos(rad(o.hd));
  const [e0, n0] = core.toM(o.x, o.y), box = (x0, x1, w) => [[x0, -w], [x0, w], [x1, w], [x1, -w]].map(([x, y]) => [e0 + x * sh + y * ch, n0 + x * ch - y * sh]);
  return [box(-L / 2, L / 2, r), box(-0.12 * L, 0.13 * L, S / 2)];
}
function cross(A, B) {                               // do two convex quads overlap (separating axes)
  for (const P of [A, B]) for (let i = 0; i < 4; i++) {
    const a = P[i], b = P[(i + 1) % 4], nx = b[1] - a[1], ny = a[0] - b[0];
    let a0 = 1e18, a1 = -1e18, b0 = 1e18, b1 = -1e18;
    for (const q of A) { const d = q[0] * nx + q[1] * ny; a0 = Math.min(a0, d); a1 = Math.max(a1, d); }
    for (const q of B) { const d = q[0] * nx + q[1] * ny; b0 = Math.min(b0, d); b1 = Math.max(b1, d); }
    if (a1 <= b0 || b1 <= a0) return false;
  }
  return true;
}

const tracks = LIVE ? [] : D.ac.map((T, i) => {
  const fx = T.fx, last = fx[fx.length - 1];
  return { T, i, from: Math.floor(fx[0][0] - 2), to: Math.ceil(last[6] ? T.until : last[0] + 25), prev: null, hist: [], still: 0 };
});
const span = Math.ceil(D.t1 - D.t0), ep = {}, sec = {};
const note = (kind, key, t, info) => {              // one second of a fault; seconds of the same key within 5 s make one episode
  sec[kind] = (sec[kind] || 0) + 1;
  const list = ep[kind] || (ep[kind] = []), e = list.findLast(e => e.key === key);
  if (e && t - e.t1 <= 5) { e.t1 = t; e.n++; for (const k in info) if (k !== 'x' && k !== 'y' && typeof info[k] === 'number') e[k] = Math.max(e[k] || 0, info[k]); }   // the place: where it began
  else list.push({ key, t0: t, t1: t, n: 1, ...info });
};
const byKey = new Map(), keyOf = T => { let k = byKey.get(T.k); if (!k) { k = { i: byKey.size, prev: null, hist: [], still: 0 }; byKey.set(T.k, k); tracks.push(k); } k.T = T; return k; };
function switched(P, N, T0, t) {                      // the page drops answer P for answer N at unix second T0: what a visitor sees jump
  const shown = A => A.ac.map(T => { const o = { T }; return core.where(T, T0 - A.t0, o) && o.a >= 0.5 ? o : null; }).filter(Boolean);
  const a = shown(P), b = shown(N), m = (o, q) => Math.hypot(...core.toM(o.x - q.x, o.y - q.y));
  for (const o of a) {                               // each plane the page showed: is it still there, by its plane, not its key
    const same = b.filter(q => q.T.hex === o.T.hex), d = Math.min(...same.map(q => m(o, q))), name = (o.T.cs || o.T.hex) + '#' + keyOf(o.T).i;
    if (!same.length) note('blink', name, t, { x: o.x, y: o.y });
    else if (d > 3) note('switch', name, t, { m: d, x: o.x, y: o.y });
  }
  for (const q of b) if (T0 - N.t0 - q.T.fx[0][0] > 3 && !a.some(o => o.T.hex === q.T.hex)) note('pop', (q.T.cs || q.T.hex) + '#' + keyOf(q.T).i, t, { x: q.x, y: q.y });
}
const starts = tracks.slice().sort((a, b) => a.from - b.from); let si = 0, live = [], seg = -1;
for (let t = 0; t <= span; t++) {
  let tt = t;
  if (LIVE) {                                         // the answer a page holds at this second
    const T0 = D.t0 + t; let s = seg;
    while (s + 1 < D.segments.length && D.segments[s + 1].from <= T0) s++;
    if (s < 0 || T0 >= D.segments[s].to) continue;
    const S = D.segments[s]; tt = T0 - S.a.t0;
    if (s !== seg) { if (seg >= 0) switched(D.segments[seg].a, S.a, T0, t); seg = s; }
    live = S.a.ac.map(keyOf);
  } else {
    while (si < starts.length && starts[si].from <= t) live.push(starts[si++]);
    live = live.filter(k => k.to >= t);
  }
  const here = [];
  for (const k of live) {
    const o = { T: k.T };
    if (!core.where(k.T, tt, o) || o.a < 0.5) { k.prev = null; continue; }
    const name = (k.T.cs || k.T.hex) + '#' + k.i, p = k.prev;
    if (p && o.h < 0.5 && p.h < 0.5) {
      const [e, n] = core.toM(o.x - p.x, o.y - p.y), v = Math.hypot(e, n), mb = Math.atan2(e, n) * 180 / Math.PI, off = Math.abs(core.wrap(mb - o.hd));
      if (!k.park && k.first) k.park = { x: p.x, y: p.y, t, fwd: false };                  // it came into view standing (its transponder switched on at the stand)
      if (v < 0.3) { if (++k.still >= 60) k.park = { x: o.x, y: o.y, t, fwd: false }; } else if (v > 1) k.still = 0;
      if (k.park && v > 5 && off < 50) k.park.fwd = true;                                   // it taxis nose first now: its pushback is over
      if (v > 110) note('jump', name, t, { m: v });
      if (Math.abs(core.wrap(o.hd - p.hd)) > 40) note('spin', name, t, { deg: Math.abs(core.wrap(o.hd - p.hd)) });
      if (v > 1.5 && off > 50) {                                                            // not nose first: a pushback, or a fault
        const pk = k.park, push = pk && !pk.fwd && v <= 4 && t - pk.t <= 900 && Math.hypot(...core.toM(o.x - pk.x, o.y - pk.y)) <= 400;
        note(push ? 'pushback' : off > 120 ? 'reverse' : 'sideways', name, t, { v, off, x: o.x, y: o.y });
      }
      if (v > 1 && ground(o.x, o.y) === 1) note('grass', name, t, { v, x: o.x, y: o.y });
      k.hist.push([t, mb, v]); if (k.hist.length > 7) k.hist.shift();
      const h0 = k.hist[0];
      if (v > 3 && h0[2] > 3 && t - h0[0] <= 6 && Math.abs(core.wrap(mb - h0[1])) > 150) note('backtrack', name, t, { v });
    } else if (o.h >= 0.5) { k.still = 0; k.hist.length = 0; }
    k.first = k.first === undefined ? o.h < 0.5 : false; k.prev = { x: o.x, y: o.y, h: o.h, hd: o.hd }; o.k = k; o.name = name; here.push(o);
  }
  for (let i = 0; i < here.length; i++) for (let j = i + 1; j < here.length; j++) {
    const a = here[i], b = here[j];
    if (Math.abs(a.h - b.h) > 15 || (a.h > 0.5) !== (b.h > 0.5) && Math.abs(a.h - b.h) > 5) continue;
    const [e, n] = core.toM(a.x - b.x, a.y - b.y); if (Math.hypot(e, n) > (a.T.L + b.T.L + a.T.S + b.T.S) / 2) continue;
    const A = a.r || (a.r = rects(a)), B = b.r || (b.r = rects(b));
    if (A.some(p => B.some(q => cross(p, q)))) note('overlap', [a.name, b.name].sort().join(' x '), t, { x: a.x, y: a.y, air: a.h > 0.5 ? 1 : 0 });
  }
}
const FAULTS = ['overlap', 'reverse', 'sideways', 'spin', 'jump', 'backtrack', 'grass', ...(LIVE ? ['switch', 'blink', 'pop'] : [])];
let bad = 0;
console.log(`${path.basename(FILE)}: ${tracks.length} tracks, ${(span / 3600).toFixed(1)} h, checked every second`);
for (const kind of [...FAULTS, 'pushback']) {
  const list = ep[kind] || [], n = sec[kind] || 0; if (kind !== 'pushback') bad += list.length;
  console.log(`${kind.padEnd(10)} ${String(list.length).padStart(5)} episodes ${String(n).padStart(7)} s${kind === 'pushback' ? '   (allowed)' : ''}`);
  for (const e of list.slice().sort((a, b) => b.n - a.n).slice(0, kind === 'pushback' ? 0 : LIST))
    console.log(`             ${clock(e.t0)} ${String(e.n).padStart(5)} s  ${e.key.replace(/#\d+/g, '')}${e.x ? `  at ${Math.round(e.x)}, ${Math.round(e.y)}` : ''}${e.v ? `  ${e.v.toFixed(1)} m/s` : ''}${e.deg ? `  ${Math.round(e.deg)} deg` : ''}${e.m && !e.v ? `  ${Math.round(e.m)} m` : ''}${e.air ? '  in the air' : ''}`);
}
fs.writeFileSync(LIVE ? 'out/flights/check_live.json' : 'out/flights/check.json', JSON.stringify({ file: FILE, seconds: sec, episodes: ep }));
process.exit(bad ? 1 : 0);
