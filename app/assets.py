"""Prebuilt design kit added to EVERY generated site.

The model only has to write the site-specific parts, which (1) guarantees a polished, responsive,
accessible baseline and (2) saves a lot of output tokens on small rate limits.
"""

BASE_CSS = r""":root{
--font-body:"Inter",system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;--font-head:var(--font-body);
--bg:#f7f8fb;--surface:#fff;--surface-2:#eef1f6;--text:#161b26;--muted:#5d6678;--line:#e1e5ee;
--primary:#3b5bfd;--primary-ink:#fff;--accent:#ff6b4a;--ok:#18915c;--bad:#d63a3a;
--radius:14px;--radius-sm:9px;--maxw:1120px;
--shadow:0 1px 2px rgba(16,24,40,.06),0 10px 28px rgba(16,24,40,.10)}
*,*::before,*::after{box-sizing:border-box}
html{scroll-behavior:smooth;-webkit-text-size-adjust:100%}
body{margin:0;background:var(--bg);color:var(--text);font:16px/1.6 var(--font-body);-webkit-font-smoothing:antialiased}
img,svg,video{max-width:100%;display:block}
h1,h2,h3,h4{font-family:var(--font-head);line-height:1.15;margin:0 0 .5em;letter-spacing:-.02em}
h1{font-size:clamp(2.1rem,5.5vw,3.6rem)}h2{font-size:clamp(1.55rem,3.4vw,2.3rem)}h3{font-size:1.2rem}
p{margin:0 0 1em}a{color:var(--primary)}
:focus-visible{outline:3px solid var(--primary);outline-offset:2px;border-radius:4px}
.container{width:min(100% - 2rem,var(--maxw));margin-inline:auto}
.section{padding:clamp(2.5rem,7vw,5rem) 0}
.stack>*+*{margin-top:1rem}
.row{display:flex;gap:1rem;align-items:center;flex-wrap:wrap}.between{justify-content:space-between}
.center{text-align:center}.muted{color:var(--muted)}.hidden{display:none!important}
.grid{display:grid;gap:1.25rem;grid-template-columns:repeat(auto-fill,minmax(min(100%,240px),1fr))}
.grid-2{display:grid;gap:1.5rem;grid-template-columns:repeat(auto-fit,minmax(min(100%,420px),1fr))}
.sr-only{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}
.navbar{position:sticky;top:0;z-index:50;background:var(--surface);background:color-mix(in srgb,var(--surface) 88%,transparent);backdrop-filter:blur(10px);border-bottom:1px solid var(--line)}
.navbar .container{display:flex;align-items:center;gap:1rem;min-height:64px;position:relative}
.brand{font-weight:800;font-size:1.25rem;color:var(--text);text-decoration:none;letter-spacing:-.03em}
.nav-links{display:flex;gap:.25rem;margin-left:auto;align-items:center;flex-wrap:wrap}
.nav-links a{padding:.5rem .75rem;border-radius:var(--radius-sm);color:var(--text);text-decoration:none;font-weight:500}
.nav-links a:hover,.nav-links a[aria-current=page]{background:var(--surface-2)}
.nav-toggle{display:none;margin-left:auto}
@media(max-width:720px){.nav-toggle{display:inline-flex}.nav-links{display:none;position:absolute;left:0;right:0;top:100%;flex-direction:column;align-items:stretch;background:var(--surface);padding:.75rem 1rem;border-bottom:1px solid var(--line);margin:0}.nav-links.open{display:flex}}
.btn{display:inline-flex;align-items:center;justify-content:center;gap:.5rem;min-height:44px;padding:.65rem 1.25rem;border:1px solid var(--line);border-radius:999px;background:var(--surface);color:var(--text);font:inherit;font-weight:600;cursor:pointer;text-decoration:none;transition:transform .15s,box-shadow .15s,background .15s}
.btn:hover{transform:translateY(-1px);box-shadow:var(--shadow)}.btn:active{transform:none}
.btn-primary{background:var(--primary);border-color:var(--primary);color:var(--primary-ink)}
.btn-accent{background:var(--accent);border-color:var(--accent);color:#fff}
.btn-ghost{background:transparent}.btn-sm{min-height:36px;padding:.35rem .9rem;font-size:.9rem}.btn-block{width:100%}
.btn[disabled]{opacity:.5;cursor:not-allowed;transform:none;box-shadow:none}
.card{background:var(--surface);border:1px solid var(--line);border-radius:var(--radius);overflow:hidden;display:flex;flex-direction:column;transition:transform .2s,box-shadow .2s}
.card:hover{transform:translateY(-3px);box-shadow:var(--shadow)}
.card-body{padding:1rem 1.1rem;display:flex;flex-direction:column;gap:.4rem;flex:1}
.card img,.thumb{width:100%;aspect-ratio:4/3;object-fit:cover;background:var(--surface-2)}
.hero{padding:clamp(3rem,10vw,7rem) 0;background:radial-gradient(1100px 480px at 85% -10%,color-mix(in srgb,var(--primary) 20%,transparent),transparent),var(--bg)}
.hero p{font-size:1.15rem;color:var(--muted);max-width:60ch}
.badge{display:inline-block;padding:.2rem .65rem;border-radius:999px;background:var(--surface-2);font-size:.8rem;font-weight:600}
.badge-accent{background:color-mix(in srgb,var(--accent) 16%,transparent);color:var(--accent)}
.price{font-weight:800;font-size:1.15rem}
.panel{background:var(--surface);border:1px solid var(--line);border-radius:var(--radius);padding:1.25rem}
.field{display:flex;flex-direction:column;gap:.35rem;margin-bottom:1rem}.field label{font-weight:600;font-size:.9rem}
.input,.select,.textarea{width:100%;min-height:44px;padding:.65rem .9rem;border:1px solid var(--line);border-radius:var(--radius-sm);background:var(--surface);color:var(--text);font:inherit}
.textarea{min-height:120px;resize:vertical}
.input:focus,.select:focus,.textarea:focus{border-color:var(--primary);outline:3px solid color-mix(in srgb,var(--primary) 25%,transparent);outline-offset:0}
.table{width:100%;border-collapse:collapse}.table th,.table td{padding:.75rem;border-bottom:1px solid var(--line);text-align:left;vertical-align:middle}
.qty{display:inline-flex;align-items:center;border:1px solid var(--line);border-radius:999px;overflow:hidden}
.qty button{width:36px;height:36px;border:0;background:var(--surface-2);cursor:pointer;font-size:1.1rem;color:var(--text)}
.qty span{min-width:36px;text-align:center;font-weight:600}
.toast-wrap{position:fixed;right:1rem;bottom:1rem;display:flex;flex-direction:column;gap:.5rem;z-index:100}
.toast{background:var(--text);color:var(--bg);padding:.75rem 1rem;border-radius:var(--radius-sm);box-shadow:var(--shadow);animation:pop .25s ease}
.modal{position:fixed;inset:0;display:none;place-items:center;background:rgba(10,14,25,.55);z-index:90;padding:1rem}
.modal.is-open{display:grid}.modal>.panel{width:min(100%,460px);max-height:90vh;overflow:auto}
.footer{border-top:1px solid var(--line);padding:2rem 0;color:var(--muted);font-size:.95rem;background:var(--surface)}
.js [data-reveal]{opacity:0;transform:translateY(14px);transition:opacity .5s,transform .5s}
.js [data-reveal].in{opacity:1;transform:none}
@keyframes pop{from{opacity:0;transform:translateY(8px)}}
@media(prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important;scroll-behavior:auto!important}.js [data-reveal]{opacity:1;transform:none}}
/* professional sections */
.nav-links a.btn-primary,.nav-links a.btn-primary:hover{background:var(--primary);color:var(--primary-ink)}
h1,h2{letter-spacing:-.035em;text-wrap:balance}h2{margin-bottom:.4em}
.btn{border-radius:var(--radius-sm)}.btn:hover{transform:none}.card:hover{transform:none}
.section{padding:clamp(3.5rem,8vw,6.5rem) 0}.section-alt{background:var(--surface-2)}
.section-head{max-width:620px;margin-bottom:2.75rem}.section-head p{color:var(--muted);font-size:1.08rem}
.hero{background:var(--surface-2)}.hero h1{font-size:clamp(2.5rem,6vw,4.3rem);line-height:1.05}
.split{display:grid;gap:clamp(2rem,6vw,5rem);grid-template-columns:repeat(auto-fit,minmax(min(100%,380px),1fr));align-items:center}
.hero-panel{background:var(--surface);border:1px solid var(--line);border-radius:var(--radius);box-shadow:var(--shadow);padding:clamp(1.5rem,3vw,2.25rem)}
.list{list-style:none;margin:0;padding:0}.list li{display:flex;justify-content:space-between;gap:1rem;padding:1rem 0;border-bottom:1px solid var(--line)}.list li:last-child{border:0}
.features{display:grid;gap:2.5rem 2rem;grid-template-columns:repeat(auto-fit,minmax(min(100%,280px),1fr))}
.feature{border-top:2px solid var(--text);padding-top:1.1rem}.feature p{color:var(--muted)}
.faq{max-width:760px}.faq details{border-bottom:1px solid var(--line);padding:1.1rem 0}.faq summary{cursor:pointer;font-weight:600;font-size:1.08rem}.faq details p{margin:.7rem 0 0;color:var(--muted)}
.cta{background:var(--primary);color:var(--primary-ink)}.cta .btn{background:var(--primary-ink);color:var(--primary);border:0}
.footer{background:var(--text);color:var(--bg);border:0;padding:3.5rem 0 2rem}.footer a{color:inherit;display:block;text-decoration:none;opacity:.8;padding:.2rem 0}
"""

