/* AI engineering portfolio Guide pages. Read-only: every value comes from data/guide.json, which
   scripts/guide_pages.py generates from the repository. States: loading (skeleton), error (+retry),
   empty (no packages in the data file), populated. Nothing is ever sent anywhere. */
(function () {
  'use strict';
  var DATA = 'data/guide.json';
  var $ = function (s) { return document.querySelector(s); };
  var esc = function (s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); };
  var GHOST = '<span class="ghost-val">— · not wired</span>';
  var known = function (v) { return !(v == null || v === ''); };
  var fmt = function (v) { return typeof v === 'number' ? v.toLocaleString('en-US') : String(v); };
  var val = function (v) { return known(v) ? esc(fmt(v)) : GHOST; };
  var txt = function (v) { return known(v) ? fmt(v) : '—'; };

  function getJSON(url) {
    return fetch(url, { headers: { Accept: 'application/json' }, cache: 'no-store' }).then(function (r) {
      if (!r.ok) throw new Error(url + ' answered ' + r.status);
      return r.json();
    });
  }
  function setState(s) { $('#main').setAttribute('data-view-state', s); }
  function loading(label) {
    setState('loading');
    $('#main').setAttribute('aria-busy', 'true');
    $('#live').textContent = 'Loading ' + label + '…';
    $('#data').innerHTML = '<div class="state" data-state="loading"><p class="eyebrow">Loading ' + esc(label) + '</p><div class="skel" aria-hidden="true"></div></div>';
  }
  function failed(err, retry) {
    setState('error');
    $('#main').removeAttribute('aria-busy');
    $('#live').textContent = 'Could not load. ' + err.message;
    $('#data').innerHTML = '<div class="state notice" data-state="error" role="alert"><div><p class="eyebrow">Error</p><p style="margin:4px 0 0">The data file did not load: <code>' + esc(err.message) + '</code>. Rebuild with <code>python3 scripts/build_site.py</code>, then retry.</p></div><button type="button" class="cta" id="retry">Retry</button></div>';
    $('#retry').addEventListener('click', retry);
    $('#retry').focus();
  }
  function done(html, label) {
    setState('populated');
    $('#main').removeAttribute('aria-busy');
    $('#data').innerHTML = html;
    $('#live').textContent = label;
  }
  function empty(title, body) {
    setState('empty');
    $('#main').removeAttribute('aria-busy');
    $('#data').innerHTML = '<div class="state notice ghostbox" data-state="empty"><div><p class="eyebrow">Empty</p><h3 style="margin-top:4px">' + esc(title) + '</h3><p style="margin:8px 0 0">' + body + '</p></div></div>';
    $('#live').textContent = title;
  }
  function isEmpty(d) { return !d || !d.packages || !d.packages.length; }
  var EMPTY_BODY = '<code>data/guide.json</code> lists no packages. Run <code>python3 scripts/build_site.py</code> from the repository root to regenerate it.';

  function legend(items) {
    return '<ul class="legend">' + items.map(function (s) {
      return '<li><a href="' + esc(s.href) + '" class="' + (s.focus ? 'focus' : '') + '"><span class="tg">' + esc(s.tag) + '</span><span><span class="nm">' + esc(s.name) + '</span><span class="tm">' + (s.ghost ? '— · not wired' : esc(s.value)) + '</span></span></a></li>';
    }).join('') + '</ul>';
  }
  function table(caption, head, rows) {
    return '<div class="tbl-wrap"><table><caption class="sr">' + esc(caption) + '</caption><thead><tr>' + head.map(function (h) { return '<th scope="col">' + esc(h) + '</th>'; }).join('') + '</tr></thead><tbody>' + rows.join('') + '</tbody></table></div>';
  }
  function stats(items) {
    return '<ul class="stats">' + items.map(function (x) { return '<li><span class="n">' + val(x[0]) + '</span><span class="k">' + esc(x[1]) + '</span></li>'; }).join('') + '</ul>';
  }
  /* Hide SVG labels only when the figure is drawn so small that 14-unit text would fall under 9px. */
  function guardLabels() {
    var svg = $('#fig svg');
    if (!svg) return;
    var vb = svg.viewBox && svg.viewBox.baseVal, w = svg.getBoundingClientRect().width;
    if (vb && vb.width) svg.classList.toggle('lo-res', (w / vb.width) * 14 < 9);
  }

  /* ---------- FIG. 1: the repository as a scale model ---------- */
  function hero(d) {
    var s = d.summary || {};
    var bench = known(s.packages_bench_passed) ? s.packages_bench_passed + '/' + s.packages + ' bench pass' : '— bench';
    var st = [
      { tag: '01', variant: 'sheets', name: 'Posting corpus', value: txt(s.postings) + ' postings · ' + txt(s.companies) + ' companies', ghost: !known(s.postings), href: '../themes.html' },
      { tag: '02', variant: 'building', name: 'Chapters', value: txt(s.chapters) + ' chapters', ghost: !known(s.chapters), href: '../chapter-01.html' },
      { tag: '03', variant: 'flask', name: 'Broken-system labs', value: txt(s.labs) + ' labs', ghost: !known(s.labs), href: '../lab-studio.html' },
      { tag: '04', variant: 'pack', name: 'Packages', value: txt(s.packages) + ' packages · ' + bench, focus: true, href: 'packages.html' },
      { tag: '05', variant: 'container', name: 'Products', value: txt(s.products) + ' products', ghost: !known(s.products), href: '../products.html' },
      { tag: '06', variant: 'pipes', name: 'Control plane', value: txt(s.hops) + ' hops', ghost: !known(s.hops), href: '../control-plane.html' },
      { tag: '07', variant: 'gate', name: 'Signed receipts', value: txt(s.receipts_verified) + '/' + txt(s.receipts_total) + ' verified', ghost: !known(s.receipts_total), href: 'evidence.html#receipts' },
      { tag: '08', variant: 'dish', name: 'Live API', value: known(s.live_api) ? s.live_api : '', ghost: !known(s.live_api), href: '../api-docs.html' }
    ];
    var floor = Guide.floor({
      cols: 4, rows: [st.slice(0, 4), st.slice(4)], G: 96, padTop: 24, padR: 16, extraR: 210,
      alt: 'Scale model of the repository: eight stations from the posting corpus to the live API. The packages station is drawn in rust; the live API is a dashed ghost because the static build has no server.',
      leaders: [
        { n: '04', label: 'PACKAGES', value: txt(s.packages) + ' · ' + bench, x: 72, y: 30, z: 40, dx: 46, dy: -40, len: 18 },
        { n: '', label: 'TESTS', value: txt(s.package_test_functions) + ' test functions', x: 72, y: 40, z: 10, dx: 50, dy: 30, len: 18 }
      ]
    });
    var tbw = Math.max(280, Math.min(440, ($('#tb').getBoundingClientRect().width || 440)));
    var tb = Guide.svg('titleblock', { dwg: 'AIJ-Guide-01', rev: 'A', scale: 'NTS', status: s.receipts_total ? s.receipts_verified + '/' + s.receipts_total + ' RCPT' : '—', w: tbw }).replace(/font-size="12"/g, 'font-size="13"');
    return { svg: floor, tb: tb, legend: legend(st), s: s };
  }

  var pages = {
    home: function run() {
      loading('the scale model');
      getJSON(DATA).then(function (d) {
        if (isEmpty(d)) { $('#fig').innerHTML = '<div class="skel" aria-hidden="true"></div>'; $('#cap').textContent = 'FIG. 1 — nothing to draw: the data file lists no packages.'; return empty('No packages in the data file', EMPTY_BODY); }
        var h = hero(d), s = h.s;
        $('#fig').innerHTML = h.svg;
        $('#tb').innerHTML = h.tb;
        $('#legend').innerHTML = h.legend;
        guardLabels();
        $('#cap').textContent = 'FIG. 1 — The repository as a scale model, read from data/guide.json. Dashed hatched stations are not wired in this static build. Rust: the ' + txt(s.packages) + ' packages, ' + txt(s.packages_bench_passed) + ' passing their benchmark.';
        $('#herostat').innerHTML = '<span class="pill">' + val(s.receipts_verified) + '/' + val(s.receipts_total) + ' receipts verified</span> <span class="pill focus">' + val(s.packages) + ' packages</span>';
        var layers = (d.layers || []).map(function (l) { return '<tr><td>' + val(l.name) + '</td><td class="n">' + val(l.healthy) + '/' + val(l.total) + '</td><td><span class="pill">' + val(l.status) + '</span></td></tr>'; });
        done('<section class="sec" style="padding-top:24px" aria-labelledby="sh"><p class="eyebrow">Counts · read from the tree</p><h2 id="sh">What the floor <em>is made of</em></h2><div style="margin-top:24px">' +
          stats([[s.postings, 'unique postings'], [s.companies, 'companies'], [s.packages, 'packages'], [s.package_test_functions, 'package test functions'], [s.package_src_loc, 'package source lines'], [s.packages_with_runtime_deps, 'packages with runtime deps'], [s.hops, 'control-plane hops'], [s.live_api, 'live API in this build']]) +
          '</div></section><section class="sec" style="padding-top:0" aria-labelledby="lh"><div class="dk-band"><p class="eyebrow">Command center · experiments/results/command_center_snapshot.json</p><h2 id="lh">Five layers, <em>' + val(s.layers_healthy) + ' healthy</em></h2><p class="lead">Merkle root <code style="color:#fbf8f2">' + val(s.merkle_root) + '</code></p></div><div style="margin-top:24px">' +
          (layers.length ? table('Command center layers', ['Layer', 'Receipts', 'Status'], layers) : GHOST) + '</div></section>', 'Loaded the scale model.');
      }, function (e) { failed(e, run); });
    },
    packages: function run() {
      loading('the package list');
      getJSON(DATA).then(function (d) {
        if (isEmpty(d)) return empty('No packages in the data file', EMPTY_BODY);
        var p = d.packages, s = d.summary || {};
        var chapters = Array.from(new Set(p.map(function (x) { return x.chapter; }).filter(known))).sort(function (a, b) { return a - b; });
        var html = '<section class="sec" style="padding-top:24px" aria-labelledby="ph"><h2 id="ph" class="sr">Package table</h2>' +
          stats([[s.packages, 'packages'], [s.packages_bench_passed, 'benchmarks passing'], [s.package_test_functions, 'test functions'], [s.packages_with_runtime_deps, 'runtime dependencies']]) +
          '<div class="filters" role="search"><label>Filter by name or text<input id="q" type="search" autocomplete="off"></label><label>Chapter<select id="ch"><option value="">All</option>' + chapters.map(function (c) { return '<option value="' + c + '">Chapter ' + c + '</option>'; }).join('') + '</select></label><p class="cap" id="count" style="margin:0 0 12px"></p></div><p class="cap" style="margin:0 0 12px">Filtering happens in this page; nothing sent.</p><div id="ptable"></div></section>';
        done(html, 'Loaded ' + p.length + ' packages.');
        function draw() {
          var q = ($('#q').value || '').toLowerCase(), ch = $('#ch').value;
          var rows = p.filter(function (x) { return (!ch || String(x.chapter) === ch) && (!q || (x.slug + ' ' + (x.description || '') + ' ' + (x.profile || '')).toLowerCase().indexOf(q) >= 0); });
          $('#count').textContent = rows.length + ' of ' + p.length + ' shown';
          $('#ptable').innerHTML = rows.length ? table('Packages', ['Package', 'What it does', 'Ch.', 'Tests', 'Bench'], rows.map(function (x) {
            return '<tr id="pkg-' + esc(x.slug) + '"><td><code>' + val(x.name) + '</code><br><span class="cap">v' + val(x.version) + ' · py' + val(x.requires_python) + ' · ' + val(x.src_loc) + ' lines</span></td><td>' + val(x.description) + '</td><td class="n">' + val(x.chapter) + '</td><td class="n">' + val(x.test_functions) + '</td><td>' + (x.bench_passed == null ? GHOST : '<span class="pill">' + (x.bench_passed ? 'pass' : 'fail') + '</span><br><span class="cap">' + val(x.bench_elapsed_ms) + ' ms</span>') + '</td></tr>';
          })) : '<div class="state notice ghostbox"><p style="margin:0">No package matches that filter.</p></div>';
        }
        $('#q').addEventListener('input', draw);
        $('#ch').addEventListener('change', draw);
        draw();
      }, function (e) { failed(e, run); });
    },
    evidence: function run() {
      loading('the evidence');
      getJSON(DATA).then(function (d) {
        if (isEmpty(d)) return empty('No packages in the data file', EMPTY_BODY);
        var s = d.summary || {}, cs = d.catches || [];
        var catches = cs.map(function (c) {
          return '<article class="catch' + (c.focus ? ' focus' : '') + '" id="' + esc(c.id) + '"><p class="eyebrow">' + esc(c.verdict) + '</p><h3>' + esc(c.title) + '</h3><div class="vs"><div><p class="eyebrow">Claim · file:line</p><p class="n">' + esc(c.claim.value) + '</p><p class="path">' + esc(c.claim.file) + ':' + esc(c.claim.line) + '</p></div><div><p class="eyebrow">Tree says</p><p class="n code">' + esc(c.code.value) + '</p><p class="path">' + esc(c.code.unit) + '</p></div></div><blockquote>' + esc(c.claim.text) + '</blockquote><p class="cap">' + esc(c.code.how) + '</p></article>';
        }).join('') || '<div class="state notice ghostbox"><p style="margin:0">No checks matched; the quoted lines may have changed.</p></div>';
        var fixed = (d.corrected || []).map(function (c) {
          return '<li id="' + esc(c.id) + '-fixed" style="display:flex;gap:10px;align-items:baseline;padding:4px 0"><span class="tg">OK</span><span><span class="nm">' + esc(c.title) + '</span><span class="tm">' + esc(c.file) + ':' + esc(c.line) + ' · now matches the tree</span></span></li>';
        }).join('');
        var rec = (d.receipts || []).map(function (r) {
          return '<tr><td>' + (r.page ? '<a href="../' + esc(r.page) + '">' + val(r.title) + '</a>' : val(r.title)) + '<br><code>' + val(r.path) + '</code></td><td>' + val(r.layer) + '</td><td class="n">' + val(r.bytes) + '</td><td>' + (r.verified == null ? GHOST : '<span class="pill">' + (r.verified ? 'verified' : 'failed') + '</span>') + '</td></tr>';
        });
        done('<section class="sec" style="padding-top:24px" aria-labelledby="ch"><p class="eyebrow">Honesty checks · ' + cs.length + ' still open · ' + (d.corrected || []).length + ' corrected</p><h2 id="ch">Claim <em>against</em> tree</h2><p class="lead">Each claim is quoted with its file and line; the comparison is recomputed every build.</p><div class="grid" style="margin-top:24px">' + catches + '</div>' + (fixed ? '<h3 style="margin-top:32px">Corrected</h3><ul class="legend" style="margin-top:12px">' + fixed + '</ul>' : '') + '</section>' +
          '<section class="sec" id="receipts" style="padding-top:0" aria-labelledby="rh"><p class="eyebrow">Command center snapshot</p><h2 id="rh">' + val(s.receipts_verified) + ' of ' + val(s.receipts_total) + ' receipts <em>verified</em></h2><p class="lead">From <code>experiments/results/command_center_snapshot.json</code>. Counted in the tree: ' + val(s.package_test_functions) + ' package test functions, ' + val(s.repo_test_functions) + ' in <code>tests/</code>. Benchmarks collected ' + val(s.bench_collected_at) + '.</p><div style="margin-top:24px">' +
          (rec.length ? table('Receipts', ['Receipt', 'Layer', 'Bytes', 'Status'], rec) : GHOST) + '</div></section>', 'Loaded ' + cs.length + ' checks.');
      }, function (e) { failed(e, run); });
    }
  };

  var mb = $('.menu-btn'), nav = $('#nav');
  if (mb) mb.addEventListener('click', function () { var o = nav.classList.toggle('open'); mb.setAttribute('aria-expanded', String(o)); });
  window.addEventListener('resize', guardLabels);
  var page = document.body.getAttribute('data-page');
  if (pages[page]) pages[page]();
})();
