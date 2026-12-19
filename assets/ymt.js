// Yoga Mom Talk: small helpers. No network requests, no tracking. (My list, below, keeps saved listings in this browser only.)
(function () {
  'use strict';
  // "Leave this site": replace this page in history so Back does not return to it. It is only on pages with a safety
  // need (Get help now), and shows only while that need is open: chosen, found by a search, or linked to.
  document.querySelectorAll('[data-exit]').forEach(function (el) {
    el.addEventListener('click', function (e) {
      e.preventDefault();
      window.location.replace(el.getAttribute('href'));
    });
    var ids = (el.getAttribute('data-exit-with') || '').split(' ').filter(Boolean);
    if (!ids.length) { return; }
    var rows = ids.map(function (id) { return document.getElementById(id); }).filter(Boolean);
    function sync() {
      el.hidden = !rows.some(function (row) { return row.open && !row.hidden; });
    }
    rows.forEach(function (row) { row.addEventListener('toggle', sync); });
    sync();
  });
  // "I'm…" dropdown: it opens and works with no script; this only closes it on Escape, on a click outside it, or when
  // the keyboard moves on past it.
  document.querySelectorAll('[data-dropdown]').forEach(function (box) {
    var head = box.querySelector('summary');
    box.addEventListener('keydown', function (e) {
      if (e.key === 'Escape' && box.open) { box.open = false; head.focus(); }
    });
    box.addEventListener('focusout', function (e) {
      if (box.open && e.relatedTarget && !box.contains(e.relatedTarget)) { box.open = false; }
    });
    document.addEventListener('click', function (e) {
      if (box.open && !box.contains(e.target)) { box.open = false; }
    });
  });
  // State picker: jump straight to the chosen state's page.
  document.querySelectorAll('[data-state-pick]').forEach(function (sel) {
    sel.addEventListener('change', function () {
      if (sel.value) { window.location.href = sel.value; }
    });
  });

  // The front page's two quick boxes. Search opens the help page with the word after the #, and the ZIP box opens
  // county.html with the ZIP code after the # (assets/county.js looks it up there). The part after # is never sent.
  var quick = document.querySelector('[data-quickfind]');
  if (quick) {
    var qbox = document.getElementById('homeq');
    var zbox = document.getElementById('homezip');
    var zmsg = document.getElementById('homezipmsg');
    var go = {
      search: function () {
        var v = qbox.value.trim();
        window.location.href = 'help.html' + (v ? '#q=' + encodeURIComponent(v).replace(/%20/g, '+') : '#everything');
      },
      zip: function () {
        var z = zbox.value.replace(/\D/g, '');
        if (z.length !== 5) { zmsg.textContent = 'A ZIP code has five digits.'; zbox.focus(); return; }
        window.location.href = 'county.html#zip=' + z;
      }
    };
    quick.querySelectorAll('[data-go]').forEach(function (b) {
      b.addEventListener('click', function () { go[b.getAttribute('data-go')](); });
    });
    qbox.addEventListener('keydown', function (e) { if (e.key === 'Enter') { go.search(); } });
    zbox.addEventListener('keydown', function (e) { if (e.key === 'Enter') { go.zip(); } });
    quick.hidden = false;
  }

  // A state page's ZIP box (December 19, 2026): the same lookup as the front page's ZIP box, from a page one folder
  // down. The ZIP code goes after the # and is never sent.
  document.querySelectorAll('[data-zipfind]').forEach(function (zf) {
    var input = zf.querySelector('input');
    var msg = zf.querySelector('[role="status"]');
    function goZip() {
      var z = input.value.replace(/\D/g, '');
      if (z.length !== 5) { msg.textContent = 'A ZIP code has five digits.'; input.focus(); return; }
      window.location.href = zf.getAttribute('data-to') + '#zip=' + z;
    }
    zf.querySelector('button').addEventListener('click', goZip);
    input.addEventListener('keydown', function (e) { if (e.key === 'Enter') { goZip(); } });
    zf.hidden = false;
  });

  // A long county list narrows as she types: a name matches where any of its words starts ("lake" finds Lake and
  // Salt Lake). The links all stay in the page; this only hides the ones that do not match.
  document.querySelectorAll('[data-countyfilter]').forEach(function (cf) {
    var input = cf.querySelector('input');
    var msg = cf.querySelector('[role="status"]');
    var list = document.getElementById(input.getAttribute('aria-controls'));
    if (!list) { return; }
    var items = Array.prototype.slice.call(list.querySelectorAll('li'));
    var norm = function (t) { return ' ' + t.toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim(); };
    var names = items.map(function (li) { return norm(li.textContent); });
    input.addEventListener('input', function () {
      var t = norm(input.value);
      var n = 0;
      items.forEach(function (li, i) {
        var ok = t === ' ' || names[i].indexOf(t) !== -1;
        li.hidden = !ok;
        if (ok) { n++; }
      });
      msg.textContent = t === ' ' ? '' : n === 1 ? cf.getAttribute('data-one') : n ? n + cf.getAttribute('data-many')
        : 'No match. Check the spelling, or type your ZIP code at the top of the page.';
    });
    cf.hidden = false;
  });

  // Search and "Show everything". This only hides and shows listings that are already on the page.
  // Nothing typed here is sent anywhere or kept.
  var finder = document.querySelector('[data-finder]');
  var rows = Array.prototype.slice.call(document.querySelectorAll('details.need'));
  var box = finder && finder.querySelector('input');
  var allButton = finder && finder.querySelector('[data-show-all]');
  var countLine = finder && finder.querySelector('[data-count]');
  var showAll = false;
  var searching = false;
  // Everyday words for the words the listings use.
  var ALSO = {
    homeless: ['shelter'], homelessness: ['shelter'], shelters: ['shelter'], apartment: ['rent', 'housing'],
    evicted: ['eviction'], evict: ['eviction'], landlord: ['eviction', 'rent'], section: ['voucher'],
    daycare: ['child care'], childcare: ['child care'], babysitter: ['child care'], preschool: ['head start'],
    stamps: ['snap'], ebt: ['snap'], groceries: ['snap', 'food'], formula: ['wic', 'breastfeeding'],
    abuse: ['domestic violence'], abused: ['domestic violence'], violence: ['domestic violence'], dv: ['domestic violence'],
    lawyer: ['legal'], attorney: ['legal'], divorce: ['legal'], custody: ['legal'],
    depressed: ['mental health'], depression: ['mental health', 'postpartum'], anxiety: ['mental health'],
    therapy: ['mental health'], counseling: ['mental health'], suicide: ['988'],
    electric: ['energy'], gas: ['energy'], heat: ['energy'], utilities: ['energy'], utility: ['energy'],
    insurance: ['coverage'], medicaid: ['coverage'], doctor: ['health center'], pregnant: ['pregnan', 'prenatal'],
    nursing: ['breastfeeding'], iep: ['school'], veteran: ['veterans'], military: ['veterans', 'military'],
    xmas: ['christmas'], holiday: ['christmas', 'holiday'], holidays: ['christmas', 'holiday'], toys: ['toy'],
    gifts: ['gift', 'christmas'], presents: ['gift', 'christmas'], present: ['gift', 'christmas'], santa: ['santa'],
    tots: ['toys for tots'], angel: ['angel tree'], dinner: ['meal'], turkey: ['meal'],
    crib: ['safe sleep'], cribs: ['safe sleep'], bassinet: ['safe sleep'], sleep: ['safe sleep'], pump: ['breastfeeding'],
    breastfeed: ['breastfeeding'], postpartum: ['postpartum', 'mental health'], diaper: ['diaper']
  };
  var cards = [];
  rows.forEach(function (row) {
    var head = row.querySelector('summary').textContent;
    Array.prototype.forEach.call(row.querySelectorAll('article.card'), function (card) {
      var text = ' ' + (card.textContent + ' ' + head).toLowerCase().replace(/[^a-z0-9]+/g, ' ');
      cards.push({ el: card, row: row, text: text, key: card.id.split('--').pop() });
    });
  });
  function countKeys(list) {
    var seen = {};
    list.forEach(function (c) { seen[c.key] = true; });
    return Object.keys(seen).length;
  }
  // A word matches where a word starts, so "rent" finds "rental" but not "parent".
  function matches(text, term) {
    var tries = [term].concat(ALSO[term] || []);
    if (term.length > 3 && term.slice(-1) === 's') { tries.push(term.slice(0, -1)); }
    return tries.some(function (word) { return text.indexOf(' ' + word) !== -1; });
  }
  function apply() {
    if (!finder) { return; }
    var terms = box.value.toLowerCase().split(/[^a-z0-9]+/).filter(function (t) { return t.length > 1 || /\d/.test(t); });
    var was = searching;
    searching = terms.length > 0;
    var hits = [];
    cards.forEach(function (c) {
      var ok = !searching || terms.every(function (t) { return matches(c.text, t); });
      c.el.hidden = !ok;
      if (ok) { hits.push(c); }
    });
    rows.forEach(function (row) {
      var any = hits.some(function (c) { return c.row === row; });
      row.hidden = searching && !any;
      if (searching) { row.open = any; } else if (was || showAll) { row.open = showAll; }
    });
    var es = finder.getAttribute('data-lang') === 'es';
    allButton.textContent = showAll ? (es ? 'Cerrar todo' : 'Close all') : (es ? 'Mostrar todo' : 'Show everything');
    allButton.setAttribute('aria-pressed', showAll ? 'true' : 'false');
    allButton.hidden = searching;
    var total = countKeys(cards);
    if (!searching) {
      countLine.textContent = es ? total + ' resultados en ' + rows.length + ' secciones.' : total + ' listings in ' + rows.length + ' groups.';
    } else if (hits.length) {
      var n = countKeys(hits);
      countLine.textContent = es ? n + ' de ' + total + ' resultados coinciden.' : n + ' of ' + total + ' listings match.';
    } else {
      // The page says what to suggest (a page outside the U.S. does not send anyone to 211).
      countLine.textContent = finder.getAttribute('data-none') || 'Nothing matches. Try another word, or dial 211 and say what you need.';
    }
  }
  if (finder) {
    finder.hidden = false;
    box.addEventListener('input', apply);
    box.addEventListener('search', apply);
    // One-tap searches under the box: fill it in and search, and keep the address shareable (#q=word).
    Array.prototype.forEach.call(finder.querySelectorAll('a[data-q]'), function (a) {
      a.addEventListener('click', function (e) {
        e.preventDefault();
        box.value = a.getAttribute('data-q');
        apply();
        if (window.history && history.replaceState) {
          history.replaceState(null, '', '#q=' + encodeURIComponent(box.value).replace(/%20/g, '+'));
        }
      });
    });
    allButton.addEventListener('click', function () {
      showAll = !showAll;
      rows.forEach(function (row) { row.open = showAll; });
      apply();
    });
    apply();
  }

  // Needs stay closed until one is asked for. A link that names a need (help.html#food-bills)
  // or a listing inside one opens that need and brings it into view. Two special addresses:
  // #everything opens every need, and #q=rent searches for a word.
  function openNamed() {
    var id = decodeURIComponent(window.location.hash.slice(1));
    if (finder && id === 'everything') {
      showAll = true;
      rows.forEach(function (row) { row.open = true; });
      apply();
      return;
    }
    if (finder && id.slice(0, 2) === 'q=') {
      box.value = id.slice(2).replace(/\+/g, ' ');
      apply();
      return;
    }
    var el = id && document.getElementById(id);
    if (!el) { return; }
    for (var node = el; node; node = node.parentElement) {
      if (node.tagName === 'DETAILS') { node.open = true; }
    }
    if (el.scrollIntoView) { el.scrollIntoView(); }
  }
  window.addEventListener('hashchange', openNamed);
  openNamed();
  // A printed page shows everything.
  window.addEventListener('beforeprint', function () {
    document.querySelectorAll('details:not([open])').forEach(function (d) {
      d.setAttribute('data-print-opened', '');
      d.open = true;
    });
  });
  window.addEventListener('afterprint', function () {
    document.querySelectorAll('details[data-print-opened]').forEach(function (d) {
      d.removeAttribute('data-print-opened');
      d.open = false;
    });
  });
})();