BASE_JS = r"""(function (w, d) {
  d.documentElement.classList.add('js');
  var $ = function (s, r) { return (r || d).querySelector(s); };
  var $$ = function (s, r) { return Array.prototype.slice.call((r || d).querySelectorAll(s)); };
  var esc = function (s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); };
  var money = function (n, cur) { try { return new Intl.NumberFormat(undefined, { style: 'currency', currency: cur || 'USD' }).format(n); } catch (e) { return '$' + Number(n).toFixed(2); } };
  var mem = {};
  var store = {
    get: function (k, f) { try { var v = localStorage.getItem(k); if (v !== null) return JSON.parse(v); } catch (e) {} return k in mem ? mem[k] : (f === undefined ? null : f); },
    set: function (k, v) { mem[k] = v; try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) {} return v; },
    del: function (k) { delete mem[k]; try { localStorage.removeItem(k); } catch (e) {} }
  };
  function toast(msg, ms) {
    var box = $('.toast-wrap');
    if (!box) { box = d.createElement('div'); box.className = 'toast-wrap'; box.setAttribute('role', 'status'); d.body.appendChild(box); }
    var t = d.createElement('div'); t.className = 'toast'; t.textContent = msg; box.appendChild(t);
    setTimeout(function () { t.remove(); }, ms || 2600);
  }
  var modal = {
    open: function (id) { var m = typeof id === 'string' ? d.getElementById(id) : id; if (m) { m.classList.add('is-open'); var f = $('input,button,select,textarea', m); if (f) f.focus(); } },
    close: function (id) { var m = id ? (typeof id === 'string' ? d.getElementById(id) : id) : $('.modal.is-open'); if (m) m.classList.remove('is-open'); }
  };
  function art(seed, label) {
    var h = 0, s = String(seed); for (var i = 0; i < s.length; i++) h = (h * 31 + s.charCodeAt(i)) >>> 0;
    var a = h % 360, b = (a + 50) % 360;
    var svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 300"><defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="hsl(' + a + ' 75% 62%)"/><stop offset="1" stop-color="hsl(' + b + ' 70% 48%)"/></linearGradient></defs><rect width="400" height="300" fill="url(#g)"/><text x="200" y="185" font-size="120" text-anchor="middle">' + esc(label || '') + '</text></svg>';
    return 'data:image/svg+xml,' + encodeURIComponent(svg);
  }
  function reveal() {
    var els = $$('[data-reveal]:not(.in)');
    if (!('IntersectionObserver' in w)) { els.forEach(function (e) { e.classList.add('in'); }); return; }
    var io = new IntersectionObserver(function (es) { es.forEach(function (e) { if (e.isIntersecting) { e.target.classList.add('in'); io.unobserve(e.target); } }); }, { threshold: 0.12 });
    els.forEach(function (e) { io.observe(e); });
  }
  function matchRoute(routes, path) {
    if (routes[path]) return [routes[path], {}];
    for (var key in routes) {
      if (key.indexOf(':') < 0) continue;
      var names = [], re = new RegExp('^' + key.replace(/:[A-Za-z_]+/g, function (m) { names.push(m.slice(1)); return '([^/]+)'; }) + '$');
      var m = re.exec(path);
      if (m) { var p = {}; names.forEach(function (n, i) { p[n] = decodeURIComponent(m[i + 1]); }); return [routes[key], p]; }
    }
    return [routes['*'], {}];
  }
  function route(routes, outlet) {
    var out = typeof outlet === 'string' ? $(outlet) : outlet;
    function go() {
      var parts = (location.hash || '#/').split('?'), path = parts[0], q = new URLSearchParams(parts.slice(1).join('?'));
      var hit = matchRoute(routes, path), fn = hit[0], params = hit[1];
      if (fn) {
        out.innerHTML = '';
        var r = fn(Object.assign({}, Object.fromEntries(q), params));
        if (typeof r === 'string') out.innerHTML = r; else if (r instanceof Node) out.appendChild(r);
      }
      $$('[data-route]').forEach(function (a) { if (a.getAttribute('href') === path) a.setAttribute('aria-current', 'page'); else a.removeAttribute('aria-current'); });
      w.scrollTo(0, 0); reveal();
    }
    w.addEventListener('hashchange', go); go();
  }
  d.addEventListener('click', function (e) {
    var t = e.target.closest('[data-nav-toggle]');
    if (t) { var nav = t.closest('.navbar'); var links = nav && $('.nav-links', nav); if (links) links.classList.toggle('open'); }
    if (e.target.classList && e.target.classList.contains('modal')) modal.close(e.target);
    var c = e.target.closest('[data-close]'); if (c) modal.close(c.closest('.modal'));
    if (e.target.closest('.nav-links a')) { var l = $('.nav-links.open'); if (l) l.classList.remove('open'); }
  });
  d.addEventListener('keydown', function (e) { if (e.key === 'Escape') modal.close(); });
  d.addEventListener('DOMContentLoaded', reveal);
  Object.assign(w, { $: $, $$: $$, esc: esc, money: money, store: store, toast: toast, modal: modal, art: art, route: route, reveal: reveal });
})(window, document);
"""

