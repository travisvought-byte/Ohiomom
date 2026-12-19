// My list: a Save button on every listing, a list kept in this browser only, and the front page's quick boxes.
// Run: node tests/mylist.cjs
const assert = require('node:assert/strict'), fs = require('node:fs'), { JSDOM } = require('jsdom');
const ymt = fs.readFileSync('assets/ymt.js', 'utf8');
const mylist = fs.readFileSync('assets/mylist.js', 'utf8');
// As in a browser, the script waits for the page to finish loading; the test fires that moment itself.
function load(file, store = {}) {
  const dom = new JSDOM(fs.readFileSync(file, 'utf8'), { url: 'https://www.yogamomtalk.com/' + file, runScripts: 'outside-only', pretendToBeVisual: true });
  const w = dom.window;
  for (const [k, v] of Object.entries(store)) w.localStorage.setItem(k, v);
  w.print = () => { w.__printed = (w.__printed || 0) + 1; };
  w.confirm = () => true;
  w.eval(ymt);
  w.eval(mylist);
  w.document.dispatchEvent(new w.Event('DOMContentLoaded'));
  return { w, d: w.document };
}
const all = (d, sel) => [...d.querySelectorAll(sel)];

// 1. Every listing with a phone or a website gets one Save button, inside its own buttons.
{
  const { d } = load('help.html');
  const cards = all(d, 'article.card');
  assert(cards.length > 20);
  for (const c of cards) {
    const n = c.querySelectorAll('.ml-save').length;
    assert(n <= 1, `#${c.id} has one Save button at most`);
    if (c.querySelector('.actions a[href^="tel:"], .actions a[href^="http"]')) assert.equal(n, 1, `#${c.id} has Save`);
    if (n) {
      const b = c.querySelector('.ml-save');
      assert.equal(b.parentElement, c.querySelector(':scope > .actions'), 'Save sits with the other buttons');
      assert.equal(b.getAttribute('aria-pressed'), 'false');
      assert(b.textContent.includes(c.querySelector('h3').textContent.trim()), 'its accessible name says which listing');
    }
  }
  assert(d.querySelector('.ml-bar').hidden, 'no bar until something is saved');
  d.dispatchEvent(new d.defaultView.Event('DOMContentLoaded'));
  assert.equal(all(d, '.ml-bar').length, 1, 'starts once');
}

// 2. Saving shows the bar, survives a reload, and the list prints, texts and emails with nothing sent by the site.
{
  const { w, d } = load('help.html');
  const btns = all(d, '.ml-save');
  btns[0].click(); btns[3].click();
  assert.equal(btns[0].getAttribute('aria-pressed'), 'true');
  assert(!d.querySelector('.ml-bar').hidden);
  assert.match(d.querySelector('.ml-bar').textContent, /2 saved/);
  const saved = JSON.parse(w.localStorage.getItem('ymt.list'));
  assert.equal(saved.length, 2);
  for (const i of saved) assert(i.name && (i.url || i.tel), 'each item keeps the name and a way to reach it');
  d.querySelector('.ml-bar button').click();
  const dlg = d.querySelector('dialog.ml-dialog');
  assert.equal(all(dlg, '.ml-items li').length, 2);
  const sms = dlg.querySelector('a[href^="sms:"]'), mail = dlg.querySelector('a[href^="mailto:?"]');
  assert(sms && mail, 'Text it to me and Email it to me');
  assert(decodeURIComponent(mail.getAttribute('href')).includes(saved[0].name));
  assert(!mail.getAttribute('href').includes('@'), 'the email has no address of ours in it: the visitor picks who gets it');
  all(dlg, 'button').find((b) => b.textContent === 'Print').click();
  assert.equal(w.__printed, 1);
  assert.equal(all(d, '#ml-print li').length, 2, 'the printed list holds the saved listings');
  // Reload: the list is still there and its cards show Saved.
  const again = load('help.html', { 'ymt.list': w.localStorage.getItem('ymt.list') });
  assert.equal(all(again.d, '.ml-save[aria-pressed="true"]').length >= 2, true);
  // Remove one, then clear.
  again.d.querySelector('.ml-bar button').click();
  const dlg2 = again.d.querySelector('dialog.ml-dialog');
  dlg2.querySelector('.ml-items button').click();
  assert.equal(JSON.parse(again.w.localStorage.getItem('ymt.list')).length, 1);
  all(dlg2, 'button').find((b) => b.textContent === 'Clear the list').click();
  assert.equal(JSON.parse(again.w.localStorage.getItem('ymt.list')).length, 0);
  assert(again.d.querySelector('.ml-bar').hidden);
}

// 3. It works on state and county pages too, and on the Spanish pages in Spanish.
{
  for (const f of ['states/oh.html', 'christmas.html', 'help/wic.html', 'ohio/help/housing.html']) {
    const { d } = load(f);
    assert(all(d, '.ml-save').length >= 1, f);
  }
  const county = fs.readdirSync('states/oh').find((f) => f.endsWith('.html'));
  assert(all(load('states/oh/' + county).d, '.ml-save').length >= 1, 'a county page');
  const esPage = fs.existsSync('es/help.html') ? 'es/help.html' : null;
  if (esPage) {
    const { d } = load(esPage);
    const b = d.querySelector('.ml-save');
    if (b) assert.match(b.textContent, /Guardar/);
  }
}

// 4. The front page: a search box and a ZIP box, labeled, with no form and no name, hidden until the script runs.
{
  const bare = new JSDOM(fs.readFileSync('index.html', 'utf8')).window.document;
  assert(bare.querySelector('[data-quickfind]').hidden, 'without the script there is never a box that does nothing');
  const { w, d } = load('index.html');
  assert(!d.querySelector('[data-quickfind]').hidden);
  assert(!d.querySelector('[data-quickfind]').closest('form'), 'no form');
  const q = d.getElementById('homeq'), z = d.getElementById('homezip');
  for (const box of [q, z]) {
    assert(box && d.querySelector(`label[for="${box.id}"]`), 'labeled');
    assert(!box.hasAttribute('name'), 'no name');
  }
  // Every "Often searched" word finds listings on the help page.
  const pops = all(d, '.qpop a');
  assert(pops.length >= 5);
  for (const a of pops) {
    const href = a.getAttribute('href');
    const page = new JSDOM(fs.readFileSync('help.html', 'utf8'), { url: 'https://www.yogamomtalk.com/' + href, runScripts: 'outside-only' });
    page.window.eval(ymt);
    assert.match(page.window.document.querySelector('[data-count]').textContent, /^\d+ of \d+ listings match/, href);
  }
  z.value = '433';
  d.querySelector('[data-go="zip"]').click();
  assert.equal(d.getElementById('homezipmsg').textContent, 'A ZIP code has five digits.');
  assert(fs.existsSync('assets/us/z4.json'), 'the ZIP tables are on the site');
  const t = JSON.parse(fs.readFileSync('assets/us/z4.json', 'utf8'));
  assert.equal(t['43334'], '39117', 'a ZIP code finds its county (Marengo, Ohio is in Morrow County)');
}
console.log('My list and the front page boxes: ok');
