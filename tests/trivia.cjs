// Reality Check (trivia.html): playing the page. The day's five by the visitor's calendar, a fact and a source after
// every answer, picking up where she left off, the score, the streak, the line to share and the report link.
// The page is built by the same code that builds the site, from the first three days on file as if approved.
// Run: node tests/trivia.cjs
const assert = require('node:assert/strict'), fs = require('node:fs'), { execFileSync } = require('node:child_process'), { JSDOM } = require('jsdom');
const rc = require('../assets/trivia.js');
const JS = fs.readFileSync('assets/trivia.js', 'utf8');
const START = '2027-03-01';
const PAGE = execFileSync('python3', ['-c', `import sys; sys.path.insert(0, "scripts")
import trivia, ymt_build as b, ymt_lib as lib
f = trivia.load()
print(b.build_trivia(lib.load(), [d["questions"] for d in f["days"][:3]], "${START}"))`], { encoding: 'utf8', maxBuffer: 1 << 26 });
const DAYS = JSON.parse(PAGE.match(/<script type="application\/json" id="rc-data">([\s\S]*?)<\/script>/)[1]).days;
const day1 = rc.calendarDay(new Date(2027, 2, 1, 12));

// Open the page on the visitor's clock `now`, with what her browser kept (`kept`), and run the game's script.
function open(now, kept, nav = {}) {
  const dom = new JSDOM(PAGE, { url: 'https://www.yogamomtalk.com/trivia.html', runScripts: 'outside-only', pretendToBeVisual: true });
  const w = dom.window, d = w.document;
  const RealDate = w.Date;
  w.Date = class extends RealDate { constructor(...a) { if (a.length) super(...a); else super(now); } };
  for (const [k, v] of Object.entries(nav)) Object.defineProperty(w.navigator, k, { value: v, configurable: true });
  if (kept) w.localStorage.setItem('ymt.rc', JSON.stringify(kept));
  w.eval(JS);
  const $ = (id) => d.getElementById(id);
  const click = (el) => el.dispatchEvent(new w.MouseEvent('click', { bubbles: true }));
  const choices = () => [...$('rc-choices').querySelectorAll('button')];
  const kept_ = () => JSON.parse(w.localStorage.getItem('ymt.rc') || 'null');
  return { w, d, $, click, choices, kept: kept_ };
}

// Without the script the plain list shows and the game stays hidden.
{
  const d = new JSDOM(PAGE).window.document;
  assert(!d.getElementById('rc-all').hidden && d.getElementById('rc-game').hidden && d.getElementById('rc-done').hidden);
}

