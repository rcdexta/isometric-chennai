// Flag faults on the map: "Report issue", click the spot, say what's wrong. Pins stay on the map; serve.py saves them
// to ai_run_x/issues.json in AI-layer pixels so the fix pass can find the tiles. Local review only.
(() => {
  const KINDS = ['Seam', 'Sea', 'Wrong place', 'Looks off', 'Other'];
  document.head.insertAdjacentHTML('beforeend', `<style>
  #rep-btn { font: inherit; font-size: 11px; font-weight: 400; background: #4a4540; color: #f1e8d2; border: 0; border-radius: 4px; padding: 5px 9px; cursor: pointer; margin-top: 8px; display: block; }
  #rep-btn.on { background: #c8452d; } #rep-btn:disabled { opacity: .5; cursor: default; }
  #map.reporting .openseadragon-canvas { cursor: crosshair !important; }
  #rep-hint { top: 80px; left: 50%; transform: translateX(-50%); display: none; font-size: 12px; }
  .rep-pin { width: 22px; height: 22px; border-radius: 50%; background: #c8452d; color: #fff; font: 700 11px var(--f-text, system-ui);
    display: grid; place-items: center; border: 2px solid #fff; box-shadow: 0 1px 4px rgba(0,0,0,.5); cursor: pointer; }
  .rep-pin.draft { background: #e9c46a; color: #201e1c; }
  #rep-pop { position: absolute; z-index: 5; display: none; width: 270px; background: rgba(32,30,28,.96); color: #f1e8d2; border-radius: 8px;
    padding: 10px; font: 13px/1.45 var(--f-text, system-ui); box-shadow: 0 4px 16px rgba(0,0,0,.45); box-sizing: border-box; }
  #rep-pop b { display: block; margin-bottom: 6px; } #rep-pop p { margin: 0 0 6px; white-space: pre-wrap; } #rep-pop small { opacity: .6; }
  #rep-pop .kinds { display: flex; flex-wrap: wrap; gap: 4px; margin-bottom: 6px; }
  #rep-pop button { font: inherit; font-size: 11px; background: #4a4540; color: #f1e8d2; border: 0; border-radius: 4px; padding: 4px 8px; cursor: pointer; }
  #rep-pop button.on { background: #c8452d; } #rep-pop .go { background: #2d6a4f; }
  #rep-pop textarea { width: 100%; box-sizing: border-box; height: 54px; font: inherit; background: #1d1b19; color: #f1e8d2; border: 1px solid #4a4540; border-radius: 4px; padding: 5px; resize: vertical; }
  #rep-pop .row { display: flex; justify-content: flex-end; gap: 6px; margin-top: 6px; }
  </style>`);
  document.body.insertAdjacentHTML('beforeend', '<div id="rep-hint" class="hud">Click any spot that looks wrong · R toggles · Esc stops</div><div id="rep-pop"></div>');
  const v = window.viewer, map = document.getElementById('map'), hint = document.getElementById('rep-hint'), pop = document.getElementById('rep-pop');
  const tb = document.querySelector('[data-tool="report"]');                      // the new viewer's toolbar, when present
  const btn = tb || Object.assign(document.createElement('button'), { id: 'rep-btn' });
  if (!tb) (document.getElementById('layer') || document.getElementById('places')).after(btn);
  const Q = document.currentScript.dataset.map ? '?map=' + document.currentScript.dataset.map : '';   // x6.html keeps its own issue list
  const SID = (() => { try { return localStorage.getItem('ic-sid'); } catch { return null; } })();   // viewer.js's browser id: only it can take a report back
  let on = false, issues = [], kind = KINDS[0], draft = null, armed = false;   // armed once serve.py answers; never on the live site

  const W = () => v.world.getItemAt(0).source.dimensions.x * 2;            // AI layer is exactly twice the procedural one
  const toVp = it => new OpenSeadragon.Point(it.x / W(), it.y / W());
  const label = () => {
    if (tb) {
      tb.setAttribute('aria-pressed', on); tb.querySelector('.lbl').textContent = on ? 'Done' : 'Report'; tb.title = 'Flag a fault on the map (R)';
      const b = tb.querySelector('.badge') || tb.appendChild(Object.assign(document.createElement('span'), { className: 'badge' }));
      b.textContent = issues.length; b.hidden = !issues.length; return;
    }
    btn.textContent = on ? 'Done reporting' : `Report issue${issues.length ? ` (${issues.length} flagged)` : ''}`; btn.classList.toggle('on', on); };
  const setOn = x => { on = x; map.classList.toggle('reporting', on); hint.style.display = on ? 'block' : 'none'; if (!on) close(); label(); };
  btn.onclick = () => setOn(!on);

  function pinEl(text, cls, at) {
    const el = Object.assign(document.createElement('div'), { className: 'rep-pin ' + cls, textContent: text });
    v.addOverlay({ element: el, location: toVp(at), placement: OpenSeadragon.Placement.CENTER });
    return el;
  }
  function addPin(it) {
    it.el = pinEl(it.id, '', it); it.el.title = it.kind + (it.note ? ': ' + it.note : '');
    new OpenSeadragon.MouseTracker({ element: it.el, clickHandler: () => showIssue(it) });
  }
  function place(at) {                                                    // popover next to the spot, kept on screen
    const p = v.viewport.pixelFromPoint(toVp(at), true);
    pop.style.display = 'block';
    pop.style.left = Math.min(innerWidth - pop.offsetWidth - 8, Math.max(8, p.x + 16)) + 'px';
    pop.style.top = Math.min(innerHeight - pop.offsetHeight - 8, Math.max(8, p.y - 20)) + 'px';
  }
  function close() { pop.style.display = 'none'; if (draft) { v.removeOverlay(draft.el); draft = null; } }

  function openNew(at) {
    close(); draft = { ...at, el: pinEl('+', 'draft', at) };
    pop.innerHTML = `<b>What's wrong here?</b><div class="kinds">${KINDS.map(k => `<button data-k="${k}" class="${k === kind ? 'on' : ''}">${k}</button>`).join('')}</div>
      <textarea placeholder="Optional note, e.g. hard edge between tiles"></textarea>
      <div class="row"><button data-a="cancel">Cancel</button><button data-a="save" class="go">Save</button></div>`;
    place(at); pop.querySelector('textarea').focus();
  }
  function showIssue(it) {
    close();
    pop.innerHTML = `<b>#${it.n ?? it.id} · ${it.kind}</b>${it.note ? `<p></p>` : ''}<small>${it.at} · ${it.layer || 'ai'} layer</small>
      <div class="row"><button data-a="del">Delete</button><button data-a="close" class="go">Close</button></div>`;
    if (it.note) pop.querySelector('p').textContent = it.note;
    pop.dataset.id = it.id; place(it);
  }
  async function save() {
    const ai = v.world.getItemAt(1), body = { x: draft.x, y: draft.y, kind, note: pop.querySelector('textarea').value.trim(),
      zoom: +v.viewport.getZoom().toFixed(2), layer: ai && ai.getOpacity() > 0 ? 'ai' : 'procedural', sid: SID };
    const r = await fetch('/api/issues' + Q, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
    if (!r.ok) { const e = await r.json().catch(() => null); hint.textContent = (e && e.error && e.error.message) || 'Could not save that report.'; return; }
    const it = await r.json(); close(); issues.push(it); addPin(it); label();
  }
  async function del(id) {
    const r = await fetch('/api/issues/' + id + Q, { method: 'DELETE', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ sid: SID }) });
    if (!r.ok) { hint.textContent = 'Only the browser that flagged it can take it back.'; close(); return; }
    const it = issues.find(i => i.id === id); if (it) v.removeOverlay(it.el);
    issues = issues.filter(i => i.id !== id); close(); label();
  }
  pop.addEventListener('click', e => {
    const b = e.target.closest('button'); if (!b) return;
    if (b.dataset.k) { kind = b.dataset.k; pop.querySelectorAll('[data-k]').forEach(x => x.classList.toggle('on', x === b)); }
    if (b.dataset.a === 'save') save();
    if (b.dataset.a === 'cancel' || b.dataset.a === 'close') close();
    if (b.dataset.a === 'del') del(+pop.dataset.id);
  });
  pop.addEventListener('keydown', e => { if (e.key === 'Enter' && !e.shiftKey && draft) { e.preventDefault(); save(); } });
  v.addHandler('canvas-click', e => {
    if (!on || !e.quick || e.originalEvent.target.closest('.rep-pin')) return;
    e.preventDefaultAction = true;
    const vp = v.viewport.pointFromPixel(e.position);
    openNew({ x: Math.round(vp.x * W()), y: Math.round(vp.y * W()) });
  });
  addEventListener('keydown', e => {
    if (!armed || e.metaKey || e.ctrlKey || e.altKey) return;
    if (e.target.matches('input, textarea, select')) { if (e.key === 'Escape' && e.target.tagName === 'TEXTAREA') close(); return; }
    if (e.key === 'r') setOn(!on);
    if (e.key === 'Escape') { if (pop.style.display === 'block') close(); else if (on) setOn(false); }
  });
  const start = () => fetch('/api/issues' + Q).then(r => r.ok ? r.json() : Promise.reject(r.status)).then(list => {
    issues = list; list.forEach(addPin); label(); armed = true;
    if (tb) tb.hidden = false;
  }).catch(() => { if (tb) return; btn.textContent = 'Report issue (needs serve.py)'; btn.disabled = true; });
  if (v.world.getItemCount()) start(); else v.addOnceHandler('open', start);
})();
