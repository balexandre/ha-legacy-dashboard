/* Legacy Dashboard client. ES5 only: it has to run on iOS 9 Safari and
 * Android 4.4 WebView. No arrow functions, let/const, template strings,
 * Promise or fetch. The page works without this file (forms POST and the
 * server redirects back); this adds live refresh, the clock and relative times. */
(function () {
  'use strict';
  var body = document.body;
  var ver = body.getAttribute('data-ver');
  var rev = parseInt(body.getAttribute('data-rev'), 10) || 0;
  var dash = body.getAttribute('data-d');
  var view = body.getAttribute('data-v');
  var more = body.getAttribute('data-e') || '';
  var DAYS = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];
  var MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  var loading = false, again = false, lastSeen = new Date().getTime();

  function xhr(method, url, data, cb) {
    var x = new XMLHttpRequest();
    x.open(method, url, true);
    x.setRequestHeader('X-Requested-With', 'XMLHttpRequest');
    if (data) { x.setRequestHeader('Content-Type', 'application/x-www-form-urlencoded'); }
    x.onreadystatechange = function () {
      if (x.readyState === 4) { cb(x.status, x.responseText); }
    };
    x.send(data || null);
  }

  function parse(t) { try { return JSON.parse(t); } catch (e) { return null; } }
  function pad(n) { return n < 10 ? '0' + n : '' + n; }
  function hasClass(el, c) { return (' ' + el.className + ' ').indexOf(' ' + c + ' ') >= 0; }
  function addClass(el, c) { if (!hasClass(el, c)) { el.className += ' ' + c; } }
  function rmClass(el, c) { el.className = (' ' + el.className + ' ').replace(' ' + c + ' ', ' ').replace(/^\s+|\s+$/g, ''); }

  function setOffline(off) {
    var el = document.getElementById('offline');
    if (el) { if (off) { addClass(el, 'show'); } else { rmClass(el, 'show'); } }
  }

  /* ---- clock and relative times ---- */
  function relText(sec) {
    var s = Math.abs(sec), n, unit;
    if (s < 60) { return 'now'; }
    if (s >= 86400) { n = Math.floor(s / 86400); unit = 'day'; }
    else if (s >= 3600) { n = Math.floor(s / 3600); unit = 'hour'; }
    else { n = Math.round(s / 60); unit = 'minute'; }
    var w = n + ' ' + unit + (n === 1 ? '' : 's');
    return sec > 0 ? 'in ' + w : w + ' ago';
  }

  function tick() {
    var now = new Date(), i, els, el;
    els = document.querySelectorAll('[data-clock]');
    for (i = 0; i < els.length; i++) {
      el = els[i];
      var t = pad(now.getHours()) + ':' + pad(now.getMinutes());
      if (el.getAttribute('data-clock') === '1') { t += ':' + pad(now.getSeconds()); }
      if (el.textContent !== t) { el.textContent = t; }
    }
    els = document.querySelectorAll('[data-date]');
    for (i = 0; i < els.length; i++) {
      els[i].textContent = DAYS[now.getDay()] + ' ' + now.getDate() + ' ' + MONTHS[now.getMonth()];
    }
    els = document.querySelectorAll('.rt');
    for (i = 0; i < els.length; i++) {
      var ts = parseInt(els[i].getAttribute('data-t'), 10);
      if (ts) { els[i].textContent = relText(ts - now.getTime() / 1000); }
    }
  }

  /* ---- refresh: swap only the cards that changed ---- */
  function refresh() {
    if (loading) { again = true; return; }
    loading = true;
    xhr('GET', '/frag?d=' + encodeURIComponent(dash) + '&v=' + encodeURIComponent(view) + '&e=' + encodeURIComponent(more) + '&_=' + new Date().getTime(), null, function (status, text) {
      loading = false;
      var r = status === 200 ? parse(text) : null;
      if (r) {
        lastSeen = new Date().getTime();
        if (r.ver !== ver) { location.reload(); return; }
        rev = r.rev;
        setOffline(!r.ok);
        var active = document.activeElement;
        for (var id in r.cards) {
          if (!r.cards.hasOwnProperty(id)) { continue; }
          var el = document.getElementById(id);
          if (!el) { location.reload(); return; }
          var c = r.cards[id];
          if (el.getAttribute('data-h') === c.h) { continue; }
          if (active && active.tagName === 'INPUT' && el.contains(active)) { continue; }
          el.innerHTML = c.html;
          el.setAttribute('data-h', c.h);
          if (c.html) { rmClass(el, 'hidden'); } else { addClass(el, 'hidden'); }
        }
        tick();
      } else {
        setOffline(true);
      }
      if (again) { again = false; refresh(); }
    });
  }

  function onMessage(m) {
    if (!m) { return; }
    lastSeen = new Date().getTime();
    if (m.ver && m.ver !== ver) { location.reload(); return; }
    if (typeof m.ok === 'boolean') { setOffline(!m.ok); }
    if (m.rev !== rev) { refresh(); }
  }

  var es = null;
  function startEvents() {
    if (!window.EventSource) { return; }
    es = new EventSource('/events');
    es.onmessage = function (e) { onMessage(parse(e.data)); };
  }

  /* Poll as a fallback; also catches a stream that died silently. */
  function poll() {
    xhr('GET', '/rev?_=' + new Date().getTime(), null, function (status, text) {
      var m = status === 200 ? parse(text) : null;
      if (m) { onMessage(m); } else { setOffline(true); }
    });
  }

  /* ---- forms: post with XHR and refresh instead of a full page load ---- */
  function encodeForm(f) {
    var parts = [], els = f.elements;
    for (var i = 0; i < els.length; i++) {
      var e = els[i];
      if (e.name && (e.type === 'hidden' || e.type === 'text')) {
        parts.push(encodeURIComponent(e.name) + '=' + encodeURIComponent(e.value));
      }
    }
    return parts.join('&');
  }

  document.addEventListener('submit', function (ev) {
    var f = ev.target;
    if (!f || f.tagName !== 'FORM' || !hasClass(f, 'f')) { return; }
    ev.preventDefault();
    var msg = f.getAttribute('data-confirm');
    if (msg && !window.confirm(msg)) { return; }
    if (hasClass(f, 'busy')) { return; }
    addClass(f, 'busy');
    var input = f.querySelector('input[type=text]');
    xhr('POST', '/do', encodeForm(f), function (status) {
      rmClass(f, 'busy');
      if (status !== 200) { addClass(f, 'err'); setTimeout(function () { rmClass(f, 'err'); }, 1500); }
      if (input && status === 200) { input.value = ''; input.blur(); }
      refresh();
    });
  }, true);

  /* ---- links: stay in the page ----
   * In a home-screen web app (iOS "Add to Home Screen"), iOS opens plain links
   * in Safari instead of the app. Follow our own links by setting location. */
  document.addEventListener('click', function (ev) {
    if (ev.defaultPrevented || ev.button || ev.metaKey || ev.ctrlKey || ev.shiftKey) { return; }
    var a = ev.target;
    while (a && a.tagName !== 'A') { a = a.parentNode; }
    if (!a || a.getAttribute('target')) { return; }
    var href = a.getAttribute('href');
    if (!href || href.charAt(0) !== '/' || href.charAt(1) === '/') { return; }
    ev.preventDefault();
    location.href = href;
  }, false);

  tick();
  setInterval(tick, 1000);
  startEvents();
  setInterval(function () {
    var idle = new Date().getTime() - lastSeen;
    if (!es || idle > 60000) { poll(); }
    if (es && idle > 90000) { es.close(); startEvents(); }
  }, es ? 30000 : 5000);
  /* A full reload every 6 hours keeps old WebViews from leaking memory. */
  setTimeout(function () { location.reload(); }, 6 * 3600 * 1000);
})();
