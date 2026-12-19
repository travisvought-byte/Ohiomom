// My list (added December 19, 2026): save listings as you go, then print them, text or email them to yourself, or
// share them. Benchmarked on findhelp.org, 211 and benefits finders, where a saved list is how people carry what they
// found to a phone call, a caseworker or the fridge door.
// The list is kept in this browser only (localStorage, key "ymt.list"). Nothing is sent anywhere by this script: Text
// and Email open the visitor's own apps with the list filled in, and only they choose whether to send it.
// It works on any page with listing cards (article.card with an h3), on Yoga Mom Talk and OhioMom alike, including
// cards that a page draws after it loads.
(function () {
  'use strict';
  if (window.ymtMyList) { return; }
  window.ymtMyList = true;
  var KEY = 'ymt.list';
  var MAX = 60;
  var es = /^es/i.test(document.documentElement.lang || '');
  var T = es ? {
    save: 'Guardar', saved: 'Guardado', list: 'Mi lista', open: 'Ver mi lista', n1: '1 guardado', nn: ' guardados',
    title: 'Mi lista', note: 'Se guarda solo en este navegador. No se envía nada a menos que usted lo envíe.',
    empty: 'Su lista está vacía. Toque Guardar en cualquier recurso para agregarlo aquí.',
    call: 'Llamar', web: 'Sitio web', remove: 'Quitar', print: 'Imprimir', share: 'Compartir', copy: 'Copiar la lista',
    text: 'Enviarme un texto', email: 'Enviarme un correo', clear: 'Borrar la lista', close: 'Cerrar',
    copied: 'Lista copiada.', nocopy: 'No se pudo copiar. Use Imprimir o Correo.', added: 'Guardado en Mi lista. ',
    gone: 'Quitado de Mi lista. ', cleared: 'Lista borrada.', head: 'Mi lista de ', more: 'Más ayuda: ',
    phone: 'Teléfono: ', saveOf: 'Guardar en Mi lista: ', from: 'Guardado de: ', confirm: '¿Borrar toda la lista?'
  } : {
    save: 'Save', saved: 'Saved', list: 'My list', open: 'Open my list', n1: '1 saved', nn: ' saved',
    title: 'My list', note: 'Kept in this browser only. Nothing is sent unless you send it.',
    empty: 'Your list is empty. Tap Save on any listing to keep it here.',
    call: 'Call', web: 'Website', remove: 'Remove', print: 'Print', share: 'Share', copy: 'Copy the list',
    text: 'Text it to me', email: 'Email it to me', clear: 'Clear the list', close: 'Close',
    copied: 'List copied.', nocopy: 'Copy did not work. Try Print or Email.', added: 'Saved to My list. ',
    gone: 'Removed from My list. ', cleared: 'List cleared.', head: 'My list from ', more: 'More help: ',
    phone: 'Phone: ', saveOf: 'Save to My list: ', from: 'Saved from: ', confirm: 'Clear your whole list?'
  };
  var host = location.hostname.replace(/^www\./, '') || 'yogamomtalk.com';
  var siteName = /ohio\//.test(location.pathname) ? 'OhioMom' : 'Yoga Mom Talk';
  var home = location.protocol + '//' + location.host + (/\/ohio\//.test(location.pathname) ? '/ohio/' : '/');

  function load() {
    try { var v = JSON.parse(localStorage.getItem(KEY) || '[]'); return Array.isArray(v) ? v : []; } catch (e) { return []; }
  }
  var items = load();
  var canStore = true;
  function store() {
    try { localStorage.setItem(KEY, JSON.stringify(items)); } catch (e) { canStore = false; }
  }
  function txt(el) { return el ? el.textContent.replace(/\s+/g, ' ').trim() : ''; }
  function el(tag, attrs, kids) {
    var n = document.createElement(tag);
    Object.keys(attrs || {}).forEach(function (k) {
      if (k === 'text') { n.textContent = attrs[k]; } else { n.setAttribute(k, attrs[k]); }
    });
    (kids || []).forEach(function (k) { if (k) { n.appendChild(typeof k === 'string' ? document.createTextNode(k) : k); } });
    return n;
  }

  // What a card says, read from its own markup.
  function read(card) {
    var name = txt(card.querySelector('h3'));
    var call = card.querySelector('.actions a[href^="tel:"]');
    var web = null;
    Array.prototype.some.call(card.querySelectorAll('.actions a[href]'), function (a) {
      if (/^https?:/i.test(a.getAttribute('href'))) { web = a; return true; }
      return false;
    });
    var phone = call ? txt(call).replace(/^(Call|Llamar|Llame al?)\s+/i, '') : '';
    var page = location.pathname + (card.id ? '#' + card.id : '');
    return {
      k: name + '|' + (web ? web.getAttribute('href') : '') + '|' + (call ? call.getAttribute('href') : ''),
      name: name,
      short: txt(card.querySelector('.short')),
      phone: phone,
      tel: call ? call.getAttribute('href') : '',
      url: web ? web.getAttribute('href') : '',
      page: page,
      where: document.title.split('|')[0].trim()
    };
  }
  function has(k) { return items.some(function (i) { return i.k === k; }); }

  // ---- the Save button on each card
  function sync(btn) {
    var on = has(btn.getAttribute('data-k'));
    btn.setAttribute('aria-pressed', on ? 'true' : 'false');
    btn.firstChild.textContent = (on ? '★ ' : '☆ ') + (on ? T.saved : T.save);
  }
  function enhance(root) {
    Array.prototype.forEach.call((root || document).querySelectorAll('article.card'), function (card) {
      if (card.closest('.ml-dialog, #ml-print') || card.querySelector('.ml-save')) { return; }
      var info = read(card);
      if (!info.name || (!info.url && !info.tel)) { return; }
      var acts = card.querySelector('.actions');
      if (!acts) { acts = el('p', { 'class': 'actions' }); card.appendChild(acts); }
      var btn = el('button', { type: 'button', 'class': 'btn ml-save', 'data-k': info.k, 'aria-pressed': 'false' },
        ['', el('span', { 'class': 'ml-sr', text: ': ' + info.name })]);
      btn.insertBefore(document.createTextNode(''), btn.firstChild);
      btn.addEventListener('click', function () {
        var now = read(card);
        if (has(now.k)) {
          items = items.filter(function (i) { return i.k !== now.k; });
          say(T.gone + count());
        } else {
          items.push(now);
          if (items.length > MAX) { items.shift(); }
          say(T.added + count());
        }
        store();
        refresh();
      });
      acts.appendChild(btn);
      sync(btn);
    });
  }
  function count() { return items.length === 1 ? T.n1 : items.length + T.nn; }

  // ---- the bar, the dialog and the status line
  var css = '.ml-save{cursor:pointer;font:inherit;font-weight:700;font-size:.95rem;min-height:2.6rem}' +
    '.ml-save[aria-pressed="true"]{background:#fff4d6;border-color:#8a5a00;color:#5c3d00}' +
    '.ml-bar{position:fixed;left:50%;bottom:.75rem;transform:translateX(-50%);z-index:40;display:flex;align-items:center;gap:.6rem;' +
    'max-width:calc(100% - 1.5rem);padding:.45rem .5rem .45rem 1rem;border-radius:2rem;background:#2b2140;color:#fff;' +
    'box-shadow:0 .3rem 1rem rgba(0,0,0,.25);font-weight:700}' +
    '.ml-bar button{min-height:2.6rem;padding:.35rem 1rem;border:0;border-radius:2rem;background:#ffcb52;color:#2b2140;font:inherit;font-weight:800;cursor:pointer}' +
    '.ml-bar button:focus-visible,.ml-dialog button:focus-visible,.ml-dialog a:focus-visible{outline:3px solid #b8264f;outline-offset:2px}' +
    '.ml-bar[hidden]{display:none}body.ml-has{padding-bottom:4.5rem}' +
    '.ml-sr{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}' +
    '.ml-dialog{width:min(40rem,calc(100% - 1.5rem));max-height:calc(100% - 2rem);border:0;border-radius:1.1rem;padding:0;color:#2b2140;background:#fff}' +
    '.ml-dialog::backdrop{background:rgba(43,33,64,.55)}' +
    '.ml-in{padding:1.1rem 1.2rem 1.3rem}' +
    '.ml-top{display:flex;justify-content:space-between;align-items:center;gap:1rem}' +
    '.ml-top h2{margin:0;font-size:1.4rem}' +
    '.ml-note{margin:.35rem 0 .9rem;color:#5b5270;font-size:.95rem}' +
    '.ml-items{list-style:none;margin:0;padding:0}' +
    '.ml-items li{border-top:1px solid #eadccf;padding:.75rem 0}' +
    '.ml-items b{display:block;font-size:1.05rem}.ml-items p{margin:.2rem 0 .45rem;color:#4a4160}' +
    '.ml-row{display:flex;flex-wrap:wrap;gap:.45rem;align-items:center}' +
    '.ml-dialog .ml-b{display:inline-flex;align-items:center;min-height:2.6rem;padding:.35rem .95rem;border:1.5px solid #0d6862;border-radius:2rem;' +
    'background:#fff;color:#0d6862;font:inherit;font-weight:700;font-size:.95rem;text-decoration:none;cursor:pointer}' +
    '.ml-dialog .ml-b.solid{background:#0d6862;color:#fff}.ml-dialog .ml-b.quiet{border-color:#c9bbb0;color:#4a4160;font-weight:600}' +
    '.ml-tools{margin-top:1rem;padding-top:.9rem;border-top:2px solid #2b2140}' +
    '.ml-say{min-height:1.4em;margin:.6rem 0 0;font-weight:700;color:#0d6862}' +
    '#ml-print{display:none}' +
    '@media print{body.ml-printing>*:not(#ml-print){display:none!important}body.ml-printing #ml-print{display:block!important;color:#000}' +
    '#ml-print h1{font-size:18pt;margin:0 0 6pt}#ml-print li{margin:0 0 10pt;break-inside:avoid}#ml-print p{margin:2pt 0}.ml-bar{display:none!important}}' +
    '@media (forced-colors:active){.ml-bar{border:2px solid CanvasText}}';
  document.head.appendChild(el('style', { text: css }));

  var live = el('p', { 'class': 'ml-sr', role: 'status', 'aria-live': 'polite' });
  var bar = el('div', { 'class': 'ml-bar', role: 'region', 'aria-label': T.list });
  var barText = el('span');
  var barBtn = el('button', { type: 'button', text: T.open });
  bar.appendChild(barText);
  bar.appendChild(barBtn);
  bar.hidden = true;
  var dlg = el('dialog', { 'class': 'ml-dialog', 'aria-labelledby': 'ml-title' });
  var printBox = el('section', { id: 'ml-print', 'aria-hidden': 'true' });
  var sayBox;
  var timer;
  function say(m) {
    live.textContent = m;
    if (sayBox) { sayBox.textContent = m; }
    clearTimeout(timer);
    timer = setTimeout(function () { live.textContent = ''; if (sayBox) { sayBox.textContent = ''; } }, 6000);
  }

  function plain() {
    var lines = [T.head + siteName, ''];
    items.forEach(function (i, n) {
      lines.push((n + 1) + '. ' + i.name);
      if (i.short) { lines.push('   ' + i.short); }
      if (i.phone) { lines.push('   ' + T.phone + i.phone); }
      if (i.url) { lines.push('   ' + i.url); }
      lines.push('');
    });
    lines.push(T.more + home);
    return lines.join('\n');
  }

  function draw() {
    dlg.textContent = '';
    var inner = el('div', { 'class': 'ml-in' });
    var close = el('button', { type: 'button', 'class': 'ml-b quiet', text: T.close });
    close.addEventListener('click', function () { shut(); });
    inner.appendChild(el('div', { 'class': 'ml-top' }, [el('h2', { id: 'ml-title', text: T.title + ' (' + items.length + ')' }), close]));
    inner.appendChild(el('p', { 'class': 'ml-note', text: T.note }));
    if (!items.length) {
      inner.appendChild(el('p', { text: T.empty }));
    } else {
      var ul = el('ul', { 'class': 'ml-items' });
      items.forEach(function (i) {
        var row = el('p', { 'class': 'ml-row' });
        if (i.tel) { row.appendChild(el('a', { 'class': 'ml-b solid', href: i.tel, text: T.call + ' ' + i.phone })); }
        if (i.url) { row.appendChild(el('a', { 'class': 'ml-b', href: i.url, rel: 'noopener', text: T.web })); }
        var rm = el('button', { type: 'button', 'class': 'ml-b quiet' }, [T.remove, el('span', { 'class': 'ml-sr', text: ': ' + i.name })]);
        rm.addEventListener('click', function () {
          items = items.filter(function (x) { return x.k !== i.k; });
          store(); refresh(); draw(); say(T.gone + count());
          var first = dlg.querySelector('.ml-items button, .ml-top button');
          if (first) { first.focus(); }
        });
        row.appendChild(rm);
        ul.appendChild(el('li', {}, [el('b', { text: i.name }), i.short ? el('p', { text: i.short }) : null,
          i.where ? el('p', { 'class': 'ml-note', text: T.from + i.where }) : null, row]));
      });
      inner.appendChild(ul);
      var tools = el('p', { 'class': 'ml-row ml-tools' });
      var pr = el('button', { type: 'button', 'class': 'ml-b solid', text: T.print });
      pr.addEventListener('click', printList);
      tools.appendChild(pr);
      var body = plain();
      tools.appendChild(el('a', { 'class': 'ml-b', href: 'sms:?&body=' + encodeURIComponent(body), text: T.text }));
      tools.appendChild(el('a', { 'class': 'ml-b', href: 'mailto:?subject=' + encodeURIComponent(T.head + siteName) + '&body=' + encodeURIComponent(body), text: T.email }));
      var sh = el('button', { type: 'button', 'class': 'ml-b', text: navigator.share ? T.share : T.copy });
      sh.addEventListener('click', function () {
        if (navigator.share) {
          navigator.share({ title: T.head + siteName, text: plain() }).catch(function () {});
        } else if (navigator.clipboard && window.isSecureContext) {
          navigator.clipboard.writeText(plain()).then(function () { say(T.copied); }, function () { say(T.nocopy); });
        } else { say(T.nocopy); }
      });
      tools.appendChild(sh);
      var cl = el('button', { type: 'button', 'class': 'ml-b quiet', text: T.clear });
      cl.addEventListener('click', function () {
        if (!window.confirm(T.confirm)) { return; }
        items = []; store(); refresh(); draw(); say(T.cleared);
        var c = dlg.querySelector('.ml-top button');
        if (c) { c.focus(); }
      });
      tools.appendChild(cl);
      inner.appendChild(tools);
    }
    sayBox = el('p', { 'class': 'ml-say', 'aria-hidden': 'true' });
    inner.appendChild(sayBox);
    dlg.appendChild(inner);
  }

  var opener = null;
  function openList() {
    opener = document.activeElement;
    draw();
    if (dlg.showModal) { dlg.showModal(); } else { dlg.setAttribute('open', ''); }
    var c = dlg.querySelector('.ml-top button');
    if (c) { c.focus(); }
  }
  function shut() {
    if (dlg.close) { dlg.close(); } else { dlg.removeAttribute('open'); }
  }
  dlg.addEventListener('close', function () { if (opener && opener.focus && document.contains(opener)) { opener.focus(); } });
  dlg.addEventListener('click', function (e) { if (e.target === dlg) { shut(); } });
  barBtn.addEventListener('click', openList);

  function printList() {
    printBox.textContent = '';
    printBox.appendChild(el('h1', { text: T.head + siteName }));
    var ol = el('ol');
    items.forEach(function (i) {
      ol.appendChild(el('li', {}, [el('b', { text: i.name }), i.short ? el('p', { text: i.short }) : null,
        i.phone ? el('p', { text: T.phone + i.phone }) : null, i.url ? el('p', { text: i.url }) : null]));
    });
    printBox.appendChild(ol);
    printBox.appendChild(el('p', { text: T.more + home }));
    shut();
    document.body.classList.add('ml-printing');
    var done = function () { document.body.classList.remove('ml-printing'); window.removeEventListener('afterprint', done); };
    window.addEventListener('afterprint', done);
    window.print();
    setTimeout(done, 1000);
  }

  function refresh() {
    Array.prototype.forEach.call(document.querySelectorAll('.ml-save'), sync);
    bar.hidden = !items.length;
    barText.textContent = '★ ' + T.list + ': ' + count();
    document.body.classList.toggle('ml-has', items.length > 0);
  }

  var started = false;
  function start() {
    if (started) { return; }
    started = true;
    document.body.appendChild(live);
    document.body.appendChild(bar);
    document.body.appendChild(dlg);
    document.body.appendChild(printBox);
    enhance(document);
    refresh();
    // Cards a page draws later (OhioMom's area lists) get their button too.
    if (window.MutationObserver) {
      var pending = false;
      new MutationObserver(function () {
        if (pending) { return; }
        pending = true;
        setTimeout(function () { pending = false; enhance(document); }, 60);
      }).observe(document.body, { childList: true, subtree: true });
    }
    window.addEventListener('storage', function (e) { if (e.key === KEY) { items = load(); refresh(); } });
    // A link to #my-list opens the list.
    var fromHash = function () { if (location.hash === '#my-list') { openList(); } };
    window.addEventListener('hashchange', fromHash);
    fromHash();
  }
  if (document.readyState === 'loading') { document.addEventListener('DOMContentLoaded', start); } else { start(); }
})();
