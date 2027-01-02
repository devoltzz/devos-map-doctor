// The bridge between the page and the site's Web Workers (window.pywebview.api).
'use strict';

(() => {
  const CONFIG = window.DOCTOR_WEB || {};
  const SETTINGS = 'doctor.settings';
  const SIZE_LIMIT = CONFIG.sizeLimit || 1024 * 1024 * 1024;
  const workers = {};
  const picked = new Map();
  const where = new Map();
  const jobs = new Map();
  const features = new Map();
  let newVersion = false;
  const reads = new Map();
  const lost = new Set();
  const GONE = 'This file is gone: the engine restarted. Run the action again.';
  const BROKE = 'The engine stopped: the browser probably ran out of memory for this map. ' +
    'The desktop program has no such limit (Download on GitHub).';
  let next = 0;
  const NEW_VERSION = 'A new version of the Doctor is ready: reload the page to use it.';

  const emit = ev => window.doctor && window.doctor.onEvent(ev);
  const say = (text, opts) => (typeof window.toast === 'function' ? window.toast(text, opts) : window.alert(text));
  const mb = n => Math.round(n / 1048576) + ' MB';

  const BOOT_TEXT = ['Loading Python...', 'Loading numpy, Pillow and pycryptodome...', 'Loading the engine...'];
  void BOOT_TEXT;

  function tellBoot(key, label, only) {
    for (const [id, job] of jobs) {
      if (job.key !== key || (only && id !== only)) continue;
      if (job.silent) { if (job.silent.progress) job.silent.progress(label); } else emit({ type: 'progress', job: id, label });
    }
  }

  function stale() {
    const rec = { stale: true, ready: Promise.reject(new Error(NEW_VERSION)),
      w: { postMessage: m => { if (m && m.type === 'index') emit({ type: 'index_failed', message: NEW_VERSION }); },
        terminate: () => {} } };
    rec.ready.catch(() => {});
    return rec;
  }

  function spawn(key) {
    if (newVersion) return stale();
    let w;
    try { w = new Worker('worker.js', { type: 'module' }); }
    catch (e) {
      const rec = { error: e, ready: Promise.reject(e),
        w: { postMessage: () => {}, terminate: () => {} } };
      rec.ready.catch(() => {});
      return rec;
    }
    let ok, bad;
    const rec = { w, ready: new Promise((a, b) => { ok = a; bad = b; }) };
    rec.ready.catch(() => {});
    w.onmessage = ev => {
      const m = ev.data;
      if (m.type === 'boot') { rec.boot = m.label; tellBoot(key, m.label); }
      else if (m.type === 'ready') { rec.boot = null; ok(); }
      else if (m.type === 'boot_failed') { rec.boot = null; bad(new Error(m.message)); }
      else if (m.type === 'broken') { if (workers[key] === rec) retire(key, null); }
      else if (m.type === 'read') {
        const r = reads.get(m.rid);
        reads.delete(m.rid);
        if (r) m.error ? r.reject(new Error(m.error)) : r.resolve(m);
      } else if (m.type === 'event') {
        let e;
        try { e = JSON.parse(m.event); } catch (x) { if (workers[key] === rec) retire(key, null); return; }
        if (e.type === 'output' || (/^index_/.test(e.type) && key !== 'main')) return;
        const job = jobs.get(e.job);
        if (e.type === 'result' && job && job.task === 'open' && e.data && e.data.memory_features) features.set(job.map, e.data.memory_features);
        if (job && job.silent) {
          if (e.type === 'progress') { if (job.silent.progress) job.silent.progress(e.label); return; }
          finish(key, e);
          job.silent.resolve(e);
          return;
        }
        if (e.type === 'result' || e.type === 'error') finish(key, e);
        emit(e);
        if (e.type === 'result' && job && job.task === 'open') setTimeout(() => showMemory(job.map), 0);
      }
    };
    w.onerror = ev => bad(new Error(ev.message || 'the worker could not start'));
    workers[key] = rec;
    for (const [path, file] of picked) w.postMessage({ type: 'file', path, file });
    return rec;
  }

  function worker(key) { return workers[key] || spawn(key); }

  function finish(key, e) {
    const job = jobs.get(e.job);
    jobs.delete(e.job);
    for (const p of e.written || []) { where.set(p, key); lost.delete(p); }
    if (job && !job.silent && e.type === 'result') {
      for (const p of job.outs) {
        if (where.has(p) || isOutFolder(p)) download(p).catch(x => say(String(x && x.message || x), { bad: true }));
      }
    }
  }

  function isOutFolder(p) { return [...where.keys()].some(k => k.startsWith(p.replace(/\/?$/, '/'))); }

  function request(key, msg) {
    const rid = 'r' + (++next);
    const rec = worker(key);
    if (rec.stale || rec.error) return Promise.reject(rec.error || new Error(NEW_VERSION));
    return new Promise((resolve, reject) => {
      reads.set(rid, { key, resolve, reject });
      rec.w.postMessage(Object.assign({ rid }, msg));
    });
  }

  function fetchFile(path) {
    let key = where.get(path);
    if (!key) for (const [p, k] of where) if (p.startsWith(path.replace(/\/?$/, '/'))) { key = k; break; }
    if (!key && (lost.has(path) || [...lost].some(p => p.startsWith(path.replace(/\/?$/, '/'))))) {
      return Promise.reject(new Error(GONE));
    }
    return request(key || 'main', { type: 'read', path });
  }

  function retire(key, cancelledJob) {
    const rec = workers[key];
    if (!rec) return;
    delete workers[key];
    rec.w.terminate();
    for (const [j, x] of [...jobs]) {
      if (x.key !== key) continue;
      jobs.delete(j);
      const ev = cancelledJob !== null ? { type: 'cancelled', job: j } :
        { type: 'error', job: j, message: BROKE };
      if (x.silent) x.silent.resolve(ev); else emit(ev);
    }
    for (const [p, k] of [...where]) if (k === key) { where.delete(p); lost.add(p); }
    for (const [rid, r] of [...reads]) if (r.key === key) { reads.delete(rid); r.reject(new Error(GONE)); }
  }

  function saveBytes(bytes, name) {
    const url = URL.createObjectURL(new Blob([bytes]));
    const a = document.createElement('a');
    a.href = url;
    a.download = name;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 60000);
  }

  async function download(path) {
    const r = await fetchFile(path);
    saveBytes(r.bytes, r.name);
  }

  function tooBig(file) {
    if (file.size <= SIZE_LIMIT) return false;
    say(file.name + ' is ' + mb(file.size) + ': maps above ' + mb(SIZE_LIMIT) + ' need more memory than a browser ' +
      'gives a page. Use the desktop program (Download on GitHub).', { bad: true, sticky: true,
      actions: CONFIG.repository ? [['Open GitHub', () => window.open('https://github.com/' + CONFIG.repository +
        '/releases/latest', '_blank', 'noopener')]] : [] });
    return true;
  }

  function addPicked(file, dir) {
    const path = dir + '/' + file.name;
    picked.set(path, file);
    for (const rec of Object.values(workers)) rec.w.postMessage({ type: 'file', path, file });
    return path;
  }

  function choose(accept, dir, isMap) {
    return new Promise(resolve => {
      const input = document.createElement('input');
      input.type = 'file';
      if (accept) input.accept = accept;
      input.onchange = () => {
        const f = input.files[0];
        resolve(f && !(isMap && tooBig(f)) ? addPicked(f, dir) : null);
      };
      input.addEventListener('cancel', () => resolve(null));
      input.click();
    });
  }

  const ACCEPT = { map: '.w3x,.w3m,.w3n,.xw3x,.mix,.asi,.dll,.mpq,.w3mod,.xmpq', translation: '.json,.html,.htm',
    package: '.mix,.asi,.dll,.mpq,.w3mod,.xmpq',
    image: '.png,.jpg,.jpeg,.bmp,.tga,.blp',
    log: '.pld', crash: '.txt', replay: '.w3g' };

  function loadSettings() {
    try { return JSON.parse(localStorage.getItem(SETTINGS) || '{}'); } catch (e) { return {}; }
  }

  const MEMORY = {
    "editor": [[0,68],[1,119],[47,167],[54,878],[148,1230],[421,2668],[450,2668]],
    "files": [[0,82],[12,143],[47,293],[54,826],[148,1085],[421,1238],[450,1238]],
    "fix": [[0,68],[1,99],[47,167],[54,260],[148,604],[421,715],[450,715]],
    "guide": [[0,68],[12,82],[47,140],[54,382],[148,429],[280,3483],[450,3483],[465,4506]],
    "models_export": [[0,82],[12,143],[47,289],[54,826],[148,905],[280,1060],[421,1238],[450,1238]],
    "open": [[0,68],[12,99],[47,201],[54,260],[76,344],[148,457],[150,607],[421,608],[450,608]],
    "port": [[0,82],[1,119],[12,143],[47,316],[54,572],[148,928],[280,3533],[450,3533],[465,4506]],
    "script": [[0,47],[1,57],[12,69],[47,117],[54,151],[76,184],[148,207],[150,301],[450,301]]
  } ;
  const MEMORY_BUDGET = 2048;
  const MEMORY_HARD = 4096;
  function memoryFor(task, mb) {
    const h = MEMORY[task];
    if (!h) return 0;
    const [xl, yl] = h[h.length - 1];
    if (mb > xl) return Math.round(yl * mb / xl);
    let i = 1;
    while (i < h.length - 1 && h[i][0] < mb) i++;
    const [[x0, y0], [x1, y1]] = [h[i - 1], h[i]];
    return Math.round(Math.max(y0, y0 + (y1 - y0) * (mb - x0) / (x1 - x0)));
  }
  const MEMORY_MODEL = {
    "editor": [792.5901, 1.9601, 0.0, 0.0, 32.0991, 0.6579],
    "files": [1154.381, 0.0, 0.0, 10.4048, 0.0, 0.0],
    "fix": [212.6196, 0.0, 0.0, 24.1856, 0.0, 1.1297],
    "guide": [266.7839, 0.0, 0.0, 6.1595, 12.6785, 0.0],
    "models_export": [1143.1, 0.0, 0.0, 11.5, 0.0, 0.0],
    "open": [66.3359, 3.4527, 0.1828, 0.0791, 0.0, 0.0],
    "port": [198.1251, 1.5669, 0.1502, 47.3258, 0.0, 0.0],
    "script": [86.25, 1.5354, 0.0, 0.0, 0.0, 0.0]
  } ;
  function memoryModel(task, f) {
    const c = MEMORY_MODEL[task];
    if (!c || !f) return null;
    return Math.round(c[0] + c[1] * (f.mib < 200 ? f.mib : 0) + c[2] * f.unpacked_mib + c[3] * f.largest_mib +
      c[4] * f.script_mib + c[5] * (f.kk ? f.mib : 0));
  }
  function memoryOf(task, path) {
    const f = picked.get(path);
    const bySize = f ? memoryFor(task, f.size / 1048576) : 0;
    const m = memoryModel(task, features.get(path));
    return m !== null && bySize ? Math.min(m, bySize) : bySize;
  }
  function memoryNeed(task, job) {
    const paths = [job.map].concat(Array.isArray(job.maps) ? job.maps : []).filter(p => picked.get(p));
    return paths.length ? Math.max(...paths.map(p => memoryOf(task, p))) : 0;
  }

  const MEMORY_SHOWN = [['fix', 'Fix map'], ['editor', 'Open in World Editor'], ['port', 'Port to Reforged']];
  function showMemory(path) {
    const view = document.getElementById('mapview');
    const old = document.getElementById('webMemory');
    if (old) old.remove();
    const f = picked.get(path);
    if (!view || !f) return;
    const needs = MEMORY_SHOWN.map(([t, label]) => [label, memoryOf(t, path)]);
    if (!needs.some(([, n]) => n >= MEMORY_BUDGET / 2)) return;
    const over = needs.some(([, n]) => n > MEMORY_BUDGET);
    const line = document.createElement('div');
    line.id = 'webMemory';
    line.className = 'muted';
    line.setAttribute('role', 'note');
    line.style.cssText = 'font-size: 12px; margin-top: 4px;' + (over ? ' color: var(--warn);' : '');
    const add = (text, tag) => { const e = document.createElement(tag || 'span'); e.textContent = text; line.appendChild(e); return e; };
    add('Memory in this browser:', 'b');
    needs.forEach(([label, n], i) => {
      add(i ? ' · ' : ' ');
      add(label);
      add(' ');
      add('about ' + n + ' MB');
    });
    if (over) {
      add('. ');
      add('A page gets about 2 GB in a browser: a job above that may stop. The desktop program has no such limit.');
    }
    const badges = document.getElementById('badges');
    if (badges && badges.parentNode) badges.parentNode.insertBefore(line, badges.nextSibling); else view.prepend(line);
  }

  async function askMemory(need) {
    const title = 'This may need about ' + need + ' MB of memory';
    const body = 'A page gets about 2 GB in a browser, so this will probably stop half way. The estimate is on the ' +
      'safe side: some maps need much less. The desktop program has no such limit.';
    if (typeof window.dialog === 'function') {
      const p = document.createElement('p');
      p.textContent = body;
      return window.dialog(title, p, [['Download the program', 'github'], ['Run anyway', 'run', true], ['Cancel', null]]);
    }
    return window.confirm(title + '. ' + body) ? 'run' : null;
  }

  async function startVisible(task, params) {
    const need = memoryNeed(task, Object.assign({}, params || {}));
    if (need > MEMORY_BUDGET && need <= MEMORY_HARD) {
      const choice = await askMemory(need);
      if (choice !== 'run') {
        if (choice === 'github' && CONFIG.repository) {
          window.open('https://github.com/' + CONFIG.repository + '/releases/latest', '_blank', 'noopener');
        }
        const id = 'job' + (++next);
        setTimeout(() => emit({ type: 'cancelled', job: id }), 0);
        return id;
      }
      return startJob(task, params, null, true);
    }
    return startJob(task, params, null);
  }

  function startJob(task, params, silent, allowed) {
    const id = 'job' + (++next);
    const key = params && params.quiet ? 'quiet' : 'main';
    const job = Object.assign({}, params || {}, { task, id });
    delete job.quiet;
    const need = memoryNeed(task, job);
    if (need > (allowed ? MEMORY_HARD : MEMORY_BUDGET)) {
      const ev = { type: 'error', job: id, message: 'This needs about ' + need + ' MB of memory; a page gets about ' +
        '2 GB in a browser and it would stop half way. The desktop program has no such limit (Download on GitHub).' };
      setTimeout(() => (silent ? silent.resolve(ev) : emit(ev)), 0);
      return id;
    }
    const outs = [job.file, job.folder, job.zip].filter(p => typeof p === 'string' && p.startsWith('/out/'));
    jobs.set(id, { key, outs, silent, task, map: job.map });
    const rec = worker(key);
    rec.ready.catch(e => {
      if (!jobs.has(id)) return;
      const ev = { type: 'error', job: id,
        message: rec.stale ? NEW_VERSION : 'The engine could not start in this browser: ' + e.message };
      jobs.delete(id);
      if (silent) silent.resolve(ev); else emit(ev);
    });
    rec.w.postMessage({ type: 'job', job });
    if (rec.boot) tellBoot(key, rec.boot, id);
    return id;
  }

  const api = {
    hello: async () => Object.assign({ version: CONFIG.version || '?', app: "Devo's Map Doctor", map: null,
      repository: CONFIG.repository || null, web: true }, { settings: Object.assign(loadSettings(), { recent: [] }) }),
    save_settings: async data => {
      try { localStorage.setItem(SETTINGS, JSON.stringify(Object.assign({}, data, { recent: [] }))); } catch (e) { }
      return true;
    },
    pick_map: () => choose(ACCEPT.map, '/maps', true),
    pick_file: kind => choose(ACCEPT[kind], kind === 'map' ? '/maps' : '/in', kind === 'map'),
    pick_save: async suggested => '/out/' + (suggested || 'file'),
    pick_folder: async () => '/out/extracted' + (++next),
    read_file: async path => {
      const f = picked.get(path);
      if (!f) return null;
      const b = new Uint8Array(await f.arrayBuffer());
      let s = '';
      for (let i = 0; i < b.length; i += 0x8000) s += String.fromCharCode.apply(null, b.subarray(i, i + 0x8000));
      return btoa(s);
    },
    write_text: async (path, text) => {
      saveBytes(new TextEncoder().encode(text), path.split('/').pop());
      return true;
    },
    open_folder: async path => { if (!path) return false; await download(path); return true; },
    open_url: async url => { if (/^https:\/\//.test(url)) window.open(url, '_blank', 'noopener'); return true; },
    report_problem: async (title, body) => {
      if (!CONFIG.repository) return false;
      const base = 'https://github.com/' + CONFIG.repository + '/issues/new?';
      const head = String(title || '').trim().slice(0, 200);
      const full = String(body || '');
      let text = full.slice(0, 6000);
      let cut = full.length > text.length;
      const urlFor = t => base + new URLSearchParams({ title: head, body: t });
      let url = urlFor(text);
      if (url.length > 7600) {
        cut = true;
        let lo = 0, hi = text.length;
        while (lo < hi) {
          const mid = Math.ceil((lo + hi) / 2);
          if (urlFor(text.slice(0, mid)).length <= 7600) lo = mid; else hi = mid - 1;
        }
        text = text.slice(0, lo);
        url = urlFor(text);
      }
      window.open(url, '_blank', 'noopener');
      return cut ? { cut: true } : true;
    },
    start: (task, params) => startVisible(task, params),
    cancel: async id => {
      const job = jobs.get(id);
      if (!job) return false;
      retire(job.key, id);
      return true;
    },
    busy: async () => jobs.size > 0,
    check_update: async () => {
      try {
        if (!('caches' in window)) return false;
        const kept = await caches.match('names.npz');
        const r = await fetch('names.npz', { method: 'HEAD' });
        if (!r.ok) return false;
        const size = Number(r.headers.get('content-length')) || 0;
        if (kept && (!size || (Number(kept.headers.get('content-length')) || size) === size)) return false;
        emit({ type: 'index', release: { index_size: size }, missing: !kept });
      } catch (e) { }
      return true;
    },
    install_update: async () => false,
    download_index: async () => {
      const recs = [worker('main'), worker('quiet')];
      const live = recs.filter(rec => !rec.stale);
      for (const rec of live.length ? live : recs.slice(0, 1)) rec.w.postMessage({ type: 'index', url: 'names.npz' });
      return true;
    },
  };

  window.pywebview = { api };

  window.doctorWeb = {
    sizeLimit: SIZE_LIMIT,
    tooBig,
    addPicked,
    run: (task, params, progress) => new Promise(resolve => startJob(task, params, { resolve, progress })),
    cancelAll: async () => { for (const id of [...jobs.keys()]) if (jobs.get(id).silent) await api.cancel(id); },
    read: path => fetchFile(path),
    remove: path => {
      const key = where.get(path) || 'main';
      where.delete(path);
      return request(key, { type: 'delete', path });
    },
    zip: (paths, name) => request('main', { type: 'zip', paths, name }),
    saveBytes,
  };

  const DROP = /\.(?:w3[xmn]|xw3x|xmpq|mix|asi|dll|mpq|w3mod)$/i;
  document.addEventListener('drop', e => {
    const files = e.dataTransfer && e.dataTransfer.files;
    if (!files || !files.length) return;
    const target = e.target;
    if (target && (target.tagName === 'INPUT' || target.tagName === 'TEXTAREA' ||
        (target.closest && target.closest('.overlay')))) return;
    e.preventDefault();
    const f = files[0];
    if (!DROP.test(f.name)) {
      say('Not a Warcraft III map or art package: choose a .w3x, .w3m, .w3n, .xw3x or a package.', { bad: true });
      return;
    }
    if (files.length > 1) say('Drop one map at a time. Use Several maps for a queue.');
    if (!tooBig(f)) emit({ type: 'dropped', path: addPicked(f, '/maps') });
  });

  function adapt() {
    const report = document.getElementById('btnReport');
    if (report && !document.getElementById('btnAbout')) {
      const about = document.createElement('a');
      about.className = 'btn ghost';
      about.id = 'btnAbout';
      about.href = 'about.html';
      about.textContent = 'About';
      report.parentNode.insertBefore(about, report);
    }
    for (const p of document.querySelectorAll('#welcome .drop p.faint')) {
      if (/next to it/.test(p.textContent)) {
        p.textContent = 'Your map never leaves your computer. Results come back as downloads; the original is never changed.';
      }
    }
    const ua = navigator.userAgent;
    const mobile = /Android|iPhone|iPad|iPod|Mobile/i.test(ua) ||
      (navigator.maxTouchPoints > 1 && /Macintosh/.test(ua));
    const safari = /Safari/.test(ua) && !/Chrome|Chromium|Edg|Firefox|FxiOS|CriOS/.test(ua);
    if (mobile || safari) {
      setTimeout(() => say('Best on Chrome, Edge or Firefox on a desktop: here big maps may be slow or fail.',
        { sticky: true }), 500);
    }
  }

  if ('serviceWorker' in navigator && /^https?:$/.test(location.protocol)) {
    const hadController = !!navigator.serviceWorker.controller;
    navigator.serviceWorker.addEventListener('controllerchange', () => {
      if (!hadController || newVersion) return;
      newVersion = true;
      const home = document.getElementById('welcome');
      if (!jobs.size && (!home || !home.classList.contains('hidden'))) {
        location.reload();
        return;
      }
      say(NEW_VERSION, { sticky: true, actions: [['Reload', () => location.reload()]] });
    });
    navigator.serviceWorker.register('sw.js').then(r => r.update()).catch(() => null);
  }
  worker('main');
  window.addEventListener('DOMContentLoaded', () => {
    adapt();
    window.dispatchEvent(new Event('pywebviewready'));
  });
})();
