// The page: the modes, the tabs and the reports; every job runs in the program's worker.
'use strict';

const $ = (sel, root) => (root || document).querySelector(sel);
const $$ = (sel, root) => Array.from((root || document).querySelectorAll(sel));

function el(tag, attrs, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k === 'class') e.className = v;
    else if (k === 'text') e.textContent = v;
    else if (k.startsWith('on')) e.addEventListener(k.slice(2), v);
    else e.setAttribute(k, v === true ? '' : v);
  }
  for (const kid of kids.flat()) {
    if (kid === null || kid === undefined || kid === false) continue;
    e.appendChild(typeof kid === 'string' ? document.createTextNode(kid) : kid);
  }
  return e;
}

function mb(n) { return (n / 1e6).toFixed(n >= 1e8 ? 0 : 1) + ' MB'; }
function clock(s) { s = Math.floor(s); return Math.floor(s / 60) + ':' + String(s % 60).padStart(2, '0'); }
function base(path) { return (path || '').split(/[\\/]/).pop(); }
const web = () => !!(state.hello && state.hello.web);
const WEB_LABELS = { 'Show in folder': 'Download the map', 'Show the report': 'Download the report',
  'Show the chain log': 'Download the chain log' };
const showLabel = what => web() ? WEB_LABELS[what] || 'Download' : what;
const folderButton = (path, what) => el('button', { class: 'btn', text: showLabel(what || 'Show in folder'),
  onclick: () => showFile(path) });
function showFile(path) {
  return Promise.resolve(api().open_folder(path)).catch(e => toast((e && e.message) || String(e), { bad: true }));
}
function status(text) {
  state.say = text;
  state.sayAt = Date.now();
  renderCat();
  setTimeout(renderCat, 10500);
}

function toast(text, opts) {
  opts = opts || {};
  const t = el('div', { class: 'toast' + (opts.bad ? ' bad' : '') },
    el('button', { class: 'x', title: 'Close', 'aria-label': 'Close', text: '\u00d7', onclick: () => t.remove() }),
    el('div', { text }));
  if (opts.actions) t.appendChild(el('div', { class: 'act' }, opts.actions.map(([label, fn]) =>
    el('button', { class: 'btn small', text: label, onclick: () => { t.remove(); fn(); } }))));
  $('#toasts').appendChild(t);
  if (!opts.sticky) setTimeout(() => t.remove(), opts.ms || 6000);
  return t;
}

let dialogSeq = 0;
function dialog(title, body, buttons) {
  return new Promise(resolve => {
    const before = document.activeElement;
    const close = value => { ov.remove(); if (before && before.focus) try { before.focus(); } catch (e) { }
      resolve(value); };
    const list = buttons || [['Close', null]];
    const id = 'dlg' + (++dialogSeq);
    const btns = list.map(([label, value, primary]) =>
      el('button', { class: 'btn' + (primary ? ' primary' : ''), text: label, onclick: () => close(value) }));
    const box = el('div', { class: 'dialog', role: 'dialog', 'aria-modal': 'true', 'aria-labelledby': id },
      el('h2', { id, text: title }), body, el('div', { class: 'buttons' }, btns));
    const ov = el('div', { class: 'overlay', onclick: e => { if (e.target === ov) close(null); },
      onkeydown: e => {
        if (e.key === 'Escape') { e.preventDefault(); close(null); }
        else if (e.key === 'Enter' && e.target.tagName === 'INPUT') {
          const main = list.findIndex(b => b[2]);
          if (main >= 0) { e.preventDefault(); close(list[main][1]); }
        }
      } }, box);
    document.body.appendChild(ov);
    setTimeout(() => { if (!box.contains(document.activeElement)) {
      const main = list.findIndex(b => b[2]);
      (btns[main >= 0 ? main : btns.length - 1] || box).focus();
    } }, 0);
  });
}

function showAbout() {
  if (web()) { location.href = 'about.html'; return; }
  const h = state.hello || {};
  const repo = h.repository;
  const link = (label, url) => el('button', { class: 'btn small', text: label,
    onclick: () => api().open_url(url) });
  const body = el('div', { class: 'about' },
    el('p', { class: 'muted', translate: 'no', text: 'v' + (h.version || '?') }),
    el('h3', { text: 'What this is' }),
    el('p', { text: 'Devo\'s Map Doctor opens protected Warcraft III maps, fixes what stops them on Reforged 3.0, ' +
      'prepares them for the World Editor and ports the maps of the KK and M16 platforms. It also checks whether a ' +
      'map runs on Reforged or on an older game, adds cheat packs and quality of life edits, translates maps and ' +
      'finds out why a map fails in the game (Diagnose reads the crash reports, the logs of a diagnostic copy and ' +
      'the replays). The window is in English and 16 other languages.' }),
    el('h3', { text: 'Privacy' }),
    el('ul', {},
      el('li', { text: 'Everything runs on this computer: your maps are never sent anywhere unless you tick the box ' +
        'of "Report a problem" (below), and the original map is never written.' }),
      el('li', { text: 'When it opens, the program asks GitHub whether a new version is out. The file name index and ' +
        'the data of the old game versions are downloaded only when they are needed and you accept.' }),
      el('li', { text: 'When a map has file names the shared name list does not know, the program offers to share ' +
        'them: a GitHub issue opens in your browser with the names of the files only (never the map, its name or ' +
        'its folder), and you decide whether to send it.' }),
      el('li', { text: '"Report a problem" opens a GitHub issue in your browser with the report filled in: you read ' +
        'it and decide whether to send it.' }),
      el('li', { text: 'In "Report a problem" you can also tick a box to send the open map to the Doctor\'s author ' +
        '(off by default). It goes only to the author, who uses it to fix the problem, and it is deleted after 30 ' +
        'days; the issue gets only a short code of it.' })),
    el('h3', { text: 'The command line' }),
    el('p', { text: 'Every action also runs from a terminal: doctor --help lists them. On Windows, doctor.exe appears next to ' +
      'the program the first time you open it; on Linux the program takes the commands itself.' }),
    el('h3', { text: 'Licenses' }),
    el('p', { text: 'The Doctor is open source under the MIT license. The parts of other projects it carries and ' +
      'their licenses are listed in THIRD_PARTY_NOTICES.txt (THIRD_PARTY_NOTICES-linux.txt on Linux), in each ' +
      'release.' }),
    el('div', { class: 'row', style: 'gap:8px;flex-wrap:wrap;margin-top:6px' },
      repo ? link('Project page', 'https://github.com/' + repo) : null,
      repo ? link('Releases', 'https://github.com/' + repo + '/releases') : null,
      link('Use it in the browser', 'https://doctor.devoltz.party')));
  dialog('About Devo\'s Map Doctor', body);
}

async function copyText(text) {
  try { await navigator.clipboard.writeText(text); return true; } catch (e) { }
  const ta = el('textarea', {}, text);
  document.body.appendChild(ta);
  ta.select();
  const ok = document.execCommand('copy');
  ta.remove();
  return ok;
}

function rgbaCanvas(img, maxSide) {
  const c = el('canvas', { width: img.width, height: img.height });
  const bytes = Uint8ClampedArray.from(atob(img.rgba), ch => ch.charCodeAt(0));
  c.getContext('2d').putImageData(new ImageData(bytes, img.width, img.height), 0, 0);
  if (maxSide && Math.max(img.width, img.height) > maxSide) c.style.width = maxSide + 'px';
  return c;
}

const GUIDE_SECTIONS = [['quests', 'Quests', 'The quest log and the objectives of each quest.'],
  ['items', 'Items, recipes and shops', 'The recipes, where each item comes from and what each shop sells.'],
  ['heroes', 'Heroes', 'The heroes the map offers and the abilities they learn.'],
  ['modes', 'Commands and choices', 'The chat commands, the choices of the dialogs and where the difficulty is read.'],
  ['atlas', 'Map', 'The minimap with pins: shops, heroes, items on the ground, units that drop items, trigger regions.']];

function mapState() {
  return {
    map: null, open: null, results: {}, lastError: null,
    pane: {},
    images: {}, imageData: {}, card: null, files: null, reforged: null,
    newNames: null,
    gameCheck: null,
    extras: { card: null, translation: null, models: null, modelNames: null, singlePlayer: null, portraits: null,
      dataPointers: null, kkTextures: null, disabledIcons: null, consoleSides: null, uabi: null, preload: null, attributes: null, gameOverrides: null, graphicsModes: null, requirements: null, modelPaths: null, fdf: null, slkObjects: null, lobbyImage: null, commentBlocks: null },
    trGroups: null, trSkip: new Set(), trReview: null, trOverride: null,
    cheatpacks: null, cheatPack: { id: null, options: {}, result: null },
    qol: null, qolOpt: {}, qolResult: null,
    saveCode: null, saveCodeName: '', saveCodeText: '', saveCodeRead: null, saveCodeState: null, saveCodeMade: null,
    rawcodes: null, recipes: null,
    editorVersion: 'reforged',
    portResult: null, portPackages: [], portTargets: null, portTarget: '',
    portB0: null,
    portTmo: null,
    diag: { mode: 'entry', result: null, logs: null, log: null, crashes: null, crash: null, replays: null, replay: null,
      checkMap: true },
    models: { maps: [], list: null, filter: '', mapFilter: -1, hidePortraits: false, page: 1, sel: new Set(),
      pick: null, preview: null, previewSeq: 0, original: false, result: null },
    guide: { sections: GUIDE_SECTIONS.map(x => x[0]), result: null, review: false },
    goal: null,
  };
}

const state = Object.assign({
  hello: null, settings: {},
  jobs: {}, running: null, cancelling: null, quietJobs: new Set(),
  gen: 0,
  tabState: {}, mode: null,
  say: '', sayAt: 0,
  mtQuality: 'best', trImages: false, cheatDurable: false,
  portMemory: true, portTextures: true, portIcons: true, portClassic: false, portOnLoad: false, portBalance: false,
  portGameFiles: false, portLossy: false, portEditorCopy: false,
  modelsTarget: 'reforged',
  jobLog: [], mtLog: null,
}, mapState());

const api = () => new Proxy(window.pywebview.api, { get(target, name) {
  const v = target[name];
  if (typeof v !== 'function') return v;
  return (...args) => {
    let r;
    try { r = v.apply(target, args); } catch (e) { throw tagApi(e, name); }
    return r && typeof r.then === 'function' ? r.then(null, e => { throw tagApi(e, name); }) : r;
  };
} });
function tagApi(e, name) {
  if (e && typeof e === 'object' && !e.api) { try { e.api = String(name); } catch (x) { } }
  return e;
}

const pendingEvents = {};

const STARTING = '(starting)', UPDATING = '(updating)';
const BUSY = 'Wait for the current job to finish, or cancel it.';

function jobPhase() {
  const r = state.running;
  return !r ? 'idle' : r === STARTING ? 'starting' : r === UPDATING ? 'updating' :
    state.cancelling === r ? 'cancelling' : 'running';
}

let timer = null;

function beginJob(label) {
  if (state.running) throw { busy: true, cancelled: true, message: BUSY };
  state.running = STARTING;
  $('#jobLabel').textContent = label;
  $('#jobTime').textContent = '0:00';
  $('#btnCancel').disabled = true;
  $('#jobCard').classList.remove('hidden');
  const t0 = Date.now();
  clearInterval(timer);
  timer = setInterval(() => { $('#jobTime').textContent = clock((Date.now() - t0) / 1000); renderCat(); }, 250);
  setBusy(true);
}

function jobStarted(id) {
  state.running = id;
  $('#btnCancel').disabled = false;
}

function endJob() {
  state.running = null;
  state.cancelling = null;
  clearInterval(timer);
  $('#jobCard').classList.add('hidden');
  $('#btnCancel').disabled = false;
  setBusy(false);
}

async function run(task, params, opts) {
  opts = opts || {};
  if (!opts.quiet) beginJob(opts.label || 'Working...');
  const gen = state.gen, tab = loadingTab;
  let id;
  try {
    id = await api().start(task, Object.assign({ map: state.map }, params || {}, opts.quiet ? { quiet: true } : {}));
  } catch (e) {
    if (!opts.quiet && state.running === STARTING) endJob();
    throw e;
  }
  const ex = (params || {}).extras || {};
  const key = task + (Object.keys(ex).length ? ':' + Object.keys(ex).filter(k => ex[k]).sort().join(',') : '');
  return new Promise((resolve, reject) => {
    state.jobs[id] = { task, key, resolve, reject, started: Date.now(), label: opts.label, quiet: opts.quiet, gen, tab,
      size: state.open ? state.open.size : null, path: '', seen: {}, ended: {}, count: null, rate: {} };
    if (opts.quiet) state.quietJobs.add(id);
    else jobStarted(id);
    const early = pendingEvents[id];
    if (early) { delete pendingEvents[id]; early.forEach(ev => window.doctor.onEvent(ev)); }
  });
}

window.doctor = {
  onEvent(ev) {
    if (ev.type === 'dropped') return openMap(ev.path);
    if (ev.type === 'update') return offerUpdate(ev.release);
    if (ev.type === 'index') return offerIndex(ev.release, ev.missing);
    if (ev.type === 'index_done') return toast('The file name index is ready.');
    if (ev.type === 'index_failed') return toast('The file name index could not be downloaded: ' + ev.message,
      { bad: true });
    const job = state.jobs[ev.job];
    if (!job) {
      if (!ev.job) return;
      const list = pendingEvents[ev.job] || (pendingEvents[ev.job] = []);
      list.push(ev);
      setTimeout(() => { if (pendingEvents[ev.job] === list) delete pendingEvents[ev.job]; }, 60000);
      return;
    }
    if (ev.type === 'plan') { if (ev.secs > 0 && Array.isArray(ev.stages)) job.plan = ev; return; }
    if (ev.type === 'mt_log') { noteMtLog(ev.job, job, ev); return; }
    if (ev.type === 'progress') {
      if (!job.quiet) noteScope(job, ev);
      if (!job.quiet && state.running === ev.job && state.cancelling !== ev.job) {
        $('#jobLabel').textContent = ev.label + (ev.total ? ' ' + ev.done + '/' + ev.total : '');
      }
      if (job.onProgress) job.onProgress(ev.label);
      return;
    }
    if (ev.type !== 'result' && ev.type !== 'cancelled' && ev.type !== 'error') return;
    delete state.jobs[ev.job];
    noteJobEnd(ev.job, job, ev);
    state.quietJobs.delete(ev.job);
    if (state.running === ev.job) endJob();
    const stale = job.gen !== state.gen;
    if (ev.type === 'result' && !stale) { if (!job.quiet) learnTime(job); job.resolve(ev.data); }
    else if (ev.type === 'cancelled' || stale) job.reject({ cancelled: true, kept: !!ev.kept,
      output: ev.output || null, message: 'Cancelled.' });
    else job.reject({ message: ev.message, trace: ev.trace });
  },
};


const BAR = 14;
function isPrefix(p, path) { return !p || path === p || path.startsWith(p + '/'); }

function noteScope(job, ev) {
  const now = (Date.now() - job.started) / 1000;
  const path = ev.path || '';
  if (path !== job.path) {
    for (const p of Object.keys(job.seen)) if (job.ended[p] === undefined && !isPrefix(p, path)) job.ended[p] = now;
    const parts = path ? path.split('/') : [];
    for (let i = 1; i <= parts.length; i++) {
      const p = parts.slice(0, i).join('/');
      if (job.seen[p] === undefined) job.seen[p] = now;
      else delete job.ended[p];
    }
    job.path = path;
  }
  if (ev.total) {
    const r = job.rate[path] || (job.rate[path] = { t: now, d: ev.done });
    job.count = { path, done: ev.done, total: ev.total, at: now, t0: r.t, d0: r.d };
  } else if (job.count && job.count.path !== path) job.count = null;
}

function jobMB(job) { return job.size ? Math.max(job.size / 1e6, 0.1) : 1; }

const FADE = 0.8;
function fitAdd(f, x, y) {
  const o = f || { w: 0, sx: 0, sy: 0, sxx: 0, sxy: 0 };
  return { w: o.w * FADE + 1, sx: o.sx * FADE + x, sy: o.sy * FADE + y, sxx: o.sxx * FADE + x * x,
    sxy: o.sxy * FADE + x * y };
}
function fitSecs(f, x) {
  if (!f || !(f.w > 0)) return null;
  const mx = f.sx / f.w, my = f.sy / f.w, vr = f.sxx / f.w - mx * mx, cv = f.sxy / f.w - mx * my;
  if (vr > Math.pow(0.25 * mx, 2)) {
    const b = Math.max(cv / vr, 0), a = Math.max(my - b * mx, 0);
    return a + b * x;
  }
  return my * Math.sqrt(x / Math.max(mx, 1e-6));
}

function learnTime(job) {
  const secs = (Date.now() - job.started) / 1000;
  if (secs < 1) return;
  const mb = jobMB(job);
  const timing = state.settings.timing = Object.assign({}, state.settings.timing);
  for (const k of new Set([job.key, job.task])) {
    const h = Object.assign({ n: 0, stagesv2: {}, inner: {} }, timing[k]);
    delete h.stages;
    delete h.scopes;
    const mix = (old, now) => old === undefined || old === null || !h.n ? now : old * 0.6 + now * 0.4;
    h.secs = mix(h.secs, secs);
    if (job.size) h.mbps = mix(h.mbps, secs / mb);
    const stages = Object.assign({}, h.stagesv2), inner = Object.assign({}, h.inner);
    const tops = new Set();
    for (const p of Object.keys(job.seen)) {
      const s = job.seen[p], e = job.ended[p] === undefined ? secs : job.ended[p];
      const parts = p.split('/');
      if (parts.length === 1) {
        tops.add(p);
        const old = stages[p] || {};
        stages[p] = { fit: fitAdd(old.fit, mb, e - s), order: mix(old.order, s / secs),
          occ: mix(old.occ === undefined ? 0 : old.occ, 1) };
      } else {
        const top = parts[0], ts = job.seen[top], te = job.ended[top] === undefined ? secs : job.ended[top];
        const span = Math.max(te - ts, 1e-6), old = inner[p];
        const iv = [(s - ts) / span, (e - ts) / span];
        inner[p] = old ? [mix(old[0], iv[0]), mix(old[1], iv[1])] : iv;
      }
    }
    for (const p of Object.keys(stages)) if (!tops.has(p)) stages[p] = Object.assign({}, stages[p], { occ: mix(stages[p].occ, 0) });
    h.stagesv2 = stages;
    h.inner = inner;
    h.n = Math.min(h.n + 1, 20);
    timing[k] = h;
  }
  if (job.plan && job.plan.secs > 0) {
    const r = Math.min(Math.max(secs / job.plan.secs, 0.5), 2);
    for (const k of new Set([job.key, job.task])) {
      const old = timing['plan:' + k];
      timing['plan:' + k] = { ratio: old && old.ratio > 0 ? Math.exp(Math.log(old.ratio) * 0.85 + Math.log(r) * 0.15) : r };
    }
  }
  saveSettings();
}

function stageFrac(job, h, top, stageSecs, now) {
  const parts = job.path.split('/');
  const c = job.count;
  for (let i = parts.length; i >= 1; i--) {
    const p = parts.slice(0, i).join('/');
    const iv = i === 1 ? [0, 1] : (h.inner || {})[p];
    if (!iv) continue;
    const s = iv[0], e = Math.max(iv[1], iv[0]);
    if (c && c.path === p) return s + (e - s) * c.done / c.total;
    if (stageSecs > 0) {
      const begun = job.seen[p] || 0, span = (e - s) * stageSecs;
      return s + (e - s) * (span > 0 ? Math.min((now - begun) / span, 0.95) : 0.95);
    }
    if (c && i === 1 && c.path.startsWith(top + '/')) return null;
  }
  return null;
}

function estimate(job) {
  const now = (Date.now() - job.started) / 1000;
  const own = estimateLearned(job, now);
  const pe = job.plan ? planEstimate(job.plan, job, now, planRatio(job)) : null;
  if (!pe) return own;
  const both = own && !own.step && own.left > 0 && pe.left > 0;
  const mix = both ? Math.min(1.5 * now / (now + pe.left), 1) * (1 - (job.plan.content || 0)) : 0;
  const est = both ? Math.exp((1 - mix) * Math.log(pe.left) + mix * Math.log(own.left)) : pe.left;
  job.leftShown = smoothLeft(job.leftShown, est, job.leftAt === undefined ? 0 : now - job.leftAt);
  job.leftAt = now;
  return { frac: Math.min(Math.max(now / (now + job.leftShown), 0), 0.99), left: job.leftShown };
}

function estimateLearned(job, now) {
  const t = state.settings.timing || {};
  const h = t[job.key] || t[job.task];
  const c = job.count;
  const stepLeft = c && c.done > c.d0 && c.at > c.t0 ? (c.total - c.done) * (c.at - c.t0) / (c.done - c.d0) : null;
  const stepOnly = () => (c ? { frac: c.done / c.total, left: stepLeft, step: true } : null);
  if (!h || !h.stagesv2) return stepOnly();
  const mb = jobMB(job), stages = h.stagesv2;
  const top = job.path ? job.path.split('/')[0] : '';
  const st = stages[top];
  const begun = top ? job.seen[top] || 0 : 0;
  let curLeft;
  if (st) {
    const secs = fitSecs(st.fit, mb) || 0;
    const f = stageFrac(job, h, top, secs, now);
    const sofar = now - begun;
    if (f !== null && f > 0.05) {
      curLeft = Math.max((sofar > secs || !(secs > 0) ? sofar / f : (secs + 2 * sofar / f) / 3) - sofar, 0);
    }
    else curLeft = Math.max(secs - sofar, sofar * 0.25, secs * 0.05);
  } else {
    curLeft = Math.max(now - begun, 1);
  }
  if (stepLeft !== null && c.path.startsWith(top + '/')) curLeft = Math.max(curLeft, stepLeft);
  const here = st ? st.order : (now / Math.max(h.secs || now, 1e-6));
  let after = 0;
  for (const [p, s] of Object.entries(stages)) {
    if (p === top || job.seen[p] !== undefined || !(s.order > here)) continue;
    after += (s.occ === undefined ? 1 : s.occ) * (fitSecs(s.fit, mb) || 0);
  }
  let whole = 0;
  for (const s of Object.values(stages)) whole += (s.occ === undefined ? 1 : s.occ) * (fitSecs(s.fit, mb) || 0);
  let took = Math.max(whole * 0.2, 4), expected = took;
  for (const [p, s] of Object.entries(stages)) {
    if (p === top || job.seen[p] === undefined || job.ended[p] === undefined) continue;
    took += job.ended[p] - job.seen[p];
    expected += fitSecs(s.fit, mb) || 0;
  }
  const k = Math.min(Math.max(took / expected, 0.33), 3);
  const left = curLeft + after * k;
  if (!(left >= 0) || !isFinite(left)) return stepOnly();
  const frac = Math.min(Math.max(now / (now + left), 0), 0.99);
  return { frac, left };
}

function advanceShown(job, frac, left, now) {
  const prev = job.shown || 0, dt = Math.max(now - (job.shownAt === undefined ? now : job.shownAt), 0);
  job.shownAt = now;
  if (frac >= prev) return (job.shown = frac);
  const step = left > 0 ? (0.99 - prev) * Math.min(dt / (left + dt), 1) : 0;
  return (job.shown = Math.min(prev + step, 0.99));
}

const PLAN_PRIOR = 0.3;
const PLAN_OVERRUN = 0.7;
function planPieceFrac(plan, obs, top, secs, now) {
  const parts = obs.path.split('/'), c = obs.count, inner = plan.inner || {};
  for (let i = parts.length; i >= 2; i--) {
    const p = parts.slice(0, i).join('/'), iv = inner[p];
    if (!iv) continue;
    const s = iv[0], e = Math.max(iv[1], iv[0]);
    if (c && (c.path === p || c.path.startsWith(p + '/'))) return s + (e - s) * c.done / c.total;
    const span = (e - s) * secs, begun = obs.seen[p] === undefined ? now : obs.seen[p];
    return s + (e - s) * (span > 0 ? Math.min(Math.max(now - begun, 0) / span, 0.95) : 0.95);
  }
  if (c && c.path === top) return c.done / c.total;
  const begun = obs.seen[top] === undefined ? now : obs.seen[top];
  return secs > 0 ? Math.min(Math.max(now - begun, 0) / secs, 0.95) : 0.95;
}
function planEstimate(plan, obs, now, r0) {
  const stages = plan.stages || [], at = {};
  stages.forEach((s, i) => { at[s[0]] = i; });
  const top = obs.path ? obs.path.split('/')[0] : '';
  let r = r0 > 0 ? r0 : 1, last = -1, done = 0, odd = 0;
  for (const p of Object.keys(obs.seen)) {
    if (p.indexOf('/') >= 0) continue;
    if (at[p] === undefined) {
      if (p !== top) odd += (obs.ended[p] === undefined ? now : obs.ended[p]) - obs.seen[p];
      continue;
    }
    last = Math.max(last, at[p]);
    if (p !== top) done += stages[at[p]][1];
  }
  let ahead = 0;
  stages.forEach((s, i) => { if (i > last && obs.seen[s[0]] === undefined) ahead += s[1]; });
  const cur = top && at[top] !== undefined ? stages[at[top]][1] : 0;
  const oddNow = top && at[top] === undefined ? now - (obs.seen[top] || 0) : 0;
  const oddLeft = top && at[top] === undefined ? Math.max(oddNow * 0.5, 1) : 0;
  const elapsed = Math.max(now - odd - oddNow, 0);
  let work = done, total = done + cur + ahead;
  if (!(total > 0)) return null;
  let f = 0;
  const cc = obs.count, counting = !!(cc && cur > 0 && (cc.path === top || cc.path.startsWith(top + '/')));
  const tR = counting ? Math.min(obs.seen[cc.path] === undefined ? cc.t0 : obs.seen[cc.path], now) : now;
  const oR = counting ? Object.assign({}, obs, { count: null, path: cc.path }) : obs;
  const elapsedR = counting ? Math.max(tR - odd, 0) : elapsed;
  for (let pass = 0; pass < 2; pass++) {
    f = cur > 0 ? planPieceFrac(plan, oR, top, cur * r, tR) : 0;
    work = done + cur * f;
    if (work > 0 && elapsedR > 0) {
      const w = work / (work + PLAN_PRIOR * total);
      r = Math.min(Math.max(w * (elapsedR / work) + (1 - w) * (r0 > 0 ? r0 : 1), 0.2), 10);
    }
  }
  if (counting) {
    f = planPieceFrac(plan, obs, top, cur * r, now);
    work = done + cur * f;
  }
  let left = !top ? Math.max(total * r - now, total * r * 0.1) : (total - work) * r + oddLeft;
  if (cur > 0) {
    const inStage = Math.max(tR - (obs.seen[top] || 0), 0);
    left += Math.max(PLAN_OVERRUN * inStage - (1 - f) * cur * r, 0);
  }
  const c = obs.count;
  if (c && top && at[top] !== undefined && (c.path === top || c.path.startsWith(top + '/')) &&
      c.done > c.d0 && c.at - c.t0 >= 1) {
    let iv = c.path === top ? [0, 1] : null;
    for (let q = c.path; !iv && q.indexOf('/') > 0; q = q.slice(0, q.lastIndexOf('/'))) iv = (plan.inner || {})[q];
    const pieceLeft = Math.max((c.total - c.done) * (c.at - c.t0) / (c.done - c.d0) - (now - c.at), 0);
    if (iv) {
      const e = Math.max(iv[1], iv[0]), share = (e - iv[0]) * cur;
      const inPiece = now - (obs.seen[c.path] === undefined ? c.t0 : obs.seen[c.path]);
      const k = share > 0.05 ? Math.min(Math.max((inPiece + pieceLeft) / share, 0.3 * r), 5 * r) : r;
      const byCount = pieceLeft + (1 - e) * cur * k + ahead * r + oddLeft;
      const wc = Math.min(1, 0.5 + 2 * (c.done - c.d0) / c.total);
      left = wc * byCount + (1 - wc) * left;
    } else left = Math.max(left, pieceLeft + ahead * r + oddLeft);
  }
  return { left: Math.max(left, 0), ratio: r, work, total };
}
function smoothLeft(prev, est, dt) {
  if (prev === null || prev === undefined || !isFinite(prev)) return est;
  const natural = Math.max(prev - dt, 0);
  const tau = est < natural ? 2 : 8;
  return natural + (est - natural) * (1 - Math.exp(-dt / tau));
}
function leftText(secs) {
  if (!(secs >= 1)) return 'almost done';
  if (secs < 10) return 'a few seconds left';
  const s = Math.max(Math.round(secs * 0.2) * 5, 10);
  const n = Math.max(Math.round(secs / 60), 1);
  const m = Math.round(secs / 300) * 5, h = Math.floor(m / 60);
  let t = 'about ' + h + ' h left';
  if (secs < 60) t = 'about ' + s + ' s left';
  else if (secs < 3600) t = 'about ' + n + ' min left';
  else if (m % 60) t = 'about ' + h + ' h ' + (m % 60) + ' min left';
  return t;
}

function planRatio(job) {
  const t = state.settings.timing || {};
  const h = t['plan:' + job.key] || t['plan:' + job.task];
  return h && h.ratio > 0 ? h.ratio : 1;
}

function renderCat() {
  const line = $('#catline');
  const job = state.running && state.jobs[state.running];
  if (!job) {
    const fresh = state.say && state.say !== 'Ready.' && Date.now() - (state.sayAt || 0) < 10000;
    line.textContent = fresh ? state.say.replace(/\.$/, '').toLowerCase() : 'idle';
    return;
  }
  const now = (Date.now() - job.started) / 1000;
  const e = estimate(job);
  let bar, tail;
  if (e) {
    if (e.step) {
      const same = job.stepShown && job.count && job.stepShown.path === job.count.path;
      e.frac = Math.max(same ? job.stepShown.frac : 0, e.frac);
      if (job.count) job.stepShown = { path: job.count.path, frac: e.frac };
    } else e.frac = advanceShown(job, e.frac, e.left, now);
    const full = Math.round(e.frac * BAR);
    bar = '[' + '\u2588'.repeat(full) + '\u2591'.repeat(BAR - full) + '] ' + Math.round(e.frac * 100) + '%';
    tail = e.left === null || e.left === undefined ? clock(now) + ' so far' :
      e.step ? (e.left >= 1 ? '~' + clock(e.left) + ' left in this step' : 'almost done') : leftText(e.left);
  } else {
    const span = BAR - 3, k = Math.floor(now * 6) % (2 * span), at = k < span ? k : 2 * span - k;
    bar = '[' + '\u2591'.repeat(at) + '\u2588\u2588\u2588' + '\u2591'.repeat(span - at) + ']';
    tail = clock(now) + ' so far';
  }
  line.textContent = 'working\n' + bar + '\n' + tail;
}

