// The About page: the version and the repository link from config.js.
'use strict';
(() => {
  const c = window.DOCTOR_WEB || {};
  const version = document.getElementById('version');
  if (version) version.textContent = c.version ? 'v' + c.version : '';
  if (!c.repository) return;
  const base = 'https://github.com/' + c.repository;
  const links = {
    repoSource: base,
    repoReleases: base + '/releases/latest',
    repoIssues: base + '/issues/new',
    footReleases: base + '/releases/latest',
  };
  for (const [id, href] of Object.entries(links)) {
    const a = document.getElementById(id);
    if (a) a.href = href;
  }
  const p = document.getElementById('repo');
  if (!p) return;
  const a = document.createElement('a');
  a.href = base;
  a.textContent = 'github.com/' + c.repository;
  a.rel = 'noopener';
  a.target = '_blank';
  a.setAttribute('translate', 'no');
  p.textContent = 'Source and downloads: ';
  p.appendChild(a);
  p.appendChild(document.createTextNode('.'));
})();
