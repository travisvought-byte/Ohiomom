"""Checks for the plain guides to programs (help/<slug>.html, from data/ymt/topics.json): each page is built and
linked from where a reader looks for it, every outside link goes to an agency's own website and is listed under the
page's sources, the page reads as an ordinary guide (no crisis box or quick exit), and its headings and links work.
Run: python3 -m unittest discover tests"""
import copy
import io
import re
import sys
import unittest
from contextlib import redirect_stdout
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import ymt_build  # noqa: E402
import ymt_lib as lib  # noqa: E402
import ymt_validate  # noqa: E402

DATA = lib.load()
TOPICS = ymt_build.topics(DATA)
WANTED = {'wic', 'school-meals', 'child-support', 'pregnancy-coverage', 'tax-credits', 'teen-parents', 'immigrant-families',
          'child-care-help', 'leave-at-work', 'kids-health-coverage', 'cash-help', 'diabetes'}


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.headings, self.links, self.ids, self.text = [], [], set(), []
        self._h = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if a.get('id'):
            self.ids.add(a['id'])
        if re.fullmatch(r'h[1-6]', tag):
            self._h = [int(tag[1]), '']
        if tag == 'a' and a.get('href'):
            self.links.append(a['href'])

    def handle_endtag(self, tag):
        if self._h and tag == f'h{self._h[0]}':
            self.headings.append(tuple(self._h))
            self._h = None

    def handle_data(self, data):
        if self._h:
            self._h[1] += data
        self.text.append(data)


def read(rel):
    return (ROOT / rel).read_text(encoding='utf-8')


def parse(rel):
    p = Page()
    p.feed(read(rel))
    return p