const LOST_JOB_WAIT = 1500;
async function cancelJob(id) {
  let known = true;
  try { known = await api().cancel(id); } catch (e) { known = false; }
  if (known !== false) return;
  setTimeout(() => { if (state.jobs[id]) window.doctor.onEvent({ type: 'cancelled', job: id }); }, LOST_JOB_WAIT);
}

function cancelRunning() {
  const id = state.running;
  if (jobPhase() !== 'running' || !state.jobs[id]) return null;
  state.cancelling = id;
  $('#btnCancel').disabled = true;
  $('#jobLabel').textContent = 'Cancelling...';
  return cancelJob(id);
}

function setBusy(busy) {
  $$('.needs-idle').forEach(b => { b.disabled = busy || b.hasAttribute('data-off'); });
  $('#btnOpen').disabled = busy;
  $('#cat').classList.toggle('awake', busy);
  renderCat();
}

function failed(e, what) {
  if (e && e.busy) { toast(e.message); return; }
  if (e && e.cancelled) {
    status('Cancelled.');
    if (e.kept) toast(what + ' was cancelled. What it had written before the cancel stays as ' + base(e.output) + '.',
      e.output ? { actions: [[showLabel('Show in folder'), () => showFile(e.output)]] } : {});
    else toast(what + ' was cancelled. Nothing was saved.');
    return;
  }
  status(what + ' failed.');
  const msg = (e && e.message) || String(e);
  state.lastError = { what, message: msg, trace: e && e.trace };
  toast(what + ' failed: ' + msg, { bad: true, sticky: true, actions: [['Report a problem', reportProblem]] });
}

function unhandled(e) {
  if (e && e.cancelled) return;
  if (typeof e === 'string' && /ResizeObserver loop/.test(e)) return;
  const name = e && e.name && e.name !== 'Error' ? e.name + ': ' : '';
  const msg = name + ((e && e.message) || String(e));
  const where = e && e.api ? String(e.api) : '';
  state.lastError = { what: where ? 'The program (' + where + ')' : 'The page', message: msg,
    trace: e && (e.trace || e.stack) };
  status('Something went wrong.');
  toast(where ? 'Something went wrong in ' + where + ': ' + msg : 'Something went wrong: ' + msg,
    { bad: true, sticky: true, actions: [['Report a problem', reportProblem]] });
}
window.addEventListener('unhandledrejection', ev => unhandled(ev.reason));
window.addEventListener('error', ev => unhandled(ev.error || ev.message));

async function saveSettings() { try { await api().save_settings(state.settings); } catch (e) { } }

function remember(path) {
  const r = (Array.isArray(state.settings.recent) ? state.settings.recent : []).filter(p => p !== path);
  r.unshift(path);
  state.settings.recent = r.slice(0, 8);
  saveSettings();
}

function showRecent() {
  const r = Array.isArray(state.settings.recent) ? state.settings.recent : [];
  $('#recent').classList.toggle('hidden', !r.length);
  $('#recentList').replaceChildren(...r.map(p => el('li', {}, el('a', { text: base(p), title: p,
    onclick: () => openMap(p) }), el('span', { class: 'faint', text: '  ' + p }))));
}

async function pickMap() {
  if (state.running) return;
  const p = await api().pick_map();
  if (p) openMap(p);
}

async function openMap(path) {
  if (state.running) { toast(BUSY); return; }
  const gen = ++state.gen;
  for (const id of state.quietJobs) cancelJob(id);
  state.quietJobs.clear();
  Object.assign(state, mapState(), { map: path });
  TABS.forEach(n => setTabState(n, 'wait'));
  renderGoals();
  $('#welcome').classList.add('hidden');
  $('#mapview').classList.remove('hidden');
  $('#btnOpen').classList.remove('hidden');
  $('#mapTitle').textContent = base(path);
  $('#mapPath').textContent = path;
  $('#badges').replaceChildren(el('span', { class: 'badge', text: 'Checking...' }));
  $('#diagLines').replaceChildren();
  $$('.tab').forEach(t => { if (!ACTIONS[t.id.slice(4)]) t.replaceChildren(); });
  Object.keys(ACTIONS).forEach(a => { $('#action-' + a).replaceChildren(); $('#results-' + a).replaceChildren(); });
  $('#app').classList.add('hasmap');
  selectTab('fix');
  const ctx = $('#thumb').getContext('2d');
  ctx.clearRect(0, 0, 96, 96);
  status('Checking the map...');
  try {
    const r = await run('open', {}, { label: 'Checking the map...' });
    if (gen !== state.gen) return;
    state.open = r;
    remember(path);
    renderHeader();
    renderActions();
    renderGoals();
    status('Ready.');
    if (r.summary.package) { openPackage(gen); return; }
    if (r.summary.no_edit) { openNoEdit(gen); return; }
    if (r.summary.no_map) { openNoMap(); return; }
    renderTranslation();
    renderCompare();
    renderPort();
    renderDiagnose();
    renderGuide();
    setTabState('translation', 'ready');
    setTabState('compare', 'ready');
    setTabState('port', 'ready');
    setTabState('diagnose', 'ready');
    setTabState('guide', 'ready');
    loadThumb(gen);
    checkReforgedQuietly(gen);
    loadTabsInBackground(gen);
    checkNewNamesQuietly(gen);
    loadDiagnoseLists(gen);
  } catch (e) {
    if (gen !== state.gen) return;
    $('#badges').replaceChildren(el('span', { class: 'badge bad', text: 'Could not check the map' }));
    TABS.forEach(n => { tabBody(n, el('div', { class: 'card muted', text: 'The map could not be checked.' }));
      setTabState(n, 'failed'); });
    failed(e, 'Checking the map');
  }
}

function openPackage(gen) {
  for (const n of TABS) {
    if (n === 'files' || n === 'models') continue;
    tabBody(n, el('div', { class: 'card muted', text: PACKAGE_NOTE }));
    setTabState(n, 'ready');
  }
  loadFiles(gen).then(() => { if (gen === state.gen && state.tabState.files === 'ready') selectTab('files'); })
    .then(() => gen === state.gen && loadModels(gen));
}
const PACKAGE_NOTE = 'This is an art package, not a map: only its files can be seen and extracted (Inspect, Files) ' +
  'and its models exported (Export models).';

function openNoEdit(gen) {
  for (const n of TABS) {
    if (n === 'card' || n === 'reforged') continue;
    tabBody(n, el('div', { class: 'card muted', text: NO_EDIT_NOTE }));
    setTabState(n, 'ready');
  }
  loadThumb(gen);
  checkReforgedQuietly(gen);
  loadCard(gen);
}
const NO_EDIT_NOTE = 'Not allowed to edit';

function openNoMap() {
  for (const n of TABS) {
    tabBody(n, el('div', { class: 'card' }, reportLines(noMapLines())));
    setTabState(n, 'ready');
  }
}
function noMapLines() {
  const lines = (state.open && state.open.lines) || [];
  const bad = lines.findIndex(l => l[0] === 'bad');
  return bad < 0 ? lines : lines.slice(bad);
}
const JN_EDITOR = 'JassNative Editor';

function needsPort(s, reforged) {
  return !!(reforged && (reforged.items || []).some(it => it.fix === 'port')) || /kk|j2b/.test(s.script || '') ||
    !!s.b0 || !!s.tmo;
}
const REFORGED_LINE = { 'v-no': 'Does not run on Reforged as it is', 'v-probably': 'Probably runs on Reforged',
  'v-unknown': 'Runs on Reforged? unknown' };
function mapGoals(open, reforged, reforgedTab) {
  const s = open && open.summary;
  if (!s || s.package || s.no_map) return [];
  if (s.no_edit) return [{ id: 'reforged', title: 'Runs on Reforged?', line: NO_EDIT_NOTE, tab: 'reforged', task: 'reforged' }];
  const has = action => (open.steps || []).some(x => x.action === action && x.applies);
  const verdict = reforged ? reforged.verdict_code : null;
  const port = needsPort(s, reforged);
  const goals = [];
  if (has('editor')) goals.push({ id: 'editor', title: 'Open it in the World Editor', line: ACTIONS.editor.lead,
    tab: 'editor', task: 'editor' });
  if (port) goals.push({ id: 'reforged', title: 'Make it run on Reforged', line: 'It needs a port, not a fix.',
    tab: 'port', task: 'port' });
  else if (verdict !== 'v-yes') goals.push({ id: 'reforged', title: 'Make it run on Reforged', tab: 'reforged',
    task: 'reforged', line: reforgedTab === 'failed' ? 'Runs on Reforged? could not check' :
      !verdict ? 'Runs on Reforged? checking...' : REFORGED_LINE[verdict] || REFORGED_LINE['v-unknown'] });
  goals.push(has('fix') ? { id: 'fix', title: 'Fix a map that does not open', line: ACTIONS.fix.lead, tab: 'fix',
    task: 'fix' } : { id: 'fix', title: 'Find out why it fails in the game', tab: 'diagnose', task: 'diag_make',
    line: 'A copy of the map that writes to a log what it does while you play it.' });
  goals.push({ id: 'translate', title: 'Translate its texts', tab: 'translation', task: 'translation_export',
    line: 'Export the texts, translate them here or anywhere, load them back.' });
  goals.push({ id: 'models', title: 'Take the models out', tab: 'models', task: 'models_export',
    line: 'Every model in one zip, free to use in your own map.' });
  const fix = has('fix') && (s.protected || verdict === 'v-no');
  const pick = port ? 'reforged' : fix ? 'fix' : !s.editor_ready && has('editor') ? 'editor' : null;
  for (const g of goals) g.primary = g.id === pick;
  return goals;
}
function renderGoals() {
  const box = $('#goals');
  const goals = state.goal ? [] : mapGoals(state.open, state.reforged, state.tabState.reforged);
  box.classList.toggle('hidden', !goals.length);
  box.replaceChildren(...(goals.length ? [el('h2', { text: 'What do you want to do?' }),
    el('ul', { class: 'steps' }, goals.map(g => el('li', { class: 'step goal' },
      el('button', { class: 'btn' + (g.primary ? ' primary' : ''), 'data-goal': g.id, text: g.title,
        onclick: () => pickGoal(g) }),
      el('div', { class: 'd', text: g.line }))))] : []));
}
function pickGoal(g) {
  if (!ACTIONS[g.tab] && state.tabState[g.tab] === 'wait') { toast('Loading: the tab opens when its data is ready.'); return; }
  if (g.tab === 'port' && state.portTarget) { state.portTarget = ''; renderPort(); }
  state.goal = g.id;
  renderGoals();
  selectTab(g.tab);
}

function renderHeader() {
  const o = state.open, s = o.summary;
  $('#mapTitle').textContent = o.name;
  $('#mapPath').textContent = o.map + '  (' + mb(o.size) + ')';
  const b = [];
  if (s.package) {
    const pk = s.package_info || {};
    b.push(el('span', { class: 'badge info', text: 'Art package' }));
    b.push(el('span', { class: 'badge', text: pk.files + ' files, ' + pk.models + ' models, ' + pk.images +
      ' images' }));
    $('#badges').replaceChildren(...b);
    $('#diagLines').replaceChildren(linesView(o.lines));
    return;
  }
  if (s.no_map) {
    $('#badges').replaceChildren(el('span', { class: 'badge bad', text: 'The map cannot be read.' }));
    $('#diagLines').replaceChildren(linesView(o.lines));
    return;
  }
  if (s.no_edit) b.push(el('span', { class: 'badge bad', text: 'Not allowed to edit' }));
  b.push(s.protected ? el('span', { class: 'badge warn', text: 'Protected' }) :
    el('span', { class: 'badge good', text: 'No MPQ protection' }));
  b.push(s.editor_ready ? el('span', { class: 'badge good', text: 'Opens in the World Editor' }) :
    el('span', { class: 'badge warn', text: 'Needs work for the World Editor' }));
  if (s.slk.length) b.push(el('span', { class: 'badge info', text: 'SLK mode' }));
  if (s.data_problems) b.push(el('span', { class: 'badge warn', text: s.data_problems + ' Warcraft III 3.0 data ' +
    (s.data_problems === 1 ? 'problem' : 'problems') }));
  if (s.script) b.push(el('span', { class: 'badge', text: 'Script: ' + (s.script_label || s.script) }));
  if (s.campaign) b.push(el('span', { class: 'badge info', text: 'Campaign' }));
  b.push(el('span', { class: 'badge', id: 'reforgedBadge', text: 'Runs on Reforged? checking...' }));
  $('#badges').replaceChildren(...b);
  $('#diagLines').replaceChildren(linesView(o.lines));
}

function reportLines(lines) {
  return el('div', { class: 'report' }, lines.map(([style, text]) => el('div', { class: 'l ' + style, text })));
}

function linesView(lines) {
  lines = lines || [];
  const bad = lines.filter(l => l[0] === 'bad'), warn = lines.filter(l => l[0] === 'warn');
  if (lines.length < 12 || bad.length + warn.length < 2) return reportLines(lines);
  const full = reportLines(lines);
  const chips = el('div', { class: 'chips filter' });
  const chip = (label, n, cls) => n || cls === '' ? el('button', { class: 'chip' + (cls === '' ? ' on' : ''),
    onclick: e => {
      $$('.chip', chips).forEach(c => c.classList.remove('on'));
      e.currentTarget.classList.add('on');
      full.classList.toggle('only-bad', cls === 'bad');
      full.classList.toggle('only-warn', cls === 'warn');
    } }, el('span', { text: label }), el('span', { class: 'n', text: String(n) })) : null;
  chips.append(...[chip('All', lines.length, ''), chip('Problems', bad.length, 'bad'),
    chip('Warnings', warn.length, 'warn')].filter(Boolean));
  return el('div', {},
    el('div', { class: 'top3' }, el('div', { class: 'cap', text: 'What matters' }),
      bad.concat(warn).slice(0, 5).map(([style, text]) => el('div', { class: 'l ' + style, text: text.trim() }))),
    chips, full);
}

function reportView(o) {
  const items = o.items || [];
  const rank = { bad: 0, warn: 1, info: 2 };
  const order = items.map((it, i) => [it, i]).filter(([it]) => it.sev !== 'info')
    .sort((a, b) => rank[a[0].sev] - rank[b[0].sev] || a[1] - b[1]).slice(0, 3).map(x => x[1]);
  const row = (it, top) => {
    const long = it.text.length > 110;
    return el('div', { class: 'item' + (top ? ' top' : ''), 'data-sev': it.sev, 'data-fix': it.fix || '' },
      el('span', { class: 'badge ' + it.sev, text: it.label }),
      el('div', { class: 'what' }, long || it.more ? el('details', {}, el('summary', {},
        el('span', { class: long ? 'clip' : '', text: it.text }), el('span', { class: 'tip', text: 'Details' })),
        it.more ? el('div', { class: 'more', text: it.more }) : null) : el('div', { text: it.text })),
      it.chip ? el('span', { class: 'fixchip ' + (it.chip[0] || ''), text: it.chip[1] }) : null);
  };
  const list = el('div', { class: 'items all' }, items.map((it, i) => row(it, order.includes(i))));
  const count = sev => items.filter(it => it.sev === sev).length;
  const chips = el('div', { class: 'chips filter' });
  const filters = [['All', items.length, () => true], ['Blockers', count('bad'), it => it.dataset.sev === 'bad'],
    ['Warnings', count('warn'), it => it.dataset.sev === 'warn'], ['Notes', count('info'), it => it.dataset.sev === 'info'],
    ['Fixed by "Fix map"', items.filter(it => it.fix === 'doctor').length, it => it.dataset.fix === 'doctor']];
  for (const [label, n, keep] of filters) {
    if (!n) continue;
    chips.appendChild(el('button', { class: 'chip' + (label === 'All' ? ' on' : ''), onclick: e => {
      $$('.chip', chips).forEach(c => c.classList.remove('on'));
      e.currentTarget.classList.add('on');
      list.classList.toggle('all', label === 'All');
      for (const it of $$('.item', list)) it.classList.toggle('hide', label !== 'All' && !keep(it));
    } }, el('span', { text: label }), el('span', { class: 'n', text: String(n) })));
  }
  return el('div', {},
    o.verdict ? el('div', { class: 'verdict' }, el('span', { class: 'badge ' + o.verdict[0], text: o.verdict[1] }),
      el('span', { class: 'big', text: o.verdict[2] })) : null,
    o.summary && o.summary.length ? el('p', { class: 'sumline' }, [].concat(o.summary).map((t, i) =>
      el('span', { text: (i ? ' ' : '') + t }))) : null,
    order.length ? el('div', { class: 'top3' }, el('div', { class: 'cap', text: 'What matters' }),
      order.map(i => row(items[i], false))) : null,
    items.length > order.length ? chips : null,
    items.length ? list : el('p', { class: 'muted', text: 'Nothing found.' }));
}

function imageOf(which) {
  if (!state.images[which]) {
    state.images[which] = run('card_image', { which }, { quiet: true }).catch(() => null);
  }
  return state.images[which];
}

async function loadThumb(gen) {
  const img = await imageOf('minimap');
  if (gen !== state.gen || !img) return;
  const c = rgbaCanvas(img);
  const ctx = $('#thumb').getContext('2d');
  ctx.imageSmoothingEnabled = true;
  ctx.drawImage(c, 0, 0, 96, 96);
}

async function checkNewNamesQuietly(gen) {
  if (typeof api().report_names !== 'function') return;
  try {
    const r = await run('new_names', {}, { quiet: true });
    if (gen !== state.gen || !r || !r.index || !r.count) return;
    state.newNames = r;
    toast(r.count === 1 ? 'This map has a file name that the shared name list does not know yet. Share it on GitHub?' :
      'This map has ' + r.count + ' file names that the shared name list does not know yet. Share them on GitHub?',
      { sticky: true, actions: [['Share the names', shareNewNames], ['Not now', () => {}]] });
  } catch (e) {
  }
}

async function shareNewNames() {
  const r = state.newNames;
  if (!r || !r.count) return;
  const v = await api().report_names(r.names, state.map);
  if (!v || !v.opened) { toast('The names could not be shared: the repository is not set.', { bad: true }); return; }
  if (v.file) toast('The whole list is in ' + v.file + ': drag that file into the GitHub issue that opened, then send it.',
    { sticky: true, actions: [['OK', () => {}]] });
  else toast('A GitHub issue with the names opened in the browser: read it and send it.');
}

async function checkReforgedQuietly(gen) {
  try {
    const r = await run('reforged', {}, { quiet: true });
    if (gen !== state.gen) return;
    state.reforged = r;
    const v = { 'v-yes': ['good', 'Runs on Reforged'], 'v-probably': ['info', 'Probably runs on Reforged'],
      'v-no': ['bad', 'Does not run on Reforged as it is'], 'v-unknown': ['', 'Runs on Reforged? unknown'] }[r.verdict_code] ||
      ['', 'Runs on Reforged? unknown'];
    const badge = $('#reforgedBadge');
    if (badge) { badge.className = 'badge ' + v[0]; badge.textContent = v[1]; badge.style.cursor = 'pointer';
      badge.onclick = () => selectTab('reforged'); }
    renderReforged();
    setTabState('reforged', 'ready');
    renderGoals();
    const sp = r.single_player;
    if (sp && sp.found) { state.extras.singlePlayer = sp; renderActions(); }
    if (r.models && r.models.fixable) { state.extras.models = r.models; renderActions(); }
    if (r.portraits && r.portraits.fixable) { state.extras.portraits = r.portraits; renderActions(); }
    if (r.data_pointers && r.data_pointers.fixable) { state.extras.dataPointers = r.data_pointers; renderActions(); }
    if (r.kk_textures && r.kk_textures.fixable) { state.extras.kkTextures = r.kk_textures; renderActions(); }
    if (r.disabled_icons && r.disabled_icons.fixable) { state.extras.disabledIcons = r.disabled_icons; renderActions(); }
    if (r.console_sides && r.console_sides.fixable) { state.extras.consoleSides = r.console_sides; renderActions(); }
    if (r.uabi && r.uabi.distinct) { state.extras.uabi = r.uabi; renderActions(); }
    if (r.preload && (r.preload.units || r.preload.abilities)) { state.extras.preload = r.preload; renderActions(); }
    if (r.model_names && r.model_names.fixable) { state.extras.modelNames = r.model_names; renderActions(); }
    if (r.attributes && r.attributes.fixable) { state.extras.attributes = r.attributes; renderActions(); }
    if (r.game_overrides && r.game_overrides.count) { state.extras.gameOverrides = r.game_overrides; renderActions(); }
    if (r.requirements && r.requirements.fixable) { state.extras.requirements = r.requirements; renderActions(); }
    if (r.model_paths && r.model_paths.fixable) { state.extras.modelPaths = r.model_paths; renderActions(); }
    if (r.graphics_modes && r.graphics_modes.fixable) { state.extras.graphicsModes = r.graphics_modes; renderActions(); }
    if (r.fdf && r.fdf.fixable) { state.extras.fdf = r.fdf; renderActions(); }
    if (r.slk_objects && r.slk_objects.fixable) { state.extras.slkObjects = r.slk_objects; renderActions(); }
    if (r.lobby_image && r.lobby_image.ready) { state.extras.lobbyImage = r.lobby_image; renderActions(); }
    if (r.comment_blocks && r.comment_blocks.fixable) { state.extras.commentBlocks = r.comment_blocks; renderActions(); }
  } catch (e) {
    if (gen !== state.gen) return;
    const badge = $('#reforgedBadge');
    if (badge) badge.textContent = 'Runs on Reforged? could not check';
    tabFailed('reforged', e);
    renderGoals();
  }
}

const ACTIONS = {
  fix: { title: 'Fix map', suffix: '_fixed', label: 'Fixing the map...',
    lead: 'Saves a copy without the protection and with the 3.0 fixes.' },
  editor: { title: 'Open in World Editor', suffix: '_editor',
    label: 'Preparing the map for the World Editor...',
    lead: 'Saves a copy the World Editor opens, triggers back as GUI.' },
};
const EXTRA_STEPS = {
  fix: ['attributes', 'gameOverrides', 'graphicsModes', 'models', 'modelNames', 'portraits', 'dataPointers', 'kkTextures',
    'disabledIcons', 'consoleSides', 'uabi', 'preload', 'singlePlayer', 'card', 'translation', 'requirements', 'modelPaths', 'fdf', 'nullHandles',
    'minify', 'stripIndent', 'commentBlocks', 'shrinkModels', 'shrinkModelsLossy', 'shrink', 'shrinkLossy', 'slkObjects',
    'lobbyImage'],
  editor: ['singlePlayer', 'card', 'translation', 'stripIndent'],
};

const STRIP_INDENT = { title: 'Remove the script indentation',
  detail: 'The spaces and tabs at the start of each script line go: a smaller script, the same code.' };
function stripIndentOn() { return state.settings.stripIndent === true; }
function setStripIndent(on) { state.settings.stripIndent = !!on; saveSettings(); }
function stripIndentItem() {
  return optionItem({ checked: stripIndentOn(), title: STRIP_INDENT.title, detail: STRIP_INDENT.detail,
    onchange: e => setStripIndent(e.target.checked) });
}

function choices(action) {
  const saved = state.settings.remember !== false ? ((state.settings.last || {})[action] || {}) : {};
  const out = {};
  for (const s of state.open.steps.filter(x => x.action === action)) {
    out[s.key] = s.locked ? s.applies : (s.applies && (s.key in saved ? saved[s.key] : s.on));
  }
  return out;
}

function extraSteps(action) {
  const x = state.extras, out = [];
  for (const k of EXTRA_STEPS[action]) {
    if (k === 'models' && x.models) out.push({ key: 'x:models', label: 'Fix the models that crash the game',
      detail: x.models.fixable + ' imported ' + (x.models.fixable === 1 ? 'model has' : 'models have') +
        ' a problem the Doctor can fix.', on: true, applies: true, group: 'extra' });
    if (k === 'modelNames' && x.modelNames) out.push({ key: 'x:modelNames',
      label: 'Give the models their name back',
      detail: x.modelNames.fixable + ' model ' + (x.modelNames.fixable === 1 ? 'name carries' :
        'names carry') + ' the suffix the "Model_Encrypt" tool adds (体): they are renamed back.',
      on: true, applies: true, group: 'extra' });
    if (k === 'portraits' && x.portraits) out.push({ key: 'x:portraits', label: 'Fix black portraits',
      detail: x.portraits.fixable + ' portrait ' + (x.portraits.fixable === 1 ? 'model has' : 'models have') +
        ' an old camera that shows black in 3.0; it is removed. Check in game.',
      on: false, applies: true, group: 'extra' });
    if (k === 'portraits' && x.portraits) {
      out.push({ key: 'x:portraitStamp', label: '... and stamp the model version 1800 (test)',
        detail: 'With "Fix black portraits": also writes the portrait models as version 1800. Not tested in game: try ' +
          'one hero first.', on: false, applies: true, group: 'extra' });
      out.push({ key: 'x:portraitUpgrade', label: '... and widen the layout to the 3.0 one (test)',
        detail: 'With "Fix black portraits": the version 1800 and the fields the 3.0 models have. Not tested in game: ' +
          'try one hero first.', on: false, applies: true, group: 'extra' });
    }
    if (k === 'dataPointers' && x.dataPointers) out.push({ key: 'x:dataPointers', label: 'Fix the leveled data pointers',
      detail: x.dataPointers.fixable + ' leveled ' + (x.dataPointers.fixable === 1 ? 'field points' : 'fields point') +
        ' to another data column on some levels.', on: true, applies: true, group: 'extra' });
    if (k === 'kkTextures' && x.kkTextures) out.push({ key: 'x:kkTextures',
      label: 'Decrypt the KK textures',
      detail: x.kkTextures.fixable + (x.kkTextures.fixable === 1 ? ' texture is' : ' textures are') +
        ' encrypted by the KK platform (BLX1): the game shows the models without them and the icons green.',
      on: true, applies: true, group: 'extra' });
    if (k === 'disabledIcons' && x.disabledIcons) out.push({ key: 'x:disabledIcons',
      label: 'Fix the green icons',
      detail: x.disabledIcons.fixable + ' imported ' + (x.disabledIcons.fixable === 1 ? 'icon has' : 'icons have') +
        ' no disabled art, so the game draws it green (a dead hero, another unit\'s items); it is made from each icon.',
      on: true, applies: true, group: 'extra' });
    if (k === 'consoleSides' && x.consoleSides) out.push({ key: 'x:consoleSides',
      label: 'Hide the console pieces the map does not cover',
      detail: x.consoleSides.fixable + ' console ' + (x.consoleSides.fixable === 1 ? 'piece' : 'pieces') +
        ' that the game draws since 1.29 beside the map\'s own console show the default stone over its interface;' +
        ' they are made transparent.',
      on: true, applies: true, group: 'extra' });
    if (k === 'uabi' && x.uabi) out.push({ key: 'x:uabi', label: 'Move the unit ability lists to the script',
      detail: x.uabi.distinct + ' distinct abilities in the unit lists; reported to drop games on ' +
        'Reforged. Test it before sharing.', on: false, applies: true, group: 'extra' });
    if (k === 'preload' && x.preload) out.push({ key: 'x:preload',
      label: 'Load the first seconds under the loading screen',
      detail: x.preload.units + ' unit types and ' + x.preload.abilities +
        ' abilities are loaded before play starts, so the game does not freeze.',
      on: false, applies: true, group: 'extra' });
    if (k === 'singlePlayer' && x.singlePlayer) out.push({ key: 'x:singlePlayer',
      label: 'Let it run in single player',
      detail: 'The map ends the game when played alone.',
      on: false, applies: true, group: 'extra' });
    if (k === 'card' && x.card) out.push({ key: 'x:card', label: 'Apply the map card changes',
      detail: Object.keys(x.card).length + ' changed in the Map card tab.', on: true, applies: true, group: 'extra' });
    if (k === 'translation' && x.translation && !x.translation.check.error) out.push({ key: 'x:translation',
      label: 'Apply the translation',
      detail: base(x.translation.file) + ', from the Translation tab.', on: true, applies: true, group: 'extra' });
    if (k === 'attributes' && x.attributes) out.push({ key: 'x:attributes', label: 'Redo the file checksums',
      detail: x.attributes.fixable + ' file checksums in (attributes) no longer match, and the game can refuse the map as ' +
        'corrupted.', on: true, applies: true, group: 'extra' });
    if (k === 'gameOverrides' && x.gameOverrides) out.push({ key: 'x:gameOverrides',
      label: 'Remove map files that replace the game\'s own',
      detail: x.gameOverrides.count + ' images and models of the map have the path of a game file, and the game has ' +
        'closed on maps that ship them. A map can replace an icon on purpose, so this is off by default. Needs the ' +
        'game installed.',
      on: false, applies: true, group: 'extra' });
    if (k === 'gameOverrides' && x.gameOverrides && x.gameOverrides.identical) out.push({ key: 'x:gameOverridesIdentical',
      label: '... or only the ones that are copies of the game\'s file',
      detail: x.gameOverrides.identical + ' of them are byte-for-byte copies of the game\'s own file: taking them out ' +
        'changes nothing the map shows, and the game uses its own. Needs the game installed.',
      on: false, applies: true, group: 'extra' });
    if (k === 'graphicsModes' && x.graphicsModes) out.push({ key: 'x:graphicsModes',
      label: 'Make the map work in every graphics mode',
      detail: x.graphicsModes.fixable + ' game files the map uses exist only in some graphics modes (Classic, ' +
        'Reforged, Definitive Edition). They are copied from the game into the map, as many as fit below 512 MB. ' +
        'Needs the game installed.', on: true, applies: true, group: 'extra' });
    if (k === 'requirements' && x.requirements) out.push({ key: 'x:requirements',
      label: 'Unlock abilities and items that require a tech the map lacks',
      detail: x.requirements.fixable + ' abilities and items inherit a requirement that only the 3.0 game data has and ' +
        'the map does not define: an empty requirement is written.', on: true, applies: true, group: 'extra' });
    if (k === 'modelPaths' && x.modelPaths) out.push({ key: 'x:modelPaths', label: 'Fix model paths that name no file',
      detail: x.modelPaths.fixable + ' model paths of the object data name no file but match exactly one model of the ' +
        'map (or only repeat the war3mapImported folder): they are pointed at it. Script strings and placeholders ' +
        'are left alone.', on: true, applies: true, group: 'extra' });
    if (k === 'fdf' && x.fdf) out.push({ key: 'x:fdf', label: 'Fix frame file lists',
      detail: 'Adds the final line break a .toc needs, so the game reads its last frame file.',
      on: true, applies: true, group: 'extra' });
    const jass = /jass/.test((state.open && state.open.summary && state.open.summary.script) || '');
    if (k === 'nullHandles' && jass) out.push({ key: 'x:nullHandles', label: 'Null handle locals',
      detail: 'Writes the missing set x = null before each return and at the end of the functions of the script, so ' +
        'handle ids can be recycled (pjass checks the result).', on: false, applies: true, group: 'extra' });
    if (k === 'minify' && jass) out.push({ key: 'x:minify', label: 'Minify script',
      detail: 'Shrinks war3map.j: no comments, short names, dead functions and globals removed, constants written in ' +
        'place (pjass checks the result). Readable names are lost.', on: false, applies: true, group: 'extra' });
    if (k === 'commentBlocks' && x.commentBlocks) out.push({ key: 'x:commentBlocks', label: 'Remove the recognized comment blocks',
      detail: x.commentBlocks.files + ' script ' + (x.commentBlocks.files === 1 ? 'file carries' : 'files carry') +
        ' a comment block the tool recognizes. Only those comment lines go; the rest of each file stays byte for byte.',
      on: true, applies: true, group: 'extra' });
    if (k === 'shrinkModels') out.push({ key: 'x:shrinkModels', label: 'Shrink models (lossless)',
      detail: 'Removes repeated animation keys from the imported models; each model is read back and compared.', on: false, applies: true, group: 'extra' });
    if (k === 'shrinkModelsLossy') out.push({ key: 'x:shrinkModelsLossy', label: 'Shrink models (lossy)',
      detail: 'Also drops animation keys that change a movement by less than 0.05 units or a rotation by less than ' +
        '0.002 rad; the first and last key of every sequence stay.', on: false, applies: true, group: 'extra' });
    if (k === 'slkObjects' && x.slkObjects) out.push({ key: 'x:slkObjects',
      label: 'Make the editor object files from the SLK tables',
      detail: 'A map optimized into SLK/TXT files has no unit, item or ability data the World Editor reads; this ' +
        'writes it (war3map.w3u/w3t/w3a) from the tables, the parents of units and items inferred. Needs the game ' +
        'installed.', on: false, applies: true, group: 'extra' });
    if (k === 'lobbyImage' && x.lobbyImage) out.push({ key: 'x:lobbyImage', label: 'Use my own lobby image',
      detail: 'Asks for a picture: it becomes the lobby image (war3mapMap.blp), the minimap moves to ' +
        'war3mapMap_ingame.blp and the script puts it back in game. Not tested in game.', on: false, applies: true, group: 'extra' });
    if (k === 'stripIndent') out.push({ key: 'x:stripIndent', label: STRIP_INDENT.title, detail: STRIP_INDENT.detail,
      on: stripIndentOn(), applies: true, group: 'extra' });
    if (k === 'shrink') out.push({ key: 'x:shrink', label: 'Make the map smaller, losing nothing',
      detail: 'Recompresses every file and stores duplicates once. Slow on big maps.',
      on: false, applies: true, group: 'extra' });
    if (k === 'shrinkLossy') out.push({ key: 'x:shrinkLossy', label: 'If still above 512 MiB, make the art smaller',
      detail: 'Halves the biggest textures and makes WAV sounds mono at 22 kHz, only until the map fits the game\'s ' +
        '512 MiB. This loses quality; the map is shrunk losing nothing first.',
      on: false, applies: true, group: 'extra' });
  }
  return out;
}

