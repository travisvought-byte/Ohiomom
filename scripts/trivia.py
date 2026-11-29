#!/usr/bin/env python3
"""Reality Check: five Survivor and Big Brother questions a day, on trivia.html.

Asked for on November 29, 2026, as a little time waster for older visitors built around shows Deborah likes ("Give us
some facts"). How it works:

- **Five a day, the same for everyone.** Each day is two easy questions, two medium and one hard: an easy and a
  medium one about each show, then a hard one that takes turns between them. data/trivia.json holds the days in order.
  Only days marked `approved` are ever written into a page, and there is no page, and no link to one, until one is.
- **Which day is today.** `start` in the data file is the date of day 1, set when the first days are approved. The
  page's script counts the days on the visitor's own calendar from there, so everyone gets the same five on the same
  day. After the last approved day it starts again at the first, still counting up, so add days before it runs out.
- **A fact with every answer.** Pick an answer and the page says whether it was right, gives the right one if not, a
  fact, and where the question was checked. There is no timer. At the end: the score, the streak, a line to share
  that gives away no answers, and every question with its answer.
- **What it keeps.** The scores, day by day, stay in this browser only (localStorage, one key, `ymt.rc`), so a visitor
  can see her streak and pick up where she left off. Nothing is sent. The privacy page says so while the page exists.
- **Without scripts** the page lists every approved day, each answer tucked in a fold.
- **Not CBS.** The page says it is a fan quiz, not connected with CBS or either show, and uses no logos or pictures.
  "Report a wrong answer" opens the visitor's own email app.

    python3 scripts/trivia.py --check           check data/trivia.json
    python3 scripts/trivia.py --approve         approve every waiting day (sets day 1 to today if not yet set)
    python3 scripts/trivia.py --approve 7       approve the next 7 waiting days
    python3 scripts/trivia_preview.py ../rc.html   a page to play any day, approved or not, outside the repository
"""
import datetime
import json
import re
import sys
from functools import lru_cache
from html import escape as esc
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TRIVIA = ROOT / 'data' / 'trivia.json'
JS = 'assets/trivia.js'
PATH = 'trivia.html'
NAME = 'Reality Check'
SHOWS = {'survivor': 'Survivor', 'bigbrother': 'Big Brother'}
LEVELS = ('easy', 'easy', 'medium', 'medium', 'hard')
QUESTION_KEYS = {'id', 'show', 'level', 'season', 'q', 'choices', 'answer', 'fact', 'source', 'source_name'}
FIND_BINGO_LIVE = 'https://www.findbingo.org/play/'
NOT_CBS = (f'{NAME} is a fan quiz. It is not connected with CBS, Survivor or Big Brother, and the show names belong to '
           'their owners.')


def load(path=None):
    return json.loads((path or TRIVIA).read_text(encoding='utf-8'))


def approved_days(data=None):
    """The approved days, in the order on file: each a list of five questions. An unapproved day is never written into a page."""
    data = load() if data is None else data
    return [d['questions'] for d in data['days'] if d.get('approved') is True]


@lru_cache(maxsize=None)
def live():
    """Whether trivia.html exists: the footer link and the privacy page's line depend on it. Read once per build."""
    return bool(approved_days())


def day_number(iso):
    """Days since 1 January 1970: how the page's script counts the visitor's calendar days."""
    return (datetime.date.fromisoformat(iso) - datetime.date(1970, 1, 1)).days


