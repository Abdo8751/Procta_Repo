/* PROCTA phone dashboard. Vanilla JS, no build step.
   Newest alert = big card (frames cycle like a short clip); older alerts = compact list; OK / Ignore per alert.
   Live updates by Server-Sent Events, falling back to polling every 3 s. */
(() => {
  'use strict';
  const B = document.body;
  const TOKEN = B.dataset.token, NAME = B.dataset.name, CREATED = new Date(B.dataset.created).getTime();
  const API = `/api/s/${TOKEN}`;
  const ICON = { phone: '📱', head: '👀', exchange: '📄', move: '🔄', other: '⚠️' };
  const FRAME_MS = 700;

  const S = {
    alerts: [], filter: 'pending', expanded: null, heroId: null, maxId: 0, first: true,
    frame: new Map(), paused: new Set(), detailsOpen: new Set(), conn: 'off', pollTimer: null,
    toastTimer: null, undoId: null,
  };
  const $ = id => document.getElementById(id);
  const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

  // ------------------------------------------------------------ helpers
  function ago(iso) {
    const s = Math.max(0, Math.round((Date.now() - new Date(iso).getTime()) / 1000));
    if (s < 60) return `${s} s ago`;
    if (s < 3600) return `${Math.floor(s / 60)} min ago`;
    return `${Math.floor(s / 3600)} h ago`;
  }
  function hms(ms, long) {
    const s = Math.max(0, Math.floor(ms / 1000));
    const p = [Math.floor(s / 3600), Math.floor((s % 3600) / 60), s % 60].map(v => String(v).padStart(2, '0'));
    return long || s >= 3600 ? p.join(':') : p.slice(1).join(':');
  }
  function seatSub(a) {
    if (a.row && a.col) return `Row ${a.row}, seat ${a.col}`;
    return a.point ? `View ${esc(a.point)}` : '';
  }
  function seatMap(a) {
    if (!(a.row && a.col && a.rows && a.cols)) return '';
    let cells = '<i class="front"></i>';
    for (let r = 1; r <= a.rows; r++)
      for (let c = 1; c <= a.cols; c++) cells += `<i class="${r === a.row && c === a.col ? 'me' : ''}"></i>`;
    return `<div class="seatmap" style="grid-template-columns:repeat(${a.cols},1fr)" aria-label="seat map, front at the top">${cells}</div>`;
  }
  function media(a, lazy) {
    const fr = a.frames || [];
    if (!fr.length) return '<div class="media"></div>';
    const i = Math.min(S.frame.get(a.id) ?? fr.length - 1, fr.length - 1);
    const dots = fr.length > 1 ? `<div class="steps">${fr.map((_, k) => `<i class="${k === i ? 'on' : ''}"></i>`).join('')}</div>` : '';
    return `<div class="media" data-play="${a.id}" role="img" aria-label="${fr.length} frames of the behaviour; tap to pause">
      <img src="/media/${TOKEN}/${esc(fr[i])}" alt="" ${lazy ? 'loading="lazy"' : ''} decoding="async">
      ${dots}${S.paused.has(a.id) ? '<span class="paused">paused</span>' : ''}</div>`;
  }
  function details(a) {
    const open = S.detailsOpen.has(a.id) ? ' open' : '';
    const f = v => v == null ? '–' : v;
    return `<details class="more" data-det="${a.id}"${open}><summary>Details</summary><dl>
      <dt>Confidence</dt><dd>${a.confidence == null ? '–' : Number(a.confidence).toFixed(2)}</dd>
      <dt>Uncertainty</dt><dd>${esc(f(a.uncertainty))}</dd>
      <dt>Track</dt><dd>${esc(f(a.track_id))}</dd>
      <dt>Rule</dt><dd>${esc(f(a.config))}</dd>
      <dt>Behaviour</dt><dd>${f(a.t_start)} s → ${f(a.t_alert)} s${a.last_seen ? `, last seen ${a.last_seen} s` : ''}</dd>
      <dt>Received</dt><dd>${esc(new Date(a.created).toLocaleTimeString())}</dd>
      ${a.decided ? `<dt>Decided</dt><dd>${esc(new Date(a.decided).toLocaleTimeString())} (${a.time_to_decision_s} s)</dd>` : ''}
    </dl></details>`;
  }
  function decidedTag(a, cls) {
    if (!a.decision) return '';
    return a.decision === 'ok' ? `<div class="${cls} ok">✓ OK · checking</div>` : `<div class="${cls} ignore">✕ Ignored</div>`;
  }
  function bigButtons(a) {
    if (a.decision) return decidedTag(a, 'decided');
    return `<div class="actions">
      <button type="button" class="btn ok" data-act="ok" data-id="${a.id}">OK <small>checking</small></button>
      <button type="button" class="btn ign" data-act="ignore" data-id="${a.id}">Ignore <small>false alert</small></button></div>`;
  }
  function fullCard(a, cls) {
    const ext = a.sightings > 1 ? `<span class="extended">· seen ${a.sightings}×</span>` : '';
    return `<article class="card ${cls}" data-card="${a.id}">
      ${cls === 'hero' ? '<div class="label">Behaviour for review</div>' : ''}
      ${media(a, false)}
      <div class="body">
        <div class="seatline"><div><div class="seat">Seat ${esc(a.seat)}</div><div class="seatsub">${seatSub(a)}</div></div>${seatMap(a)}</div>
        <div class="what">${ICON[a.icon] || ICON.other} ${esc(a.reason || a.event_name || a.event)} · <span class="ago" data-ago="${esc(a.created)}">${ago(a.created)}</span>${ext}</div>
        ${bigButtons(a)}
        ${details(a)}
        ${cls === 'expanded' ? `<button type="button" class="btn ign" style="margin-top:10px;width:100%;min-height:48px;font-size:17px" data-collapse="${a.id}">Collapse ▲</button>` : ''}
      </div></article>`;
  }
  function compact(a) {
    const thumb = (a.frames || [])[a.frames.length - 1];
    const state = a.decision ? 'done' : 'pending';
    if (S.expanded === a.id) return `<div class="item ${state} open">${fullCard(a, 'expanded')}</div>`;
    const btns = a.decision ? decidedTag(a, 'tag') :
      `<div class="mini"><button type="button" class="btn ok" data-act="ok" data-id="${a.id}">OK</button>
       <button type="button" class="btn ign" data-act="ignore" data-id="${a.id}">Ignore</button></div>`;
    return `<div class="card item ${state}" data-expand="${a.id}"><div class="row">
      <div class="thumb">${thumb ? `<img src="/media/${TOKEN}/${esc(thumb)}" alt="" loading="lazy" decoding="async">` : ''}</div>
      <div class="info"><div class="t1">Seat ${esc(a.seat)}</div>
      <div class="t2">${ICON[a.icon] || ICON.other} ${esc(a.event_name || a.event)} · <span data-ago="${esc(a.created)}">${ago(a.created)}</span>${a.sightings > 1 ? ` · seen ${a.sightings}×` : ''}</div>${btns}</div>
    </div></div>`;
  }

  // ------------------------------------------------------------ render
  function render() {
    const all = [...S.alerts].sort((a, b) => b.id - a.id);
    const shownPending = all.filter(a => !a.decision).length;
    const pending = S.pendingAll != null && S.total > all.length ? S.pendingAll : shownPending;
    const pc = $('pending');
    pc.textContent = pending;
    pc.classList.toggle('zero', pending === 0);
    const hero = all[0];
    const scrolled = window.scrollY > 120;
    const before = document.documentElement.scrollHeight;
    if (!hero) {
      $('hero').innerHTML = `<div class="empty"><div class="check">✓</div><div class="big">All clear</div>
        <div>${esc(NAME)} · <span id="emptyel">${hms(Date.now() - CREATED, true)}</span> elapsed</div>
        <div style="margin-top:10px;font-size:16px">Alerts appear here when PROCTA sees behaviour for review.</div></div>`;
      $('list').innerHTML = '';
      $('listhead').hidden = true;
      return;
    }
    if (S.expanded === hero.id) S.expanded = null;
    $('hero').innerHTML = fullCard(hero, 'hero');
    const rest = all.slice(1).filter(a => S.filter === 'all' || !a.decision || a.id === S.expanded || a.id === S.undoId);
    $('listhead').hidden = all.length < 2;
    const MAX = 60;                                  // a frame-level flood can bring hundreds; keep the phone fast
    const hidden = Math.max(0, rest.length - MAX) + Math.max(0, (S.total || 0) - all.length);
    const more = hidden ? `<p class="empty" style="padding:16px">+ ${hidden} older alerts not shown</p>` : '';
    $('list').innerHTML = (rest.slice(0, MAX).map(compact).join('') + more) ||
      (all.length > 1 ? '<p class="empty" style="padding:20px">No earlier alerts waiting.</p>' : '');
    if (scrolled) window.scrollBy(0, document.documentElement.scrollHeight - before);   // do not jump
  }

  function onNew(newest, scrolled) {
    if (navigator.vibrate) { try { navigator.vibrate(200); } catch (_) { /* not allowed before a tap */ } }
    if (scrolled) $('newpill').hidden = false;
    S.heroId = newest;
  }

  // ------------------------------------------------------------ data
  let loading = null, again = false;
  function load() {                    // bursts of updates (a frame-level flood) collapse into one fetch at a time
    if (loading) { again = true; return loading; }
    loading = fetchAlerts().finally(() => {
      loading = null;
      if (again) { again = false; setTimeout(load, 400); }
    });
    return loading;
  }
  async function fetchAlerts() {
    try {
      const r = await fetch(`${API}/alerts`, { cache: 'no-store' });
      if (r.status === 404) return ended();
      const d = await r.json();
      const scrolled = window.scrollY > 120;
      const maxId = d.alerts.reduce((m, a) => Math.max(m, a.id), 0);
      const fresh = !S.first && maxId > S.maxId;
      S.alerts = d.alerts;
      S.maxId = maxId;
      S.total = d.total ?? d.alerts.length;
      S.pendingAll = d.pending;
      render();
      if (fresh) onNew(maxId, scrolled);
      S.first = false;
      if (S.conn === 'off') setConn('poll');
    } catch (_) { setConn('off'); }
  }
  function setConn(c) {
    S.conn = c;
    const d = $('dot');
    d.className = 'dot ' + (c === 'live' ? 'live' : c === 'poll' ? 'poll' : 'off');
    d.title = c === 'live' ? 'live' : c === 'poll' ? 'updating every 3 s' : 'offline - check the Wi-Fi';
  }
  function startPolling() {
    if (!S.pollTimer) S.pollTimer = setInterval(load, 3000);
  }
  function stopPolling() { clearInterval(S.pollTimer); S.pollTimer = null; }
  function connect() {
    if (!window.EventSource) { setConn('poll'); return startPolling(); }
    const es = new EventSource(`${API}/stream`);
    es.addEventListener('open', () => { setConn('live'); stopPolling(); load(); });
    es.addEventListener('changed', load);
    es.addEventListener('ended', () => { es.close(); ended(); });
    es.addEventListener('error', () => { if (S.conn === 'live') setConn('poll'); startPolling(); });
  }
  function ended() {
    stopPolling();
    document.querySelector('main').innerHTML = '<div class="notfound"><h1>Session ended</h1><p>This exam session is over. Decisions are saved on the laptop.</p></div>';
    $('dot').className = 'dot off';
  }

  async function decide(id, decision) {
    const a = S.alerts.find(x => x.id === id);
    if (!a) return;
    const prev = { decision: a.decision, decided: a.decided };
    a.decision = decision; a.decided = decision ? new Date().toISOString() : null;
    if (S.expanded === id && decision) S.expanded = null;
    S.undoId = decision ? id : null;
    render();
    try {
      const r = await fetch(`${API}/alerts/${id}/decision`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ decision }) });
      if (!r.ok) throw new Error(r.status);
      Object.assign(a, await r.json());
    } catch (_) {
      Object.assign(a, prev);
      toast('Not saved - check the connection', false);
      render();
      return;
    }
    if (decision) toast(`${decision === 'ok' ? '✓ OK' : '✕ Ignored'} · Seat ${a.seat}`, true, id);
  }
  function toast(text, undo, id) {
    $('toasttxt').textContent = text;
    $('undo').hidden = !undo;
    $('toast').hidden = false;
    S.undoId = undo ? id : null;
    clearTimeout(S.toastTimer);
    S.toastTimer = setTimeout(() => { $('toast').hidden = true; S.undoId = null; render(); }, undo ? 10000 : 4000);
  }

  // ------------------------------------------------------------ events
  document.addEventListener('click', e => {
    const t = e.target;
    const act = t.closest('[data-act]');
    if (act) { e.stopPropagation(); return decide(Number(act.dataset.id), act.dataset.act); }
    const play = t.closest('[data-play]');
    if (play) {
      const id = Number(play.dataset.play);
      S.paused.has(id) ? S.paused.delete(id) : S.paused.add(id);
      const a = S.alerts.find(x => x.id === id);
      if (a && S.paused.has(id)) S.frame.set(id, ((S.frame.get(id) ?? a.frames.length - 1) + 1) % a.frames.length);
      return render();
    }
    const col = t.closest('[data-collapse]');
    if (col) { S.expanded = null; return render(); }
    if (t.closest('details') || t.closest('summary')) return;
    const ex = t.closest('[data-expand]');
    if (ex) { S.expanded = Number(ex.dataset.expand); render(); document.querySelector(`[data-card="${S.expanded}"]`)?.scrollIntoView({ block: 'nearest', behavior: 'smooth' }); }
  });
  document.addEventListener('toggle', e => {
    const d = e.target.closest?.('[data-det]');
    if (!d) return;
    const id = Number(d.dataset.det);
    d.open ? S.detailsOpen.add(id) : S.detailsOpen.delete(id);
  }, true);
  $('undo').addEventListener('click', () => {
    const id = S.undoId;
    $('toast').hidden = true;
    clearTimeout(S.toastTimer);
    if (id != null) decide(id, null);
  });
  document.querySelectorAll('.seg button').forEach(b => b.addEventListener('click', () => {
    S.filter = b.dataset.filter;
    document.querySelectorAll('.seg button').forEach(x => x.classList.toggle('on', x === b));
    render();
  }));
  $('newpill').addEventListener('click', () => { $('newpill').hidden = true; window.scrollTo({ top: 0, behavior: 'smooth' }); });
  window.addEventListener('scroll', () => { if (window.scrollY < 60) $('newpill').hidden = true; }, { passive: true });

  // frames of the big card and the expanded card cycle like a short clip; everything else stays still
  setInterval(() => {
    for (const el of document.querySelectorAll('[data-play]')) {
      const id = Number(el.dataset.play);
      if (S.paused.has(id)) continue;
      const a = S.alerts.find(x => x.id === id);
      if (!a || !a.frames || a.frames.length < 2) continue;
      const i = ((S.frame.get(id) ?? a.frames.length - 1) + 1) % a.frames.length;
      S.frame.set(id, i);
      el.querySelector('img').src = `/media/${TOKEN}/${a.frames[i]}`;
      el.querySelectorAll('.steps i').forEach((d, k) => d.classList.toggle('on', k === i));
    }
  }, FRAME_MS);
  // clocks
  setInterval(() => {
    $('elapsed').textContent = hms(Date.now() - CREATED);
    const em = $('emptyel'); if (em) em.textContent = hms(Date.now() - CREATED, true);
    document.querySelectorAll('[data-ago]').forEach(el => { el.textContent = ago(el.dataset.ago); });
  }, 1000);
  document.addEventListener('visibilitychange', () => { if (!document.hidden) load(); });

  $('elapsed').textContent = hms(Date.now() - CREATED);
  load().then(connect);
})();
