#!/usr/bin/env python3
"""A page for the owner to look at: every Reality Check day on file, approved or not, played the way the site plays it.

    python3 scripts/trivia_preview.py ../reality-check-preview.html

A menu picks the day. It is the site's own game (assets/trivia.js) and stylesheet in one file with nothing to load, so
it can be opened on a phone or sent to someone. It keeps no scores, and "Report a wrong answer" is left out.

It is not part of the site. It can hold days nobody has approved, so it is never written into this repository (the
script refuses), never committed and never published.
"""
import sys
from html import escape as esc
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import trivia  # noqa: E402


def preview():
    data = trivia.load()
    days = [d['questions'] for d in data['days']]
    waiting = sum(1 for d in data['days'] if d['approved'] is not True)
    css = (trivia.ROOT / 'assets' / 'ymt.css').read_text(encoding='utf-8')
    js = (trivia.ROOT / trivia.JS).read_text(encoding='utf-8').replace('</', '<\\/')
    body = trivia.body(days, data['start'], '#', preview=True)
    body = body.replace('<p class="small rcabout">', '<p class="small rcabout" hidden>', 1)  # no report link here
    note = (f'<p class="wrap small">Preview, not on the site: {len(days)} days, {waiting} waiting for approval. '
            'Scores are not kept here.</p>')
    return f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex">
<title>{esc(trivia.NAME)}: preview of every day</title>
<style>{css}</style>
</head>
<body>
<main id="main">
{note}
{body}
</main>
<script>{js}</script>
</body>
</html>
'''


def main():
    if len(sys.argv) != 2 or sys.argv[1].startswith('-'):
        sys.exit(__doc__)
    out = Path(sys.argv[1]).resolve()
    if out == trivia.ROOT or trivia.ROOT in out.parents:
        sys.exit('The preview can hold days nobody has approved, so it is never written into the repository. Pick a path outside it.')
    out.write_text(preview(), encoding='utf-8')
    print(f'Wrote {out}')


if __name__ == '__main__':
    main()