def check(data):
    """Everything wrong with the data file, as lines to print. An empty list means it is fine."""
    errors = []
    if set(data) != {'about', 'start', 'days'}:
        errors.append(f'the file holds about, start and days, not {sorted(data)}')
    start = data.get('start')
    if start is not None:
        try:
            datetime.date.fromisoformat(start)
        except (TypeError, ValueError):
            errors.append(f'start must be a date like 2026-12-01, or null: {start!r}')
    if any(d.get('approved') is True for d in data.get('days', [])) and start is None:
        errors.append('a day is approved but start (the date of day 1) is not set')
    seen = set()
    for n, day in enumerate(data.get('days', []), 1):
        where = f'day {n}'
        if set(day) != {'approved', 'questions'}:
            errors.append(f'{where}: a day holds approved and questions, not {sorted(day)}')
        if not isinstance(day.get('approved'), bool):
            errors.append(f'{where}: approved must be true or false')
        qs = day.get('questions', [])
        if len(qs) != 5:
            errors.append(f'{where}: a day has five questions, not {len(qs)}')
            continue
        if tuple(q.get('level') for q in qs) != LEVELS:
            errors.append(f'{where}: the questions go easy, easy, medium, medium, hard')
        if {qs[0].get('show'), qs[1].get('show')} != set(SHOWS) or {qs[2].get('show'), qs[3].get('show')} != set(SHOWS):
            errors.append(f'{where}: each show has one easy and one medium question')
        for k, q in enumerate(qs, 1):
            at = f'{where}, question {k} ({q.get("id")})'
            if set(q) != QUESTION_KEYS:
                errors.append(f'{at}: unexpected or missing fields {sorted(set(q) ^ QUESTION_KEYS)}')
            if not isinstance(q.get('id'), str) or not q.get('id'):
                errors.append(f'{at}: id is missing')
            elif q['id'] in seen:
                errors.append(f'{at}: the id {q["id"]} is used twice')
            seen.add(q.get('id'))
            if q.get('show') not in SHOWS:
                errors.append(f'{at}: show is one of {sorted(SHOWS)}')
            if q.get('season') is not None and not (isinstance(q['season'], int) and q['season'] > 0):
                errors.append(f'{at}: season is a season number or null')
            text = q.get('q')
            if not isinstance(text, str) or not text.strip().endswith('?'):
                errors.append(f'{at}: the question must end with a question mark')
            choices = q.get('choices')
            if (not isinstance(choices, list) or len(choices) != 4 or not all(isinstance(c, str) and c.strip() for c in choices)
                    or len({c.strip().lower() for c in choices}) != 4):
                errors.append(f'{at}: four different answers to choose from')
            if not isinstance(q.get('answer'), int) or isinstance(q.get('answer'), bool) or not 0 <= q['answer'] <= 3:
                errors.append(f'{at}: answer is the number of the right choice, 0 to 3')
            if not isinstance(q.get('fact'), str) or not q['fact'].strip():
                errors.append(f'{at}: every question comes with a fact')
            if not isinstance(q.get('source'), str) or not re.fullmatch(r'https://[^\s"<>]+', q['source']):
                errors.append(f'{at}: source is the https address where the question was checked')
            if not isinstance(q.get('source_name'), str) or not q['source_name'].strip():
                errors.append(f'{at}: source_name says what the source is')
            for field in ('q', 'fact', 'source_name'):
                if isinstance(q.get(field), str) and re.search(r'[<>]', q[field]):
                    errors.append(f'{at}: no < or > in {field}')
            if isinstance(choices, list) and any(isinstance(c, str) and re.search(r'[<>]', c) for c in choices):
                errors.append(f'{at}: no < or > in the choices')
    return errors


def page_data(days, start, preview=False):
    """What the page's script reads: day 1's day number and the days, each question in short keys."""
    out = {'start': day_number(start) if start else 0,
           'days': [[{'id': q['id'], 's': SHOWS[q['show']], 'l': q['level'].capitalize(), 'q': q['q'], 'c': q['choices'],
                      'a': q['answer'], 'f': q['fact'], 'u': q['source'], 'n': q['source_name']} for q in day] for day in days]}
    if preview:
        out['preview'] = True
    return out


