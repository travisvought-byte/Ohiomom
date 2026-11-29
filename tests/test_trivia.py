"""Reality Check, the daily trivia (scripts/trivia.py, assets/trivia.js, trivia.html).

The questions on file, the checks on them, the page built from approved days only, what it links to and loads, the
footer link and the privacy page's line that come and go with it, approving days, and the preview that stays out of the
repository. Run: python3 -m unittest tests.test_trivia
"""
import copy
import datetime
import json
import re
import subprocess
import sys
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import trivia  # noqa: E402
import trivia_preview  # noqa: E402
import ymt_build as build  # noqa: E402
import ymt_lib as lib  # noqa: E402


class Tags(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags = []

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))


def tags(html):
    p = Tags()
    p.feed(html)
    return p.tags


class DataTests(unittest.TestCase):
    def test_the_file_passes_its_checks(self):
        self.assertEqual(trivia.check(trivia.load()), [])

    def test_a_month_of_days_and_no_question_twice(self):
        data = trivia.load()
        self.assertGreaterEqual(len(data['days']), 30)
        ids = [q['id'] for d in data['days'] for q in d['questions']]
        self.assertEqual(len(ids), len(set(ids)))
        texts = [q['q'].lower() for d in data['days'] for q in d['questions']]
        self.assertEqual(len(texts), len(set(texts)), 'the same question twice')

    def test_each_day_has_one_easy_and_one_medium_question_a_show(self):
        for d in trivia.load()['days']:
            qs = d['questions']
            self.assertEqual([q['level'] for q in qs], list(trivia.LEVELS))
            self.assertEqual({qs[0]['show'], qs[1]['show']}, set(trivia.SHOWS))
            self.assertEqual({qs[2]['show'], qs[3]['show']}, set(trivia.SHOWS))

    def test_the_checks_catch_mistakes(self):
        good = trivia.load()
        cases = {
            'a day has five questions': lambda d: d['days'][0]['questions'].pop(),
            'easy, easy, medium, medium, hard': lambda d: d['days'][0]['questions'].reverse(),
            'four different answers': lambda d: d['days'][0]['questions'][0]['choices'].__setitem__(1, d['days'][0]['questions'][0]['choices'][0]),
            'answer is the number': lambda d: d['days'][0]['questions'][0].__setitem__('answer', 4),
            'https address': lambda d: d['days'][0]['questions'][0].__setitem__('source', 'http://example.com/'),
            'used twice': lambda d: d['days'][1]['questions'][0].__setitem__('id', d['days'][0]['questions'][0]['id']),
            'question mark': lambda d: d['days'][0]['questions'][0].__setitem__('q', 'Not a question'),
            'no < or >': lambda d: d['days'][0]['questions'][0].__setitem__('fact', 'A <b>bold</b> fact.'),
            'start (the date of day 1) is not set': lambda d: d['days'][0].__setitem__('approved', True),
            'approved must be true or false': lambda d: d['days'][0].__setitem__('approved', 'yes'),
        }
        for words, spoil in cases.items():
            data = copy.deepcopy(good)
            data['start'] = None
            spoil(data)
            self.assertTrue(any(words in e for e in trivia.check(data)), words)


class PageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = lib.load()
        cls.file = trivia.load()
        cls.days = [d['questions'] for d in cls.file['days'][:2]]  # as if the first two were approved
        cls.html = build.build_trivia(cls.data, cls.days, '2026-12-01')

    def test_the_game_starts_hidden_and_the_plain_list_shows(self):
        found = {a.get('id'): (t, a) for t, a in tags(self.html) if a.get('id')}
        self.assertIn('hidden', found['rc-game'][1])
        self.assertIn('hidden', found['rc-done'][1])
        self.assertNotIn('hidden', found['rc-all'][1])
        self.assertEqual(self.html.count('<details class="rcday">'), 2)
        self.assertEqual(self.html.count('<details class="rcanswer">'), 10, 'every answer is in a fold')

    def test_only_the_approved_days_are_on_the_page(self):
        holder = re.search(r'<script type="application/json" id="rc-data">(.*?)</script>', self.html, re.S).group(1)
        data = json.loads(holder)
        self.assertEqual(data['start'], (datetime.date(2026, 12, 1) - datetime.date(1970, 1, 1)).days)
        self.assertEqual(len(data['days']), 2)
        self.assertNotIn('preview', data)
        for later in self.file['days'][2:]:
            for q in later['questions']:
                self.assertNotIn(q['q'], holder)
                self.assertNotIn(build.esc(q['q']), self.html)

    def test_it_loads_nothing_from_elsewhere_and_asks_for_nothing(self):
        for tag, a in tags(self.html):
            if tag == 'link' and a.get('rel') == 'canonical':
                continue
            ref = a.get('src') or (a.get('href') if tag == 'link' else '') or ''
            self.assertFalse(ref.startswith(('http://', 'https://', '//')), f'external <{tag}> {ref}')
            self.assertNotIn(tag, ('iframe', 'form', 'input', 'select', 'img'))
        self.assertIn('<script src="assets/trivia.js"></script>', self.html)
        self.assertIn('<script src="assets/ymt.js"></script>', self.html, 'the visit counter, as on every page')

    def test_it_says_it_is_a_fan_quiz_and_how_to_report_a_wrong_answer(self):
        self.assertIn('It is not connected with CBS, Survivor or Big Brother', self.html)
        report = next(a['href'] for t, a in tags(self.html) if a.get('id') == 'rc-report')
        self.assertTrue(report.startswith(f"mailto:{self.data['site']['corrections_email']}?subject="), report)
        self.assertNotIn('&body=', report, 'the script adds the question')
        self.assertIn(f'href="{trivia.FIND_BINGO_LIVE}"', self.html)

    def test_no_ad(self):
        self.assertNotIn('<aside', self.html)
        self.assertNotIn('adsbygoogle', self.html)

    def test_no_page_and_no_link_until_a_day_is_approved(self):
        with mock.patch.object(trivia, 'live', return_value=False):
            foot = build.page(self.data, 'about.html', 'About', 'About.', '<p>x</p>')
            privacy = build.build_privacy(self.data)
        self.assertNotIn('trivia.html', foot)
        self.assertNotIn('Reality Check', privacy)
        self.assertIn('pages store nothing of their own on your device.', privacy)
        if not trivia.approved_days():
            self.assertNotIn('trivia.html', build.build_all(self.data))

    def test_the_footer_and_privacy_page_say_so_while_it_is_up(self):
        live = dict(self.file, start='2027-01-05')
        with mock.patch.object(trivia, 'live', return_value=True), mock.patch.object(trivia, 'load', return_value=live):
            foot = build.page(self.data, 'states/oh.html', 'Ohio', 'Ohio.', '<p>x</p>')
            privacy = build.build_privacy(self.data)
        self.assertIn('<a href="../trivia.html">Reality Check trivia</a>', foot)
        self.assertIn('trivia page keeps your scores, day by day, in this browser only', privacy)
        self.assertIn('Apart from the Reality Check scores below', privacy)
        self.assertIn('<time datetime="2027-01-05">', privacy, 'dated no earlier than day 1')


class ApproveTests(unittest.TestCase):
    def test_approving_days_and_day_one(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'trivia.json'
            path.write_text((ROOT / 'data' / 'trivia.json').read_text(encoding='utf-8'), encoding='utf-8')
            data = trivia.load(path)
            for d in data['days']:
                d['approved'] = False
            data['start'] = None
            path.write_text(json.dumps(data), encoding='utf-8')
            self.assertEqual(trivia.approve(path, 3, datetime.date(2026, 12, 1)), 3)
            data = trivia.load(path)
            self.assertEqual([d['approved'] for d in data['days'][:4]], [True, True, True, False])
            self.assertEqual(data['start'], '2026-12-01')
            self.assertEqual(trivia.approve(path, None, datetime.date(2026, 12, 9)), len(data['days']) - 3)
            data = trivia.load(path)
            self.assertTrue(all(d['approved'] for d in data['days']))
            self.assertEqual(data['start'], '2026-12-01', 'day 1 stays where it was')
            self.assertEqual(trivia.check(data), [])
            self.assertEqual(len(trivia.approved_days(data)), len(data['days']))


class ScriptTests(unittest.TestCase):
    def test_it_sends_nothing_and_keeps_one_thing(self):
        js = (ROOT / trivia.JS).read_text(encoding='utf-8')
        for banned in ('fetch(', 'XMLHttpRequest', 'sendBeacon', 'document.cookie', 'sessionStorage', 'WebSocket',
                       'innerHTML', 'outerHTML', 'insertAdjacentHTML', 'document.write', 'eval(', 'http://'):
            self.assertNotIn(banned, js, banned)
        self.assertEqual(re.findall(r'localStorage\b', js), ['localStorage'], 'one place reaches the browser storage')
        self.assertIn("var KEY = 'ymt.rc';", js)


class PreviewTests(unittest.TestCase):
    def test_the_preview_has_every_day_and_stays_out_of_the_repository(self):
        page = trivia_preview.preview()
        data = json.loads(re.search(r'id="rc-data">(.*?)</script>', page, re.S).group(1))
        self.assertTrue(data['preview'])
        self.assertEqual(len(data['days']), len(trivia.load()['days']))
        self.assertIn('noindex', page)
        self.assertIn('<select id="rc-day">', page)
        run = subprocess.run([sys.executable, str(ROOT / 'scripts' / 'trivia_preview.py'), str(ROOT / 'preview.html')],
                             capture_output=True, text=True)
        self.assertNotEqual(run.returncode, 0)
        self.assertFalse((ROOT / 'preview.html').exists())


if __name__ == '__main__':
    unittest.main()