function renderActions() {
  if (!state.open) return;
  for (const action of Object.keys(ACTIONS)) $('#action-' + action).replaceChildren(renderAction(action));
}

const FLAGS = { mpq: 'unprotect', falsos: 'fake-files', fake_list: 'fake-files', lista: 'listfile',
  listing: 'listfile', ids: 'ids', desprotecao: 'unprotect', unprotection: 'unprotect', script_de_volta: 'script-back',
  script_restore: 'script-back', arquivos_do_editor: 'editor-files', editor_only_files: 'editor-files',
  contagem_inflada: 'counts', inflated_counts: 'counts', doodads_invalidos: 'doodads', invalid_doodads: 'doodads',
  gatilhos_gui: 'gui-triggers', objetos_do_script: 'script-objects', unidades_seguras: 'safe-units',
  nomes_legiveis: 'readable-names', readable_names: 'readable-names',
  texturas_iguais: 'identical-textures', duplicate_textures: 'identical-textures', 'x:models': 'models', 'x:modelNames': 'model-names', 'x:portraits': 'portraits',
  'x:dataPointers': 'data-pointers', 'x:kkTextures': 'kk-textures', 'x:disabledIcons': 'green-icons', 'x:consoleSides': 'console-sides',
  'x:uabi': 'uabi', 'x:preload': 'preload', 'x:singlePlayer': 'single-player', 'x:card': 'card',
  'x:translation': 'translation', 'x:stripIndent': 'strip-indent', 'x:shrink': 'shrink',
  'x:shrinkLossy': 'shrink-lossy', 'x:attributes': 'fix-attributes', 'x:gameOverrides': 'remove-game-files', 'x:gameOverridesIdentical': 'remove-game-copies',
  'x:graphicsModes': 'fix-graphics-modes', 'x:requirements': 'fix-requirements', 'x:modelPaths': 'fix-model-paths', 'x:fdf': 'fix-fdf', 'x:nullHandles': 'null-handles', 'x:minify': 'minify', 'x:commentBlocks': 'strip-comment-blocks',
  'x:slkObjects': 'slk-objects', 'x:lobbyImage': 'lobby-image', 'x:shrinkModels': 'shrink-models',
  'x:shrinkModelsLossy': 'shrink-models-lossy', 'x:portraitStamp': 'portraits=stamp',
  'x:portraitUpgrade': 'portraits=upgrade' };

function shellLine(action) {
  const card = $('.action[data-action="' + action + '"]');
  if (!card) return;
  const flags = [];
  for (const box of $$('input[data-key]', card)) {
    if (!box.checked) continue;
    const k = box.dataset.key;
    let f = /^data:/.test(k) ? 'data' : FLAGS[k] || k.replace(/^x:/, '').replace(/[:_]/g, '-');
    if (k === 'x:translation' && state.extras.translation) f += '="' + base(state.extras.translation.file) + '"';
    if (!flags.includes(f)) flags.push(f);
    if (k === 'x:translation' && state.extras.translation && state.extras.translation.keep &&
        state.extras.translation.check.keepable) flags.push('translation-keep');
    if (k === 'x:translation' && state.extras.translation && state.extras.translation.layers)
      flags.push('translation-layers');
  }
  const name = state.open ? state.open.name : base(state.map);
  if (action === 'editor' && state.editorVersion !== 'reforged') flags.push(['editor-version', state.editorVersion].join('='));
  $('.shell .cmd', card).textContent = 'doctor ' + action + ' "' + name + '"' +
    flags.map(f => ' --' + f).join('');
}

function editorVersionRow() {
  const ev = state.open.editor_version || {};
  const versions = ev.available || [];
  if (!versions.length) return null;
  const guess = ev.guess;
  const sel = el('select', { class: 'field', style: 'width:auto', 'data-editor-version': '1',
    title: 'The World Editor that will open the map: Reforged, or the one of the map\'s own version, which keeps it.',
    onchange: e => { state.editorVersion = e.target.value; shellLine('editor'); } },
    el('option', { value: 'reforged', text: 'Reforged (3.0)' }),
    versions.map(v => el('option', v === 'jn' ? { value: v, translate: 'no', text: JN_EDITOR } : { value: v, text: v })));
  sel.value = versions.includes(state.editorVersion) ? state.editorVersion : 'reforged';
  return el('div', { class: 'row', style: 'gap:8px;align-items:center;margin:4px 0 8px' },
    el('span', { text: 'World Editor' }), sel,
    guess ? el('span', { class: 'muted' }, el('span', { text: 'Made for World Editor' }), ' ',
      el('span', { class: 'mono', text: guess })) : null,
    ev.saved_by ? el('span', { class: 'faint', translate: 'no', text: '(' + ev.saved_by + ')' }) : null,
    ev.jassnative ? el('span', { class: 'muted', text: 'Compiled in the JassNative Editor.' }) : null);
}

function renderAction(action) {
  const a = ACTIONS[action];
  const pk = state.open.summary.package_info || {};
  if (state.open.summary.package && action === 'fix' && pk.mhec) {
    return el('div', { class: 'card action', 'data-action': action }, el('div', { class: 'head' },
      el('h2', { text: a.title })),
      el('p', { class: 'lead', text: 'This package has models in the StarWE/MemHack platform format (MHEC), which only ' +
        'the platform plugin reads. Fix map saves a copy of the package with them as normal models.' }),
      pk.mhec_key ? null : el('p', { class: 'muted', text: 'The key is in the plugin of the map that uses this ' +
        'package: open that map in the Doctor once, then open this package again.' }),
      el('div', { class: 'foot' }, el('button', { class: 'btn primary needs-idle', text: a.title,
        disabled: !pk.mhec_key || !!state.running, 'data-off': !pk.mhec_key, onclick: () => runAction(action) })));
  }
  if (state.open.summary.package && action === 'fix' && pk.xor) {
    return el('div', { class: 'card action', 'data-action': action }, el('div', { class: 'head' },
      el('h2', { text: a.title })),
      el('p', { class: 'lead', text: 'This package has models and textures encrypted for the platform plugin. Fix map ' +
        'saves a copy of the package with them decoded.' }),
      el('div', { class: 'foot' }, el('button', { class: 'btn primary needs-idle', text: a.title,
        disabled: !!state.running, onclick: () => runAction(action) })));
  }
  if (state.open.summary.package && action === 'fix' && pk.masked) {
    return el('div', { class: 'card action', 'data-action': action }, el('div', { class: 'head' },
      el('h2', { text: a.title })),
      el('p', { class: 'lead', text: 'The MPQ archive of this package is hidden under a one-byte XOR that only its own ' +
        'loader undoes. Fix map saves a copy of the package that any MPQ tool opens.' }),
      el('div', { class: 'foot' }, el('button', { class: 'btn primary needs-idle', text: a.title,
        disabled: !!state.running, onclick: () => runAction(action) })));
  }
  if (state.open.summary.package) {
    return el('div', { class: 'card action', 'data-action': action }, el('div', { class: 'head' },
      el('h2', { text: a.title })), el('p', { class: 'muted', text: 'Nothing to do: this is an art package, not a map.' }),
    el('div', { class: 'foot' }, el('button', { class: 'btn primary', text: 'Show its files',
      onclick: () => selectTab('files') })));
  }
  if (state.open.summary.no_edit) {
    return el('div', { class: 'card action', 'data-action': action }, el('div', { class: 'head' },
      el('h2', { text: a.title })), el('p', { class: 'muted', text: NO_EDIT_NOTE }));
  }
  if (state.open.summary.no_map) {
    return el('div', { class: 'card action', 'data-action': action }, el('div', { class: 'head' },
      el('h2', { text: a.title })), reportLines(noMapLines()));
  }
  const picked = choices(action);
  const steps = state.open.steps.filter(x => x.action === action);
  const extras = extraSteps(action);
  const needed = [], more = [], notNeeded = [];
  for (const g of ['main', 'data', 'extra']) {
    for (const s of steps.filter(x => x.group === g).concat(extras.filter(x => x.group === g))) {
      if (!s.key.startsWith('x:') && !s.applies) notNeeded.push(s);
      else if (s.on || s.locked) needed.push(s);
      else more.push(s);
    }
  }
  const item = s => stepItem(action, s, s.key.startsWith('x:') ? s.on : picked[s.key]);
  const list = el('div', {},
    needed.length ? el('ul', { class: 'steps' }, el('li', { class: 'grouptitle', text: 'What this map needs' }),
      needed.map(item)) : null,
    foldedGroup(action, 'more', 'More options', more.map(item), !needed.length),
    foldedGroup(action, 'na', 'Not needed for this map', notNeeded.map(item),
      !!(state.settings.showNa || {})[action]));
  const any = steps.some(s => s.applies) || extras.length;
  const card = el('div', { class: 'card action', 'data-action': action },
    el('div', { class: 'head' }, el('h2', { text: a.title }),
      presetMenu(action)),
    el('p', { class: 'lead', text: a.lead }),
    action === 'editor' ? editorVersionRow() : null,
    any ? list : el('p', { class: 'muted', text: 'Nothing to do here for this map.' }),
    el('div', { class: 'foot' },
      el('button', { class: 'btn primary needs-idle', text: a.title, disabled: !any || !!state.running,
        'data-off': !any, onclick: () => runAction(action) })),
    any ? el('div', { class: 'shell' }, '$ ', el('span', { class: 'cmd' }), el('span', { class: 'cursor' })) : null);
  if (any) setTimeout(() => shellLine(action));
  return card;
}

function foldedGroup(owner, key, title, items, openByDefault) {
  if (!items.length) return null;
  const k = owner + ':' + key;
  const kept = (state.settings.folds || {})[k];
  return el('details', { class: 'grp', open: kept === undefined ? !!openByDefault : kept, ontoggle: e => {
    state.settings.folds = Object.assign({}, state.settings.folds, { [k]: e.target.open });
    saveSettings(); } },
    el('summary', {}, el('span', { text: title }), el('span', { class: 'n', text: String(items.length) })),
    el('ul', { class: 'steps' }, items));
}

function stepItem(action, s, checked) {
  const locked = s.locked && s.applies;
  const id = 'opt' + (++optionSeq);
  const box = el('input', { type: 'checkbox', checked: !!checked, disabled: locked || !s.applies,
    'data-key': s.key, 'aria-labelledby': id, onchange: () => {
      if (s.key === 'x:stripIndent') setStripIndent(box.checked);
      rememberChoice(action); shellLine(action); } });
  return el('li', { class: 'step' + (locked ? ' locked' : '') + (s.applies ? '' : ' na'), onclick: e => tickFrom(e, box) },
    box, el('div', {}, el('div', { class: 't', id, text: s.label }),
      s.detail ? el('div', { class: 'd', text: s.detail }) : null,
      s.why && (locked || !s.applies) ? el('div', { class: 'why', text: s.why }) : null));
}

let optionSeq = 0;
function tickFrom(e, box) {
  if (box.disabled || e.target === box || e.target.closest('a, button, input, select, textarea, summary, label')) return;
  if (window.getSelection && String(window.getSelection())) return;
  box.click();
}

function readChoices(action) {
  const card = $('.action[data-action="' + action + '"]');
  const options = {}, extras = {};
  for (const box of $$('input[data-key]', card)) {
    const k = box.dataset.key;
    if (k.startsWith('x:')) extras[k.slice(2)] = box.checked;
    else options[k] = box.checked;
  }
  return { options, extras };
}

function rememberChoice(action) {
  if (state.settings.remember === false) return;
  const { options } = readChoices(action);
  state.settings.last = Object.assign({}, state.settings.last, {
    [action]: Object.assign({}, (state.settings.last || {})[action], options) });
  saveSettings();
}

function presetMenu(action) {
  const presets = (state.settings.presets || {})[action] || {};
  const sel = el('select', { class: 'field', style: 'width:auto', title: 'Presets',
    onchange: async e => {
      const v = e.target.value;
      e.target.value = '';
      if (v === '__default') {
        if (state.settings.last) delete state.settings.last[action];
        saveSettings(); renderActions();
      } else if (v === '__save') {
        const name = await askText('Save these choices as a preset', 'Name');
        if (!name) return;
        state.settings.presets = Object.assign({}, state.settings.presets);
        state.settings.presets[action] = Object.assign({}, presets, { [name]: readChoices(action).options });
        saveSettings(); renderActions(); toast('Preset "' + name + '" saved.');
      } else if (v === '__remember') {
        state.settings.remember = state.settings.remember === false;
        saveSettings(); renderActions();
      } else if (v.startsWith('p:')) {
        const p = presets[v.slice(2)] || {};
        state.settings.last = Object.assign({}, state.settings.last, { [action]: p });
        saveSettings(); renderActions();
      }
    } },
    el('option', { value: '', text: 'Presets' }),
    el('option', { value: '__default', text: 'Recommended (the defaults)' }),
    Object.keys(presets).map(n => el('option', { value: 'p:' + n, text: n })),
    el('option', { value: '__save', text: 'Save these choices...' }),
    el('option', { value: '__remember', text: (state.settings.remember === false ? 'Remember my choices' :
      'Stop remembering my choices') }));
  return sel;
}

function askText(title, label, value) {
  const input = el('input', { class: 'field', type: 'text', value: value || '' });
  const body = el('div', {}, el('div', { class: 'muted', text: label, style: 'margin-bottom:6px' }), input);
  setTimeout(() => input.focus(), 30);
  return dialog(title, body, [['Cancel', null], ['Save', '__ok', true]]).then(v => v ? input.value.trim() : null);
}

async function runAction(action) {
  if (state.running) return;
  const a = ACTIONS[action];
  const { options, extras } = readChoices(action);
  const params = { options, extras: {} };
  if (extras.models) params.extras.models = true;
  if (extras.modelNames) params.extras.model_names = true;
  if (extras.singlePlayer) params.extras.single_player = true;
  if (extras.portraits) params.extras.portraits = true;
  if (extras.dataPointers) params.extras.data_pointers = true;
  if (extras.kkTextures) params.extras.kk_textures = true;
  if (extras.disabledIcons) params.extras.disabled_icons = true;
  if (extras.consoleSides) params.extras.console_sides = true;
  if (extras.uabi) params.extras.uabi = true;
  if (extras.preload) params.extras.preload = true;
  if (extras.attributes) params.extras.attributes = true;
  if (extras.gameOverrides) params.extras.game_overrides = true;
  else if (extras.gameOverridesIdentical) params.extras.game_overrides = 'identical';
  if (extras.graphicsModes) params.extras.graphics_modes = true;
  if (extras.requirements) params.extras.requirements = true;
  if (extras.modelPaths) params.extras.model_paths = true;
  if (extras.fdf) params.extras.fdf = true;
  if (extras.nullHandles) params.extras.null_handles = true;
  if (extras.minify) params.extras.minify = true;
  if (extras.commentBlocks) params.extras.comment_blocks = true;
  if (extras.slkObjects) params.extras.slk_objects = true;
  if (extras.shrinkModels || extras.shrinkModelsLossy) params.extras.shrink_models = { lossy: !!extras.shrinkModelsLossy };
  if (extras.portraits && extras.portraitUpgrade) params.extras.portraits = 'upgrade';
  else if (extras.portraits && extras.portraitStamp) params.extras.portraits = 'stamp';
  if (extras.lobbyImage) {
    const img = await api().pick_file('image');
    if (state.running) return;
    if (!img) { toast('Choose a picture for "Use my own lobby image", or untick it.'); return; }
    params.extras.lobby_image = img;
  }
  if (extras.card && state.extras.card) params.extras.card = state.extras.card;
  if (extras.translation && state.extras.translation) {
    params.extras.translation = state.extras.translation.file;
    if (state.extras.translation.keep && state.extras.translation.check.keepable) params.extras.translation_keep = true;
    if (state.extras.translation.layers) params.extras.translation_layers = true;
  }
  if (extras.stripIndent) params.extras.strip_indent = true;
  if (extras.shrink || extras.shrinkLossy) {
    params.extras.shrink = { recompress: true, blp: true, dedup: true };
    if (extras.shrinkLossy) params.extras.shrink.lossy = true;
  }
  if (action === 'editor' && state.editorVersion !== 'reforged') params.editor_version = state.editorVersion;
  status(a.label);
  try {
    const r = await run(action, params, { label: a.label });
    state.results[action] = r;
    renderResult(action, r);
    status(r.outcome === 'ok' ? 'Done.' : r.outcome === 'partial' ? 'Done, with some leftovers.' :
      r.outcome === 'nothing' ? 'Nothing to do.' : 'It did not work.');
  } catch (e) { failed(e, a.title); }
}

