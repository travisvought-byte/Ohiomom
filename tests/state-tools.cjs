// State pages (December 19, 2026), benchmarked on 211 and findhelp.org: a ZIP box that opens the county finder, one-tap
// searches under the search box, and a box that narrows a long county list. All hidden until the script shows them.
const assert = require('node:assert/strict'), fs = require('node:fs'), { JSDOM } = require('jsdom');
const js = fs.readFileSync('assets/ymt.js', 'utf8');
function load(file) {
  const dom = new JSDOM(fs.readFileSync(file, 'utf8'), { url: 'https://www.yogamomtalk.com/' + file, runScripts: 'outside-only' });
  return dom.window;
}
const bare = new JSDOM(fs.readFileSync('states/pa.html', 'utf8')).window.document;
assert(bare.querySelector('[data-zipfind]').hidden && bare.querySelector('[data-countyfilter]').hidden, 'no box that does nothing without the script');
assert(!bare.querySelector('[data-zipfind]').closest('form') && !bare.getElementById('statezip').hasAttribute('name'), 'nothing to send');
assert.equal(bare.querySelectorAll('#countylist li a').length, 67, 'every county link stays in the page');
const w = load('states/pa.html'), d = w.document;
w.eval(js);
assert(!d.querySelector('[data-zipfind]').hidden && !d.querySelector('[data-countyfilter]').hidden);
d.getElementById('statezip').value = '12';
d.querySelector('[data-zipfind] button').click();
assert.equal(d.getElementById('statezipmsg').textContent, 'A ZIP code has five digits.');
const q = d.getElementById('countyq');
q.value = 'lanc'; q.dispatchEvent(new w.Event('input'));
assert.deepEqual([...d.querySelectorAll('#countylist li:not([hidden])')].map((l) => l.textContent), ['Lancaster County']);
assert.equal(d.getElementById('countyqmsg').textContent, '1 county matches.');
q.value = 'zzz'; q.dispatchEvent(new w.Event('input'));
assert(/No match/.test(d.getElementById('countyqmsg').textContent));
q.value = ''; q.dispatchEvent(new w.Event('input'));
assert.equal(d.querySelectorAll('#countylist li[hidden]').length, 0, 'clearing the box shows every county');
const chips = [...d.querySelectorAll('.finder a[data-q]')];
assert(chips.length >= 5, 'one-tap searches under the box');
for (const a of chips) {
  a.click();
  assert(/listings match/.test(d.querySelector('[data-count]').textContent), a.textContent + ' finds listings');
}
// a short county list gets no narrowing box; Louisiana's says parish
assert(!new JSDOM(fs.readFileSync('states/de.html', 'utf8')).window.document.querySelector('[data-countyfilter]'));
assert(/parish/.test(new JSDOM(fs.readFileSync('states/la.html', 'utf8')).window.document.querySelector('[data-countyfilter] label').textContent));
console.log('State page tools: ok');
