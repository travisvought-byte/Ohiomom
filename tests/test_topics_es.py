"""Checks for the national guides in Spanish (es/help.html and es/help/<slug>.html, from data/ymt/topics-es.json):
every English plain guide has a Spanish twin built with lang="es", the two name each other with hreflang links and a
link at the top of the page, every figure is the English guide's, every outside link is an agency's own page listed
under the page's sources (and says "en inglés" when the page is in English), each source carries its checked date,
the pages read as ordinary guides, and the front page, the help page and OhioMom's Spanish pages lead to them.
Run: python3 -m unittest discover tests"""
import copy
import re
import sys
import unittest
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
ES = ymt_build.topics_es(DATA)
BASE = 'https://www.yogamomtalk.com/'
def checked_es(t):
    """When a Spanish guide's facts were checked: its English guide's own checked_on, else the guides' date."""
    return t.get('checked_on') or DATA['topics_es']['checked_on']


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags, self.headings, self.links, self.ids = [], [], [], set()
        self._h = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        self.tags.append((tag, a))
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


def read(rel):
    return (ROOT / rel).read_text(encoding='utf-8')


def parse(rel):
    p = Page()
    p.feed(read(rel))
    return p


def alternates(p):
    return {a['hreflang']: a['href'] for t, a in p.tags if t == 'link' and a.get('rel') == 'alternate'}


def main_of(rel):
    return re.search(r'<main id="main">(.*)</main>', read(rel), re.S).group(1)