function renderResult(action, r) {
  const a = ACTIONS[action];
  const badge = { ok: ['good', 'Done'], partial: ['warn', 'Done, with leftovers'], nothing: ['', 'Nothing to do'],
    failed: ['bad', 'Did not work'] }[r.outcome] || ['', r.outcome];
  const ch = r.changes || { files: [], notes: [] };
  const card = el('div', { class: 'card', id: 'result-' + action },
    el('div', { class: 'row' }, el('h2', { class: 'grow', text: a.title + ': result' }),
      el('span', { class: 'badge ' + badge[0], text: badge[1] })),
    linesView(r.lines),
    ch.files.length || ch.notes.length ? el('div', {}, el('h3', { text: 'What changed' }),
      ch.files.length ? el('div', { class: 'scroll', style: 'max-height:240px' }, el('table', { class: 'grid' },
        el('thead', {}, el('tr', {}, el('th', { text: 'File' }), el('th', { text: 'How' }), el('th', { text: 'Why' }))),
        el('tbody', {}, ch.files.map(f => el('tr', {}, el('td', { class: /[.\\(]/.test(f.file) ? 'mono' : null, text: f.file }),
          el('td', { text: f.how }), el('td', { class: 'muted', text: f.why })))))) : null,
      ch.notes.map(n => el('div', { class: 'muted', text: n }))) : null,
    el('div', { class: 'foot row', style: 'margin-top:14px' },
      r.file ? folderButton(r.file) : null,
      el('button', { class: 'btn', text: 'Copy report', onclick: async () => {
        await copyText(plainReport(r.lines)); toast('The report is in the clipboard.'); } }),
      el('button', { class: 'btn ghost', text: 'Report a problem', onclick: reportProblem })));
  const old = $('#result-' + action);
  if (old) old.replaceWith(card); else $('#results-' + action).prepend(card);
  card.scrollIntoView({ behavior: 'smooth', block: 'start' });
}

function plainReport(lines) {
  return lines.map(([style, text]) => (style === 'title' ? '## ' : '') + text).join('\n');
}

async function reportProblem() {
  const parts = ['Version: ' + (state.hello ? state.hello.version : '?')];
  if (state.lastError) parts.push('', '### Error', state.lastError.what + ': ' + state.lastError.message,
    '```', (state.lastError.trace || '').slice(-2500), '```');
  if (state.open) parts.push('Map: ' + state.open.name + ' (' + mb(state.open.size) + ')', '',
    '### Diagnosis', '```', plainReport(state.open.lines), '```');
  const otherTitles = { port: 'Port', cheatpacks: 'Cheat pack' };
  for (const [action, r] of Object.entries(state.results)) {
    parts.push('', '### ' + (ACTIONS[action] ? ACTIONS[action].title : otherTitles[action] || action), '```',
      plainReport(r.lines || []), '```');
  }
  parts.push('', 'What I expected, and what happened instead:', '');
  const body = parts.join('\n');
  const title = 'Problem with ' + (state.open ? state.open.name : 'the Doctor');
  const text = el('textarea', {}, body);
  const gh = !!(state.hello && state.hello.repository);
  const sendable = gh && !web() && state.map && state.open && !state.running;
  const noEdit = !!(sendable && state.open.summary && state.open.summary.no_edit);
  const sendBox = sendable ? optionItem({ disabled: noEdit, tag: mb(state.open.size),
    title: 'Also send this map to the Doctor\'s author',
    detail: noEdit ? 'Not allowed to edit' : 'It goes only to the author, who uses it to fix this problem; it is ' +
      'deleted after 30 days. The issue gets a short code of it, never the map\'s folder.' }) : null;
  const where = gh ? (sendable ? 'Opens a GitHub issue with this text; the map goes only if you tick the box ' +
    'below.' : 'Opens a GitHub issue with this text; the map is never attached.') : 'Copy this text into your report.';
  const v = await dialog('Report a problem', el('div', {}, el('p', { class: 'muted', text: where }), text,
    sendBox ? el('ul', { class: 'steps' }, sendBox) : null),
    [['Cancel', null], ['Copy', 'copy'], gh ? ['Open GitHub issue', 'gh', true] : null].filter(Boolean));
  if (v === 'copy') { await copyText(text.value); toast('The report is in the clipboard.'); }
  if (v === 'gh') {
    const send = !!(sendBox && !noEdit && sendBox.querySelector('input').checked);
    const report = send ? await reportSendMap(text.value) : text.value;
    const r = await api().report_problem(title, report);
    if (r && r.cut && await copyText(report)) toast('The report was too long for the GitHub address: the issue has ' +
      'its beginning, and the whole text is in the clipboard to paste there.', { sticky: true });
  }
}

async function reportSendMap(report) {
  let why = null;
  try {
    const r = await run('report_upload', {}, { label: 'Sending the map to the author...' });
    if (r && r.outcome === 'ok' && r.id) {
      toast('The map was sent to the author.');
      const lines = report.split('\n');
      lines.splice(1, 0, 'Map sent to the author: ' + r.id);
      return lines.join('\n');
    }
    why = (r && r.error) || 'no answer';
  } catch (e) {
    if (e && e.busy) { toast(e.message); return report; }
    why = e && e.cancelled ? 'cancelled' : (e && e.message) || String(e);
  }
  toast('The map was not sent (' + why + '). The issue opens without it.', { bad: true, sticky: true });
  return report;
}

function offerUpdate(release) {
  const v = (release.version || '').replace(/^v/i, '');
  const u = $('#update');
  const offer = () => {
    u.className = 'badge info';
    u.textContent = 'Version ' + v + ' is out';
    u.style.cursor = 'pointer';
  };
  const idle = () => { if (state.running && state.running !== UPDATING) toast(BUSY); return !state.running; };
  offer();
  u.onclick = async () => {
    if (!idle()) return;
    const ok = await dialog('Update', el('p', { text: 'Version ' + v + ' is available (you have ' +
      state.hello.version + '). Install it now? The program restarts.' }),
      [['Not now', null], ['Install', true, true]]);
    if (!ok || !idle()) return;
    state.running = UPDATING;
    setBusy(true);
    status('Downloading the new version...');
    u.textContent = 'Downloading the new version...';
    u.style.cursor = 'default';
    let r;
    try {
      r = await api().install_update(release);
    } finally {
      state.running = null;
      setBusy(false);
      offer();
    }
    if (r !== true) toast('The update failed: ' + r + '. The release page opened instead.', { bad: true });
  };
}

function offerIndex(release, missing) {
  toast('The file name index (names.npz, ' + mb(release.index_size || 0) + ') is ' + (missing ? 'missing' :
    'out of date') + '. It names more files in maps with damaged file tables.',
  { sticky: true, actions: [['Download', () => { api().download_index(release); toast('Downloading the index...'); }],
    ['Later', () => {}]] });
}

const TABS = ['card', 'reforged', 'files', 'script', 'cheatpacks', 'qol', 'triggers', 'translation', 'compare', 'port',
  'models', 'diagnose', 'guide'];
const TAB_DATA = { card: loadCard, files: loadFiles, script: loadScript, cheatpacks: loadCheatpacks, qol: loadQol,
  triggers: loadTriggers, reforged: checkReforgedQuietly, models: loadModels };

const MODES = { fix: ['fix', 'reforged'], editor: ['editor', 'card', 'triggers'], port: ['port'],
  cheatpacks: ['cheatpacks'], qol: ['qol'], translation: ['translation'], inspect: ['files', 'script', 'compare'],
  models: ['models'], diagnose: ['diagnose'], guide: ['guide'] };
const modeOf = name => Object.keys(MODES).find(m => MODES[m].includes(name));

const TAB_WHAT = { card: 'Reading the map card', files: 'Listing the files', script: 'Reading the script',
  cheatpacks: 'Reading the cheat packs', qol: 'Reading the map for the QoL edits', triggers: 'Reading the triggers',
  reforged: 'Checking whether it runs on Reforged', models: 'Listing the models' };

function setTabState(name, st) {
  state.tabState[name] = st;
  for (const b of $$('[data-tab="' + name + '"]')) {
    b.disabled = st === 'wait';
    b.classList.toggle('loading', st === 'wait');
    b.classList.toggle('failed', st === 'failed');
    b.title = st === 'wait' ? 'Loading: the tab opens when its data is ready.' :
      st === 'failed' ? 'Loading failed: open the tab to try again.' : '';
  }
}

async function loadTabsInBackground(gen) {
  const groups = loadTranslationGroups(gen);
  const left = TAB_ORDER.slice();
  const lane = async () => { while (left.length && gen === state.gen) await loadTab(left.shift(), gen); };
  await Promise.all(Array.from({ length: tabLanes() }, lane));
  await groups;
}

function tabLanes() {
  const big = state.open && state.open.size > 300e6;
  return window.doctorWeb || big || (navigator.hardwareConcurrency || 2) < 6 ? 1 : 2;
}

let loadingTab = null;
async function loadTab(name, gen) {
  loadingTab = name;
  const loaded = TAB_DATA[name](gen).then(() => false);
  loadingTab = null;
  let limit;
  const timedOut = await Promise.race([loaded,
    new Promise(r => { limit = setTimeout(() => r(true), TAB_TIME_LIMIT * 1000); })]);
  clearTimeout(limit);
  if (timedOut && gen === state.gen) {
    tabFailed(name, { cancelled: true });
    for (const id of state.quietJobs) if (state.jobs[id] && state.jobs[id].tab === name) cancelJob(id);
  }
}

const TAB_ORDER = ['script', 'cheatpacks', 'card', 'qol', 'models', 'files', 'triggers'];
const TAB_TIME_LIMIT = 300;

function selectTab(name) {
  if (!ACTIONS[name] && state.tabState[name] === 'wait') return;
  const mode = modeOf(name);
  state.mode = mode;
  state.pane[mode] = name;
  $$('#modes button').forEach(b => b.classList.toggle('on', b.dataset.mode === mode));
  $$('.mode').forEach(m => m.classList.toggle('hidden', m.id !== 'mode-' + mode));
  const box = $('#mode-' + mode);
  $$('.subtabs button', box).forEach(b => b.classList.toggle('on', b.dataset.tab === name));
  $$('.tab', box).forEach(t => t.classList.toggle('hidden', t.id !== 'tab-' + name));
  $('#main').scrollTop = 0;
}

function selectMode(mode) {
  if (!state.open && !state.map) return;
  const last = state.pane[mode];
  const ready = n => ACTIONS[n] || state.tabState[n] !== 'wait';
  const name = last && ready(last) ? last : MODES[mode].find(ready);
  if (name) selectTab(name);
}

function tabBody(name, ...kids) {
  $('#tab-' + name).replaceChildren(...kids.flat().filter(k => k !== null && k !== undefined && k !== false));
}
function tabFailed(name, e) {
  const what = TAB_WHAT[name];
  setTabState(name, 'failed');
  tabBody(name, el('div', { class: 'card' }, el('div', { class: 'report' },
    el('div', { class: 'l bad', text: what + (e && e.cancelled ? ' was cancelled.' : ' failed.') }),
    e && e.cancelled ? null : el('div', { class: 'l info', text: (e && e.message) || '' })),
  el('button', { class: 'btn small', text: 'Try again', onclick: () => {
    setTabState(name, 'wait');
    tabBody(name, el('div', { class: 'card muted', text: 'Loading again...' }));
    TAB_DATA[name](state.gen);
  } })));
}

function colored(text) {
  const out = el('div', { class: 'colorpreview', translate: 'no' });
  let color = null, buf = '';
  const flush = () => { if (buf) out.appendChild(el('span', { style: color ? 'color:#' + color : null, text: buf }));
    buf = ''; };
  for (let i = 0; i < (text || '').length; i++) {
    const rest = text.slice(i);
    let m = /^\|c[0-9a-fA-F]{2}([0-9a-fA-F]{6})/.exec(rest);
    if (m) { flush(); color = m[1]; i += 9; continue; }
    if (/^\|r/i.test(rest)) { flush(); color = null; i += 1; continue; }
    if (/^\|n/i.test(rest)) { buf += '\n'; i += 1; continue; }
    buf += text[i];
  }
  flush();
  return out;
}

const CARD_FIELDS = [
  ['name', 'Map name', 'text'], ['author', 'Author', 'text'], ['players_suggested', 'Suggested players', 'text'],
  ['description', 'Description', 'area'], ['lobby_name', 'Name in the game list', 'text'],
  ['loading.title', 'Loading screen title', 'text'], ['loading.subtitle', 'Loading screen subtitle', 'text'],
  ['loading.text', 'Loading screen text', 'area'],
  ['prologue.title', 'Prologue title', 'text'], ['prologue.subtitle', 'Prologue subtitle', 'text'],
  ['prologue.text', 'Prologue text', 'area'],
];

function getPath(obj, path) { return path.split('.').reduce((o, k) => (o || {})[k], obj); }

function cardChange(path, value) {
  const original = getPath(state.card, path);
  const ch = state.extras.card || {};
  const [a, b] = path.split('.');
  if (b) {
    ch[a] = Object.assign({}, ch[a]);
    if (value === original) delete ch[a][b]; else ch[a][b] = value;
    if (!Object.keys(ch[a]).length) delete ch[a];
  } else if (value === original) delete ch[a]; else ch[a] = value;
  state.extras.card = Object.keys(ch).length ? ch : null;
  renderActions();
}

async function loadCard(gen) {
  try {
    const [card, minimap, preview] = await Promise.all([run('card', {}, { quiet: true }), imageOf('minimap'),
      imageOf('preview')]);
    if (gen !== state.gen) return;
    state.card = card;
    state.imageData = { minimap, preview };
    renderCard();
    setTabState('card', 'ready');
  } catch (e) { if (gen === state.gen) tabFailed('card', e); }
}

function renderCard() {
  const c = state.card;
  if (c && c.ok === false) {
    tabBody('card', el('div', { class: 'card muted', text: c.message || 'The map card cannot be read.' }));
    return;
  }
  const form = el('div', { class: 'form' });
  for (const [path, label, kind] of CARD_FIELDS) {
    const value = getPath(c, path);
    if (value === undefined || value === null) continue;
    const pending = state.extras.card && getPath(state.extras.card, path);
    const input = kind === 'area' ? el('textarea', {}, pending !== undefined && pending !== null ? pending : value) :
      el('input', { type: 'text', value: pending !== undefined && pending !== null ? pending : value });
    let preview = colored(input.value);
    const from = el('input', { type: 'color', value: '#ffcc00' }), to = el('input', { type: 'color', value: '#ff3300' });
    const grad = el('div', { class: 'gradient' }, el('span', { class: 'faint', text: 'Gradient' }), from, to,
      el('button', { class: 'btn small', text: 'Apply to the text', onclick: async () => {
        const plain = input.value.replace(/\|c[0-9a-fA-F]{8}|\|r/g, '');
        try {
          input.value = await run('gradient', { text: plain, colors: [from.value.slice(1), to.value.slice(1)] },
            { quiet: true });
          input.dispatchEvent(new Event('input'));
        } catch (e) { toast('The gradient failed: ' + (e.message || e), { bad: true }); }
      } }));
    input.addEventListener('input', () => {
      const fresh = colored(input.value);
      preview.replaceWith(fresh);
      preview = fresh;
      input.classList.toggle('changed', input.value !== value);
      cardChange(path, input.value);
    });
    input.classList.toggle('changed', input.value !== value);
    form.append(el('label', { text: label }), el('div', {}, input, preview, kind === 'text' || kind === 'area' ? grad :
      null));
  }
  const players = (c.players || []).length ? el('div', {}, el('h3', { text: 'Players' }), el('div', { class: 'form' },
    c.players.map(p => [el('label', { text: 'Player ' + (p.index + 1) + (p.race ? ' (' + p.race + ')' : '') }),
      el('input', { type: 'text', value: p.name, oninput: e => setListName('players', p, e.target) })]).flat())) : null;
  const forces = (c.forces || []).length ? el('div', {}, el('h3', { text: 'Teams' }), el('div', { class: 'form' },
    c.forces.map(f => [el('label', { text: 'Team ' + (f.index + 1) }),
      el('input', { type: 'text', value: f.name, oninput: e => setListName('forces', f, e.target) })]).flat())) : null;
  const images = el('div', { class: 'row wrap', style: 'gap:18px' },
    ['minimap', 'preview'].map(which => imageSlot(which, (c.images || {})[which])));
  const info = c.info || {};
  const chatCommandText = (list) => (list || [])
    .map(x => typeof x === 'string' ? x : String(x.text || ''))
    .map(t => t.trim()).filter(t => t).join('\n');
  const infoCard = el('div', { class: 'card' }, el('h2', { text: 'What the map says about itself' }),
    el('div', { class: 'form' },
      el('label', { text: 'Language' }), el('div', { style: 'padding-top:7px', text: describeLanguage(info.language) }),
      el('label', { text: 'Save' }), el('div', { style: 'padding-top:7px', text: describeSave(info.save) })),
    chatCommandsBox(info, chatCommandText));
  const noEdit = !!(state.open && state.open.summary.no_edit);
  tabBody('card',
    el('div', { class: 'card' }, el('h2', { text: 'Map card' }),
      el('p', { class: 'lead', text: noEdit ? 'Shown as it is: the author of this map does not allow edits.' :
        'Changes go into the next copy ("Apply the map card changes" in Fix or Editor).' }),
      form, players, forces,
      el('h3', { text: 'Images' }), images),
    infoCard);
  if (noEdit) $$('input, textarea, button', $('#tab-card')).forEach(x => { x.disabled = true; });
}

function setListName(list, item, input) {
  const ch = state.extras.card || {};
  const arr = (ch[list] || []).filter(x => x.index !== item.index);
  if (input.value !== item.name) arr.push({ index: item.index, name: input.value });
  if (arr.length) ch[list] = arr; else delete ch[list];
  input.classList.toggle('changed', input.value !== item.name);
  state.extras.card = Object.keys(ch).length ? ch : null;
  renderActions();
}

function describeLanguage(lang) {
  if (!lang) return 'unknown';
  if (typeof lang === 'string') return lang;
  return (lang.language || 'unknown') + (lang.script ? ' (' + lang.script + ' script)' : '');
}

const MATCH_TEXT = { true: 'whole message', false: 'contains', null: 'decided by the script' };
function chatCommandsBox(info, chatCommandText) {
  const list = (info.chat_commands || []).map(x => typeof x === 'string' ? { text: x, exact: true, count: 1 } : x);
  const compared = info.chat_compared || [];
  const head = el('div', { class: 'row', style: 'margin:16px 0 6px' },
    el('h3', { class: 'grow', style: 'margin:0', text: 'Chat commands' }),
    list.length ? el('span', { class: 'faint', text: list.length + (list.length === 1 ? ' command' : ' commands') }) :
      null,
    chatCommandText(list) ? el('button', { class: 'btn small ghost', text: 'Copy all', onclick: async () => {
      await copyText(chatCommandText(list));
      toast('The commands are in the clipboard, one per line.');
    } }) : null);
  if (!list.length && !compared.length) {
    return el('div', {}, head, el('p', { class: 'muted', text: 'None found in the script.' }));
  }
  const cell = x => {
    if (x.text === '') return el('td', { class: 'faint', text: '(any message)' });
    if (x.text === null || x.text === undefined) {
      return el('td', { class: 'faint' }, el('span', { class: 'mono', text: x.expr || '?' }),
        el('span', { class: 'tag', text: 'built by the script' }));
    }
    return el('td', {}, el('span', { class: 'mono cmd', text: x.text }),
      x.decoded ? el('span', { class: 'tag', text: 'decoded' }) : null);
  };
  return el('div', {}, head,
    list.length ? el('div', { class: 'scroll', style: 'max-height:360px' }, el('table', { class: 'grid chat' },
      el('thead', {}, el('tr', {}, el('th', { text: 'Command' }), el('th', { text: 'Match' }),
        el('th', { text: 'Triggers' }))),
      el('tbody', {}, list.map(x => el('tr', {}, cell(x),
        el('td', { class: 'muted', text: MATCH_TEXT[x.exact === undefined ? null : x.exact] }),
        el('td', { class: 'muted', text: String(x.count || 1) })))))) : null,
    compared.length ? el('div', { style: 'margin-top:10px' },
      el('div', { class: 'faint', style: 'margin-bottom:6px', text: 'Also compared with the chat message:' }),
      el('div', { class: 'chips' }, compared.map(t => el('span', { class: 'chip static mono', text: t })))) : null);
}

function describeSave(save) {
  if (!save) return 'nothing the script shows';
  if (typeof save === 'string') return save;
  const parts = [];
  if ((save.kinds || []).length) parts.push(save.kinds.join(', '));
  const files = save.files || {};
  if ((files.writes || []).length) parts.push('writes ' + files.writes.slice(0, 6).join(', '));
  if ((files.reads || []).length) parts.push('reads ' + files.reads.slice(0, 6).join(', '));
  if ((save.game_caches || []).length) parts.push('game cache ' + save.game_caches.slice(0, 4).join(', '));
  if ((save.commands || []).length) parts.push('commands ' + save.commands.slice(0, 6).join(', '));
  if (save.platform && Object.keys(save.platform).length) parts.push('platform: ' + Object.keys(save.platform).join(', '));
  return parts.length ? parts.join('; ') : 'nothing the script shows';
}

function imageSlot(which, name) {
  const img = state.imageData[which];
  const box = el('div', { class: 'preview', style: 'width:200px;height:200px;min-height:0' },
    img ? rgbaCanvas(img, 180) : el('span', { class: 'faint', text: name ? 'cannot show it' : 'none' }));
  const label = { minimap: 'Minimap', preview: 'Preview' }[which];
  return el('div', {}, el('div', { class: 'muted', text: label + (name ? ' (' + name + ')' : '') }), box,
    el('button', { class: 'btn small', style: 'margin-top:6px', text: 'Replace...', onclick: () => replaceImage(which,
      box) }));
}

async function replaceImage(which, box) {
  const p = await api().pick_file('image');
  if (!p) return;
  const ext = p.toLowerCase().split('.').pop();
  if (!['png', 'jpg', 'jpeg', 'bmp'].includes(ext)) { toast('Choose a PNG, JPG or BMP image.', { bad: true }); return; }
  let b64 = null;
  try { b64 = await api().read_file(p); } catch (e) { b64 = null; }
  if (!b64) {
    toast('The image ' + base(p) + ' could not be read: pick a valid PNG, JPG or BMP under 32 MB.', { bad: true });
    return;
  }
  const img = new Image();
  img.onload = () => {
    const size = which === 'minimap' ? 256 : Math.min(256, Math.max(img.width, img.height));
    const c = el('canvas', { width: size, height: size });
    const ctx = c.getContext('2d');
    ctx.drawImage(img, 0, 0, size, size);
    const data = ctx.getImageData(0, 0, size, size).data;
    let bin = '';
    for (let i = 0; i < data.length; i += 0x8000) bin += String.fromCharCode.apply(null, data.subarray(i, i + 0x8000));
    const ch = state.extras.card || {};
    ch.images = Object.assign({}, ch.images, { [which]: { width: size, height: size, rgba: btoa(bin) } });
    state.extras.card = ch;
    c.style.width = '180px';
    box.replaceChildren(c);
    renderActions();
  };
  img.onerror = () => toast('The image ' + base(p) + ' could not be read: pick a valid PNG, JPG or BMP under 32 MB.',
    { bad: true });
  img.src = 'data:image/' + (ext === 'jpg' ? 'jpeg' : ext) + ';base64,' + b64;
}

function renderReforged() {
  const base = state.reforged;
  if (!base) { tabBody('reforged', el('div', { class: 'card muted', text: 'Checking...' })); return; }
  const g = state.gameCheck;
  const older = g && g.version;
  if (older && !g.result) {
    tabBody('reforged', el('div', { class: 'card' }, gamePicker(base, older),
      g.error ? el('p', { class: 'muted' }, el('span', { text: 'Could not check:' }), ' ', el('span', { text: g.error }))
        : el('p', { class: 'muted', text: 'Checking...' })));
    return;
  }
  const r = older ? g.result : base;
  const sev = { blocker: 'bad', warning: 'warn', info: 'info' };
  const verdict = older ? ({ 'v-yes': 'Yes, it should run on this version.',
    'v-probably': 'Probably: nothing known stops it.', 'v-no': 'Not as it is: see the blockers below.',
    'v-unknown': 'Cannot tell.' }[r.verdict_code] || 'Cannot tell.') :
    ({ 'v-yes': 'Yes, it should run on Reforged.', 'v-probably': 'Probably: nothing known stops it.',
      'v-no': 'Not as it is: see the blockers below.', 'v-unknown': 'Cannot tell.' }[r.verdict_code] ||
      'Cannot tell.');
  const fix = { doctor: '"Fix map" or "Open in World Editor" takes care of it.', port: 'It needs a port, not a fix.',
    none: '' };
  const made = r.made_for || base.made_for;
  const items = (r.items || []).map(it => ({ sev: sev[it.severity] || 'info', fix: it.fix,
    label: { blocker: 'Blocker', warning: 'Warning' }[it.severity] || 'Note', text: it.text,
    chip: it.fix === 'doctor' ? ['', 'Fix map fixes it'] : it.fix === 'port' ? ['port', 'needs a port'] : null }));
  const n = s => items.filter(it => it.sev === s).length;
  const fixed = items.filter(it => it.fix === 'doctor').length;
  const word = { 'v-yes': ['good', 'Yes'], 'v-probably': ['info', 'Probably'], 'v-no': ['bad', 'No'] }[r.verdict_code] ||
    ['', '?'];
  const summary = items.length ? [n('bad') + ' blocker(s), ' + n('warn') + ' warning(s), ' + n('info') + ' note(s).',
    fixed ? '"Fix map" takes care of ' + fixed + ' of them.' : '',
    items.some(it => it.fix === 'port') ? 'The script needs a port.' : ''].filter(Boolean) : [];
  tabBody('reforged', el('div', { class: 'card' }, gamePicker(base, older),
    reportView({ verdict: [word[0], word[1], verdict], summary, items }),
    el('details', { class: 'grp' }, el('summary', {}, el('span', { text: 'How the check was made' })),
      el('p', { class: 'muted', style: 'padding:0 10px', text: older ?
        'A "yes" means none of the known limits of that version is there.' :
        'A "yes" means none of the measured problems is there.' }),
      made && made.label ? el('p', { class: 'muted', style: 'padding:0 10px' }, el('span', { text: 'Made for:' }), ' ',
        el('b', { text: made.label }), el('span', { class: 'faint' }, ' (', (made.reasons || []).flatMap((x, i) =>
          (i ? ['; '] : []).concat(el('span', { text: x }))), ')'))
        : null)),
    older ? downgradeCard(older) : null);
}

function downgradeCard(version) {
  const g = state.gameCheck || {};
  return el('div', { class: 'card' },
    el('h2', { text: 'Take the map info to this version' }),
    el('p', { class: 'muted', text: 'Writes war3map.w3i in the format this game reads (flags it does not know cleared). ' +
      'Only the map info: the object data, the triggers and the terrain stay as they are, and the report lists them.' }),
    el('p', { class: 'muted', text: 'To take the whole map to this version, use the Port tab.' }),
    el('div', { class: 'foot' }, el('button', { class: 'btn needs-idle', text: 'Write the older map info',
      disabled: !!state.running, onclick: async () => {
        try {
          g.downgrade = await run('downgrade_w3i', { version }, { label: 'Writing the map info...' });
        } catch (e) { failed(e, 'Writing the map info'); return; }
        renderReforged();
      } })),
    g.downgrade ? el('div', {}, reportLines(g.downgrade.lines || []),
      g.downgrade.file ? el('div', { class: 'foot row' }, el('span', { class: 'faint mono grow', text: g.downgrade.file }),
        folderButton(g.downgrade.file)) : null) : null);
}

function gamePicker(base, current) {
  const list = base.versions || [{ value: '', label: 'Reforged (3.0)' }];
  if (list.length < 2) return null;
  return el('div', { class: 'row' }, el('span', { class: 'muted', text: 'Check against:' }),
    el('select', { class: 'field', style: 'width:auto', title: 'The game version to check the map against',
      onchange: e => checkGameVersion(e.target.value) },
    ...list.map(x => el('option', { value: x.value, text: x.label, selected: (x.value || '') === (current || '') }))));
}

async function checkGameVersion(version) {
  const gen = state.gen;
  if (!version) { state.gameCheck = null; renderReforged(); return; }
  state.gameCheck = { version, result: null };
  renderReforged();
  try {
    const r = await run('reforged', { version }, { quiet: true });
    if (gen !== state.gen || !state.gameCheck || state.gameCheck.version !== version) return;
    state.gameCheck.result = r;
  } catch (e) {
    if (gen !== state.gen || !state.gameCheck || state.gameCheck.version !== version) return;
    state.gameCheck.error = String(e && e.message || e);
  }
  renderReforged();
}

async function loadFiles(gen) {
  try {
    const f = await run('files', {}, { quiet: true });
    if (gen !== state.gen) return;
    state.files = f;
    renderFiles();
    setTabState('files', 'ready');
  } catch (e) { if (gen === state.gen) tabFailed('files', e); }
}

function renderFiles() {
  const f = state.files;
  const all = f.files.map(x => ({ id: x.name, label: x.name, kind: x.kind, size: x.size, about: x.about || '',
    file: x, named: true })).concat((f.unnamed || []).map(x => {
    const id = x.name || '#' + x.block;
    return { id, label: x.path || id, kind: x.kind, size: x.size, about: 'No name: block ' + x.block +
      ', the kind found by its content', file: Object.assign({}, x, { name: id }), named: false };
  }));
  const models = all.filter(x => x.kind === 'model').length;
  const filter = el('input', { class: 'field', type: 'text', placeholder: 'Filter by name or kind',
    style: 'max-width:320px' });
  const rows = el('tbody');
  const preview = el('div', { class: 'preview' }, el('span', { class: 'faint', text: 'Click a file to see it.' }));
  const selected = new Set();
  const shown = () => {
    const q = filter.value.toLowerCase();
    return all.filter(x => !q || x.label.toLowerCase().includes(q) || x.kind.includes(q));
  };
  const allBox = el('input', { type: 'checkbox', title: 'Select all the files the filter shows', onclick: e => {
    for (const x of shown()) { if (e.target.checked) selected.add(x.id); else selected.delete(x.id); }
    draw();
  } });
  const syncAll = list => {
    const n = list.filter(x => selected.has(x.id)).length;
    allBox.checked = !!list.length && n === list.length;
    allBox.indeterminate = n > 0 && n < list.length;
  };
  const count = el('span', { class: 'faint' });
  const draw = () => {
    const list = shown();
    count.textContent = list.length > FILES_LIMIT ? 'showing ' + FILES_LIMIT + ' of ' + list.length : '';
    rows.replaceChildren(...list.slice(0, FILES_LIMIT).map(x => {
      const box = el('input', { type: 'checkbox', checked: selected.has(x.id), onclick: e => { e.stopPropagation();
        if (e.target.checked) selected.add(x.id); else selected.delete(x.id); syncAll(list); } });
      const tr = el('tr', { class: 'click', onclick: () => {
        $$('tr.sel', rows).forEach(r => r.classList.remove('sel')); tr.classList.add('sel'); showPreview(x.file, preview);
      } }, el('td', {}, box), el('td', { class: 'mono' + (x.named ? '' : ' faint'), text: x.label, title: x.about },
        ...(x.named ? lintBadges(x.id) : [])), el('td', { text: x.kind }),
      el('td', { style: 'text-align:right', text: (x.size / 1024).toFixed(x.size < 10240 ? 1 : 0) + ' KB' }));
      return tr;
    }));
    syncAll(list);
  };
  filter.addEventListener('input', draw);
  draw();
  const pkg = !!(state.open && state.open.summary.package);
  tabBody('files', pkg ? null : rawcodesCard(), pkg ? null : recipesCard(), el('div', { class: 'card' },
    el('div', { class: 'row' }, el('h2', { class: 'grow', text: f.files.length + ' files' +
      (f.unnamed && f.unnamed.length ? ', ' + f.unnamed.length + ' without a name' : '') }), filter, count,
      el('button', { class: 'btn needs-idle', text: 'Extract selected...', disabled: !!state.running,
        onclick: () => {
          if (!selected.size) { toast('Tick the files to extract first.'); return; }
          extractFiles('extract', { names: Array.from(selected) });
        } }),
      el('button', { class: 'btn needs-idle', text: 'Extract all...', disabled: !!state.running || !all.length,
        'data-off': !all.length, title: 'Every file, at its path; the ones without a name in a folder named unnamed',
        onclick: () => extractFiles('extract_all', {}) }),
      el('button', { class: 'btn needs-idle', text: 'Extract models...', disabled: !!state.running || !models,
        'data-off': !models, title: 'Every model with the textures and emitter models it needs, at the paths the ' +
          'models cite, so a model viewer opens them',
        onclick: () => extractFiles('extract_all', { kind: 'models' }) })),
    f.error ? el('div', { class: 'report' }, el('div', { class: 'l bad', text: f.error })) : null,
    (f.notes || []).map(n => el('p', { class: 'muted', text: n })),
    lintSummary(f),
    el('div', { class: 'split', style: 'margin-top:12px' },
      el('div', { class: 'scroll' }, el('table', { class: 'grid' }, el('thead', {}, el('tr', {}, el('th', {}, allBox),
        el('th', { text: 'Name' }), el('th', { text: 'Kind' }), el('th', { text: 'Size', style: 'text-align:right' }))),
      rows)), preview)));
}

const FILES_LIMIT = 3000;

async function extractFiles(task, params) {
  if (state.running) return;
  const dir = await api().pick_folder();
  if (!dir) return;
  const label = task === 'extract' ? 'Extracting...' : params.kind === 'models' ? 'Extracting the models...' :
    'Extracting every file...';
  try {
    const r = await run(task, Object.assign({ folder: dir }, params), { label });
    if (r.error) { failed({ message: r.error }, 'Extracting'); return; }
    const n = (r.written || []).length, bad = r.failed || [], kept = (r.exists || []).length,
      same = (r.same || []).length;
    if (bad.length) toast(bad.length + (bad.length === 1 ? ' file' : ' files') + ' could not be extracted: ' +
      bad.slice(0, 5).map(x => x.name + (x.reason ? ' (' + x.reason + ')' : '')).join(', ') +
      (bad.length > 5 ? ', ...' : ''), { bad: true, sticky: true });
    const show = { actions: [[showLabel('Show'), () => showFile(dir)]] };
    if (params.kind === 'models') {
      const out = (r.outside || []).length;
      toast('Extracted ' + r.models + (r.models === 1 ? ' model' : ' models') + ' with ' + r.textures +
        (r.textures === 1 ? ' texture or emitter model' : ' textures and emitter models') +
        (same ? ', ' + same + ' already there' : '') + '.', show);
      if (out) toast(out + (out === 1 ? ' file the models use is' : ' files the models use are') +
        ' not in this file: the game has them, or they are missing.', { ms: 9000 });
    } else {
      toast('Extracted ' + n + (n === 1 ? ' file' : ' files') + (same ? ', ' + same + ' already there' : '') +
        (kept ? ', ' + kept + ' left as they were' : '') + '.', show);
    }
  } catch (e) { failed(e, 'Extracting'); }
}

const LINT_TEXT = {
  not_in_imp: ['not in the import list', 'The World Editor drops it on the next save.'],
  odd_extension: ['not a game file', 'The game does not load this type of file.'],
  game_file: ['replaces a game file', 'The game shows this file instead of its own.'],
};

function lintBadges(name) {
  const codes = ((state.files || {}).lint || {})[name] || [];
  return codes.map(c => el('span', { class: 'badge' + (c === 'game_file' ? '' : ' warn'), style: 'margin-left:6px',
    text: (LINT_TEXT[c] || [c])[0], title: (LINT_TEXT[c] || ['', ''])[1] }));
}

function lintSummary(f) {
  const c = f.lint_counts || {};
  const parts = Object.keys(LINT_TEXT).filter(k => c[k]).map(k => c[k] + ' ' + LINT_TEXT[k][0]);
  return parts.length ? el('p', { class: 'lead', text: 'Imported files: ' + parts.join(', ') + '.' }) : null;
}

const MODEL3D_TEXT = ['The 3D preview needs WebGL, and this browser has none.', 'This model cannot be shown in 3D',
  'This model has no geometry to show.', 'The 3D preview could not start', 'The 3D preview stopped',
  'The 3D preview lost its WebGL context.'];
function model3dButton(file, box, seq) {
  const stage = el('div', {});
  const btn = el('button', { class: 'btn', text: '3D preview', onclick: async () => {
    btn.disabled = true;
    stage.replaceChildren(el('span', { class: 'faint', text: 'Loading...' }));
    try {
      const m = await run('model3d', { name: file.name }, { quiet: true });
      if (box.previewSeq !== seq) return;
      if (m.error || !m.drawable) {
        stage.replaceChildren(el('span', { class: 'faint', text: m.error || (m.version ? 'This model is version ' +
          m.version + '; the 3D preview draws versions 800 to 1100.' : m.reason || 'This model cannot be shown in 3D') }));
        btn.disabled = false;
        return;
      }
      const canvas = el('canvas', { style: 'width:100%;max-width:520px;height:380px;display:block;background:#222;' +
        'touch-action:none' });
      stage.replaceChildren(canvas);
      window.Model3D.t = s => (window.doctorI18n ? window.doctorI18n.tr(s) : s);
      await window.Model3D.show(canvas, m.model, m.textures);
      if ((m.outside || []).length) stage.append(el('p', { class: 'faint', text: m.outside.length +
        ' textures only the game has are not drawn.' }));
    } catch (e) {
      stage.replaceChildren(el('span', { class: 'bad', text: (e && e.message) || String(e) }));
    }
    btn.disabled = false;
  } });
  return el('div', { style: 'width:100%' }, btn, stage);
}
void MODEL3D_TEXT;

async function showPreview(file, box) {
  const seq = box.previewSeq = (box.previewSeq || 0) + 1;
  box.replaceChildren(el('span', { class: 'faint', text: 'Loading...' }));
  try {
    const p = await run('preview', { name: file.name }, { quiet: true });
    if (box.previewSeq !== seq) return;
    if (p.error) box.replaceChildren(el('span', { class: 'bad', text: 'Cannot show it: ' + p.error }));
    else if (p.kind === 'image' && p.rgba) box.replaceChildren(rgbaCanvas(p, 420));
    else if (p.kind === 'image' && p.data) box.replaceChildren(el('img', { src: 'data:' + p.mime + ';base64,' + p.data }));
    else if (p.kind === 'sound') box.replaceChildren(el('audio', { controls: true, src: 'data:' + p.mime + ';base64,' +
      p.data }));
    else if (p.kind === 'text' || p.kind === 'script') box.replaceChildren(el('pre', { class: 'code', style: 'width:100%',
      text: p.text + (p.truncated ? '\n\n(cut short)' : '') }));
    else if (p.kind === 'model') box.replaceChildren(el('pre', { class: 'code', style: 'width:100%',
      text: JSON.stringify(p.info, null, 1) }), model3dButton(file, box, seq));
    else box.replaceChildren(el('div', { style: 'width:100%' },
      p.note ? el('p', { class: 'muted', style: 'margin:0 0 8px', text: p.note }) : null,
      el('pre', { class: 'code', text: p.hex || '(empty)' })));
  } catch (e) {
    if (box.previewSeq !== seq) return;
    box.replaceChildren(el('span', { class: 'bad', text: 'Cannot show it: ' + (e.message || e) }));
  }
}

function rawcodesCard() {
  const body = el('div', {});
  if (state.rawcodes) drawRawcodes(body, state.rawcodes);
  const btn = el('button', { class: 'btn', text: 'Read the raw codes', onclick: async () => {
    if (state.running) return;
    btn.disabled = true;
    body.replaceChildren(el('span', { class: 'faint', text: 'Reading the raw codes...' }));
    try {
      const r = await run('rawcodes', {}, { quiet: true });
      state.rawcodes = r;
      drawRawcodes(body, r);
    } catch (e) {
      body.replaceChildren(el('div', { class: 'report' },
        el('div', { class: 'l bad', text: 'Reading the raw codes failed.' }),
        el('div', { class: 'l info', text: (e && e.message) || String(e) })));
    }
    btn.disabled = false;
  } });
  return el('div', { class: 'card' },
    el('div', { class: 'row' }, el('h2', { class: 'grow', text: 'Raw codes' }), btn),
    el('p', { class: 'lead', text: 'Every object id in the map, with its name.' }),
    body);
}

function nonAsciiIds(text, kinds) {
  const ids = new Set();
  (kinds || []).forEach(k => (k.ids || []).forEach(i => ids.add(i)));
  let n = 0;
  for (const id of ids) {
    for (let i = 0; i < id.length; i++) {
      const c = id.charCodeAt(i);
      if (c < 0x20 || c > 0x7e) { n += 1; break; }
    }
  }
  if (ids.size) return n;
  return (kinds || []).reduce((a, k) => a + (k.ansii || 0), 0);
}

function visibleId(id) {
  let out = '';
  for (const ch of id) {
    const c = ch.codePointAt(0);
    if (c >= 0xDC80 && c <= 0xDCFF) out += '\\x' + (c - 0xDC00).toString(16).padStart(2, '0');
    else if (c < 0x20 || c === 0x7f) out += '\\x' + c.toString(16).padStart(2, '0');
    else out += ch;
  }
  return out;
}

const RAW_LIMIT = 1500;
function drawRawcodes(body, r) {
  if (r.error) {
    body.replaceChildren(el('div', { class: 'report' }, el('div', { class: 'l bad', text: r.error })));
    return;
  }
  const kinds = r.kinds || [];
  const names = r.names || {};
  const rows = [], seen = new Set(), perKind = {};
  for (const k of kinds) {
    for (const id of k.ids || []) {
      if (seen.has(id)) continue;
      seen.add(id);
      const shown = visibleId(id);
      rows.push({ id, shown, odd: shown !== id, name: names[id] || '', kind: k.kind, source: k.source });
      perKind[k.kind] = (perKind[k.kind] || 0) + 1;
    }
  }
  const total = r.total === undefined || r.total === null ? rows.length : r.total;
  const ansii = nonAsciiIds(r.text, kinds);
  const named = rows.filter(x => x.name).length;
  const view = { kind: null, q: '' };
  const tbody = el('tbody', {});
  const count = el('span', { class: 'faint' });
  const chips = el('div', { class: 'chips' });
  const draw = () => {
    const q = view.q.toLowerCase();
    const hit = rows.filter(x => (!view.kind || x.kind === view.kind) &&
      (!q || x.shown.toLowerCase().includes(q) || x.name.toLowerCase().includes(q)));
    tbody.replaceChildren(...hit.slice(0, RAW_LIMIT).map(x => el('tr', {},
      el('td', { class: 'mono rc-id' + (x.odd ? ' warn' : ''), text: x.shown }),
      el('td', { class: x.name ? '' : 'faint', text: x.name || '-' }),
      el('td', { class: 'mono muted', text: x.kind }),
      el('td', { class: 'mono faint', text: x.source }))));
    count.textContent = hit.length > RAW_LIMIT ? 'showing ' + RAW_LIMIT + ' of ' + hit.length :
      hit.length + (hit.length === 1 ? ' code' : ' codes');
    chips.replaceChildren(...[[null, 'all', rows.length]].concat(Object.entries(perKind).map(([k, n]) => [k, k, n]))
      .map(([k, label, n]) => el('button', { class: 'chip' + (view.kind === k ? ' on' : ''), onclick: () => {
        view.kind = k; draw(); } }, label, el('span', { class: 'n', text: String(n) }))));
  };
  const search = el('input', { class: 'field', type: 'search', placeholder: 'Search an id or a name',
    oninput: e => { view.q = e.target.value.trim(); draw(); } });
  draw();
  body.replaceChildren(
    el('div', { class: 'rc-stats' },
      el('span', {}, el('b', { text: String(total) }), ' raw codes'),
      el('span', {}, el('b', { text: String(named) }), ' with a name'),
      el('span', { class: ansii ? 'warn' : '' }, el('b', { text: String(ansii) }), ' not ASCII (the PG family)')),
    rows.length ? el('div', {}, chips,
      el('div', { class: 'row rc-tools' }, search, count),
      el('div', { class: 'scroll', style: 'max-height:440px' }, el('table', { class: 'grid rc' },
        el('thead', {}, el('tr', {}, el('th', { text: 'Id' }), el('th', { text: 'Name' }), el('th', { text: 'Kind' }),
          el('th', { text: 'Source' }))), tbody))) :
      el('p', { class: 'muted', text: 'No object data to read in this map.' }),
    r.note ? el('p', { class: 'faint', style: 'margin:8px 0 0', text: r.note }) : null,
    kinds.length ? el('details', { class: 'rc-about' }, el('summary', { text: 'Sources' }),
      el('table', { class: 'grid', style: 'margin:8px 0' },
        el('thead', {}, el('tr', {}, el('th', { text: 'Source' }), el('th', { text: 'Kind' }),
          el('th', { text: 'Codes' }), el('th', { text: 'Not ASCII' }))),
        el('tbody', {}, kinds.map(k => el('tr', {}, el('td', { class: 'mono', text: k.source }),
          el('td', { class: 'muted', text: k.kind }),
          el('td', { text: String(k.count === undefined || k.count === null ? (k.ids || []).length : k.count) }),
          el('td', { class: k.ansii ? 'warn' : 'faint', text: String(k.ansii || 0) })))))) : null,
    r.text ? el('div', { class: 'row', style: 'margin-top:12px' },
      el('button', { class: 'btn', text: 'Copy all', onclick: async () => {
        await copyText(r.text);
        toast('The raw codes are in the clipboard.');
      } }),
      el('button', { class: 'btn', text: 'Save as...', onclick: async () => {
        const p = await api().pick_save(base(state.map).replace(/\.\w+$/, '') + '_rawcodes.txt', 'text');
        if (p) { await api().write_text(p, r.text); toast('Saved ' + base(p) + '.'); }
      } }),
      el('span', { class: 'faint', text: 'One per line: kind, id, name.' })) : null);
}

const RECIPE_LIMIT = 1500;
function recipesCard() {
  const body = el('div', {});
  if (state.recipes) drawRecipes(body, state.recipes);
  const btn = el('button', { class: 'btn', text: 'Find recipes', onclick: async () => {
    if (state.running) return;
    btn.disabled = true;
    body.replaceChildren(el('span', { class: 'faint', text: 'Looking for recipes...' }));
    try {
      const r = await run('recipes', {}, { quiet: true });
      state.recipes = r;
      drawRecipes(body, r);
    } catch (e) {
      body.replaceChildren(el('div', { class: 'report' },
        el('div', { class: 'l bad', text: 'Finding the recipes failed.' }),
        el('div', { class: 'l info', text: (e && e.message) || String(e) })));
    }
    btn.disabled = false;
  } });
  return el('div', { class: 'card' },
    el('div', { class: 'row' }, el('h2', { class: 'grow', text: 'Item recipes' }), btn),
    el('p', { class: 'lead', text: 'The items the map script combines into another item, with their ids and names.' }),
    body);
}

function drawRecipes(body, r) {
  if (r.error) {
    body.replaceChildren(el('div', { class: 'report' }, el('div', { class: 'l bad', text: r.error })));
    return;
  }
  const list = r.recipes || [];
  const tbody = el('tbody', {});
  const count = el('span', { class: 'faint' });
  const view = { q: '' };
  const draw = () => {
    const q = view.q.toLowerCase();
    const hit = list.filter(x => !q || (x.line || '').toLowerCase().includes(q));
    tbody.replaceChildren(...hit.slice(0, RECIPE_LIMIT).map(x => el('tr', {},
      el('td', { text: x.line || '' }),
      el('td', { class: 'faint', text: x.where || '' }))));
    count.textContent = hit.length > RECIPE_LIMIT ? 'showing ' + RECIPE_LIMIT + ' of ' + hit.length :
      hit.length + (hit.length === 1 ? ' recipe' : ' recipes');
  };
  const search = el('input', { class: 'field', type: 'search', placeholder: 'Search an id or a name',
    oninput: e => { view.q = e.target.value.trim(); draw(); } });
  draw();
  body.replaceChildren(
    list.length ? el('div', {},
      el('div', { class: 'row rc-tools' }, search, count),
      el('div', { class: 'scroll', style: 'max-height:440px' }, el('table', { class: 'grid' },
        el('thead', {}, el('tr', {}, el('th', { text: 'Recipe' }), el('th', { text: 'Where' }))), tbody))) :
      el('p', { class: 'muted', text: 'No recipe found in the script.' }),
    r.note ? el('p', { class: 'faint', style: 'margin:8px 0 0', text: r.note }) : null,
    list.length ? el('div', { class: 'row', style: 'margin-top:12px' },
      el('button', { class: 'btn', text: 'Copy all', onclick: async () => {
        await copyText(r.text);
        toast('The recipes are in the clipboard.');
      } }),
      el('button', { class: 'btn', text: 'Save as...', onclick: async () => {
        const p = await api().pick_save(base(state.map).replace(/\.\w+$/, '') + '_recipes.txt', 'recipes');
        if (!p) return;
        const ext = p.toLowerCase().split('.').pop();
        await api().write_text(p, ext === 'json' ? r.json : ext === 'csv' ? r.csv : r.text);
        toast('Saved ' + base(p) + '.');
      } }),
      el('span', { class: 'faint', text: 'A .txt file has one recipe per line; .json and .csv keep every field.' })) :
      null);
}

async function loadScript(gen) {
  try {
    const s = await run('script', {}, { quiet: true });
    if (gen !== state.gen) return;
    const shown = s.text && s.text.length > 3e6 ? s.text.slice(0, 3e6) + '\n\n(shown up to 3 MB; the export has it all)' :
      s.text;
    tabBody('script', el('div', { class: 'card' },
      el('div', { class: 'row' }, el('h2', { class: 'grow', text: (s.name || 'Script') + (s.size ? ' (' + mb(s.size) +
        ')' : '') }),
      s.text ? el('button', { class: 'btn needs-idle', text: 'Export...', onclick: async () => {
        if (state.running) return;
        const p = await api().pick_save(base(state.map).replace(/\.\w+$/, '') + (s.language === 'lua' ? '.lua' : '.j'),
          'script');
        if (!p) return;
        try {
          const r = await run('script_export', { file: p }, { label: 'Saving the script...' });
          if (r.error) { failed({ message: r.error }, 'Saving the script'); return; }
          toast('Saved ' + base(p) + '.');
        } catch (e) { failed(e, 'Saving the script'); }
      } }) : null),
      s.note ? el('p', { class: 'lead', text: s.note }) : null,
      s.language === 'jass' && s.text ? scriptChecksCard() : null,
      s.language === 'jass' && s.text ? scriptLuaCard() : null,
      s.text ? el('pre', { class: 'code', text: shown }) :
        s.error ? el('div', { class: 'report' }, el('div', { class: 'l bad', text: s.error })) :
          el('p', { class: 'muted', text: 'No readable script.' })));
    setTabState('script', 'ready');
  } catch (e) { if (gen === state.gen) tabFailed('script', e); }
}

const HEAT_TEXT = { hot: 'periodic timer', repeat: 'event', once: 'start', unused: 'never runs' };
const RULE_TEXT = { discarded: 'created and thrown away', inline: 'created inside a call, never destroyed',
  never_destroyed: 'kept in a local, never destroyed' };

function scriptChecksCard() {
  const box = el('div', { class: 'muted', text: 'Handle leaks, start-up functions nothing calls, globals ' +
    'read and never set.' });
  const btn = el('button', { class: 'btn', text: 'Script checks', onclick: async () => {
    btn.disabled = true;
    box.replaceChildren(el('span', { class: 'faint', text: 'Checking...' }));
    try {
      const r = await run('script_checks', {}, { quiet: true });
      const kids = (r.lines || []).map((l, i) => el(i ? 'div' : 'p', { class: i ? 'mono' : 'lead', text: l }));
      if (r.leaks && r.leaks.length) {
        const rows = r.leaks.slice(0, 200).map(x => el('tr', {}, el('td', { class: 'mono', text: String(x.line) }),
          el('td', { class: 'mono', text: x['function'] }), el('td', { text: x.creator }),
          el('td', { text: RULE_TEXT[x.rule] || x.rule }), el('td', { text: HEAT_TEXT[x.heat] || x.heat })));
        kids.push(el('div', { class: 'scroll', style: 'max-height:260px;margin-top:8px' }, el('table', { class: 'grid' },
          el('thead', {}, el('tr', {}, el('th', { text: 'Line' }), el('th', { text: 'Function' }),
            el('th', { text: 'Creates' }), el('th', { text: 'Leak' }), el('th', { text: 'Runs on' }))),
          el('tbody', {}, ...rows))));
      }
      box.replaceChildren(...kids);
    } catch (e) { box.replaceChildren(el('span', { class: 'bad', text: 'The checks failed: ' + (e.message || e) })); }
    btn.disabled = false;
  } });
  return el('div', { class: 'card', style: 'margin:10px 0' }, el('div', { class: 'row' },
    el('h3', { class: 'grow', text: 'Script checks' }), btn), box);
}

function scriptLuaCard() {
  const box = el('div', {},
    el('p', { class: 'muted', text: 'Saves a copy of the map with the script in Lua, for the game 1.31 or later. ' +
      'The same code, but some cases only the game decides: they are listed after the conversion. Test the map in ' +
      'game before sharing it.' }));
  const btn = el('button', { class: 'btn needs-idle', text: 'Convert the script to Lua', disabled: !!state.running,
    onclick: async () => {
      if (state.running) return;
      try {
        const r = await run('script_lua', {}, { label: 'Converting the script to Lua...' });
        const cases = r.game_cases || [];
        box.replaceChildren(linesView(r.lines || []),
          cases.length ? el('div', { style: 'margin-top:8px' },
            el('p', { class: 'lead', text: 'What only the game decides' }),
            el('ul', {}, ...cases.map(c => el('li', { class: c.count ? '' : 'faint',
              text: (c.count ? c.count + ' x ' : 'none: ') + c.text })))) : null,
          r.file ? el('div', { class: 'foot row', style: 'margin-top:10px' },
            el('span', { class: 'faint mono grow', text: r.file }), folderButton(r.file)) : null);
      } catch (e) { failed(e, 'Converting the script to Lua'); }
    } });
  return el('div', { class: 'card', style: 'margin:10px 0' }, el('div', { class: 'row' },
    el('h3', { class: 'grow', text: 'Convert the script to Lua' }), btn), box);
}

async function loadCheatpacks(gen) {
  try {
    const s = await run('cheatpacks', {}, { quiet: true });
    if (gen !== state.gen) return;
    if (s.error) { tabFailed('cheatpacks', { message: s.error }); return; }
    state.cheatpacks = s;
    const packs = s.packs || [];
    if (!packs.some(p => p.id === state.cheatPack.id)) state.cheatPack.id = packs.length ? packs[0].id : null;
    renderCheatpacks();
    setTabState('cheatpacks', 'ready');
  } catch (e) { if (gen === state.gen) tabFailed('cheatpacks', e); }
}

function renderCheatpacks() {
  const d = state.cheatpacks;
  if (!d) return;
  const packs = d.packs || [];
  const head = el('div', { class: 'card' },
    el('h2', { text: 'Cheat packs' }),
    el('p', { class: 'lead', text: 'Puts one cheat pack into the map\'s script, obfuscated, with the ' +
      'options below. Saves an edited copy.' }),
    el('div', { class: 'badges' },
      el('span', { class: 'badge ' + (d.language ? 'info' : 'warn'), text: d.language ?
        'The map script is ' + (d.language === 'lua' ? 'Lua' : 'JASS') : 'The map script cannot be written' }),
      d.script ? el('span', { class: 'badge', text: d.script + (d.size ? ' (' + mb(d.size) + ')' : '') }) : null),
    packs.length ? el('p', { class: 'muted', text: packs.length +
      (packs.length === 1 ? ' pack fits' : ' packs fit') + ' this map: pick one and inject it.' }) :
      el('p', { class: 'muted', text: d.why || 'The map script is not one the Doctor can write.' }),
    d.note ? el('p', { class: 'faint', text: d.note }) : null);
  tabBody('cheatpacks', head, cheatpackFound(d), packs.map(cheatpackCard),
    state.cheatPack.result ? cheatpackResult(state.cheatPack.result) : null);
}

function cheatpackFound(d) {
  const found = d.found || [];
  return el('div', { class: 'card', id: 'cheatpacks-found' },
    el('h2', { text: 'Cheat packs already in this map' }),
    found.length ? el('p', { class: 'lead', text: found.length +
      (found.length === 1 ? ' cheat pack' : ' cheat packs') + ' in the map\'s own script.' }) : null,
    found.length ? el('ul', { class: 'steps' }, found.map(cheatpackFoundItem)) :
      el('p', { class: 'muted', text: 'No cheat pack found in this map\'s script.' }));
}

function cheatpackFoundItem(f) {
  return el('li', { class: 'step' }, el('div', { class: 'grow' },
    el('div', { class: 'row' }, el('span', { class: 'grow t', text: f.title || f.id }),
      el('span', { class: 'badge ' + (f.confidence === 'low' ? 'warn' : 'good'),
        text: f.confidence === 'low' ? 'guess' : 'certain' })),
    f.activator ? el('div', { style: 'margin-top:2px' }, el('span', { class: 'mono badge', text: f.activator })) : null,
    el('div', { class: 'faint', text: [f.where, f.evidence].filter(Boolean).join('  -  ') })));
}

function cheatpackCard(p) {
  const chosen = p.id === state.cheatPack.id;
  const radio = el('input', { type: 'radio', name: 'cheatpack', checked: chosen, title: 'Inject this one',
    'aria-label': 'Choose ' + p.title, onchange: () => { state.cheatPack.id = p.id; renderCheatpacks(); } });
  return el('div', { class: 'card', id: 'cheatpack-' + p.id },
    el('div', { class: 'row' }, radio, el('h2', { class: 'grow', text: p.title }),
      el('span', { class: 'badge', text: p.language === 'lua' ? 'Lua' : 'JASS' })),
    p.file ? el('div', { class: 'faint mono', text: p.file }) : null,
    p.needs ? el('div', { class: 'muted', style: 'margin-top:4px', text: 'Works on: ' + p.needs }) : null,
    chosen ? el('div', { class: 'form', style: 'margin-top:12px' }, (p.options || []).map(cheatpackField).flat(),
      el('ul', { class: 'steps', style: 'grid-column:1 / -1' }, stripIndentItem(),
        optionItem({ checked: state.cheatDurable === true,
          title: 'Also keep a readable copy in the map\'s triggers',
          detail: 'So the pack can survive a save in the World Editor; a call to it goes in the first custom text ' +
            'trigger. The copy is readable, not obfuscated. Not tested in the World Editor.',
          onchange: e => { state.cheatDurable = e.target.checked; } })),
      el('div', { style: 'grid-column:1 / -1' }, el('button', { class: 'btn primary needs-idle',
        text: 'Inject the cheat pack', disabled: !!state.running, onclick: runCheatpack }))) : null);
}

function cheatpackField(o) {
  const v = state.cheatPack.options[o.key];
  const value = v === undefined ? o.default : v;
  if (o.kind === 'bool') {
    return [el('ul', { class: 'steps', style: 'grid-column:1 / -1' }, optionItem({
      checked: String(value).toLowerCase() === 'true', title: o.label, detail: o.note, onchange: e => {
        state.cheatPack.options[o.key] = e.target.checked ? 'true' : 'false'; } }))];
  }
  return [el('label', { text: o.label }),
    el('input', { class: 'field', type: 'text', value: value === null || value === undefined ? '' : String(value),
      oninput: e => { state.cheatPack.options[o.key] = e.target.value; } })];
}

function cheatpackOptions() {
  const p = ((state.cheatpacks || {}).packs || []).find(x => x.id === state.cheatPack.id);
  const out = {};
  ((p && p.options) || []).forEach(o => {
    const v = state.cheatPack.options[o.key];
    out[o.key] = v === undefined ? o.default : v;
  });
  return out;
}

async function runCheatpack() {
  if (state.running) return;
  const pack = state.cheatPack.id;
  if (!pack) { toast('Choose a cheat pack first.'); return; }
  status('Injecting the cheat pack...');
  try {
    const r = await run('cheatpack_inject', { pack, options: cheatpackOptions(), strip_indent: stripIndentOn(),
      durable: state.cheatDurable === true },
      { label: 'Injecting the cheat pack...' });
    state.cheatPack.result = r;
    state.results.cheatpacks = r;
    renderCheatpacks();
    status(r.outcome === 'ok' ? 'Cheat pack injected.' : 'The injection stopped.');
    if (r.outcome !== 'ok') toast('The cheat pack was not injected.', { bad: true });
  } catch (e) {
    failed(e, 'Injecting the cheat pack');
    if (e && e.cancelled) { renderCheatpacks(); return; }
    const msg = (e && e.message) || String(e);
    const lines = [['bad', 'The injection stopped: ' + msg]];
    if (e && e.trace) e.trace.split('\n').filter(l => l.trim()).forEach(l => lines.push(['info', '  ' + l]));
    state.cheatPack.result = { outcome: 'failed', lines, pack, file: null };
    renderCheatpacks();
  }
}

function cheatpackResult(r) {
  const ok = r.outcome === 'ok';
  return el('div', { class: 'card' + (ok ? '' : ' bad'), id: 'result-cheatpacks' },
    el('div', { class: 'row' }, el('h2', { class: 'grow', text: 'Cheat pack: result' }),
      el('span', { class: 'badge ' + (ok ? 'good' : 'bad'), text: ok ? 'Injected' : 'Stopped' })),
    ok ? null : el('div', { class: 'report' }, el('div', { class: 'l bad',
      text: 'The cheat pack was not injected.' })),
    linesView(r.lines || []),
    el('div', { class: 'foot row', style: 'margin-top:14px' },
      r.file ? el('span', { class: 'faint mono grow', text: r.file }) : null,
      r.file ? folderButton(r.file) : null,
      ok ? null : el('button', { class: 'btn ghost', text: 'Report a problem', onclick: reportProblem })));
}

const QOL_NUMBERS = [
  ['xp', 'Experience', 'Multiplies the experience: kills and what the triggers give.'],
  ['gold', 'Gold', 'Multiplies every gold gain: kills, triggers, mining, selling.'],
  ['lumber', 'Lumber', 'Multiplies every lumber gain.'],
  ['drop', 'Item drop chance', 'Multiplies the chance of the item drops the script rolls (100% at most).'],
  ['craft', 'Craft success chance', 'Multiplies the chance of the crafts the script rolls (100% at most).'],
  ['respawn', 'Hero revive time', 'Multiplies the time a dead hero waits: 0.5 is half the time, 0 is at once.'],
  ['creep', 'Monster respawn time', 'Multiplies the time a dead monster takes to come back: 0.5 is half the time.'],
];
const QOL_FLAGS = { xp: 'xp', gold: 'gold', lumber: 'lumber', drop: 'drop', craft: 'craft', respawn: 'respawn',
  creep: 'creep',
  noshake: 'noshake', noshake_default: 'noshake-off', reveal: 'reveal', vip: 'vip', qwer: 'qwer' };

async function loadQol(gen) {
  try {
    const s = await run('qol', {}, { quiet: true });
    if (gen !== state.gen) return;
    if (s.error) { tabFailed('qol', { message: s.error }); return; }
    state.qol = s;
    renderQol();
    setTabState('qol', 'ready');
  } catch (e) { if (gen === state.gen) tabFailed('qol', e); }
}

function qolValue(key) {
  const v = state.qolOpt[key];
  return v === undefined ? ((state.qol || {}).defaults || {})[key] : v;
}

function qolOptions() {
  const out = {};
  const d = (state.qol || {}).defaults || {};
  for (const k of Object.keys(QOL_FLAGS)) {
    const v = qolValue(k);
    if (typeof d[k] === 'boolean') { if (v === true) out[k] = true; } else if (v !== undefined && v !== '' &&
      Number(v) !== Number(d[k]) && !isNaN(Number(v))) out[k] = Number(v);
  }
  return out;
}

function qolShell() {
  const cmd = $('#qol-shell .cmd');
  if (!cmd) return;
  const o = qolOptions();
  const name = state.open ? state.open.name : base(state.map);
  cmd.textContent = 'doctor qol "' + name + '"' + Object.keys(o).map(k => ' --' + QOL_FLAGS[k] +
    (o[k] === true ? '' : '=' + o[k])).join('') + (stripIndentOn() ? ' --strip-indent' : '');
}

function qolHint(key, f) {
  if (key === 'xp') {
    return f.xp_calls + ' call(s) of the map give experience or set its rate.' +
      (f.xp_set ? ' ' + f.xp_set + ' set a hero\'s experience or level directly: those stay as they are.' : '');
  }
  if (key === 'gold' && f.save_load) return 'The map has a save/load code: what a load gives back counts as a gain.';
  if (key === 'drop') {
    if (!f.drop_tables) return f.drop_chances + ' item drop roll(s) found.';
    return f.drop_chances + ' item drop roll(s) found. ' + f.drop_tables +
      ' item(s) in the item tables of the World Editor.';
  }
  if (key === 'craft') return f.craft_chances + ' craft roll(s) found.';
  if (key === 'creep') return f.creep_waits + ' wait(s) or timer(s) of a monster respawn found.';
  if (key === 'respawn') {
    return f.revive_waits + ' wait(s) or timer(s) of a hero revive found, in ' + f.revive_functions +
      ' function(s) that revive.';
  }
  return null;
}

function renderQol() {
  const d = state.qol;
  if (!d) return;
  const f = d.found || {};
  const head = el('div', { class: 'card' },
    el('h2', { text: 'Quality of life' }),
    el('p', { class: 'lead', text: 'Makes the map easier to play: more experience, gold and drops, a faster hero ' +
      'revive, no camera shakes. Saves an edited copy.' }),
    el('div', { class: 'badges' },
      el('span', { class: 'badge ' + (d.supported ? 'info' : 'warn'), text: !d.supported ?
        'The map cannot take the QoL edits' : d.language === 'lua' ? 'The map script is Lua' :
        'The map script is JASS' }),
      d.script ? el('span', { class: 'badge', text: d.script }) : null),
    d.supported ? null : el('p', { class: 'muted', text: d.reason || 'The map script is not one the Doctor can edit.' }),
    f.kk_mall || (d.reason || '').indexOf('KK') >= 0 ? el('p', { class: 'faint', text: 'Port to Reforged already ' +
      'unlocks the KK mall items, the map level and the VIP of the platform for every player.' }) : null);
  if (!d.supported) {
    tabBody('qol', head, state.qolResult ? qolResult(state.qolResult) : null, saveCodeCard());
    return;
  }
  const rows = [];
  for (const [key, label, detail] of QOL_NUMBERS) {
    const hint = qolHint(key, f);
    rows.push(el('label', { text: label }), el('div', {},
      el('div', { class: 'row' }, el('span', { class: 'mono', text: 'x' }), el('input', { class: 'field', type: 'number',
        min: '0', step: key === 'respawn' || key === 'creep' ? '0.1' : '0.5', value: String(qolValue(key)), style: 'width:110px',
        'aria-label': label, oninput: e => { state.qolOpt[key] = e.target.value; qolShell(); } })),
      el('div', { class: 'faint', text: detail }), hint ? el('div', { class: 'muted', text: hint }) : null));
  }
  const tick = (key, title, detail, count) => optionItem({ checked: qolValue(key) === true, title, detail, count,
    onchange: e => { state.qolOpt[key] = e.target.checked; qolShell(); } });
  const names = (f.vip_names || []).length ? ' ' + 'Names found:' + ' ' : '';
  const card = el('div', { class: 'card', id: 'qol-options' },
    el('div', { class: 'form' }, rows,
      el('ul', { class: 'steps', style: 'grid-column:1 / -1' },
        tick('noshake', 'The -noshake command', 'Each player can turn the camera shakes of the map off and on.',
          f.shake_calls),
        tick('noshake_default', 'Start with the camera shakes off', 'Every player starts with them off; -noshake ' +
          'turns them back on.'),
        tick('reveal', 'Reveal the whole map', 'The map starts revealed and stays so.', f.fog_calls),
        tick('vip', 'VIP for everyone', 'Every check of a player name against the map\'s list answers as for a ' +
          'listed name. The same checks may guard the author\'s own commands, which open up too.', f.vip_checks),
        tick('qwer', 'Hero keys Q W E R', 'The four hero abilities of the bottom row on Q W E R, and the tooltips ' +
          'show the new key. Other buttons of a hero already on those keys are listed, not moved. Test the map in ' +
          'game.'),
        stripIndentItem()),
      names ? el('div', { class: 'faint', style: 'grid-column:1 / -1' }, el('span', { text: 'Names found:' }), ' ',
        el('span', { class: 'mono', translate: 'no', text: f.vip_names.join(', ') })) : null,
      el('div', { style: 'grid-column:1 / -1' },
        el('div', { class: 'shell', id: 'qol-shell' }, '$ ', el('span', { class: 'cmd' }), el('span', { class: 'cursor' })),
        el('button', { class: 'btn primary needs-idle', text: 'Apply the QoL edits', disabled: !!state.running,
          onclick: runQol }))));
  tabBody('qol', head, card, state.qolResult ? qolResult(state.qolResult) : null, saveCodeCard());
  qolShell();
}

const SAVE_CODE_ON = false;

function saveCodeCard() {
  if (!SAVE_CODE_ON) return null;
  const d = state.saveCode;
  const nameField = el('input', { class: 'field', type: 'text', value: state.saveCodeName, style: 'width:220px',
    placeholder: 'Player name', 'aria-label': 'Player name',
    oninput: e => { state.saveCodeName = e.target.value; } });
  const head = [el('h2', { text: 'Save code' }),
    el('p', { class: 'lead', text: 'Reads a save code and makes one, with the map\'s own save and load. Only what ' +
      'the map\'s own system saves and accepts can be picked.' }),
    el('div', { class: 'row' }, el('label', { text: 'Player name' }), nameField,
      el('button', { class: 'btn needs-idle', text: d ? 'Read the save system again' : 'Read the save system',
        disabled: !!state.running, onclick: runSaveCode })),
    el('p', { class: 'faint', text: 'Some maps make the code for one player name: it loads only for that name.' })];
  if (!d) return el('div', { class: 'card', id: 'savecode' }, head);
  const parts = head.concat([linesView(d.lines || [])]);
  if (d.limit || !d.fields || !Object.keys(d.fields).length) return el('div', { class: 'card', id: 'savecode' }, parts);
  parts.push(saveCodeReader(d), saveCodeBuilder(d));
  return el('div', { class: 'card', id: 'savecode' }, parts);
}

async function runSaveCode() {
  if (state.running) return;
  try {
    const r = await run('savecode', { name: state.saveCodeName || null }, { label: 'Reading the save system...' });
    state.saveCode = r;
    state.saveCodeRead = null;
    state.saveCodeMade = null;
    state.saveCodeState = saveCodeStart(r);
    renderQol();
  } catch (e) {
    failed(e, 'Reading the save system');
    if (e && e.cancelled) return;
    state.saveCode = { lines: [['bad', 'The save system could not be read: ' + ((e && e.message) || String(e))]],
      limit: 'failed' };
    renderQol();
  }
}

function saveCodeStart(d) {
  const s = (d.sample || {}).state || {};
  const u = (s.units || [])[0] || {};
  return { gold: s.gold || 0, lumber: s.lumber || 0, values: {},
    unit: { slot: u.slot || null, type: u.type || ((d.heroes || [])[0] || {}).id || '', level: u.level || 1,
      xp: u.xp || 0, str: u.str || 0, agi: u.agi || 0, int: u.int || 0,
      items: [0, 1, 2, 3, 4, 5].map(k => ((u.items || []).find(x => x.slot === k) || {}).type || '') } };
}

function saveCodeReader(d) {
  const file = d.kind === 'file';
  const box = el('textarea', { class: 'field mono', rows: '3', spellcheck: 'false',
    placeholder: file ? 'Paste the save file\'s text' : 'Paste a code',
    oninput: e => { state.saveCodeText = e.target.value; } }, state.saveCodeText);
  const r = state.saveCodeRead;
  return el('div', { class: 'sub', id: 'savecode-read' },
    el('h3', { text: 'Read a code' }), box,
    el('div', { class: 'row' }, el('button', { class: 'btn needs-idle', text: 'Read the code',
      disabled: !!state.running, onclick: runSaveCodeRead }),
      r && r.took ? el('button', { class: 'btn ghost', text: 'Build from this code',
        onclick: () => { state.saveCodeState = saveCodeFromRead(r, d); renderQol(); } }) : null),
    r ? linesView(r.lines || []) : null,
    r && r.state && Object.keys(r.state.values || {}).length ? el('div', { class: 'faint mono', translate: 'no',
      text: Object.keys(r.state.values).sort().map(k => k + ' = ' + r.state.values[k]).join('  ') }) : null);
}

async function runSaveCodeRead() {
  if (state.running) return;
  const text = (state.saveCodeText || '').trim();
  if (!text) { toast('Paste a code first.'); return; }
  const file = (state.saveCode || {}).kind === 'file' && text.indexOf('Preload') >= 0;
  try {
    const r = await run('savecode_read', Object.assign({ name: state.saveCodeName || null },
      file ? { file_text: text } : { code: text }), { label: 'Reading the code...' });
    state.saveCodeRead = r;
    renderQol();
  } catch (e) {
    failed(e, 'Reading the code');
  }
}

function saveCodeFromRead(r, d) {
  const s = saveCodeStart(d);
  const u = (r.units || [])[0];
  s.gold = r.state.gold; s.lumber = r.state.lumber;
  s.values = Object.assign({}, r.state.values || {});
  if (u) {
    s.unit = { slot: u.slot || s.unit.slot, type: u.type, level: u.level, xp: u.xp, str: u.str, agi: u.agi, int: u.int,
      items: [0, 1, 2, 3, 4, 5].map(k => ((u.items || []).find(x => x.slot === k) || {}).type || '') };
  }
  return s;
}

function saveCodeBuilder(d) {
  const s = state.saveCodeState || (state.saveCodeState = saveCodeStart(d));
  const f = d.fields || {};
  const label = x => x.id + (x.name ? ' - ' + x.name : '');
  const pick = (list, value, onchange, empty) => {
    const sel = el('select', { class: 'field', style: 'width:auto', onchange });
    if (empty) sel.appendChild(el('option', { value: '', text: '(empty)' }));
    for (const x of list) sel.appendChild(el('option', { value: x.id, text: label(x), selected: x.id === value }));
    return sel;
  };
  const num = (key, title, obj) => el('div', {}, el('label', { text: title }),
    el('input', { class: 'field', type: 'number', min: '0', step: '1', value: String(obj[key] || 0),
      style: 'width:120px', 'aria-label': title, oninput: e => { obj[key] = parseInt(e.target.value, 10) || 0; } }));
  const rows = [el('div', {}, el('label', { text: 'Hero' }),
    pick(d.heroes || [], s.unit.type, e => { s.unit.type = e.target.value; }))];
  if (f.level) rows.push(num('level', 'Level', s.unit));
  if (f.xp) rows.push(num('xp', 'Experience', s.unit));
  if (f.str) rows.push(num('str', 'Strength', s.unit));
  if (f.agi) rows.push(num('agi', 'Agility', s.unit));
  if (f.int) rows.push(num('int', 'Intelligence', s.unit));
  if (f.gold) rows.push(num('gold', 'Gold', s));
  if (f.lumber) rows.push(num('lumber', 'Lumber', s));
  const items = f.items ? el('div', {}, el('label', { text: 'Items' }), el('div', { class: 'row', style: 'flex-wrap:wrap' },
    s.unit.items.map((v, k) => pick(d.items || [], v, e => { s.unit.items[k] = e.target.value; }, true)))) : null;
  const values = (d.values || []).length ? el('div', {}, el('label', { text: 'The map\'s own values' }),
    el('div', { class: 'row' }, d.values.map(k => el('span', {}, el('span', { class: 'mono', translate: 'no', text: k + ' ' }),
      el('input', { class: 'field', type: 'number', step: '1', style: 'width:90px', value: String(s.values[k] || 0),
        oninput: e => { s.values[k] = Number(e.target.value) || 0; } }))))) : null;
  const m = state.saveCodeMade;
  return el('div', { class: 'sub', id: 'savecode-make' },
    el('h3', { text: 'Make a code' }),
    el('div', { class: 'row', style: 'flex-wrap:wrap' }, rows), items, values,
    el('div', { class: 'row' }, el('button', { class: 'btn primary needs-idle', text: 'Make the code',
      disabled: !!state.running, onclick: runSaveCodeMake })),
    m ? saveCodeMadeView(m) : null);
}

function saveCodeStateOut() {
  const s = state.saveCodeState;
  const f = (state.saveCode || {}).fields || {};
  const u = { slot: s.unit.slot, type: s.unit.type,
    items: s.unit.items.map((t, k) => t ? { slot: k, type: t, charges: 0 } : null).filter(x => x) };
  for (const k of ['level', 'xp', 'str', 'agi', 'int']) if (f[k]) u[k] = s.unit[k];
  const out = { units: [u], values: Object.assign({}, s.values) };
  if (f.gold) out.gold = s.gold;
  if (f.lumber) out.lumber = s.lumber;
  return out;
}

async function runSaveCodeMake() {
  if (state.running) return;
  try {
    const r = await run('savecode_make', { state: saveCodeStateOut(), name: state.saveCodeName || null },
      { label: 'Making the code...' });
    state.saveCodeMade = r;
    renderQol();
  } catch (e) {
    failed(e, 'Making the code');
  }
}

function saveCodeMadeView(m) {
  const file = m.files && Object.keys(m.files).length ? Object.keys(m.files)[0] : null;
  const text = m.code || (file ? m.files[file] : '');
  return el('div', { class: 'card' + (m.took ? '' : ' bad'), id: 'savecode-result' },
    linesView(m.lines || []),
    text ? el('pre', { class: 'mono', translate: 'no', text }) : null,
    file ? el('p', { class: 'faint', text: 'The save file goes in Documents\\Warcraft III\\CustomMapData\\' + file }) :
      null,
    text ? el('button', { class: 'btn', text: 'Copy', onclick: async () => {
      await copyText(text); toast('The code is in the clipboard.'); } }) : null);
}

async function runQol() {
  if (state.running) return;
  const options = qolOptions();
  if (!Object.keys(options).length) { toast('Change at least one option first.'); return; }
  status('Applying the QoL edits...');
  try {
    const r = await run('qol_apply', { options, strip_indent: stripIndentOn() }, { label: 'Applying the QoL edits...' });
    state.qolResult = r;
    state.results.qol = r;
    renderQol();
    status(r.outcome === 'ok' ? 'QoL edits written.' : 'The QoL edits stopped.');
    if (r.outcome === 'failed') toast('The QoL edits were not written.', { bad: true });
  } catch (e) {
    failed(e, 'Applying the QoL edits');
    if (e && e.cancelled) { renderQol(); return; }
    const msg = (e && e.message) || String(e);
    const lines = [['bad', 'The QoL edits stopped: ' + msg]];
    if (e && e.trace) e.trace.split('\n').filter(l => l.trim()).forEach(l => lines.push(['info', '  ' + l]));
    state.qolResult = { outcome: 'failed', lines, file: null };
    renderQol();
  }
}

function qolResult(r) {
  const ok = r.outcome === 'ok';
  return el('div', { class: 'card' + (r.outcome === 'failed' ? ' bad' : ''), id: 'result-qol' },
    el('div', { class: 'row' }, el('h2', { class: 'grow', text: 'QoL edits: result' }),
      el('span', { class: 'badge ' + (ok ? 'good' : r.outcome === 'failed' ? 'bad' : 'warn'),
        text: ok ? 'Written' : r.outcome === 'failed' ? 'Stopped' : 'Nothing written' })),
    linesView(r.lines || []),
    el('div', { class: 'foot row', style: 'margin-top:14px' },
      r.file ? el('span', { class: 'faint mono grow', text: r.file }) : null,
      r.file ? folderButton(r.file) : null,
      r.outcome === 'failed' ? el('button', { class: 'btn ghost', text: 'Report a problem', onclick: reportProblem }) :
        null));
}

async function loadTriggers(gen) {
  try {
    const t = await run('triggers', {}, { quiet: true });
    if (gen !== state.gen) return;
    renderTriggers(t);
    setTabState('triggers', 'ready');
  } catch (e) { if (gen === state.gen) tabFailed('triggers', e); }
}

function renderTriggers(t) {
  const notes = (t.notes || []).map(n => el('p', { class: 'muted', text: n }));
  const cs = t.custom_script && t.custom_script.text ? t.custom_script : null;
  const csText = cs ? (cs.text.length > 3e6 ? cs.text.slice(0, 3e6) : cs.text) +
    (cs.truncated || cs.text.length > 3e6 ? '\n\n(cut short)' : '') : '';
  if (!t.categories || !t.categories.length) {
    tabBody('triggers', el('div', { class: 'card' },
      t.error ? el('div', { class: 'report' }, el('div', { class: 'l bad', text: t.error })) :
        el('p', { class: 'muted', text: t.reason || 'No triggers to show.' }),
      notes,
      cs ? el('div', {}, el('h3', { text: 'custom script' }), el('pre', { class: 'code', text: csText })) : null));
    return;
  }
  const view = el('div', { class: 'card', style: 'min-height:200px' }, el('span', { class: 'faint',
    text: 'Choose a trigger.' }));
  const root = cs ? el('div', { class: 'trig mono', translate: 'no', text: base(state.map), onclick: e => {
    $$('.trig.sel', tree).forEach(x => x.classList.remove('sel')); e.target.classList.add('sel');
    showTrigger({ name: base(state.map), kind: 'text', text: csText }, view);
  } }) : null;
  const tree = el('div', { class: 'tree scroll', style: 'padding:8px' }, root, t.categories.map(c => el('details',
    { open: t.categories.length < 6 }, el('summary', { text: c.name + ' (' + c.triggers.length + ')' }),
    c.triggers.map(g => el('div', { class: 'trig', text: g.name + (g.kind === 'text' ? '  (text)' : '') +
      (g.enabled === false ? '  (off)' : ''), onclick: e => {
      $$('.trig.sel', tree).forEach(x => x.classList.remove('sel')); e.target.classList.add('sel'); showTrigger(g, view);
    } })))));
  const src = t.source === 'map' ? 'the map\'s own trigger files' : 'restored from the script';
  tabBody('triggers', el('div', { class: 'split' }, el('div', {}, el('p', { class: 'muted', text: 'From ' + src + '.' }),
    notes, tree), view));
}

function showTrigger(g, view) {
  const block = (title, cls, lines) => lines && lines.length ? el('div', {}, el('h3', { text: title }),
    lines.map(l => el('div', { class: 'gui-line ' + cls, text: '    '.repeat(l.depth || 0) +
      (typeof l === 'string' ? l : l.text) }))) : null;
  view.replaceChildren(el('h2', { text: g.name }), g.kind === 'text' ? el('pre', { class: 'code', text: g.text || '' }) :
    el('div', {}, block('Events', 'e', g.events), block('Conditions', 'c', g.conditions), block('Actions', 'a',
      g.actions)));
}

function optionItem(o) {
  const id = 'opt' + (++optionSeq);
  const box = el('input', { type: 'checkbox', checked: !!o.checked, disabled: !!o.disabled, onchange: o.onchange,
    'aria-labelledby': id });
  return el('li', { class: 'step' + (o.disabled ? ' na' : ''), onclick: e => tickFrom(e, box) },
    box,
    el('div', { class: 'grow' }, el('div', { class: 't', id }, o.title, o.tag ? el('span', { class: 'tag', text: o.tag, translate: o.tagIsName ? 'no' : null }) :
      null), o.detail ? el('div', { class: 'd', text: o.detail }) : null),
    o.count !== undefined ? el('span', { class: 'count', text: String(o.count) }) : null);
}

async function loadTranslationGroups(gen) {
  try {
    const r = await run('translation_groups', {}, { quiet: true });
    if (gen !== state.gen) return;
    state.trGroups = r;
  } catch (e) {
    if (gen !== state.gen) return;
    state.trGroups = { state: 'failed', error: (e && e.message) || String(e) };
  }
  renderTranslation();
}

function pickedGroups() {
  const g = state.trGroups;
  if (!g || !g.groups) return null;
  const keys = g.groups.map(x => x.key).filter(k => !state.trSkip.has(k));
  return keys.length === g.groups.length ? null : keys;
}

function translationGroupsBox() {
  const g = state.trGroups;
  if (!g) return el('p', { class: 'faint', text: 'Listing the texts of the map...' });
  if (g.state === 'failed') return el('div', { class: 'report' }, el('div', { class: 'l bad', text: g.error }));
  const note = g.script_note ? el('div', { class: 'report', style: 'margin:4px 0 8px' },
    el('div', { class: 'l warn', text: g.script_note })) : null;
  const info = (g.script_info || []).length ? el('div', { class: 'report', style: 'margin:4px 0 8px' },
    g.script_info.map(t => el('div', { class: 'l info', text: t }))) : null;
  if (!(g.groups || []).length) return el('div', {}, note, info,
    el('p', { class: 'muted', text: 'The map has no text to export.' }));
  const all = g.groups.every(x => !state.trSkip.has(x.key));
  const set = on => { state.trSkip = on ? new Set() : new Set(g.groups.map(x => x.key)); renderTranslation(); };
  const total = g.groups.filter(x => !state.trSkip.has(x.key)).reduce((n, x) => n + x.count, 0);
  return el('div', {}, note, info,
    el('div', { class: 'row', style: 'margin:4px 0 6px' }, el('h3', { class: 'grow', style: 'margin:0',
      text: 'What to export' }), el('span', { class: 'faint', text: total + ' texts' }),
    el('button', { class: 'btn small ghost', text: all ? 'None' : 'All', onclick: () => set(!all) })),
    el('ul', { class: 'steps' }, g.groups.map(x => optionItem({ checked: !state.trSkip.has(x.key), title: x.label,
      tag: x.key, tagIsName: true, count: x.count, onchange: e => {
        if (e.target.checked) state.trSkip.delete(x.key); else state.trSkip.add(x.key);
        renderTranslation(); } }))));
}

function renderTranslation() {
  const tr = state.extras.translation;
  const none = !state.trGroups ||
    (state.trGroups.groups && pickedGroups() !== null && !pickedGroups().length);
  tabBody('translation', el('div', { class: 'card' }, el('h2', { text: 'Export' }),
    el('p', { class: 'lead', text: 'Choose the texts, export them, translate the file, then load it back below.' }),
    translationGroupsBox(),
    imagesOption(),
    el('div', { class: 'row', style: 'margin-top:12px' },
      el('button', { class: 'btn needs-idle', text: 'Export as JSON...', disabled: !!state.running || none,
        onclick: () => exportTexts('json') }),
      el('button', { class: 'btn needs-idle', text: 'Export for Google Translate / DeepL...',
        disabled: !!state.running || none, onclick: () => exportTexts('html') }))),
  machineCard(none),
  el('div', { class: 'card' }, el('h2', { text: 'Import' }),
    el('p', { class: 'lead', text: 'Load the translated file. It is checked first; then tick "Apply the translation" ' +
      'in Fix or Editor.' }),
    el('button', { class: 'btn needs-idle', text: 'Load a translation...', disabled: !!state.running,
      onclick: async () => {
        if (state.running) return;
        const p = await api().pick_file('translation');
        if (!p) return;
        try {
          const r = await run('translation_check', { file: p }, { label: 'Checking the translation...' });
          state.extras.translation = { file: p, check: r };
          renderTranslation(); renderActions();
        } catch (e) { failed(e, 'Checking the translation'); }
      } }),
    tr && tr.check.error ? el('div', { style: 'margin-top:14px' }, el('div', { class: 'report' },
      el('div', { class: 'l bad', text: base(tr.file) + ': ' + tr.check.error })),
    el('button', { class: 'btn small', style: 'margin-top:10px', text: 'Forget this translation', onclick: () => {
      state.extras.translation = null; renderTranslation(); renderActions(); } })) :
    tr ? el('div', { style: 'margin-top:14px' }, el('div', { class: 'notice info', text: base(tr.file) + ': ' +
      (tr.check.ok || 0) + ' texts pass the checks' + (tr.check.rejected && tr.check.rejected.length ? ', ' +
      tr.check.rejected.length + ' left out' : '') + '.' }),
    tr.check.keepable ? el('label', { style: 'display:flex;gap:8px;align-items:flex-start;margin-top:10px;cursor:pointer' },
      el('input', { type: 'checkbox', checked: !!tr.keep, onchange: e => { tr.keep = e.target.checked; } }),
      el('div', {}, el('div', { text: 'Keep the texts left out only by their wording (' + tr.check.keepable + ')' }),
        el('div', { class: 'faint', text: 'Numbers that changed, a text much longer than the original, or Chinese, ' +
          'Japanese or Korean left in it: they go in as written. The other texts left out would break the map.' }))) : null,
    el('label', { style: 'display:flex;gap:8px;align-items:flex-start;margin-top:10px;cursor:pointer' },
      el('input', { type: 'checkbox', checked: !!tr.layers, onchange: e => { tr.layers = e.target.checked; renderActions(); } }),
      el('div', {}, el('div', { text: 'Keep the original language too (one map, the game picks by its language)' }),
        el('div', { class: 'faint', text: 'The translation becomes the default text, and players whose game is in ' +
          'the map\'s own language still see the original. Not tested in the game yet.' }))),
    tr.check.images && !web() ? el('button', { class: 'btn needs-idle', style: 'margin-top:10px',
      text: 'Review the images (' + tr.check.images + ')...', disabled: !!state.running, onclick: () => loadReview() }) :
      null,
    tr.check.rejected && tr.check.rejected.length ? el('div', { class: 'scroll', style: 'margin-top:10px;max-height:300px' },
      el('table', { class: 'grid' }, el('thead', {}, el('tr', {}, el('th', { text: 'Text' }), el('th', { text: 'Why' }))),
        el('tbody', {}, tr.check.rejected.slice(0, 500).map(x => el('tr', {}, el('td', { class: 'mono',
          text: x.id || x.text }), el('td', { class: 'muted', text: x.reason || x.why || '' })))))) : null,
    el('button', { class: 'btn small', style: 'margin-top:10px', text: 'Forget this translation', onclick: () => {
      state.extras.translation = null; state.trReview = null; renderTranslation(); renderActions(); } })) : null),
  reviewCard(),
  overrideCard());
}

function overrideCard() {
  const tr = state.extras.translation;
  if (!tr || tr.check.error) return null;
  const o = state.trOverride && state.trOverride.file === tr.file ? state.trOverride.result : null;
  return el('div', { class: 'card' }, el('h2', { text: 'Translation archive for M16' }),
    el('p', { class: 'lead', text: 'For a map that must stay the original, as in M16 rooms: the translation goes into ' +
      'an archive of its own, and the map is not touched.' }),
    el('p', { class: 'faint', text: 'Only the files outside the map checksum go in: the strings, the item and ability ' +
      'texts, the map info. The script\'s texts, the object data the checksum covers and the texts the script ' +
      'compares stay in the original.' }),
    el('div', { class: 'notice', style: 'margin-top:10px', text: 'The Doctor does not make the loader: the archive ' +
      'needs a .mix that opens it above the map (priority 17 or more; the game opens the map at 16). While it is ' +
      'loaded it replaces the same files of every map, so keep it only while you play this one.' }),
    el('button', { class: 'btn needs-idle', style: 'margin-top:10px', text: 'Make the archive...',
      disabled: !!state.running || !tr.check.ok, onclick: () => makeOverride() }),
    o ? overrideResult(o) : null);
}

async function makeOverride() {
  const tr = state.extras.translation;
  if (state.running || !tr) return;
  try {
    const r = await run('translation_override', { file: tr.file }, { label: 'Writing the translation archive...' });
    state.trOverride = { file: tr.file, result: r };
    renderTranslation();
    if (r.state === 'done') toast('Wrote ' + base(r.output) + ' with ' + r.applied + ' texts.',
      { actions: [[showLabel('Show'), () => showFile(r.output)]] });
    else if (r.state === 'failed') failed({ message: r.error }, 'Writing the translation archive');
  } catch (e) { failed(e, 'Writing the translation archive'); }
}

function overrideResult(r) {
  const lines = [];
  if (r.state === 'done') lines.push(['good', r.applied + ' texts in ' + base(r.output) + ', ' + r.files.length +
    ' files.']);
  else if (r.state === 'nothing_to_apply') lines.push(['warn', 'No translation can go in the archive.']);
  else lines.push(['bad', r.error || 'The archive was not written.']);
  const held = r.held || {};
  if (held.script) lines.push(['warn', held.script + ' translated texts stay in the original: they are in the ' +
    'script, which the map checksum covers.']);
  if (held.checksum) lines.push(['warn', held.checksum + ' translated texts stay in the original: they are in ' +
    'object data the map checksum covers.']);
  if (held.compared) lines.push(['warn', held.compared + ' translated texts stay in the original: the script ' +
    'compares them.']);
  if (r.map_texts) lines.push(['info', 'An archive can carry ' + r.map_texts.reachable + ' of the ' +
    r.map_texts.total + ' texts of this map.']);
  return el('div', { style: 'margin-top:12px' }, reportLines(lines),
    r.state === 'done' ? el('div', { class: 'row', style: 'margin-top:10px' }, folderButton(r.output, 'Show')) : null);
}

function imagesOption() {
  if (web()) return null;
  const m = state.trGroups && state.trGroups.machine;
  const ocr = m && m.ocr;
  if (!ocr) return null;
  return el('label', { style: 'display:flex;gap:8px;align-items:center;margin-top:10px;cursor:pointer' },
    el('input', { type: 'checkbox', checked: state.trImages, onchange: e => { state.trImages = e.target.checked; } }),
    el('span', { text: 'Also read the text in the images (OCR, slower)' }),
    ocr.installed ? null : el('span', { class: 'faint', text: Math.max(1, Math.round(ocr.size / 1048576)) +
      ' MB to download' }));
}

async function loadReview() {
  const tr = state.extras.translation;
  if (!tr || state.running) return;
  try {
    const r = await run('translation_images', { file: tr.file }, { label: 'Drawing the images...' });
    if (r.error) { failed({ message: r.error }, 'Drawing the images'); return; }
    state.trReview = { file: tr.file, images: (r.images || []).map(x => Object.assign(x, {
      entries: x.entries.map(e => Object.assign(e, { apply: !!e.translation, edit: e.translation })) })) };
    renderTranslation();
  } catch (e) { failed(e, 'Drawing the images'); }
}

function reviewCard() {
  const rv = state.trReview;
  if (!rv || !state.extras.translation || state.extras.translation.file !== rv.file) return null;
  const save = async () => {
    if (state.running) return;
    const changes = {};
    rv.images.forEach(x => x.entries.forEach(e => { changes[e.id] = e.apply ? e.edit : ''; }));
    try {
      const r = await run('translation_update', { file: rv.file, changes }, { label: 'Saving the changes...' });
      if (r.error) { failed({ message: r.error }, 'Saving the changes'); return; }
      state.extras.translation.check = r.check;
      rv.images.forEach(x => x.entries.forEach(e => { e.translation = e.apply ? e.edit : ''; }));
      renderTranslation(); renderActions();
      toast('Saved ' + (r.changed || 0) + ' changes to ' + base(rv.file) + '.');
    } catch (e) { failed(e, 'Saving the changes'); }
  };
  return el('div', { class: 'card' }, el('div', { class: 'row' }, el('h2', { class: 'grow', text: 'The images' }),
    el('button', { class: 'btn needs-idle', text: 'Save the changes', disabled: !!state.running, onclick: save })),
    el('p', { class: 'lead', text: 'Each image as it is and as it will be. Fix the English of a line, or untick it to ' +
      'keep the original; "Update preview" redraws the image, "Save the changes" writes them to the translation file.' }),
    rv.images.map(x => reviewImage(x)));
}

function reviewImage(x) {
  const pic = (b64, label) => el('figure', { style: 'margin:0;text-align:center' },
    el('img', { src: 'data:image/png;base64,' + b64, style: 'max-width:100%;image-rendering:pixelated;' +
      'border:1px solid var(--line, #333)' }), el('figcaption', { class: 'faint', text: label }));
  const imgs = x.error ? el('div', { class: 'notice', text: x.error }) :
    el('div', { style: 'display:grid;grid-template-columns:1fr 1fr;gap:10px;margin:8px 0' },
      pic(x.original, 'Now'), el('div', { class: 'prev' }, pic(x.preview, 'Translated')));
  const holder = el('div', {}, imgs);
  const refresh = async () => {
    if (state.running) return;
    try {
      const r = await run('translation_image_preview', { entries: x.entries.map(e => ({ id: e.id,
        translation: e.apply ? e.edit : '' })) }, { label: 'Drawing the image...' });
      if (r.error) { failed({ message: r.error }, 'Drawing the image'); return; }
      x.preview = r.preview;
      const prev = holder.querySelector('.prev img');
      if (prev) prev.src = 'data:image/png;base64,' + r.preview;
    } catch (e) { failed(e, 'Drawing the image'); }
  };
  return el('div', { style: 'border-top:1px solid var(--line, #333);padding-top:12px;margin-top:12px' },
    el('div', { class: 'mono faint', translate: 'no', text: x.members.join('  ') }),
    holder,
    x.entries.map(e => el('div', { class: 'row', style: 'margin:6px 0;gap:8px;align-items:center' },
      el('input', { type: 'checkbox', checked: e.apply, title: 'Apply this line',
        onchange: ev => { e.apply = ev.target.checked; } }),
      el('span', { class: 'muted', translate: 'no', style: 'min-width:120px', text: e.text }),
      el('input', { type: 'text', value: e.edit, class: 'grow', style: 'min-width:0',
        oninput: ev => { e.edit = ev.target.value; if (e.edit) e.apply = true; } }))),
    x.error ? null : el('button', { class: 'btn small needs-idle', text: 'Update preview', onclick: refresh }));
}

const MT_LANGUAGES = { zh: 'Chinese', ko: 'Korean', ja: 'Japanese', ru: 'Russian', vi: 'Vietnamese', th: 'Thai' };
const MT_QUALITY = { best: 'Best', fast: 'Fast', large: 'Large' };

function machineCard(none) {
  const head = [el('h2', { text: 'Local machine translation' }),
    el('p', { class: 'lead', text: 'Translates the picked texts into English on this computer, with an open ' +
      'translation model. Nothing is sent anywhere: the model is downloaded once, from the program\'s GitHub page.' })];
  if (web()) return el('div', { class: 'card' }, ...head,
    el('p', { class: 'muted', text: 'Only in the program for Windows and Linux.' }));
  const g = state.trGroups;
  if (!g || g.state === 'failed' || !(g.groups || []).length) return el('div', { class: 'card' }, ...head);
  const m = g.machine;
  if (!m || !(m.models || []).length) return el('div', { class: 'card' }, ...head,
    el('p', { class: 'muted', text: 'The texts of this map are not in a language it knows. It translates Chinese, ' +
      'Korean, Japanese, Russian, Vietnamese and Thai into English.' }));
  const models = m.models.concat(m.large ? [m.large] : []);
  if (!models.some(x => x.quality === state.mtQuality)) state.mtQuality = m.models[0].quality;
  const mb = n => Math.max(1, Math.round(n / 1048576)) + ' MB';
  const size = x => x.installed ? 'already downloaded' : mb(x.size) + ' to download';
  const choice = models.length > 1 ? el('div', { class: 'row', style: 'margin:8px 0' },
    models.map(x => el('label', { style: 'display:inline-flex;gap:6px;align-items:center;margin-right:18px;' +
      'cursor:pointer' }, el('input', { type: 'radio', name: 'mtq', checked: x.quality === state.mtQuality,
      onchange: () => { state.mtQuality = x.quality; renderTranslation(); } }),
    el('span', { text: MT_QUALITY[x.quality] }), el('span', { class: 'faint', text: size(x) })))) : null;
  const picked = models.find(x => x.quality === state.mtQuality);
  return el('div', { class: 'card' }, ...head,
    el('p', {}, el('span', { text: 'From ' + (MT_LANGUAGES[m.language] || m.language) + ' to English.' }),
      models.length === 1 ? ' ' : null, models.length === 1 ? el('span', { class: 'faint', text: size(picked) }) :
        null),
    choice,
    m.models.length > 1 ? el('p', { class: 'faint', text: 'Best reads game text more accurately; Fast is a smaller download ' +
      'and takes about half the time.' }) : null,
    m.large ? el('p', { class: 'faint', text: 'Large is an AI translator with the best quality: a big download (from ' +
      'Hugging Face and the llama.cpp GitHub page) and much slower; it uses the graphics card when there is one.' }) :
      null,
    el('button', { class: 'btn needs-idle', text: 'Translate on this computer...', disabled: !!state.running || none,
      onclick: () => machineTranslate(picked) }),
    mtLogView('mtLog'),
    el('p', { class: 'faint', style: 'margin-top:10px' }, el('button', { class: 'btn small', text: 'Show the log',
      onclick: showSessionLog }), ' ', el('span', { text: 'Ctrl+L, anywhere in the window: how long each job of ' +
      'this session took.' })),
    el('p', { class: 'faint', style: 'margin-top:10px', text: 'A machine translation is a first pass: names and ' +
      'some game words come out literal. The file can be reviewed and loaded again before you share the map.' }));
}

async function machineTranslate(model) {
  if (state.running) return;
  const p = await api().pick_save(base(state.map).replace(/\.\w+$/, '') + '.en.translation.json', 'translation');
  if (!p) return;
  try {
    const r = await run('translation_machine', { file: p, only: pickedGroups(), quality: model.quality,
      images: state.trImages },
      { label: 'Translating on this computer...' });
    if (r.state !== 'done') {
      failed({ message: r.error || (r.state === 'no_text' ? 'The map has no text to export.' :
        'The translation did not finish.') }, 'Translating on this computer');
      return;
    }
    model.installed = true;
    state.extras.translation = { file: p, check: r.check };
    renderTranslation(); renderActions();
    if (r.official) toast(r.official + " of the texts are the game's own: they took Blizzard's official English.");
    toast('Translated ' + (r.translated || 0) + ' of ' + (r.entries || 0) + ' texts into English. Tick "Apply the ' +
      'translation" in Fix or Editor to write them into a copy of the map.',
      { actions: [[showLabel('Show'), () => showFile(p)]] });
  } catch (e) { failed(e, 'Translating on this computer'); }
}

const JOB_LOG_MAX = 300;

function logDuration(s) {
  s = Math.max(0, Number(s) || 0);
  if (s < 60) return s.toFixed(1) + ' s';
  s = Math.round(s);
  if (s < 3600) return Math.floor(s / 60) + ' min ' + String(s % 60).padStart(2, '0') + ' s';
  return Math.floor(s / 3600) + ' h ' + String(Math.floor(s % 3600 / 60)).padStart(2, '0') + ' min';
}

function isLogKey(e) {
  return !!(e && (e.ctrlKey || e.metaKey) && !e.altKey && !e.shiftKey && String(e.key || '').toLowerCase() === 'l');
}

function mtLogRows(m) {
  if (!m || !(m.summary || m.live)) return [];
  const x = m.summary || m.live;
  const rows = [['Engine', x.engine + ' (' + (MT_QUALITY[x.tier] || x.tier) + ')', true]];
  if (x.backend) rows.push(['Backend', x.backend, true]);
  rows.push(['Runs on', (x.device || '?') + (x.threads ? ', ' + x.threads + ' threads' : ''), true]);
  for (const why of x.why_cpu || []) rows.push(['Not on the graphics card', why, true]);
  for (const n of x.npu || []) rows.push(['NPU', n + ' (not used: neither translation engine runs on an NPU)']);
  if (!m.summary) {
    rows.push(['Pieces', x.done + ' of ' + x.total]);
    rows.push(['Speed', (Number(x.rate) || 0).toFixed(1) + ' per second now, ' + (Number(x.avg) || 0).toFixed(1) +
      ' on average']);
    rows.push(['Time', logDuration(x.elapsed) + ' gone' + (x.eta === null || x.eta === undefined ? '' :
      ', about ' + logDuration(x.eta) + ' left')]);
    if (x.done >= x.total && m.outcome === undefined) rows.push(['Now', 'Checking the pieces and trying again the ' +
      'ones that lost a number']);
    else if (x.text) rows.push(['Now translating', x.text, true]);
    if (m.outcome && m.outcome !== 'done') rows.push(['Result', m.outcome === 'cancelled' ? 'Cancelled.' :
      'The translation did not finish.']);
    return rows;
  }
  rows.push(['Pieces', x.done + ' of ' + x.pieces + ' sent to the model']);
  rows.push(['Loading the model', logDuration(x.load_seconds)]);
  rows.push(['Model pass', logDuration(x.model_seconds) + ', ' + (Number(x.avg) || 0).toFixed(1) +
    ' pieces per second on average']);
  if (x.retry_seconds) rows.push(['Second tries', logDuration(x.retry_seconds)]);
  rows.push(['Total', logDuration(x.total_seconds)]);
  rows.push(['Result', x.state === 'done' ? 'Translated ' + (x.translated || 0) + ' of ' + (x.entries || 0) +
    ' texts.' : 'The translation did not finish.']);
  if (m.logFile) rows.push(['Log file', m.logFile, true]);
  return rows;
}

function sessionLogText(jobs, m) {
  const out = [];
  const rows = mtLogRows(m);
  if (rows.length) out.push('Machine translation', ...rows.map(r => '  ' + r[0] + ': ' + r[1]), '');
  out.push('Jobs of this session');
  if (!jobs.length) out.push('  (none has ended yet)');
  for (const j of jobs) out.push('  ' + new Date(j.at).toTimeString().slice(0, 8) + '  ' + logDuration(j.seconds)
    .padStart(14) + '  ' + j.outcome.padEnd(9) + '  ' + j.label + (j.quiet ? ' (background)' : '') +
    (j.map ? '  [' + j.map + ']' : ''));
  return out.join('\n');
}

function noteMtLog(id, job, ev) {
  if (job.quiet) return;
  if (!state.mtLog || state.mtLog.job !== id) state.mtLog = { job: id, map: state.map, live: null, summary: null };
  state.mtLog.live = ev;
  drawMtLog();
}

function noteJobEnd(id, job, ev) {
  const outcome = ev.type === 'result' ? 'done' : ev.type === 'cancelled' ? 'cancelled' : 'failed';
  const seconds = ev.type === 'result' && typeof ev.seconds === 'number' ? ev.seconds :
    (Date.now() - job.started) / 1000;
  const data = ev.type === 'result' && ev.data && typeof ev.data === 'object' ? ev.data : {};
  state.jobLog.push({ task: job.task, label: job.label || job.task, quiet: !!job.quiet, seconds,
    outcome: outcome === 'done' && data.state === 'failed' ? 'failed' : outcome, at: job.started,
    map: job.gen === state.gen ? base(state.map) : '' });
  if (state.jobLog.length > JOB_LOG_MAX) state.jobLog.splice(0, state.jobLog.length - JOB_LOG_MAX);
  if (job.task !== 'translation_machine' || job.quiet) return;
  if (!state.mtLog || state.mtLog.job !== id) state.mtLog = { job: id, map: state.map, live: null, summary: null };
  state.mtLog.outcome = state.jobLog[state.jobLog.length - 1].outcome;
  if (data.log) { state.mtLog.summary = data.log; state.mtLog.logFile = data.log_file || null; }
  drawMtLog();
}

function mtLogBody(m) {
  const rows = mtLogRows(m);
  if (!rows.length) return [];
  return [el('h3', { text: m.summary ? 'The last translation' : 'Translating now' }),
    el('div', { class: 'form' }, rows.map(([k, v, raw]) => [el('span', { class: 'muted', text: k }),
      el('span', raw ? { translate: 'no', text: v } : { text: v })]).flat())];
}
function mtLogView(id) {
  const m = state.mtLog;
  const show = m && (id !== 'mtLog' || m.map === state.map);
  return el('div', { id, style: 'margin-top:12px' }, show ? mtLogBody(m) : []);
}
function drawMtLog() {
  const m = state.mtLog;
  for (const id of ['mtLog', 'mtLogPanel']) {
    const box = $('#' + id);
    if (box && box.replaceChildren) box.replaceChildren(...(m && (id !== 'mtLog' || m.map === state.map) ?
      mtLogBody(m) : []));
  }
}

function showSessionLog() {
  if ($('#sessionLog')) return;
  const jobs = state.jobLog.slice().reverse();
  const body = el('div', { id: 'sessionLog', style: 'max-height:65vh;overflow:auto;min-width:min(720px,80vw)' },
    mtLogView('mtLogPanel'),
    el('h3', { text: 'Jobs of this session' }),
    jobs.length ? el('div', { class: 'form' }, jobs.map(j => [
      el('span', { class: 'muted', translate: 'no', text: new Date(j.at).toTimeString().slice(0, 8) + '  ' +
        logDuration(j.seconds) }),
      el('span', {}, el('span', j.quiet ? { translate: 'no', text: j.label } : { text: j.label }),
        j.quiet ? el('span', { class: 'faint', text: ' (background)' }) :
        null, j.outcome !== 'done' ? el('span', { class: 'faint', text: ' (' + j.outcome + ')' }) : null,
      j.map ? el('span', { class: 'faint', translate: 'no', text: '  ' + j.map }) : null)]).flat()) :
      el('p', { class: 'muted', text: 'No job has ended yet.' }),
    el('p', { class: 'faint', style: 'margin-top:10px', text: 'Ctrl+L opens this log anywhere in the window. The ' +
      'last translation is also written next to the map, in <map>_translation_log.txt.' }));
  dialog('Session log', body, [['Copy', 'copy'], ['Close', null, true]]).then(async v => {
    if (v === 'copy') {
      await copyText(sessionLogText(state.jobLog, state.mtLog));
      toast('The log is in the clipboard.');
    }
  });
}

document.addEventListener('keydown', e => {
  if (isLogKey(e)) { e.preventDefault(); showSessionLog(); }
});

async function exportTexts(kind) {
  if (state.running) return;
  const ext = kind === 'html' ? '.translation.html' : '.translation.json';
  const p = await api().pick_save(base(state.map).replace(/\.\w+$/, '') + ext,
    kind === 'html' ? 'translation_html' : 'translation');
  if (!p) return;
  try {
    const r = await run('translation_export', { file: p, only: pickedGroups(), images: kind === 'json' &&
      state.trImages }, { label: 'Exporting the texts...' });
    if (r.state !== 'done') {
      failed({ message: r.error || (r.state === 'no_text' ? 'The map has no text to export.' :
        'The export did not finish.') }, 'Exporting the texts');
      return;
    }
    toast('Exported ' + (r.entries || 0) + ' texts to ' + base(p) + '.' + (r.linked_added ? ' ' + r.linked_added +
      ' of them are from files left out: the script compares the same text, so they must be translated together.' :
      ''), { actions: [[showLabel('Show'), () => showFile(p)]] });
  } catch (e) { failed(e, 'Exporting the texts'); }
}

function renderCompare(result) {
  const pick = el('button', { class: 'btn needs-idle', text: 'Choose the other version...', disabled: !!state.running,
    onclick: async () => {
      if (state.running) return;
      const p = await api().pick_file('map');
      if (!p) return;
      try {
        const r = await run('compare', { other: p }, { label: 'Comparing the two maps...' });
        renderCompare(Object.assign(r, { other: p }));
      } catch (e) { failed(e, 'Comparing'); }
    } });
  const parts = [];
  if (result) {
    const f = result.files || {};
    if (result.error) parts.push(el('div', { class: 'report' }, el('div', { class: 'l bad', text: result.error })));
    const notes = [];
    if (f.unreadable && f.unreadable.length) notes.push(f.unreadable.length + ' file(s) could not be read in one of the ' +
      'maps: ' + f.unreadable.slice(0, 6).join(', '));
    if (result.info && result.info.error) notes.push('Map info: ' + result.info.error);
    for (const [file, d] of Object.entries(result.objects || {})) if (d && d.error) notes.push(file + ': ' + d.error);
    if (result.script && result.script.error) notes.push('Script: ' + result.script.error);
    if (notes.length) parts.push(reportLines(notes.map(t => ['warn', t])));
    const list = (title, items, fmt) => items && items.length ? el('div', {}, el('h3', { text: title + ' (' +
      items.length + ')' }), el('div', { class: 'scroll', style: 'max-height:220px;padding:6px 10px' },
      items.slice(0, 2000).map(x => el('div', { class: 'mono', text: fmt ? fmt(x) : (typeof x === 'string' ? x :
        x.name || JSON.stringify(x)) })))) : null;
    parts.push(el('p', { class: 'muted', text: 'This map against ' + base(result.other) + '.' }),
      list('Files only in the other map', f.added), list('Files only in this one', f.removed), list('Files changed',
        f.changed), list('Map info', result.info && result.info.changed, x => x.field + ': ' + JSON.stringify(x.a) +
        '  ->  ' + JSON.stringify(x.b)),
      list('Objects', result.objects && [].concat(...Object.entries(result.objects).map(([file, d]) =>
        ['added', 'removed', 'changed'].map(k => (d[k] || []).map(o => file + '  ' + k + '  ' +
          (typeof o === 'string' ? o : (o.id || '') + (o.name ? ' (' + o.name + ')' : '')) +
          (o.fields ? ': ' + o.fields.map(x => x.field + (x.level ? '[' + x.level + ']' : '')).join(', ') : '')))
          .flat()))),
      list('Script functions', result.script && [].concat(...['added', 'removed', 'changed'].map(k =>
        (result.script[k] || []).map(x => k + '  ' + (x.name || x))))),
      list('Strings', result.strings && [].concat(...['added', 'removed', 'changed'].map(k =>
        (result.strings[k] || []).map(x => k + '  ' + (x.id || x))))));
  }
  tabBody('compare', el('div', { class: 'card' }, el('h2', { text: 'Compare two versions' }),
    el('p', { class: 'lead', text: 'What changed against another version of this map.' }), pick, ...parts));
}

async function loadPortTargets(gen) {
  try {
    const r = await run('port_targets', {}, { quiet: true });
    if (gen !== state.gen) return;
    state.portTargets = r;
  } catch (e) {
    if (gen !== state.gen) return;
    state.portTargets = { targets: [{ value: '', label: 'Reforged (3.0)', reason: null }] };
  }
  renderPort();
}

function portTargetPicker() {
  const t = state.portTargets;
  if (!t || !t.targets || t.targets.length < 2) return null;
  const cur = state.portTarget || '';
  return el('div', {},
    el('div', { class: 'row' }, el('span', { class: 'muted', text: 'Port to:' }),
      el('select', { class: 'field', style: 'width:auto', title: 'The game the ported map is for',
        onchange: e => { state.portTarget = e.target.value; renderPort(); } },
      ...t.targets.map(x => el('option', { value: x.value, text: x.reason ? x.label + ' (not for this map)' : x.label,
        title: x.reason || '', disabled: !!x.reason, selected: (x.value || '') === cur })))),
    t.made_for ? el('p', { class: 'faint', text: 'Made for: ' + t.made_for + '.' }) : null);
}

function renderPort() {
  const s = state.open ? state.open.summary : null;
  const platform = s && /kk|j2b/.test(s.script || '') ? 'The KK script is turned back into JASS first.' : '';
  const r = state.portResult;
  if (state.open && !state.portTargets) {
    state.portTargets = { targets: [{ value: '', label: 'Reforged (3.0)', reason: null }], loading: true };
    loadPortTargets(state.gen);
  }
  const target = state.portTarget || '';
  if (target) {
    const vals = (state.portTargets.targets || []).map(x => x.value);
    const floor = state.portTargets.floor;
    const older = floor === '3.0' || (vals.indexOf(floor) > 0 && vals.indexOf(target) > vals.indexOf(floor));
    tabBody('port',
      el('div', { class: 'card' },
        el('h2', { text: 'Port' }),
        portTargetPicker(),
        older ? el('p', { class: 'lead', text: 'Takes the map back to ' + target + ': what this older game does not ' +
          'have (natives, types, constants and functions of the newer game) is written into the script, with its ' +
          'equivalent where there is one and neutral where there is not; the map info, the object data, the terrain ' +
          'and the doodads are written in its formats, and the script is checked with the scripts of ' + target +
          '. The report lists everything made neutral. Saves the map and a report next to it.' }) :
        el('p', { class: 'lead', text: 'Takes the map to ' + target + ': the return bug gets its equivalent, the ' +
          'names the newer game also has are renamed and the script is checked with the scripts of ' + target +
          '. The rest of the map stays. Saves the map and a report next to it.' }),
        el('div', { class: 'foot' }, el('button', { class: 'btn primary needs-idle', text: 'Port to ' + target,
          disabled: !!state.running, onclick: runPort }))),
      r ? portResult(r) : null);
    return;
  }
  tabBody('port',
    el('div', { class: 'card' },
      el('h2', { text: 'Port' }),
      portTargetPicker(),
      el('p', { class: 'lead', text: 'To Reforged. For KK or M16 maps (DzAPI, japi, JN): fills in the platform ' +
        'natives, makes the save local and ports the menus. Saves the map and a report next to it.' }),
      platform ? el('p', { class: 'muted', text: platform }) : null,
      tmoAloneNote(),
      el('p', { class: 'muted', text: 'Big maps take minutes.' }),
      packagesBox(),
      el('ul', { class: 'steps', style: 'margin:6px 0 4px' },
        el('li', { class: 'grouptitle', text: 'Recommended' }),
        optionItem({ checked: state.portMemory !== false, title: 'Neutralize memory hacks',
          detail: 'What read the old game\'s memory (smart cast, control groups, exit hooks) breaks.',
          onchange: e => { state.portMemory = e.target.checked; } }),
        optionItem({ checked: state.portTextures !== false, title: 'Decrypt the KK textures',
          detail: 'The ones the platform keeps encrypted (BLX1), which the game cannot read.',
          onchange: e => { state.portTextures = e.target.checked; } }),
        optionItem({ checked: state.portIcons !== false, title: 'Fix the green icons',
          detail: 'Makes the disabled art of the imported icons (a dead hero, another unit\'s items).',
          onchange: e => { state.portIcons = e.target.checked; } }),
        b0Item(),
        tmoItem(),
        optionItem({ checked: state.portEditorCopy === true, title: 'Also save a copy for the World Editor',
          detail: 'Runs Open in World Editor on the ported map in the same job: the _editor copy is the one to edit, ' +
            'the ported map the one to play.',
          onchange: e => { state.portEditorCopy = e.target.checked; } })),
      foldedGroup('port', 'more', 'More options', [
        optionItem({ checked: state.portClassic === true, title: 'Classic look of the game effects',
          detail: 'The game\'s own effect models the map uses keep their classic (SD) look: copied into the map under ' +
            'new names, the references rewritten. Reforged shows their HD variant, another effect for many spells.',
          onchange: e => { state.portClassic = e.target.checked; } }),
        optionItem({ checked: state.portOnLoad === true, title: 'Run the map\'s start on the loading screen',
          detail: 'For a map that freezes right after it starts and then runs too fast, or skips the character selection. ' +
            'The loading screen takes longer, and on a very heavy map a player can drop in multiplayer while it loads.',
          onchange: e => { state.portOnLoad = e.target.checked; } }),
        optionItem({ checked: state.portBalance === true, title: 'Balance huge numbers',
          detail: 'Scales life, damage, mana and armor down so the biggest fit the game\'s limit, keeping the proportions.',
          onchange: e => { state.portBalance = e.target.checked; } }),
        optionItem({ checked: state.portGameFiles === true, title: 'Remove map files that replace the game\'s own',
          detail: 'Icons, textures and interface models the map carries with the game\'s own path. Try it if the ' +
            'game crashes on the ported map.',
          onchange: e => { state.portGameFiles = e.target.checked; } }),
        optionItem({ checked: state.portLossy === true, title: 'If above 512 MiB, make the art smaller',
          detail: 'Halves the biggest textures and makes WAV sounds mono at 22 kHz, only until the map fits the ' +
            'game\'s 512 MiB. This loses quality.',
          onchange: e => { state.portLossy = e.target.checked; } }),
        stripIndentItem()], false),
      el('div', { class: 'foot' }, el('button', { class: 'btn primary needs-idle', text: 'Port to Reforged',
        disabled: !!state.running, onclick: runPort }))),
    r ? portResult(r) : null);
}

const MODEL_TARGETS = [['reforged', 'Reforged (3.0)', 'The model as it is: every version up to 1800, DDS kept.'],
  ['reforged204', 'Reforged 2.0.4', 'Up to version 1200; a newer model is written as 1200 with its HD materials.'],
  ['classic', 'Classic 1.24 to 1.31', 'Version 800 and BLP only (1.24, 1.26, 1.27a, 1.28, 1.29, 1.31): DDS ' +
    'textures become BLP, HD materials are lost.']];
const MODEL_STATE_TEXT = { clean: 'Clean', fixed: 'Fixed', warning: 'Warning', failed: 'Failed',
  not_model: 'Not a model', unreadable: 'Unreadable' };
const MODEL_STATE_CLASS = { clean: 'good', fixed: 'info', warning: 'warn', failed: 'bad', not_model: '',
  unreadable: '' };
const MODEL_STEP_TEXT = { kk_emam: 'KK encrypted model (EMAM) decrypted', mdb3: 'MDB3 package model converted',
  xor4: 'masked bytes (xor4) restored', model_encrypt_name: 'name renamed by Model_Encrypt restored',
  kk_blx1: 'KK encrypted texture (BLX1) decrypted', kk_ebam: 'KK encrypted texture (EBAM) decrypted',
  matrix_groups: '256+ matrix groups fixed (the hover hang)', blp_mip_tail: 'broken mipmap tail cut',
  dds_to_blp: 'DDS converted to BLP', tga_rle_removed: 'big RLE TGA rewritten uncompressed',
  mdl_to_mdx: 'MDL text model converted to MDX', trailing_padding_removed: 'zero bytes after the last chunk removed',
  geoset_split: 'geosets of too many vertex groups split', lod_geosets_dropped: 'level of detail geosets left out' };
const MODEL_PAGE = 300;
const TEAM_COLORS = [['Red', [1, 0.01, 0.01]], ['Blue', [0, 0.26, 1]], ['Teal', [0.11, 0.9, 0.73]],
  ['Purple', [0.33, 0, 0.51]], ['Yellow', [1, 0.99, 0]], ['Orange', [1, 0.54, 0.05]], ['Green', [0.13, 0.75, 0]]];
let modelsView = null;

function modelStepText(s) {
  const m = /^version_(\d+)_to_800$/.exec(s);
  const was = m ? m[1] : '';
  const text = 'Version ' + was + ' written as 800';
  if (m) return text;
  const h = /^version_(\d+)_to_1200$/.exec(s);
  const was12 = h ? h[1] : '';
  const text12 = 'Version ' + was12 + ' written as 1200';
  if (h) return text12;
  return MODEL_STEP_TEXT[s] || s;
}

async function loadModels(gen) {
  const m = state.models;
  try {
    const r = await run('models_list', { maps: m.maps }, { quiet: true });
    if (gen !== state.gen) return;
    m.list = r;
    setTabState('models', 'ready');
    renderModels();
  } catch (e) {
    if (gen !== state.gen) return;
    tabFailed('models', e);
  }
}

async function addModelMap() {
  if (state.running) return;
  const p = await api().pick_file('map');
  if (!p) return;
  const m = state.models;
  if (p === state.map || m.maps.includes(p)) return;
  m.maps.push(p);
  await relistModels();
}

async function relistModels() {
  const m = state.models;
  try {
    m.list = await run('models_list', { maps: m.maps }, { label: 'Listing the models...' });
  } catch (e) {
    failed(e, 'Listing the models');
  }
  renderModels();
}

function modelKey(x) { return x.map + '|' + x.name; }

function modelsShown() {
  const m = state.models;
  const all = (m.list && m.list.models) || [];
  const q = m.filter.trim().toLowerCase();
  return all.filter(x => (m.mapFilter < 0 || x.map === m.mapFilter) && (!m.hidePortraits || !x.portrait) &&
    (!q || x.name.toLowerCase().includes(q)));
}

function renderModels() {
  const m = state.models;
  const list = m.list;
  const maps = (list && list.maps) || [];
  const all = (list && list.models) || [];
  const picked = all.filter(x => m.sel.has(modelKey(x))).length;
  const targetRow = el('div', { class: 'chips' }, MODEL_TARGETS.map(([id, label, detail]) =>
    el('button', { class: 'chip' + (state.modelsTarget === id ? ' on' : ''), title: detail, onclick: () => {
      state.modelsTarget = id;
      renderModels();
      if (m.pick) previewModel(m.pick);
    } }, label)));
  const tdetail = (MODEL_TARGETS.find(t => t[0] === state.modelsTarget) || MODEL_TARGETS[0])[2];
  const mapRows = maps.map((x, i) => el('div', { class: 'row', style: 'gap:10px;align-items:center' },
    el('span', { class: 'grow mono faint', translate: 'no', text: base(x.path) }),
    x.error ? el('span', { class: 'badge bad', text: x.error }) : el('span', { class: 'badge', text: x.models +
      ' models' }),
    i > 0 ? el('button', { class: 'btn small needs-idle', text: 'Remove', disabled: !!state.running, onclick: () => {
      m.maps.splice(i - 1, 1);
      m.sel = new Set([...m.sel].filter(k => !k.startsWith(i + '|')));
      m.pick = null;
      relistModels();
    } }) : null));
  tabBody('models',
    el('div', { class: 'card' },
      el('h2', { text: 'Export models' }),
      el('p', { class: 'lead', text: 'Every model of the map taken out free to use: the protections undone (KK ' +
        'encrypted models and textures, masked files, renamed names), the known crash fixes applied, written for ' +
        'the game version you pick. Each model goes in a folder of its own with its textures, in one zip.' }),
      el('h3', { text: 'Game version' }), targetRow, el('p', { class: 'muted', text: tdetail }),
      el('h3', { text: 'Maps' }), el('div', { class: 'report' }, mapRows),
      el('div', { class: 'foot row' },
        el('button', { class: 'btn needs-idle', text: 'Add a map...', disabled: !!state.running, onclick: addModelMap }),
        el('span', { class: 'grow' }),
        el('button', { class: 'btn primary needs-idle', disabled: !!state.running || !all.length,
          text: picked ? 'Export ' + picked + ' models...' : 'Export all ' + all.length + ' models...',
          onclick: runModelsExport }))),
    m.result ? modelsResult(m.result) : null,
    el('div', { class: 'card' },
      el('div', { class: 'row', style: 'gap:10px;align-items:center;flex-wrap:wrap' },
        el('input', { type: 'search', placeholder: 'Search models', value: m.filter, style: 'flex:1;min-width:180px',
          'aria-label': 'Search models', oninput: e => { m.filter = e.target.value; m.page = 1; renderModelList(); } }),
        maps.length > 1 ? el('select', { 'aria-label': 'Map', onchange: e => { m.mapFilter = +e.target.value; m.page = 1;
          renderModelList(); } }, el('option', { value: '-1', text: 'All maps', selected: m.mapFilter < 0 }),
        maps.map((x, i) => el('option', { value: String(i), text: base(x.path), selected: m.mapFilter === i,
          translate: 'no' }))) : null,
        el('label', { class: 'row', style: 'gap:6px;align-items:center' }, el('input', { type: 'checkbox',
          checked: m.hidePortraits, onchange: e => { m.hidePortraits = e.target.checked; m.page = 1;
            renderModelList(); } }), 'Hide portraits')),
      el('div', { class: 'row', style: 'gap:14px;align-items:flex-start;margin-top:10px;flex-wrap:wrap' },
        el('div', { style: 'flex:1 1 300px;min-width:260px' },
          el('div', { class: 'row', style: 'gap:8px;margin-bottom:6px' },
            el('span', { class: 'grow faint', id: 'modelCount' }),
            el('button', { class: 'btn small', text: 'Select shown', onclick: () => {
              modelsShown().forEach(x => m.sel.add(modelKey(x))); renderModels(); } }),
            el('button', { class: 'btn small', text: 'Clear', onclick: () => { m.sel.clear(); renderModels(); } })),
          el('div', { class: 'scroll', id: 'modelList', tabindex: '0', style: 'max-height:62vh',
            onkeydown: modelListKey })),
        el('div', { style: 'flex:2 1 420px;min-width:320px', id: 'modelPreview' }))));
  renderModelList();
  renderModelPreview();
}

function modelCountText(n, picked) {
  const all = n + ' models';
  const some = n + ' models, ' + picked + ' selected';
  return picked ? some : all;
}

function renderModelList() {
  const m = state.models;
  const box = $('#modelList');
  if (!box) return;
  const shown = modelsShown();
  const n = Math.min(shown.length, m.page * MODEL_PAGE);
  $('#modelCount').textContent = modelCountText(shown.length, m.sel.size);
  box.replaceChildren(...[...shown.slice(0, n).map(x => {
    const k = modelKey(x);
    const on = m.pick && modelKey(m.pick) === k;
    return el('div', { class: 'row', style: 'gap:8px;align-items:center;padding:3px 8px;cursor:pointer' +
      (on ? ';background:var(--card-2)' : ''), onclick: e => { if (e.target.tagName !== 'INPUT') previewModel(x); } },
    el('input', { type: 'checkbox', checked: m.sel.has(k), 'aria-label': x.name, onchange: e => {
      if (e.target.checked) m.sel.add(k); else m.sel.delete(k);
      $('#modelCount').textContent = modelCountText(shown.length, m.sel.size);
    } }),
    el('span', { class: 'grow mono', translate: 'no', style: 'word-break:break-all;font-size:12.5px', text: x.name }),
    x.magic && x.magic !== 'MDLX' ? el('span', { class: 'badge info', translate: 'no', text: x.magic }) : null,
    x.portrait ? el('span', { class: 'badge', text: 'portrait' }) : null);
  }), n < shown.length ? el('button', { class: 'btn small', style: 'margin:8px', text: 'Show more',
    onclick: () => { m.page += 1; renderModelList(); } }) : null].filter(Boolean));
}

function modelListKey(e) {
  if (e.key !== 'ArrowDown' && e.key !== 'ArrowUp') return;
  const shown = modelsShown();
  if (!shown.length) return;
  e.preventDefault();
  const m = state.models;
  const i = m.pick ? shown.findIndex(x => modelKey(x) === modelKey(m.pick)) : -1;
  const j = Math.max(0, Math.min(shown.length - 1, i + (e.key === 'ArrowDown' ? 1 : -1)));
  previewModel(shown[j]);
}

async function previewModel(x) {
  const m = state.models;
  m.pick = x;
  const seq = m.previewSeq = (m.previewSeq || 0) + 1;
  m.preview = null;
  renderModelList();
  renderModelPreview();
  const maps = (m.list && m.list.maps) || [];
  try {
    const p = await run('models_preview', { source: (maps[x.map] || {}).path, name: x.name,
      target: state.modelsTarget, original: m.original }, { quiet: true });
    if (m.previewSeq !== seq) return;
    m.preview = p;
  } catch (e) {
    if (m.previewSeq !== seq) return;
    m.preview = { error: (e && e.message) || String(e) };
  }
  renderModelPreview();
}

function renderModelPreview() {
  const m = state.models;
  const box = $('#modelPreview');
  if (!box) return;
  if (modelsView) { try { modelsView.destroy(); } catch (e) { } modelsView = null; }
  if (!m.pick) {
    box.replaceChildren(el('div', { class: 'muted', style: 'padding:20px', text: 'Pick a model to see it in 3D ' +
      'with its textures, as it will be in the zip.' }));
    return;
  }
  const p = m.preview;
  const head = el('div', { class: 'row', style: 'gap:8px;align-items:center;margin-bottom:8px' },
    el('span', { class: 'grow mono', translate: 'no', style: 'word-break:break-all', text: m.pick.name }),
    el('div', { class: 'chips', style: 'margin:0' },
      el('button', { class: 'chip' + (m.original ? '' : ' on'), onclick: () => { m.original = false;
        previewModel(m.pick); } }, 'Exported model'),
      el('button', { class: 'chip' + (m.original ? ' on' : ''), onclick: () => { m.original = true;
        previewModel(m.pick); } }, 'Original')));
  if (!p) { box.replaceChildren(head, el('span', { class: 'faint', text: 'Loading...' })); return; }
  const rec = p.record;
  const canvas = el('canvas', { style: 'width:100%;height:400px;display:block;background:#222;touch-action:none;' +
    'border-radius:6px' });
  const controls = el('div', { class: 'row', style: 'gap:8px;margin:8px 0;flex-wrap:wrap;align-items:center' });
  const why = p.error || (!p.drawable ? (p.reason || 'This model cannot be shown in 3D') : null);
  const stage = why ? el('div', { class: 'card muted', style: 'margin:0', text: why }) : canvas;
  const texs = Object.entries(p.textures || {});
  const strip = el('div', { class: 'row', style: 'gap:8px;flex-wrap:wrap;margin-top:8px' },
    texs.map(([path, img]) => el('div', { title: path, style: 'text-align:center;width:104px' },
      el('div', { style: 'width:96px;height:96px;display:flex;align-items:center;justify-content:center;' +
        'background:#111;border:1px solid var(--line);border-radius:4px;overflow:hidden' }, rgbaCanvas(img, 96)),
      el('div', { class: 'faint mono', translate: 'no', style: 'font-size:11px;word-break:break-all',
        text: path.split('\\').pop() + ' ' + img.width + 'x' + img.height }))),
    (p.outside || []).map(path => el('div', { title: path, style: 'text-align:center;width:104px' },
      el('div', { style: 'width:96px;height:96px;display:flex;align-items:center;justify-content:center;' +
        'background:#111;border:1px dashed var(--line);border-radius:4px', class: 'faint', text: 'game file' }),
      el('div', { class: 'faint mono', translate: 'no', style: 'font-size:11px;word-break:break-all',
        text: path.split('\\').pop() }))));
  box.replaceChildren(...[head, stage, controls, p.note ? el('p', { class: 'faint', text: p.note }) : null,
    el('h3', { text: 'Textures' }), texs.length || (p.outside || []).length ? strip :
      el('p', { class: 'faint', text: 'No texture files (team colour or none).' }),
    rec ? modelRecord(rec, p.files || []) : null].filter(Boolean));
  if (!why) {
    window.Model3D.t = s => (window.doctorI18n ? window.doctorI18n.tr(s) : s);
    Promise.resolve(window.Model3D.show(canvas, p.model, p.textures)).then(ctl => {
      if (state.models.preview !== p) { try { ctl.destroy(); } catch (e) { } return; }
      modelsView = ctl;
      if (ctl.sequences && ctl.sequences.length) {
        controls.append(el('select', { 'aria-label': 'Animation', onchange: e => ctl.setSequence(+e.target.value) },
          ctl.sequences.map((s, i) => el('option', { value: String(i), text: s, translate: 'no',
            selected: i === ctl.sequence }))));
      }
      controls.append(el('select', { 'aria-label': 'Team colour', onchange: e => ctl.setTeamColor(
        TEAM_COLORS[+e.target.value][1]) }, TEAM_COLORS.map(([n], i) => el('option', { value: String(i), text: n }))),
      el('button', { class: 'btn small', text: 'Reset view', onclick: () => ctl.resetView() }));
    }).catch(e => { stage.replaceWith(el('div', { class: 'card bad', text: (e && e.message) || String(e) })); });
  }
}

function modelRecord(rec, files) {
  const steps = [...(rec.protection || []), ...(rec.fixes || [])];
  (rec.textures || []).forEach(t => (t.steps || []).forEach(s => { if (!steps.includes(s)) steps.push(s); }));
  return el('div', { class: 'report', style: 'margin-top:10px' },
    el('div', { class: 'row', style: 'gap:8px;align-items:center' },
      el('span', { class: 'badge ' + (MODEL_STATE_CLASS[rec.state] || ''), text: MODEL_STATE_TEXT[rec.state] ||
        rec.state }),
      el('span', { class: 'faint', text: 'Version ' + (rec.version_in || '?') + ' → ' + (rec.version_out ||
        '?') }),
      el('span', { class: 'faint mono', translate: 'no', text: rec.folder + '\\' })),
    rec.reason ? el('div', { class: 'l bad', text: rec.reason }) : null,
    steps.map(s => el('div', { class: 'l good', text: modelStepText(s) })),
    (rec.warnings || []).map(w => el('div', { class: 'l warn', text: w })),
    (rec.notes || []).length ? el('details', {}, el('summary', { class: 'faint', text: rec.notes.length +
      ' notes on the original' }), rec.notes.map(w => el('div', { class: 'l info', text: w }))) : null,
    files.length ? el('details', {}, el('summary', { class: 'faint', text: files.length + ' files in the zip' }),
      files.map(f => el('div', { class: 'l mono faint', translate: 'no', text: f.path + '  (' + f.size + ' B)' })))
      : null);
}

async function runModelsExport() {
  if (state.running) return;
  const m = state.models;
  const all = (m.list && m.list.models) || [];
  const sel = all.filter(x => m.sel.has(modelKey(x))).map(x => [x.map, x.name]);
  const p = await api().pick_save(base(state.map).replace(/\.\w+$/, '') + '_models.zip', 'zip');
  if (!p) return;
  status('Exporting the models...');
  try {
    m.result = await run('models_export', { maps: m.maps, target: state.modelsTarget, zip: p,
      selection: sel.length ? sel : null }, { label: 'Exporting the models...' });
    status(m.result.outcome === 'ok' ? 'Models exported.' : 'The models were not exported.');
  } catch (e) {
    failed(e, 'Exporting the models');
    m.result = { outcome: 'failed', lines: [['bad', (e && e.message) || String(e)]] };
  }
  renderModels();
}

function modelsResult(r) {
  const ok = r.outcome === 'ok';
  return el('div', { class: 'card' + (ok ? '' : ' bad') },
    el('div', { class: 'row' }, el('h2', { class: 'grow', text: 'Export models: result' }),
      el('span', { class: 'badge ' + (ok ? 'good' : 'bad'), text: ok ? 'Saved' : 'Stopped' })),
    linesView(r.lines || []),
    el('div', { class: 'foot row', style: 'margin-top:14px' },
      r.file ? el('span', { class: 'faint mono grow', text: r.file }) : null,
      r.file ? el('button', { class: 'btn', text: web() ? 'Download the zip' : 'Show in folder',
        onclick: () => showFile(r.file) }) : null));
}

async function loadDiagnoseLists(gen) {
  try {
    const lists = [];
    for (const task of ['diag_logs', 'crash_list', 'replay_list']) {
      lists.push(await run(task, {}, { quiet: true }).catch(() => null));
      if (gen !== state.gen) return;
    }
    [state.diag.logs, state.diag.crashes, state.diag.replays] = lists;
    renderDiagnose();
  } catch (e) { }
}

function renderGuide() {
  const g = state.guide;
  const r = g.result && state.open && g.result.map === state.open.map ? g.result : null;
  tabBody('guide',
    el('div', { class: 'card' },
      el('h2', { text: 'Player guide' }),
      el('p', { class: 'lead', text: 'Makes one web page for players from what the map itself says: the quests, the ' +
        'recipes, where items come from, the shops, the heroes, the chat commands and a map with pins. The map is only ' +
        'read, never changed.' }),
      el('ul', { class: 'steps', style: 'margin:6px 0 4px' }, GUIDE_SECTIONS.map(([key, title, detail]) =>
        optionItem({ checked: g.sections.includes(key), title, detail, onchange: e => {
          g.sections = GUIDE_SECTIONS.map(x => x[0]).filter(k => k === key ? e.target.checked : g.sections.includes(k));
          renderGuide();
        } }))),
      el('div', { class: 'foot' }, el('button', { class: 'btn primary needs-idle', text: 'Make the guide',
        disabled: !!state.running || !g.sections.length, 'data-off': g.sections.length ? null : true,
        onclick: runGuide }),
      g.sections.length ? null : el('span', { class: 'faint', style: 'margin-left:10px',
        text: 'Choose at least one section.' }))),
    r ? guideResult(r) : null);
}

async function runGuide() {
  if (state.running) return;
  const g = state.guide;
  const sections = GUIDE_SECTIONS.map(x => x[0]).filter(k => g.sections.includes(k));
  if (!sections.length) return;
  const gen = state.gen, map = state.open && state.open.map;
  try {
    const r = await run('guide', { sections }, { label: 'Making the guide...' });
    if (gen !== state.gen || !state.open || state.open.map !== map) return;
    if (r.error) { failed({ message: r.error }, 'Making the guide'); return; }
    g.result = Object.assign({}, r, { map });
    g.review = false;
    status('The guide is ready.');
  } catch (e) {
    if (gen !== state.gen) return;
    failed(e, 'Making the guide');
  }
  renderGuide();
}

function guideResult(r) {
  const g = state.guide;
  const c = r.coverage || {};
  const counts = [['Quests', c.quests], ['Recipes', c.recipes], ['Items', c.items], ['Shops', c.shops],
    ['Heroes', c.heroes], ['Commands', c.commands], ['Choices', c.dialogs], ['Map pins', c.pins]];
  const frame = el('iframe', { class: 'guide-preview', title: 'Guide preview', sandbox: 'allow-scripts',
    referrerpolicy: 'no-referrer' });
  frame.srcdoc = r.html || '';
  return el('div', { class: 'card' },
    el('div', { class: 'row' }, el('h2', { class: 'grow', text: 'Preview' }),
      el('span', { class: 'badge info', text: 'Read from the map' })),
    el('div', { class: 'guide-counts' }, counts.map(([label, n]) =>
      el('span', { class: 'badge' }, el('span', { text: label }), ' ' + (n || 0)))),
    (r.warnings || []).length ? reportLines(r.warnings.map(w => ['warn', w])) : null,
    frame,
    el('div', { class: 'foot row', style: 'gap:8px;margin-top:12px' },
      el('button', { class: 'btn primary needs-idle', text: 'Export HTML...', disabled: !!state.running,
        onclick: () => exportGuide(r) }),
      el('button', { class: 'btn', text: g.review ? 'Hide the review' : 'Review',
        'aria-expanded': g.review ? 'true' : 'false', onclick: () => { g.review = !g.review; renderGuide(); } }),
      el('span', { class: 'faint', text: 'Read the review before you publish the guide.' })),
    g.review ? el('div', {},
      el('div', { class: 'row', style: 'margin-top:12px' }, el('h3', { class: 'grow', text: 'Review' }),
        el('button', { class: 'btn small', text: 'Copy', onclick: async () => {
          await copyText(r.review); toast('The review is in the clipboard.'); } })),
      el('pre', { class: 'code guide-review', translate: 'no', text: r.review })) : null);
}

async function exportGuide(r) {
  const gen = state.gen;
  if (!state.open || r.map !== state.open.map || state.guide.result !== r) return;
  const p = await api().pick_save(base(state.map).replace(/\.\w+$/, '') + '_guide.html', 'guide');
  if (!p || gen !== state.gen) return;
  try {
    await api().write_text(p, r.html);
    toast('Saved ' + base(p) + '.', web() ? {} : { actions: [['Show in folder', () => showFile(p)]] });
  } catch (e) {
    failed(e, 'Saving the guide');
  }
}

function renderDiagnose() {
  const d = state.diag;
  const s = state.open ? state.open.summary : {};
  const jass = !/lua/.test((s && s.script) || '');
  tabBody('diagnose',
    el('div', { class: 'card' },
      el('h2', { text: 'Diagnostic copy' }),
      el('p', { class: 'lead', text: 'A copy of the map that writes what it does to a log while you play it: the ' +
        'functions the game started and never finished (their thread most likely stopped there), the Lua errors, the ' +
        'last things that ran. Play it until the problem happens, then read the log below.' }),
      jass ? el('ul', { class: 'steps', style: 'margin:6px 0 4px' },
        optionItem({ checked: d.mode === 'all', title: 'Mark every function',
          detail: 'Finer, but the extra work can itself stop long loops: use it when the first copy does not say ' +
            'enough.', onchange: e => { d.mode = e.target.checked ? 'all' : 'entry'; renderDiagnose(); } }),
        optionItem({ checked: d.mode === 'init', title: 'Load markers',
          detail: 'For a map that hangs on the loading screen: every step of the load writes its own file at once, ' +
            'so the last one says where it stopped.', onchange: e => { d.mode = e.target.checked ? 'init' : 'entry';
            renderDiagnose(); } })) : null,
      el('div', { class: 'foot' }, el('button', { class: 'btn primary needs-idle', text: 'Make a diagnostic copy',
        disabled: !!state.running, onclick: runDiagMake }))),
    d.result ? diagMakeResult(d.result) : null,
    el('div', { class: 'card' },
      el('h2', { text: 'Read a diagnostic log' }),
      el('p', { class: 'muted', text: 'The game writes it to Documents\\Warcraft III\\CustomMapData\\DevosMapDoctor.' }),
      diagList((d.logs && d.logs.logs) || [], x => [x.name, when(x.modified)], x => readDiagLog(x.path)),
      el('div', { class: 'foot' }, el('button', { class: 'btn needs-idle', text: 'Choose a log...',
        disabled: !!state.running, onclick: async () => {
          const f = await api().pick_file('log');
          if (f) readDiagLog(f);
        } }))),
    d.log ? diagLogResult(d.log) : null,
    el('div', { class: 'card' },
      el('h2', { text: 'Read a crash report' }),
      el('p', { class: 'muted', text: 'When the game closes it writes a report to Documents\\Warcraft III\\Errors; ' +
        'its log (Logs\\War3Log.txt) also says what the map asked for and the game refused.' }),
      diagList((d.crashes && d.crashes.reports) || [], x => [x.name, (x.kind || '') + ' in ' + (x.module || '?'),
        x.map ? base(x.map) : ''], x => readCrash(x.path)),
      el('ul', { class: 'steps', style: 'margin:6px 0 4px' },
        optionItem({ checked: d.checkMap, title: 'Check the open map against the game',
          detail: 'For a crash in ClientSdk.dll: counts the images and models the open map carries at the game\'s ' +
            'own paths (needs Warcraft III installed; slower).',
          onchange: e => { d.checkMap = e.target.checked; } })),
      el('div', { class: 'foot row' },
        d.crashes && d.crashes.log ? el('button', { class: 'btn needs-idle', text: 'Read the game\'s log',
          disabled: !!state.running, onclick: () => readCrash(d.crashes.log) }) : null,
        el('button', { class: 'btn needs-idle', text: 'Choose a file...', disabled: !!state.running,
          onclick: async () => {
            const f = await api().pick_file('crash');
            if (f) readCrash(f);
          } }))),
    d.crash ? diagCrashResult(d.crash) : null,
    el('div', { class: 'card' },
      el('h2', { text: 'Read a replay' }),
      el('p', { class: 'muted', text: 'A replay (.w3g) says who left and when, the chat, the sync and frame events and ' +
        'the state checksum of every turn. The game keeps one when it closes (TempReplay.w3g) and one when a game ends ' +
        '(LastReplay.w3g).' }),
      diagList((d.replays && d.replays.replays) || [], x => [x.name, x.kind, when(x.modified)], x => readReplay(x.path)),
      el('div', { class: 'foot' }, el('button', { class: 'btn needs-idle', text: 'Choose a replay...',
        disabled: !!state.running, onclick: async () => {
          const f = await api().pick_file('replay');
          if (f) readReplay(f);
        } }))),
    d.replay ? diagReportCard('Replay', d.replay, d.replay.error ? [] : [
      ['Players', (d.replay.players || []).map(p => p.name || '?')],
      ['Who left', (d.replay.leaves || []).map(l => clock((l.t || 0) / 1000) + '  ' + (l.name || '?'))],
      ['Chat', (d.replay.chat || []).slice(-40).map(c => clock((c.t || 0) / 1000) + '  ' + (c.name || '?') + ': ' +
        (c.text || ''))]]) : null);
}

async function readReplay(path) {
  if (state.running) return;
  try {
    state.diag.replay = await run('replay_read', { file: path }, { label: 'Reading the replay...' });
  } catch (e) {
    failed(e, 'Reading the replay');
    return;
  }
  renderDiagnose();
}

function when(t) { return t ? new Date(t * 1000).toLocaleString() : ''; }

function diagList(items, cols, onread) {
  if (!items.length) return null;
  return el('div', { class: 'report', style: 'margin:6px 0' }, items.slice(0, 8).map(x =>
    el('div', { class: 'row', style: 'gap:10px;align-items:center' },
      el('span', { class: 'grow mono faint', translate: 'no', text: cols(x).filter(Boolean).join('  ·  ') }),
      el('button', { class: 'btn small needs-idle', text: 'Read', disabled: !!state.running, onclick: () => onread(x) }))));
}

async function runDiagMake() {
  if (state.running) return;
  status('Making the diagnostic copy...');
  try {
    const r = await run('diag_make', { mode: state.diag.mode }, { label: 'Making the diagnostic copy...' });
    state.diag.result = r;
    status(r.outcome === 'ok' ? 'Diagnostic copy saved.' : 'The diagnostic copy was not made.');
  } catch (e) {
    failed(e, 'Making the diagnostic copy');
    state.diag.result = { outcome: 'failed', lines: [['bad', (e && e.message) || String(e)]] };
  }
  renderDiagnose();
}

function diagMakeResult(r) {
  const ok = r.outcome === 'ok';
  return el('div', { class: 'card' + (ok ? '' : ' bad') },
    el('div', { class: 'row' }, el('h2', { class: 'grow', text: 'Diagnostic copy: result' }),
      el('span', { class: 'badge ' + (ok ? 'good' : 'bad'), text: ok ? 'Saved' : 'Stopped' })),
    linesView(r.lines || []),
    el('div', { class: 'foot row', style: 'margin-top:14px' },
      r.file ? el('span', { class: 'faint mono grow', text: r.file }) : null,
      r.file ? folderButton(r.file) : null));
}

async function readDiagLog(path) {
  if (state.running) return;
  try {
    state.diag.log = await run('diag_read', { file: path }, { label: 'Reading the log...' });
  } catch (e) {
    failed(e, 'Reading the log');
    return;
  }
  renderDiagnose();
}

async function readCrash(path) {
  if (state.running) return;
  try {
    state.diag.crash = await run('crash_read', { file: path, check_map: state.diag.checkMap },
      { label: 'Reading the crash report...' });
  } catch (e) {
    failed(e, 'Reading the crash report');
    return;
  }
  renderDiagnose();
}

function diagReportCard(title, r, folds) {
  return el('div', { class: 'card' + (r.error ? ' bad' : '') },
    el('div', { class: 'row' }, el('h2', { class: 'grow', text: title }),
      el('button', { class: 'btn small', text: 'Copy as text', onclick: async () => {
        await copyText(r.text || r.error || ''); toast('The report is in the clipboard.'); } })),
    r.error ? reportLines([['bad', r.error]]) : linesView(r.findings || []),
    folds.filter(f => f && f[1].length).map(([summary, rows]) => el('details', { style: 'margin-top:8px' },
      el('summary', { text: summary }),
      el('pre', { class: 'mono', translate: 'no', style: 'white-space:pre-wrap;margin:6px 0 0',
        text: rows.join('\n') }))));
}

function diagLogResult(r) {
  return diagReportCard('Diagnostic log: ' + (r.map || ''), r, r.error ? [] : [
    ['Open functions (started, finished, last start)', (r.open || []).map(o =>
      o.name + (o.waits ? ' (waits)' : '') + '  ' + o.started + '  ' + o.finished + '  ' + (o.last || 0).toFixed(2))],
    ['Lua errors', (r.errors || []).map(e => e.times + 'x  ' + (e.first || 0).toFixed(1) + ' s  ' + e.where + ': ' +
      e.message)],
    ['The last events', (r.events || []).slice(-60).map(e => (e.time || 0).toFixed(2) + '  ' + e.name + '  x' +
      e.times)]]);
}

function diagCrashResult(r) {
  const lg = r.log || {};
  return diagReportCard('Crash report', r, r.error ? [] : [
    ['Models the game could not create', Object.entries(lg.models || {}).map(([p, n]) => n + 'x  ' + (p || '(empty)'))],
    ['Interface frames with names that are too long', Object.entries(lg.frames_long || {}).map(([k, v]) =>
      v[0] + ':' + v[1] + '  ' + k)],
    ['The modules on the stack', ((r.crash || {}).exception || {}).modules || []],
    ['The stack frames (address in Warcraft III.exe, function, class)', (r.frames || {}).frames || []],
    ['Files at the game\'s own paths', (r.overrides || {}).sample || []]]);
}

function packagesBox() {
  const list = state.portPackages || [];
  return el('div', { style: 'margin:10px 0' },
    el('h3', { text: 'Art packages (optional)' }),
    el('p', { class: 'muted', text: 'Add the platform client\'s art packages the map needs (models, icons, ' +
      'sounds), newest first.' }),
    list.length ? el('ul', { class: 'steps' }, list.map((p, i) => el('li', { class: 'step' },
      el('div', { class: 'grow mono', text: (i + 1) + '. ' + base(p) }),
      i ? el('button', { class: 'btn small', text: 'Up', onclick: () => {
        const l = list.slice(); [l[i - 1], l[i]] = [l[i], l[i - 1]]; state.portPackages = l; renderPort(); } }) : null,
      el('button', { class: 'btn small ghost', text: 'Remove', onclick: () => {
        state.portPackages = list.filter((_x, k) => k !== i); renderPort(); } })))) : null,
    el('button', { class: 'btn small', text: 'Add an art package...', onclick: async () => {
      const p = await api().pick_file('package');
      if (!p) return;
      state.portPackages = list.concat([p]);
      renderPort();
    } }),
    web() ? null : ' ',
    web() ? null : el('button', { class: 'btn small', text: 'Add a folder...', title: 'A folder of loose art files (the ones ' +
      'a map reads from the game folder with "Allow Local Files")', onclick: async () => {
      const p = await api().pick_folder();
      if (!p) return;
      state.portPackages = list.concat([p]);
      renderPort();
    } }));
}

function b0Item() {
  const b = state.open && state.open.summary && state.open.summary.b0;
  if (!b) return null;
  return optionItem({ checked: state.portB0 !== false, title: 'Remove the B0 loader and inventory the Lua modules',
    detail: 'The map loads ' + b.modules + ' encrypted Lua modules through a DLL that needs the author\'s server. The ' +
      'port turns the loader off and lists each module in the report: the ones whose plain text is not found stay ' +
      'out. Nothing is decrypted.',
    onchange: e => { state.portB0 = e.target.checked; } });
}

const TMO_DETAIL = {
  local: 'The map talks to the Korean TMO launcher: the port answers it as the launcher would (logged in, the ' +
    'server time). The character save stays in the map\'s own save file.',
  server: 'The map talks to the Korean TMO launcher: the port answers it as the launcher would (logged in, the ' +
    'server time). The map saves only on the launcher\'s server: that save is kept on this PC, in the map\'s save folder.',
  launcher: 'The map talks to the Korean TMO launcher: the port answers it as the launcher would (logged in, the ' +
    'server time). The map asks it for no save.',
};

function tmoItem() {
  const t = state.open && state.open.summary && state.open.summary.tmo;
  if (!t) return null;
  if (t.lua) {
    return optionItem({ checked: false, disabled: true, title: 'Emulate the TMO launcher',
      detail: 'The map talks to the Korean TMO launcher from Lua, which the port does not emulate.' });
  }
  return optionItem({ checked: state.portTmo !== false, title: 'Emulate the TMO launcher',
    detail: TMO_DETAIL[t.mode] || TMO_DETAIL.server,
    onchange: e => { state.portTmo = e.target.checked; } });
}

function tmoAloneNote() {
  const t = state.open && state.open.summary && state.open.summary.tmo;
  return t && t.alone && state.portTmo !== false ? el('p', { class: 'muted', text: 'This map already runs on ' +
    'Reforged: the port only emulates the TMO launcher, and the rest of the map stays byte for byte.' }) : null;
}

async function runPort() {
  if (state.running) return;
  status('Porting the map...');
  try {
    const r = await run('port', { packages: state.portPackages || [], memory: state.portMemory !== false,
      icons: state.portIcons !== false, textures: state.portTextures !== false, balance: state.portBalance === true,
      game_files: state.portGameFiles === true, lossy: state.portLossy === true, strip_indent: stripIndentOn(),
      classic: state.portClassic === true, on_load: state.portOnLoad === true, to: state.portTarget || '',
      b0: state.portB0 !== false, editor_copy: state.portEditorCopy === true,
      tmo: state.portTmo === false ? 'off' : 'auto' },
      { label: state.portTarget ? 'Porting the map to ' + state.portTarget + '...' : 'Porting the map to Reforged...' });
    state.portResult = r;
    state.results.port = r;
    renderPort();
    status(r.outcome === 'ok' ? 'Ported.' : 'The port stopped.');
  } catch (e) {
    failed(e, 'Port');
    if (e && e.cancelled) return;
    const msg = (e && e.message) || String(e);
    const lines = [['bad', 'The port stopped: ' + msg]];
    if (e && e.trace) e.trace.split('\n').filter(l => l.trim()).forEach(l => lines.push(['info', '  ' + l]));
    state.portResult = { outcome: 'failed', lines: lines, port: { error: msg } };
    renderPort();
  }
}

function portResult(r) {
  const p = r.port || {};
  const badge = r.outcome === 'ok' ? ['good', 'Ported'] : ['bad', 'Stopped'];
  const stubs = p.stubs || [];
  return el('div', { class: 'card', id: 'result-port' },
    el('div', { class: 'row' }, el('h2', { class: 'grow', text: p.target ? 'Port to ' + p.target + ': result' :
      'Port to Reforged: result' }),
      el('span', { class: 'badge ' + badge[0], text: badge[1] })),
    el('div', { class: 'badges' },
      p.g1 !== undefined && p.g1 !== null ? el('span', { class: 'badge ' + (p.g1 ? 'good' : 'bad'),
        text: 'Compiler gate G1: ' + (p.g1 ? 'pass' : 'fail') }) : null,
      p.g2 !== undefined && p.g2 !== null ? el('span', { class: 'badge ' + (p.g2 ? 'good' : 'bad'),
        text: 'Compiler gate G2: ' + (p.g2 ? 'pass' : 'fail') }) : null,
      p.declared ? el('span', { class: 'badge', text: p.implemented + ' of ' + p.declared +
        ' platform natives implemented' }) : null,
      p.target ? null : el('span', { class: 'badge ' + (stubs.length ? 'warn' : 'good'), text: stubs.length +
        ' called stub' + (stubs.length === 1 ? '' : 's') })),
    linesView(r.lines),
    stubs.length ? el('div', {}, el('h3', { text: 'Stubs the map calls' }),
      el('div', { class: 'scroll', style: 'max-height:280px' }, el('table', { class: 'grid' },
        el('thead', {}, el('tr', {}, el('th', { text: 'Native' }), el('th', { text: 'Calls' }),
          el('th', { text: 'Functions' }), el('th', { text: 'Triggers' }))),
        el('tbody', {}, stubs.map(s => el('tr', {}, el('td', { class: 'mono', text: s.native }),
          el('td', { text: String(s.calls) }), el('td', { class: 'mono', text: (s.functions || []).slice(0, 8).join(', ') +
            ((s.functions || []).length > 8 ? ' ...' : '') }), el('td', { text: (s.triggers || []).join(', ') }))))))) :
      null,
    el('div', { class: 'foot row', style: 'margin-top:14px' },
      r.file ? folderButton(r.file) : null,
      r.editor && r.editor.file ? folderButton(r.editor.file, 'Show the World Editor copy') : null,
      r.report ? folderButton(r.report, 'Show the report') : null,
      p.log ? folderButton(p.log, 'Show the chain log') : null,
      el('button', { class: 'btn', text: 'Copy report', onclick: async () => {
        await copyText(plainReport(r.lines)); toast('The report is in the clipboard.'); } }),
      el('button', { class: 'btn ghost', text: 'Report a problem', onclick: reportProblem })));
}

function languagePicker(saved) {
  const i18n = window.doctorI18n;
  const sel = $('#lang');
  if (!i18n || !sel) return;
  if (saved && saved !== i18n.lang) i18n.setLang(saved, true);
  sel.replaceChildren(...Object.entries(i18n.langs).map(([code, name]) => el('option', { value: code, text: name })));
  sel.value = i18n.lang;
  sel.onchange = () => {
    i18n.setLang(sel.value);
    state.settings.lang = sel.value;
    saveSettings();
  };
}

function wire() {
  $('#btnOpen').onclick = pickMap;
  $('#btnOpen2').onclick = pickMap;
  $('#btnReport').onclick = reportProblem;
  $('#btnAbout').onclick = showAbout;
  $('#freeLink').onclick = e => { if (!web()) { e.preventDefault(); api().open_url(e.currentTarget.href); } };
  $('#btnCancel').onclick = cancelRunning;
  $$('#modes button').forEach(b => { b.onclick = () => selectMode(b.dataset.mode); });
  $$('.subtabs button').forEach(b => { b.onclick = () => selectTab(b.dataset.tab); });
  const drop = $('#drop');
  document.addEventListener('dragover', e => { e.preventDefault(); drop.classList.add('over'); });
  document.addEventListener('dragleave', e => { if (!e.relatedTarget) drop.classList.remove('over'); });
  document.addEventListener('drop', e => { e.preventDefault(); drop.classList.remove('over'); });
}

window.addEventListener('pywebviewready', async () => {
  wire();
  const h = await api().hello();
  state.hello = h;
  state.settings = h.settings && typeof h.settings === 'object' && !Array.isArray(h.settings) ? h.settings : {};
  $('#version').textContent = 'v' + h.version;
  $('#where').textContent = web() ? ' · runs in your browser' : ' · runs on your computer';
  languagePicker(h.settings && h.settings.lang);
  showRecent();
  if (h.map) openMap(h.map);
  api().check_update();
});