// Travis's field comments (assets/field-comments.js): an on/off switch and notes on the pages that have them. It stores
// nothing, reads nothing and sends nothing; on pages with no comments it does nothing.
(function () {
  var me = document.currentScript;
  if (!me || !me.src || !/\/assets\/ymt\.js(\?|$)/.test(me.src)) return;
  var fc = document.createElement('script');
  fc.defer = true;
  fc.src = new URL('field-comments.js', me.src).href;
  document.head.appendChild(fc);
})();

// My list (assets/mylist.js, added December 19, 2026): a Save button on every listing, and a list kept in this browser
// only that can be printed, texted or emailed to yourself, or shared. Nothing is sent by the site.
(function () {
  var me = document.currentScript;
  if (!me || !me.src || !/\/assets\/ymt\.js(\?|$)/.test(me.src)) return;
  var ml = document.createElement('script');
  ml.defer = true;
  ml.src = new URL('mylist.js', me.src).href;
  document.head.appendChild(ml);
})();

// Christmas help that has closed (added December 8, 2026). Works from the date in the visitor's browser, so no rebuild
// is needed when a deadline passes. An item with data-closes="YYYY-MM-DD" (the last day to sign up) gets a "Sign-up
// closed" line after that day and moves below the items still open. After the date in data-xmas-end (December 25),
// [data-xmas="live"] parts hide and [data-xmas="over"] parts show: the page then reads as next year's help.
// Dates are Ohio time. The same lines are in assets/ymt.js and ohio/assets/site.js.
(function(){
  var today=window.ymtToday;
  if(!today){try{today=new Date().toLocaleDateString('en-CA',{timeZone:'America/New_York'});}catch(e){var d=new Date();today=d.getFullYear()+'-'+('0'+(d.getMonth()+1)).slice(-2)+'-'+('0'+d.getDate()).slice(-2);}}
  var all=function(s){return Array.prototype.slice.call(document.querySelectorAll(s));};
  var over=false;
  all('[data-xmas]').forEach(function(el){
    var past=today>(el.getAttribute('data-xmas-end')||'9999-12-31');
    if(past)over=true;
    el.hidden=(el.getAttribute('data-xmas')==='over')?!past:past;
  });
  var moved=[];
  all('[data-closes]').forEach(function(el){
    if(today<=el.getAttribute('data-closes')||el.querySelector('.closedtag'))return;
    var text=el.getAttribute('data-closed-text')||(over?'2026 sign-up closed. Check the program’s site for next year’s dates.':'Sign-up closed for 2026');
    var tag=document.createElement(el.tagName==='LI'?'span':'p');
    tag.className='closedtag';
    tag.innerHTML='<span aria-hidden="true">🔒 </span>';
    tag.appendChild(document.createTextNode(text));
    if(el.tagName==='LI'){el.appendChild(document.createTextNode(' '));el.appendChild(tag);}
    else{var h=el.querySelector('h3');if(h&&h.nextSibling)el.insertBefore(tag,h.nextSibling);else el.appendChild(tag);}
    el.classList.add('closed');
    if(el.classList.contains('card')&&el.parentNode&&el.parentNode.classList.contains('cards'))moved.push(el);
  });
  moved.forEach(function(el){el.parentNode.appendChild(el);});
})();

