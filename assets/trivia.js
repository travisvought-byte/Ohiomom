// Reality Check (trivia.html): five Survivor and Big Brother questions a day, the same five for everyone.
// The day is counted on the visitor's own calendar, from day 1 in the page's data. The scores, day by day, stay in this
// browser only (one key in its storage, "ymt.rc"), for the streak and to pick up where she left off. Nothing is sent.
// scripts/trivia.py builds the page and explains the rest.
(function () {
  'use strict';
  var KEY = 'ymt.rc';
  var KEEP = 400; // days of scores kept; older ones are dropped
  var RIGHT = ['Right!', 'You got it.', 'Correct!', 'Nice one.', 'Yes, that is it.'];
  var SITE = 'https://www.yogamomtalk.com/trivia.html';

  // Days since 1 January 1970 on the visitor's own calendar.
  function calendarDay(now) {
    return Math.floor(Date.UTC(now.getFullYear(), now.getMonth(), now.getDate()) / 864e5);
  }
  // The day's number (day 1, day 2, ...) and which set of five it plays. Before day 1 it plays day 1; after the last
  // set it starts again at the first while the number keeps counting.
  function pick(data, day) {
    var i = Math.max(0, day - data.start);
    return { number: i + 1, set: i % data.days.length };
  }
  // What the browser kept: { r: { "<calendar day>": "10110" } }, one digit a question answered, 1 for right.
  function parse(text) {
    try {
      var o = JSON.parse(text);
      return o && o.r && typeof o.r === 'object' ? o : { r: {} };
    } catch (e) {
      return { r: {} };
    }
  }
  function finished(r, day) { return typeof r[day] === 'string' && r[day].length === 5; }
  // Days in a row with all five answered, counting back from today, or from yesterday before today is finished.
  function streak(r, day) {
    var d = finished(r, day) ? day : day - 1, n = 0;
    while (finished(r, d)) { n++; d--; }
    return n;
  }
  function score(marks) {
    return marks.split('').filter(function (m) { return m === '1'; }).length;
  }
  // The line to share: the day, the score and a mark a question, and no answers.
  function shareText(number, marks, url) {
    return 'Reality Check, day ' + number + ': ' + score(marks) + '/5\n' +
      marks.split('').map(function (m) { return m === '1' ? '✅' : '❌'; }).join('') + '\n' + url;
  }
  function trim(r) {
    var days = Object.keys(r).map(Number).sort(function (a, b) { return a - b; });
    while (days.length > KEEP) { delete r[days.shift()]; }
    return r;
  }

  if (typeof module === 'object' && module.exports) {
    module.exports = { calendarDay: calendarDay, pick: pick, parse: parse, streak: streak, score: score, shareText: shareText, trim: trim, KEY: KEY };
    return;
  }

  var D = document;
  function $(id) { return D.getElementById(id); }
  function clear(node) { while (node.firstChild) { node.removeChild(node.firstChild); } }
  function add(parent, tag, text, cls) {
    var node = D.createElement(tag);
    if (text) { node.textContent = text; }
    if (cls) { node.className = cls; }
    parent.appendChild(node);
    return node;
  }
  function sourceLine(node, q) {
    clear(node);
    node.appendChild(D.createTextNode('Checked on '));
    var a = add(node, 'a', q.n);
    a.href = q.u;
    a.rel = 'noopener';
    node.appendChild(D.createTextNode('.'));
  }

  var holder = $('rc-data');
  if (!holder) { return; }
  var data = JSON.parse(holder.textContent);
  if (!data.days || !data.days.length) { return; }
  var store = null;
  if (!data.preview) {
    try { store = window.localStorage; } catch (e) { store = null; }
  }
  var saved = { r: {} };
  try { saved = parse(store ? store.getItem(KEY) : null); } catch (e) { store = null; }
  var canonical = D.querySelector('link[rel="canonical"]');
  var url = canonical ? canonical.href : SITE;
  var report = $('rc-report');
  var reportBase = report ? report.getAttribute('href') : '';
  var game = $('rc-game'), done = $('rc-done');
  var day, at, qs, marks;

  function save() {
    if (!store) { return; }
    saved.r[day] = marks;
    trim(saved.r);
    try { store.setItem(KEY, JSON.stringify(saved)); } catch (e) { /* full or blocked: the game still plays */ }
  }

  function show(i, focus) {
    var q = qs[i];
    game.hidden = false;
    done.hidden = true;
    $('rc-meta').textContent = 'Day ' + at.number + ' · Question ' + (i + 1) + ' of 5 · ' + q.s + ' · ' + q.l;
    $('rc-q').textContent = q.q;
    var box = $('rc-choices');
    clear(box);
    q.c.forEach(function (text, k) {
      var b = add(box, 'button', text);
      b.type = 'button';
      b.setAttribute('data-choice', String(k));
      b.addEventListener('click', function () { answer(i, k); });
    });
    $('rc-feedback').hidden = true;
    $('rc-next').hidden = true;
    if (report) {
      report.setAttribute('href', reportBase + '&body=' + encodeURIComponent('Day ' + at.number + ', question ' + (i + 1) +
        ' (' + q.id + '): ' + q.q + '\n\nWhat I think is wrong:\n'));
    }
    if (focus) { $('rc-q').focus(); }
  }

  function tag(button, cls, symbol, words) {
    button.classList.add(cls);
    var mark = D.createElement('span');
    mark.className = 'rcmark';
    mark.setAttribute('aria-hidden', 'true');
    mark.textContent = symbol;
    button.insertBefore(mark, button.firstChild);
    add(button, 'span', words, 'rctag');
  }

  function answer(i, k) {
    if (marks.length !== i) { return; }
    var q = qs[i], right = k === q.a;
    marks += right ? '1' : '0';
    save();
    Array.prototype.forEach.call($('rc-choices').querySelectorAll('button'), function (b, n) {
      b.disabled = true;
      if (n === q.a) { tag(b, 'right', '✓', n === k ? 'Your answer, right' : 'Right answer'); }
      else if (n === k) { tag(b, 'wrong', '✗', 'Your answer'); }
    });
    $('rc-verdict').textContent = right ? RIGHT[(at.number + i) % RIGHT.length] : 'Not quite. The answer is ' + q.c[q.a] + '.';
    $('rc-fact').textContent = q.f;
    sourceLine($('rc-source'), q);
    $('rc-feedback').hidden = false;
    var next = $('rc-next');
    next.textContent = i < 4 ? 'Next question' : 'See my score';
    next.hidden = false;
    $('rc-verdict').focus();
  }

  function finish(focus) {
    game.hidden = true;
    done.hidden = false;
    var s = score(marks);
    $('rc-score').textContent = 'You got ' + s + ' of 5' + (s === 5 ? '. A perfect day!' : s >= 3 ? '. Nice work.' : '.');
    var line = $('rc-streak'), n = streak(saved.r, day);
    line.textContent = n >= 2 ? 'That is ' + n + ' days in a row.' : 'Play again tomorrow to start a streak.';
    line.hidden = !store;
    $('rc-sharetext').textContent = shareText(at.number, marks, url);
    $('rc-shared').textContent = '';
    var list = $('rc-review');
    clear(list);
    qs.forEach(function (q, n) {
      var li = add(list, 'li');
      add(li, 'p', q.q);
      var p = add(li, 'p');
      add(p, 'strong', q.c[q.a] + '.');
      p.appendChild(D.createTextNode(' ' + q.f + ' '));
      add(p, 'span', marks.charAt(n) === '1' ? 'You got this one.' : 'You missed this one.', 'small');
      sourceLine(add(li, 'p', '', 'small'), q);
    });
    if (focus) { $('rc-score').focus(); }
  }

  function start(calendar, focus) {
    day = calendar;
    at = pick(data, day);
    qs = data.days[at.set];
    marks = (store && typeof saved.r[day] === 'string' && /^[01]{0,5}$/.test(saved.r[day])) ? saved.r[day] : '';
    if (marks.length === 5) { finish(focus); } else { show(marks.length, focus); }
  }

  $('rc-next').addEventListener('click', function () {
    if (marks.length < 5) { show(marks.length, true); } else { finish(true); }
  });
  $('rc-share').addEventListener('click', function () {
    var text = $('rc-sharetext').textContent, said = $('rc-shared');
    function copyByHand() { said.textContent = 'Select the lines above and copy them.'; }
    if (navigator.share) {
      navigator.share({ text: text }).catch(function () {});
    } else if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(function () { said.textContent = 'Copied. Paste it into a text or a post.'; }, copyByHand);
    } else {
      copyByHand();
    }
  });

  $('rc-all').hidden = true; // the plain list is for scripts off
  var picker = $('rc-day');
  if (data.preview && picker) {
    data.days.forEach(function (d, i) { add(picker, 'option', 'Day ' + (i + 1)).value = String(i); });
    picker.addEventListener('change', function () { start(data.start + Number(picker.value), false); });
  }
  start(data.preview ? data.start : calendarDay(new Date()), false);
})();