class TopicPageTests(unittest.TestCase):
    def test_every_wanted_guide_is_built(self):
        self.assertEqual({t['slug'] for t in TOPICS}, WANTED)
        files = ymt_build.build_all(DATA)
        for t in TOPICS:
            path = ymt_build.topic_path(t['slug'])
            with self.subTest(page=path):
                self.assertIn(path, files)
                self.assertEqual(read(path), files[path], f'{path} is out of date: run python3 scripts/ymt_build.py')

    def test_linked_from_help_home_states_counties_and_sitemap(self):
        help_page, home = read('help.html'), read('index.html')
        sitemap = read('sitemap.xml')
        county = read('states/oh/morrow-county.html')
        for t in TOPICS:
            path = ymt_build.topic_path(t['slug'])
            with self.subTest(page=path):
                self.assertIn(f'href="{path}"', help_page)
                self.assertIn(f'href="{path}"', home)
                self.assertIn(f'href="../../{path}"', county)
                # The newest checked date the page prints: the guide's own, or the by-state list's on the pregnancy guide.
                when = max(ymt_build.topic_checked(DATA, t), DATA['postpartum']['checked_on']) if t['slug'] == 'pregnancy-coverage' \
                    else ymt_build.topic_checked(DATA, t)
                self.assertIn(f'<loc>https://www.yogamomtalk.com/{path}</loc><lastmod>{when}</lastmod>', sitemap)
        # Each state page offers the guides under the need they belong to.
        for s in DATA['states']:
            text = read(f'states/{s["abbr"].lower()}.html')
            for sid, slugs in ymt_build.TOPIC_NOTES.items():
                row = re.search(rf'<details class="need" id="{sid}">.*?(?=<details class="need"|</main>)', text, re.S).group(0)
                for slug in slugs:
                    self.assertIn(f'href="../help/{slug}.html"', row, f'{s["abbr"]} {sid} {slug}')

    def test_outside_links_are_agency_sites_listed_as_sources(self):
        for t in TOPICS:
            path = ymt_build.topic_path(t['slug'])
            p = parse(path)
            main = re.search(r'<main id="main">(.*)</main>', read(path), re.S).group(1)
            sources = re.search(r'<section class="wrap slim" id="sources">(.*?)</section>', main, re.S)
            self.assertIsNotNone(sources, path)
            self.assertIn(f'Checked {lib.pretty_date(ymt_build.topic_checked(DATA, t))}', sources.group(1))
            listed = set(re.findall(r'href="(https://[^"]+)"', sources.group(1)))
            guides = {g[1] for g in ymt_build.GUIDES.values()} | set(ymt_build.SISTER_PAGES.values())
            reused = {r['url'] for r in DATA['resources']} | {u for r in DATA['resources'] for u in r['sources']}
            reused |= {link['url'] for r in DATA['resources'] for link in r.get('links', [])}
            # The child care list links each state's agency page, which data/ymt/childcare.json and its checks cover.
            reused |= {e['page'] for e in DATA['childcare']['states'].values() if e.get('page')}
            # The paid leave list links each state program's own page, which data/ymt/paidleave.json and its checks cover.
            reused |= {e['page'] for e in DATA['paidleave']['states'].values()}
            # The kids' coverage list links each state program's page and apply page, which data/ymt/chip.json and its checks cover.
            reused |= {u for e in DATA['chip']['states'].values() for u in (e['page'], e.get('apply_url')) if u}
            # The cash help lists link each state's TANF pages and the tribal programs, which data/ymt/tanf.json and its checks cover.
            reused |= {u for e in DATA['tanf']['states'].values() for k in ('program_url', 'program2_url', 'benefits_url', 'offices_url')
                           for u in [e.get(k)] if u}
            reused |= {u for e in DATA['tanf']['states'].values() for tr in e.get('tribal', [])
                           for u in [tr['url']] + [x[1] for x in tr.get('programs', [])]}
            # The diabetes camps list links each camp's own page, which data/ymt/diabetes-camps.json and its checks cover.
            reused |= {u for c in DATA['dcamps']['camps'] for u in [c['url']] + c['sources']}
            for href in re.findall(r'href="(https://[^"]+)"', main):
                with self.subTest(page=path, href=href):
                    if href in guides or href in reused:
                        continue  # a sister guide, or a listing already on the site with its own sources
                    self.assertIn(urlparse(href).hostname, ymt_validate.TOPIC_HOSTS)
                    self.assertIn(href, listed)
            self.assertGreaterEqual(len(listed), 2, path)
            self.assertTrue(any(h in p.links for h in guides), f'{path}: routes the reader to a sister guide')

    def test_reads_as_an_ordinary_guide(self):
        """No quick exit and no crisis box at the top (the owner's request, November 28, 2026)."""
        for t in TOPICS:
            text = read(ymt_build.topic_path(t['slug']))
            with self.subTest(page=t['slug']):
                self.assertNotIn('data-exit', text)
                self.assertNotIn('class="need urgent"', text)
                hero = re.search(r'<section class="hero slim">.*?</section>', text, re.S).group(0)
                self.assertNotRegex(hero, r'(?i)crisis|988|911|hotline')
                self.assertNotIn('name="robots" content="noindex"', text)

    def test_headings_links_and_icons(self):
        for t in TOPICS:
            path = ymt_build.topic_path(t['slug'])
            p, text = parse(path), read(path)
            with self.subTest(page=path):
                levels = [h for h, _ in p.headings]
                self.assertEqual(levels.count(1), 1)
                last = 0
                for level in levels:
                    self.assertLessEqual(level, last + 1, f'{path}: heading jumps from h{last} to h{level}')
                    last = level
                for href in p.links:
                    if href.startswith('#'):
                        self.assertIn(href[1:], p.ids, f'{path}: {href}')
                    elif not href.startswith(('https://', 'tel:', 'mailto:')):
                        target = (ROOT / path).parent / href.split('#')[0]
                        self.assertTrue(target.resolve().is_file(), f'{path}: {href}')
                for tag in re.findall(r'<svg\b[^>]*>', text):
                    self.assertIn('aria-hidden="true"', tag)
                for label in re.findall(r'<a [^>]*>([^<]*)</a>', text):
                    self.assertNotIn(label.strip().lower(), ('click here', 'here', 'link', 'more'), path)
                self.assertTrue(ymt_build.fits(t['desc']))

    def test_validator_refuses_links_off_agency_sites(self):
        """A link to a site other than an agency's own, or one not listed under the page's sources, is refused."""
        def problems(data):
            errors = []
            ymt_validate.check_topics(data, errors)
            return errors
        self.assertEqual(problems(DATA), [])
        bad = copy.deepcopy(DATA)
        bad['topics']['topics'][0]['lede'] += ' See [this](https://example.com/page).'
        bad['topics']['topics'][1]['cards'].append({'id': 'x', 'name': 'x', 'org': 'x', 'what': 'x', 'how': 'x',
                                                   'url': 'https://www.irs.gov/not-a-source', 'sources': ['https://www.irs.gov/not-a-source']})
        bad['topics']['topics'][2]['routes'].append(['pin', 'x', '[x](guide:nowhere)'])
        found = '\n'.join(problems(bad))
        self.assertIn("https://example.com/page is not an agency's own website", found)
        self.assertIn('https://www.irs.gov/not-a-source is linked but not listed', found)
        self.assertIn('no sister guide guide:nowhere', found)

    def test_tax_figures_are_for_tax_year_2026(self):
        """The amounts on the tax credits guide are the 2026 ones the IRS published (Rev. Proc. 2025-32 and its EITC
        tables), and the page says which year they are for."""
        text = re.sub(r'<[^>]+>', ' ', read('help/tax-credits.html'))
        for figure in ('$4,427', '$7,316', '$8,231', '$664', '$2,200', '$1,700', '$12,200'):
            self.assertIn(figure, text)
        self.assertIn('tax year 2026', text)

    def test_medicaid_after_pregnancy_by_state(self):
        """Every state page says how long Medicaid lasts there after the pregnancy ends, with its official source and
        date, or says to ask the state's Medicaid agency; the guide (and its Spanish twin) lists every state and links
        each to its page. Lengths come only from data/ymt/postpartum.json."""
        pp = DATA['postpartum']
        checked = lib.pretty_date(pp['checked_on'])
        for s in DATA['states']:
            text = read(f'states/{s["abbr"].lower()}.html')
            row = re.search(r'<details class="need" id="pregnancy-baby">.*?(?=<details class="need"|</section>)', text, re.S).group(0)
            e = pp['states'].get(s['abbr'])
            with self.subTest(state=s['abbr']):
                self.assertIn('help/pregnancy-coverage.html#by-state', row)
                if e:
                    self.assertIn(f'covered for {ymt_build.pp_length(e)} after the pregnancy ends', row)
                    self.assertIn(f'href="{pp["sources"][e["source"]]["url"]}"', row)
                    self.assertIn(f'checked {checked}', row)
                else:
                    self.assertIn('Medicaid agency how long coverage lasts after pregnancy', row)
                hero = re.search(r'<section class="hero slim">.*?</section>', text, re.S).group(0)
                self.assertNotIn('After the baby comes', hero)
        for rel, lang in (('help/pregnancy-coverage.html', 'en'), ('es/help/pregnancy-coverage.html', 'es')):
            section = re.search(r'<section class="wrap slim" id="by-state">.*?</section>', read(rel), re.S).group(0)
            items = re.findall(r'<li><a href="[^"]*states/([a-z]{2})\.html"[^>]*>[^<]+</a>: <(?:span|strong)>([^<]+)<', section)
            with self.subTest(page=rel):
                self.assertEqual(len(items), len(DATA['states']))
                for code, length in items:
                    e = pp['states'].get(code.upper())
                    self.assertEqual(length, ymt_build.pp_length(e, lang) or (
                        'pregunte en la agencia de Medicaid del estado' if lang == 'es' else "ask the state's Medicaid agency"))
                self.assertIn(ymt_build.pp_summary(DATA, lang), section)

    def test_validator_refuses_an_unlisted_postpartum_source(self):
        bad = copy.deepcopy(DATA)
        bad['postpartum']['sources']['x'] = {'url': 'https://example.com/pp', 'name': 'x', 'name_es': 'x'}
        bad['postpartum']['states']['ZZ'] = {'months': 12, 'source': 'x'}
        bad['postpartum']['states']['OH'] = {'months': 12, 'days': 60, 'source': 'cms-2024'}
        errors = []
        ymt_validate.check_postpartum(bad, errors)
        found = '\n'.join(errors)
        self.assertIn("https://example.com/pp is not an agency's own website", found)
        self.assertIn('is not listed under the pregnancy-coverage guide', found)
        self.assertIn('postpartum ZZ: not a state code', found)
        self.assertIn('postpartum OH: give months or days', found)

    def test_child_care_help_by_state(self):
        """Every state page lists its own child care assistance program (data/ymt/childcare.json) in the single parent
        row, with the agency, its page, where to apply and the income limit where the agency states one; the guide and
        its Spanish twin list every state and link each to its page and its agency's page."""
        cc = DATA['childcare']
        self.assertEqual(len(cc['states']), len(DATA['states']))
        for s in DATA['states']:
            e = cc['states'][s['abbr']]
            text = read(f'states/{s["abbr"].lower()}.html')
            row = re.search(r'<details class="need" id="single-parent">.*?(?=<details class="need"|</section>)', text, re.S).group(0)
            card = re.search(rf'<article class="card" id="{s["abbr"].lower()}-ccdf">.*?</article>', row, re.S)
            with self.subTest(state=s['abbr']):
                self.assertIsNotNone(card)
                card = card.group(0)
                self.assertIn(ymt_build.esc(e['agency']), card)
                self.assertIn(cc['acf_source'], card)
                self.assertIn(f'Checked {lib.pretty_date(cc["checked_on"])}', card)
                if e.get('page'):
                    self.assertIn(f'href="{e["page"]}"', card)
                if e.get('apply_url') and e['apply_url'] != e.get('page'):
                    self.assertIn(f'href="{ymt_build.esc(e["apply_url"])}"', card)
                if e.get('phone'):
                    self.assertIn(f'Call {e["phone"]}', card)
                self.assertIn(ymt_build.esc(e['income']) if e.get('income') else 'Ask the agency about the income limit', card)
                # The state's own program comes before the national ChildCare.gov page for the state.
                self.assertLess(row.index(f'id="{s["abbr"].lower()}-ccdf"'), row.index(f'id="{s["abbr"].lower()}-childcare"'))
        for rel, lang in (('help/child-care-help.html', 'en'), ('es/help/child-care-help.html', 'es')):
            section = re.search(r'<section class="wrap slim" id="by-state">.*?</section>', read(rel), re.S).group(0)
            items = re.findall(r'<li><a href="[^"]*states/([a-z]{2})\.html"[^>]*>[^<]+</a>: (.*?)</li>', section)
            with self.subTest(page=rel):
                self.assertEqual(len(items), len(DATA['states']))
                for code, rest in items:
                    e = cc['states'][code.upper()]
                    if e.get('page'):
                        self.assertIn(f'href="{e["page"]}"', rest)
                    income = e.get('income_es' if lang == 'es' else 'income')
                    if income:
                        self.assertIn(ymt_build.esc(income), rest)
                with_income = sum(1 for e in cc['states'].values() if e.get('income'))
                self.assertIn(f' {with_income} ', section)

    def test_cash_help_by_state(self):
        """Every state page lists its own TANF cash help program (data/ymt/tanf.json) in the food and bills row, after SNAP
        and WIC, with ACF's list as its source; the guide and its Spanish twin list every state and the tribal programs."""
        t = DATA['tanf']
        self.assertEqual(len(t['states']), len(DATA['states']))
        for s in DATA['states']:
            e = t['states'][s['abbr']]
            text = read(f'states/{s["abbr"].lower()}.html')
            row = re.search(r'<details class="need" id="food-bills">.*?(?=<details class="need"|</section>)', text, re.S).group(0)
            card = re.search(rf'<article class="card" id="{s["abbr"].lower()}-tanf">.*?</article>', row, re.S)
            with self.subTest(state=s['abbr']):
                self.assertIsNotNone(card)
                card = card.group(0)
                self.assertIn(ymt_build.esc(e['program']), card)
                self.assertIn(t['acf_source'], card)
                self.assertIn(f'Checked {lib.pretty_date(t["checked_on"])}', card)
                self.assertNotIn('href="http://', card)
                if e.get('phone'):
                    self.assertIn(f'Call {e["phone"]}', card)
                if lib.https(e.get('benefits_url')):
                    self.assertIn(f'href="{ymt_build.esc(e["benefits_url"])}"', card)
                self.assertLess(row.index(f'id="{s["abbr"].lower()}-wic"'), row.index(f'id="{s["abbr"].lower()}-tanf"'))
        tribes = sum(len(e.get('tribal', [])) for e in t['states'].values())
        for rel in ('help/cash-help.html', 'es/help/cash-help.html'):
            text = read(rel)
            section = re.search(r'<section class="wrap slim" id="by-state">.*?</section>', text, re.S).group(0)
            items = re.findall(r'<li><a href="[^"]*states/([a-z]{2})\.html"[^>]*>[^<]+</a>: (.*?)</li>', section)
            tribal = re.search(r'<section class="wrap slim" id="tribal">.*?</section>', text, re.S).group(0)
            with self.subTest(page=rel):
                self.assertEqual(len(items), len(DATA['states']))
                self.assertNotIn('href="http://', section + tribal)
                for code, rest in items:
                    e = t['states'][code.upper()]
                    if lib.https(e['program_url']):
                        self.assertIn(f'href="{ymt_build.esc(e["program_url"])}"', rest)
                    if e.get('tribal'):
                        self.assertIn(f'href="#tribal-{code}"', rest)
                        self.assertIn(f'id="tribal-{code}"', tribal)
                self.assertEqual(tribal.count('<li>'), tribes)

    def test_validator_refuses_bad_tanf_entries(self):
        bad = copy.deepcopy(DATA)
        bad['tanf']['states']['ZZ'] = {'program': 'x', 'agency': 'x', 'agency_url': 'http://x.example', 'program_url': 'http://y.example'}
        bad['tanf']['states']['OH'] = dict(bad['tanf']['states']['OH'], phone='(844) 640-6446', benefits_label='')
        bad['tanf']['acf_source'] = 'https://example.org/tanf'
        errors = []
        ymt_validate.check_tanf(bad, errors)
        found = '\n'.join(errors)
        self.assertIn('tanf ZZ: not a state code', found)
        self.assertIn('tanf ZZ: neither the program page nor the agency site is https', found)
        self.assertIn('tanf OH: phone must be NNN-NNN-NNNN', found)
        self.assertIn('tanf OH: benefits_url and benefits_label go together', found)
        self.assertIn('tanf: acf_source is not on acf.gov', found)

    def test_heating_help_by_state(self):
        """Every state page lists its own LIHEAP office (data/ymt/liheap.json) in the food and bills row, before the
        national energy help line, with ACF's listing as its source and no staff names."""
        h = DATA['liheap']
        self.assertEqual(len(h['states']), len(DATA['states']))
        for s in DATA['states']:
            e = h['states'][s['abbr']]
            text = read(f'states/{s["abbr"].lower()}.html')
            row = re.search(r'<details class="need" id="food-bills">.*?(?=<details class="need"|</section>)', text, re.S).group(0)
            card = re.search(rf'<article class="card" id="{s["abbr"].lower()}-liheap">.*?</article>', row, re.S)
            with self.subTest(state=s['abbr']):
                self.assertIsNotNone(card)
                card = card.group(0)
                self.assertIn(ymt_build.esc(e['agency']), card)
                self.assertIn(h['acf_source'], card)
                self.assertIn(f'Checked {lib.pretty_date(h["checked_on"])}', card)
                self.assertNotIn('href="http://', card)
                self.assertIn(f'Call {e.get("public_phone") or e["tel"][0]}', card)
                self.assertLess(row.index(f'id="{s["abbr"].lower()}-liheap"'), row.index(f'id="{s["abbr"].lower()}-energy"'))

    def test_validator_refuses_bad_liheap_entries(self):
        bad = copy.deepcopy(DATA)
        bad['liheap']['states']['ZZ'] = {'agency': 'x'}
        bad['liheap']['states']['OH'] = dict(bad['liheap']['states']['OH'], public_phone='1-800-282-0880', coordinator='A Person')
        errors = []
        ymt_validate.check_liheap(bad, errors)
        found = '\n'.join(errors)
        self.assertIn('liheap ZZ: not a state code', found)
        self.assertIn('liheap ZZ: needs the public line or the office phone', found)
        self.assertIn('liheap OH: 1-800-282-0880 must be NNN-NNN-NNNN', found)
        self.assertIn('liheap OH: staff names and work emails stay out', found)

    def test_validator_refuses_bad_child_care_entries(self):
        bad = copy.deepcopy(DATA)
        bad['childcare']['states']['ZZ'] = {'program': 'x', 'agency': 'x', 'acf': {'office': 'x'}, 'page': 'https://example.com/cc'}
        bad['childcare']['states']['OH'] = dict(bad['childcare']['states']['OH'], phone='1-800-CHILD', income_es='')
        bad['childcare']['states']['TX'] = dict(bad['childcare']['states']['TX'], apply_url='https://apply.example.org/')
        errors = []
        ymt_validate.check_childcare(bad, errors)
        found = '\n'.join(errors)
        self.assertIn('childcare ZZ: not a state code', found)
        self.assertIn('https://example.com/cc is not a government site', found)
        self.assertIn('childcare OH: phone must be NNN-NNN-NNNN', found)
        self.assertIn('childcare OH: income and income_es go together', found)
        self.assertIn('https://apply.example.org/ is neither a government site nor a known state apply portal', found)

    def test_paid_leave_by_state(self):
        """Every state page says in its pregnancy and new baby row whether the state has a paid family leave program
        (data/ymt/paidleave.json): the program, its page, its weeks to bond with a new child and the day it was checked,
        or, for a state with none, what the Department of Labor says and the guide's part on FMLA leave. The guide and
        its Spanish twin list every state with a program, each linked to its state page and its program's page."""
        pl = DATA['paidleave']
        self.assertEqual(len(pl['states']), 14)  # 13 states and D.C., as the Department of Labor counts them
        for s in DATA['states']:
            text = read(f'states/{s["abbr"].lower()}.html')
            row = re.search(r'<details class="need" id="pregnancy-baby">.*?(?=<details class="need"|</section>)', text, re.S).group(0)
            e = pl['states'].get(s['abbr'])
            with self.subTest(state=s['abbr']):
                self.assertIn('<strong>Paid leave:</strong>', row)
                if e:
                    self.assertIn(f'href="{e["page"]}"', row)
                    self.assertIn(f'pays up to {e["weeks"]} weeks to bond with a new child', row)
                    self.assertIn(f'Checked {lib.pretty_date(pl["checked_on"])}', row)
                    self.assertIn('help/leave-at-work.html#by-state', row)
                else:
                    self.assertIn('help/leave-at-work.html#fmla', row)
                    self.assertNotIn('pays up to', row)
        for rel, lang in (('help/leave-at-work.html', 'en'), ('es/help/leave-at-work.html', 'es')):
            section = re.search(r'<section class="wrap slim" id="by-state">.*?</section>', read(rel), re.S).group(0)
            codes = re.findall(r'<li><a href="[^"]*states/([a-z]{2})\.html"', section)
            with self.subTest(page=rel):
                self.assertEqual(sorted(c.upper() for c in codes), sorted(pl['states']))
                for e in pl['states'].values():
                    self.assertIn(f'href="{e["page"]}"', section)
                    self.assertIn(ymt_build.esc(e['note_es' if lang == 'es' else 'note']), section)

    def test_validator_refuses_bad_paid_leave_entries(self):
        bad = copy.deepcopy(DATA)
        bad['paidleave']['states']['ZZ'] = {'program': 'x', 'agency': 'x', 'page': 'https://example.com/pl', 'weeks': 12,
                                            'note': 'x', 'note_es': 'x'}
        bad['paidleave']['states']['CA'] = dict(bad['paidleave']['states']['CA'], weeks='eight', note_es='')
        bad['paidleave']['states']['MD'] = dict(bad['paidleave']['states']['MD'], starts_es='')
        errors = []
        ymt_validate.check_paidleave(bad, errors)
        found = '\n'.join(errors)
        self.assertIn('paidleave ZZ: not a state code', found)
        self.assertIn("https://example.com/pl is not the program's own government site", found)
        self.assertIn('paidleave CA: weeks is a whole number of weeks', found)
        self.assertIn('paidleave CA: missing note_es', found)
        self.assertIn('paidleave MD: starts and starts_es go together', found)

    def test_kids_health_coverage_by_state(self):
        """Every state with an entry in data/ymt/chip.json shows its own children's Medicaid and CHIP program as the
        health coverage card in its pregnancy and new baby row, with the agency, its page, where to apply, the phone and
        the income limit where the state's page states one; a state with no entry keeps the national Insure Kids Now card.
        The Spanish state page carries the same program, and the guide and its Spanish twin list every state with an
        entry and name the ones without."""
        c = DATA['chip']
        self.assertEqual(len(c['states']) + len(c['missing']), len(DATA['states']))
        for s in DATA['states']:
            st = s['abbr'].lower()
            e = c['states'].get(s['abbr'])
            text = read(f'states/{st}.html')
            row = re.search(r'<details class="need" id="pregnancy-baby">.*?(?=<details class="need"|</section>)', text, re.S).group(0)
            card = re.search(rf'<article class="card" id="{st}-coverage">.*?</article>', row, re.S)
            with self.subTest(state=s['abbr']):
                self.assertIsNotNone(card)
                card = card.group(0)
                if not e:
                    self.assertNotIn('Health coverage for kids in', card)
                    self.assertNotIn('id="seguro-ninos"', read(f'es/latino/{st}.html'))
                    continue
                where = 'the District of Columbia' if s['abbr'] == 'DC' else s['name']
                self.assertIn(f'Health coverage for kids in {ymt_build.esc(where)}', card)
                self.assertIn(ymt_build.esc(e['agency']), card)
                self.assertIn(f'href="{ymt_build.esc(e["page"])}"', card)
                self.assertIn(c['federal_source'], card)
                if e.get('apply_url') and e['apply_url'] != e['page']:
                    self.assertIn(f'href="{ymt_build.esc(e["apply_url"])}"', card)
                if e.get('phone'):
                    self.assertIn(f'Call {e["phone"]}', card)
                self.assertIn(ymt_build.esc(e['income']) if e.get('income') else 'Ask the agency about the income limit', card)
                es = re.search(r'<section class="wrap slim" id="seguro-ninos">.*?</section>', read(f'es/latino/{st}.html'), re.S)
                self.assertIsNotNone(es)
                es = es.group(0)
                self.assertIn(f'<h2>Seguro médico para niños en {ymt_build.esc(s["name"])}</h2>', es)
                self.assertIn(f'href="{ymt_build.esc(e["page"])}"', es)
                self.assertIn('es/help/kids-health-coverage.html#by-state', es)
                self.assertIn(ymt_build.esc(e['income_es']) if e.get('income_es') else 'Pregunte en la agencia', es)
                if e.get('phone'):
                    self.assertIn(f'Llamar al {e["phone"]}', es)
        for rel, lang in (('help/kids-health-coverage.html', 'en'), ('es/help/kids-health-coverage.html', 'es')):
            section = re.search(r'<section class="wrap slim" id="by-state">.*?</section>', read(rel), re.S).group(0)
            items = re.findall(r'<li><a href="[^"]*states/([a-z]{2})\.html"[^>]*>[^<]+</a>: (.*?)</li>', section)
            with self.subTest(page=rel):
                self.assertEqual(sorted(code.upper() for code, _ in items), sorted(c['states']))
                for code, rest in items:
                    e = c['states'][code.upper()]
                    self.assertIn(f'href="{ymt_build.esc(e["page"])}"', rest)
                    income = e.get('income_es' if lang == 'es' else 'income')
                    if income:
                        self.assertIn(ymt_build.esc(income), rest)
                with_income = sum(1 for e in c['states'].values() if e.get('income'))
                self.assertIn(f' {with_income} ', section)
                for st in c['missing']:
                    self.assertIn(ymt_build.esc(next(s['name'] for s in DATA['states'] if s['abbr'] == st)), section)

    def test_validator_refuses_bad_chip_entries(self):
        bad = copy.deepcopy(DATA)
        bad['chip']['states']['ZZ'] = {'program': 'x', 'agency': 'x', 'page': 'https://example.com/kids'}
        bad['chip']['states']['OH'] = dict(bad['chip']['states']['OH'], phone='1-800-KIDS', income_es='', income='x')
        bad['chip']['states']['TX'] = dict(bad['chip']['states']['TX'], apply_url='https://apply.example.org/')
        bad['chip']['missing'] = dict(bad['chip']['missing'], OH='x')
        errors = []
        ymt_validate.check_chip(bad, errors)
        found = '\n'.join(errors)
        self.assertIn('chip ZZ: not a state code', found)
        self.assertIn('https://example.com/kids is not a government site', found)
        self.assertIn('chip OH: phone must be NNN-NNN-NNNN', found)
        self.assertIn('chip OH: income and income_es go together', found)
        self.assertIn('chip OH: both listed and missing', found)
        self.assertIn('https://apply.example.org/ is neither a government site nor a known state apply portal', found)

    def test_validator_passes(self):
        with redirect_stdout(io.StringIO()):
            ymt_validate.main()


if __name__ == '__main__':
    unittest.main()