// Day 2: the second set of five, one question at a time.
{
  const p = open('2027-03-02T12:00:00');
  const q = DAYS[1];
  assert.equal(p.$('rc-all').hidden, true, 'the plain list is for scripts off');
  assert.equal(p.$('rc-game').hidden, false);
  assert.equal(p.$('rc-meta').textContent, `Day 2 · Question 1 of 5 · ${q[0].s} · ${q[0].l}`);
  assert.equal(p.$('rc-q').textContent, q[0].q);
  assert.deepEqual(p.choices().map((b) => b.textContent), q[0].c);
  assert.notEqual(p.d.activeElement, p.$('rc-q'), 'opening the page does not move the focus');
  assert(p.$('rc-report').href.includes(encodeURIComponent(`(${q[0].id})`)), 'the report names the question');

  // A right answer: marked in words and with a tick, then the fact and where it was checked.
  p.click(p.choices()[q[0].a]);
  assert(p.choices().every((b) => b.disabled));
  const right = p.choices()[q[0].a];
  assert(right.classList.contains('right'));
  assert(right.textContent.includes('Your answer, right'));
  assert.equal(p.$('rc-feedback').hidden, false);
  assert(['Right!', 'You got it.', 'Correct!', 'Nice one.', 'Yes, that is it.'].includes(p.$('rc-verdict').textContent));
  assert.equal(p.$('rc-fact').textContent, q[0].f);
  assert.equal(p.$('rc-source').querySelector('a').href, q[0].u);
  assert.equal(p.d.activeElement, p.$('rc-verdict'), 'a screen reader hears the verdict');
  assert.equal(p.$('rc-next').textContent, 'Next question');
  assert.deepEqual(p.kept().r, { [day1 + 1]: '1' });
  p.click(p.choices()[(q[0].a + 1) % 4]);
  assert.deepEqual(p.kept().r, { [day1 + 1]: '1' }, 'one answer a question');

  // Next, then a wrong answer: the right one is shown and named.
  p.click(p.$('rc-next'));
  assert.equal(p.$('rc-q').textContent, q[1].q);
  assert.equal(p.d.activeElement, p.$('rc-q'));
  assert.equal(p.$('rc-feedback').hidden, true);
  const wrong = (q[1].a + 1) % 4;
  p.click(p.choices()[wrong]);
  assert(p.choices()[wrong].classList.contains('wrong'));
  assert(p.choices()[q[1].a].textContent.includes('Right answer'));
  assert.equal(p.$('rc-verdict').textContent, `Not quite. The answer is ${q[1].c[q[1].a]}.`);
  assert.deepEqual(p.kept().r, { [day1 + 1]: '10' });

  // The rest, all right. The last button says so, then the score.
  for (let i = 2; i < 5; i++) {
    p.click(p.$('rc-next'));
    p.click(p.choices()[q[i].a]);
  }
  assert.equal(p.$('rc-next').textContent, 'See my score');
  p.click(p.$('rc-next'));
  assert.equal(p.$('rc-game').hidden, true);
  assert.equal(p.$('rc-done').hidden, false);
  assert.equal(p.$('rc-score').textContent, 'You got 4 of 5. Nice work.');
  assert.equal(p.d.activeElement, p.$('rc-score'));
  const share = p.$('rc-sharetext').textContent;
  assert.equal(share, 'Reality Check, day 2: 4/5\n✅❌✅✅✅\nhttps://www.yogamomtalk.com/trivia.html');
  // The exact line above is the check; this says why. (A number answer, like 4, can match the score, so only answers in words.)
  for (const x of q) if (/[a-z]/i.test(x.c[x.a])) assert(!share.includes(x.c[x.a]), 'the line to share gives away no answers');
  assert.equal(p.$('rc-review').children.length, 5);
  assert(p.$('rc-review').textContent.includes(q[1].f));
  assert.equal(p.$('rc-streak').textContent, 'Play again tomorrow to start a streak.');
  assert.deepEqual(p.kept().r, { [day1 + 1]: '10111' });
}

// Coming back the same day picks up where she left off; a finished day shows its score, with the streak.
{
  const p = open('2027-03-02T20:00:00', { r: { [day1 + 1]: '10' } });
  assert.equal(p.$('rc-q').textContent, DAYS[1][2].q);
  assert(p.$('rc-meta').textContent.includes('Question 3 of 5'));
  const done = open('2027-03-02T20:00:00', { r: { [day1 - 1]: '11111', [day1]: '00100', [day1 + 1]: '11111' } });
  assert.equal(done.$('rc-done').hidden, false);
  assert.equal(done.$('rc-score').textContent, 'You got 5 of 5. A perfect day!');
  assert.equal(done.$('rc-streak').textContent, 'That is 3 days in a row.');
}

// Before day 1 it plays day 1; after the last set the first comes back as day 4.
{
  assert.equal(open('2027-02-20T12:00:00').$('rc-q').textContent, DAYS[0][0].q);
  const p = open('2027-03-04T12:00:00');
  assert(p.$('rc-meta').textContent.startsWith('Day 4 '));
  assert.equal(p.$('rc-q').textContent, DAYS[0][0].q);
}

// Sharing: the phone's share sheet where there is one, otherwise a copy, otherwise words to copy it by hand.
{
  let shared = null, copied = null;
  const kept = { r: { [day1]: '11011' } };
  const a = open('2027-03-01T12:00:00', kept, { share: (o) => { shared = o; return Promise.resolve(); } });
  a.click(a.$('rc-share'));
  assert.equal(shared.text, a.$('rc-sharetext').textContent);
  const b = open('2027-03-01T12:00:00', kept, { clipboard: { writeText: (t) => { copied = t; return Promise.resolve(); } } });
  b.click(b.$('rc-share'));
  setTimeout(() => {
    assert.equal(copied, b.$('rc-sharetext').textContent);
    assert.equal(b.$('rc-shared').textContent, 'Copied. Paste it into a text or a post.');
    const c = open('2027-03-01T12:00:00', kept);
    c.click(c.$('rc-share'));
    assert.equal(c.$('rc-shared').textContent, 'Select the lines above and copy them.');
    console.log('trivia: ok');
  }, 0);
}
