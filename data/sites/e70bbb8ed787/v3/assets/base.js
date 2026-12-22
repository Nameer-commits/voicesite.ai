(function (w, d) {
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