BASE_DOC = """PREBUILT KIT (added to every site automatically; never write or edit these files):
Include in <head>/<body>: <link rel="stylesheet" href="assets/base.css"> and <script src="assets/base.js"></script> (before your own script).
CSS variables to override in your own :root{} to give the site its identity: --bg --surface --surface-2 --text --muted --line --primary --primary-ink --accent --radius --font-head --font-body.
Classes: container section hero grid grid-2 row between stack center muted hidden | card card-body thumb badge badge-accent price panel |
navbar (.container > a.brand + nav.nav-links > a[data-route] + button.btn.nav-toggle[data-nav-toggle]) | btn btn-primary btn-accent btn-ghost btn-sm btn-block |
field(label+.input/.select/.textarea) table qty(button,span,button) | modal(.is-open; child .panel; [data-close]) footer | data-reveal on blocks = scroll-in animation.
JS globals: $ $$ esc(str) money(n) store.get/set/del(key,val) toast(msg) modal.open/close(id) art(seed,emoji)->image data URI for <img src> route({"#/":fn,"#/item/:id":fn,"*":fn},"#app") where fn(params) returns an HTML string."""

BASE_FILES = {"assets/base.css": BASE_CSS, "assets/base.js": BASE_JS}


def with_base(files: dict[str, str]) -> dict[str, str]:
    """Adds the design kit to a site's files (what gets saved and deployed)."""
    return {**files, **BASE_FILES}


def strip_base(files: dict[str, str]) -> dict[str, str]:
    """Removes the kit so the model never sees or pays tokens for it."""
    return {k: v for k, v in files.items() if k not in BASE_FILES}

SKELETON = """PAGE STRUCTURE (use these prebuilt classes; write almost no CSS beyond :root):
header.navbar > .container > a.brand + button.btn.nav-toggle[data-nav-toggle] + nav.nav-links (last link a.btn.btn-primary)
section.hero > .container.split > [div: h1, p, .row with 2 buttons] + div.hero-panel (real content: ul.list of top services with prices or hours, or a short form)
section.section > .container > div.section-head(h2,p) + div.features > 3-6 div.feature(h3,p)
section.section.section-alt > .container.split (about or process)
section.section > .container > div.section-head + div.faq > details(summary,p)
section.section.cta > .container.row.between > h2 + a.btn
footer.footer > .container.grid (brand and summary, links, contact) then copyright
Headlines state what the business does and for whom, under 9 words. Palette: near-white --bg, very light --surface-2,
near-black --text, one deep saturated --primary with white --primary-ink (contrast 4.5:1 or better)."""