def fallback(days):
    """Every approved day as plain text, each answer in a fold: what shows with scripts off."""
    out = []
    for n, day in enumerate(days, 1):
        items = []
        for q in day:
            choices = ''.join(f'<li>{esc(c)}</li>' for c in q['choices'])
            items.append(f'<li><p><span class="rcmeta">{SHOWS[q["show"]]}, {q["level"]}</span><br>{esc(q["q"])}</p>'
                         f'<ul class="rcplain">{choices}</ul><details class="rcanswer"><summary>Answer</summary>'
                         f'<p><strong>{esc(q["choices"][q["answer"]])}.</strong> {esc(q["fact"])} '
                         f'<span class="small">Checked on <a href="{esc(q["source"])}" rel="noopener">{esc(q["source_name"])}</a>.</span></p></details></li>')
        out.append(f'<details class="rcday"><summary>Day {n}</summary><ol>{"".join(items)}</ol></details>')
    return ''.join(out)


def body(days, start, report_href, preview=False):
    """The page's main content: the game the script runs, the list for scripts off, and the data both come from."""
    data = json.dumps(page_data(days, start, preview), ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c')
    lede = ('Five questions a day about Survivor and Big Brother, the same five for everyone. Every answer comes with a '
            'fact. No timer and no sign-up.')
    pick = ('<p class="rcpick"><label for="rc-day">Day</label> <select id="rc-day"></select></p>' if preview else '')
    return f'''<section class="hero slim"><div class="wrap"><h1>{NAME}</h1><p class="lede">{lede}</p></div></section>
<section class="wrap rc">{pick}
<div class="rcgame" id="rc-game" hidden>
<p class="rcmeta" id="rc-meta"></p>
<h2 id="rc-q" tabindex="-1"></h2>
<div class="rcchoices" id="rc-choices" role="group" aria-labelledby="rc-q"></div>
<div class="rcfeedback" id="rc-feedback" hidden><p class="rcverdict" id="rc-verdict" tabindex="-1"></p><p class="rcfact" id="rc-fact"></p><p class="small" id="rc-source"></p></div>
<p><button type="button" class="btn big" id="rc-next" hidden>Next question</button></p>
</div>
<div class="rcdone" id="rc-done" hidden>
<h2 id="rc-score" tabindex="-1"></h2>
<p id="rc-streak"></p>
<p class="rcsharetext" id="rc-sharetext"></p>
<p><button type="button" class="btn big" id="rc-share">Share my score</button> <span id="rc-shared" role="status"></span></p>
<p>Come back tomorrow for five more.</p>
<details class="rcreview"><summary>See today's questions and answers</summary><ol id="rc-review"></ol></details>
</div>
<div class="rcall" id="rc-all"><h2>Every day so far</h2><p>Each answer is tucked under its question.</p>{fallback(days)}</div>
<script type="application/json" id="rc-data">{data}</script>
<p class="small rcabout">{esc(NOT_CBS)} Think an answer is wrong? <a id="rc-report" href="{esc(report_href)}">Report a wrong answer</a>.</p>
<p>Like games? <a href="{FIND_BINGO_LIVE}">Play live bingo</a> with other people on Find Bingo. It is free, with no sign-up.</p>
</section>'''


def approve(path=None, count=None, today=None):
    """Mark the next `count` waiting days approved (all of them when count is None), and set day 1 to today if it is not set yet."""
    path = path or TRIVIA
    data = load(path)
    waiting = [d for d in data['days'] if d['approved'] is not True]
    for d in waiting[:count]:
        d['approved'] = True
    if data['start'] is None and any(d['approved'] for d in data['days']):
        data['start'] = (today or datetime.date.today()).isoformat()
    path.write_text(json.dumps(data, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
    return len(waiting[:count])


def main():
    if '--approve' in sys.argv:
        rest = sys.argv[sys.argv.index('--approve') + 1:]
        n = approve(count=int(rest[0]) if rest else None)
        print(f'Approved {n} day(s). Run python3 scripts/ymt_build.py to write trivia.html.')
    errors = check(load())
    if errors:
        print('data/trivia.json:\n' + '\n'.join(errors))
        sys.exit(1)
    if '--check' in sys.argv:
        days = load()['days']
        print(f'OK: {len(days)} days, {sum(d["approved"] for d in days)} approved')


if __name__ == '__main__':
    main()
