// Isometric Chennai viewer: the OpenSeadragon map plus places (pins, list, signboard cards, thumbnail strip), search,
// shareable view links (?lat=&lng=&zoom= or #place) and the visitor pill. Data: viewer_x.json, search_x.json (lazy).
(() => {
  const $ = (s, el = document) => el.querySelector(s), $$ = (s, el = document) => [...el.querySelectorAll(s)];
  const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const store = { get: k => { try { return localStorage.getItem(k); } catch { return null; } }, set: (k, v) => { try { localStorage.setItem(k, v); } catch {} } };
  const ICONS = {   // drawn in one 24px grid, 1.75 stroke (shapes after Lucide, ISC licence)
    search: '<circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/>',
    places: '<path d="M9 6h12M9 12h12M9 18h12M4 6h.01M4 12h.01M4 18h.01"/>',
    out: '<path d="M5 12h14"/>', in: '<path d="M5 12h14M12 5v14"/>',
    full: '<path d="M8 3H5a2 2 0 0 0-2 2v3M21 8V5a2 2 0 0 0-2-2h-3M3 16v3a2 2 0 0 0 2 2h3M16 21h3a2 2 0 0 0 2-2v-3"/>',
    layer: '<path d="M12.83 2.18a2 2 0 0 0-1.66 0L2.6 6.08a1 1 0 0 0 0 1.83l8.58 3.91a2 2 0 0 0 1.66 0l8.58-3.9a1 1 0 0 0 0-1.83Z"/><path d="m2 12.65 9.17 4.16a2 2 0 0 0 1.66 0L22 12.65M2 17.65l9.17 4.16a2 2 0 0 0 1.66 0L22 17.65"/>',
    share: '<circle cx="18" cy="5" r="3"/><circle cx="6" cy="12" r="3"/><circle cx="18" cy="19" r="3"/><path d="m8.6 13.5 6.8 4M15.4 6.5l-6.8 4"/>',
    ride: '<circle cx="5.5" cy="17.5" r="3.5"/><circle cx="18.5" cy="17.5" r="3.5"/><circle cx="15" cy="5" r="1"/><path d="M12 17.5V14l-3-3 4-3 2 3h2"/>',
    report: '<path d="M4 15s1-1 4-1 5 2 8 2 4-1 4-1V3s-1 1-4 1-5-2-8-2-4 1-4 1z"/><path d="M4 22v-7"/>',
    about: '<circle cx="12" cy="12" r="10"/><path d="M12 16v-4M12 8h.01"/>',
    chev: '<path d="m9 18 6-6-6-6"/>', left: '<path d="m15 18-6-6 6-6"/>', x: '<path d="M18 6 6 18M6 6l12 12"/>',
    copy: '<rect x="8" y="8" width="14" height="14" rx="2"/><path d="M4 16c-1.1 0-2-.9-2-2V4c0-1.1.9-2 2-2h10c1.1 0 2 .9 2 2"/>',
    road: '<path d="M5 21 9 3M19 21 15 3M12 6v2M12 11v2M12 16v2"/>', poi: '<path d="M20 10c0 6-8 12-8 12s-8-6-8-12a8 8 0 0 1 16 0Z"/><circle cx="12" cy="10" r="3"/>',
    target: '<circle cx="12" cy="12" r="8"/><path d="M12 2v4M12 18v4M2 12h4M18 12h4"/>',
    area: '<path d="M14.1 6.3 9.9 4.2a2 2 0 0 0-1.8 0L3.6 6.5a1 1 0 0 0-.6.9v12.2a1 1 0 0 0 1.4.9l3.7-1.9a2 2 0 0 1 1.8 0l4.2 2.1a2 2 0 0 0 1.8 0l4.5-2.3a1 1 0 0 0 .6-.9V5.4a1 1 0 0 0-1.4-.9l-3.7 1.9a2 2 0 0 1-1.8 0Z"/><path d="M15 6.6v14M9 3.4v14"/>',
  };
  const icon = n => `<svg class="i" viewBox="0 0 24 24" aria-hidden="true">${ICONS[n]}</svg>`;

  // ---------------------------------------------------------------- map
  // which map: <script src="viewer.js" data-data data-search data-base data-ai> overrides these (x6.html previews the next render)
  const CFG = Object.assign({ data: 'viewer_x.json', search: 'search_x.json', base: 'tiles/chennai_x5.dzi', ai: 'tiles/chennai_ai_x5.dzi', bg: '#cfc9bc' }, document.currentScript.dataset);
  document.documentElement.style.background = document.body.style.background = CFG.bg;   // the page around the map
  OpenSeadragon.setImageFormatsSupported({ webp: true });
  const v = window.viewer = OpenSeadragon({
    id: 'map', prefixUrl: 'https://cdnjs.cloudflare.com/ajax/libs/openseadragon/4.1.0/images/', tileSources: CFG.base,
    showNavigationControl: false, showNavigator: false,
    imageSmoothingEnabled: false, maxZoomPixelRatio: 6, minZoomImageRatio: 0.6, visibilityRatio: 0.5, animationTime: 0.9, springStiffness: 7,
    gestureSettingsMouse: { clickToZoom: false }, gestureSettingsTouch: { pinchRotate: false }, backgroundColor: CFG.bg,
  });
  const base = () => v.world.getItemAt(0), aiItem = () => v.world.getItemCount() > 1 ? v.world.getItemAt(1) : null;
  let D = null, current = null, dockMode = null, aiOn = true, opened = false;
  const dock = $('.dock'), input = $('#q'), results = $('#results');
  const mobile = () => innerWidth <= 720;
  const byN = n => D.places.find(p => p.n === n);

  const poly = (c, t) => c.reduce((s, k, i) => s + k * t[i], 0);
  const ll2px = (lon, lat) => { const g = D.geo, u = lon - g.c0[0], w = lat - g.c0[1], t = [1, u, w, u * u, u * w, w * w]; return [poly(g.fx, t), poly(g.fy, t)]; };
  const px2ll = (x, y) => { const g = D.geo, u = (x - g.p0[0]) / 1e5, w = (y - g.p0[1]) / 1e5, t = [1, u, w, u * u, u * w, w * w]; return [poly(g.glo, t), poly(g.gla, t)]; };
  const fmtLL = (lat, lon) => `${lat.toFixed(4)}° N, ${lon.toFixed(4)}° E`;

  function centre() {
    const it = base(), c = it.viewportToImageCoordinates(v.viewport.getCenter(true));
    return [c.x, c.y, it.viewportToImageZoom(v.viewport.getZoom(true))];
  }
  function flyTo(x, y, z, instant) {    // keep the spot clear of the dock (left on desktop, bottom sheet on phones)
    const it = base(), Z = it.imageToViewportZoom(z), W = v.container.clientWidth, pt = it.imageToViewportCoordinates(x, y);
    const dw = !mobile() && !dock.hidden ? 388 : 0, sh = mobile() && !dock.hidden ? dock.offsetHeight : 0;
    const c = new OpenSeadragon.Point(pt.x - dw / 2 / (Z * W), pt.y + sh / 2 / (Z * W));
    stopFly();
    if (!instant && !calm.matches) return glide(c, 1 / Z);
    v.viewport.zoomTo(Z, null, instant);
    v.viewport.panTo(c, instant);
  }
  // a gentle flight: rise out, glide over, settle back in. van Wijk and Nuij's smooth zoom and pan, the curve d3 and Mapbox use.
  // a view is its centre plus its width w = 1 / zoom; R sets how high it rises (1.42: the far place just reaches the edge at the top)
  let flight = 0;
  const calm = matchMedia('(prefers-reduced-motion: reduce)'), stopFly = () => { cancelAnimationFrame(flight); flight = 0; };
  function glide(c1, w1) {
    const c0 = v.viewport.getCenter(true), w0 = 1 / v.viewport.getZoom(true), R = 1.42, R2 = R * R;
    const dx = c1.x - c0.x, dy = c1.y - c0.y, d = Math.hypot(dx, dy);
    let S, at;
    if (d * R2 < 1e-6 * w0) { S = Math.log(w1 / w0) / R; at = t => [t, w0 * Math.exp(R * t * S)]; }     // same spot: zoom only
    else {
      const r = (w, k) => { const b = (w1 * w1 - w0 * w0 + k * R2 * R2 * d * d) / (2 * w * R2 * d); return Math.log(Math.sqrt(b * b + 1) - b); };
      const r0 = r(w0, 1), r1 = r(w1, -1), ch = Math.cosh(r0), sh = Math.sinh(r0);
      S = (r1 - r0) / R;
      at = t => { const q = R * t * S + r0; return [w0 / (R2 * d) * (ch * Math.tanh(q) - sh), w0 * ch / Math.cosh(q)]; };
    }
    const ms = Math.max(1200, Math.min(4200, Math.abs(S) * 820)), t0 = performance.now();
    const ease = t => 0.5 - Math.cos(Math.PI * t) / 2;                    // soft start, soft landing
    const step = now => {
      const t = Math.min(1, (now - t0) / ms), [u, w] = t < 1 ? at(ease(t)) : [1, w1];
      v.viewport.zoomTo(1 / w, null, true);
      v.viewport.panTo(new OpenSeadragon.Point(c0.x + u * dx, c0.y + u * dy), true);
      flight = t < 1 ? requestAnimationFrame(step) : 0;
    };
    flight = requestAnimationFrame(step);
  }
  for (const ev of ['canvas-press', 'canvas-scroll', 'canvas-pinch', 'canvas-key']) v.addHandler(ev, stopFly);   // the visitor takes the wheel
  const viewQuery = () => { const [x, y, z] = centre(), [lon, lat] = px2ll(x, y); return `?lat=${lat.toFixed(5)}&lng=${lon.toFixed(5)}&zoom=${z.toFixed(2)}`; };
  const shareUrl = () => location.origin + location.pathname + (current ? '#' + current.slug : viewQuery());
  let urlT = 0;
  function writeUrl() {
    clearTimeout(urlT);
    urlT = setTimeout(() => { if (D && opened) history.replaceState(null, '', current ? location.pathname + '#' + current.slug : viewQuery()); }, 500);
  }
  v.addHandler('animation-finish', writeUrl);
  const PRI = { heritage: 0, coast: 1, landmarks: 1, areas: 2 };
  let declT = 0;
  function declutter() {            // greedy: keep the current place, then landmarks before neighbourhoods; hide any pin that would overlap
    if (!D || !D.places[0].pin) return;
    const kept = [], order = [...D.places].sort((a, b) => (b === current) - (a === current) || PRI[a.cat] - PRI[b.cat] || a.n - b.n);
    for (const p of order) {
      const r = p.pin.getBoundingClientRect(), box = [r.left - 4, r.top - 4, r.right + 4, r.bottom + 4];
      const hit = p !== current && kept.some(k => box[0] < k[2] && box[2] > k[0] && box[1] < k[3] && box[3] > k[1]);
      p.pin.classList.toggle('hide', hit); if (!hit) kept.push(box);
    }
  }
  v.addHandler('update-viewport', () => { cancelAnimationFrame(declT); declT = requestAnimationFrame(declutter); });

  function setLayer(on) {
    aiOn = on; const it = aiItem(); if (it) it.setOpacity(on ? 1 : 0);
    const b = tool('layer'); b.setAttribute('aria-pressed', on);
    b.title = on ? 'Showing the AI pixel art. Switch to the procedural drawing (L)' : 'Showing the procedural drawing. Switch to the AI pixel art (L)';
  }
  v.addOnceHandler('open', () => {
    opened = true;
    fetch(CFG.ai, { method: 'HEAD' }).then(r => {
      if (!r.ok) { tool('layer').hidden = true; return; }
      v.addTiledImage({ tileSource: CFG.ai, x: 0, width: 1, success: () => setLayer(aiOn) });
    }).catch(() => { tool('layer').hidden = true; });
    ready();
  });

  // ---------------------------------------------------------------- tools
  const TOOLS = [['search', 'Search'], ['places', 'Places'], 0, ['out', 'Out'], ['in', 'In'], ['full', 'Full'], 0,
    ['layer', 'AI art'], ['share', 'Share'], ['ride', 'Ride'], ['report', 'Report'], ['about', 'About'], 0, ['collapse', '']];
  const nav = $('.tools');
  nav.innerHTML = TOOLS.map(t => !t ? '<i class="sep" aria-hidden="true"></i>' :
    `<button class="tool${t[0] === 'search' ? ' tool-search' : ''}" type="button" data-tool="${t[0]}"${['ride', 'report'].includes(t[0]) ? ' hidden' : ''}
      aria-label="${t[1] || 'Hide tools'}">${icon(t[0] === 'collapse' ? 'chev' : t[0])}${t[1] ? `<span class="lbl">${t[1]}</span>` : ''}</button>`).join('');
  const tool = n => nav.querySelector(`[data-tool="${n}"]`);
  tool('full').hidden = !document.documentElement.requestFullscreen;
  tool('search').title = 'Search (/)'; tool('places').title = 'Places on this map (P)'; tool('full').title = 'Full screen (F)'; tool('about').title = 'About this map';
  tool('in').title = 'Zoom in'; tool('out').title = 'Zoom out'; tool('share').title = 'Share a link to this view';
  if (store.get('ic-tools') === 'collapsed') nav.classList.add('collapsed'), tool('collapse').setAttribute('aria-label', 'Show tools');
  nav.addEventListener('click', e => {
    const b = e.target.closest('[data-tool]'); if (!b) return;
    const t = b.dataset.tool;
    if (['in', 'out', 'ride'].includes(t)) stopFly();
    if (t === 'search') openSearch();
    if (t === 'places') dockMode === 'places' || dockMode === 'card' ? closeDock() : showPlaces();
    if (t === 'in' || t === 'out') { v.viewport.zoomBy(t === 'in' ? 1.6 : 1 / 1.6); v.viewport.applyConstraints(); }
    if (t === 'full') document.fullscreenElement ? document.exitFullscreen() : document.documentElement.requestFullscreen().catch(() => {});
    if (t === 'layer') setLayer(!aiOn);
    if (t === 'share') share();
    if (t === 'about') dockMode === 'about' ? closeDock() : showAbout();
    if (t === 'collapse') { const c = nav.classList.toggle('collapsed'); store.set('ic-tools', c ? 'collapsed' : ''); b.setAttribute('aria-label', c ? 'Show tools' : 'Hide tools'); }
  });
  function syncTools() {
    tool('places').setAttribute('aria-pressed', dockMode === 'places' || dockMode === 'card');
    tool('about').setAttribute('aria-pressed', dockMode === 'about');
  }

  // ---------------------------------------------------------------- places: pins, strip, dock
  // ---------------------------------------------------------------- locator: Greater Chennai laid flat, north up, with the current view as its ground footprint
  function miniMap() {
    const M = D.mini, box = $('.mini'); if (!M || !box) return;
    const [a, b, c, d, e, f] = M.A, det = a * e - b * d, img = $('img', box), poly = $('polygon', box), dot = $('circle', box);
    img.src = M.img; $('svg', box).setAttribute('viewBox', `0 0 ${M.w} ${M.h}`); box.hidden = false;
    const toMini = (x, y) => { const E = (e * (x - c) - b * (y - f)) / det, N = (a * (y - f) - d * (x - c)) / det;     // map px -> UTM -> locator px
      return [(E - M.e[0]) / (M.e[1] - M.e[0]) * M.w, (M.n[1] - N) / (M.n[1] - M.n[0]) * M.h]; };
    const toPx = (u, w) => { const E = M.e[0] + u * (M.e[1] - M.e[0]), N = M.n[1] - w * (M.n[1] - M.n[0]); return [a * E + b * N + c, d * E + e * N + f]; };
    let t = 0;
    const draw = () => {
      const r = v.viewport.getBounds(true), it = base();
      const pts = [[r.x, r.y], [r.x + r.width, r.y], [r.x + r.width, r.y + r.height], [r.x, r.y + r.height]]
        .map(([x, y]) => { const q = it.viewportToImageCoordinates(x, y); return toMini(q.x, q.y); });
      poly.setAttribute('points', pts.map(q => q.map(n => n.toFixed(1)).join(',')).join(' '));
      const span = Math.max(...pts.map(q => Math.hypot(q[0] - pts[0][0], q[1] - pts[0][1])));
      dot.setAttribute('cx', (pts.reduce((s, q) => s + q[0], 0) / 4).toFixed(1)); dot.setAttribute('cy', (pts.reduce((s, q) => s + q[1], 0) / 4).toFixed(1));
      dot.style.visibility = span < 28 ? 'visible' : 'hidden';                  // zoomed right in, the footprint is a speck: mark it
    };
    v.addHandler('update-viewport', () => { cancelAnimationFrame(t); t = requestAnimationFrame(draw); });
    draw();
    let drag = null;                                                              // a click flies there, a drag pans live
    const at = ev => { const r = img.getBoundingClientRect(); return toPx((ev.clientX - r.left) / r.width, (ev.clientY - r.top) / r.height); };
    box.addEventListener('pointerdown', ev => { drag = { x: ev.clientX, y: ev.clientY, moved: false }; box.setPointerCapture(ev.pointerId); ev.preventDefault(); });
    box.addEventListener('pointermove', ev => {
      if (!drag || (!drag.moved && Math.hypot(ev.clientX - drag.x, ev.clientY - drag.y) < 4)) return;
      drag.moved = true; box.classList.add('dragging'); const [x, y] = at(ev); flyTo(x, y, centre()[2], true);
    });
    box.addEventListener('pointerup', ev => { if (drag && !drag.moved) { const [x, y] = at(ev); flyTo(x, y, centre()[2]); } drag = null; box.classList.remove('dragging'); });
    box.addEventListener('pointercancel', () => { drag = null; box.classList.remove('dragging'); });
  }
  function ready() {
    if (!D || !opened) return;
    for (const p of D.places) {
      const el = document.createElement('div'); el.className = 'pin'; el.title = p.name;
      el.innerHTML = `<span class="b">${p.n}</span><i></i>`;
      v.addOverlay({ element: el, location: base().imageToViewportCoordinates(p.x, p.y), placement: OpenSeadragon.Placement.BOTTOM });
      new OpenSeadragon.MouseTracker({ element: el, clickHandler: () => openPlace(p) });
      p.pin = el;
    }
    const q = new URLSearchParams(location.search), h = decodeURIComponent(location.hash.slice(1));
    const lat = parseFloat(q.get('lat')), lng = parseFloat(q.get('lng')), z = parseFloat(q.get('zoom'));
    const hit = h && (D.places.find(p => p.slug === h) || D.places.find(p => p.slug.startsWith(h)));
    if (Number.isFinite(lat) && Number.isFinite(lng)) { const [x, y] = ll2px(lng, lat); flyTo(x, y, Number.isFinite(z) ? z : 0.8, true); }
    else if (hit) openPlace(hit, true);
    else { const [x, y] = ll2px(80.262, 13.058); flyTo(x, y, 0.32, true); }     // open on the old city: Triplicane, Chepauk and the Marina

    miniMap();
  }
  fetch(CFG.data).then(r => r.json()).then(d => {
    D = d; D.places.forEach(p => { p.k = `${norm(p.name)} ${norm(p.ta)} ${norm(p.area)}`; });
    $('.strip-track').innerHTML = D.places.map(p => `<button class="card-s" type="button" data-n="${p.n}" aria-label="${p.n}. ${esc(p.name)}">
      <img src="${p.img}" alt="" width="150" height="88" loading="lazy" decoding="async"><span class="num">${p.n}</span>
      <span class="t"><span lang="ta">${esc(p.ta)}</span><b>${esc(p.name)}</b></span></button>`).join('');
    ready();
  });
  $('.strip-track').addEventListener('click', e => { const b = e.target.closest('.card-s'); if (b) openPlace(byN(+b.dataset.n)); });
  $$('.strip-nav').forEach(b => { b.onclick = () => { const t = $('.strip-track'); t.scrollBy({ left: +b.dataset.dir * t.clientWidth * 0.85 }); }; });

  function setCurrent(p) {
    if (current && current.pin) current.pin.classList.remove('on');
    current = p; if (p && p.pin) p.pin.classList.add('on');
    $$('.card-s').forEach(c => c.classList.toggle('on', !!p && +c.dataset.n === p.n));
    const c = p && $(`.card-s[data-n="${p.n}"]`), t = $('.strip-track');
    if (c) t.scrollTo({ left: c.offsetLeft - (t.clientWidth - c.offsetWidth) / 2 });
  }
  function showDock(mode, html) {
    const was = !dock.hidden; dockMode = mode; dock.innerHTML = html; dock.hidden = false;
    document.body.classList.add('dock-open');
    if (!was) { dock.classList.add('enter'); requestAnimationFrame(() => requestAnimationFrame(() => dock.classList.remove('enter'))); }
    $('.dock-body', dock).scrollTop = 0; syncTools();
  }
  function closeDock() {
    dock.hidden = true; dockMode = null; document.body.classList.remove('dock-open'); setCurrent(null); syncTools(); writeUrl();
  }
  const head = (h2, ta) => `<div class="dock-h"><h2>${h2}<span lang="ta">${ta}</span></h2><button class="icon-btn" type="button" data-act="close" aria-label="Close">${icon('x')}</button></div>`;

  function showPlaces() {
    setCurrent(null);
    const groups = Object.entries(D.cats).map(([k, [en, ta]]) => {
      const ps = D.places.filter(p => p.cat === k);
      return `<h3>${en}<span lang="ta">${ta}</span></h3><ol class="plist">${ps.map(p => `<li><button class="pl" type="button" data-n="${p.n}">
        <span class="num">${p.n}</span><span class="t"><b>${esc(p.name)}</b><span lang="ta">${esc(p.ta)}</span></span><span class="area">${esc(p.area)}</span></button></li>`).join('')}</ol>`;
    }).join('');
    showDock('places', `${head('Places on this map', 'வரைபடத்தில் உள்ள இடங்கள்')}
      <div class="dock-body"><p class="lead">${D.places.length} places, numbered from Ennore in the north to Mahabalipuram in the south.</p>${groups}</div>`);
    const it = base(), xs = D.places.map(p => p.x), ys = D.places.map(p => p.y);
    const a = it.imageToViewportCoordinates(Math.min(...xs), Math.min(...ys)), b = it.imageToViewportCoordinates(Math.max(...xs), Math.max(...ys));
    const pad = (b.x - a.x) * 0.08, wide = !mobile() ? (b.x - a.x) * 0.45 : 0;    // leave room for the dock on the left
    const top = (b.y - a.y) * 0.14;                                                // and under the toolbar
    v.viewport.fitBounds(new OpenSeadragon.Rect(a.x - pad - wide, a.y - pad - top, b.x - a.x + 2 * pad + wide, b.y - a.y + 2 * pad + top));
    writeUrl();
  }
  function openPlace(p, instant) {
    if (!p) return;
    clearSpot(); setCurrent(p);
    const N = D.places.length, prev = byN(p.n === 1 ? N : p.n - 1), next = byN(p.n === N ? 1 : p.n + 1);
    showDock('card', `<div class="dock-h"><button class="back" type="button" data-act="places">${icon('left')}All places</button>
        <button class="icon-btn" type="button" data-act="close" aria-label="Close">${icon('x')}</button></div>
      <div class="dock-body card">
        <div class="sign"><span class="num">${p.n}</span><span class="sign-t"><span class="sign-ta" lang="ta">${esc(p.ta)}</span><span class="sign-en">${esc(p.name)}</span></span></div>
        <p class="meta">${esc(p.area)} · ${esc(D.cats[p.cat][0])}</p>
        <img class="pic" src="${p.img}" alt="${esc(p.name)} as drawn on this map" width="640" height="400">
        <p class="blurb">${esc(p.blurb)}</p>${D.reviewed ? '' : '<p class="draft">Draft text, awaiting review.</p>'}
        <div class="coords"><span>${fmtLL(p.lat, p.lon)}</span><button class="pillbtn" type="button" data-act="copy">${icon('copy')}Copy</button></div>
        <div class="acts"><button class="pillbtn primary" type="button" data-act="share">${icon('share')}Share this place</button></div>
      </div>
      <div class="dock-f"><button type="button" data-act="go" data-n="${prev.n}" aria-label="Previous place: ${esc(prev.name)}">${icon('left')}<span>${esc(prev.name)}</span></button>
        <button type="button" data-act="go" data-n="${next.n}" aria-label="Next place: ${esc(next.name)}"><span>${esc(next.name)}</span>${icon('chev')}</button></div>`);
    flyTo(p.x, p.y, 0.9, instant); writeUrl();
  }
  function showAbout() {
    setCurrent(null);
    showDock('about', `${head('About this map', 'இந்த வரைபடம் பற்றி')}<div class="dock-body about">
      <p>Greater Chennai as one pixel-art map you can zoom right into, about 60 km of coast from Ennore Port in the north to Mahabalipuram in the south.</p>
      <h3>How it's made</h3>
      <p>Every building, road, lake and tree starts from open data: OpenStreetMap and Overture building footprints, Google Open Buildings heights and a satellite map of tree canopy. A program draws that data as a plain isometric map, then an AI image model (Google's Nano Banana) repaints it tile by tile in pixel art, checked against the drawing so things stay where they are.</p>
      <p>The AI adds what the data can't know, such as rooftop clutter, people, traffic and shop signs, so small details are imagined. Open sea is one painted texture, not traced. Switch off <b>AI art</b> in the tools to see the plain drawing underneath.</p>
      <h3>Getting around</h3>
      <div class="keys"><span>Drag, scroll or pinch</span><span>Move and zoom</span><span><kbd>/</kbd></span><span>Search places, streets or lat, long</span>
        <span><kbd>P</kbd></span><span>Places on this map</span><span><kbd>L</kbd></span><span>AI art on or off</span><span><kbd>F</kbd></span><span>Full screen</span><span><kbd>Esc</kbd></span><span>Close</span></div>
      <h3>Data and credits</h3>
      <ul><li>Map data © <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors (ODbL)</li>
        <li>Building footprints: <a href="https://overturemaps.org">Overture Maps Foundation</a></li>
        <li>Building heights: Google Open Buildings 2.5D (CC BY 4.0)</li>
        <li>Tree canopy: Meta and World Resources Institute (CC BY 4.0); beaches: ESA WorldCover (CC BY 4.0)</li>
        <li>Type: Baloo Thambi 2, Mukta Malar, Hind Madurai and Silkscreen (SIL Open Font License)</li>
        <li>Viewer: <a href="https://openseadragon.github.io">OpenSeadragon</a></li></ul></div>`);
    writeUrl();
  }
  dock.addEventListener('click', e => {
    const b = e.target.closest('[data-act], .pl'); if (!b) return;
    if (b.classList.contains('pl')) return openPlace(byN(+b.dataset.n));
    const a = b.dataset.act;
    if (a === 'close') closeDock();
    if (a === 'places') showPlaces();
    if (a === 'go') openPlace(byN(+b.dataset.n));
    if (a === 'copy' && current) copy(`${current.lat}, ${current.lon}`, 'Coordinates copied');
    if (a === 'share') share();
  });
  dock.addEventListener('mouseover', e => {      // point at the pin of the place under the cursor
    const b = e.target.closest('.pl'); $$('.pin.hint').forEach(p => p.classList.remove('hint'));
    if (b) { const p = byN(+b.dataset.n); if (p && p.pin) p.pin.classList.add('hint'); }
  });

  // ---------------------------------------------------------------- share
  let toastT = 0;
  function toast(msg) { const t = $('.toast'); t.textContent = msg; t.classList.add('show'); clearTimeout(toastT); toastT = setTimeout(() => t.classList.remove('show'), 1800); }
  function copy(text, msg) {
    const fallback = () => { const ta = Object.assign(document.createElement('textarea'), { value: text }); document.body.appendChild(ta); ta.select();
      try { document.execCommand('copy'); toast(msg); } catch { toast('Copy failed. Long-press the address bar to copy instead.'); } ta.remove(); };
    if (navigator.clipboard) navigator.clipboard.writeText(text).then(() => toast(msg), fallback); else fallback();
  }
  async function share() {
    if (!D) return;
    const url = shareUrl(), title = current ? `${current.name} · Isometric Chennai` : 'Isometric Chennai';
    if (navigator.share && matchMedia('(pointer: coarse)').matches) { try { await navigator.share({ title, url }); return; } catch (e) { if (e.name === 'AbortError') return; } }
    copy(url, 'Link copied');
  }

  // ---------------------------------------------------------------- search
  function norm(s) { return String(s || '').toLowerCase().normalize('NFKD').replace(/[̀-ͯ]/g, '').replace(/[^\p{L}\p{N}\p{M}]+/gu, ' ').trim(); }
  const score = (k, q) => k.startsWith(q) ? 0 : (' ' + k).includes(' ' + q) ? 1 : k.includes(q) ? 2 : -1;
  const what = s => { s = String(s).replace(/^an? /, ''); return s.charAt(0).toUpperCase() + s.slice(1); };
  let index = null, hits = [], sel = -1, searchT = 0, spot = null;
  const loadIndex = () => index || (index = fetch(CFG.search).then(r => r.json()).then(d => {
    d.areas.forEach(a => { a.k = `${norm(a[0])} ${norm(a[1])}`; }); d.streets.forEach(s => { s.k = `${norm(s[0])} ${norm(s[1])}`; });
    d.pois.forEach(p => { p.k = norm(p[0]); }); return d; }));
  const KIND = { suburb: 'Neighbourhood', neighbourhood: 'Neighbourhood', quarter: 'Neighbourhood', village: 'Village', hamlet: 'Village', town: 'Town' };
  const uniq = (list, key) => { const s = new Set(); return list.filter(e => { const k = key(e); return !s.has(k) && s.add(k); }); };
  const take = (list, q, n) => list.map(e => [score(e.k, q), e]).filter(a => a[0] >= 0).sort((a, b) => a[0] - b[0]).slice(0, n).map(a => a[1]);
  async function runSearch() {
    const raw = input.value.trim(), q = norm(raw); sel = -1;
    if (!q || !D) { hits = []; results.hidden = true; return; }
    const out = [], ll = raw.match(/^(-?\d{1,3}(?:\.\d+)?)\s*[,\s]\s*(-?\d{1,3}(?:\.\d+)?)$/);
    if (ll) {
      let lat = +ll[1], lon = +ll[2]; if (lat > 60 && lon < 60) [lat, lon] = [lon, lat];
      const b = D.geo.bbox;
      if (lon >= b[0] - 0.02 && lon <= b[2] + 0.02 && lat >= b[1] - 0.02 && lat <= b[3] + 0.02) {
        const [x, y] = ll2px(lon, lat); out.push({ kind: 'coord', title: `${lat.toFixed(5)}, ${lon.toFixed(5)}`, sub: 'Go to these coordinates', x, y, z: 1.2 });
      } else out.push({ kind: 'none', title: 'Outside this map', sub: 'It covers 12.59 to 13.29° N, 80.13 to 80.37° E' });
    }
    take(D.places, q, 4).forEach(p => out.push({ kind: 'place', p, title: p.name, sub: `${p.ta} · ${p.area}` }));
    hits = out.slice(); render();
    const ix = await loadIndex(); if (norm(input.value.trim()) !== q) return;
    take(ix.areas, q, 3).forEach(a => out.push({ kind: 'area', title: a[0], sub: [a[1], KIND[a[2]] || 'Area'].filter(Boolean).join(' · '), x: a[3], y: a[4], z: 0.45 }));
    uniq(take(ix.streets, q, 12), s => s[0] + s[5]).slice(0, 5).forEach(s => out.push({ kind: 'street', title: s[0], sub: [s[5] || 'Street', s[1]].filter(Boolean).join(' · '), x: s[3], y: s[4], z: 1.0 }));
    take(ix.pois, q, 5).forEach(p => out.push({ kind: 'poi', title: p[0], sub: [what(p[1]), p[4]].filter(Boolean).join(' · '), x: p[2], y: p[3], z: 1.4 }));
    hits = out; render();
  }
  function render() {
    results.hidden = false;
    results.innerHTML = hits.length ? hits.map((h, i) => `<button class="row" type="button" role="option" id="hit${i}" aria-selected="${i === sel}" data-i="${i}">
      ${h.kind === 'place' ? `<span class="num">${h.p.n}</span>` : icon({ street: 'road', poi: 'poi', area: 'area' }[h.kind] || 'target')}
      <span class="t"><b>${esc(h.title)}</b><span>${esc(h.sub)}</span></span></button>`).join('')
      : '<div class="empty">No matches. Try a place, a street, or coordinates like 13.0500, 80.2824.</div>';
    input.setAttribute('aria-activedescendant', sel >= 0 ? `hit${sel}` : '');
  }
  function clearSpot() { if (spot) { v.removeOverlay(spot); spot = null; } }
  function pick(h) {
    if (!h || h.kind === 'none') return;
    closeSearch(); input.blur();
    if (h.kind === 'place') return openPlace(h.p);
    if (dockMode === 'card') closeDock();
    clearSpot(); spot = document.createElement('div'); spot.className = 'spot'; spot.innerHTML = `<b>${esc(h.title)}</b><i></i><u></u>`;
    v.addOverlay({ element: spot, location: base().imageToViewportCoordinates(h.x, h.y), placement: OpenSeadragon.Placement.BOTTOM });
    flyTo(h.x, h.y, h.z);
  }
  function openSearch() { document.body.classList.add('searching'); input.focus(); if (input.value) runSearch(); }
  function closeSearch() { results.hidden = true; document.body.classList.remove('searching'); }
  input.addEventListener('focus', () => { loadIndex(); if (input.value.trim()) runSearch(); });
  input.addEventListener('input', () => { clearTimeout(searchT); searchT = setTimeout(runSearch, 110); });
  input.addEventListener('keydown', e => {
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { e.preventDefault(); if (!hits.length) return; sel = (sel + (e.key === 'ArrowDown' ? 1 : -1) + hits.length) % hits.length; render(); }
    if (e.key === 'Escape') { e.stopPropagation(); closeSearch(); input.blur(); }
  });
  $('.search').addEventListener('submit', e => { e.preventDefault(); pick(hits[sel] || hits.find(h => h.kind !== 'none')); });
  results.addEventListener('click', e => { const b = e.target.closest('.row'); if (b) pick(hits[+b.dataset.i]); });
  document.addEventListener('pointerdown', e => { if (!e.target.closest('.topright')) { results.hidden = true; if (!input.value) document.body.classList.remove('searching'); } });

  addEventListener('keydown', e => {
    if (e.target.matches('input, textarea') || e.metaKey || e.ctrlKey || e.altKey) return;
    if (e.key === '/') { e.preventDefault(); openSearch(); }
    else if (e.key === 'p' || e.key === 'P') tool('places').click();
    else if (e.key === 'l' || e.key === 'L') { if (!tool('layer').hidden) setLayer(!aiOn); }
    else if ((e.key === 'f' || e.key === 'F') && !tool('full').hidden) tool('full').click();
    else if (e.key === 'Escape') { if (!results.hidden) closeSearch(); else if (spot) clearSpot(); else if (!dock.hidden) closeDock(); }
  });

  // ---------------------------------------------------------------- visitors (needs /api/presence; hidden without it)
  const pres = $('.presence');
  let counts = null, sid = store.get('ic-sid');
  if (!sid) { sid = (crypto.randomUUID ? crypto.randomUUID() : Math.random().toString(36).slice(2) + Date.now().toString(36)); store.set('ic-sid', sid); }
  function drawPresence() {
    if (!counts) return; pres.hidden = false;
    const f = n => n.toLocaleString('en-IN');           // Indian grouping: 1,23,456
    pres.querySelector('span').innerHTML = `<b>${f(counts.live)}</b> here now <i class="sep">·</i> <b>${f(counts.total)}</b> ${counts.total === 1 ? 'visitor' : 'visitors'}`;
    pres.classList.toggle('live', counts.live > 0); pres.title = 'People on the map in the last minute, and everyone who has visited';
  }
  function beat() {
    if (document.hidden) return;
    fetch('/api/presence', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ sid }) })
      .then(r => r.ok ? r.json() : null).then(c => { if (c && Number.isFinite(c.total)) { counts = c; drawPresence(); } }).catch(() => {});
  }
  beat(); setInterval(beat, 30000); document.addEventListener('visibilitychange', beat);
})();
