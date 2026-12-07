// Travis's field comments (owner direction, December 7, 2026): short, plain notes on what usually happens, what to
// check and what nobody says, named for the collector's "field comment" on an intelligence report. Off until the
// reader turns them on with the switch under the page title. Like the rest of this site it stores nothing in the
// browser, so the switch starts off on every page. Nothing is read or sent. Loaded by assets/ymt.js; pages without
// comments are left untouched.
//
// To add a comment: add an entry to COMMENTS with the page path as served (for example "help/wic.html"), a title,
// the text, and an official source for any factual claim, then set CHECKED to the day you read the sources.
(function () {
  'use strict';
  if (window.fieldCommentsLoaded) return;
  window.fieldCommentsLoaded = true;

  var LABEL = "Travis's field comments", ONE = "Field comment:", KEY = "ymt-field-comments", CHECKED = "2026-12-07";
  var HOSTS = /^(www\.)?(yogamomtalk\.com|localhost|127\.0\.0\.1|[\w-]+\.github\.io)$/;
  var COMMENTS = [
    {"page": "help/wic.html", "title": "Bring the SNAP, Medicaid or TANF letter and skip the income math", "text": "If you or the children already get SNAP, Medicaid or TANF, you may already meet WIC's income rule, and that one letter can stand in for a stack of pay stubs. Before the appointment, call and ask exactly what to bring for each person, write it down, and bring everything in one folder. A missing paper usually means coming back another day.", "sources": [["USDA: WIC eligibility", "https://www.fna.usda.gov/wic/eligibility"], ["USDA: apply for WIC", "https://www.fna.usda.gov/wic/apply"]]},
    {"page": "help/school-meals.html", "title": "Make sure the school actually has your family on its list", "text": "Children in a SNAP household qualify for free school meals automatically, but only if the school's list matches them to your case. If your child is still being charged, call the district's school nutrition office and ask them to check. You can also turn in a meal application at any point in the school year, not just in August, if money gets tight.", "sources": [["USDA: school meals for families", "https://www.fna.usda.gov/nslp/household"]]},
    {"page": "help/tax-credits.html", "title": "File a return even if you do not owe anything", "text": "The Earned Income Tax Credit and the refundable part of the Child Tax Credit only reach you through a tax return. Plenty of working parents who earn too little to have to file never get money they were owed. Free tax help sites and IRS Free File cost nothing, so skip paid preparers who take a cut of the refund.", "sources": [["IRS: Earned Income Tax Credit", "https://www.irs.gov/credits-deductions/individuals/earned-income-tax-credit-eitc"], ["IRS: free tax return preparation", "https://www.irs.gov/individuals/free-tax-return-preparation-for-qualifying-taxpayers"]]},
    {"page": "help/child-support.html", "title": "A handshake deal does not change the order", "text": "Parents often agree between themselves to a lower amount after a job loss. The court order does not know that, and the old amount keeps adding up as debt. Federal law also keeps past-due support from being wiped out after the fact. If income changes, ask the child support office for a review in writing right away, and keep a copy with the date on it.", "sources": [["Office of Child Support Services: how child support works", "https://www.acf.hhs.gov/css/parents/understanding-child-support/how-it-works"], ["42 U.S.C. 666: required state child support laws", "https://www.law.cornell.edu/uscode/text/42/666"]]},
    {"page": "help/pregnancy-coverage.html", "title": "Report the birth right away, and get it in writing", "text": "Having a baby opens a 60-day window to sign up for or change Marketplace coverage, and Medicaid needs to know the baby has arrived so the baby is covered too. Report the birth as soon as you can, not after the first bill. Write down the date you reported it and who you spoke with, and keep any letter you get back.", "sources": [["HealthCare.gov: pregnancy and health coverage", "https://www.healthcare.gov/what-if-im-pregnant-or-plan-to-get-pregnant/"], ["HealthCare.gov: getting Medicaid and CHIP", "https://www.healthcare.gov/medicaid-chip/getting-medicaid-chip/"]]}
  ];

  if (!HOSTS.test(location.hostname)) return;
  var here = location.pathname.replace(/^\//, '');
  if (/\.github\.io$/.test(location.hostname)) here = here.replace(/^[^\/]+\//, ''); // project preview: drop the repo name
  if (here === '' || /\/$/.test(here)) here += 'index.html';
  var mine = COMMENTS.filter(function (c) { return here === c.page; });
  if (!mine.length) return;
  var h1 = document.querySelector('main h1') || document.querySelector('h1');
  if (!h1) return;

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text) e.textContent = text;
    return e;
  }
  var css = '.fc-bar{margin:12px 0 4px}' +
    '.fc-toggle{display:inline-flex;align-items:center;gap:8px;min-height:44px;padding:8px 16px;background:#fff;color:#1b2a4a;border:2px solid #1b2a4a;border-radius:999px;font:700 16px/1.2 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;cursor:pointer}' +
    '.fc-toggle:hover{background:#eef2f8}.fc-toggle:focus-visible{outline:3px solid #b3261e;outline-offset:3px}' +
    '.fc-state{font-size:13px;padding:2px 8px;border-radius:999px;background:#e8e8e8;color:#1a1a1a;text-transform:uppercase;letter-spacing:.05em}' +
    '.fc-toggle[aria-pressed=true] .fc-state{background:#1b2a4a;color:#fff}' +
    '.fc-note{margin:14px 0;padding:12px 16px;background:#fff;color:#1a1a1a;border:2px solid #1b2a4a;border-left:10px solid #1b2a4a;border-radius:8px;font-size:16px;line-height:1.55;text-align:left}' +
    '.fc-note[hidden]{display:none}.fc-note p{margin:.35em 0;color:#1a1a1a;max-width:none}' +
    '.fc-note .fc-k{font-weight:700;color:#b3261e;text-transform:uppercase;letter-spacing:.06em;font-size:13px}' +
    '.fc-note .fc-t{font-weight:700;font-size:18px;color:#1b2a4a}.fc-note .fc-src{font-size:14px;color:#4a4a4a}.fc-note .fc-src a{color:#1b4f9c}' +
    '.fc-sr{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}' +
    '@media print{.fc-bar{display:none}}@media (forced-colors:active){.fc-note,.fc-toggle{border-color:CanvasText}}';
  var style = el('style');
  style.textContent = css;
  document.head.appendChild(style);

  var bar = el('p', 'fc-bar'), btn = el('button', 'fc-toggle'), live = el('span', 'fc-sr');
  btn.type = 'button';
  btn.setAttribute('aria-pressed', 'false');
  btn.appendChild(el('span', '', LABEL));
  var state = el('span', 'fc-state', 'Off');
  state.setAttribute('aria-hidden', 'true');
  btn.appendChild(state);
  live.setAttribute('role', 'status');
  bar.appendChild(btn);
  bar.appendChild(live);

  var notes = mine.map(function (c, i) {
    var box = el('div', 'fc-note'), id = 'fc-t-' + i;
    box.setAttribute('role', 'note');
    box.setAttribute('aria-labelledby', id);
    box.hidden = true;
    box.appendChild(el('p', 'fc-k', ONE));
    var t = el('p', 'fc-t', c.title);
    t.id = id;
    box.appendChild(t);
    box.appendChild(el('p', '', c.text));
    if (c.sources && c.sources.length) {
      var src = el('p', 'fc-src', 'Sources: ');
      c.sources.forEach(function (s, j) {
        if (j) src.appendChild(document.createTextNode(' · '));
        var a = el('a', '', s[0]);
        a.href = s[1];
        a.rel = 'noopener';
        src.appendChild(a);
      });
      src.appendChild(document.createTextNode('. Checked ' + CHECKED + '.'));
      box.appendChild(src);
    }
    return box;
  });

  // The switch goes under the title (after its lede paragraph, if one follows), the comments right after it.
  var anchor = h1.nextElementSibling && h1.nextElementSibling.tagName === 'P' ? h1.nextElementSibling : h1;
  anchor.insertAdjacentElement('afterend', bar);
  var after = bar;
  notes.forEach(function (n) { after.insertAdjacentElement('afterend', n); after = n; });

  function saved() { return false; } // this site keeps nothing in the browser: the switch starts off on every page
  function show(on, say) {
    btn.setAttribute('aria-pressed', on ? 'true' : 'false');
    state.textContent = on ? 'On' : 'Off';
    notes.forEach(function (n) { n.hidden = !on; });
    if (say) live.textContent = on ? LABEL + ' on: ' + notes.length + ' on this page.' : LABEL + ' off.';
  }
  show(saved(), false);
  btn.addEventListener('click', function () {
    var on = btn.getAttribute('aria-pressed') !== 'true';
    show(on, true);
  });
}());