// Christmas out of season (added December 19, 2026). From December 26 until October 1, when sign-ups for the next
// Christmas start, Christmas help moves to the end instead of leading: the link in the menus, the tile on the front
// page and the Christmas section on each state page. Nothing is hidden, and the words "start now" give way to a note
// that programs open again in the fall. Works from the date in the visitor's browser, so no rebuild is needed.
(function(){
  var today=window.ymtToday;
  if(!today){try{today=new Date().toLocaleDateString('en-CA',{timeZone:'America/New_York'});}catch(e){var d=new Date();today=d.getFullYear()+'-'+('0'+(d.getMonth()+1)).slice(-2)+'-'+('0'+d.getDate()).slice(-2);}}
  var md=today.slice(5);
  if(md>='10-01'&&md<='12-25')return;
  var last=function(el){if(el&&el.parentNode)el.parentNode.appendChild(el);};
  Array.prototype.forEach.call(document.querySelectorAll('.mainnav a[href$="christmas.html"], .footnav a[href$="christmas.html"], .tiles > a.t9, details.need#christmas'),last);
  Array.prototype.forEach.call(document.querySelectorAll('details.need#christmas .nsum, .tiles > a.t9 .ttext > span'),function(el){
    el.textContent=el.textContent.replace(/ ?Many sign-ups close early(, so start now)?\./,' Most programs take sign-ups again in the fall.');
  });
})();

// Visit counter (GoatCounter, added November 19, 2026 at the owner's request). It sets no cookie and does not record
// who the visitor is. It sends only the page's path, never a search, ZIP code or anything typed (those stay in the
// page or after the #, which is not sent). The path carries the site name so these pages stay apart from the owner's
// other sites on the same counter. The referring address is cut to its site and path, as on the owner's other sites.
// The same lines are in assets/ymt.js, ohio/assets/site.js and assets/family-guide.js.
(function(){if(window.ymtCountLoaded)return;window.ymtCountLoaded=true;var h=location.hostname.replace(/^www\./,'');window.goatcounter={path:function(p){return '/'+h+p.replace(/\?.*$/,'');},referrer:function(){try{var u=new URL(document.referrer);return u.origin+u.pathname;}catch(e){return '';}}};var s=document.createElement('script');s.async=true;s.src='https://gc.zgo.at/count.js';s.setAttribute('data-goatcounter','https://vhg-guide.goatcounter.com/count');document.head.appendChild(s);})();
