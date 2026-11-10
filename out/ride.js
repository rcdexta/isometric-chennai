// Ride a real road on the map: a pixel-art cyclist pedals along the route and the camera follows.
// <script src="ride.js" data-route="ride_mount_road.json"></script>, loaded after the OpenSeadragon viewer exists.
(() => {
  const ROUTE = document.currentScript.dataset.route, SPEEDS = [20, 40, 80];     // metres per second at 1x, 2x, 4x
  const css = `
  #ride-btn { font: inherit; font-size: 11px; background: #2d6a4f; color: #f1e8d2; border: 0; border-radius: 4px; padding: 5px 9px; cursor: pointer; margin-top: 8px; }
  #ride-btn:hover { background: #c8452d; }
  #rider { position: absolute; left: 50%; top: 50%; z-index: 3; pointer-events: none; display: none; transform: translate(-50%, -85%); }
  #rider canvas { width: 96px; height: 72px; image-rendering: pixelated; display: block; }
  #rider .shadow { position: absolute; left: 18px; bottom: 2px; width: 60px; height: 10px; border-radius: 50%; background: rgba(0,0,0,.28); z-index: -1; }
  #ride-hud { position: absolute; left: 50%; bottom: 18px; transform: translateX(-50%); z-index: 4; display: none; width: min(560px, calc(100vw - 32px));
    background: rgba(32,30,28,.9); color: #f1e8d2; border-radius: 10px; padding: 10px 12px; font-size: 12px; box-sizing: border-box; }
  #ride-hud .top { display: flex; justify-content: space-between; gap: 8px; align-items: baseline; }
  #ride-hud .place { font-size: 15px; font-weight: 600; min-height: 20px; transition: opacity .4s; }
  #ride-hud .bar { height: 6px; background: #4a4540; border-radius: 3px; margin: 8px 0; cursor: pointer; }
  #ride-hud .bar i { display: block; height: 100%; width: 0; background: #e9c46a; border-radius: 3px; }
  #ride-hud .btns { display: flex; gap: 6px; flex-wrap: wrap; }
  #ride-hud button { font: inherit; font-size: 11px; background: #4a4540; color: #f1e8d2; border: 0; border-radius: 4px; padding: 5px 9px; cursor: pointer; }
  #ride-hud button.on { background: #c8452d; }`;
  document.head.insertAdjacentHTML('beforeend', `<style>${css}</style>`);
  document.body.insertAdjacentHTML('beforeend', `<div id="rider"><div class="shadow"></div><canvas width="32" height="24"></canvas></div>
    <div id="ride-hud"><div class="top"><span class="place"></span><span class="km"></span></div><div class="bar"><i></i></div>
    <div class="btns"><button data-a="play">Pause</button><button data-s="0">1×</button><button data-s="1" class="on">2×</button><button data-s="2">4×</button>
    <button data-a="rev">Reverse</button><button data-a="street">Street view</button><button data-a="stop">Stop</button></div></div>`);
  const rider = document.getElementById('rider'), hud = document.getElementById('ride-hud'), cv = rider.querySelector('canvas'), g = cv.getContext('2d');

  // ---- pixel-art cyclist, drawn pixel by pixel so it stays crisp; the crank angle animates the legs
  const C = { tyre: '#26231f', frame: '#c8452d', skin: '#8d5a3b', hair: '#1d1a17', shirt: '#f2c94c', pants: '#2f4f7f', seat: '#3a332c' };
  const px = (x, y, c) => { g.fillStyle = c; g.fillRect(Math.round(x), Math.round(y), 1, 1); };
  const line = (x0, y0, x1, y1, c) => { const n = Math.max(Math.abs(x1 - x0), Math.abs(y1 - y0), 1); for (let i = 0; i <= n; i++) px(x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n, c); };
  const ring = (cx, cy, r, c) => {                       // midpoint circle: round pixel wheels
    let x = r, y = 0, e = 1 - r;
    while (x >= y) {
      for (const [a, b] of [[x, y], [y, x], [-y, x], [-x, y], [-x, -y], [-y, -x], [y, -x], [x, -y]]) px(cx + a, cy + b, c);
      y++; if (e < 0) e += 2 * y + 1; else { x--; e += 2 * (y - x) + 1; }
    }
  };
  const spokes = (cx, cy, t) => { for (const a of [t, t + 2.09, t + 4.19]) line(cx, cy, cx + Math.cos(a) * 3, cy + Math.sin(a) * 3, '#8a8580'); };
  function drawRider(t) {
    g.clearRect(0, 0, 32, 24);
    spokes(8, 18, t * 0.8); spokes(24, 18, t * 0.8); ring(8, 18, 4, C.tyre); ring(24, 18, 4, C.tyre); px(8, 18, C.tyre); px(24, 18, C.tyre);
    const crank = [15, 18], seat = [13, 10], bars = [22, 10];
    line(8, 18, ...crank, C.frame); line(...crank, ...seat, C.frame); line(...seat, 21, 11, C.frame); line(21, 11, 24, 18, C.frame); line(8, 18, ...seat, C.frame);
    line(21, 11, ...bars, C.frame); line(12, 9, 14, 9, C.seat); line(22, 9, 23, 9, C.tyre);
    const foot = (a) => [crank[0] + Math.cos(a) * 2.5, crank[1] + Math.sin(a) * 2.5];
    for (const [a, shade] of [[t + Math.PI, C.pants], [t, C.pants]]) {           // far leg first
      const f = foot(a), k = [(seat[0] + f[0]) / 2 + 2.5, (seat[1] + f[1]) / 2 - 1.5];
      line(seat[0], seat[1] - 1, ...k, shade); line(...k, ...f, shade); px(f[0] + 1, f[1], C.tyre);
    }
    line(13, 8, 17, 3, C.shirt); line(14, 8, 18, 3, C.shirt); line(14, 7, 17, 4, C.shirt);       // torso, leaning forward
    line(17, 4, 22, 9, C.skin);                                                               // arm to the handlebar
    g.fillStyle = C.skin; g.fillRect(17, 0, 3, 3); g.fillStyle = C.hair; g.fillRect(17, 0, 3, 1); px(17, 1, C.hair);
  }

  // ---- ride state
  let route = null, d = 0, dir = 1, speed = SPEEDS[1], playing = false, last = 0, crank = 0, raf = 0, shown = '';
  const v = () => window.viewer, item = () => window.viewer.world.getItemAt(0);
  function pointAt(dist) {
    const p = route.points, f = Math.max(0, Math.min(p.length - 1.001, dist / route.step)), i = Math.floor(f), u = f - i;
    return [p[i][0] + (p[i + 1][0] - p[i][0]) * u, p[i][1] + (p[i + 1][1] - p[i][1]) * u];
  }
  function update(now) {
    const dt = Math.max(0, Math.min(0.1, (now - last) / 1000)); last = now;
    if (playing) {
      d = Math.max(0, Math.min(route.metres, d + dir * speed * dt)); crank += dt * speed * 0.35;
      if ((dir > 0 && d >= route.metres) || (dir < 0 && d <= 0)) { playing = false; setPlay(); }
    }
    const [x, y] = pointAt(d), [ax] = pointAt(d + dir * 30);
    v().viewport.panTo(item().imageToViewportCoordinates(x, y), true);
    cv.style.transform = (ax - x) * 1 < 0 ? 'scaleX(-1)' : 'none';
    drawRider(crank);
    hud.querySelector('.bar i').style.width = (100 * d / route.metres).toFixed(2) + '%';
    hud.querySelector('.km').textContent = `${(d / 1000).toFixed(1)} / ${(route.metres / 1000).toFixed(1)} km`;
    const near = route.places.filter(p => Math.abs(p.d - d) < 90).sort((a, b) => Math.abs(a.d - d) - Math.abs(b.d - d))[0];
    const label = near ? near.name : (shown || route.name);
    if (label !== hud.querySelector('.place').textContent) hud.querySelector('.place').textContent = label;
    if (near) shown = near.name;
    raf = requestAnimationFrame(update);
  }
  const setPlay = () => { hud.querySelector('[data-a=play]').textContent = playing ? 'Pause' : 'Play'; };
  function start() {
    if (!route) return;
    v().viewport.zoomTo(item().imageToViewportZoom(1.6), null, true);
    rider.style.display = hud.style.display = 'block'; playing = true; setPlay(); last = performance.now(); riding(true);
    cancelAnimationFrame(raf); raf = requestAnimationFrame(update);
  }
  function stop() { playing = false; cancelAnimationFrame(raf); rider.style.display = hud.style.display = 'none'; riding(false); }
  const toolBtn = document.querySelector('[data-tool="ride"]');                  // the new viewer's toolbar, when present
  function riding(on) { document.body.classList.toggle('riding', on); if (toolBtn) toolBtn.setAttribute('aria-pressed', on); }
  hud.addEventListener('click', e => {
    const b = e.target.closest('button'); if (!b) return;
    if (b.dataset.a === 'play') { if (d >= route.metres && dir > 0) d = 0; if (d <= 0 && dir < 0) d = route.metres; playing = !playing; setPlay(); }
    if (b.dataset.a === 'rev') dir = -dir;
    if (b.dataset.a === 'stop') stop();
    if (b.dataset.a === 'street') location.href = `fps.html#km=${((route.from || 0) + d) / 1000}`;   // first person, same spot
    if (b.dataset.s) { speed = SPEEDS[+b.dataset.s]; hud.querySelectorAll('[data-s]').forEach(x => x.classList.toggle('on', x === b)); }
  });
  hud.querySelector('.bar').addEventListener('click', e => { const r = e.currentTarget.getBoundingClientRect(); d = route.metres * (e.clientX - r.left) / r.width; });
  document.addEventListener('keydown', e => {
    if (hud.style.display !== 'block') return;
    if (e.code === 'Space') { e.preventDefault(); playing = !playing; setPlay(); }
    if (e.code === 'Escape') stop();
  });
  fetch(ROUTE + '?t=' + Date.now()).then(r => r.json()).then(r => {
    route = r;
    if (toolBtn) { toolBtn.hidden = false; toolBtn.title = `Ride ${r.name}`; toolBtn.onclick = () => (hud.style.display === 'block' ? stop() : start()); return; }
    const btn = Object.assign(document.createElement('button'), { id: 'ride-btn', textContent: `Ride ${r.name}` });
    btn.onclick = start; (document.getElementById('places') || document.body).after(btn);
  }).catch(e => console.log('[ride] no route', e));
})();