class SpanishGuideTests(unittest.TestCase):
    def test_every_national_guide_has_a_spanish_twin(self):
        """Each English guide under help/ has es/help/<slug>.html, built from the data, in Spanish."""
        self.assertEqual({t['slug'] for t in TOPICS}, set(ES))
        files = ymt_build.build_all(DATA)
        for t in TOPICS:
            path = ymt_build.es_topic_path(t['slug'])
            with self.subTest(page=path):
                self.assertIn(path, files)
                self.assertEqual(read(path), files[path], f'{path} is out of date: run python3 scripts/ymt_build.py')
                html_tag = [a for tag, a in parse(path).tags if tag == 'html'][0]
                self.assertEqual(html_tag.get('lang'), 'es')
        self.assertIn(ymt_build.ES_HOME, files)
        self.assertEqual(read(ymt_build.ES_HOME), files[ymt_build.ES_HOME])

    def test_hreflang_pairs_and_language_links(self):
        """The English guide and its Spanish twin name each other (hreflang en, es and x-default, the same on both),
        and each page links to the other at the top of <main>."""
        for t in TOPICS:
            slug = t['slug']
            en, es = ymt_build.topic_path(slug), ymt_build.es_topic_path(slug)
            want = {'en': BASE + en, 'es': BASE + es, 'x-default': BASE + en}
            with self.subTest(guide=slug):
                self.assertEqual(alternates(parse(en)), want)
                self.assertEqual(alternates(parse(es)), want)
                self.assertTrue(main_of(en).lstrip().startswith('<nav class="langs" aria-label="Language">'))
                self.assertIn(f'<a lang="es" hreflang="es" href="../{es}">En español</a>', main_of(en))
                self.assertTrue(main_of(es).lstrip().startswith('<nav class="langs" aria-label="Idioma">'))
                self.assertIn(f'<a lang="en" hreflang="en" href="../../{en}">In English</a>', main_of(es))
                self.assertIn(f'<link rel="canonical" href="{BASE + es}">', read(es))

    def test_figures_are_the_english_guides(self):
        """No amount, percentage or year is translated from memory: the Spanish page shows the English guide's."""
        for t in TOPICS:
            en = re.sub(r'<[^>]+>', ' ', main_of(ymt_build.topic_path(t['slug'])))
            es = re.sub(r'<[^>]+>', ' ', main_of(ymt_build.es_topic_path(t['slug'])))
            with self.subTest(guide=t['slug']):
                self.assertEqual(sorted(set(re.findall(r'\$[\d,]+', es))), sorted(set(re.findall(r'\$[\d,]+', en))))
        text = re.sub(r'<[^>]+>', ' ', read('es/help/tax-credits.html'))
        for figure in ('$4,427', '$7,316', '$8,231', '$664', '$2,200', '$1,700', '$12,200', '$70,244'):
            self.assertIn(figure, text)
        self.assertIn('año tributario 2026', text)
        self.assertIn('$61,050', read('es/help/wic.html'))

    def test_outside_links_are_agency_pages_listed_as_sources(self):
        """Every outside link is a sister guide, a listing already on the site, or an agency page listed under the
        page's sources; every link to a page that is not in Spanish says so, and every source keeps its checked date."""
        spanish = DATA['topics_es']['spanish_pages']
        guides = {g[1] for g in ymt_build.GUIDES.values()} | set(ymt_build.SISTER_PAGES.values())
        reused = {r['url'] for r in DATA['resources']} | {u for r in DATA['resources'] for u in r['sources']}
        reused |= {link['url'] for r in DATA['resources'] for link in r.get('links', [])}
        reused |= {w['url'] for w in DATA['topics_es']['listings'].values() if w.get('url')}
        reused |= {u for w in DATA['topics_es']['listings'].values() for u in w.get('sources', [])}
        reused |= {x['url'] for w in DATA['topics_es']['listings'].values() for x in w.get('links', [])}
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
        for t in TOPICS:
            path = ymt_build.es_topic_path(t['slug'])
            main = main_of(path)
            sources = re.search(r'<section class="wrap slim" id="sources">(.*?)</section>', main, re.S).group(1)
            items = re.findall(r'<li>(.*?)</li>', sources)
            listed = set(re.findall(r'href="(https://[^"]+)"', sources))
            with self.subTest(page=path):
                self.assertEqual(len(items), len(ES[t['slug']]['sources']))
                for item in items:
                    self.assertTrue(item.endswith(f'revisado el {lib.fecha(checked_es(t))}'), item)
                    url = re.search(r'href="([^"]+)"', item).group(1)
                    self.assertEqual('(en inglés)' in item, url not in spanish, item)
                self.assertTrue(any(u in spanish for u in listed) or t['slug'] in ('wic', 'school-meals', 'child-support', 'child-care-help', 'leave-at-work', 'kids-health-coverage', 'cash-help'),
                                f'{path}: links an agency page in Spanish where the agency has one')
            body = re.sub(r'<section class="wrap slim" id="sources">.*?</section>', '', main, flags=re.S)
            for m in re.finditer(r'<a href="(https://[^"]+)"([^>]*)>(.*?)</a>(.{0,12})', body):
                href, attrs, label, after = m.groups()
                with self.subTest(page=path, href=href):
                    if href in guides:
                        self.assertIn('(en inglés)', after + label)
                        continue
                    if href not in reused:
                        self.assertIn(urlparse(href).hostname, ymt_validate.TOPIC_HOSTS_ES)
                        self.assertIn(href, listed)
                    # A diabetes camp whose own page is in Spanish (data/ymt/diabetes-camps.json url_es) needs no "(en inglés)".
                    in_spanish = href in {c['url'] for c in DATA['dcamps']['camps'] if c.get('url_es')}
                    if href not in spanish and not in_spanish and 'class="btn' not in attrs and not re.fullmatch(r'\d+', label):
                        self.assertIn('(en inglés)', after + label, f'{path}: {label}')
                    if 'class="btn' in attrs and href not in spanish:
                        self.assertIn('(en inglés)', label)

    def test_reads_as_an_ordinary_guide(self):
        """No quick exit, no crisis box and no ads; the footer keeps the Google ads and cookies line, in Spanish."""
        for rel in [ymt_build.ES_HOME] + [ymt_build.es_topic_path(t['slug']) for t in TOPICS]:
            text = read(rel)
            with self.subTest(page=rel):
                self.assertNotIn('data-exit', text)
                self.assertNotIn('class="need urgent"', text)
                hero = re.search(r'<section class="hero slim">.*?</section>', text, re.S).group(0)
                self.assertNotRegex(hero, r'(?i)crisis|988|911|línea de ayuda')
                self.assertNotIn('ad-slot', text)
                self.assertNotIn('adsbygoogle', text)
                foot = text[text.index('<footer class="foot">'):]
                self.assertIn('Cualquier anuncio viene de Google, puede usar cookies y lleva la etiqueta Anuncio.', foot)
                self.assertNotIn('name="robots" content="noindex"', text)

    def test_headings_links_and_labels(self):
        for rel in [ymt_build.ES_HOME] + [ymt_build.es_topic_path(t['slug']) for t in TOPICS]:
            p, text = parse(rel), read(rel)
            with self.subTest(page=rel):
                levels = [h for h, _ in p.headings]
                self.assertEqual(levels.count(1), 1)
                last = 0
                for level in levels:
                    self.assertLessEqual(level, last + 1, f'{rel}: heading jumps from h{last} to h{level}')
                    last = level
                for href in p.links:
                    if href.startswith('#'):
                        self.assertIn(href[1:], p.ids, f'{rel}: {href}')
                    elif not href.startswith(('https://', 'tel:', 'mailto:')):
                        self.assertTrue(((ROOT / rel).parent / href.split('#')[0]).resolve().is_file(), f'{rel}: {href}')
                for tag in re.findall(r'<svg\b[^>]*>', text):
                    self.assertIn('aria-hidden="true"', tag)
                labels = [a.get('aria-label') for t, a in p.tags if a.get('aria-label')]
                self.assertNotIn('Main', labels)
                self.assertIn('Principal', labels)
                self.assertIn('Saltar al contenido', text)
                meta = {a.get('property') or a.get('name'): a.get('content') for t, a in p.tags if t == 'meta'}
                self.assertTrue(ymt_build.fits(meta['description']), rel)
                self.assertRegex(meta['og:image:alt'], r'ayuda para mamás')
                for label in re.findall(r'<a [^>]*>([^<]*)</a>', text):
                    self.assertNotIn(label.strip().lower(), ('aquí', 'clic aquí', 'haga clic aquí', 'más', 'enlace'), rel)

    def test_landing_page_links_every_guide_and_ohio(self):
        text = read(ymt_build.ES_HOME)
        for t in TOPICS:
            self.assertIn(f'href="help/{t["slug"]}.html"', text)
        self.assertIn('href="../ohio/es/help.html"', text)

    def test_home_help_page_ohio_and_sitemap_lead_to_the_spanish_guides(self):
        home = read('index.html')
        self.assertIn('<nav class="langs" aria-label="Language">', home)
        self.assertIn('<a lang="es" hreflang="es" href="es/help.html">', home)
        self.assertIn('<p lang="es"><a href="es/help.html" hreflang="es">Estas guías en español</a></p>', read('help.html'))
        for rel, href in (('ohio/es/help.html', '../../es/help.html'),
                          *((f'ohio/es/help/{p}.html', '../../../es/help.html')
                            for p in ('bills', 'housing', 'pregnancy-baby', 'single-parent'))):
            with self.subTest(page=rel):
                self.assertIn(f'<a href="{href}">Vea nuestras guías nacionales en español</a>', read(rel))
                self.assertTrue(((ROOT / rel).parent / href).resolve().is_file())
        for rel in ('ohio/help.html', 'ohio/so/help.html'):
            self.assertNotIn('i18n-national', read(rel), f'{rel}: only the Spanish pages point to the Spanish guides')
        sitemap = read('sitemap.xml')
        by = {ymt_build.es_topic_path(t['slug']): t for t in TOPICS}
        for rel in [ymt_build.ES_HOME] + list(by):
            # The newest checked date the page prints: the guide's own, or the by-state list's on the pregnancy guide.
            when = checked_es(by[rel]) if rel in by else DATA['topics_es']['checked_on']
            if rel == ymt_build.es_topic_path('pregnancy-coverage'):
                when = max(when, DATA['postpartum']['checked_on'])
            self.assertIn(f'<loc>{BASE}{rel}</loc><lastmod>{when}</lastmod>', sitemap)

    def test_validator_refuses_a_changed_figure_or_a_link_off_agency_sites(self):
        def problems(data):
            errors = []
            ymt_validate.check_topics_es(data, errors)
            return errors
        self.assertEqual(problems(DATA), [])
        bad = copy.deepcopy(DATA)
        tax = next(t for t in bad['topics_es']['topics'] if t['slug'] == 'tax-credits')
        tax['glance'][0] = tax['glance'][0].replace('$4,427', '$4,428')
        wic = next(t for t in bad['topics_es']['topics'] if t['slug'] == 'wic')
        wic['lede'] += ' Vea [esto](https://example.com/pagina).'
        wic['steps'].pop()
        bad['topics_es']['topics'] = [t for t in bad['topics_es']['topics'] if t['slug'] != 'teen-parents']
        found = '\n'.join(problems(bad))
        self.assertIn('topic-es tax-credits: figures differ from the English guide', found)
        self.assertIn("https://example.com/pagina is not an agency's own website", found)
        self.assertIn('topic-es wic: steps has 3 items, the English guide 4', found)
        self.assertIn('topic teen-parents: no Spanish twin', found)


if __name__ == '__main__':
    unittest.main()
