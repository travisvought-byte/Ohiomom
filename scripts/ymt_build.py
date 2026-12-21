#!/usr/bin/env python3
"""Build every page from data/*.json.

    python3 scripts/build.py          write the site
    python3 scripts/build.py --check  fail if the files on disk differ from the data

Edit data or this script, never the built pages. The Ohio pages under ohio/ are separate source, not built here.
"""
import hashlib
import json
import re
import subprocess
from collections import defaultdict
import sys
import unicodedata
import urllib.parse
from html import escape as esc
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ads  # noqa: E402
import christmas_data as xmas  # noqa: E402
import home_extras as extras  # noqa: E402
import trivia  # noqa: E402
import ymt_lib as lib  # noqa: E402
from family_states import state_section  # noqa: E402
from us_geo import STATE_FIPS  # noqa: E402

ROOT = lib.ROOT
EXIT_URL = 'https://www.google.com/search?q=weather'
NAV = [('christmas.html', 'Christmas help'), ('help.html', 'Find help'), ('connect.html', 'Meet moms'), ('states.html', 'By state'), ('county.html', 'Near you'),
       ('world.html', 'Worldwide')]
FOOT = [('christmas.html', 'Christmas help'), ('help.html', 'Find help'), ('connect.html', 'Meet moms'), ('states.html', 'By state'),
        ('about.html', 'About'), ('about.html#advertise', 'Advertise'), ('privacy.html', 'Privacy'), ('report.html', 'Report a problem')]
TILES = [
    ('t9', '🎄', 'Christmas help', 'Toys for your kids, a holiday meal, the heat bill. Many sign-ups close early.', 'christmas.html'),
    ('t1', '🤝', 'Meet other moms', 'Groups and communities near you and online.', 'connect.html'),
    ('t7', '🏠', 'Housing and shelter', "A place to stay tonight, women's shelters, help with rent.", 'help.html#housing'),
    ('t2', '🧺', 'A hand with food or bills', 'SNAP, WIC, energy bills and food banks.', 'help.html#food-bills'),
    ('t3', '🍼', "I'm pregnant or have a new baby", 'Health coverage, nursing help, diapers, safe sleep.', 'help.html#pregnancy-baby'),
    ('t4', '🧩', 'My child learns or grows differently', 'Autism, ADHD, delays, school help and other parents.', 'help.html#kids-differently'),
    ('t5', '💛', 'Parenting on my own', 'Child care, Head Start, child support and legal help.', 'help.html#single-parent'),
    ('t10', '👵', 'Raising a grandchild', 'For grandparents and relatives raising kids: money, custody, school and support.', 'kinship.html'),
    ('t6', '☕', 'Take care of me', 'Someone to talk to on the hard days.', 'help.html#take-care'),
    ('t8', '🔎', 'See everything', 'Every listing in one place, with a search box.', 'help.html#everything'),
]
# The other free guides, for the footer of every page, the "I'm…" chooser, the "More help made for you" list on the
# help page and a few lines where a guide fits a need. Owner direction, November 28, 2026: guides link to each other
# by how visitors identify. (name, address, who it is for.) Abuse of Office covers Ohio, so its links say so.
# No donate links on this site; Strip Club Etiquette is never linked from here.
GUIDES = {
    'vets': ('Veteran Resource Guide', 'https://guide.vethomeguard.org/', 'military and veteran families'),
    'mob': ('Mobility Talk', 'https://mobilitytalk.org/', 'disability and mobility help'),
    'nina': ("Nina's Map", 'https://ninas-map.com/', 'Native and Indigenous families'),
    'aoo': ('Abuse of Office', 'https://abuseofoffice.org/', 'rights with police, jails and courts in Ohio'),
    'reefer': ('The Reefer', 'https://the-reefer.com/', 'cannabis laws and help in every state'),
    'earth': ('Earth Rules', 'https://earthrules.org/', 'everyday adult know-how'),
    'bingo': ('Find Bingo', 'https://www.findbingo.org/', 'bingo games and senior centers near you'),
    'afro': ('Afromaps', 'https://afromaps.org/', 'organizing, land, funding and help for Black communities'),
}
# Emily's Guide on the Veteran Resource Guide (December 11, 2026): women veterans, with a page for every state.
EMILY = 'https://guide.vethomeguard.org/emily/'
AOO_RIGHTS = 'https://abuseofoffice.org/rights.html'
AOO_FAMILY = 'https://abuseofoffice.org/family-court/'
# The family court guide on Abuse of Office: custody, child support and divorce, every step, with a page for every state.
AOO_GUIDE = 'https://abuseofoffice.org/family-court-guide/'
NINA_ICWA = 'https://ninas-map.com/help.html#r-icwa-rights'
# The Free Compliance School on travisvought.com (December 19, 2026): a free course for child care providers on Ohio
# DCY licensing rules, background checks, safe sleep, medication and emergency plans, and the builder that fills in
# its policy templates. Linked from the child care guide for parents who run or are starting a child care business.
CS_CHILDCARE = 'https://travisvought.com/compliance/childcare/'
CS_BUILDER = 'https://travisvought.com/compliance/builder/?courses=childcare'
# Ephraim's Law on travisvought.com (December 21, 2026): insulin and drug prices in America, and its "Get insulin now"
# page, which lists the insulin makers' programs, free patient assistance and each state's insulin cap with its source.
# Linked from the diabetes guide.
EPHRAIMS = 'https://travisvought.com/ephraimslaw/'
EPHRAIMS_HELP = 'https://travisvought.com/ephraimslaw/help.html'
# Named link targets in data/ymt/topics.json for pages on sister sites that are not a guide's home page.
SISTER_PAGES = {'aoo-family': AOO_FAMILY, 'aoo-guide': AOO_GUIDE, 'cs-childcare': CS_CHILDCARE, 'cs-builder': CS_BUILDER,
                'ephraims': EPHRAIMS, 'ephraims-help': EPHRAIMS_HELP,
                # The sister guides' own diabetes pages (December 21, 2026), linked from the diabetes guide's routes.
                'earth-diabetes': 'https://earthrules.org/diabetes.html',
                'vets-diabetes': 'https://guide.vethomeguard.org/diabetes.html',
                'mob-diabetes': 'https://mobilitytalk.org/diabetes-disability.html'}
# Tardy School, Earth Rules' section for neurodivergent minds and anyone who missed what school should have taught.
TARDY = 'https://earthrules.org/tardy-school/index.html'
MEN = 'https://earthrules.org/men/index.html'
# Earth Rules' guide to everyday AI (December 7, 2026): letters, bills, budgets, meal plans, homework help, with what to check.
AI_GUIDE = 'https://earthrules.org/ai/index.html'
# Earth Rules' support group finder (December 6, 2026): parent, grief, recovery and family groups. The hub opens at its
# parents groups; every state and D.C. has its own page, named by the state's name like Mobility Talk's.
HELP_GROUPS = 'https://earthrules.org/help-groups.html#parents'


def guide_link(key, text=None):
    name, url, _ = GUIDES[key]
    return f'<a href="{url}">{esc(text or name)}</a>'


# The footer line on every national page: every other guide, and who it is for.
RELATED = ' · '.join(f'<a href="{url}">{esc(name)}</a> ({esc(who)})' for name, url, who in GUIDES.values())

# "I'm…": the front page's second way in, by who she is rather than what she needs. Each points at a need or listing
# that is already on the site; nothing here is a page of its own, except the choices that name another free guide
# built for that person (GUIDES), which say the guide's name. (label, href)
IAM = [
    ('a single mom', 'help.html#single-parent'),
    ('expecting, or just had a baby', 'help.html#pregnancy-baby'),
    ('raising a child with a disability', 'help.html#kids-differently'),
    ('behind on bills', 'help.html#food-bills'),
    ('about to lose my home', 'help.html#housing'),
    ('leaving an unsafe situation', 'help.html#us-ndvh'),
    ('a military or veteran family', 'help.html#military'),
    ("a Native mom or family (Nina's Map)", GUIDES['nina'][1]),
    ('a Black mom or family, or building Black community (Afromaps)', GUIDES['afro'][1]),
    ('raising my grandkids', 'kinship.html'),
    ('in family court over custody, child support or divorce (Abuse of Office)', AOO_GUIDE),
    ('in family court or dealing with children services in Ohio (Abuse of Office)', AOO_FAMILY),
    ('a teen mom or dad', 'help/teen-parents.html'),
    ('an immigrant family', 'help/immigrant-families.html'),
    ('raising a child with diabetes, or caring for someone who has it', 'help/diabetes.html'),
    ('missing someone in jail or prison', 'inside.html'),
    ('facing an arrest or jail in Ohio (Abuse of Office)', AOO_RIGHTS),
    ('having a really hard time', 'help.html#take-care'),
    ('new here and want to meet moms', 'connect.html'),
    ('new to adult life, with bills, renting and taxes (Earth Rules)', GUIDES['earth'][1]),
    ('neurodivergent, or learning what school skipped (Tardy School)', TARDY),
    ('short on time and want AI to help with paperwork, budgets and meal plans (Earth Rules)', AI_GUIDE),
    ('a grandparent looking for bingo or a senior center (Find Bingo)', GUIDES['bingo'][1]),
    ('raising kids outside the U.S.', 'world.html'),
]

# "More help made for you" on the help page: how she identifies, and the guide built for her. (icon, who, link)
MADE_FOR_YOU = [
    ('pin', 'Native moms and families', guide_link('nina')),
    ('people', 'Black moms, families and communities', guide_link('afro')),
    ('star', 'Military and veteran families', guide_link('vets')),
    ('blocks', 'Kids or parents with disabilities', guide_link('mob')),
    ('court', 'Custody, child support or divorce in family court', f'<a href="{AOO_GUIDE}">the family court guide (Abuse of Office)</a>'),
    ('court', 'Family court or children services in Ohio', f'<a href="{AOO_FAMILY}">Ohio Family Court Watch (Abuse of Office)</a>'),
    ('scales', 'Arrested or jailed in Ohio, or someone you love is', f'<a href="{AOO_RIGHTS}">your rights in Ohio (Abuse of Office)</a>'),
    ('doc', 'New to adult life, with bills, renting and taxes', guide_link('earth')),
    ('doc', 'Short on time: free AI apps for letters, bills, budgets, meal plans and homework help', f'<a href="{AI_GUIDE}">AI for real work (Earth Rules)</a>'),
    ('book', 'Neurodivergent teens and adults, and anyone learning what school skipped', f'<a href="{TARDY}">Tardy School (Earth Rules)</a>'),
    ('people', 'Dads and partners who want to do their share', f'<a href="{MEN}">For men (Earth Rules)</a>'),
    ('people', 'Parents looking for a support group: parents, grief, recovery and family groups', f'<a href="{HELP_GROUPS}">Support groups (Earth Rules)</a>'),
    ('people', 'Grandparents and older relatives looking for bingo or a senior center', guide_link('bingo')),
]

# One line under a need, on the help page and every state page, for the guide built for the people that need serves.
GUIDE_NOTES = {
    'single-parent': f'Going through family court over custody, child support or divorce? The <a href="{AOO_GUIDE}">family court guide</a> '
                     'on Abuse of Office walks through every step, with each state\'s official forms, child support agency and free legal aid.',
    'military': f'More for military and veteran families, from VA benefits to a family guide for every state: the {guide_link("vets")}. '
                f'For women veterans, moms included: <a href="{EMILY}">Emily\'s Guide for women veterans</a> has VA women\'s care, maternity and child care help, and women veteran groups in every state.',
    'kids-differently': f'For disability help for the whole family, parents with a disability included, {guide_link("mob")} covers rights, equipment and local programs in every state. '
                        f'For neurodivergent teens and adults, <a href="{TARDY}">Tardy School</a> on Earth Rules explains social rules and everyday adult skills at their own pace.',
}


# The same state on the sister guides built for the reader (each page checked to exist in that guide's repository,
# November 30, 2026). Mobility Talk and Nina's Map name a state page by the state's name; the Veteran Resource Guide by
# its two letters, and its Ohio page is its home page.
def state_slug(name):
    return re.sub(r'[^a-z0-9]+', '-', name.lower()).strip('-')


def mob_state(s):
    return f'https://mobilitytalk.org/states/{state_slug(s["name"])}.html'


def nina_state(s):
    return f'https://ninas-map.com/states/{state_slug(s["name"])}.html'


def groups_state(s):
    return f'https://earthrules.org/help-groups/{state_slug(s["name"])}.html'


def vets_state(s):
    return 'https://guide.vethomeguard.org/?state=OH' if s['abbr'] == 'OH' else f'https://guide.vethomeguard.org/{s["abbr"].lower()}.html'


def state_guide_notes(s):
    """GUIDE_NOTES for one state's page: the same lines, pointed at that state's page on each guide."""
    n = esc(s['name'])
    return {
        'single-parent': f'In family court in {n}? <a href="{AOO_GUIDE}{state_slug(s["name"])}.html">The family court guide: {n}</a> '
                         f'on Abuse of Office has {n}\'s official forms, child support agency and free legal aid, and every step from filing to appeal.',
        'military': f'More for military and veteran families in {n}, from VA benefits to state veterans offices: <a href="{vets_state(s)}">Veteran Resource Guide: {n}</a>. '
                    f'For women veterans, moms included: <a href="{EMILY}{s["abbr"].lower()}/">Emily\'s Guide: {n}</a> has the state\'s women veterans program, VA women\'s care and women veteran groups.',
        'kids-differently': f'For disability help for the whole family, parents with a disability included: <a href="{mob_state(s)}">Mobility Talk: {n}</a> lists disability programs, equipment and rights help in {n}. '
                            f'For neurodivergent teens and adults, <a href="{TARDY}">Tardy School</a> on Earth Rules explains social rules and everyday adult skills at their own pace.',
        'take-care': f'Want to talk with people who have been there? <a href="{groups_state(s)}">Support groups in {n}: parents, grief, recovery and family groups</a>, from Earth Rules.',
    }


def native_line(s, cls='wrap slim', extra=''):
    """One plain line for Native families, pointing at the state's page on Nina's Map. extra: more lines in the same
    block (the Latino and AAPI lines on a state page), so every state page keeps the same blocks."""
    n = esc(s['name'])
    return (f'<section class="{cls}"><p><strong>Native families.</strong> <a href="{nina_state(s)}">Nina\'s Map: {n}</a> '
            f'lists tribal Nations, Indian health clinics and Native help in {n}.</p>{extra}</section>')


# Words in a county page's own listings that show tribal or Native help there (an Indian health clinic, a tribal Head
# Start or housing authority). A county page that has them also gets the Native families line.
NATIVE_WORDS = re.compile(r'\b(tribes?|tribal|indian health|indian community|indian nation|indian reservation|indian tribe|'
                          r'native american|american indian|alaska native|native village|navajo(?! (st|ave|rd|dr|trl)\b)|'
                          r'pueblo of [a-z]+|rancheria|band of [a-z]+ indians|nation of [a-z]+)\b', re.I)


def made_for_you(root=''):
    made = list(MADE_FOR_YOU)
    for sec, who, ico in (('latino', 'Latino and Hispanic families', 'people'),
                          ('aapi', 'Asian American, Native Hawaiian and Pacific Islander families', 'people')):
        if community(sec):
            made.insert(2, (ico, who, f'<a href="{root}{sec}/index.html">{esc(COMMUNITY[sec]["en"]["title"])} in every state</a>'))
    items = ''.join(f'<li>{icon(ico, root)}{esc(who)}: {link}</li>' for ico, who, link in made)
    return ('<section class="wrap" aria-labelledby="made-for-you"><div class="localbox"><h2 id="made-for-you">More help made for you</h2>'
            '<p>Other free guides, each built for the people it names.</p>'
            f'<ul class="iconlist" role="list">{items}</ul></div></section>')


def iam_items():
    """IAM, with the Latino and AAPI sections after the Black families line once their data is built."""
    items = list(IAM)
    at = next(i for i, (t, _) in enumerate(items) if t.startswith('a Black mom')) + 1
    for sec in reversed(list(COMMUNITY)):
        if community(sec):
            items.insert(at, (COMMUNITY[sec]['en']['iam'], f'{sec}/index.html'))
    return items


def iam_block(items, root=''):
    """The "I'm…" chooser: short links that each say who she is and go straight to the help for that.
    Folded into one dropdown (owner direction, December 4, 2026: listing every choice out was too much). It is a
    details/summary disclosure, so it opens and works by keyboard and screen reader with no script, and every choice
    stays a real link; assets/ymt.js only adds closing on Escape or a click elsewhere."""
    links = ''.join(f'<li><a href="{h if h.startswith("https://") else root + h}">{esc(t)}</a></li>' for t, h in items)
    return (f'<nav class="iam iampick" aria-labelledby="iam-h"><h2 id="iam-h">I’m…</h2>'
            f'<details data-dropdown><summary>Choose what fits you</summary><ul>{links}</ul></details></nav>')


# ohiomom.org is one way into this site: its home page goes straight to the Ohio landing page.
OHIO_REDIRECT = ('\n<script>if(/(^|\\.)ohiomom\\.org$/i.test(location.hostname)){'
                 'location.replace("ohio/index.html"+location.search+location.hash)}</script>')
STATE_SECTIONS = ['help-now', 'christmas', 'housing', 'food-bills', 'pregnancy-baby', 'kids-differently', 'single-parent', 'take-care', 'military']
# The needs where someone is looking for safety or crisis help (domestic violence, abuse, crisis lines). The quick exit
# ("Leave this site") is on a page only when the page has one of these needs, and shows only while it is open
# (assets/ymt.js). Everywhere else the pages read as an ordinary resource guide, with no exit or crisis box at the top
# (the owner's request, November 28, 2026). The lines themselves stay listed in the needs as before.
SAFETY_SECTIONS = ('help-now',)
# A state page shows every national listing too, except the ones the state has its own version of.
# National id: the state template (or state record) that takes its place.
REPLACED_BY_STATE = {
    'us-dv-coalition': 'dv', 'us-211-help': '211', 'us-snap': 'snap', 'us-wic': 'wic', 'us-liheap': 'energy',
    'us-health-centers': 'health-centers', 'us-insure-kids': 'coverage', 'us-diaper-banks': 'diapers',
    'us-childcare': 'childcare', 'us-head-start': 'head-start', 'us-legal-aid': 'legal',
    'us-cdc-find-ei': 'ei', 'us-parent-center': 'pti',
}
# Within a need these come first, in this order: the most urgent door, then the local ones.
# National listings are named by id, state listings by their template. The rest keep the order of the data files.
FIRST = {
    'help-now': ['us-ndvh', 'us-988', 'us-childhelp'],
    'housing': ['us-find-shelter', 'shelters', 'us-ndvh', 'dv', 'us-dv-coalition', '211', 'us-211-help',
                'housing-hud', 'us-housing-counselor'],
    'christmas': ['us-toys-for-tots', 'us-angel-tree', '211', 'us-211-help', 'us-operation-santa', 'us-food-bank',
                  'energy', 'us-liheap', 'us-pf-angel-tree', 'us-homefront-holidays'],
}
# Names for the places outside the 50 states and D.C. that have a Toys for Tots campaign.
TERRITORIES = {'PR': 'Puerto Rico', 'GU': 'Guam', 'VI': 'U.S. Virgin Islands'}


def tel(p):
    return lib.tel_href(p)


def dial_href(r):
    """A listing outside the U.S. carries the digits to dial ('dial'); a U.S. listing is dialed from its phone."""
    return 'tel:' + r['dial'] if r.get('dial') else tel(r['phone'])


def logo_html(name):
    words = name.split()
    return esc(' '.join(words[:-1])) + ' <span>' + esc(words[-1]) + '</span>'


def share_tags(image, alt, root=''):
    """What a phone, Facebook or a search engine shows for a shared link, and the icon in a browser tab.
    `image` is a full address because the apps that read it do not follow relative ones."""
    return f'''<meta property="og:image" content="{esc(image)}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="{esc(alt)}">
<meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#fff9f3">
<link rel="icon" href="{root}assets/icon-48.png" sizes="48x48" type="image/png">
<link rel="icon" href="{root}assets/icon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="{root}assets/icon-180.png">'''


def running_ads(data):
    """The ads that run on the day of the build (data['today'] stands in for it in the tests)."""
    return ads.active(data.get('ads', []), data.get('today') or ads.today())


def page(data, path, title, desc, body, body_class='', head_extra='', canonical=None, scripts='', slots=(),
         danger='In danger right now? Call 911.', help_lines=None):
    """help_lines: where the footer's "Help lines" link goes (a country page has its own Get help now need).
    slots: the ad slots this page takes, the most specific first (scripts/ads.py). A page with none never shows an ad,
    and a page whose slots no running ad names has no ad markup at all. The ad comes last in <main>, after the page's own content."""
    site = data['site']
    root = '../' * path.count('/')
    ad = ads.aside(ads.pick(running_ads(data), slots), root) if slots else ''
    if ads.network_ok(slots):
        head_extra = head_extra + ads.network_head(data.get('adsense_client', ''))
    if ad:
        body = body + '\n' + ad
    url = f"https://{site['domain']}/" + ('' if (canonical or path) == 'index.html' else (canonical or path))
    full_title = title if title.startswith(site['name']) else f"{title} | {site['name']}"
    nav = ''.join(
        f'<a href="{root}{h}"' + (' aria-current="page"' if h == path else '') + f'>{esc(t)}</a>' for h, t in NAV)
    foot = ''.join(f'<a href="{root}{h}">{esc(t)}</a>' for h, t in FOOT)
    if trivia.live():  # Reality Check, once a day of it is approved (scripts/trivia.py)
        foot += f'<a href="{root}{trivia.PATH}">{trivia.NAME} trivia</a>'
    foot += f'<a href="{esc(help_lines or root + "help.html#help-now")}">Help lines</a>'
    exit_html = exit_link(body)
    return f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(full_title)}</title>
<meta name="description" content="{esc(desc)}">
<meta name="referrer" content="no-referrer">
<link rel="canonical" href="{esc(url)}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="{esc(site['name'])}">
<meta property="og:url" content="{esc(url)}">
<meta property="og:title" content="{esc(full_title)}">
<meta property="og:description" content="{esc(desc)}">
{share_tags(f"https://{site['domain']}/assets/share.jpg", f"{site['name']}: help for moms in all 50 states. Free, with no sign-up.", root)}
<link rel="stylesheet" href="{root}assets/ymt.css">{head_extra}
</head>
<body class="{esc(body_class)}">
<a class="skip" href="#main">Skip to content</a>
<header class="top">{exit_html}<a class="logo" href="{root}index.html">{logo_html(site['name'])}</a><nav class="mainnav" aria-label="Main">{nav}</nav></header>
<main id="main">
{body}
</main>
<footer class="foot">
<p class="footnav">{foot}</p>
<p>Founded by {esc(site['founder'])}. See something out of date, or know a group we should list? <a href="{root}report.html">Report a problem</a>.</p>
<p class="small">{esc(danger)} {esc(site['name'])} is an information directory, not an emergency service or a provider of legal, medical or financial advice. Contacts come from published official and organization sources and are not telephone-confirmed. No sign-up. We count visits without cookies, and nothing you type is sent. Any ad comes from Google, may use cookies, and is labeled Advertisement. See <a href="{root}privacy.html">Privacy</a>.</p>
<p class="small">Ohio mom? Visit <a href="{root}{esc(site['ohio_path'])}">OhioMom</a>.</p>
<p class="small related">More free guides: {RELATED}</p>
</footer>
<script src="{root}assets/ymt.js"></script>{scripts}
</body>
</html>
'''


def safety_rows(body):
    """The ids of the safety needs (SAFETY_SECTIONS) on a page, in the order they come."""
    return [i for i in re.findall(r'<details class="need[^"]*" id="([^"]+)">', body) if i in SAFETY_SECTIONS]


def exit_link(body):
    """The quick exit, only on a page with a safety need. It starts hidden; assets/ymt.js shows it while that need
    is open (chosen, searched for, or linked to), so it appears only where someone is looking for that kind of help."""
    rows = safety_rows(body)
    if not rows:
        return ''
    return (f'<a class="exit" data-exit data-exit-with="{esc(" ".join(rows))}" href="{EXIT_URL}" rel="noreferrer" hidden>'
            f'Leave this site</a>')


ABBREVIATIONS = ('U.S.', 'a.m.', 'p.m.', 'e.g.', 'i.e.', 'St.', 'Dr.', 'Mr.', 'Mrs.', 'Ms.', 'vs.', 'No.', 'Inc.')


def split_first(text):
    """(first sentence, the rest). The first sentence is the one line a card shows before it is opened."""
    for m in re.finditer(r'[.!?]["”)]?\s+', text):
        head = text[:m.end()].rstrip()
        if head.endswith(ABBREVIATIONS):
            continue
        nxt = text[m.end():m.end() + 1]
        if nxt and (nxt.isupper() or nxt.isdigit() or nxt in '"“('):
            return head, text[m.end():].strip()
    return text.strip(), ''


TEXT_LINE = re.compile(r'^Text (?:([A-Za-z]+) to )?(\+?\d[\d -]{1,16}\d)$')


def sms_href(text):
    """A listing's texting line ("Text START to 88788", "Text 838255", "Text 988") as a one-tap Text button, as 211,
    988 and the crisis lines' own sites offer (December 19, 2026). The word to send is filled in; the visitor's own
    messages app opens and she presses Send. A country page's local number works the same way inside that country.
    '' when the line says something else (two numbers, WhatsApp), which then stays as words."""
    m = TEXT_LINE.match(text or '')
    if not m:
        return ''
    word, number = m.group(1), re.sub(r'[ -]', '', m.group(2))
    return f'sms:{number}' + (f'?&body={word}' if word else '')


def card(r, root='', cid=None):
    """A short card: the name, one line, and the buttons. Everything else waits behind "More about this"."""
    rid = esc(cid or r['id'])
    short, rest = split_first(r['what'])
    cls = 'card urgent' if r.get('urgent') else 'card'
    closes = f' data-closes="{esc(r["closes"])}"' if r.get('closes') else ''
    out = [f'<article class="{cls}" id="{rid}"{closes}><h3>{esc(r["name"])}</h3><p class="short">{esc(short)}</p>']
    sms = sms_href(r.get('text', ''))
    if r.get('text') and not sms:
        out.append(f'<p class="textline">{esc(r["text"])}</p>')
    acts = []
    if r.get('phone'):
        acts.append(f'<a class="btn call" href="{dial_href(r)}">Call {esc(r["phone"])}</a>')
    if sms:
        acts.append(f'<a class="btn text" href="{esc(sms)}">{esc(r["text"])}</a>')
    if r.get('url'):
        acts.append(f'<a class="btn" href="{esc(r["url"])}" rel="noopener">Website</a>')
    out.append('<p class="actions">' + ''.join(acts) + '</p>')
    more = [f'<p class="org">{esc(r["org"])}</p>']
    if rest:
        more.append(f'<p>{esc(rest)}</p>')
    more.append(f'<p><strong>Next step:</strong> {esc(r["how"])}</p>')
    if r.get('phone') and r.get('phone_label'):
        more.append(f'<p class="note">Phone: {esc(r["phone_label"])}</p>')
    if r.get('links'):
        more.append('<p class="actions">' + ''.join(
            f'<a class="btn plain" href="{esc(link["url"])}" rel="noopener">{esc(link["label"])}</a>' for link in r['links']) + '</p>')
    srcs = ' '.join(f'<a href="{esc(u)}" rel="noopener">{i}</a>' for i, u in enumerate(r['sources'], 1))
    more.append(f'<p class="src">Checked {esc(lib.pretty_date(r["reviewed_on"]))}. Sources: {srcs}</p>')
    out.append(f'<details class="more"><summary>More about this<span class="sr">: {esc(r["name"])}</span></summary>{"".join(more)}</details></article>')
    return ''.join(out)


def cards(records, root='', prefix=None):
    """prefix: {record id: card id} for a listing shown a second time on the same page."""
    return '<div class="cards">' + ''.join(card(r, root, (prefix or {}).get(r['id'])) for r in records) + '</div>'


def need(sec, records, root='', prefix=None, extra='', note=''):
    """One need, closed until she asks for it: a row that opens to its short cards. extra: more cards, already
    written, that go after the listings (the Toys for Tots campaigns of a state). note: a line after the cards."""
    n = len(records) + extra.count('<article class="card')
    count = f'{n} option{"s" if n != 1 else ""}'
    cls = 'need urgent' if sec['id'] == 'help-now' else 'need'
    return (f'<details class="{cls}" id="{sec["id"]}"><summary><span class="ico" aria-hidden="true">{sec["icon"]}</span>'
            f'<h2>{esc(sec["label"])}</h2><span class="nsum">{esc(sec["summary"])}</span>'
            f'<span class="ncount">{count}</span></summary>{cards(records, root, prefix)[:-6]}{extra}</div>'
            + (f'<p class="quiet">{note}</p>' if note else '') + '</details>')


def needs(body):
    return f'<section class="wrap needs" aria-label="What do you need?">{body}</section>'


def kind(r):
    """What a listing is, whichever state it is for: the national id, or the state template's id."""
    return r['id'] if r['scope'] == 'US' else r['id'].split('-', 1)[1]


def in_order(sid, records):
    first = FIRST.get(sid, [])
    return sorted(records, key=lambda r: first.index(kind(r)) if kind(r) in first else len(first))


def row(sec, records, root='', extra='', note=''):
    """One need with everything that belongs under it. A listing filed under another need first is shown here as well."""
    sid = sec['id']
    primary = [r for r in records if r['section'] == sid]
    also = [r for r in records if sid in r.get('also', [])]
    prefix = {r['id']: f"{sid}--{r['id']}" for r in also}
    return need(sec, in_order(sid, primary + also), root, prefix, extra, note)


def campaigns_card(data, st, camps, cid=None):
    """Every Toys for Tots campaign in one state, as one card: a list of links to the campaigns' own websites."""
    name = next((s['name'] for s in data['states'] if s['abbr'] == st), TERRITORIES.get(st, st))
    items = ''.join(f'<li><a href="{esc(c["url"])}" rel="noopener">{esc(c["name"])}</a></li>' for c in camps)
    n = len(camps)
    checked = lib.pretty_date(xmas.checked_on())
    return (f'<article class="card" id="{esc(cid or "tft-" + st.lower())}"><h3>Toys for Tots campaigns in {esc(name)}</h3>'
            f'<p class="short">{n} local campaign{"s" if n != 1 else ""}, each with its own website and dates. Open the one for your area, then its Request a Toy page.</p>'
            f'<p class="actions"><a class="btn plain" href="https://www.toysfortots.org/find-your-local-chapter/" rel="noopener">Toys for Tots map</a></p>'
            f'<details class="more"><summary>{"Show the campaign" if n == 1 else f"Show all {n} campaigns"}<span class="sr">: Toys for Tots campaigns in {esc(name)}</span></summary>'
            f'<ul class="camps">{items}</ul><p class="org">Marine Toys for Tots</p><p>Each campaign\'s website says which towns and counties it serves, its dates, '
            f'and whether it takes requests from families or only through local charities and agencies.</p>'
            f'<p><strong>Next step:</strong> Open the campaign nearest you. If your town is not on its site, use the Toys for Tots map to find the campaign that covers you.</p>'
            f'<p class="src">Checked {esc(checked)}, from Toys for Tots\' list of local campaigns. Sources: '
            f'<a href="{esc(xmas.SOURCE)}" rel="noopener">1</a></p></details></article>')


# What the search box says when nothing matches. 211 is a U.S. number, so a page outside the U.S. says something else.
NO_MATCH_US = 'Nothing matches. Try another word, or dial 211 and say what you need.'
NO_MATCH_WORLD = 'Nothing matches. Try another word, or open Get help now.'


def finder(what, hint, none=NO_MATCH_US, pop=()):
    """Search and "Show everything" for a page of needs. It only hides and shows what is already on the page.
    none: the line shown when nothing matches (assets/ymt.js reads it from the page). pop: (label, word) pairs shown as
    one-tap searches under the box, as 211 and findhelp.org show their most-asked needs (state pages, December 19, 2026)."""
    chips = ('<p class="qpop"><span class="qpoplabel">Often searched:</span> '
             + ' '.join(f'<a href="#q={q}" data-q="{esc(q.replace("+", " "))}">{esc(t)}</a>' for t, q in pop) + '</p>') if pop else ''
    return (f'<section class="wrap finder" id="everything" data-finder data-none="{esc(none)}" hidden><label for="q">{esc(what)}</label>'
            f'<div class="finderrow"><input id="q" type="search" placeholder="{esc(hint)}" autocomplete="off" enterkeyhint="search">'
            f'<button type="button" class="btn" data-show-all aria-pressed="false">Show everything</button></div>{chips}'
            f'<p class="quiet" data-count role="status"></p>'
            f'<p class="quiet">Nothing you type here is sent or saved.</p></section>')


def kind_word(help_href, root='', lang=None):
    """The day's affirmation, as on the front page but without the picture. Every state, country and county page
    carries it, in the same place: after the needs, before the closing note (scripts/home_extras.py).
    lang: a country's language (its "lang" in data/ymt/world.json). Where the affirmations are in that language, the
    card shows the day's one in it, with the English under it; otherwise it stays English only."""
    sayings = extras.approved_affirmations()
    return extras.affirmation_card(sayings, f'{root}affirmations.html', help_href, extras.local_language(lang))


def kind_word_scripts(root='', lang=None):
    """The card's script: one file, assets/kindword.js, written by scripts/home_extras.py, and on a country page in
    another language, that one language's file (assets/kindword/<lang>.js) before it."""
    sayings = extras.approved_affirmations()
    local = extras.local_language(lang)
    return ('\n' + extras.affirmation_card_scripts(sayings, root, local[0] if local else None)) if sayings else ''


def closing(root, free=''):
    """The last lines of every state and country page, in the same words: shelter addresses are never listed, and
    where to say something is out of date. free: a line about what calls cost, where the page can say it."""
    return (f'<section class="wrap slim closing"><p>{free}Shelter addresses are never listed here, for safety. '
            f'See something out of date? <a href="{root}report.html">Tell us</a>.</p></section>')


FEATURED_ASK = 'https://travisvought.com/grants/featured.html?from=ohiomom'


def featured_slot(data, st, place, county=None):
    """Registered 501(c)(3) nonprofits highlighted on this state page (county None) or county page, from
    data/featured-nonprofits.json: a card for each confirmed entry, then one plain line inviting others to ask.
    With none confirmed, the line is all there is."""
    want = county_slug(county) if county else None
    shown = [e for e in lib.featured_shown(data.get('featured', [])) if e.get('state') == st
             and (county_slug(e['county']) == want if county and e.get('county') else not county and e.get('county') is None)]
    items = ''
    for e in sorted(shown, key=lambda e: e['name'].lower()):
        first, rest = split_first(e['summary'])
        cid = 'nfp-' + re.sub(r'\D', '', e['ein'])
        more = (f'<p>{esc(rest)}</p>' if rest else '') + (
            f'<p class="src">EIN {esc(e["ein"])}, found as a 501(c)(3) on the IRS Tax Exempt Organization Search, checked '
            f'{esc(lib.pretty_date(e["irs_checked"]))}. The organization asked to be highlighted here.</p>')
        items += (f'<li><article class="card" id="{cid}"><h3><a href="{esc(e["url"])}" rel="noopener">{esc(e["name"])}</a></h3>'
                  f'<p class="short">{esc(e["city"])}. Registered 501(c)(3). {esc(first)}</p>'
                  f'<details class="more"><summary>More about this<span class="sr">: {esc(e["name"])}</span></summary>{more}</details>'
                  '</article></li>')
    cards_ = (f'<h2>Highlighted local nonprofits</h2><ul class="cards featuredlist">{items}</ul>') if items else ''
    return (f'<section class="wrap slim featured" id="featured">{cards_}<p class="quiet">Registered 501(c)(3) doing good work in '
            f'{esc(place)}? <a href="{FEATURED_ASK}" rel="noopener">Ask to be highlighted here</a>.</p></section>')


def sec_map(data):
    return {s['id']: s for s in data['sections']}


def hero(title, lede, extra='', cls='slim'):
    return f'<section class="hero {cls}"><div class="wrap"><h1>{title}</h1><p class="lede">{lede}</p>{extra}</div></section>'


# ---------------------------------------------------------------- visuals
# Added November 24, 2026 at the owner's request ("I'd like our websites to have visuals on them as well, wherever
# feasible"). Every picture here is drawn for this site: line icons in assets/icons.svg and small diagrams made of
# plain HTML. An icon never stands alone (the words beside it say what it means), so each one is hidden from screen
# readers. A diagram's words are page text, never words inside a picture. Every count comes from data the page shows.
ICON_SPRITE = ROOT / 'assets' / 'icons.svg'


def icon_names():
    if not hasattr(icon_names, 'cache'):
        icon_names.cache = set(re.findall(r'<symbol id="([a-z-]+)"', ICON_SPRITE.read_text(encoding='utf-8')))
    return icon_names.cache


def icon(name, root=''):
    """One line icon from assets/icons.svg. It is decoration beside words that say the same, so screen readers skip it."""
    if name not in icon_names():
        sys.exit(f'scripts/ymt_build.py: no icon "{name}" in assets/icons.svg')
    return (f'<svg class="gi" aria-hidden="true" focusable="false" width="24" height="24">'
            f'<use href="{root}assets/icons.svg#{name}"/></svg>')


def glance_item(ico, n, label, href=None, root=''):
    """One tile of an at-a-glance row: an icon, a number and what it counts. A link when href is given."""
    inner = f'{icon(ico, root)}<span><b>{n:,}</b> {esc(label)}</span>'
    return f'<li><a href="{esc(href)}">{inner}</a></li>' if href else f'<li><span class="gtile">{inner}</span></li>'


def flow(steps, cls='flow', root=''):
    """A short how-to as numbered steps with an icon each: a real ordered list, so the steps read in order without
    the picture. steps: [(icon, html)]."""
    items = ''.join(f'<li>{icon(ico, root)}<span>{text}</span></li>' for ico, text in steps)
    return f'<ol class="{cls}" role="list">{items}</ol>'


# One icon per need (data/ymt/resources.json sections), for the at-a-glance row of a page of needs. Added
# November 25, 2026 at the owner's request ("add some reasonable visuals everywhere, at least for the US side").
NEED_ICONS = {'help-now': 'phone', 'christmas': 'gift', 'housing': 'house', 'food-bills': 'basket',
              'pregnancy-baby': 'bottle', 'kids-differently': 'blocks', 'single-parent': 'heart', 'kinship': 'people',
              'take-care': 'cup', 'military': 'star', 'connect': 'people', 'inside': 'house-heart'}


def needs_glance(rows, label, root=''):
    """At a glance for a page of needs: one tile per row, with its icon, its name and the count its own row shows,
    a link that opens that row. Read from the rows themselves, so the two can never disagree."""
    items = []
    for rid, summary in re.findall(r'<details class="need(?: urgent)?" id="([a-z-]+)"><summary>(.*?)</summary>', rows):
        name = re.search(r'<h2>(.*?)</h2>', summary).group(1)
        n = int(re.search(r'<span class="ncount">(\d+) ', summary).group(1))
        if n and rid in NEED_ICONS:
            items.append(f'<li><a href="#{rid}">{icon(NEED_ICONS[rid], root)}<span>{name} '
                         f'<small><b>{n:,}</b> option{"s" if n != 1 else ""}</small></span></a></li>')
    return f'<nav class="glance needglance" aria-label="{esc(label)}"><ul>{"".join(items)}</ul></nav>' if items else ''


def icon_summary(caption, points, root=''):
    """A short "at a glance" list of a page's own sentences, each beside an icon. points: [(icon, html)]."""
    items = ''.join(f'<li>{icon(ico, root)}{text}</li>' for ico, text in points)
    return f'<figure class="summary"><figcaption>{esc(caption)}</figcaption><ul class="iconlist" role="list">{items}</ul></figure>'


# ---------------------------------------------------------------- pages
# The front page's "Often searched" words: each opens the help page searched for it (assets/ymt.js, #q=). Each was
# checked to find listings on the help page (tests/mylist.cjs checks it stays that way).
QUICK_SEARCHES = [('Diapers', 'diapers'), ('Formula', 'formula'), ('Rent', 'rent'), ('Child care', 'child+care'),
                  ('Heat bill', 'heat'), ('Health insurance', 'health+insurance'), ('Free legal help', 'lawyer')]
# The help page's one-tap searches (December 19, 2026): the front page's, plus food and feeling low after a baby, the
# needs findhelp.org, 211 and Postpartum Support International put first. tests/ymt-pages.cjs checks each finds listings.
HELP_SEARCHES = [('Food', 'food')] + QUICK_SEARCHES[:6] + [('After a baby: feeling low', 'postpartum')] + QUICK_SEARCHES[6:]


def build_index(data):
    """The front page asks one question and shows no listings. Every listing is one choice away.
    Beside the question is the picture, with the day's affirmation in Deborah's speech bubble (scripts/home_extras.py)."""
    site = data['site']
    sayings = extras.approved_affirmations()
    tiles = ''.join(f'<a class="tile {c}" href="{h}"><span class="ico" aria-hidden="true">{i}</span><span class="ttext"><strong>{esc(t)}</strong><span>{esc(d)}</span></span></a>'
                    for c, i, t, d, h in TILES)
    options = '<option value="">Choose your state</option>' + ''.join(
        f'<option value="states/{s["abbr"].lower()}.html">{esc(s["name"])}</option>' for s in data['states'])
    pick = (f'<div class="statepick"><label for="statepick">Or start with your state</label>'
            f'<select id="statepick" data-state-pick>{options}</select><a href="states.html">See all states</a>'
            f'<a href="county.html">Find your county</a><a href="world.html">Outside the U.S.? Help in {len(data.get('world', {}).get('countries', []))} countries</a></div>')
    lede = ('Single mom, new baby, behind on the rent, or just worn thin? Tell us who you are or pick what you need, '
            'and you will get a short list of who to call. Free, private, no sign-up.')
    # Two quick ways in, as on findhelp.org and 211 (added December 19, 2026): search every listing for a word, or type a
    # ZIP code to open that county's page. ymt.js sends the word to help.html#q= and the ZIP code to county.html#zip=
    # (assets/county.js looks it up); the part after # is never sent. No form and no name, as on the help page, and the
    # boxes stay hidden until the script shows them, so there is never a box that does nothing.
    quick = ('<div class="quickfind" data-quickfind hidden>'
             '<div class="qf"><label for="homeq">Search for help</label><span class="qrow">'
             '<input id="homeq" type="search" autocomplete="off" enterkeyhint="search" placeholder="Diapers, rent, child care…">'
             '<button class="btn big" type="button" data-go="search">Search</button></span>'
             '<span class="qpop"><span class="qpoplabel">Often searched:</span> '
             + ' '.join(f'<a href="help.html#q={q}">{esc(t)}</a>' for t, q in QUICK_SEARCHES) + '</span></div>'
             '<div class="qf"><label for="homezip">Help near you</label><span class="qrow">'
             '<input id="homezip" type="search" inputmode="numeric" maxlength="5" autocomplete="postal-code" '
             'enterkeyhint="go" placeholder="ZIP code" aria-describedby="homezipmsg">'
             '<button class="btn big" type="button" data-go="zip">Find</button></span>'
             '<span class="qmsg" id="homezipmsg" role="status"></span></div></div>')
    top = (f'<div class="herotop"><div class="herotext"><h1>Hi, mom. What do you need today?</h1>'
           f'<p class="lede">{lede}</p>{quick}</div>{extras.scene_block(False, sayings, "affirmations.html", "help.html#take-care")}</div>')
    langs = (lang_switch('index.html', ES_HOME, 'en', es_label='En español: guías para mamás') if topics_es(data) else '')
    body = (langs + f'<section class="hero home"><div class="wrap">{top}{iam_block(iam_items())}<div class="tiles">{tiles}</div>{topics_chips(data)}{pick}'
            '</div></section>')
    desc = ('Free help for single moms, new moms and moms behind on bills: food, rent, child care, disability help and '
            'crisis lines in every U.S. state, and beyond.')
    about = {'@context': 'https://schema.org', '@type': 'WebSite', '@id': f"https://{site['domain']}/#website", 'name': site['name'],
             'url': f"https://{site['domain']}/", 'description': desc, 'inLanguage': 'en',
             'publisher': {'@type': 'Organization', 'name': site['name'],
                           'founder': {'@type': 'Person', 'name': site['founder']}}}
    structured = '\n<script type="application/ld+json">' + json.dumps(about, ensure_ascii=False).replace('<', '\\u003c') + '</script>'
    return page(data, 'index.html', f"{site['name']}: help for moms in all 50 states", desc,
                body, 'home', head_extra=OHIO_REDIRECT + structured, slots=('home',),
                scripts='\n' + extras.affirmation_scripts(sayings, extras.approved_looks()) if sayings else '')


# A small sunrise beside the heading of the affirmations page: decoration only, drawn for this site.
SUNRISE = ('<svg class="art" viewBox="0 0 160 112" width="160" height="112" aria-hidden="true" focusable="false"><circle cx="80" cy="76" r="33" fill="#ffe3a3"/><circle cx="80" cy="76" r="23" fill="#ffcb52"/><path d="M52 44l-5-5M108 44l5-5M38 68h-7M122 68h7" fill="none" stroke="#f0b43c" stroke-width="2.4" stroke-linecap="round"/><path d="M80 33s-8.5-5-8.5-10.8a4.7 4.7 0 0 1 8.5-2.8 4.7 4.7 0 0 1 8.5 2.8C88.5 28 80 33 80 33z" fill="#cf2f5b"/><path d="M0 92c26-14 52-16 80-6s54 8 80-6v32H0z" fill="#a8ddd3"/><path d="M0 100c34-10 62-8 92 0s46 6 68-2v16H0z" fill="#12766f" opacity=".85"/><g fill="#3f9b88"><path d="M133 96c-.6-7 1-12.5 5-16.5l1.2 1.1c-3.6 3.7-5 8.6-4.4 15.2z"/><path d="M138.6 80.3c1.2-5 5.2-7.6 10.4-7.3-.6 5.2-4.6 8.3-10.4 7.3z"/><path d="M135.8 87.6c-4.3-3.7-9.4-3.9-12.8-1.2 3.2 3.6 8.4 4 12.8 1.2z"/></g></svg>')


def build_affirmations(data, sayings):
    """Every daily affirmation on one page, in plain words. The front page shows one a day, in Deborah's speech bubble.
    The page carries no ad: it is for a mom having a hard day."""
    lede = ('A kind word for the hard days, from one mom to another. A new one comes up each day at the top of the '
            '<a href="index.html">home page</a>. Here they all are, for whenever you need one.')
    help_line = ('<p class="sayhelp">If today is more than a hard day, you do not have to get through it alone. '
                 '<a href="help.html#take-care">Find someone to talk to</a>, or see <a href="help.html#help-now">help right now</a>.</p>')
    body = (hero('Kind words for hard days', lede, help_line).replace('<div class="wrap">', '<div class="wrap withart">' + SUNRISE, 1)
            + f'\n<section class="wrap">{extras.affirmation_list(sayings)}</section>')
    return page(data, 'affirmations.html', 'Daily affirmations for moms',
                'Daily affirmations for moms going through a hard time: tired days, new babies, toddlers, teens, money worries and grief.',
                body, head_extra=structured_data(breadcrumbs(data, [('Daily affirmations for moms', 'affirmations.html')])))


def build_jokes_moved(data):
    """Deborah's jokes gave way to the daily affirmations on November 20, 2026. This address stays so old links still
    work, and passes visitors straight on."""
    dest = 'affirmations.html'
    head = (f'\n<meta name="robots" content="noindex">\n<meta http-equiv="refresh" content="0; url={dest}">'
            f'\n<script>location.replace({json.dumps(dest)}+location.search+location.hash)</script>')
    body = hero('Kind words for hard days', 'The jokes made way for a kind word each day.',
                f'<p class="actions"><a class="btn big" href="{dest}">Go to the daily affirmations</a></p>')
    return page(data, 'jokes.html', 'Daily affirmations for moms', 'The jokes made way for a daily affirmation for moms.',
                body, head_extra=head, canonical=dest)


def build_trivia(data, days, start):
    """Reality Check: five Survivor and Big Brother questions a day (scripts/trivia.py). The page carries no ad."""
    site = data['site']
    report = mail_href(site, f"{site['name']}: {trivia.NAME} answer")
    return page(data, trivia.PATH, f'{trivia.NAME}: daily Survivor and Big Brother trivia',
                'Five Survivor and Big Brother questions a day, the same five for everyone, with a fact after every answer. Free, no sign-up.',
                trivia.body(days, start, report),
                head_extra=structured_data(breadcrumbs(data, [(f'{trivia.NAME} trivia', trivia.PATH)])),
                scripts=f'\n<script src="{trivia.JS}"></script>')


def structured_data(*items):
    """A JSON-LD block for the page head. '<' is escaped so no listing text can close the script tag."""
    graph = {'@context': 'https://schema.org', '@graph': list(items)} if len(items) > 1 else {'@context': 'https://schema.org', **items[0]}
    return '\n<script type="application/ld+json">' + json.dumps(graph, ensure_ascii=False).replace('<', '\\u003c') + '</script>'


def breadcrumbs(data, trail):
    """Home, then each (name, path) step. Search engines can show this path under the page's result."""
    base = f"https://{data['site']['domain']}/"
    steps = [(data['site']['name'], '')] + trail
    return {'@type': 'BreadcrumbList', 'itemListElement': [
        {'@type': 'ListItem', 'position': i, 'name': name, 'item': base + path} for i, (name, path) in enumerate(steps, 1)]}


def build_help(data):
    secs = [s for s in data['sections'] if not s.get('page')]
    # A listing that belongs under two needs is shown under both, so nobody has to hunt for it.
    rows = [row(s, data['resources'], note=with_topic_note(GUIDE_NOTES.get(s['id'], ''), data, s['id'])) for s in secs]
    lede = ('Not sure where to start? Pick the one thing weighing on you most today, or search every listing. These work in '
            'every state. For your state\'s own offices, <a href="states.html">choose your state</a>. '
            'Someone you love in jail or prison? <a href="inside.html">Start here</a>.')
    glance = needs_glance(''.join(rows), 'At a glance: every need on this page')
    # Local offices by ZIP code, as 211 and findhelp.org ask first (December 19, 2026): the listings here are national,
    # and the county page has the WIC office, health department, housing help and legal aid near her.
    near = zip_find('helpzip', 'Offices near you: your ZIP code', 'county.html')
    body = (hero('Find help', lede, near + glance)
            + finder('Search every listing', 'shelter, rent, WIC, child care…', pop=HELP_SEARCHES) + needs(''.join(rows))
            + topics_section(data) + made_for_you() + '<section class="wrap slim"><p>In danger right now? Call 911. Domestic violence shelter addresses are never listed here, for safety.</p></section>')
    return page(data, 'help.html', 'Find help for moms',
                'Free national help for moms: crisis lines, housing and shelter, food and bills, pregnancy and baby, kids who learn differently and single parents.', body,
                head_extra=structured_data(breadcrumbs(data, [('Find help', 'help.html')])), slots=('topic-help', 'topic'))


CHRISTMAS_ROWS = [
    ('xmas-gifts', '🎁', 'Toys and gifts for your kids', 'Toys for Tots, Angel Tree, a letter to Santa, and help for military families.',
     ['us-toys-for-tots', 'us-angel-tree', 'us-operation-santa', 'us-pf-angel-tree', 'us-homefront-holidays', 'us-211-help']),
    ('xmas-meal', '🍽️', 'A holiday meal', 'Food banks and pantries, holiday food boxes, and SNAP.',
     ['us-food-bank', 'us-211-help', 'us-snap', 'us-homefront-holidays']),
    ('xmas-heat', '🔥', 'The heat bill', 'Help paying for heat, and what to do about a shutoff notice.',
     ['us-liheap', 'us-211-help']),
    ('xmas-you', '☕', 'Take care of you', 'The holidays can be hard. Someone to talk to, any hour.',
     ['us-parent-helpline', 'us-tlc-mama', 'us-988']),
]


T4T_SHADES = [(5, 't1'), (12, 't2'), (24, 't3'), (44, 't4'), (10 ** 6, 't5')]  # campaigns up to n: shade


def campaigns_map(data, by):
    """The states as tiles, each with its two letters and its number of Toys for Tots campaigns, a link to that state's
    card below it. The number is written on the tile; the shade only repeats it."""
    names = {s['abbr']: s['name'] for s in data['states']}
    tiles = ''
    # In the order of the cards below (by name); each tile's place on the map comes from US_TILES. On a phone the
    # tiles become a row of chips in this order.
    for a, r, c in sorted(US_TILES, key=lambda t: names.get(t[0], t[0])):
        n = len(by.get(a, []))
        if a not in names or not n:
            continue
        shade = next(cls for top, cls in T4T_SHADES if n <= top)
        tiles += (f'<li style="grid-area:{r + 1}/{c + 1}"><a class="{shade}" href="#tft-{a.lower()}">{a} <small>{n}</small>'
                  f'<span class="sr"> {"campaign" if n == 1 else "campaigns"} in {esc(names[a])}</span></a></li>')
    more = ' · '.join(f'<a href="#tft-{t.lower()}">{esc(TERRITORIES[t])} ({len(by[t])})</a>' for t in sorted(TERRITORIES) if t in by)
    return (f'<nav class="tftnav" aria-label="Toys for Tots campaigns by state"><p class="quiet">Tap your state to jump to its campaigns. '
            f'The number is how many local campaigns it has.</p><ul class="usgrid tftmap">{tiles}</ul>'
            + (f'<p class="quiet">Also: {more}</p>' if more else '') + '</nav>')


def christmas_when(nat):
    """When Christmas help closes, from the listings on the page: Angel Tree sign-ups in the fall, Toys for Tots
    campaigns from the end of November into December, Operation Santa's postmark date while the listing gives one, and
    211 any day. A passed postmark date comes off the listing (owner direction, December 19, 2026: take down what has
    passed), and its step comes off with it until USPS posts the next one."""
    santa = re.search(r'postmarked by ([A-Z][a-z]+ \d{1,2}), (\d{4})', nat['us-operation-santa']['how'])
    closes = nat['us-operation-santa'].get('closes', '')
    if santa and (not closes or lib.pretty_date(closes) != f'{santa.group(1)}, {santa.group(2)}'):
        sys.exit('scripts/ymt_build.py: the Operation Santa "closes" date no longer matches its postmark date')
    if closes and not santa:
        sys.exit('scripts/ymt_build.py: the Operation Santa listing has a "closes" date but no postmark date')
    steps = [('gift', 'In the fall', 'Many Salvation Army <a href="#xmas-gifts--us-angel-tree">Angel Tree</a> sign-ups close.', ''),
             ('gift', 'Late November and December', '<a href="#toys-for-tots">Toys for Tots campaigns</a> close, each on its own date.', '')]
    if santa:
        steps.append(('letter', santa.group(1), 'Last postmark for a letter to <a href="#xmas-gifts--us-operation-santa">Operation Santa</a>.', closes))
    steps.append(('phone', 'Any day', 'If something has closed, dial <a href="tel:211">211</a> and ask what is still open.', ''))
    items = ''.join(f'<li{f" data-closes={chr(34)}{closes_on}{chr(34)} data-closed-text={chr(34)}Closed for 2026{chr(34)}" if closes_on else ""}>'
                    f'{icon(ico)}<span><strong>{esc(when)}</strong> {text}</span></li>' for ico, when, text, closes_on in steps)
    return (f'<section class="wrap"><figure class="when"><figcaption>When Christmas help closes</figcaption>'
            f'<ol role="list">{items}</ol></figure></section>')


def build_christmas(data):
    """Christmas help in one place: the national programs by need, then every Toys for Tots campaign by state."""
    nat = {r['id']: r for r in data['resources']}
    rows = []
    for rid, icon, label, summary, ids in CHRISTMAS_ROWS:
        sec = {'id': rid, 'label': label, 'icon': icon, 'summary': summary}
        rows.append(need(sec, [nat[i] for i in ids], '', {i: f'{rid}--{i}' for i in ids}))
    by = xmas.by_state()
    order = [s['abbr'] for s in data['states']] + sorted(k for k in by if k in TERRITORIES)
    tft = campaigns_map(data, by) + ''.join(campaigns_card(data, st, by[st], f'tft-{st.lower()}') for st in order if st in by)
    total = sum(len(v) for v in by.values())
    sec = {'id': 'toys-for-tots', 'label': 'Toys for Tots near you, state by state', 'icon': '🧸',
           'summary': f'All {total} local campaigns, each with its own website and sign-up dates.'}
    rows.append(need(sec, [], '', None, tft))
    options = '<option value="">Choose your state</option>' + ''.join(
        f'<option value="states/{s["abbr"].lower()}.html#christmas">{esc(s["name"])}</option>' for s in data['states'])
    pick = (f'<div class="statepick"><label for="statepick">Christmas help in your state</label>'
            f'<select id="statepick" data-state-pick>{options}</select>'
            f'<a href="county.html">Find your county</a><a href="#toys-for-tots">Toys for Tots campaigns</a></div>')
    late = ('<div class="localbox xmasnote" data-xmas="live" data-xmas-end="2026-12-25"><strong>Late in the season?</strong> Many Angel Tree sign-ups closed in the fall, '
            'and each Toys for Tots campaign closes on its own date, some at the end of November and some in December. '
            'Start with your area\'s Toys for Tots campaign today. If something has closed, dial <a href="tel:211">211</a> and ask: '
            '\u201cWhat Christmas help is still open for my kids?\u201d Never pay to sign up for free Christmas help.</div>')
    late += ('<div class="localbox xmasnote" data-xmas="over" data-xmas-end="2026-12-25" hidden><strong>Planning for next Christmas?</strong> '
             'Christmas 2026 has passed, so the programs below are this year\'s and 2027 sign-up dates are not posted yet. '
             'Check each program\'s site in the fall. '
             'Help with food, heat and bills is open all year: dial <a href="tel:211">211</a>.</div>')
    lede = ('<span data-xmas="live" data-xmas-end="2026-12-25">Worried about Christmas for your kids this year? Here is where to ask for toys, a holiday meal and help with the '
            'heat bill. Free, and no sign-up here. Pick what you need, or search for your town.</span>'
            '<span data-xmas="over" data-xmas-end="2026-12-25" hidden>Planning ahead for next Christmas? Here is where families usually ask for toys, a holiday meal and help with the '
            'heat bill, and when sign-ups tend to open. Free, and no sign-up here.</span>')
    site = data['site']
    ohio = (f'<section class="wrap"><div class="localbox"><strong>Ohio mom?</strong> '
            f'<a href="ohio/holidays.html">Christmas and holiday help in Ohio</a> lists Ohio\'s own programs, holiday meals, '
            f'and lights and Santa close to home.</div></section>')
    body = (hero('🎄 Christmas help for moms', lede, pick + late) + christmas_when(nat)
            + finder('Search Christmas help', 'toys, Columbus, heat bill…') + needs(''.join(rows)) + ohio
            + '<section class="wrap slim"><p>In danger right now? Call 911. The holidays can be hard: you can call or text 988 any hour.</p></section>')
    desc = ('Free Christmas help for moms in every state: local Toys for Tots campaigns, Angel Tree, '
            'Operation Santa, holiday meals and help with the heat bill.')
    base = f"https://{site['domain']}/"
    about = {'@type': 'CollectionPage', '@id': base + 'christmas.html', 'url': base + 'christmas.html',
             'name': 'Christmas help for moms', 'description': desc, 'inLanguage': 'en', 'isPartOf': {'@id': base + '#website'}}
    return page(data, 'christmas.html', 'Christmas help for moms: toys, gifts and holiday meals', desc, body,
                head_extra=structured_data(about, breadcrumbs(data, [('Christmas help', 'christmas.html')])),
                slots=('topic-help', 'topic'))


INSIDE_ROWS = [
    ('inside-touch', '📞', 'Find them, and stay in touch', 'Where they are held, visits, phone calls, mail and putting money on their account.',
     ['us-bop-locator', 'us-bop-contact']),
    ('inside-kids', '🧸', 'Helping your children', 'Talking with young children about it, getting ready for a visit, and a Christmas gift from their parent.',
     ['us-sesame-incarceration', 'us-pf-angel-tree']),
    ('inside-home', '🏡', 'Coming home', 'Local help after release, free legal help, clearing a record, and help for veterans and their families.',
     ['us-211-help', 'us-legal-aid', 'us-record-relief', 'us-vet-justice']),
    ('inside-you', '☕', 'Take care of you', 'When someone you love is inside, you are carrying a lot too. Someone to talk to, any hour.',
     ['us-parent-helpline', 'us-988']),
]


def build_inside(data):
    """For moms and caregivers with a loved one in jail or prison or coming home: national help by need, then Ohio."""
    nat = {r['id']: r for r in data['resources']}
    rows = []
    for rid, icon, label, summary, ids in INSIDE_ROWS:
        sec = {'id': rid, 'label': label, 'icon': icon, 'summary': summary}
        rows.append(need(sec, [nat[i] for i in ids], '', {i: f'{rid}--{i}' for i in ids}))
    first = ('<div class="localbox"><strong>Where to start.</strong> Find out where your loved one is held and how that '
             'jail or prison handles visits, calls and money: each one sets its own rules. Read them before you pay or travel. '
             'Your state\'s prison system has its own search; for a county jail, call the county sheriff\'s office.</div>')
    first += ('<figure class="steps-fig"><figcaption class="sr">Where to start, step by step</figcaption>'
              + flow([('pin', 'Find out where they are held: your state\'s prison search, or the county sheriff\'s office for a county jail.'),
                      ('doc', 'Read how that jail or prison handles visits, calls and money. Each one sets its own rules.'),
                      ('calendar', 'Then pay or travel, once you know the rules. <a href="#inside-touch">Visits, calls and money</a>')],
                     'flow across') + '</figure>')
    lede = ('When your partner, your child\'s parent or someone else you love is in jail or prison, or coming home: '
            'staying in touch, helping your kids, and help for you. Free, and no sign-up.')
    ohio = ('<section class="wrap"><div class="localbox"><strong>In Ohio?</strong> '
            '<a href="ohio/help/family-inside.html">A loved one in jail or prison, in Ohio</a> covers prison visits and video visits, '
            'calls and money through the state\'s provider, what every Ohio jail must offer, help for relatives raising the children, '
            f'and coming home. If they were just arrested or are held in an Ohio jail, <a href="{AOO_RIGHTS}">your rights when arrested '
            'or jailed in Ohio (Abuse of Office)</a> sets out what the law says, right by right.</div></section>')
    body = (hero('🕊️ Someone I love is in jail or prison', lede, first) + finder('Search this page', 'visit, money, kids, release…')
            + needs(''.join(rows)) + ohio
            + '<section class="wrap slim"><p>In danger right now? Call 911. Having a really hard time? You can call or text 988 any hour.</p></section>')
    desc = ('For moms and caregivers when someone you love is in jail or prison: visits, calls and money, '
            'helping your children, coming home, and support for you.')
    site = data['site']
    base = f"https://{site['domain']}/"
    about = {'@type': 'CollectionPage', '@id': base + 'inside.html', 'url': base + 'inside.html',
             'name': 'Someone I love is in jail or prison', 'description': desc, 'inLanguage': 'en', 'isPartOf': {'@id': base + '#website'}}
    return page(data, 'inside.html', 'When someone you love is in jail or prison: help for moms', desc, body,
                head_extra=structured_data(about, breadcrumbs(data, [('Someone I love is in jail or prison', 'inside.html')])))


KINSHIP_ROWS = [
    ('kin-start', '\U0001f9ed', 'Where to start', 'A navigator who knows the programs, and the fact sheet for your state.',
     ['us-kin-navigator', 'us-grandfacts', 'us-211-help']),
    ('kin-money', '\U0001f9fa', 'Money and health coverage for the child', 'Cash help for the child, Medicaid or CHIP, and food.',
     ['us-tanf-child-only', 'us-insure-kids', 'us-snap', 'us-wic']),
    ('kin-legal', '\u2696\ufe0f', 'Custody, guardianship, foster care and school', 'Free legal help to choose the right papers, and what a foster license means.',
     ['us-legal-aid', 'us-kin-foster-license', 'us-gu-grandfamilies']),
    ('kin-you', '\u2615', 'Support for you', 'Other grandparents who understand, a break, and someone to talk to.',
     ['us-kin-caregiver-support', 'us-parent-helpline', 'us-samhsa']),
]


def kinship_paths():
    """The legal custody and foster license note above it, drawn as two short paths, one for each way the children may
    have come to you, that meet at free legal aid. Every step says only what the note says."""
    custody = flow([('people', 'Caring for the children on your own, with no court order'),
                    ('court', 'A court can give you legal custody or guardianship'),
                    ('book', 'That lets you enroll them in school and take them to the doctor')], 'flow path')
    foster = flow([('house-heart', 'Children services placed the children with you'),
                   ('doc', 'You can also ask about becoming a licensed foster parent'),
                   ('coins', 'A foster license comes with foster care payments')], 'flow path')
    return ('<figure class="paths"><figcaption>Two paths, depending on how the children came to you</figcaption>'
            f'<div class="pathcols">{custody}<p class="pathor">or</p>{foster}</div>'
            f'<p class="pathjoin">{icon("scales")}<span>Each choice affects money, your rights and the parents\' rights differently, '
            'so talk with <a href="#kin-legal--us-legal-aid">free legal aid</a> before you sign anything.</span></p></figure>')


def build_kinship(data):
    """Grandparents and other relatives raising children (kinship care, "grandfamilies"): the national listings by need,
    a plain-words note on legal custody and a foster license, and the way to Ohio's own page."""
    nat = {r['id']: r for r in data['resources']}
    rows = []
    for rid, icon, label, summary, ids in KINSHIP_ROWS:
        sec = {'id': rid, 'label': label, 'icon': icon, 'summary': summary}
        rows.append(need(sec, [nat[i] for i in ids], '', {i: f'{rid}--{i}' for i in ids}))
    lede = ('You stepped in when the children needed you. Whether you are their grandmother, aunt, uncle, big sister or a family friend, '
            'there is help for them and for you. Pick what you need first.')
    choose = ('<section class="wrap"><div class="localbox"><strong>Legal custody or a foster license?</strong> '
              'If you are caring for the children on your own, with no court order, you may need papers to enroll them in school or to take them to the doctor. '
              'A court can give you legal custody or guardianship, which lets you make those decisions. '
              'If children services placed the children with you, you can also ask about becoming a licensed foster parent, which comes with foster care payments. '
              'Each choice affects money, your rights and the parents\' rights differently, so talk with free legal aid before you sign anything. '
              'Your <a href="https://grandfamilies.org/state-fact-sheets" rel="noopener">state\'s GrandFacts sheet</a> lists the options where you live. '
              'If the children are American Indian or Alaska Native, the Indian Child Welfare Act gives your family and their Nation a say in custody and foster care cases; '
              f'<a href="{NINA_ICWA}">Nina\'s Map explains your family\'s rights under it</a>.</div>'
              + kinship_paths() + '</section>')
    parent = ('<section class="wrap"><div class="localbox"><strong>If a parent is struggling with addiction.</strong> Many grandparents are raising grandchildren because of opioids or other drugs. '
              'The <a href="#kin-you--us-samhsa">SAMHSA National Helpline</a> is free and private, any hour, for the parent or for you. '
              'Taking care of yourself is part of taking care of them.</div></section>')
    ohio = ('<section class="wrap"><div class="localbox"><strong>In Ohio?</strong> '
            '<a href="ohio/help/kinship.html">Raising a grandchild in Ohio</a> covers OhioKAN, Ohio\'s kinship programs, '
            'the grandparent power of attorney and caretaker affidavit, cash help, Medicaid and school enrollment. '
            f'If a family court or children services is involved, <a href="{AOO_FAMILY}">Ohio Family Court Watch (Abuse of Office)</a> '
            'keeps a record of how Ohio\'s family courts and children services use their power.</div></section>')
    body = (hero('Raising a grandchild or a relative\'s child', lede)
            + finder('Search this page', 'custody, cash help, Medicaid…') + needs(''.join(rows)) + choose + parent + ohio
            + '<section class="wrap slim"><p>In danger right now? Call 911. To report a child in danger, call the Childhelp hotline at <a href="tel:8004224453">800-422-4453</a>.</p></section>')
    desc = ('Raising your grandkids? Find a kinship navigator, cash help and Medicaid for the child, '
            'custody or foster license options, and support for you.')
    base = f"https://{data['site']['domain']}/"
    about = {'@type': 'CollectionPage', '@id': base + 'kinship.html', 'url': base + 'kinship.html',
             'name': 'Raising a grandchild or a relative\'s child', 'description': desc, 'inLanguage': 'en', 'isPartOf': {'@id': base + '#website'}}
    return page(data, 'kinship.html', 'Raising a grandchild or a relative\'s child: help for grandparents and kinship caregivers', desc, body,
                head_extra=structured_data(about, breadcrumbs(data, [('Find help', 'help.html'), ('Raising a grandchild', 'kinship.html')])),
                slots=('topic-help', 'topic'))


# ---------------------------------------------------------------- plain guides to programs (help/<slug>.html)
# Added November 30, 2026, at the owner's request, after a review found no page of its own for WIC, school meals, child
# support, pregnancy coverage, family tax credits, teen parents or immigrant families. Each guide is one page from
# data/ymt/topics.json: what the program is, who qualifies, how to apply, where to go, the sister guide built for the
# reader, and the agency pages every fact came from. The pages read as an ordinary resource guide: no crisis box and no
# quick exit at the top (the owner's request, November 28, 2026).
TOPIC_LINK = re.compile(r'\[([^\]]+)\]\(([^)\s]+)\)')
# Which guides are offered under which need, on the help page and every state page.
TOPIC_NOTES = {
    'food-bills': ['cash-help', 'wic', 'school-meals', 'immigrant-families'],
    'pregnancy-baby': ['pregnancy-coverage', 'kids-health-coverage', 'wic', 'leave-at-work', 'diabetes'],
    'kids-differently': ['diabetes'],
    'single-parent': ['child-care-help', 'child-support', 'tax-credits', 'teen-parents'],
}


def topic_path(slug):
    return f'help/{slug}.html'


def topics(data):
    return data.get('topics', {}).get('topics', [])


def topic_href(target, root=''):
    """Where a [label](target) link in data/ymt/topics.json goes: a sister guide (guide:<key>), Ohio Family Court Watch
    (aoo-family), the family court guide (aoo-guide), an outside https page, a phone number, a place on the same page (#id) or another page of this site."""
    if target.startswith('guide:'):
        return GUIDES[target[6:]][1]
    if target == 'aoo-family':
        return AOO_FAMILY
    if target == 'aoo-guide':
        return AOO_GUIDE
    if target in SISTER_PAGES:
        return SISTER_PAGES[target]
    if target.startswith(('https://', 'tel:', '#')):
        return target
    return root + target


def topic_text(text, root=''):
    """Plain words from topics.json, escaped, with [label](target) made into links."""
    out, last = [], 0
    for m in TOPIC_LINK.finditer(text):
        out.append(esc(text[last:m.start()]))
        href = topic_href(m.group(2), root)
        outside = m.group(2).startswith('https://')
        out.append(f'<a href="{esc(href)}"' + (' rel="noopener"' if outside else '') + f'>{esc(m.group(1))}</a>')
        last = m.end()
    return ''.join(out) + esc(text[last:])


def topic_note(data, sid, root=''):
    """The line under a need that points to the plain guides for it."""
    by = {t['slug']: t for t in topics(data)}
    links = [f'<a href="{root}{topic_path(s)}">{esc(by[s]["nav"])}</a>' for s in TOPIC_NOTES.get(sid, []) if s in by]
    return f'How these programs work, step by step: {" · ".join(links)}.' if links else ''


def with_topic_note(note, data, sid, root=''):
    return ' '.join(n for n in (note, topic_note(data, sid, root)) if n)


def topics_section(data, root=''):
    """Every plain guide as a tile with its icon, for the help page."""
    items = ''.join(f'<li><a href="{root}{topic_path(t["slug"])}">{icon(t["icon"], root)}<span>{esc(t["nav"])}</span></a></li>'
                    for t in topics(data))
    if not items:
        return ''
    return ('<section class="wrap" aria-labelledby="guides-h"><h2 id="guides-h">How programs work, step by step</h2>'
            '<p>Plain guides to one program or one kind of family each: who qualifies, how to apply and where to go, '
            'checked on the agencies\' own pages.</p>'
            f'<nav class="glance" aria-label="Plain guides to programs"><ul>{items}</ul></nav>'
            + (f'<p lang="es"><a href="{root}{ES_HOME}" hreflang="es">Estas guías en español</a></p>' if topics_es(data) else '')
            + '</section>')


def topics_chips(data, root=''):
    """The plain guides as short links, for the front page's question."""
    links = ''.join(f'<li><a href="{root}{topic_path(t["slug"])}">{esc(t["nav"])}</a></li>' for t in topics(data))
    return (f'<nav class="iam" aria-labelledby="guides-h"><h2 id="guides-h">How programs work</h2><ul>{links}</ul></nav>'
            if links else '')


# ---------------------------------------------------------------- Medicaid after pregnancy, by state
# Added December 6, 2026: how long Medicaid lasts after a pregnancy ends in each state and D.C. (data/ymt/postpartum.json,
# each state read on an official page: CMS, Medicaid.gov or the state's Medicaid agency). It shows as one line in the
# pregnancy and new baby row of each state page, and as a list of every state on help/pregnancy-coverage.html and its
# Spanish twin (the guide's section with "table": "postpartum"). A state with no official answer says to ask the
# state's Medicaid agency, as the guide did before.
def postpartum(data):
    return data.get('postpartum') or {'states': {}, 'sources': {}}


def pp_length(e, lang='en'):
    """'12 months' or '60 days' (or the Spanish), or None when the state has no checked answer."""
    if not e:
        return None
    n, unit = (e['months'], 'month') if e.get('months') else (e.get('days'), 'day')
    if not n:
        return None
    if lang == 'es':
        return f'{n} {"meses" if unit == "month" else "días"}' if n != 1 else f'1 {"mes" if unit == "month" else "día"}'
    return f'{n} {unit}{"s" if n != 1 else ""}'


def the_state(s):
    return 'the District of Columbia' if s['abbr'] == 'DC' else s['name']


def pp_state_line(data, s, root='../'):
    """The line in a state page's pregnancy and new baby row: how long Medicaid lasts there after the pregnancy ends,
    when and where it was checked, and the guide's list of every state."""
    pp = postpartum(data)
    e = pp['states'].get(s['abbr'])
    length = pp_length(e)
    every = f'<a href="{root}{topic_path("pregnancy-coverage")}#by-state">See every state</a>.'
    if not length:
        whose = "the District's" if s['abbr'] == 'DC' else f"{s['name']}'s"
        return f'<strong>After the baby comes:</strong> ask {esc(whose)} Medicaid agency how long coverage lasts after pregnancy. {every}'
    src = pp['sources'][e['source']]
    return (f'<strong>After the baby comes:</strong> in {esc(the_state(s))}, pregnancy Medicaid keeps you covered for '
            f'{esc(length)} after the pregnancy ends (source: <a href="{esc(src["url"])}" rel="noopener">{esc(src["name"])}</a>, '
            f'checked {esc(lib.pretty_date(pp["checked_on"]))}). {every}')


def pp_names(names, lang):
    and_ = ' y ' if lang == 'es' else ' and '
    return names[0] if len(names) == 1 else ', '.join(names[:-1]) + and_ + names[-1]


def pp_summary(data, lang='en'):
    """One sentence for each length, the most common first: 'In 49 states and the District of Columbia, ...'."""
    pp = postpartum(data)
    groups, unknown = {}, []
    for s in data['states']:
        length = pp_length(pp['states'].get(s['abbr']), lang)
        (groups.setdefault(length, []) if length else unknown).append(s)
    out = []
    for length, ss in sorted(groups.items(), key=lambda kv: -len(kv[1])):
        states = [s for s in ss if s['abbr'] != 'DC']
        dc = len(states) != len(ss)
        if lang == 'es':
            who = f'{len(states)} estados' if len(states) > 3 else pp_names([s['name'] for s in states], lang)
            who += ' y el Distrito de Columbia' if dc else ''
            out.append(f'En {who}, el Medicaid del embarazo dura {length} después de que termina el embarazo.' if not out
                       else f'En {who}, dura {length}.')
        else:
            who = f'{len(states)} states' if len(states) > 3 else pp_names([s['name'] for s in states], lang)
            who += ' and the District of Columbia' if dc else ''
            out.append(f'In {who}, pregnancy Medicaid lasts {length} after the pregnancy ends.' if not out
                       else f'In {who}, it lasts {length}.')
    if unknown:
        names = pp_names([s['name'] for s in unknown], lang)
        out.append(f'En {names}, pregunte en la agencia de Medicaid del estado.' if lang == 'es'
                   else f"In {names}, ask the state's Medicaid agency.")
    return ' '.join(out)


def pp_section(data, root, lang='en'):
    """The guide's list of every state: a sentence that sums it up, then each state, linked to its state page, with how
    long Medicaid lasts there after the pregnancy ends."""
    pp = postpartum(data)
    items = ''
    for s in data['states']:
        length = pp_length(pp['states'].get(s['abbr']), lang) or (
            'pregunte en la agencia de Medicaid del estado' if lang == 'es' else "ask the state's Medicaid agency")
        attrs = ' hreflang="en"' if lang == 'es' else ''
        # A state that differs from the full year stands out in bold, so it is not shown by color alone.
        full = (pp['states'].get(s['abbr']) or {}).get('months') == 12
        tag = 'span' if full else 'strong'
        items += (f'<li><a href="{root}states/{s["abbr"].lower()}.html"{attrs}>{esc(s["name"])}</a>: '
                  f'<{tag}>{esc(length)}</{tag}></li>')
    when = lib.fecha(pp['checked_on']) if lang == 'es' else lib.pretty_date(pp['checked_on'])
    if lang == 'es':
        label = 'Cuánto dura el Medicaid del embarazo en cada estado'
        note = (f'Revisado el {esc(when)} en las páginas de CMS, Medicaid.gov y la agencia de cada estado; están en Fuentes, '
                'abajo. Cada estado lleva a su página de ayuda, en inglés.')
    else:
        label = 'How long pregnancy Medicaid lasts in each state'
        note = (f'Checked {esc(when)} on the pages of CMS, Medicaid.gov and each state\'s own agency, listed under Sources '
                'below. Each state links to its page of help.')
    return (f'<p>{esc(pp_summary(data, lang))}</p>'
            f'<ul class="pplist" role="list" aria-label="{esc(label)}">{items}</ul><p class="src">{note}</p>')


# ---------------------------------------------------------------- help paying for child care, by state
# Added December 13, 2026: each state's child care assistance program (data/ymt/childcare.json), read on the agency's own
# page: the agency, the page for families, where to apply, and the income limit only where the agency states it. It shows
# as a listing in the single parent row of each state page (ymt_lib.childcare_record) and as a list of every state on
# help/child-care-help.html and its Spanish twin (the guide's section with "table": "childcare").
def childcare(data):
    return data.get('childcare') or {'states': {}}


def cc_section(data, root, lang='en'):
    """The guide's list of every state: a sentence that sums it up, then each state, linked to its state page, with its
    program linked to the agency's page, the agency, and the income limit where the agency states one."""
    cc = childcare(data)
    es = lang == 'es'
    attrs = ' hreflang="en"' if es else ''
    items, with_income = '', 0
    for s in data['states']:
        e = cc['states'].get(s['abbr'])
        if not e:
            continue
        prog = (f'<a href="{esc(e["page"])}" rel="noopener"{attrs}>{esc(e["program"])}</a>' + (' (en inglés)' if es else '')
                if e.get('page') else esc(e['program']))
        income = e.get('income_es' if es else 'income')
        if income:
            with_income += 1
            line = esc(income)
        elif e.get('page'):
            line = ('La página de la agencia no indica un límite de ingresos; pregunte en la agencia.' if es
                    else 'The agency\'s page gives no income limit; ask the agency.')
        else:
            line = (f'Llame a la agencia: {esc(e["phone"])}.' if es else f'Call the agency: {esc(e["phone"])}.')
        items += (f'<li><a href="{root}states/{s["abbr"].lower()}.html"{attrs}>{esc(s["name"])}</a>: {prog} '
                  f'({esc(e["agency"])}). {line}</li>')
    n = len(cc['states'])
    when = lib.fecha(cc['checked_on']) if es else lib.pretty_date(cc['checked_on'])
    if es:
        summary = (f'La agencia indica un límite de ingresos en su propia página en {with_income} de los {n} lugares de la '
                   'lista; en los demás, la agencia o su herramienta de elegibilidad tiene las cifras.')
        label = 'El programa de ayuda para pagar el cuidado infantil de cada estado'
        note = (f'Revisado el {esc(when)} en la página de cada agencia y en la lista federal de las agencias que administran '
                'el Fondo para el Cuidado y Desarrollo Infantil. Cada estado lleva a su página de ayuda, en inglés.')
    else:
        summary = (f'The agency states an income limit on its own page in {with_income} of the {n} places listed; in the '
                   'rest, the agency or its eligibility tool has the figures.')
        label = "Each state's program to help pay for child care"
        note = (f'Checked {esc(when)} on each agency\'s own page and the federal list of the agencies that run the Child Care '
                'and Development Fund. Each state links to its page of help.')
    return (f'<p>{esc(summary)}</p><ul class="pplist" role="list" aria-label="{esc(label)}">{items}</ul>'
            f'<p class="src">{note}</p>')


# ---------------------------------------------------------------- cash help for families (TANF), by state
# Added December 19, 2026: each state's cash assistance program for families (data/ymt/tanf.json), from the
# Administration for Children and Families' list of state and tribal TANF programs: the program and its page, the agency,
# the benefits portal, the phone and the local office finder. It shows as a listing in the food and bills row of each
# state page (ymt_lib.tanf_record) and as two lists on help/cash-help.html and its Spanish twin: every state ("table":
# "tanf") and the tribal TANF programs ACF lists, state by state ("table": "tanf_tribal"). A link that is not https stays
# in the data and is not shown.
def tanf(data):
    return data.get('tanf') or {'states': {}}


def tanf_section(data, root, lang='en'):
    t = tanf(data)
    es = lang == 'es'
    attrs = ' hreflang="en"' if es else ''
    eng = ' (en inglés)' if es else ''
    items = ''
    for s in data['states']:
        e = t['states'].get(s['abbr'])
        if not e:
            continue
        page = lib.https(e.get('program_url'))
        prog = f'<a href="{esc(page)}" rel="noopener"{attrs}>{esc(e["program"])}</a>{eng}' if page else esc(e['program'])
        if lib.https(e.get('program2_url')):
            prog += (' y ' if es else ' and ') + f'<a href="{esc(e["program2_url"])}" rel="noopener"{attrs}>{esc(e["program2"])}</a>{eng}'
        parts = []
        portal = lib.https(e.get('benefits_url'))
        if portal:
            parts.append(('Solicite en ' if es else 'Apply through ')
                         + f'<a href="{esc(portal)}" rel="noopener"{attrs}>{esc(e["benefits_label"])}</a>{eng}')
        if e.get('phone'):
            parts.append(('Llame al ' if es else 'Call ') + f'<a href="tel:{esc(e["phone"].replace("-", ""))}">{esc(e["phone"])}</a>')
        offices = lib.https(e.get('offices_url'))
        if offices:
            parts.append(f'<a href="{esc(offices)}" rel="noopener"{attrs}>' + ('oficinas locales' if es else 'local offices')
                         + f'</a>{eng}')
        tribes = len(e.get('tribal') or [])
        if tribes:
            parts.append(f'<a href="#tribal-{s["abbr"].lower()}">'
                         + (f'{tribes} programa{"s" if tribes != 1 else ""} tribal{"es" if tribes != 1 else ""}' if es
                            else f'{tribes} tribal program{"s" if tribes != 1 else ""}') + '</a>')
        items += (f'<li><a href="{root}states/{s["abbr"].lower()}.html"{attrs}>{esc(s["name"])}</a>: {prog} '
                  f'({esc(e["agency"])}). ' + '. '.join(parts) + ('.' if parts else '') + '</li>')
    when = lib.fecha(t['checked_on']) if es else lib.pretty_date(t['checked_on'])
    upd = lib.fecha(t['acf_updated']) if es else lib.pretty_date(t['acf_updated'])
    if es:
        label = 'El programa de ayuda en efectivo para familias de cada estado'
        note = (f'Revisado el {esc(when)} en la lista de programas TANF estatales y tribales de la Administración para '
                f'Niños y Familias (actualizada el {esc(upd)}). Cada estado lleva a su página de ayuda, en inglés.')
    else:
        label = "Each state's cash help program for families"
        note = (f'Checked {esc(when)} on the Administration for Children and Families\' list of state and tribal TANF programs '
                f'(updated {esc(upd)}). Each state links to its page of help.')
    return f'<ul class="pplist" role="list" aria-label="{esc(label)}">{items}</ul><p class="src">{note}</p>'


def tanf_tribal_section(data, root, lang='en'):
    t = tanf(data)
    es = lang == 'es'
    attrs = ' hreflang="en"' if es else ''
    eng = ' (en inglés)' if es else ''
    out, total = '', 0
    for s in data['states']:
        tribes = (t['states'].get(s['abbr']) or {}).get('tribal') or []
        if not tribes:
            continue
        lis = ''
        for tr in tribes:
            total += 1
            name = (f'<a href="{esc(tr["url"])}" rel="noopener"{attrs}>{esc(tr["name"])}</a>{eng}' if lib.https(tr.get('url'))
                    else esc(tr['name']))
            progs = [f'<a href="{esc(u)}" rel="noopener"{attrs}>{esc(lbl)}</a>{eng}' for lbl, u in tr.get('programs', []) if lib.https(u)]
            lis += f'<li>{name}' + (f': {", ".join(progs)}' if progs else '') + '</li>'
        out += (f'<h3 id="tribal-{s["abbr"].lower()}">{esc(s["name"])}</h3>'
                f'<ul class="pplist" role="list" aria-label="' + esc(f'Programas TANF tribales en {s["name"]}' if es
                                                                     else f'Tribal TANF programs in {s["name"]}') + f'">{lis}</ul>')
    when = lib.fecha(t['checked_on']) if es else lib.pretty_date(t['checked_on'])
    if es:
        note = (f'{total} programas tribales en {out.count("<h3")} estados, revisados el {esc(when)} en la lista de la '
                'Administración para Niños y Familias.')
    else:
        note = (f'{total} tribal programs in {out.count("<h3")} states, checked {esc(when)} on the Administration for Children '
                'and Families\' list.')
    return out + f'<p class="src">{note}</p>'


# ---------------------------------------------------------------- paid family leave, by state
# Added December 13, 2026: the 13 states and D.C. that the U.S. Department of Labor counts as having a paid family leave
# program (data/ymt/paidleave.json), each read on the program's own page. It shows as one line in the pregnancy and new
# baby row of each state page and as a list on help/leave-at-work.html and its Spanish twin ("table": "paidleave").
# Hawaii's temporary disability law and the voluntary programs in New Hampshire, Vermont and Virginia are named as the
# Department of Labor names them; every other state is said to have no state program, with the federal FMLA after it.
PL_OTHER = {'HI': ('Hawaii has a law that provides paid temporary disability leave, but no paid family leave program.',
                   'Hawái tiene una ley de licencia pagada por discapacidad temporal, pero no un programa de licencia familiar pagada.'),
            'NH': ('New Hampshire has a voluntary program that lets some workers and employers buy private leave insurance.',
                   'New Hampshire tiene un programa voluntario que permite a algunos trabajadores y empleadores comprar un seguro privado de licencia.'),
            'VT': ('Vermont has a voluntary program that lets some workers and employers buy private leave insurance.',
                   'Vermont tiene un programa voluntario que permite a algunos trabajadores y empleadores comprar un seguro privado de licencia.'),
            'VA': ('Virginia has a voluntary program that lets some workers and employers buy private leave insurance.',
                   'Virginia tiene un programa voluntario que permite a algunos trabajadores y empleadores comprar un seguro privado de licencia.')}


def paidleave(data):
    return data.get('paidleave') or {'states': {}}


def pl_state_line(data, s, root='../'):
    """The line in a state page's pregnancy and new baby row: the state's paid family leave program, its weeks to bond
    with a new child and when benefits start, with its page and the day it was checked; or, for a state with none, what
    the Department of Labor says it has and the guide to unpaid FMLA leave and rights at work."""
    pl = paidleave(data)
    e = pl['states'].get(s['abbr'])
    path = f'{root}{topic_path("leave-at-work")}'
    if not e:
        other = PL_OTHER.get(s['abbr'], (f'{the_state(s)} is not one of the 13 states and D.C. with a paid family leave '
                                         'program, as the U.S. Department of Labor counts them.', ''))[0]
        return (f'<strong>Paid leave:</strong> {esc(other)} Federal FMLA leave may still protect your job, unpaid: '
                f'<a href="{path}#fmla">how FMLA leave works</a>.')
    starts = f' {e["starts"]}' if e.get('starts') else ''
    return (f'<strong>Paid leave:</strong> in {esc(the_state(s))}, <a href="{esc(e["page"])}" rel="noopener">{esc(e["program"])}</a> '
            f'pays up to {e["weeks"]} weeks to bond with a new child.{esc(starts)} (Checked {esc(lib.pretty_date(pl["checked_on"]))}.) '
            f'<a href="{path}#by-state">See every state</a>.')


def pl_section(data, root, lang='en'):
    """The guide's list of the states with a program: each state linked to its state page, the program linked to its
    own page, the agency, the weeks to bond with a new child, what the page says about extra weeks and pay, and when
    benefits start where the page says."""
    pl = paidleave(data)
    es = lang == 'es'
    attrs = ' hreflang="en"' if es else ''
    items = ''
    for s in data['states']:
        e = pl['states'].get(s['abbr'])
        if not e:
            continue
        weeks = (f'hasta {e["weeks"]} semanas para crear lazos con un nuevo hijo' if es
                 else f'up to {e["weeks"]} weeks to bond with a new child')
        extra = ' '.join(x for x in (e.get('note_es' if es else 'note'), e.get('starts_es' if es else 'starts')) if x)
        phone = (f' <a href="{lib.tel_href(e["phone"])}">{esc(e["phone"])}</a>.' if e.get('phone') else '')
        items += (f'<li><a href="{root}states/{s["abbr"].lower()}.html"{attrs}>{esc(s["name"])}</a>: '
                  f'<a href="{esc(e["page"])}" rel="noopener"{attrs}>{esc(e["program"])}</a>' + (' (en inglés)' if es else '')
                  + f' ({esc(e["agency"])}), <strong>{esc(weeks)}</strong>. {esc(extra)}{phone}</li>')
    when = lib.fecha(pl['checked_on']) if es else lib.pretty_date(pl['checked_on'])
    if es:
        label = 'Los programas estatales de licencia familiar pagada'
        note = (f'Revisado el {esc(when)} en la página de cada programa. Cada estado lleva a su página de ayuda, en inglés. '
                'Los demás estados no tienen un programa estatal de licencia familiar pagada, según el Departamento de Trabajo.')
    else:
        label = 'State paid family leave programs'
        note = (f'Checked {esc(when)} on each program\'s own page. Each state links to its page of help. The other states '
                'have no state paid family leave program, as the U.S. Department of Labor counts them.')
    return f'<ul class="pplist" role="list" aria-label="{esc(label)}">{items}</ul><p class="src">{note}</p>'


# ---------------------------------------------------------------- health coverage for kids, by state
# Added December 13, 2026: each state's own children's Medicaid and CHIP coverage (data/ymt/chip.json), read on the
# state's own page: the program's name, the agency, where to apply, the phone, and the income limit only where the state's
# page states it. It takes the place of the national Insure Kids Now listing in the pregnancy and new baby row of each
# state page (ymt_lib.chip_record), shows in Spanish on each state's page for Latino families (chip_es_box), and lists
# every state on help/kids-health-coverage.html and its Spanish twin (the guide's section with "table": "chip").
def chip(data):
    return data.get('chip') or {'states': {}}


def chip_line(data, s, e, root, lang='en'):
    """One state in the guide's list: the state (linked to its state page), the program (linked to the state's page),
    the agency, the income limit where the state states one, else a phone or a line to ask, and where to apply."""
    es = lang == 'es'
    attrs = ' hreflang="en"' if es else ''
    prog = (f'<a href="{esc(e["page"])}" rel="noopener"{attrs}>{esc(e["program"])}</a>' + (' (en inglés)' if es else ''))
    income = e.get('income_es' if es else 'income')
    if income:
        line = esc(income)
    else:
        line = ('La página del estado no indica un límite de ingresos para niños; pregunte en la agencia.' if es
                else "The state's page gives no income limit for children; ask the agency.")
    phone = (f' <a href="{lib.tel_href(e["phone"])}">{esc(e["phone"])}</a>.' if e.get('phone') else '')
    return (f'<li><a href="{root}states/{s["abbr"].lower()}.html"{attrs}>{esc(s["name"])}</a>: {prog} '
            f'({esc(e["agency"])}). {line}{phone}</li>')


def chip_section(data, root, lang='en'):
    """The guide's list of every state: a sentence that sums it up, then each state, and the states with no entry,
    pointed to the national Insure Kids Now line."""
    c = chip(data)
    es = lang == 'es'
    items, with_income = '', 0
    missing = []
    for s in data['states']:
        e = c['states'].get(s['abbr'])
        if not e:
            missing.append(s)
            continue
        with_income += bool(e.get('income'))
        items += chip_line(data, s, e, root, lang)
    n = len(c['states'])
    when = lib.fecha(c['checked_on']) if es else lib.pretty_date(c['checked_on'])
    names = pp_names([s['name'] for s in missing], lang) if missing else ''
    if es:
        summary = (f'La página del estado indica un límite de ingresos para niños en {with_income} de los {n} lugares de la '
                   'lista; en los demás, la agencia tiene las cifras.')
        label = 'El programa de Medicaid y CHIP para niños de cada estado'
        note = (f'Revisado el {esc(when)} en la página de cada estado. Cada estado lleva a su página de ayuda, en inglés.'
                + (f' Para {esc(names)}, cuya página no se pudo leer, llame a Insure Kids Now al '
                   '<a href="tel:+18775437669">1-877-543-7669</a>.' if missing else ''))
    else:
        summary = (f"The state's page states an income limit for children in {with_income} of the {n} places listed; in "
                   'the rest, the agency has the figures.')
        label = "Each state's Medicaid and CHIP coverage for kids"
        note = (f"Checked {esc(when)} on each state's own page. Each state links to its page of help."
                + (f' For {esc(names)}, whose pages could not be read, call Insure Kids Now at '
                   '<a href="tel:+18775437669">1-877-543-7669</a>.' if missing else ''))
    return (f'<p>{esc(summary)}</p><ul class="pplist" role="list" aria-label="{esc(label)}">{items}</ul>'
            f'<p class="src">{note}</p>')


def chip_es_box(data, s, root='../../'):
    """The Spanish card on a state's page for Latino families (es/latino/<st>.html): the state's children's Medicaid and
    CHIP coverage, its income limit or a line to ask, where to apply and the phone, each linked to the state's page."""
    e = chip(data)['states'].get(s['abbr'])
    if not e:
        return ''
    where = 'el Distrito de Columbia' if s['abbr'] == 'DC' else s['name']
    short = (f'{e["program"]} es seguro médico gratis o de bajo costo para niños y adolescentes en {where}. '
             'Puede solicitar en cualquier momento del año.')
    more = ('Cubre chequeos, vacunas, médico y hospital, recetas y cuidado dental. '
            + (e.get('income_es') or 'Pregunte en la agencia cuál es el límite de ingresos para su familia.'))
    if e.get('note_es'):
        more += ' ' + e['note_es']
    acts = ''
    if e.get('phone'):
        acts += f'<a class="btn call" href="{lib.tel_href(e["phone"])}">Llamar al {esc(e["phone"])}</a>'
    if e.get('apply_url') and e['apply_url'] != e['page']:
        acts += f'<a class="btn" href="{esc(e["apply_url"])}" rel="noopener" hreflang="en">Solicitar (en inglés)</a>'
    acts += f'<a class="btn" href="{esc(e["page"])}" rel="noopener" hreflang="en">Sitio web (en inglés)</a>'
    c = chip(data)
    when = lib.fecha(c['checked_on'])
    srcs = list(dict.fromkeys([e['page']] + e.get('sources', []) + [c['federal_source']]))
    links = ' '.join(f'<a href="{esc(u)}" rel="noopener" hreflang="en">{i}</a>' for i, u in enumerate(srcs, 1))
    return (f'<section class="wrap slim" id="seguro-ninos"><h2>Seguro médico para niños en {esc(s["name"])}</h2>'
            f'<article class="card" id="{s["abbr"].lower()}-coverage-es"><h3>{esc(e["program"])}</h3>'
            f'<p class="short">{esc(short)}</p><p class="actions">{acts}</p>'
            f'<details class="more"><summary>Más sobre esto<span class="sr">: {esc(e["program"])}</span></summary>'
            f'<p>{esc(more)}</p><p class="org">{esc(e["agency"])}</p>'
            f'<p><a href="{root}es/{topic_path("kids-health-coverage")}#by-state">Vea todos los estados</a>.</p>'
            f'<p class="src">Revisado el {esc(when)} en la página del estado. Fuentes (en inglés): {links}</p>'
            '</details></article></section>')


# ---------------------------------------------------------------- diabetes camps, by state
# Added December 21, 2026: diabetes camps for children and families (data/ymt/diabetes-camps.json), each read on its own
# page: the American Diabetes Association's page for an ADA camp, the camp's own site for every other camp. They show as
# a state-by-state list in the camp section of help/diabetes.html and its Spanish twin ("table": "diabetes_camps"), and
# as one line in the "learns differently or has a disability" row of each state page that has a camp. A session with
# dates shows only through its last day (scripts/ads.py today); after that the build takes it down.
DC_KINDS = {'overnight': ('Overnight camp', 'Campamento con pernocta'), 'day': ('Day camp', 'Campamento de día'),
            'teen': ('Teen weekend', 'Fin de semana para adolescentes'), 'family': ('Family camp', 'Campamento familiar'),
            'cit': ('Counselors in training', 'Consejeros en formación'), 'lit': ('Leaders in training', 'Líderes en formación'),
            'leadership': ('Leadership program', 'Programa de liderazgo'), 'friend': ('Bring a friend or sibling', 'Con un amigo o hermano'),
            'adult': ('Adult weekend', 'Fin de semana para adultos')}


def dcamps(data):
    return data.get('dcamps') or {'camps': []}


def dc_open(sess, on):
    """A session still to come: no dates yet, or its last day is today or later."""
    return (sess.get('end') or sess.get('start') or '9999') >= on


def dc_dates(a, b, es):
    """June 13 to 19, 2027 / del 13 al 19 de junio de 2027."""
    ya, ma, da = (int(x) for x in a.split('-'))
    if not b or b == a:
        return lib.fecha(a) if es else lib.pretty_date(a)
    yb, mb, db = (int(x) for x in b.split('-'))
    if es:
        if (ya, ma) == (yb, mb):
            return f'del {da} al {db} de {lib.MESES[ma - 1]} de {yb}'
        return f'del {da} de {lib.MESES[ma - 1]} al {db} de {lib.MESES[mb - 1]} de {yb}'
    if (ya, ma) == (yb, mb):
        return f'{lib.MONTHS[ma - 1]} {da} to {db}, {yb}'
    return f'{lib.MONTHS[ma - 1]} {da} to {lib.MONTHS[mb - 1]} {db}, {yb}'


def dc_ages(ages, es):
    if not ages:
        return ''
    if ages == 'all ages':
        return 'todas las edades' if es else 'all ages'
    if ages.endswith(' and up'):
        return f'{ages[:-7]} años o más' if es else ages
    if '-' in ages:
        a, b = ages.split('-')
        return f'de {a} a {b} años' if es else f'ages {a} to {b}'
    return f'{ages} años' if es else f'age {ages}'


def dc_money(n):
    return f'${n:,}'


def dc_session(sess, es):
    if sess.get('label'):
        what = sess['label_es' if es else 'label']
    else:
        what = DC_KINDS[sess['kind']][1 if es else 0]
    if sess.get('where'):
        what += f' ({sess["where_es" if es else "where"]})'
    bits = [b for b in (dc_ages(sess.get('ages', ''), es),
                        dc_dates(sess['start'], sess.get('end'), es) if sess.get('start') else '') if b]
    text = esc(what) + (', ' + esc(', '.join(bits)) if bits else '')
    if 'price' in sess:
        per = {'family': (' por familia', ' a family'), 'week': (' por semana', ' a week')}.get(sess.get('per'), ('', ''))[0 if es else 1]
        if sess.get('per') == 'week':
            price = dc_money(sess['price']) + per
        else:
            price = (f'precio patrocinado {dc_money(sess["price"])}{per}' if es else f'sponsored price {dc_money(sess["price"])}{per}')
            if sess.get('price_out'):
                price += (f' en el estado, {dc_money(sess["price_out"])} fuera del estado' if es
                          else f' in state, {dc_money(sess["price_out"])} out of state')
        if sess.get('full'):
            price += f' (precio completo {dc_money(sess["full"])})' if es else f' (full price {dc_money(sess["full"])})'
        text += f': <strong>{esc(price)}</strong>'
    return text


def dc_item(c, root, on, es, state_name=''):
    attrs = '' if (es or not c.get('url_es')) else ' hreflang="es"'
    if es and not c.get('url_es'):
        attrs = ' hreflang="en"'
    eng = ' (en inglés)' if es and not c.get('url_es') else (' (in Spanish)' if c.get('url_es') and not es else '')
    head = f'<strong><a href="{esc(c["url"])}" rel="noopener"{attrs}>{esc(c["name"])}</a>{eng}</strong>'
    where = f'{c["city"]}, {c["state"]}' if c.get('city') else state_name
    site = c.get('site')
    if site:
        where += (' (en ' if es else ' (at ') + site + ')'
    elif c.get('site_tbd'):
        where += ' (sede por anunciar)' if es else ' (site to be announced)'
    line = f'{head}: {esc(where)}. {esc(c["org"])}.'
    if c.get('type'):
        line += f' Para diabetes tipo {c["type"]}.' if es else f' For type {c["type"]} diabetes.'
    if c.get('programs'):
        line += ' ' + esc(c['programs_es' if es else 'programs'])
    shown = [x for x in c['sessions'] if dc_open(x, on)]
    dated = [x for x in c['sessions'] if x.get('start')]
    if shown:
        line += '<ul>' + ''.join(f'<li>{dc_session(x, es)}</li>' for x in shown) + '</ul>'
    if c.get('dates_tbd') or (dated and not [x for x in shown if x.get('start')]):
        line += (' <em>Las fechas de la próxima temporada aún no están publicadas.</em>' if es
                 else ' <em>Dates for the next season are not posted yet.</em>')
    if c.get('note'):
        line += ' ' + esc(c['note_es' if es else 'note'])
    if c.get('aid'):
        line += ' Hay ayuda económica.' if es else ' Financial help is available.'
    contact = []
    if c.get('address'):
        contact.append(esc(c['address']))
    for k in ('phone', 'phone2'):
        if c.get(k):
            contact.append(f'<a href="{lib.tel_href(c[k])}">{esc(c[k])}</a>')
    if c.get('email'):
        contact.append(f'<a href="mailto:{esc(c["email"])}">{esc(c["email"])}</a>')
    if contact:
        line += ' ' + ' · '.join(contact) + '.'
    when = lib.fecha(c['checked_on']) if es else lib.pretty_date(c['checked_on'])
    line += f' <span class="src">{"Revisado el" if es else "Checked"} {esc(when)}.</span>'
    return f'<li>{line}</li>'


def dc_by_state(data):
    by = defaultdict(list)
    for c in dcamps(data)['camps']:
        by[c['state']].append(c)
    return by


def dc_section(data, root, lang='en'):
    """Every camp, state by state: each state's camps, each linked to its own page, with its sessions still to come."""
    es = lang == 'es'
    on = data.get('today') or ads.today()
    by = dc_by_state(data)
    out, jump = '', []
    for s in data['states']:
        camps = by.get(s['abbr'])
        if not camps:
            continue
        code = s['abbr'].lower()
        jump.append(f'<a href="#camps-{code}">{esc(s["name"])}</a>')
        label = f'Campamentos para la diabetes en {s["name"]}' if es else f'Diabetes camps in {s["name"]}'
        out += (f'<h3 id="camps-{code}">{icon("pin", root)} {esc(s["name"])}</h3>'
                f'<ul class="camplist" role="list" aria-label="{esc(label)}">'
                + ''.join(dc_item(c, root, on, es, s['name']) for c in sorted(camps, key=lambda c: c['name'])) + '</ul>')
    n, k = len(dcamps(data)['camps']), len(jump)
    if es:
        intro = (f'<p id="camps-by-state"><strong>{n} campamentos en {k} estados.</strong> Vaya a su estado: '
                 + ' · '.join(jump) + '.</p>')
        note = ('Cada campamento se revisó en su propia página: la de la Asociación Americana de la Diabetes para sus '
                'campamentos y el sitio del campamento para los demás. Los precios patrocinados son lo que paga la familia '
                'después del aporte de la Asociación; quitamos cada sesión cuando pasa su fecha. Si su estado no aparece, use '
                'el buscador de la Asociación o el de la Diabetes Education & Camping Association.')
    else:
        intro = (f'<p id="camps-by-state"><strong>{n} camps in {k} states.</strong> Jump to your state: '
                 + ' · '.join(jump) + '.</p>')
        note = ("Each camp was checked on its own page: the American Diabetes Association's page for its camps, and the "
                "camp's own site for the rest. A sponsored price is what a family pays after the Association's share; each "
                "session comes off this list once its dates pass. Don't see your state? Use the Association's camp finder or "
                "the Diabetes Education & Camping Association's.")
    return intro + out + f'<p class="src">{note}</p>'


def dc_state_line(data, s, root='../'):
    """The line in a state page's "learns differently" row: the state's diabetes camps, each linked, and the full list."""
    camps = dc_by_state(data).get(s['abbr'])
    if not camps:
        return ''
    names = ', '.join(f'<a href="{esc(c["url"])}" rel="noopener">{esc(c["name"])}</a>'
                      + (f' ({esc(c["city"])})' if c.get('city') else '') for c in sorted(camps, key=lambda c: c['name']))
    return (f'<strong>Diabetes camp:</strong> in {esc(the_state(s))}, {names}. '
            f'<a href="{root}{topic_path("diabetes")}#camps-{s["abbr"].lower()}">Ages, dates and prices</a>.')


TABLES = {'postpartum': pp_section, 'childcare': cc_section, 'paidleave': pl_section, 'chip': chip_section,
          'tanf': tanf_section, 'tanf_tribal': tanf_tribal_section,
          'diabetes_camps': dc_section}


def topic_checked(data, t):
    """When a guide's facts were checked: its own checked_on (a guide added after the rest), else the guides' date."""
    return t.get('checked_on') or data['topics']['checked_on']


def build_topic(data, t):
    """One plain guide: what the program is and who it is for, the steps, where to go, the guide built for the reader,
    the other guides, and the agency pages every fact came from."""
    slug, root = t['slug'], '../'
    path = topic_path(slug)
    checked = topic_checked(data, t)
    nat = {r['id']: r for r in data['resources']}
    glance = icon_summary('At a glance', [(i, topic_text(x, root)) for i, x in t['glance']], root)
    top = (f'<section class="hero slim"><div class="wrap"><p class="crumbs"><a href="{root}help.html">Find help</a> '
           f'<span aria-hidden="true">›</span> {esc(t["nav"])}</p><h1>{esc(t["h1"])}</h1>'
           f'<p class="lede">{topic_text(t["lede"], root)}</p>{glance}</div></section>')
    secs = ''
    for s in t['sections']:
        inner = ''.join(f'<p>{topic_text(p, root)}</p>' for p in s.get('paras', []))
        if s.get('list'):
            if s.get('list_intro'):
                inner += f'<p>{topic_text(s["list_intro"], root)}</p>'
            inner += '<ul>' + ''.join(f'<li>{topic_text(x, root)}</li>' for x in s['list']) + '</ul>'
        inner += ''.join(f'<p>{topic_text(p, root)}</p>' for p in s.get('paras_after', []))
        if s.get('table') in TABLES:
            inner += TABLES[s['table']](data, root)
        secs += f'<section class="wrap slim" id="{esc(s["id"])}"><h2>{esc(s["h2"])}</h2>{inner}</section>'
    steps = (f'<section class="wrap" id="steps"><h2>{esc(t["steps_h2"])}</h2><figure class="steps-fig">'
             f'<figcaption class="sr">{esc(t["steps_h2"])}, step by step</figcaption>'
             + flow([(i, topic_text(x, root)) for i, x in t['steps']], 'flow', root) + '</figure></section>')
    listed = []
    for c in t['cards']:
        if 'use' in c:
            listed.append(card(nat[c['use']], root, f'{slug}--{c["use"]}'))
        else:
            listed.append(card(dict(c, reviewed_on=checked), root))
    where = (f'<section class="wrap" id="where"><h2>Where to go</h2><p class="quiet">Open "More about this" on a listing for '
             f'the next step and where it was checked.</p><div class="cards">{"".join(listed)}</div></section>')
    routes = ''.join(f'<li>{icon(i, root)}<strong>{esc(who)}.</strong> {topic_text(x, root)}</li>' for i, who, x in t['routes'])
    routes = ('<section class="wrap" aria-labelledby="for-you"><div class="localbox"><h2 id="for-you">More help made for you</h2>'
              f'<ul class="iconlist" role="list">{routes}</ul></div></section>')
    by = {x['slug']: x for x in topics(data)}
    related = ''.join(f'<li><a href="{root}{topic_path(r)}">{esc(by[r]["nav"])}</a></li>' for r in t['related'])
    related = ('<section class="wrap slim" aria-labelledby="related-h"><h2 id="related-h">More plain guides</h2>'
               f'<ul class="statelinks">{related}<li><a href="{root}help.html">Every need, in one place</a></li>'
               f'<li><a href="{root}states.html">Help in your state</a></li></ul></section>')
    srcs = ''.join(f'<li><a href="{esc(u)}" rel="noopener">{esc(label)}</a></li>' for u, label in t['sources'])
    sources = (f'<section class="wrap slim" id="sources"><h2>Sources</h2><p class="quiet">Checked {esc(lib.pretty_date(checked))} '
               'on each agency\'s own website. Rules and amounts change, so the agency has the last word. '
               f'See something out of date? <a href="{root}report.html">Tell us</a>.</p><ul>{srcs}</ul></section>')
    twin = slug in topics_es(data)
    switch = lang_switch(f'{slug}.html', f'../{es_topic_path(slug)}', 'en') if twin else ''
    body = switch + top + secs + steps + where + routes + related + sources
    base = f"https://{data['site']['domain']}/"
    about = {'@type': 'WebPage', '@id': base + path, 'url': base + path, 'name': t['h1'], 'description': t['desc'],
             'inLanguage': 'en', 'isPartOf': {'@id': base + '#website'}, 'lastReviewed': checked}
    return page(data, path, t['title'], t['desc'], body,
                head_extra=(hreflang_links(data, slug) if twin else '')
                + structured_data(about, breadcrumbs(data, [('Find help', 'help.html'), (t['nav'], path)])))


# ---------------------------------------------------------------- the plain guides in Spanish (es/)
# Added November 30, 2026, at the owner's request: a national Spanish section, es/help.html and es/help/<slug>.html,
# one page for each plain guide. The words come from data/ymt/topics-es.json; icons, phone numbers, figures and the
# shape of each page come from the English guide (data/ymt/topics.json), so the two pages say the same thing. Outside
# links go to the agency's own page in Spanish where it has one (topics-es.json "spanish_pages", each checked), and
# say "(en inglés)" where it has none. Each English guide and its Spanish twin name each other with hreflang links
# and a link at the top of the page. Like the English guides, these read as ordinary guides: no crisis box, no quick
# exit and no ads; the footer keeps the line about Google ads and cookies, in Spanish.
ES_HOME = 'es/help.html'
EN = ' (en inglés)'
NAV_ES = [('es/help.html', 'Guías en español'), ('ohio/es/help.html', 'Ohio en español'), ('christmas.html', 'Navidad'),
          ('help.html', 'Buscar ayuda'), ('states.html', 'Por estado')]
FOOT_ES = [('es/help.html', 'Guías en español'), ('ohio/es/help.html', 'OhioMom en español'), ('help.html', 'Buscar ayuda'),
           ('states.html', 'Por estado'), ('about.html', 'Quiénes somos'), ('privacy.html', 'Privacidad'),
           ('report.html', 'Reportar un problema')]


def es_topic_path(slug):
    return f'es/help/{slug}.html'


def topics_es(data):
    """The Spanish words for each plain guide, by slug."""
    return {t['slug']: t for t in data.get('topics_es', {}).get('topics', [])}


def spanish_page(data, url):
    """True when an outside page is in Spanish (checked, and listed in topics-es.json)."""
    return url in data.get('topics_es', {}).get('spanish_pages', {})


def in_spanish(href):
    """A page of this site that is in Spanish."""
    return href.startswith(('es/', 'ohio/es/'))


def hreflang_links(data, slug):
    """The English guide and its Spanish twin, named in the head of both."""
    base = f"https://{data['site']['domain']}/"
    en, es = base + topic_path(slug), base + es_topic_path(slug)
    return (f'\n<link rel="alternate" hreflang="en" href="{en}">\n<link rel="alternate" hreflang="es" href="{es}">'
            f'\n<link rel="alternate" hreflang="x-default" href="{en}">')


def lang_switch(en_href, es_href, current, es_label='En español'):
    """The language link at the top of <main>: the page in the other language, each name in its own language."""
    if current == 'en':
        return (f'<nav class="langs" aria-label="Language"><div class="wrap"><a lang="en" hreflang="en" href="{en_href}" '
                f'aria-current="page">English</a><a lang="es" hreflang="es" href="{es_href}">{esc(es_label)}</a></div></nav>')
    return (f'<nav class="langs" aria-label="Idioma"><div class="wrap"><a lang="es" hreflang="es" href="{es_href}" '
            f'aria-current="page">Español</a><a lang="en" hreflang="en" href="{en_href}">In English</a></div></nav>')


def es_href(target, root=''):
    """Where a [label](target) link in topics-es.json goes (as topic_href), and whether that page is in English."""
    href = topic_href(target, root)
    english = not (target.startswith(('#', 'tel:')) or in_spanish(target))
    return href, english


def es_text(data, text, root=''):
    """Plain words from topics-es.json, escaped, with [label](target) made into links. A link to a page in English says so."""
    out, last = [], 0
    for m in TOPIC_LINK.finditer(text):
        out.append(esc(text[last:m.start()]))
        target = m.group(2)
        href, english = es_href(target, root)
        if target.startswith('https://') and spanish_page(data, target):
            english = False
        attrs = ' rel="noopener"' if target.startswith('https://') else ''
        if english:
            attrs += ' hreflang="en"'
        if target.startswith('guide:') or target in ('aoo-family', 'aoo-guide'):
            attrs += ' lang="en"'  # a sister guide's own name
        out.append(f'<a href="{esc(href)}"{attrs}>{esc(m.group(1))}</a>' + (EN if english else ''))
        last = m.end()
    return ''.join(out) + esc(text[last:])


def es_listing(data, r, words):
    """A national or guide listing with its Spanish words. Phone numbers stay; a Spanish page may replace a link."""
    out = dict(r)
    out.update({k: v for k, v in words.items() if k in ('name', 'org', 'what', 'how', 'phone_label', 'url', 'links', 'sources')})
    if 'url' in words or 'sources' in words:  # re-checked in Spanish on that day
        out['reviewed_on'] = data['topics_es']['checked_on']
    return out


def es_card(data, r, root='', cid=None):
    """A short card in Spanish, the same shape as card(): the name, one line, and the buttons; the rest folded."""
    rid = esc(cid or r['id'])
    short, rest = split_first(r['what'])
    out = [f'<article class="card" id="{rid}"><h3>{esc(r["name"])}</h3><p class="short">{esc(short)}</p>']
    acts = []
    if r.get('phone'):
        acts.append(f'<a class="btn call" href="{dial_href(r)}">Llamar al {esc(r["phone"])}</a>')
    if r.get('url'):
        english = not spanish_page(data, r['url'])
        acts.append(f'<a class="btn" href="{esc(r["url"])}" rel="noopener"' + (' hreflang="en"' if english else '')
                    + f'>Sitio web{EN if english else ""}</a>')
    out.append('<p class="actions">' + ''.join(acts) + '</p>')
    more = [f'<p class="org">{esc(r["org"])}</p>']
    if rest:
        more.append(f'<p>{esc(rest)}</p>')
    more.append(f'<p><strong>Siguiente paso:</strong> {esc(r["how"])}</p>')
    if r.get('phone') and r.get('phone_label'):
        more.append(f'<p class="note">Teléfono: {esc(r["phone_label"])}</p>')
    if r.get('links'):
        more.append('<p class="actions">' + ''.join(
            f'<a class="btn plain" href="{esc(link["url"])}" rel="noopener"'
            + ('' if spanish_page(data, link['url']) else ' hreflang="en"')
            + f'>{esc(link["label"])}{"" if spanish_page(data, link["url"]) else EN}</a>' for link in r['links']) + '</p>')
    srcs = ', '.join(f'<a href="{esc(u)}" rel="noopener">{i}</a>' + ('' if spanish_page(data, u) else EN)
                     for i, u in enumerate(r['sources'], 1))
    more.append(f'<p class="src">Revisado el {esc(lib.fecha(r["reviewed_on"]))}. Fuentes: {srcs}</p>')
    out.append(f'<details class="more"><summary>Más sobre esto<span class="sr">: {esc(r["name"])}</span></summary>'
               f'{"".join(more)}</details></article>')
    return ''.join(out)


def page_es(data, path, title, desc, body, head_extra=''):
    """The page around a Spanish guide: the same look as page(), in Spanish, with lang="es". These pages take no ads,
    so no ad code loads on them; the footer still says how Google ads use cookies on the rest of the site."""
    site = data['site']
    root = '../' * path.count('/')
    url = f"https://{site['domain']}/{path}"
    full_title = f"{title} | {site['name']}"
    nav = ''.join(f'<a href="{root}{h}"' + (' aria-current="page"' if h == path else '')
                  + ('' if in_spanish(h) else ' hreflang="en"') + f'>{esc(t)}</a>' for h, t in NAV_ES)
    foot = ''.join(f'<a href="{root}{h}">{esc(t)}</a>' for h, t in FOOT_ES)
    foot += f'<a href="{root}help.html#help-now">Líneas de ayuda</a>'
    who = data['topics_es'].get('guides_who', {})
    related = ' · '.join(f'<a href="{url_}" lang="en" hreflang="en">{esc(name)}</a> ({esc(who.get(k, w))})'
                         for k, (name, url_, w) in GUIDES.items())
    return f'''<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(full_title)}</title>
<meta name="description" content="{esc(desc)}">
<meta name="referrer" content="no-referrer">
<link rel="canonical" href="{esc(url)}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="{esc(site['name'])}">
<meta property="og:url" content="{esc(url)}">
<meta property="og:title" content="{esc(full_title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:locale" content="es_US">
{share_tags(f"https://{site['domain']}/assets/share.jpg", f"{site['name']}: ayuda para mamás en los 50 estados. Gratis y sin registrarse.", root)}
<link rel="stylesheet" href="{root}assets/ymt.css">{head_extra}
</head>
<body>
<a class="skip" href="#main">Saltar al contenido</a>
<header class="top"><a class="logo" href="{root}index.html" hreflang="en">{logo_html(site['name'])}</a><nav class="mainnav" aria-label="Principal">{nav}</nav></header>
<main id="main">
{body}
</main>
<footer class="foot">
<p class="footnav">{foot}</p>
<p>Fundado por {esc(site['founder'])}. ¿Ve algo desactualizado, o conoce un grupo que deberíamos incluir? <a href="{root}report.html">Repórtelo aquí</a>; puede escribirnos en español.</p>
<p class="small">¿Está en peligro ahora mismo? Llame al 911. {esc(site['name'])} es un directorio de información, no un servicio de emergencia ni un proveedor de asesoría legal, médica o financiera. Los contactos vienen de fuentes oficiales y de organizaciones publicadas, y no se confirman por teléfono. No hace falta registrarse. Contamos las visitas sin cookies, y nada de lo que escribe se envía. Cualquier anuncio viene de Google, puede usar cookies y lleva la etiqueta Anuncio. Vea <a href="{root}privacy.html" hreflang="en">Privacidad</a>{EN}.</p>
<p class="small">¿Mamá en Ohio? Vea <a href="{root}ohio/es/help.html">OhioMom en español</a>.</p>
<p class="small related">Más guías gratis, en inglés: {related}</p>
</footer>
<script src="{root}assets/ymt.js"></script>
</body>
</html>
'''


def es_topic_links(data, root):
    """Every Spanish guide as a tile with its icon, for the landing page (es/help.html, so the guides are help/<slug>.html)."""
    es = topics_es(data)
    return ''.join(f'<li><a href="help/{t["slug"]}.html">{icon(t["icon"], root)}<span>{esc(es[t["slug"]]["nav"])}</span></a></li>'
                   for t in topics(data) if t['slug'] in es)


def build_topic_es(data, t, w):
    """The Spanish twin of build_topic: the same parts in the same order, t for the shape and w for the words."""
    slug, root = t['slug'], '../../'
    path = es_topic_path(slug)
    checked = t.get('checked_on') or data['topics_es']['checked_on']
    words = data['topics_es'].get('listings', {})
    nat = {r['id']: r for r in data['resources']}
    glance = icon_summary('De un vistazo', [(i, es_text(data, x, root)) for (i, _), x in zip(t['glance'], w['glance'])], root)
    top = (f'<section class="hero slim"><div class="wrap"><p class="crumbs"><a href="../help.html">Guías en español</a> '
           f'<span aria-hidden="true">›</span> {esc(w["nav"])}</p><h1>{esc(w["h1"])}</h1>'
           f'<p class="lede">{es_text(data, w["lede"], root)}</p>{glance}</div></section>')
    secs = ''
    for s in w['sections']:
        inner = ''.join(f'<p>{es_text(data, p, root)}</p>' for p in s.get('paras', []))
        if s.get('list'):
            if s.get('list_intro'):
                inner += f'<p>{es_text(data, s["list_intro"], root)}</p>'
            inner += '<ul>' + ''.join(f'<li>{es_text(data, x, root)}</li>' for x in s['list']) + '</ul>'
        inner += ''.join(f'<p>{es_text(data, p, root)}</p>' for p in s.get('paras_after', []))
        if s.get('table') in TABLES:
            inner += TABLES[s['table']](data, root, 'es')
        secs += f'<section class="wrap slim" id="{esc(s["id"])}"><h2>{esc(s["h2"])}</h2>{inner}</section>'
    steps = (f'<section class="wrap" id="steps"><h2>{esc(w["steps_h2"])}</h2><figure class="steps-fig">'
             f'<figcaption class="sr">{esc(w["steps_h2"])}, paso a paso</figcaption>'
             + flow([(i, es_text(data, x, root)) for (i, _), x in zip(t['steps'], w['steps'])], 'flow', root) + '</figure></section>')
    listed = []
    for c in t['cards']:
        if 'use' in c:
            listed.append(es_card(data, es_listing(data, nat[c['use']], words[c['use']]), root, f'{slug}--{c["use"]}'))
        else:
            listed.append(es_card(data, es_listing(data, dict(c, reviewed_on=checked), w['cards'][c['id']]), root))
    where = (f'<section class="wrap" id="where"><h2>Adónde ir</h2><p class="quiet">Abra «Más sobre esto» en cada opción para '
             f'ver el siguiente paso y dónde se revisó.</p><div class="cards">{"".join(listed)}</div></section>')
    routes = ''.join(f'<li>{icon(i, root)}<strong>{esc(who)}.</strong> {es_text(data, x, root)}</li>'
                     for (i, _, _), (who, x) in zip(t['routes'], w['routes']))
    routes = ('<section class="wrap" aria-labelledby="for-you"><div class="localbox"><h2 id="for-you">Más ayuda pensada para usted</h2>'
              f'<ul class="iconlist" role="list">{routes}</ul></div></section>')
    es = topics_es(data)
    related = ''.join(f'<li><a href="{r}.html">{esc(es[r]["nav"])}</a></li>' for r in t['related'] if r in es)
    related = ('<section class="wrap slim" aria-labelledby="related-h"><h2 id="related-h">Más guías sencillas</h2>'
               f'<ul class="statelinks">{related}<li><a href="../help.html">Todas las guías en español</a></li>'
               f'<li><a href="{root}states.html" hreflang="en">Ayuda en su estado{EN}</a></li></ul></section>')
    when = esc(lib.fecha(checked))
    srcs = ''.join(f'<li><a href="{esc(u)}" rel="noopener"' + ('' if spanish_page(data, u) else ' hreflang="en"')
                   + f'>{esc(label)}</a>{"" if spanish_page(data, u) else EN}, revisado el {when}</li>' for u, label in w['sources'])
    sources = (f'<section class="wrap slim" id="sources"><h2>Fuentes</h2><p class="quiet">Revisamos cada dato en el sitio web '
               'de la agencia. Las reglas y las cantidades cambian, así que la agencia tiene la última palabra. Cuando la agencia '
               'no tiene la página en español, el enlace dice «en inglés». ¿Ve algo desactualizado? '
               f'<a href="{root}report.html">Díganos</a>; puede escribir en español.</p><ul>{srcs}</ul></section>')
    switch = lang_switch(f'{root}{topic_path(slug)}', f'{slug}.html', 'es')
    body = switch + top + secs + steps + where + routes + related + sources
    base = f"https://{data['site']['domain']}/"
    about = {'@type': 'WebPage', '@id': base + path, 'url': base + path, 'name': w['h1'], 'description': w['desc'],
             'inLanguage': 'es', 'isPartOf': {'@id': base + '#website'}, 'lastReviewed': checked}
    trail = [(data['topics_es']['landing']['nav'], ES_HOME), (w['nav'], path)]
    return page_es(data, path, w['title'], w['desc'], body,
                   head_extra=hreflang_links(data, slug) + structured_data(about, breadcrumbs(data, trail)))


def build_es_home(data):
    """es/help.html: the Spanish guides, OhioMom in Spanish, and the rest of the site, which is in English."""
    land = data['topics_es']['landing']
    root = '../'
    guides = ('<section class="wrap" aria-labelledby="guides-h"><h2 id="guides-h">Guías paso a paso</h2>'
              '<p>Cada guía explica un programa o un tipo de familia: quién califica, cómo solicitar y adónde ir. '
              f'Revisado el {esc(lib.fecha(data["topics_es"]["checked_on"]))} en los sitios web de las agencias.</p>'
              f'<nav class="glance" aria-label="Guías en español"><ul>{es_topic_links(data, root)}</ul></nav></section>')
    ohio = ('<section class="wrap slim" aria-labelledby="ohio-h"><div class="localbox"><h2 id="ohio-h">¿Vive en Ohio?</h2>'
            '<p>OhioMom tiene páginas en español sobre vivienda, ayuda con las cuentas, embarazo y bebé, y para mamás que '
            f'crían solas: <a href="{root}ohio/es/help.html">OhioMom en español</a>.</p></div></section>')
    more = ('<section class="wrap slim" aria-labelledby="more-h"><h2 id="more-h">Más ayuda en el sitio, en inglés</h2>'
            '<p>El resto del sitio está en inglés por ahora.</p><ul class="statelinks">'
            f'<li><a href="{root}help.html" hreflang="en">Toda la ayuda en un solo lugar{EN}</a></li>'
            f'<li><a href="{root}states.html" hreflang="en">Ayuda en su estado{EN}</a></li>'
            f'<li><a href="{root}christmas.html" hreflang="en">Ayuda para Navidad{EN}</a></li></ul></section>')
    latino = ''
    if community('latino'):
        latino = ('<section class="wrap slim" aria-labelledby="latino-h"><div class="localbox"><h2 id="latino-h">Grupos latinos '
                  'cerca de usted</h2><p>Centros comunitarios, ayuda en español, becas, cultura y cámaras de comercio hispanas, '
                  f'en todos los estados: <a href="{root}es/latino/index.html">Familias latinas e hispanas</a>.</p></div></section>')
    body = hero(esc(land['h1']), esc(land['lede'])) + guides + latino + ohio + more
    base = f"https://{data['site']['domain']}/"
    about = {'@type': 'CollectionPage', '@id': base + ES_HOME, 'url': base + ES_HOME, 'name': land['h1'],
             'description': land['desc'], 'inLanguage': 'es', 'isPartOf': {'@id': base + '#website'}}
    return page_es(data, ES_HOME, land['title'], land['desc'], body,
                   head_extra=structured_data(about, breadcrumbs(data, [(land['nav'], ES_HOME)])))


def build_connect(data):
    prim = [r for r in data['resources'] if r['section'] == 'connect']
    also = [r for r in data['resources'] if 'connect' in r.get('also', [])]
    site = data['site']
    tiles = [('people', 'groups', 'Groups for moms', len(prim)), ('cup', 'hard-days', 'Support for the hard days', len(also))]
    glance = ('<nav class="glance needglance" aria-label="At a glance: this page"><ul>' + ''.join(
        f'<li><a href="#{sid}">{icon(ico)}<span>{label} <small><b>{n}</b> listing{"s" if n != 1 else ""}</small></span></a></li>'
        for ico, sid, label, n in tiles if n) + '</ul></nav>')
    body = hero('Meet other moms', 'New in town, home all day with a baby, or just want someone who gets it? Moms groups, feeding '
                'groups and people who have been there, near you or online.', glance) + f'''
<section class="group wrap" id="groups"><h2>Groups for moms</h2><p class="quiet">Local chapters and meetups run by volunteers. Groups differ, so ask how one runs before you go.</p>{cards(prim)}</section>
<section class="group wrap" id="hard-days"><h2>Support for the hard days</h2><p class="quiet">Feeding help and support lines from people who have been there.</p>{cards(also, '', {r['id']: 'connect--' + r['id'] for r in also})}</section>
<section class="wrap"><div class="localbox"><strong>Ohio mom?</strong> <a href="{esc(site['ohio_path'])}">OhioMom</a> lists Ohio groups, meetups and events by region and county.</div></section>
<section class="wrap cta"><h2>Run a group, or know a good one?</h2><p>If it is free or low cost and good for moms, we want to list it. Nobody pays to be listed here.</p><p><a class="btn big" href="report.html">Tell us about it</a></p></section>'''
    return page(data, 'connect.html', 'Meet other moms',
                'Moms groups, breastfeeding groups and support for the hard days, in person and online, across the U.S.', body,
                head_extra=structured_data(breadcrumbs(data, [('Meet other moms', 'connect.html')])), slots=('topic-connect', 'topic'))


# The U.S. as a grid of equal tiles, roughly where each state sits on the map: (abbreviation, row, column), row by row.
US_TILES = [
    ('AK', 0, 0), ('ME', 0, 10),
    ('WI', 1, 5), ('VT', 1, 9), ('NH', 1, 10),
    ('WA', 2, 0), ('ID', 2, 1), ('MT', 2, 2), ('ND', 2, 3), ('MN', 2, 4), ('IL', 2, 5), ('MI', 2, 6), ('NY', 2, 8), ('MA', 2, 9),
    ('OR', 3, 0), ('NV', 3, 1), ('WY', 3, 2), ('SD', 3, 3), ('IA', 3, 4), ('IN', 3, 5), ('OH', 3, 6), ('PA', 3, 7), ('NJ', 3, 8),
    ('CT', 3, 9), ('RI', 3, 10),
    ('CA', 4, 0), ('UT', 4, 1), ('CO', 4, 2), ('NE', 4, 3), ('MO', 4, 4), ('KY', 4, 5), ('WV', 4, 6), ('VA', 4, 7), ('MD', 4, 8),
    ('DE', 4, 9),
    ('AZ', 5, 1), ('NM', 5, 2), ('KS', 5, 3), ('AR', 5, 4), ('TN', 5, 5), ('NC', 5, 6), ('SC', 5, 7), ('DC', 5, 8),
    ('OK', 6, 3), ('LA', 6, 4), ('MS', 6, 5), ('AL', 6, 6), ('GA', 6, 7),
    ('HI', 7, 0), ('TX', 7, 3), ('FL', 7, 8),
]


def state_grid(data, href=None):
    """Every state and D.C. as one tile with its two letters, each a link to its page. Plain links in a list, in reading
    order (row by row), so it works with no script, from the keyboard and with a screen reader, which reads each
    tile's full name after its letters."""
    names = {s['abbr']: s['name'] for s in data['states']}
    missing = sorted(set(names) - {a for a, _, _ in US_TILES})
    if missing:
        sys.exit(f'scripts/ymt_build.py: no tile in US_TILES for {", ".join(missing)}')
    href = href or (lambda a: f'states/{a.lower()}.html')
    tiles = ''.join(f'<li style="grid-area:{r + 1}/{c + 1}"><a href="{href(a)}" title="{esc(names[a])}">'
                    f'{a}<span class="sr"> {esc(names[a])}</span></a></li>' for a, r, c in US_TILES if a in names)
    return f'<ul class="usgrid" aria-label="Map of the states">{tiles}</ul>'


def build_states_index(data):
    items = ''.join(f'<li><a href="states/{s["abbr"].lower()}.html">{esc(s["name"])}<small>{s["abbr"]}</small></a></li>' for s in data['states'])
    n_dc = sum(1 for s in data['states'] if s['abbr'] == 'DC')
    tiles = [glance_item('pin', len(data['states']), f'state pages, D.C. included' if n_dc else 'state pages'),
             glance_item('house', len(data['counties']), 'county pages', 'county.html'),
             glance_item('heart', sum(1 for r in data['resources'] if r['scope'] == 'US'), 'national listings', 'help.html')]
    glance = f'<figure class="glance"><figcaption>On this site</figcaption><ul>{"".join(tiles)}</ul></figure>'
    body = (hero('Help by state', 'SNAP, WIC, health coverage and child care help are run state by state, so your state\'s page has '
                   'the right office and phone number. Tap yours on the map, or open the list.', glance)
            + f'<section class="wrap mapwrap">{state_grid(data)}'
            f'<details class="maplist"><summary>All {len(data["states"])} as a list</summary><ul class="statelist">{items}</ul></details>'
            '<p class="note">Looking for help close to home? Open your state for the list of its counties, or <a href="county.html">find your county by ZIP code</a>. Looking for something national? See <a href="help.html">Find help</a>. Outside the U.S.? <a href="world.html">Choose your country</a>.</p></section>')
    return page(data, 'states.html', 'Help by state',
                'Pick your state for SNAP, WIC, child care, health coverage, disability help and domestic violence resources.', body,
                head_extra=structured_data(breadcrumbs(data, [('Help by state', 'states.html')])))


def biggest_counties(data, st, n=2):
    """The state's most populous counties (Census 2024 estimates), most people first."""
    return sorted((c for c in data['counties'] if c['state'] == st), key=lambda c: -c.get('pop', 0))[:n]


def fits(desc):
    """A description short enough that search results show it whole, counted as it is written in the page."""
    return len(esc(desc)) <= 158


def state_intro(data, s):
    """The opening lines of a state page, written to a mom in that state: the state's own name for the program she is
    most likely to need and not know the name of (early intervention), and the counties most of its moms live in."""
    name, code = esc(s['name']), s['abbr'].lower()
    whose = 'the District\'s' if s['abbr'] == 'DC' else f'{name}\'s'
    out = (f'Raising kids in {name} and need a hand? Pick what you need below: {whose} own offices come first, then '
           'national lines that work anywhere.')
    ei = s.get('early_intervention', {}).get('name')
    if ei:
        out += (f' If your baby or toddler seems behind, {whose} early intervention program is '
                f'<a href="#{code}-ei">{esc(ei)}</a>, and you can call it yourself.')
    big = biggest_counties(data, s['abbr'])
    if len(big) == 2 and big[0]['name'] != s['name']:
        links = ' or '.join(f'<a href="{code}/{county_slug(c["name"])}.html">{esc(c["name"])}</a>' for c in big)
        out += (f' For housing, legal aid and clinics close to home, open your {esc(county_noun(s["abbr"]))}, such as {links}, '
                'from the list below.')
    return out + ' <a href="../states.html">Choose another state</a>.'


def state_desc(s):
    """Search-result line for a state page: the state's own early intervention program by name, then the rest."""
    ei = s.get('early_intervention', {}).get('name')
    tries = []
    if ei:
        tries.append(f'Free help for moms in {s["name"]}: SNAP, WIC, energy bills, housing and shelter, child care, and {ei} '
                     'for babies and toddlers.')
        tries.append(f'Free help for moms in {s["name"]}: SNAP, WIC, housing, child care and {ei}.')
    tries.append(f'Free help for moms in {s["name"]}: housing and shelter, SNAP, WIC, child care, health coverage and disability services.')
    return next((t for t in tries if fits(t)), tries[-1])


def build_state(data, s):
    secs = sec_map(data)
    recs = lib.state_records(s, data)
    have = {kind(r) for r in recs}
    # The state's own offices first, then every national listing the state does not already have its own version of.
    everything = recs + [r for r in data['resources'] if REPLACED_BY_STATE.get(r['id']) not in have]
    camps = xmas.by_state().get(s['abbr'], [])
    notes = state_guide_notes(s)
    # The pregnancy and new baby row also says how long Medicaid lasts in this state after the pregnancy ends.
    notes['pregnancy-baby'] = pp_state_line(data, s) + ' ' + pl_state_line(data, s)
    # The learns-differently row also names the state's diabetes camps, when it has one (data/ymt/diabetes-camps.json).
    dc = dc_state_line(data, s)
    if dc:
        notes['kids-differently'] = notes.get('kids-differently', GUIDE_NOTES.get('kids-differently', '')) + ' ' + dc
    rows = ''.join(row(secs[sid], everything, '../', campaigns_card(data, s['abbr'], camps) if sid == 'christmas' and camps else '',
                       with_topic_note(notes.get(sid, GUIDE_NOTES.get(sid, '')), data, sid, '../'))
                   for sid in STATE_SECTIONS)
    local = ''
    if s.get('local_site'):
        ls = s['local_site']
        local = f'<div class="localbox"><strong>Ohio mom?</strong> <a href="../{esc(ls["path"])}">{esc(ls["name"])}</a> is {esc(ls["what"][0].lower() + ls["what"][1:])}</div>'
    intro = state_intro(data, s)
    # A country with the same name (Georgia): say which is which, and link to the other.
    for c in data['world']['countries']:
        if c.get('us_state') == s['abbr']:
            intro += (f' This page is the U.S. state. Looking for the country? '
                      f'<a href="../countries/{c["slug"]}.html">{esc(c["name"])}</a>.')
    body = (hero(f'{esc(s["name"])}: help for moms', intro, county_pick(data, s) + local, 'slim')
            + finder(f'Search every {s["name"]} listing', 'shelter, rent, WIC, child care…', pop=QUICK_SEARCHES) + needs(rows)
            + county_list(data, s) + native_line(s, extra=community_lines(s))
            + '<section class="wrap slim"><p><strong>Meet other moms.</strong> Find a group near you or online. <a href="../connect.html">Meet moms</a></p></section>'
            + featured_slot(data, s['abbr'], s['name']) + kind_word('#take-care', '../')
            # The same state on the family's other free guides, in the same words on every guide (scripts/family_states.py).
            + state_section(s['abbr'], s['name'], state_slug(s['name']), leave_out=('ymt',), cls='wrap slim', icon=icon('pin', '../') + ' ')
            + closing('../'))
    path = f'states/{s["abbr"].lower()}.html'
    desc = state_desc(s)
    base = f"https://{data['site']['domain']}/"
    about = {'@type': 'CollectionPage', '@id': base + path, 'url': base + path, 'name': f'{s["name"]}: help for moms',
             'description': desc, 'inLanguage': 'en', 'isPartOf': {'@id': base + '#website'},
             'about': {'@type': 'State', 'name': s['name']}}
    trail = breadcrumbs(data, [('Help by state', 'states.html'), (s['name'], path)])
    return page(data, path, f'{s["name"]}: help for moms', desc, body, head_extra=structured_data(about, trail),
                slots=(f'state-{s["abbr"].lower()}', 'state'), scripts=kind_word_scripts('../'))


# ---------------------------------------------------------------- outside the U.S.
WORLD_SECTIONS = ['help-now', 'housing', 'food-bills', 'pregnancy-baby', 'kids-differently', 'single-parent', 'take-care', 'connect']


def country_pick(world, root=''):
    options = '<option value="">Choose your country</option>' + ''.join(
        f'<option value="{root}countries/{c["slug"]}.html">{esc(c["name"])}</option>' for c in world['countries'])
    return (f'<div class="statepick"><label for="countrypick">Start with your country</label>'
            f'<select id="countrypick" data-state-pick>{options}</select><a href="{root}world.html">All countries</a></div>')


# A country whose English name takes "the" in a sentence: "in the Philippines", "in the United Kingdom". Headings, titles,
# lists and the map keep the plain name ("The Bahamas", "Philippines"); only words inside a sentence use in_name. A name
# written with a capital The ("The Bahamas") is lowered by itself; any other the-country is listed here by its code.
THE_COUNTRIES = {
    'AE',  # the United Arab Emirates
    'BS',  # the Bahamas
    'CD',  # the Democratic Republic of the Congo
    'CF',  # the Central African Republic
    'CG',  # the Republic of the Congo
    'CZ',  # the Czech Republic
    'DO',  # the Dominican Republic
    'GB',  # the United Kingdom
    'GM',  # the Gambia
    'KM',  # the Comoros
    'MH',  # the Marshall Islands
    'MV',  # the Maldives
    'NL',  # the Netherlands
    'PH',  # the Philippines
    'SB',  # the Solomon Islands
    'US',  # the United States
    'VA',  # the Vatican
}


def in_name(c):
    """The country's name as it reads inside a sentence: "in the Philippines", "in the Bahamas", "in Canada"."""
    name = c['name']
    if name.startswith('The '):
        return 'the ' + name[4:]
    return ('the ' + name) if c.get('code') in THE_COUNTRIES else name


def possessive(c):
    """"the Philippines' own services", "Canada's own services": a plural the-name takes the apostrophe alone."""
    name = in_name(c)
    return name + ("'" if name.startswith('the ') and name.endswith('s') else "'s")


# The U.S. summaries name U.S. programs (WIC, Head Start), so the pages outside the U.S. say it their own way.
WORLD_SUMMARIES = {
    'help-now': 'Safety, crisis support and urgent needs. Free, and most lines are open any hour.',
    'housing': 'A safe place to stay, and help leaving an unsafe home.',
    'food-bills': 'Family payments, child benefits and one number that finds local help.',
    'pregnancy-baby': 'Breastfeeding help, maternity benefits and support with a new baby.',
    'kids-differently': 'Help lines for children, and for parents worried about a child.',
    'single-parent': 'Parenting alone, separating, and families split across borders.',
    'take-care': 'Someone to talk to on the hard days, in pregnancy and after.',
    'connect': 'Groups where moms meet other moms, near you or online.',
}


def world_rows(data, records, root='', country=None):
    """The needs, each closed until she opens it. On world.html only the needs that have something in them. On a
    country page every need, in the same order on every country: a need with nothing listed for the country yet says
    so, gives the emergency number and asks for a service to add, so a thin page reads the same as a full one."""
    secs = {sid: dict(sec, summary=WORLD_SUMMARIES.get(sid, sec['summary'])) for sid, sec in sec_map(data).items()}
    out = ''
    for sid in WORLD_SECTIONS:
        if any(r['section'] == sid or sid in r.get('also', []) for r in records):
            out += row(secs[sid], records, root)
        elif country:
            out += empty_need(secs[sid], country, root)
    return out


def empty_need(sec, c, root=''):
    """A need with no listing for this country yet: the same row as any other, with a plain line where the cards go."""
    return (f'<details class="need" id="{sec["id"]}"><summary><span class="ico" aria-hidden="true">{sec["icon"]}</span>'
            f'<h2>{esc(sec["label"])}</h2><span class="nsum">{esc(sec["summary"])}</span>'
            f'<span class="ncount">Not listed yet</span></summary><p class="pending">We have not listed a service in '
            f'{esc(in_name(c))} for this yet. If you or your child are in danger, call {esc(c["emergency"]["number"])}, or open '
            f'<a href="#help-now">Get help now</a>. Know a free service for moms here? <a href="{root}report.html">Tell us</a> '
            f'and we will add it.</p></details>')


def emergency_card(c):
    e = c['emergency']
    return (f'<li><a class="phonecard" href="tel:{esc(e["number"])}">Call {esc(e["number"])}'
            f'<small>Emergency in {esc(in_name(c))}: {esc(e["label"])}</small></a></li>')


WORLD_MAP = lib.DATA / 'world-map.json'  # Natural Earth outlines, made by scripts/world_map_data.py
DOT_AREA = 24  # a country drawn smaller than this (in square map units) also gets a dot, so it can be found and tapped (Albania, Armenia and North Macedonia, at 22, among them)


def world_map(world):
    """The map on world.html: every country, grey; every country with a page, pink and a link to it (the United States
    links to the state pages). A country too
    small to draw at this scale (Singapore, Barbados) is a dot at its label point, and a very small one gets a dot too.
    A new country in world.json is shaded the next time this runs; one that is not on the map stops the build."""
    m = json.loads(WORLD_MAP.read_text(encoding='utf-8'))
    covered = {c['code'] for c in world['countries']}
    shapes = {c['code']: c for c in m['countries'] if c.get('code')}
    points = {p['code']: p for p in m['points']}
    missing = sorted(covered - set(shapes) - set(points))
    if missing:
        sys.exit(f'scripts/ymt_build.py: {", ".join(missing)} not in {WORLD_MAP.relative_to(ROOT)}')
    # The United States has no country page: it links to the states instead.
    targets = [(c['slug'], c['code'], c['name'], f'countries/{c["slug"]}.html') for c in world['countries']]
    if 'US' in shapes and 'US' not in covered:
        targets.append(('united-states', 'US', 'United States: help by state', 'states.html'))
    linked = {code for _, code, _, _ in targets}
    grey = ''.join(f'<path d="{c["d"]}"/>' for c in m['countries'] if c.get('code') not in linked)
    links = ''
    for _, code, name, href in sorted(targets):
        shape = shapes.get(code)
        x, y = (shape or points[code])['label']
        inner = f'<title>{esc(name)}</title>' + (f'<path d="{shape["d"]}"/>' if shape else '')
        if not shape or shape['area'] < DOT_AREA:
            inner += f'<circle cx="{x}" cy="{y}" r="5"/>'
        links += f'<a href="{href}" aria-label="{esc(name)}" data-country="{code}">{inner}</a>'
    return (f'<svg class="worldmap" viewBox="0 0 {m["width"]} {m["height"]}" role="group" '
            f'aria-label="World map. The {len(covered)} countries with their own page are shaded and link to it.">'
            f'<g class="land" aria-hidden="true">{grey}</g><g class="covered">{links}</g></svg>')


def build_world(data):
    world = data['world']
    items = ''.join(f'<li><a href="countries/{c["slug"]}.html"><span aria-hidden="true">{c["flag"]}</span> {esc(c["name"])}'
                    f'<small>Emergency {esc(c["emergency"]["number"])}</small></a></li>' for c in world['countries'])
    lede = ('Raising children outside the U.S.? Pick your country for its own emergency number, crisis lines, family payments '
            'and support, or use the help below, which works in any country. Free, private, no sign-up.')
    n = len(world['countries'])
    top = hero('Help for moms, anywhere in the world', lede, country_pick(world))
    body = (top
            + f'<section class="wrap mapwrap" id="countries"><h2>Find your country</h2>'
            f'<p class="quiet">The {n} countries in pink have their own page, and the United States leads to its states. '
            f'Tap yours, or open the list.</p>{world_map(world)}'
            f'<details class="maplist"><summary>All {n} countries as a list</summary><ul class="statelist">{items}</ul></details>'
            '<p class="note">More countries are on the way. Living in the U.S.? <a href="states.html">Choose your state</a>. '
            'Know a free service for moms in your country? <a href="report.html">Tell us</a>.</p></section>'
            + '<section class="wrap" id="emergency"><h2>Emergency numbers</h2>'
            '<p class="quiet">Each country\'s emergency number, for the countries we cover so far.</p>'
            f'<ul class="phonecards">{"".join(emergency_card(c) for c in world["countries"])}</ul></section>'
            + finder('Search help that works in any country', 'helpline, breastfeeding, custody…', NO_MATCH_WORLD)
            + needs(world_rows(data, world['worldwide'])))
    desc = ('Free help for moms outside the U.S.: crisis and domestic violence lines, family payments, breastfeeding and '
            'postpartum support, country by country.')
    base = f"https://{data['site']['domain']}/"
    about = {'@type': 'CollectionPage', '@id': base + 'world.html', 'url': base + 'world.html', 'name': 'Help for moms, anywhere in the world',
             'description': desc, 'inLanguage': 'en', 'isPartOf': {'@id': base + '#website'}}
    return page(data, 'world.html', 'Help for moms around the world', desc, body,
                head_extra=structured_data(about, breadcrumbs(data, [('Worldwide', 'world.html')])), slots=('topic-help', 'topic'),
                danger='In danger right now? Call your local emergency number.', help_lines='#help-now')


# What each need is for, said to a mother, for the opening lines of a country page.
FOR_WHAT = {
    'help-now': 'for urgent help', 'housing': 'if home is not safe', 'food-bills': 'for money, food and family payments',
    'pregnancy-baby': 'for pregnancy and a new baby', 'kids-differently': 'if you are worried about a child',
    'single-parent': 'if you are raising children on your own', 'take-care': 'when you need someone to talk to',
    'connect': 'to meet other mothers',
}


def lower_first(text):
    """'Someone to talk to' -> 'someone to talk to', but 'NHS 111' and 'WhatsApp line' stay as they are."""
    return text[0].lower() + text[1:] if len(text) > 1 and text[1].islower() else text


def own_lines(c, n=3):
    """The country's own listings, the urgent ones first, as they lead its page."""
    return sorted(c['resources'], key=lambda r: (not r.get('urgent'), c['resources'].index(r)))[:n]


def country_intro(c):
    """The opening lines of a country page, written to a mother there: the emergency number, the country's own lines by
    name and what each is for, and the language the day's kind word is in."""
    where = esc(re.sub(r' \(.*\)$', '', in_name(c)))  # "Georgia (the country)" reads as Georgia here; the page says which
    num = esc(c['emergency']['number'])
    out = f'Raising children in {where}? If you or your child are in danger, call <a href="tel:{num}">{num}</a>.'
    mine = own_lines(c)
    if mine:
        named = [f'<a href="#{esc(r["id"])}">{esc(r["name"])}</a>' + ('' if r['name'].endswith(')') else
                 f' ({esc(lower_first(r["chip"]) if r.get("chip") else FOR_WHAT.get(r["section"], "for help"))})') for r in mine]
        lst = named[0] if len(named) == 1 else ', '.join(named[:-1]) + ' and ' + named[-1]
        whose = re.sub(r' \(.*\)', '', possessive(c))
        out += f' {esc(whose[0].upper() + whose[1:])} own services come first, such as {lst}.'
        out += ' Then come lines that work in any country.'
    else:
        out += f' We have not listed {esc(re.sub(r" [(].*[)]", "", possessive(c)))} own services yet, so the help below is the kind that works in any country.'
    out += ' Pick what you need, or search.'
    local = extras.local_language(c.get('lang'))
    if local:
        lname = extras.read_translation(local[0]).get('name', '')
        lname = re.sub(r' \(.*\)$', '', lname)
        if lname:
            out += f' Today\'s kind word, near the end of the page, is in {esc(lname)}, with the English under it.'
    out += ' <a href="../world.html">Choose another country</a>.'
    return out


def country_desc(c):
    """Search-result line for a country page: the emergency number and the country's own lines by name."""
    head = f'Free help for moms in {in_name(c)}: emergency {c["emergency"]["number"]}'
    names = [r['name'] for r in own_lines(c)]
    tail = ', crisis lines, family payments, breastfeeding and postpartum support.'
    for k in range(len(names), 0, -1):
        d = head + ', ' + ', '.join(names[:k]) + ' and more help for mothers.'
        if fits(d):
            return d
    d = head + tail
    return d if fits(d) else f'Free help for moms in {in_name(c)}: emergency {c["emergency"]["number"]}, crisis lines and family support.'


# Countries Nina's Map has a guide for (ninas-map.com/world/<slug>.html, checked to exist November 30, 2026).
NINA_WORLD = {k: k for k in ('argentina', 'australia', 'bangladesh', 'bolivia', 'botswana', 'brazil', 'cambodia', 'canada', 'chile',
                             'colombia', 'costa-rica', 'ecuador', 'guatemala', 'india', 'indonesia', 'japan', 'kenya', 'malaysia',
                             'mexico', 'namibia', 'nepal', 'panama', 'paraguay', 'peru', 'philippines', 'south-africa', 'taiwan',
                             'tanzania', 'thailand')}
NINA_WORLD['new-zealand'] = 'aotearoa-new-zealand'


def build_country(data, c):
    world = data['world']
    mine = [dict(r, scope=c['code']) for r in c['resources']]
    everything = mine + world['worldwide']
    intro = country_intro(c)
    if c.get('us_state'):  # a country with the name of a U.S. state (Georgia): link to the state, so the two are never mixed up
        st = next(s for s in data['states'] if s['abbr'] == c['us_state'])
        intro += (f' This page is the country. Looking for the U.S. state? '
                  f'<a href="../states/{st["abbr"].lower()}.html">{esc(st["name"])}, U.S. state</a>.')
    body = (hero(f'<span aria-hidden="true">{c["flag"]}</span> {esc(c["name"])}: help for moms', intro, '', 'slim')
            + finder(f'Search every listing for {in_name(c)}', 'helpline, benefit, breastfeeding…', NO_MATCH_WORLD)
            + needs(world_rows(data, everything, '../', c)
                    + (f'<p><strong>Indigenous families.</strong> <a href="https://ninas-map.com/world/{NINA_WORLD[c["slug"]]}.html">'
                       f'Nina\'s Map: {esc(c["name"])}</a> lists help and community for Indigenous peoples in {esc(in_name(c))}.</p>'
                       if c['slug'] in NINA_WORLD else ''))
            + kind_word('#take-care', '../', c.get('lang'))
            + closing('../', 'Numbers are free to call unless the listing says otherwise. '))
    path = f'countries/{c["slug"]}.html'
    desc = country_desc(c)
    base = f"https://{data['site']['domain']}/"
    about = {'@type': 'CollectionPage', '@id': base + path, 'url': base + path, 'name': f'{c["name"]}: help for moms',
             'description': desc, 'inLanguage': 'en', 'isPartOf': {'@id': base + '#website'},
             'about': {'@type': 'Country', 'name': c['name']}}
    trail = breadcrumbs(data, [('Worldwide', 'world.html'), (c['name'], path)])
    return page(data, path, f'{c["name"]}: help for moms', desc, body, head_extra=structured_data(about, trail),
                slots=(f'country-{c["code"].lower()}', 'country'),
                danger=f'In danger right now? Call {c["emergency"]["number"]}.', scripts=kind_word_scripts('../', c.get('lang')),
                help_lines='#help-now')


def county_pick(data, s):
    """Local listings for each county of the state, one choice away: a picker beside the heading, and the same counties
    as plain links lower on the page (county_list), which search engines follow."""
    counties = sorted((c for c in data['counties'] if c['state'] == s['abbr']), key=lambda c: c['name'])
    if not counties:
        return ''
    code = s['abbr'].lower()
    if len(counties) == 1:
        return (f'<p class="countylink"><a href="{code}/{county_slug(counties[0]["name"])}.html">Local listings for {esc(s["name"])}</a>: '
                'public housing, legal aid, health centers, school districts and Head Start.</p>')
    noun = county_noun(s['abbr'])
    options = f'<option value="">Choose your {noun}</option>' + ''.join(
        f'<option value="{code}/{county_slug(c["name"])}.html">{esc(c["name"])}</option>' for c in counties)
    # Or a ZIP code (December 19, 2026): the front page's ZIP lookup (county.html#zip=, assets/county.js), for the mom who
    # does not know her county's name. Hidden until the script shows it, so there is never a box that does nothing.
    zipbox = zip_find('statezip', 'Or type your ZIP code', '../county.html')
    return (f'<div class="statepick"><label for="countypick">Local help in your {noun}</label>'
            f'<select id="countypick" data-state-pick>{options}</select><a href="#counties">See the list</a></div>{zipbox}')


def zip_find(box_id, label, to):
    """A ZIP code box that opens the county page for that ZIP code (county.html#zip=, assets/county.js; the ZIP code goes
    after the # and is never sent). Hidden until assets/ymt.js shows it, so there is never a box that does nothing.
    On state pages and, from December 19, 2026, the help page."""
    return (f'<div class="quickfind statezip" data-zipfind data-to="{to}" hidden><div class="qf">'
            f'<label for="{box_id}">{esc(label)}</label><span class="qrow">'
            f'<input id="{box_id}" type="search" inputmode="numeric" maxlength="5" autocomplete="postal-code" '
            f'enterkeyhint="go" placeholder="ZIP code" aria-describedby="{box_id}msg">'
            '<button class="btn big" type="button">Find</button></span>'
            f'<span class="qmsg" id="{box_id}msg" role="status"></span></div></div>')


def county_list(data, s):
    """Every county of the state as a link to its own page."""
    counties = sorted((c for c in data['counties'] if c['state'] == s['abbr']), key=lambda c: c['name'])
    if not counties:
        return ''
    code = s['abbr'].lower()
    items = ''.join(f'<li><a href="{code}/{county_slug(c["name"])}.html">{esc(c["name"])}</a></li>' for c in counties)
    many = county_noun(s['abbr'], plural=True)
    one = county_noun(s['abbr'])
    # A long list narrows as she types (December 19, 2026), so a phone need not scroll past a hundred names. Hidden until
    # the script shows it; the full list of links stays on the page for everyone and for search engines.
    narrow = ''
    if len(counties) > 12:
        narrow = (f'<div class="countyfilter" data-countyfilter data-one="1 {esc(one)} matches." data-many=" {esc(many)} match." hidden>'
                  f'<label for="countyq">Find your {esc(one)}</label>'
                  f'<input id="countyq" type="search" autocomplete="off" enterkeyhint="search" placeholder="Type its name" '
                  f'aria-controls="countylist" aria-describedby="countyqmsg">'
                  f'<span class="qmsg" id="countyqmsg" role="status"></span></div>')
    whose = (f'for each of {esc(s["name"])}\'s {len(counties)} {esc(many)}' if len(counties) > 1
             else f'for {"the " if s["name"].startswith("District") else ""}{esc(s["name"])}')
    return (f'<section class="wrap" id="counties"><h2>Local help by {esc(county_noun(s["abbr"]))}</h2>'
            f'<p class="quiet">Public housing, housing counselors, legal aid, health centers, school districts and Head Start, '
            f'{whose}.</p>{state_glance(s, len(counties), many)}{narrow}<ul class="statelist countylist" id="countylist">{items}</ul></section>')


def state_glance(s, n_counties, many):
    """How many places the county pages of a state list, by kind, counted from the same files the county pages are
    written from (assets/us/<state>.json): the health center and Head Start sites in each county, and the agencies,
    counselors, districts and legal aid programs based in the state."""
    shard = county_shards().get(s['abbr'])
    if not shard:
        return ''
    cs = list(shard['c'].values())
    based = lambda table: sum(1 for v in shard.get(table, {}).values() if v[-1] == s['abbr'])
    counts = [('clinic', sum(len(c.get('health', [])) for c in cs), 'health center site', 'health center sites'),
              ('blocks', sum(len(c.get('headStart', [])) for c in cs), 'Head Start site', 'Head Start sites'),
              ('key', based('ph'), 'public housing agency', 'public housing agencies'),
              ('house', based('hu'), 'housing counselor', 'housing counselors'),
              ('book', based('sd'), 'school district', 'school districts'),
              ('scales', based('lg'), 'legal aid program', 'legal aid programs')]
    items = ''.join(glance_item(ico, n, one if n == 1 else many, root='../') for ico, n, one, many in counts if n)
    where = (f'Across {esc(s["name"])}\'s {n_counties} {esc(many)}, our pages list' if n_counties > 1
             else f'For {"the " if s["name"].startswith("District") else ""}{esc(s["name"])}, our page lists')
    return f'<figure class="glance"><figcaption>{where}</figcaption><ul>{items}</ul></figure>' if items else ''


COUNTY_SOURCES = [  # in the order the rows appear on the page
    ('pha', 'Public housing and Section 8', "HUD's list of public housing agencies, from its {0}. How vouchers work is on HUD's {1}",
     [('https://hudgis-hud.opendata.arcgis.com/datasets/HUD::public-housing-authorities-1', 'open data site'),
      ('https://www.hud.gov/helping-americans/housing-choice-vouchers-tenants', 'Housing Choice Voucher page')],
     "A county lists the agencies with their office there or named for it, then the nearest others in the state, then "
     "the state's own voucher program where it has one. Programs a service provider runs for one group of people are left out."),
    ('hud', 'Housing counselors', "HUD's list of approved housing counseling agencies, also on its {0} and {1}",
     [('https://www.hud.gov/i_want_to/talk_to_a_housing_counselor', 'housing counselor page'), ('https://data.hud.gov/housing_counseling.html', 'counselor search')],
     'Counselors are matched to a county by the ZIP code of their office, and nearby ones are shown by distance.'),
    ('lg', 'Free legal help', "the Legal Services Corporation's list of the legal aid programs it funds and its map of the areas "
     "they serve, also searchable in its {0}. What legal aid helps with is on its {1}",
     [('https://www.lsc.gov/about-lsc/what-legal-aid/i-need-legal-help', 'legal aid finder'),
      ('https://www.lsc.gov/about-lsc/what-legal-aid', 'page on what legal aid does')],
     'A county is matched to the program whose service area holds it.'),
    ('hrsa', 'Health centers', "the Health Resources and Services Administration's list of health center sites, also searchable in its {0} and {1}",
     [('https://findahealthcenter.hrsa.gov/', 'Find a Health Center tool'), ('https://data.hrsa.gov/data/download', 'data downloads')],
     'School, mobile-van and residential sites are left out.'),
    ('sd', 'School districts', "the National Center for Education Statistics' list of public school districts, also searchable in "
     "its {0}. What the row says about evaluations comes from the {1} and {2}",
     [('https://nces.ed.gov/ccd/districtsearch/', 'district search'),
      ('https://www.parentcenterhub.org/preschoolers/', 'Center for Parent Information and Resources page on preschool special education'),
      ('https://www.law.cornell.edu/cfr/text/34/300.503', 'the federal rule on written notice')],
     'A district is listed in each county its boundary covers. Charter schools and high-school-only districts are left out.'),
    ('hs', 'Head Start', "the Office of Head Start's list of open program locations, also searchable in its {0} and {1}",
     [('https://headstart.gov/center-locator', 'center locator'), ('https://headstart.gov/how-apply', 'how to apply')],
     'Locations with no phone number in the list are left out.'),
]


# Where the "Help for moms and babies" row comes from, for county.html's list of sources (only once there is data).
MH_SOURCE = ('mh', 'Help for moms and babies',
             "each program's own published list: state health departments' WIC and health department lists, the federal "
             "NPI Registry, and the member and group lists of Parents as Teachers, the National Diaper Bank Network and La "
             "Leche League USA. Every source, and the ones we cannot use yet and why, is in our {0}",
             [('https://github.com/travisvought-byte/Ohiomom/blob/main/data/ymt/local-help/registry.json', 'list of sources')],
             'Each card names its source and the date it was copied. A listing is placed in the county where it is, or in each '
             'county it says it serves; nearby ones are shown by distance when the county has none.')

def county_shows(n):
    """What every county page holds, as icon tiles, in the words of this page's own lede."""
    kinds = [('key', 'Where to apply for housing help'), ('scales', 'Free legal help'), ('clinic', 'Low-cost health care'),
             ('book', 'Free evaluations for your child'), ('blocks', 'Head Start')]
    items = ''.join(f'<li><span class="gtile">{icon(ico)}<span>{esc(label)}</span></span></li>' for ico, label in kinds)
    return f'<figure class="glance shows"><figcaption>What each of our {n:,} county pages shows</figcaption><ul>{items}</ul></figure>'


def build_county(data):
    """Find your county: by state and county, or by ZIP code. assets/county.js finds it and opens its own page
    (build_county_pages). The sources of every county listing are explained here."""
    options = '<option value="">Choose your state</option>' + ''.join(
        f'<option value="{s["abbr"].lower()}" data-fips="{STATE_FIPS[s["abbr"]]}">{esc(s["name"])}</option>' for s in data['states'])
    find = ('<div class="countyfind" data-county-find hidden>'
            f'<div><label for="cstate">State</label><select id="cstate">{options}</select></div>'
            '<div><label for="ccounty">County</label><select id="ccounty" disabled><option value="">Choose a state first</option></select></div>'
            '<div><label for="zip">Or your ZIP code</label><input id="zip" type="search" inputmode="numeric" maxlength="5" '
            'autocomplete="off" enterkeyhint="go" placeholder="5 digits"></div></div>'
            '<p class="quiet" id="cmsg" role="status"></p>')
    lede = ('Want help close to home? Pick your county, or type your ZIP code, to see where to apply for housing help, free '
            'legal help, low-cost health care, free evaluations for your child and Head Start near you. Free, private, no sign-up.')
    hero_html = (f'<section class="hero slim"><div class="wrap"><h1 id="ctitle">Help near you</h1>'
                 f'<p class="lede" id="clede">{esc(lede)}</p>{find}{county_shows(len(data["counties"]))}</div></section>')
    fallback = ('<section class="wrap"><p>Finding a county by ZIP code needs JavaScript, which seems to be off or still loading. '
                'You can still <a href="states.html">choose your state</a>: each state page lists its counties, and each county '
                'has its own page.</p></section>')
    def sentence(key, template, links):
        # {0}, {1}... in the template are the links, in order; their numbers on each card follow the same order.
        parts = re.split(r'\{(\d)\}', template)
        out = []
        for i, part in enumerate(parts):
            if i % 2:
                u, t = links[int(part)]
                out.append(f'<a data-src="{key}" href="{esc(u)}" rel="noopener">{esc(t)}</a>')
            else:
                out.append(esc(part))
        return ''.join(out)
    srcs = list(COUNTY_SOURCES)
    if local_help():
        srcs.insert(2, MH_SOURCE)
    items = ''.join(f'<li><strong>{esc(label)}:</strong> {sentence(key, what, links)}. {esc(note)}</li>'
                    for key, label, what, links, note in srcs)
    sources = (f'<section class="wrap slim" id="sources"><h2>Where these listings come from</h2><ul>{items}</ul>'
               '<p class="note">Listings are copied from these federal lists by a program, not checked by phone, and the date of '
               'the copy is on each one. A Website button appears only when that website loaded in our automatic check. '
               'If something is wrong, <a href="report.html">tell us</a>.</p>'
               '<p class="note">Nothing you type on this page is saved. A ZIP code is matched inside your browser, using a list '
               'your browser downloads for the first digit of the code.</p></section>')
    body = (hero_html + f'\n<div id="county-app">{fallback}</div>\n'
            + kind_word('help.html#take-care') + '\n' + sources)
    return page(data, 'county.html', 'Help near you, by county',
                'Public housing, housing counselors, legal aid, health centers, school districts and Head Start in every U.S. county, '
                'from federal directories, free.',
                body, head_extra=structured_data(breadcrumbs(data, [('Help near you, by county', 'county.html')])),
                scripts='\n<script src="assets/county.js"></script>' + kind_word_scripts(), slots=('county',))


# ---------------------------------------------------------------- one page for every U.S. county
# assets/county.js once drew a county in the browser from assets/us/<state>.json. Search engines and slow phones read
# a written page better, so every county now has its own: states/<state>/<county-slug>.html, written here from the
# same files, with the same rows and cards. county.html stays as the way to find a county by state or ZIP code.
MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']


def county_slug(name):
    """'Prince George's County' -> 'prince-george-s-county', 'Doña Ana County' -> 'dona-ana-county'. The same rule is in
    assets/county.js."""
    plain = ''.join(ch for ch in unicodedata.normalize('NFKD', name) if not unicodedata.combining(ch))
    return re.sub(r'[^a-z0-9]+', '-', plain.lower()).strip('-')


def county_path(st, name):
    return f'states/{st.lower()}/{county_slug(name)}.html'


GUIDE_COUNTIES = 'https://guide.vethomeguard.org/counties/'
# where the Veteran and Resident Guide's slug for a county differs from ours (its names drop apostrophes and accents)
GUIDE_SLUG = {('tx', 'la-salle-county'): 'lasalle-county', ('il', 'de-witt-county'): 'dewitt-county',
              ('va', 'charles-city-county'): 'charles-city', ('va', 'james-city-county'): 'james-city'}


def guide_county_url(st, name):
    """The county's page on the Veteran and Resident Guide, which names its veterans service office. Connecticut's
    guide is by old county, not planning region, so a region links to the state's list."""
    code = st.lower()
    if code == 'ct':
        return GUIDE_COUNTIES + 'ct/'
    s = county_slug(name.replace("'", '').replace('ñ', ' ').replace('Ñ', ' '))
    return f'{GUIDE_COUNTIES}{code}/{GUIDE_SLUG.get((code, s), s)}.html'


def county_shards():
    """{'OH': the parsed assets/us/oh.json, ...}, read once."""
    if not hasattr(county_shards, 'cache'):
        county_shards.cache = {p.stem.upper(): json.loads(p.read_text(encoding='utf-8'))
                               for p in sorted((ROOT / 'assets' / 'us').glob('*.json')) if re.fullmatch(r'[a-z]{2}', p.stem)}
    return county_shards.cache


def christmas_shard():
    p = ROOT / 'assets' / 'us' / 'christmas.json'
    return json.loads(p.read_text(encoding='utf-8')) if p.exists() else None


def _pretty(iso):
    y, m, d = str(iso).split('-')
    return f'{MONTHS[int(m) - 1]} {int(d)}, {y}'


def _count(n, one, many):
    return f'{n} {one if n == 1 else many}'


def _words(items):
    return items[0] if len(items) < 2 else ', '.join(items[:-1]) + ' and ' + items[-1]


def _safe_url(u):
    return u if re.fullmatch(r'https?://[^\s"\'<>]+', u or '') else ''


def _tel1(p):
    return 'tel:+1' + re.sub(r'\D', '', str(p))


def _source_line(key, asof):
    links = next(s[3] for s in COUNTY_SOURCES if s[0] == key)
    nums = ' '.join(f'<a href="{esc(u)}" rel="noopener">{i}</a>' for i, (u, _t) in enumerate(links, 1))
    return f'<p class="src">Federal data as of {esc(_pretty(asof))}, not confirmed by phone. Sources: {nums}</p>'


def _next(text):
    return f'<p><strong>Next step:</strong> {esc(text)}</p>'


def _ccard(cid, name, short, phone, web, more):
    acts = f'<a class="btn call" href="{_tel1(phone)}">Call {esc(phone)}</a>'
    if _safe_url(web):
        acts += f'<a class="btn" href="{esc(web)}" rel="noopener">Website</a>'
    return (f'<article class="card" id="{esc(cid)}"><h3>{esc(name)}</h3><p class="short">{esc(short)}</p>'
            f'<p class="actions">{acts}</p><details class="more"><summary>More about this<span class="sr">: {esc(name)}</span></summary>'
            f'{"".join(more)}</details></article>')


def _place(street, city, st, zip_):
    return ', '.join(x for x in (street, f'{city}, {st}' + (f' {zip_}' if zip_ else '')) if x)


def _away(miles, county):
    return f'About {_count(miles, "mile", "miles")} from the middle of {county}. ' if miles else ''


def _p(text, cls=''):
    return f'<p class="{cls}">{esc(text)}</p>' if cls else f'<p>{esc(text)}</p>'


def _health_card(r, i, ctx):
    short = _away(r[9], ctx['county']) + f'Low-cost health care in {r[3]}, {r[10]}, whether or not you have insurance. Fees are based on your income.'
    more = [_p('Part of ' + re.sub(r'^The ', 'the ', r[0]), 'org'), _p(_place(r[2], r[3], r[10], r[4]))]
    if r[7] > 0:
        more.append(_p(f'Open about {_count(r[7], "hour", "hours")} a week.'))
    if r[8]:
        more.append(_p('This site is open only part of the year, so call before you go.'))
    return _ccard(f'hc-{i}', r[1], short, r[5], r[6], more)


def _head_start_card(r, i, ctx):
    kinds = r[6]
    if kinds & 1 and kinds & 2:
        what = (f'Free early learning in {r[3]}, {r[8]}: Head Start for ages 3 to 5, and Early Head Start for babies, toddlers '
                'and pregnant moms. For families who qualify.')
    elif kinds & 2:
        what = f'Free early learning for babies and toddlers, and support for pregnant moms, in {r[3]}, {r[8]}. For families who qualify.'
    else:
        what = f'Free preschool in {r[3]}, {r[8]} for children ages 3 to 5 in families who qualify.'
    notes = []
    if kinds & 4:
        notes.append('This program serves migrant and seasonal farmworker families.')
    if kinds & 8:
        notes.append('This is a tribal program (American Indian and Alaska Native Head Start). Ask who can enroll.')
    notes.append('Free for families who qualify. Families with a low income qualify, and so do children in foster care and '
                 'families who are homeless or who get TANF or SSI.')
    more = [_p(r[1], 'org'), _p(_place(r[2], r[3], r[8], r[4])), _p(' '.join(notes))]
    return _ccard(f'hs-{i}', r[0], _away(r[7], ctx['county']) + what, r[5], '', more)


SERVICE_WORDS = {'R': 'renting', 'H': 'homelessness', 'D': 'mortgage trouble', 'B': 'budgeting', 'P': 'buying a home'}
METHOD_WORDS = {'F': 'in person', 'P': 'by phone', 'V': 'by video', 'I': 'online'}


def _hud_card(ref, a, ctx):
    topics = [SERVICE_WORDS[k] for k in 'RHDBP' if k in a[6]]
    where = f'About {_count(ref[1], "mile", "miles")} away, in {a[2]}, {a[9]}. ' if ref[1] else f'In {ctx["county"]}. '
    short = where + 'Free or low-cost help from a HUD-approved counselor' + (f' with {_words(topics)}' if topics else '') + '.'
    more = [_p('HUD-approved housing counseling agency', 'org'), _p(_place(a[1], a[2], a[9], a[3]))]
    how = [METHOD_WORDS[k] for k in a[7] if k in METHOD_WORDS]
    if how:
        more.append(_p(f'Counseling is offered {_words(how)}.'))
    if a[8]:
        more.append(_p(f'Also helps in {_words(a[8])}.'))
    return _ccard(f'hud-{ref[0]}', a[0], short, a[4], a[5], more)


PROGRAM = {
    'C': 'Public housing and Housing Choice Vouchers (Section 8).',
    'S': 'Housing Choice Vouchers (Section 8), which help pay rent to a private landlord.',
    'P': 'Public housing: apartments with rent based on your income.',
}


def _pha_card(ref, a, ctx):
    how = ref[2]
    if how == 's':
        short = f'Statewide agency, run from {a[2]}, {a[8]}. {PROGRAM[a[5]]} Ask whether it serves {ctx["county"]}.'
    elif how == 'r':
        short = f'About {_count(ref[1], "mile", "miles")} away, in {a[2]}, {a[8]}. {PROGRAM[a[5]]} Ask whether it serves where you live.'
    elif how == 'n':
        short = f'Named for {ctx["county"]}, with its office in {a[2]}, {a[8]}. {PROGRAM[a[5]]}'
    else:
        short = f'Office in {a[2]}, {a[8]}. {PROGRAM[a[5]]}'
    more = [_p('State housing agency, funded by HUD' if how == 's' else 'Public housing agency, funded by HUD', 'org'),
            _p(_place(a[1], a[2], a[8], a[3]))]
    size = []
    if a[6] > 0:
        size.append(f'about {a[6]:,} public housing {"home" if a[6] == 1 else "homes"}')
    if a[7] > 0:
        size.append(f'about {a[7]:,} {"voucher" if a[7] == 1 else "vouchers"}')
    if size:
        more.append(_p("By HUD's count, " + ' and '.join(size) + '.'))
    return _ccard(f'ph-{ref[0]}', a[0], short, a[4], '', more)


def _district_card(did, miles, d, ctx):
    short = (f'About {_count(miles, "mile", "miles")} away, in {d[2]}, {d[6]}. Ask whether it serves where you live.' if miles
             else f'Public school district with its office in {d[2]}, {d[6]}. Ask for the special education office.')
    more = [_p('Public school district', 'org'), _p(_place(d[1], d[2], d[6], d[3]))]
    return _ccard(f'sd-{did}', d[0], short, d[4], d[5], more)


def _legal_card(sa, a, ctx):
    short = 'Free legal help for people with low incomes, with problems such as custody, child support, protection from abuse and eviction.'
    more = [_p('Legal aid program funded by the Legal Services Corporation', 'org'),
            _p(f'It serves {ctx["county"]} and the rest of its area, and can tell you if another program is the one for you.')]
    return _ccard(f'lg-{sa}', a[0], short, a[1], a[2], more)


def _tft_card(i, t, here, ctx):
    web = _safe_url(str(ctx['site'] or '').replace('{}', t[0]))
    short = ((f'Named for {ctx["county"]}, or with its address there. ' if here else f'Toys for Tots campaign in {t[1]}, {t[2]}. ')
             + 'New toys for children whose families cannot afford Christmas gifts.')
    src = _safe_url(ctx['source']) or ctx['root'] + 'christmas.html'
    more = [_p('Marine Toys for Tots', 'org'),
            _p("The campaign's website says which towns it serves, its dates, and whether it takes requests from families or only "
               'through local charities and agencies.'),
            _next('Open the website and its Request a Toy page. If requests have closed, use its Contact page and ask which local '
                  'groups are giving out its toys.'),
            f'<p class="src">From Toys for Tots\' list of local campaigns, checked {esc(_pretty(ctx["xasof"]))}. Sources: '
            f'<a href="{esc(src)}" rel="noopener">1</a></p>']
    acts = f'<a class="btn" href="{esc(web)}" rel="noopener">Campaign website</a>' if web else ''
    name = 'Toys for Tots: ' + t[1]
    return (f'<article class="card" id="tft-{i}"><h3>{esc(name)}</h3><p class="short">{esc(short)}</p><p class="actions">{acts}</p>'
            f'<details class="more"><summary>More about this<span class="sr">: {esc(name)}</span></summary>{"".join(more)}</details></article>')


def _crow(rid, icon, label, summary, n, noun, body):
    count = '' if n is None else _count(n, *noun)
    return (f'<details class="need" id="{rid}"><summary><span class="ico" aria-hidden="true">{icon}</span><h2>{esc(label)}</h2>'
            f'<span class="nsum">{esc(summary)}</span><span class="ncount">{count}</span></summary>'
            f'<div class="rowbody">{body}</div></details>')


# The next step for every card of a row, said once at the top of the row (a state page says it on each card; a county
# row can hold dozens of cards of one kind, so it is said once, and the sources once at the end).
COUNTY_NEXT = {
    'pha': 'Call and ask whether the waiting list is open, how to apply, and whether they serve where you live. You can be on '
           "more than one agency's list. If you are homeless or escaping violence, ask whether that moves you up the list.",
    'hud': 'Call and say what is happening: rent you cannot pay, an eviction notice, a shutoff, or a mortgage you are behind on. '
           'Ask whether there is a fee.',
    'lg': 'Call and say what is happening and any date you have to meet, such as a court date or the deadline on an eviction '
          'notice. If they cannot take your case, ask who can.',
    'hrsa': 'Call, say you want to become a new patient, and ask about the sliding fee discount and what to bring. Ask whether '
            'they offer what you need, such as prenatal care, checkups for children or dental care.',
    'sd': 'Call and ask for the special education office, or preschool special education for a child under 5. Say you would like '
          'your child evaluated, then make the same request in writing, with the date, and keep a copy.',
    'hs': 'Call and ask how to apply and what papers to bring. Programs can have waiting lists, so ask to be added even if there '
          'is no opening now.',
}


def _clist(items, make, key=None, county='', asof=None):
    """Every card of a row, after the row's next step and before its sources. A large county lists hundreds; the
    search box at the top of the page narrows them by town or name."""
    out = (f'<p class="nextstep"><strong>Next step:</strong> {esc(COUNTY_NEXT[key])}</p>' if key in COUNTY_NEXT else '')
    out += '<div class="cards">' + ''.join(make(it, i) for i, it in enumerate(items)) + '</div>'
    if asof and key:
        out += _source_line(key, asof)
    return out


# ---- Help for moms and babies: the mined layer (scripts/local_help.py, data/ymt/local-help/) ----

def local_help():
    """{'rows': {id: row}, 'index': {fips: [[id, miles]]}, 'sources': {id: registry entry}}, or None before the first
    run of scripts/local_help.py has written any listings."""
    if not hasattr(local_help, 'cache'):
        d = ROOT / 'data' / 'ymt' / 'local-help'
        local_help.cache = None
        if (d / 'listings.csv').exists() and (d / 'county-index.json').exists():
            import csv
            with (d / 'listings.csv').open(encoding='utf-8', newline='') as fh:
                rows = {r['id']: r for r in csv.DictReader(fh)}
            if rows:
                reg = json.loads((d / 'registry.json').read_text(encoding='utf-8'))
                links = ROOT / 'data' / 'county-links.json'
                ledger = json.loads(links.read_text(encoding='utf-8')).get('urls', {}) if links.exists() else {}
                local_help.cache = {'rows': rows, 'index': json.loads((d / 'county-index.json').read_text(encoding='utf-8')),
                                    'sources': {s['id']: s for s in reg['sources']}, 'links': ledger}
    return local_help.cache


MH_NEEDS = [  # in the order the row shows them: (need, heading)
    ('wic', 'WIC'),
    ('family-services', 'County Job and Family Services'),
    ('food-bank', 'Food bank'),
    ('health-dept', 'Health department'),
    ('home-visiting', 'Home visits for new parents'),
    ('healthy-start', 'Healthy Start'),
    ('breastfeeding', 'Breastfeeding support'),
    ('diapers', 'Diapers'),
    ('postpartum', 'Support after the baby comes'),
]


def _mh_card(r, m, src, ctx):
    name = r['name']
    town = f"{r['city']}, {r['state']}" if r['city'] else r['state']
    if m:
        where = f'About {_count(m, "mile", "miles")} away, in {town}. Ask whether it serves where you live. '
    elif r['county_fips'] and r['county_fips'] != ctx['fips']:
        where = f'Based in {town}, and lists {ctx["county"]} among the places it serves. '
    else:
        where = f'In {town}. ' if r['city'] else ''
    acts = f'<a class="btn call" href="{_tel1(r["phone"])}">Call {esc(r["phone"])}</a>' if r['phone'] else ''
    if _safe_url(r['website']) and ctx.get('links', {}).get(r['website']) in ('ok', 'refused'):
        # only a website scripts/county_links.py --local-help has seen load, as on the rest of the county page
        acts += f'<a class="btn" href="{esc(r["website"])}" rel="noopener">Website</a>'
    what = src.get('what', '')
    room = 320 - len(name) - len(re.sub(r'<[^>]+>', '', acts))   # the short part of a card stays short
    short = where + what
    if len(short) > room:
        short = where + what.split(': ')[0].split('. ')[0].rstrip('.') + '.'
    if len(short) > room:
        short = where.strip()
    more = [_p(r['org'] or f'Listed by {src["publisher"]}', 'org')]
    place = _place(r['street'], r['city'], r['state'], r['zip']) if r['street'] else ''
    if place:
        more.append(_p(place))
    if r.get('hours'):
        # as the source lists them; offices change hours, so the card says to call first
        more.append(f'<p class="hours"><span class="sr">Opening hours: </span><span aria-hidden="true">🕘 </span>'
                    f'{esc(r["hours"])}. Call to check before you go.</p>')
    url = _safe_url(r['source_url'])
    link = f' Source: <a href="{esc(url)}" rel="noopener">1</a>' if url else ''
    more.append(f'<p class="src">From {esc(src["publisher"])}: {esc(src["name"])}, copied {esc(_pretty(r["checked_on"]))}, '
                f'not confirmed by phone.{link}</p>')
    cid = 'mh-' + r['id'][3:]
    return (f'<article class="card" id="{esc(cid)}"><h3>{esc(name)}</h3><p class="short">{esc(short)}</p>'
            f'<p class="actions">{acts}</p><details class="more"><summary>More about this<span class="sr">: {esc(name)}</span></summary>'
            f'{"".join(more)}</details></article>')


def mh_refs(lh, fips):
    """The county's index entries, less a nearby WIC office across a state line: WIC is run by each state, so a mom
    enrolls in her own state's program, and another state's office is no help to her."""
    from us_geo import STATE_FIPS  # noqa: E402
    home = {v: k for k, v in STATE_FIPS.items()}.get(fips[:2], '')
    return [(i, m) for i, m in lh['index'].get(fips, [])
            if not (m and i in lh['rows'] and lh['rows'][i]['need'] == 'wic' and lh['rows'][i]['state'] != home)]


def mh_row(st, fips, c, sname, code, root):
    """The 'Help for moms and babies' row of a county page: WIC, the health department, home visiting, breastfeeding
    groups and diaper banks, each from its own published list. None before the pipeline has run."""
    lh = local_help()
    if lh is None:
        return None
    ctx = {'county': c['n'], 'fips': fips, 'links': lh.get('links', {})}
    # a listing with no phone and no website that loaded gives a mom nothing to do, so it waits for the next check
    refs = [(lh['rows'][i], m) for i, m in mh_refs(lh, fips)
            if i in lh['rows'] and (lh['rows'][i]['phone'] or ctx['links'].get(lh['rows'][i]['website']) in ('ok', 'refused'))]
    groups, present = [], []
    for need, heading in MH_NEEDS:
        items = sorted((x for x in refs if x[0]['need'] == need), key=lambda x: (x[1], x[0]['name']))
        if items:
            cards = ''.join(_mh_card(r, m, lh['sources'][r['source_id']], ctx) for r, m in items)
            used = []   # the group's sources, most listings first: the next step is the main one's, the source line names all
            for r, _m in items:
                if r['source_id'] not in used:
                    used.append(r['source_id'])
            used.sort(key=lambda sid: -sum(1 for r, _m in items if r['source_id'] == sid))
            srcs = [lh['sources'][sid] for sid in used]
            nxt = next((x['next'] for x in srcs if x.get('next')), '')
            links = ' '.join(f'<a href="{esc(_safe_url(x.get("cite_url") or x["homepage"]))}" rel="noopener">{i}</a>'
                             for i, x in enumerate(srcs, 1) if _safe_url(x.get('cite_url') or x['homepage']))
            copied = max(r['checked_on'] for r, _m in items)
            groups.append(f'<h3 class="subneed">{esc(heading)}</h3>'
                          + (f'<p class="nextstep"><strong>Next step:</strong> {esc(nxt)}</p>' if nxt else '')
                          + f'<div class="cards">{cards}</div>'
                          + f'<p class="src">From {esc("; ".join(x["publisher"] for x in srcs))}, copied {esc(_pretty(copied))}, '
                          f'not confirmed by phone. Sources: {links}</p>')
            present.append(heading if need in ('wic', 'healthy-start') else heading[:1].lower() + heading[1:])
    inside = sum(1 for _r, m in refs if m == 0)
    tail = (f'<p class="quiet">WIC, help paying for child care, health coverage for you and your baby and more are on '
            f'<a href="{root}states/{code}.html#pregnancy-baby">the {esc(sname)} page</a>. '
            'Or dial <a href="tel:211">211</a> and ask what help there is for moms and babies near you.</p>')
    if not groups:
        body = (f'<p class="quiet">We have not found a local listing for moms and babies in or near {esc(c["n"])} yet. '
                'We add more every month.</p>' + tail)
        summary = f'WIC, health department and more for {sname}'
    else:
        body = ''.join(groups) + tail
        named = present[0] if len(present) == 1 else ', '.join(present[:-1]) + ' and ' + present[-1]
        summary = f'{named[0].upper()}{named[1:]} {"in or near" if inside else "near"} {c["n"]}'
    return _crow('county-moms', '🍼', 'Help for moms and babies', summary, len(refs) or None, ('place', 'places'), body)


def county_rows(data, st, fips, shard, x, root):
    """The rows of one county's page, in the order county.html has always shown them."""
    c = shard['c'][fips]
    sname = next(s['name'] for s in data['states'] if s['abbr'] == st)
    code = st.lower()
    ctx = {'county': c['n'], 'asof': shard['asof'], 'root': root}
    rows = []
    if x and x.get('t'):
        xc = dict(ctx, xasof=x['asof'], site=x.get('site'), source=x.get('source'))
        here = [i for i in x['c'].get(fips, []) if i < len(x['t']) and x['t'][i]]
        rest = [i for i in x['st'].get(st, []) if i not in here and i < len(x['t']) and x['t'][i]]
        intro = (f'Toys for Tots campaigns named for {esc(c["n"])}, or with their address there. ' if here else
                 f'No Toys for Tots campaign is named for {esc(c["n"])} or has its address there. Each campaign\'s website says '
                 'which towns it serves, so open the list for your state below. ')
        intro = (f'<p class="quiet">{intro}Sign-ups close early. If one has closed, dial <a href="tel:211">211</a> and ask what '
                 f'Christmas help is still open. <a href="{root}states/{code}.html#christmas">More Christmas help in {esc(sname)}</a> · '
                 f'<a href="{root}christmas.html">Christmas help everywhere</a></p>')
        # Only the county's own campaigns are cards here. The state page lists every other campaign in one card.
        every = (f'<p class="quiet"><a href="{root}states/{code}.html#tft-{code}">Every Toys for Tots campaign in {esc(sname)}</a> '
                 f'({len(here) + len(rest)}), with a link to each one\'s website.</p>') if rest else ''
        body = intro + (_clist(here, lambda i, _n: _tft_card(i, x['t'][i], True, xc)) if here else '') + every
        if not here and not rest:
            body = intro + f'<p class="quiet">No Toys for Tots campaign is listed in {esc(sname)}. Dial 211 and ask what Christmas help is open near you.</p>'
        rows.append(_crow('county-christmas', '🎄', 'Christmas help',
                          f'Toys for Tots for {c["n"]}, and Christmas help across {sname}' if here else
                          f'Toys for Tots campaigns in {sname}, and more Christmas help', len(here) if here else None,
                          ('campaign', 'campaigns'), body))
    pha = [ref for ref in c.get('pha', []) if ref[0] in shard.get('ph', {})]
    here = any(ref[2] in 'cn' for ref in pha)
    near = any(ref[2] == 'r' for ref in pha)
    rows.append(_crow('county-pha', '🔑', 'Public housing and Section 8',
                      f'Where to apply in {c["n"]} for public housing and rent vouchers' if here else
                      (f'Nearest agencies, outside {c["n"]}' if near else "Your state's agency for public housing and rent vouchers"),
                      len(pha), ('agency', 'agencies'),
                      _clist(pha, lambda ref, _i: _pha_card(ref, shard['ph'][ref[0]], ctx), 'pha', c['n'], shard['asof']) if pha else
                      f'<p class="quiet">No public housing agency is listed near {esc(c["n"])}. Call HUD at 800-955-2232 to find the one that serves you.</p>'))
    agencies = [ref for ref in c.get('hud', []) if ref[0] in shard.get('hu', {})]
    rows.append(_crow('county-hud', '🏠', 'Housing counselors', 'Free or low-cost help with rent, eviction and mortgages',
                      len(agencies), ('counselor', 'counselors'),
                      _clist(agencies, lambda ref, _i: _hud_card(ref, shard['hu'][ref[0]], ctx), 'hud', c['n'], shard['asof']) if agencies else
                      f'<p class="quiet">No HUD-approved counselor is listed near {esc(c["n"])}. Call HUD at 800-569-4287 to be matched with one by phone.</p>'))
    moms = mh_row(st, fips, c, sname, code, root)
    if moms:
        rows.append(moms)
    legal = [sa for sa in c.get('lg', []) if sa in shard.get('lg', {})]
    rows.append(_crow('county-legal', '⚖️', 'Free legal help', f'Legal aid that serves {c["n"]}', len(legal), ('program', 'programs'),
                      (_clist(legal, lambda sa, _i: _legal_card(sa, shard['lg'][sa], ctx), 'lg', c['n'], shard['asof']) if legal else
                       f'<p class="quiet">No legal aid program is listed for {esc(c["n"])}. Your state\'s legal help is in the last row.</p>')
                      + (OHIO_COURTS if st == 'OH' else '')))
    health = c.get('health') or c.get('healthNear') or []
    rows.append(_crow('county-health', '🩺', 'Low-cost health care',
                      f'Health centers in {c["n"]}' if c.get('health') else f'Nearest health centers, outside {c["n"]}',
                      len(health), ('place', 'places'),
                      _clist(health, lambda r, i: _health_card(r, i, ctx), 'hrsa', c['n'], shard['asof']) if health else
                      '<p class="quiet">No health center is listed within 60 miles. Dial 211 and ask for a free or low-cost clinic.</p>'))
    sd = [[i, 0] for i in c.get('sd', [])] + list(c.get('sdNear', []))
    sd = [ref for ref in sd if ref[0] in shard.get('sd', {})]
    intro = ('<p class="quiet">From age 3, children can get special education free through the public schools, even before kindergarten. '
             'If you think your child has a delay or disability, call your school district and ask for an evaluation. If the district '
             'decides not to evaluate, it has to tell you why in writing. For a child under 3, ask '
             f'<a href="{root}states/{code}.html#{code}-ei">early intervention in {esc(sname)}</a> instead.</p>'
             f'<p class="quiet">For disability help for your child or for you, <a href="https://mobilitytalk.org/states/{state_slug(sname)}.html">'
             f'Mobility Talk: {esc(sname)}</a> lists disability programs, equipment and rights help across the state.</p>')
    rows.append(_crow('county-schools', '🧩', 'Free evaluation for your child',
                      f'School districts in {c["n"]}, for children 3 and up' if c.get('sd') else f'Nearest school districts, outside {c["n"]}',
                      len(sd), ('district', 'districts'),
                      intro + (_clist(sd, lambda ref, _i: _district_card(ref[0], ref[1], shard['sd'][ref[0]], ctx), 'sd', c['n'], shard['asof']) if sd else
                               f'<p class="quiet">No school district is listed for {esc(c["n"])}. Call your state\'s department of education and ask which district serves you.</p>')))
    start = c.get('headStart') or c.get('headStartNear') or []
    rows.append(_crow('county-start', '🧸', 'Head Start and Early Head Start',
                      f'Free early learning in {c["n"]}' if c.get('headStart') else f'Nearest programs, outside {c["n"]}',
                      len(start), ('place', 'places'),
                      _clist(start, lambda r, i: _head_start_card(r, i, ctx), 'hs', c['n'], shard['asof']) if start else
                      '<p class="quiet">No open Head Start location is listed within 60 miles. Dial 211 and ask about free child care and preschool.</p>'))
    secs = sec_map(data)
    links = ''.join(f'<li><a href="{root}states/{code}.html#{sid}">{esc(secs[sid]["label"])}</a></li>' for sid in STATE_SECTIONS)
    guides = ''.join(f'<li><a href="{root}{topic_path(t["slug"])}">{esc(t["nav"])}</a></li>' for t in topics(data))
    rows.append(_crow('county-state', '📍', f'Help across {sname}', 'SNAP, WIC, child care, health coverage and more', None, None,
                      '<p class="quiet">Your state has its own offices for SNAP, WIC, child care, health coverage and more.</p>'
                      f'<ul class="statelinks">{links}</ul>'
                      + (f'<p class="quiet">How these programs work, step by step, in every state:</p><ul class="statelinks">{guides}</ul>'
                         if guides else '')))
    return ''.join(rows)


# Under free legal help on an Ohio county page: the Ohio guide to rights and to the family courts (GUIDES).
OHIO_COURTS = (f'<p class="quiet">Going through family court in Ohio? <a href="{AOO_GUIDE}ohio.html">The family court guide: Ohio</a> '
               '(Abuse of Office) walks through every step, with Ohio\'s official forms and free legal aid. '
               f'In a family court or children services case in Ohio, <a href="{AOO_FAMILY}">Ohio Family Court Watch '
               '(Abuse of Office)</a> keeps a record of how the state\'s family courts and children services use their power. '
               f'If you or someone you love has been arrested or jailed, read <a href="{AOO_RIGHTS}">your rights in Ohio (Abuse of Office)</a>.</p>')


# The at-a-glance row of a county page: (row, icon, what one is called, what several are called). Christmas help is
# seasonal and the last row is links, so neither is here.
GLANCE = [
    ('county-pha', 'key', 'housing agency', 'housing agencies'),
    ('county-hud', 'house', 'housing counselor', 'housing counselors'),
    ('county-moms', 'bottle', 'place for moms and babies', 'places for moms and babies'),
    ('county-legal', 'scales', 'legal aid program', 'legal aid programs'),
    ('county-health', 'clinic', 'health center', 'health centers'),
    ('county-schools', 'book', 'school district', 'school districts'),
    ('county-start', 'blocks', 'Head Start site', 'Head Start sites'),
]


def county_glance(rows, place, root):
    """What a county page holds, one tile per row: the count its row shows, and a link that opens that row. Read from
    the rows themselves, so the two can never disagree. A row that lists places outside the county says "nearby"."""
    found = {}
    for rid, summary in re.findall(r'<details class="need" id="(county-[a-z]+)"><summary>(.*?)</summary>', rows):
        n = re.search(r'<span class="ncount">(\d+) ', summary)
        nsum = re.search(r'<span class="nsum">([^<]*)</span>', summary).group(1)
        if n and int(n.group(1)):
            found[rid] = (int(n.group(1)), nsum.startswith(('Nearest', 'Your state')))
    items = ''.join(glance_item(ico, found[rid][0], (one if found[rid][0] == 1 else many) + (' nearby' if found[rid][1] else ''),
                                f'#{rid}', root)
                    for rid, ico, one, many in GLANCE if rid in found)
    return f'<nav class="glance" aria-label="At a glance: help in {esc(place)}"><ul>{items}</ul></nav>' if items else ''


def county_towns(c, n=2):
    """The towns a county's own listings are in (health center sites, Head Start locations and the housing agencies with
    their office there), the most listed first: the places a mom from this county is likely to know it by. A county
    named for its town (Carson City) or a city that is its own county (Baltimore city) gives none."""
    from collections import Counter
    seen = Counter()
    for r in c.get('health') or []:
        seen[r[3]] += 1
    for r in c.get('headStart') or []:
        seen[r[3]] += 1
    towns = [t for t, k in sorted(seen.items(), key=lambda kv: -kv[1]) if t and t.lower() != c['n'].lower()
             and t.upper() != t]
    if re.search(r'\bcity$', c['n'], re.I):
        return []
    return towns[:n]


def county_pha(c, shard):
    """(name, how) of the first housing agency a county page lists, or None. how is the agency's tie to the county:
    'c' office there, 'n' named for it, 'r' nearby, 's' the state's own voucher program."""
    for ref in c.get('pha', []):
        if ref[0] in shard.get('ph', {}):
            return shard['ph'][ref[0]][0], ref[2]
    return None


def county_legal(c, shard):
    return next((shard['lg'][sa][0] for sa in c.get('lg', []) if sa in shard.get('lg', {})), None)


def the_place(name):
    """'Capitol Planning Region' -> 'the Capitol Planning Region', as it reads in a sentence; counties keep their name."""
    return ('the ' + name) if re.search(r'(Planning Region|Census Area|Borough|Municipality)$', name) else name


def mh_needs(fips):
    """The kinds of help for moms and babies a county page lists (as its row names them), in the row's order."""
    lh = local_help()
    if lh is None:
        return []
    links = lh.get('links', {})
    have = {lh['rows'][i]['need'] for i, _m in mh_refs(lh, fips)
            if i in lh['rows'] and (lh['rows'][i]['phone'] or links.get(lh['rows'][i]['website']) in ('ok', 'refused'))}
    say = {'wic': 'WIC', 'family-services': 'the county Job and Family Services office', 'food-bank': 'the regional food bank', 'health-dept': 'the health department', 'home-visiting': 'home visits for new parents',
           'healthy-start': 'Healthy Start', 'breastfeeding': 'breastfeeding support', 'diapers': 'free diapers',
           'postpartum': 'support after the baby comes'}
    return [say.get(need, h.lower()) for need, h in MH_NEEDS if need in have]


def county_intro(c, shard, fips=None):
    """The opening lines of a county page, written to a mom who lives there: the towns she knows it by, and by name the
    housing agency to apply to and the legal aid program that serves her, each a link that opens its row."""
    n = esc(the_place(c['n']))
    towns = county_towns(c)
    if len(towns) == 2:
        out = f'Raising kids in {esc(towns[0])}, {esc(towns[1])} or anywhere else in {n}? Here is who to call close to home.'
    elif towns:
        out = f'Raising kids in {esc(towns[0])} or anywhere else in {n}? Here is who to call close to home.'
    else:
        out = f'Raising kids in {n}? Here is who to call close to home.'
    pha = county_pha(c, shard)
    if pha:
        name, how = pha
        if how in 'cn':
            out += f' To apply for public housing or a Section 8 voucher, start with <a href="#county-pha">{esc(name)}</a>.'
        elif how == 'r':
            out += f' For public housing or a Section 8 voucher, the nearest agency we list is <a href="#county-pha">{esc(name)}</a>.'
        else:
            out += f' For a Section 8 voucher, start with <a href="#county-pha">{esc(name)}</a>.'
    legal = county_legal(c, shard)
    if legal:
        out += (f' Free legal help with custody, child support, protection from abuse or an eviction comes from '
                f'<a href="#county-legal">{esc(legal)}</a>.')
    moms = mh_needs(fips) if fips else []
    if moms:
        named = moms[0] if len(moms) == 1 else ', '.join(moms[:-1]) + ' and ' + moms[-1]
        out += f' Expecting, or have a little one? You will find {esc(named)} <a href="#county-moms">near you</a>.'
    near = ' nearby' if not c.get('health') or not c.get('headStart') else ''
    out += (f' Low-cost clinics, free evaluations for your child and Head Start{near} are below too. Pick what you need. '
            'Free, private, no sign-up.')
    return re.sub(r'\.(</a>)\.', r'.\1', out)  # a name that ends in "Inc." ends its sentence too


def county_desc(nice, c=None, shard=None):
    """Search-result line for a county page: the place (with its main towns), then by name the housing agency and the
    legal aid program, shortened until it fits."""
    tries = []
    if c is not None:
        towns = county_towns(c)
        pha = county_pha(c, shard)
        pha = pha if pha and pha[1] in 'cn' else None  # an agency only nearby may not serve the county
        legal = county_legal(c, shard)
        where = f'{nice} ({", ".join(towns)})' if towns else nice
        if pha and legal:
            tries.append(f'Help for moms in {where}: Section 8 with {pha[0]}, free legal aid from {legal}, clinics and Head Start.')
            tries.append(f'Help for moms in {nice}: Section 8 with {pha[0]}, free legal aid from {legal}, clinics and Head Start.')
        if pha:
            tries.append(f'Help for moms in {where}: Section 8 with {pha[0]}, legal aid, clinics and Head Start.')
            tries.append(f'Help for moms in {nice}: Section 8 with {pha[0]}, legal aid, clinics and Head Start.')
        if legal:
            tries.append(f'Help for moms in {where}: housing, free legal aid from {legal}, clinics and Head Start.')
    for d in tries:
        if fits(d):
            return d
    for d in (f'Help for moms in {nice}: public housing and Section 8, housing counselors, free legal aid, low-cost health care, '
              'school evaluations and Head Start, with phone numbers.',
              f'Help for moms in {nice}: public housing, legal aid, low-cost health care, school evaluations and Head Start.',
              f'Help for moms in {nice}: housing, legal aid, health care and Head Start.'):
        if len(d) <= 158:
            return d
    return d


def the_district(html_text):
    """The District of Columbia takes "the" inside a sentence: "help in the District of Columbia".
    Titles, headings that name the place alone and the breadcrumb keep the bare name."""
    return re.sub(r'\b(in|In|for|to|serves|opens|across|and|Find) District of Columbia',
                  lambda m: f'{m.group(1)} the District of Columbia', html_text)


def county_title(c, s):
    """A search title that fits: Google cuts titles near 60 characters, so a long county name
    takes the state's two letters, and a Connecticut planning region or Alaska census area
    drops that word last of all. The county page for D.C. gets its own title, apart from the state page's."""
    if c['n'] == s['name']:
        return 'Washington, DC: local help for moms'
    for t in (f'{c["n"]}, {s["name"]}: help for moms', f'{c["n"]}, {s["abbr"]}: help for moms',
              f'{re.sub(r" (Planning Region|Census Area)$", "", c["n"])}, {s["abbr"]}: help for moms'):
        if len(t) <= 54:
            return t
    return t


def county_noun(st, plural=False):
    one, many = {'LA': ('parish', 'parishes'), 'AK': ('borough or area', 'boroughs and areas'),
                 'CT': ('planning region', 'planning regions')}.get(st, ('county', 'counties'))
    return many if plural else one


def build_county_page(data, st, fips, shard, x):
    c = shard['c'][fips]
    s = next(s for s in data['states'] if s['abbr'] == st)
    nice = c['n'] if c['n'] == s['name'] else f'{c["n"]}, {s["name"]}'
    path = county_path(st, c['n'])
    root = '../../'
    code = st.lower()
    crumbs = (f'<nav class="crumbs" aria-label="You are here"><a href="{root}index.html">Home</a> › '
              f'<a href="{root}states.html">States</a> › <a href="../{code}.html">{esc(s["name"])}</a> › '
              f'<span aria-current="page">{esc(c["n"])}</span></nav>')
    lede = county_intro(c, shard, fips)
    first = (f'<a href="../{code}.html">All help in {esc(s["name"])}</a>' if c['n'] == s['name']  # D.C. is one county
             else f'<a href="../{code}.html#counties">Another {esc(county_noun(st))} in {esc(s["name"])}</a>')
    vets = ('Veterans service offices in Connecticut' if st == 'CT' else f'{c["n"]} veterans service office')
    other = (f'<p class="countylink">{first} · '
             f'<a href="{root}county.html">Find yours by ZIP code</a> · '
             f'<a href="{esc(guide_county_url(st, c["n"]))}">{esc(vets)}</a></p>')
    top = hero(esc(nice), lede, other).replace('<div class="wrap">', '<div class="wrap">' + crumbs, 1)
    local = ''
    if c.get('pg'):
        local = (f'<div class="localbox"><strong>We have a local guide for {esc(c["n"])}.</strong> <a href="{root}{esc(c["pg"])}">'
                 f'Open the {esc(c["n"])} guide</a> for hand-checked listings, then come back here for the rest.</div>')
    rows = county_rows(data, st, fips, shard, x, root)
    native = native_line(s, 'wrap slim native') if NATIVE_WORDS.search(re.sub(r'<[^>]+>', ' ', rows)) else ''
    body = (top
            + finder(f'Search every listing for {c["n"]}', 'town, name, Section 8, dental…')
            + f'<section class="wrap needs" aria-label="Help in {esc(nice)}">{county_glance(rows, c["n"], root)}{local}{rows}</section>'
            + native + featured_slot(data, st, c['n'], c['n']) + kind_word(f'{root}help.html#take-care', root)
            + f'<section class="wrap slim closing"><p>Listings come from federal directories and are not confirmed by phone. '
              f'A phone number or address may be out of date. <a href="{root}county.html#sources">Where these listings come from</a> · '
              f'<a href="{root}report.html">Report a problem</a>.</p></section>')
    desc = county_desc(nice, c, shard)
    base = f"https://{data['site']['domain']}/"
    title = county_title(c, s)
    about = {'@type': 'CollectionPage', '@id': base + path, 'url': base + path, 'name': title,
             'description': desc, 'inLanguage': 'en', 'isPartOf': {'@id': base + '#website'},
             'about': {'@type': 'AdministrativeArea', 'name': nice}}
    trail = breadcrumbs(data, [('Help by state', 'states.html'), (s['name'], f'states/{code}.html'), (c['n'], path)])
    return path, page(data, path, title, desc, body, head_extra=structured_data(about, trail),
                      slots=('county',), scripts=kind_word_scripts(root))


def build_county_pages(data):
    x = christmas_shard()
    out = {}
    for st, shard in county_shards().items():
        for fips in sorted(shard['c']):
            path, html_ = build_county_page(data, st, fips, shard, x)
            out[path] = html_
    return out


def build_yoga(data):
    """Deborah's sessions are in person in Ohio, so they are offered on the OhioMom pages only.
    This address stays so old links still work, and passes visitors straight on."""
    site = data['site']
    dest = site['ohio_yoga_path']
    head = (f'\n<meta name="robots" content="noindex">\n<meta http-equiv="refresh" content="0; url={esc(dest)}">'
            f'\n<script>location.replace({json.dumps(dest)}+location.search+location.hash)</script>')
    body = hero('Yoga with Deborah', 'Deborah\'s yoga and training sessions are in Ohio, so they are on the OhioMom pages.',
                f'<p class="actions"><a class="btn big" href="{esc(dest)}">Go to yoga with Deborah</a></p>')
    return page(data, 'yoga.html', 'Yoga with Deborah', f"{site['founder']}'s yoga and training sessions are in Ohio, on the OhioMom pages.",
                body, head_extra=head, canonical=dest)


def build_about(data):
    site = data['site']
    body = hero(f'About {esc(site["name"])}', f'A place where moms can connect, with real help for the moms who need it.') + f'''
<section class="wrap"><div class="steps"><div class="aboutwho"><figure class="aboutphoto"><img src="assets/about-us.jpg" width="380" height="379" alt="Travis and Deborah smiling together outdoors on a sunny day"><figcaption>Travis and Deborah</figcaption></figure><div><h2>Who runs it</h2><p>We are Travis and Deborah Vought, and it is just the two of us. Deborah founded {esc(site["name"])}. It grows out of <a href="{esc(site["ohio_path"])}">OhioMom</a>, her Ohio hub for mothers, which is now the Ohio part of this site. The same approach now reaches every state. Travis looks after the website.</p>
<p>We have four kids. One has type 1 diabetes and two have autism, so ours is a neurodivergent family. We live in rural Ohio, and we are involved in community building.</p>
<p>Our kids&rsquo; grandparents, Edward and Eunice Vought, write novels for their grandchildren about friendship, hard work and honest character. Their <a href="https://voughtbooks.com/bestfriends.html">Best Friends series</a> follows a group of friends from their early teens through high school, college and raising families of their own. All their books, Westerns included, are at <a href="https://voughtbooks.com/">voughtbooks.com</a>.</p>
<p>It is an independent project. It is not affiliated with any podcast, show or organization named "Mom Talk".</p></div></div>
<h2>How we choose listings</h2><ul class="iconlist" role="list"><li>{icon('heart')}We list free or low-cost public programs, nonprofits and official locators. We do not list private businesses, and nobody pays to be listed.</li><li>{icon('doc')}Each listing links to the published sources it came from and shows the date it was checked.</li><li>{icon('phone')}Contacts come from official sources and are not confirmed by telephone. Phone numbers and websites change. If one is wrong, <a href="report.html">tell us</a>.</li><li>{icon('refresh')}Every link is checked automatically each month, and a person reviews any that fail.</li><li>{icon('lock')}Domestic violence shelter addresses are never listed. We point to the hotline or state coalition that places people safely.</li></ul>
<h2>What this site is not</h2><p>It is not an emergency service. If you or someone else is in danger, call 911. It does not give legal, medical or financial advice, and it cannot sign you up for anything.</p>
{advertise(site)}
<h2 id="contact">Contact us</h2><p>Email <a href="{esc(mail_href(site, f'{site["name"]}: a question'))}">{esc(site["corrections_email"])}</a> with a question, a correction, an idea for a listing or an advertising request. To fix one listing, <a href="report.html">Report a problem</a> is quickest. We read every message, but this is not an emergency line.</p>
<h2>Your privacy and safety</h2><ul><li>There is no sign-up, and the Yoga Mom Talk pages have no forms. The OhioMom pages have a few short forms for reports and questions; our <a href="privacy.html">Privacy page</a> says what they send.</li><li>We count visits with GoatCounter, which does not use cookies and does not record who you are. Nothing you type in a search or ZIP code box is sent.</li><li>The site may show ads. Each one is labeled Advertisement and kept apart from the listings. If we use Google AdSense, we ask it for non-personalized ads only, and its code stays off our help pages. Google may still set its own cookies; the <a href="privacy.html#ads">Privacy page</a> says more.</li><li>This site is hosted on GitHub Pages, which logs visitors' internet addresses for security. The OhioMom pages also load a script from Wix, which runs their forms and may set a few cookies. We do not control those.</li><li>While you have the <strong>Get help now</strong> listings open, a <strong>Leave this site</strong> button shows. It takes you to a weather search and removes this page from your back button.</li><li>It cannot erase your browser history. If someone else may check your device, use a private or incognito window, or a device they cannot reach.</li><li>Sites we link to have their own privacy practices.</li></ul>
<p>The <a href="terms.html">Terms of use</a> cover using this site.</p>
<h2>Credit and license</h2><p>{esc(data["attribution"])} The data on this site is licensed CC BY 4.0 and the code is MIT. Listings describe third-party organizations from their published sources. The license covers the compilation and gives no rights in those organizations' names or marks.</p></div></section>'''
    return page(data, 'about.html', 'About', f'Who runs {site["name"]}, how listings are chosen and checked, and how your privacy and safety are protected.', body)


def mail_href(site, subject, body=''):
    href = f'mailto:{site["corrections_email"]}?subject={urllib.parse.quote(subject)}'
    return href + (f'&body={urllib.parse.quote(body)}' if body else '')


def advertise(site):
    """Who may advertise and on what terms. Ads pay for the site; they never touch the listings."""
    href = mail_href(site, f'Advertising on {site["name"]}', 'Who we are:\nWhat we would like to show:\nOur website:\n')
    return (f'<h2 id="advertise">Advertise with us</h2><p>{esc(site["name"])} and OhioMom may carry a few ads to help keep the site free. '
            'We welcome businesses and groups that serve families: family and parenting services, maternal and baby health, '
            'yoga and wellness, child care, and the like.</p><ul>'
            '<li>Every ad is labeled Advertisement and kept apart from the resource listings and the help lines.</li>'
            '<li>An ad never changes what is listed, what a listing says or the order listings are in. Nobody can pay to be listed.</li>'
            '<li>Ads are never placed inside a crisis or help-now section, and never on our pages for a place to stay tonight or for taking care of yourself.</li>'
            '<li>We review every ad before it runs. We turn down ads that are misleading, and anything aimed at people in crisis.</li></ul>'
            f'<p>To ask about advertising, <a href="{esc(href)}">email us</a> '
            f'at <strong>{esc(site["corrections_email"])}</strong>. Tell us who you are and what you would like to show.</p>')


PRIVACY_UPDATED = '2026-12-19'


def build_privacy(data):
    """What the site collects, plainly. Keep it true: change it in the same commit as anything it describes."""
    site = data['site']
    name = esc(site['name'])
    email = esc(site['corrections_email'])
    # While Reality Check is up, this page says what it keeps, and is dated no earlier than its day 1.
    rc = trivia.live() and trivia.load()['start']
    when = max(PRIVACY_UPDATED, rc) if rc else PRIVACY_UPDATED
    updated = lib.pretty_date(when)
    lede = (f'What this site collects, what it does not, and the choices you have. '
            f'Last updated <time datetime="{when}">{updated}</time>.')
    stored = (f'Apart from the {trivia.NAME} scores below and your saved list, the {name} pages store nothing of their own on your device.' if rc else
              f'Apart from your saved list (below), the {name} pages store nothing of their own on your device.')
    mylist_line = ('<li>If you tap <strong>Save</strong> on a listing, it goes in <strong>My list</strong>, kept in this browser '
                   'only so you can come back to it. It is never sent. <strong>Text it to me</strong> and <strong>Email it to me</strong> '
                   'open your own phone or email app with the list filled in, and nothing goes out unless you send it there. '
                   '<strong>Clear the list</strong>, or clearing this site\'s data in your browser, erases it.</li>')
    trivia_line = (f'<li>The <a href="{trivia.PATH}">{trivia.NAME}</a> trivia page keeps your scores, day by day, in this browser only, '
                   'so it can show your streak and pick up where you left off. They are never sent. Clearing this site\'s data in your '
                   'browser erases them.</li>' if rc else '')
    body = hero('Privacy', lede) + f'''
<section class="wrap"><div class="steps">
{icon_summary('At a glance', [('lock', 'There is no sign-up and no account.'),
                              ('doc', 'Nothing you type in a search box or ZIP code box is sent or saved.'),
                              ('people', 'We count visits with GoatCounter, which does not use cookies and does not record who you are.'),
                              ('heart', 'We do not sell personal information.')])}
<p>This page covers {name} at {esc(site["domain"])}, including the OhioMom pages and the Ohio family guide. It is run by Travis and Deborah Vought.</p>
<h2 id="hosting">Who hosts the site</h2><p>The site is hosted on GitHub Pages. GitHub logs the internet address of each visitor for security purposes. The OhioMom pages also load a script from Wix, which runs their forms and may set a few cookies of its own. We do not control those. GitHub's and Wix's own privacy policies say what they collect.</p>
<h2 id="counting">Visit counting</h2><p>We count visits with GoatCounter, a visit counter that does not use cookies and does not record who you are. For each page view it receives the address of the page (never a search or ZIP code you typed), the site that linked you here, your browser type and screen size, and a rough location (the country) worked out from your internet address. Your internet address itself is not stored. We use the totals to see which pages help people.</p>
<h2 id="device">What stays on your device</h2><ul><li>{stored} Pages that show Google ads load Google's ad code, which can set its own cookies (see Advertising below). Nothing you type in a search box or ZIP code box is sent or saved.</li><li>The OhioMom pages remember the area you pick, and which quick polls you have answered, in this browser only. Wix may set a few cookies of its own on the OhioMom pages.</li>{mylist_line}{trivia_line}<li>The <strong>Leave this site</strong> button, shown while the Get help now listings are open, takes you to a weather search. It cannot erase your browser history.</li></ul>
<h2 id="forms">Sign-up and forms</h2><ul><li>There is no sign-up and no account.</li><li>The {name} pages have no forms. The Report a problem page opens your own email app, and nothing is sent until you send it from there.</li><li>The OhioMom pages have a few short forms: Report a problem, the message box and quick polls on Talk to us, and a question at the bottom of some pages, "Did you find what you came for?" What you send goes to our account on Wix, and we read it there. With a poll answer, a message or that question we also receive the page you were on and, if you picked one, your Ohio area. We ask for an email address only if you want a reply. Sending one saves an anonymous visitor ID in your browser so Wix can deliver it.</li><li>Please leave out private details about your situation. These forms are not watched for emergencies.</li></ul>
<h2 id="ads">Advertising</h2><p>This site shows ads. Every ad is labeled "Advertisement" and kept apart from the resource listings. We use Google AdSense and ask Google to show only non-personalized ads, which are not chosen from your browsing on this or other sites. Google and its partners may still use cookies or similar technology to limit how often an ad is shown, to count ads and to stop fraud. Google's ad code never loads on the Find help, Christmas help or Worldwide pages, the OhioMom help pages, the family guide, or the About, Privacy, Terms and Report pages. You can turn off personalized ads at <a href="https://adssettings.google.com" rel="noopener">https://adssettings.google.com</a> and learn more at <a href="https://policies.google.com/technologies/ads" rel="noopener">https://policies.google.com/technologies/ads</a>, or opt out of many networks at <a href="https://optout.aboutads.info" rel="noopener">https://optout.aboutads.info</a>.</p><p>An ad never changes what is listed or the order of the listings. How we take ads is on the <a href="about.html#advertise">About page</a>.</p>
<h2 id="selling">We do not sell your information</h2><p>We do not sell personal information.</p>
<h2 id="children">Children</h2><p>This site is for parents and caregivers. It is not directed to children under 13, and we do not knowingly collect information from them.</p>
<h2 id="links">Other sites</h2><p>Listings and ads link to other websites. Those sites have their own privacy practices.</p>
<h2 id="contact">Questions</h2><p>Write to <a href="{esc(mail_href(site, f"{site['name']}: privacy question"))}">{email}</a>, or use <a href="report.html">Report a problem</a>. If this page changes, the date at the top changes with it. The <a href="terms.html">Terms of use</a> cover using the site.</p>
</div></section>'''
    return page(data, 'privacy.html', 'Privacy',
                f'What {site["name"]} collects and what it does not: hosting on GitHub Pages, no sign-up, the OhioMom forms, and how ads and ad cookies work.', body,
                head_extra=structured_data(breadcrumbs(data, [('Privacy', 'privacy.html')])))


TERMS_UPDATED = '2026-11-22'


def build_terms(data):
    """The plain terms for using the site (November 22, 2026), the page ad networks' reviewers look for."""
    site = data['site']
    name = esc(site['name'])
    email = esc(site['corrections_email'])
    updated = lib.pretty_date(TERMS_UPDATED)
    lede = f'The plain terms for using {name}. Last updated <time datetime="{TERMS_UPDATED}">{updated}</time>.'
    body = hero('Terms of use', lede) + f'''
<section class="wrap"><div class="steps">
{icon_summary('At a glance', [('heart', f'{name} is a free directory of public programs, nonprofits and official locators for mothers and caregivers.'),
                              ('phone', 'It is information, not an emergency service. If you or someone else is in danger, call 911.'),
                              ('doc', 'Confirm with the program before you rely on a listing.'),
                              ('coins', 'Ads are labeled Advertisement and kept apart from the listings.')])}
<p>These terms cover {name} at {esc(site["domain"])}, including the OhioMom pages and the Ohio family guide. It is run by Travis and Deborah Vought. Using the site means you accept these terms.</p>
<h2 id="what">What this site is</h2><p>{name} is a free directory of public programs, nonprofits and official locators for mothers and caregivers. It is information, not an emergency service, and it does not give legal, medical or financial advice. If you or someone else is in danger, call 911 or your local emergency number.</p>
<h2 id="check">Check before you rely on a listing</h2><p>Listings come from published official and organization sources and show the date they were checked. They are not confirmed by telephone, and programs change. Confirm with the program before you rely on it. If a listing is wrong, <a href="report.html">tell us</a> and we fix it.</p>
<h2 id="ads">Ads</h2><p>Ads are labeled Advertisement and kept apart from the listings. They are paid for by the advertiser, and we do not vouch for what an advertiser offers. An ad never changes what is listed or the order of the listings. <a href="about.html#advertise">How we take ads</a></p>
<h2 id="links">Other sites</h2><p>Listings and ads link to sites we do not run. They have their own terms and privacy rules.</p>
<h2 id="warranty">No warranty</h2><p>The site is provided as it is, without any warranty. We are not responsible for decisions made on the strength of a listing, or for what another organization does or does not provide.</p>
<h2 id="use">Using what is here</h2><p>{esc(data["attribution"])} The data on this site is licensed CC BY 4.0 and the code is MIT. Those licenses give no rights in the names or marks of the organizations listed.</p>
<h2 id="privacy">Your information</h2><p>The <a href="privacy.html">Privacy page</a> says what this site collects and what it does not.</p>
<h2 id="contact">Changes and questions</h2><p>We may update these terms and will change the date at the top when we do. Questions: <a href="{esc(mail_href(site, f"{site['name']}: terms question"))}">{email}</a>.</p>
</div></section>'''
    return page(data, 'terms.html', 'Terms of use',
                f'The terms for using {site["name"]}: a free information directory, listings to confirm with the program, labeled ads and no warranty.', body,
                head_extra=structured_data(breadcrumbs(data, [('Terms of use', 'terms.html')])))


REPORT_STEPS = ('<figure class="steps-fig"><figcaption class="sr">How to report a problem, step by step</figcaption>'
                + flow([('letter', 'Email us. That opens your email app with a short note to start from.'),
                        ('doc', 'Tell us which page or listing, and what is wrong.'),
                        ('people', 'A person will review it.')], 'flow across') + '</figure>')


def build_report(data):
    site = data['site']
    subject = urllib.parse.quote(f'{site["name"]}: report a problem')
    mbody = urllib.parse.quote('Page or listing:\nWhat is wrong, or what should we add:\nA link or phone number for the right information:\n')
    href = f'mailto:{site["corrections_email"]}?subject={subject}&body={mbody}'
    body = hero('Report a problem', 'Found a phone number or link that is wrong? Know a group we should list? A person will review it.') + f'''
<section class="wrap"><div class="steps">{REPORT_STEPS}<p><a class="btn big" href="{esc(href)}">Email us</a></p><p>That opens your email app with a short note to start from. Or write to <strong>{esc(site["corrections_email"])}</strong>.</p><ul><li>Tell us which page or listing, and what is wrong.</li><li>Send a link to the right information if you have one.</li><li>Please leave out private details about your own situation.</li></ul><p class="note">This is not monitored for emergencies. If you need help now, call 911, or see <a href="help.html#help-now">Get help now</a>. We do not store anything on this site; your email goes only to the address above.</p></div></section>'''
    return page(data, 'report.html', 'Report a problem', 'Tell us about a wrong phone number or link, or suggest a moms group to list.', body)


# A small signpost beside the heading of the page-not-found page: decoration only, drawn for this site.
SIGNPOST = ('<svg class="art" viewBox="0 0 160 112" width="160" height="112" aria-hidden="true" focusable="false">'
            '<circle cx="122" cy="30" r="14" fill="#ffe3a3"/><circle cx="122" cy="30" r="9" fill="#ffcb52"/>'
            '<path d="M0 94c26-12 52-14 80-5s54 7 80-5v28H0z" fill="#a8ddd3"/><path d="M0 102c34-9 62-7 92 0s46 5 68-2v14H0z" fill="#12766f" opacity=".85"/>'
            '<rect x="66" y="22" width="6" height="74" rx="2" fill="#8a5a3c"/>'
            '<path d="M40 30h48l9 8-9 8H40z" fill="#fff" stroke="#cf2f5b" stroke-width="2.4" stroke-linejoin="round"/>'
            '<path d="M98 52H50l-9 8 9 8h48z" fill="#fff" stroke="#12766f" stroke-width="2.4" stroke-linejoin="round"/>'
            '<path d="M51 38h28M60 60h28" stroke="#655c78" stroke-width="2.4" stroke-linecap="round"/>'
            '<path d="M69 17s-5-3-5-6.4a2.8 2.8 0 0 1 5-1.7 2.8 2.8 0 0 1 5 1.7C74 14 69 17 69 17z" fill="#cf2f5b"/></svg>')


def build_404(data):
    body = hero('We could not find that page', 'It may have moved. Try one of these.').replace('<div class="wrap">', '<div class="wrap withart">' + SIGNPOST, 1) + '''
<section class="wrap"><p class="actions"><a class="btn big" href="/index.html">Go to the home page</a> <a class="btn" href="/help.html">Find help</a> <a class="btn" href="/states.html">Help by state</a></p></section>'''
    # 404 is served from any path, so it uses root-absolute links and assets.
    html = page(data, '404.html', 'Page not found', 'This page could not be found.', body)
    return (html.replace('href="assets/', 'href="/assets/').replace('src="assets/', 'src="/assets/')
                .replace('href="index.html"', 'href="/index.html"').replace('href="help.html', 'href="/help.html')
                .replace('href="connect.html', 'href="/connect.html').replace('href="states.html', 'href="/states.html')
                .replace('href="yoga.html', 'href="/yoga.html').replace('href="about.html', 'href="/about.html')
                .replace('href="report.html', 'href="/report.html').replace('href="privacy.html', 'href="/privacy.html'))


# IndexNow key. The build publishes it as <key>.txt at the site root; .github/workflows/indexnow.yml sends Bing and the
# other IndexNow search engines the address of each sitemap page a push to main changed.
INDEXNOW_KEY = '57462c1d53e6fe1c59e6e08cfbb0cd69'
MONTHS = ('January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December')
# A date the page itself prints as when its listings were checked, copied or updated: "checked November 15, 2026",
# "copied November 16, 2026", "as of November 16, 2026", "Checked against published sources November 23, 2026",
# "Updated November 23, 2026" and the family guide's "checked 2026-11-08". Deadlines ("postmarked by December 5") don't count.
DATED = re.compile(r'\b(?:checked|copied|as of|updated|published sources)\W{0,3}(?:(' + '|'.join(MONTHS)
                   + r') (\d{1,2}), (\d{4})|(\d{4})-(\d\d)-(\d\d))\b', re.I)
# The same on a Spanish page: "revisado el 30 de noviembre de 2026".
FECHADO = re.compile(r'\brevisad[oa] el (\d{1,2}) de (' + '|'.join(lib.MESES) + r') de (\d{4})\b', re.I)
TRANSLATED = re.compile(r'^ohio/(?:es|so|ht|ne)/')


def lastmod(html):
    """The sitemap date for a page: the newest date its own main content says a listing was checked, copied or updated,
    as YYYY-MM-DD, or None when it names none (the sitemap then gives no date rather than a made-up one). It comes from
    the data's checked dates printed on the page, never from when the build ran, so rebuilding changes nothing."""
    m = re.search(r'<main\b.*?</main>', html, re.S)
    text = re.sub(r'<script\b.*?</script>', ' ', m.group(0) if m else html, flags=re.S)
    text = re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', text))
    dates = []
    for d in DATED.finditer(text):
        if d.group(1):
            dates.append(f'{d.group(3)}-{MONTHS.index(d.group(1).capitalize()) + 1:02d}-{int(d.group(2)):02d}')
        else:
            dates.append(f'{d.group(4)}-{d.group(5)}-{d.group(6)}')
    for d in FECHADO.finditer(text):
        dates.append(f'{d.group(3)}-{lib.MESES.index(d.group(2).lower()) + 1:02d}-{int(d.group(1)):02d}')
    return max(dates) if dates else None


# ---------------------------------------------------------------- Latino and Hispanic, and AAPI families
# Added December 3, 2026 at the owner's request ("Build both"): a section for Latino and Hispanic families (latino/,
# with its Spanish twin es/latino/) and one for Asian American, Native Hawaiian and Pacific Islander families (aapi/),
# each with a national page and a page per state. Every local listing comes from scripts/communities.py, which builds
# data/ymt/communities/<section>.json from IRS and NCES files; the national groups are data/ymt/communities.json,
# shown only when that script saw their own page load and name them. No file yet, no section.
COMMUNITY_DIR = ROOT / 'data' / 'ymt' / 'communities'
NTEE_WHAT = {
    'A': ('Arts, culture and heritage', 'Arte, cultura y tradiciones'), 'B': ('Education', 'Educación'),
    'E': ('Health care', 'Atención médica'), 'F': ('Mental health and counseling', 'Salud mental y consejería'),
    'G': ('Health', 'Salud'), 'I': ('Legal help and safety', 'Ayuda legal y seguridad'),
    'J': ('Jobs and job training', 'Empleo y capacitación'), 'K': ('Food', 'Alimentos'), 'L': ('Housing', 'Vivienda'),
    'N': ('Sports and recreation', 'Deportes y recreación'), 'O': ('Youth programs', 'Programas para jóvenes'),
    'P': ('Family and community services', 'Servicios para familias y la comunidad'),
    'Q': ('Community and ties abroad', 'Comunidad y lazos con el país de origen'),
    'R': ('Civil rights and advocacy', 'Derechos civiles y defensa'), 'S': ('Community building', 'Desarrollo comunitario'),
    'T': ('Grants and scholarships', 'Becas y donaciones'), 'W': ('Civic life', 'Vida cívica'),
}
COMMUNITY = {
    'latino': {
        'en': {
            'title': 'Latino and Hispanic families', 'iam': 'a Latino or Hispanic family',
            'lede': ('Groups run by and for Latino and Hispanic families, in every state: community centers and help in Spanish, '
                     'programs and scholarships for kids and students, culture and heritage, and Hispanic chambers. Pick your state.'),
            'state_title': 'Latino and Hispanic families in {name}',
            'state_lede': ('Groups by and for Latino and Hispanic families in {name}, from community centers and help in Spanish '
                           'to scholarships, culture and business. Search by town, or open a row.'),
            'ask': 'whether someone there speaks Spanish',
            'college': 'About {share}% of undergraduates here are Hispanic or Latino (fall {year}).',
            'state_line': ('<strong>Latino and Hispanic families.</strong> {link} lists {n} groups by and for Latino families '
                           'in {name}, with help in Spanish, scholarships and Hispanic chambers.'),
        },
        'es': {
            'title': 'Familias latinas e hispanas',
            'lede': ('Grupos dirigidos por y para familias latinas e hispanas en todos los estados: centros comunitarios y ayuda '
                     'en español, programas y becas para niños y estudiantes, cultura y tradiciones, y cámaras de comercio '
                     'hispanas. Elija su estado.'),
            'state_title': 'Familias latinas e hispanas en {name}',
            'state_lede': ('Grupos por y para familias latinas e hispanas en {name}: centros comunitarios, ayuda en español, '
                           'becas, cultura y negocios. Busque por ciudad o abra una sección.'),
            'ask': 'si alguien habla español',
            'college': 'Cerca del {share}% de los estudiantes universitarios aquí son hispanos o latinos (otoño de {year}).',
        },
        'rows': {
            'national': ('🇺🇸', ('National groups', 'Grupos nacionales'),
                         ('Help, rights, scholarships and chambers, nationwide', 'Ayuda, derechos, becas y cámaras en todo el país')),
            'help': ('🤝', ('Help and community', 'Ayuda y comunidad'),
                     ('Community centers, family services, legal and health help', 'Centros comunitarios, servicios para familias, ayuda legal y de salud')),
            'youth': ('🎓', ('Kids, students and scholarships', 'Niños, estudiantes y becas'),
                      ('Youth programs, schools and scholarships', 'Programas para jóvenes, escuelas y becas')),
            'culture': ('🎉', ('Culture and heritage', 'Cultura y tradiciones'),
                        ('Arts, festivals, dance and heritage groups', 'Arte, festivales, baile y tradiciones')),
            'business': ('💼', ('Business and professional groups', 'Negocios y profesionales'),
                         ('Hispanic chambers and professional associations', 'Cámaras de comercio hispanas y asociaciones profesionales')),
            'college': ('🏫', ('Colleges with many Latino students', 'Universidades con muchos estudiantes latinos'),
                        ('Where at least a quarter of undergraduates are Hispanic or Latino',
                         'Donde al menos una cuarta parte de los estudiantes es hispana o latina')),
        },
    },
    'aapi': {
        'en': {
            'title': 'Asian American and Pacific Islander families', 'iam': 'an Asian American, Native Hawaiian or Pacific Islander family',
            'lede': ('Groups run by and for Asian American, Native Hawaiian and Pacific Islander families, in every state: '
                     'community centers and help in your language, programs and scholarships for kids and students, culture and '
                     'heritage, and business groups. Pick your state.'),
            'state_title': 'Asian American and Pacific Islander families in {name}',
            'state_lede': ('Groups by and for Asian American, Native Hawaiian and Pacific Islander families in {name}, from '
                           'community centers and help in your language to scholarships, culture and business. Search by town '
                           'or name, or open a row.'),
            'ask': 'which languages staff speak',
            'college': 'About {share}% of undergraduates here are Asian American, Native Hawaiian or Pacific Islander (fall {year}).',
            'state_line': ('<strong>Asian American and Pacific Islander families.</strong> {link} lists {n} groups by and for '
                           'Asian American, Native Hawaiian and Pacific Islander families in {name}.'),
        },
        'rows': {
            'national': ('🇺🇸', ('National groups', ''), ('Help, rights, health, scholarships and business, nationwide', '')),
            'help': ('🤝', ('Help and community', ''), ('Community centers, family services, legal and health help', '')),
            'youth': ('🎓', ('Kids, students and scholarships', ''), ('Youth programs, language schools and scholarships', '')),
            'culture': ('🎉', ('Culture and heritage', ''), ('Arts, festivals, language and heritage groups', '')),
            'business': ('💼', ('Business and professional groups', ''), ('Chambers and professional associations', '')),
            'college': ('🏫', ('Colleges with many AAPI students', ''),
                        ('Where at least one in ten undergraduates is Asian American, Native Hawaiian or Pacific Islander', '')),
        },
    },
}
COMMUNITY_ROWS = ('help', 'youth', 'culture', 'business', 'college', 'national')
IRS_BMF = 'https://www.irs.gov/charities-non-profits/exempt-organizations-business-master-file-extract-eo-bmf'
IRS_BULK = 'https://www.irs.gov/charities-non-profits/tax-exempt-organization-search-bulk-data-downloads'
IPEDS_DATA = 'https://nces.ed.gov/ipeds/datacenter/DataFiles.aspx'


def community(sec):
    """The built data for one section, with its national groups filled in, or None before the first build."""
    cache = community.__dict__.setdefault('cache', {})
    if sec not in cache:
        path = COMMUNITY_DIR / f'{sec}.json'
        cache[sec] = None
        if path.exists():
            d = json.loads(path.read_text(encoding='utf-8'))
            curated = json.loads((ROOT / 'data' / 'ymt' / 'communities.json').read_text(encoding='utf-8'))[sec]['national']
            keep = set(d.get('national', []))
            d['national_rows'] = [n for n in curated if n['id'] in keep]
            cache[sec] = d
    return cache[sec]


def community_count(sec, st):
    d = community(sec)
    return len(d['groups'].get(st, [])) + len(d['colleges'].get(st, [])) if d else 0


def _group_what(row, city, lang):
    i = 1 if lang == 'es' else 0
    ntee, bucket = row[6], row[5]
    name = row[0].lower()
    if bucket == 'business' and 'chamber' in name:
        kind = ('A chamber of commerce', 'Una cámara de comercio')[i]
    elif bucket == 'business':
        kind = ('A business or professional group', 'Un grupo de negocios o profesional')[i]
    elif ntee in NTEE_WHAT:
        kind = NTEE_WHAT[ntee][i]
    else:
        kind = ('A community group', 'Un grupo comunitario')[i]
    where = (f' en {city}' if lang == 'es' else f' in {city}') if city else ''
    return f'{kind}{where}.'


def _community_card(r, lang):
    """A card in the shape of card(), in English or Spanish. A group's own site may be in any language, so its
    Website button carries no language label."""
    es = lang == 'es'
    out = [f'<article class="card" id="{esc(r["id"])}"><h3>{esc(r["name"])}</h3><p class="short">{esc(r["what"])}</p>']
    acts = ''
    if r.get('phone'):
        acts += f'<a class="btn call" href="{tel(r["phone"])}">{"Llamar al" if es else "Call"} {esc(r["phone"])}</a>'
    if r.get('url'):
        acts += f'<a class="btn" href="{esc(r["url"])}" rel="noopener">{"Sitio web" if es else "Website"}</a>'
    out.append(f'<p class="actions">{acts}</p>')
    srcs = ' '.join(f'<a href="{esc(u)}" rel="noopener"' + (' hreflang="en"' if es else '') + f'>{i}</a>'
                    for i, u in enumerate(r['sources'], 1))
    more = (f'<p class="org">{esc(r["org"])}</p><p><strong>{"Siguiente paso" if es else "Next step"}:</strong> {esc(r["how"])}</p>'
            + (f'<p class="src">Revisado el {esc(lib.fecha(r["reviewed_on"]))}. Fuentes{EN}: {srcs}</p>' if es else
               f'<p class="src">Checked {esc(lib.pretty_date(r["reviewed_on"]))}. Sources: {srcs}</p>'))
    out.append(f'<details class="more"><summary>{"Más sobre esto" if es else "More about this"}'
               f'<span class="sr">: {esc(r["name"])}</span></summary>{more}</details></article>')
    return ''.join(out)


def _community_records(sec, st, lang, names):
    """{row: [card records]} for one state: local groups by row, then colleges."""
    d = community(sec)
    cfg = COMMUNITY[sec][lang]
    es = lang == 'es'
    on = d['built_on']
    out = defaultdict(list)
    for row in d['groups'].get(st, []):
        name, city, _zip, phone, url, bucket, _ntee, ein = row
        place = f'{city}, {st}' if city else names[st]
        how = (f'Llame o visite el sitio web y pregunte qué ofrecen, si atienden donde usted vive y {cfg["ask"]}.' if es else
               f'Call or visit the website and ask what they offer, whether they serve where you live, and {cfg["ask"]}.')
        org = (f'Registrado ante el IRS como organización exenta de impuestos en {place}.' if es else
               f'Registered with the IRS as a tax-exempt group in {place}.')
        out[bucket].append({'id': f'g{ein}', 'name': name, 'what': _group_what(row, city, lang), 'phone': phone, 'url': url,
                            'org': org, 'how': how, 'sources': [IRS_BMF, IRS_BULK], 'reviewed_on': on})
    for c in d['colleges'].get(st, []):
        name, city, phone, url, share, uid = c
        how = ('Pregunte por los programas para estudiantes latinos, la ayuda financiera y las becas.' if es and sec == 'latino' else
               'Ask about programs for students like you, financial aid and scholarships.')
        org = f'{city}, {st}.'
        out['college'].append({'id': f'c{uid}', 'name': name, 'what': cfg['college'].format(share=share, year=d['college_year']),
                               'phone': phone, 'url': url, 'org': org, 'how': how, 'sources': [IPEDS_DATA], 'reviewed_on': on})
    return out


def _national_records(sec, lang):
    d = community(sec)
    es = lang == 'es'
    return [{'id': f'n-{n["id"]}', 'name': n['name'], 'what': n['what'] if not es else n.get('what_es', n['what']),
             'url': n['url'], 'phone': '', 'org': n['name'],
             'how': ('Visite el sitio web para buscar ayuda o el grupo local más cercano.' if es else
                     'Visit the website to find help or the local chapter nearest you.'),
             'sources': [n['url']], 'reviewed_on': d['built_on']} for n in d['national_rows']]


def _community_rows(sec, lang, groups):
    i = 1 if lang == 'es' else 0
    rows = ''
    for rid in COMMUNITY_ROWS:
        records = groups.get(rid, [])
        if not records:
            continue
        emoji, label, summary = COMMUNITY[sec]['rows'][rid]
        n = len(records)
        count = (f'{n} opci{"ones" if n != 1 else "ón"}' if lang == 'es' else f'{n} option{"s" if n != 1 else ""}')
        rows += (f'<details class="need" id="{rid}"><summary><span class="ico" aria-hidden="true">{emoji}</span>'
                 f'<h2>{esc(label[i])}</h2><span class="nsum">{esc(summary[i])}</span><span class="ncount">{count}</span>'
                 f'</summary><div class="cards">{"".join(_community_card(r, lang) for r in records)}</div></details>')
    return needs(rows)


def _community_finder(lang, n, place):
    if lang != 'es':
        return finder(f'Search the {n} listings for {place}', 'town or name…',
                      'Nothing matches. Try another town or word, or dial 211 and say what you need.')
    return (f'<section class="wrap finder" id="everything" data-finder data-lang="es" '
            f'data-none="No hay resultados. Pruebe otra ciudad o palabra, o llame al 211 y diga qué necesita." hidden>'
            f'<label for="q">Buscar en los {n} grupos de {esc(place)}</label>'
            f'<div class="finderrow"><input id="q" type="search" placeholder="ciudad o nombre…" autocomplete="off" '
            f'enterkeyhint="search"><button type="button" class="btn" data-show-all aria-pressed="false">Mostrar todo</button></div>'
            f'<p class="quiet" data-count role="status"></p><p class="quiet">Nada de lo que escribe aquí se envía ni se guarda.</p></section>')


def _community_how(sec, lang, root):
    d = community(sec)
    when = lib.fecha(d['built_on']) if lang == 'es' else lib.pretty_date(d['built_on'])
    if lang == 'es':
        return ('<section class="wrap slim" id="how"><h2>Cómo hacemos esta lista</h2><p>Los grupos locales vienen de las listas '
                'públicas del IRS: cada grupo exento de impuestos cuyo nombre dice que es latino o hispano, que está al día con el IRS, '
                'que ha presentado declaraciones desde 2022 y que no es una iglesia. Lo listamos cuando su sitio web carga o cuando '
                'dio un teléfono al IRS. Las universidades vienen del Departamento de Educación (NCES). Los grupos nacionales se '
                f'muestran solo cuando su propio sitio carga y lleva su nombre. Revisado el {esc(when)}.</p><p>Fuentes{EN}: '
                f'<a href="{IRS_BMF}" hreflang="en">IRS, lista de organizaciones exentas</a>, '
                f'<a href="{IRS_BULK}" hreflang="en">IRS, datos de los formularios 990 y 990-N</a>, '
                f'<a href="{IPEDS_DATA}" hreflang="en">NCES IPEDS</a>. ¿Conoce un grupo que falta, o ve algo desactualizado? '
                f'<a href="{root}report.html">Díganos</a>; puede escribir en español.</p></section>')
    who = 'Latino or Hispanic' if sec == 'latino' else 'Asian American, Native Hawaiian or Pacific Islander'
    return ('<section class="wrap slim" id="how"><h2>How this list is made</h2><p>The local groups come from the IRS\'s public lists: '
            f'every tax-exempt group whose name says it is {who}, that is in good standing, has filed with the IRS since 2022, '
            'and is not a congregation. A group is listed when its website loads or it gave the IRS a phone number. Colleges '
            'come from the U.S. Department of Education (NCES); the share of students is not the same as a federal designation. '
            f'National groups are shown only when their own site loads and names them. Checked {esc(when)}.</p>'
            f'<p>Sources: <a href="{IRS_BMF}">IRS exempt organizations list</a>, <a href="{IRS_BULK}">IRS Form 990 and 990-N data</a>, '
            f'<a href="{IPEDS_DATA}">NCES IPEDS</a>. Know a group we missed, or see something out of date? '
            f'<a href="{root}report.html">Tell us</a>.</p></section>')


def build_community_state(data, sec, s, lang='en'):
    st, name = s['abbr'], s['name']
    es = lang == 'es'
    cfg = COMMUNITY[sec][lang]
    names = {x['abbr']: x['name'] for x in data['states']}
    groups = _community_records(sec, st, lang, names)
    local = sum(len(groups.get(b, [])) for b in ('help', 'youth', 'culture', 'business'))
    groups['national'] = _national_records(sec, lang)
    total = sum(len(v) for v in groups.values())
    root = '../../' if es else '../'
    path = (f'es/{sec}/' if es else f'{sec}/') + f'{st.lower()}.html'
    i = 1 if es else 0
    n = sum(len(groups[b]) for b in ('help', 'youth', 'culture', 'business'))
    first = next((b for b in ('help', 'youth', 'culture', 'business') if groups.get(b)), None)
    tiles = [glance_item('people', n, ('grupo local' if es else 'local group') if n == 1 else ('grupos locales' if es else 'local groups'),
                         f'#{first}' if first else None, root)]
    if groups.get('college'):
        n = len(groups['college'])
        tiles.append(glance_item('book', n, ('universidad' if es else 'college') + ('es' if es and n != 1 else 's' if n != 1 else ''),
                                 '#college', root))
    tiles.append(glance_item('star', len(groups['national']), 'grupos nacionales' if es else 'national groups', '#national', root))
    glance = (f'<figure class="glance"><figcaption>{"En esta página" if es else "On this page"}</figcaption>'
              f'<ul>{"".join(tiles)}</ul></figure>')
    title = cfg['state_title'].format(name=name)
    lede = esc(cfg['state_lede'].format(name=name))
    if not local:
        rest = (('Abajo están sus universidades y grupos nacionales que ayudan en todo el país.' if es else
                 'Its colleges, and national groups that help everywhere, are below.') if groups.get('college') else
                ('Estos grupos nacionales ayudan en todo el país.' if es else 'These national groups help everywhere.'))
        lede = esc((f'Todavía no encontramos un grupo local en {name} que cumpla nuestra regla para listarlo. ' if es else
                    f'We have not yet found a local group in {name} that meets our rule for listing. ') + rest)
    sname = esc(name)
    more = []
    if es:
        more = [f'<li><a href="../../states/{st.lower()}.html" hreflang="en">Ayuda para mamás en {sname}{EN}</a></li>',
                f'<li><a href="../help.html">Guías en español</a></li>',
                f'<li><a href="index.html">Familias latinas en todos los estados</a></li>']
    else:
        more = [f'<li><a href="../states/{st.lower()}.html">Help for moms in {sname}</a></li>',
                '<li><a href="../help/immigrant-families.html">Immigrant families</a></li>',
                f'<li><a href="index.html">{esc(cfg["title"])} in every state</a></li>']
        if sec == 'latino':
            more.insert(1, f'<li><a href="../es/latino/{st.lower()}.html" lang="es" hreflang="es">En español: {sname}</a></li>')
    links = (f'<section class="wrap slim"><h2>{"Más ayuda" if es else "More help"}</h2>'
             f'<ul class="statelinks">{"".join(more)}</ul></section>')
    switch = ''
    if sec == 'latino':
        switch = (lang_switch(f'../../latino/{st.lower()}.html', f'{st.lower()}.html', 'es') if es else
                  lang_switch(f'{st.lower()}.html', f'../es/latino/{st.lower()}.html', 'en', es_label='En español'))
    body = (switch + hero(esc(title), lede, glance) + _community_finder(lang, total, name)
            + _community_rows(sec, lang, groups) + (chip_es_box(data, s, root) if es and sec == 'latino' else '')
            + links + _community_how(sec, lang, root)
            + ('' if es else closing(root)))
    base = f"https://{data['site']['domain']}/"
    about = {'@type': 'CollectionPage', '@id': base + path, 'url': base + path, 'name': title,
             'inLanguage': lang, 'isPartOf': {'@id': base + '#website'}, 'about': {'@type': 'State', 'name': name}}
    index = (f'es/{sec}/' if es else f'{sec}/') + 'index.html'
    trail = breadcrumbs(data, [(cfg['title'], index), (name, path)])
    if local:
        g = (f'{local:,} grupo local' if local == 1 else f'{local:,} grupos locales') if es else \
            (f'{local:,} local group' if local == 1 else f'{local:,} local groups')
    else:
        g = 'grupos locales' if es else 'local groups'
    desc = fit_desc([f'{title}: {g}, universidades y grupos nacionales, con teléfono y sitio web. Gratis, sin registrarse.',
                     f'{title}: {g}, universidades y grupos nacionales, con teléfono y sitio web.',
                     f'{title}: {g} y grupos nacionales, con teléfono y sitio web.'] if es else
                    [f'{title}: {g}, colleges and national groups, with phone numbers and websites. Free, no sign-up.',
                     f'{title}: {g}, colleges and national groups, with phones and websites.',
                     f'{title}: {g} and national groups, with phones and websites.'])
    if es:
        alt = (f'\n<link rel="alternate" hreflang="es" href="{base}{path}">'
               f'\n<link rel="alternate" hreflang="en" href="{base}{sec}/{st.lower()}.html">')
        return page_es(data, path, title, desc, body, head_extra=alt + structured_data(about, trail))
    alt = ''
    if sec == 'latino':
        alt = (f'\n<link rel="alternate" hreflang="en" href="{base}{path}">'
               f'\n<link rel="alternate" hreflang="es" href="{base}es/latino/{st.lower()}.html">')
    return page(data, path, title, desc, body, head_extra=alt + structured_data(about, trail))


def build_community_index(data, sec, lang='en'):
    es = lang == 'es'
    cfg = COMMUNITY[sec][lang]
    d = community(sec)
    root = '../../' if es else '../'
    path = (f'es/{sec}/' if es else f'{sec}/') + 'index.html'
    counts = {s['abbr']: community_count(sec, s['abbr']) for s in data['states']}
    groups_n = sum(len(v) for v in d['groups'].values())
    colleges_n = sum(len(v) for v in d['colleges'].values())
    with_any = sum(1 for v in d['groups'].values() if v)
    tiles = [glance_item('people', groups_n, 'grupos locales' if es else 'local groups', root=root),
             glance_item('pin', with_any, 'estados con grupos' if es else 'states with groups', '#states', root=root),
             glance_item('book', colleges_n, 'universidades' if es else 'colleges', root=root),
             glance_item('star', len(d['national_rows']), 'grupos nacionales' if es else 'national groups', '#national', root=root)]
    glance = (f'<figure class="glance"><figcaption>{"En esta sección" if es else "In this section"}</figcaption>'
              f'<ul>{"".join(tiles)}</ul></figure>')
    opts = ''.join(f'<option value="{s["abbr"].lower()}.html">{esc(s["name"])} ({counts[s["abbr"]]})</option>'
                   for s in data['states'])
    pick = (f'<div class="statepick"><label for="pick">{"Elija su estado" if es else "Pick your state"}</label>'
            f'<select id="pick" data-state-pick><option value="">{"Elija…" if es else "Choose…"}</option>{opts}</select></div>')
    grid = state_grid(data, href=lambda a: f'{a.lower()}.html')
    items = ''.join(f'<li><a href="{s["abbr"].lower()}.html">{esc(s["name"])}<small>{counts[s["abbr"]]}</small></a></li>'
                    for s in data['states'])
    states = (f'<section class="wrap mapwrap" id="states" aria-labelledby="states-h"><h2 id="states-h">'
              f'{"Su estado" if es else "Your state"}</h2>{grid}<details class="maplist"><summary>'
              f'{"Los" if es else "All"} {len(data["states"])} {"como lista, con el número de grupos" if es else "as a list, with how many are listed"}'
              f'</summary><ul class="statelist">{items}</ul></details></section>')
    national = _community_rows(sec, lang, {'national': _national_records(sec, lang)})
    if es:
        more = ('<section class="wrap slim"><h2>Más ayuda</h2><ul class="statelinks">'
                '<li><a href="../help.html">Guías en español</a></li>'
                f'<li><a href="../../help/immigrant-families.html" hreflang="en">Familias inmigrantes{EN}</a></li>'
                f'<li><a href="../../states.html" hreflang="en">Ayuda para mamás en su estado{EN}</a></li></ul></section>')
    else:
        more = ('<section class="wrap slim"><h2>More help</h2><ul class="statelinks">'
                '<li><a href="../help/immigrant-families.html">Immigrant families</a></li>'
                '<li><a href="../states.html">Help for moms in your state</a></li>'
                + ('<li><a href="../es/help.html" lang="es" hreflang="es">Guías en español</a></li>' if sec == 'latino' else
                   '<li><a href="../latino/index.html">Latino and Hispanic families</a></li>')
                + '</ul></section>')
    switch = ''
    if sec == 'latino':
        switch = (lang_switch('../../latino/index.html', 'index.html', 'es') if es else
                  lang_switch('index.html', '../es/latino/index.html', 'en'))
    body = (switch + hero(esc(cfg['title']), esc(cfg['lede']), pick + glance) + states + national + more
            + _community_how(sec, lang, root) + ('' if es else closing(root)))
    base = f"https://{data['site']['domain']}/"
    about = {'@type': 'CollectionPage', '@id': base + path, 'url': base + path, 'name': cfg['title'],
             'inLanguage': lang, 'isPartOf': {'@id': base + '#website'}}
    trail = breadcrumbs(data, [(cfg['title'], path)])
    desc = (f'{cfg["title"]}: {groups_n:,} grupos locales en {with_any} estados, más universidades y grupos nacionales. Gratis.' if es else
            f'{cfg["title"]}: {groups_n:,} local groups in {with_any} states, plus colleges and national groups. Free, no sign-up.')
    if es:
        alt = f'\n<link rel="alternate" hreflang="es" href="{base}{path}">\n<link rel="alternate" hreflang="en" href="{base}latino/index.html">'
        return page_es(data, path, cfg['title'], desc, body, head_extra=alt + structured_data(about, trail))
    alt = ''
    if sec == 'latino':
        alt = f'\n<link rel="alternate" hreflang="en" href="{base}{path}">\n<link rel="alternate" hreflang="es" href="{base}es/latino/index.html">'
    return page(data, path, cfg['title'], desc, body, head_extra=alt + structured_data(about, trail))


def fit_desc(options, limit=160):
    """The first description that fits in a search result (about 160 characters), else the last."""
    return next((o for o in options if len(o) <= limit), options[-1])


def community_lines(s, root='../'):
    """The lines on a state page that point at the state's Latino and AAPI pages, for each that has listings (they go in
    the Native families block, native_line)."""
    out = ''
    for sec in COMMUNITY:
        n = community_count(sec, s['abbr'])
        if n:
            cfg = COMMUNITY[sec]['en']
            link = f'<a href="{root}{sec}/{s["abbr"].lower()}.html">{esc(cfg["state_title"].format(name=s["name"]))}</a>'
            out += f'<p>{cfg["state_line"].format(link=link, n=n, name=esc(s["name"]))}</p>'
    return out


def build_community_pages(data):
    files = {}
    for sec in COMMUNITY:
        if not community(sec):
            continue
        files[f'{sec}/index.html'] = build_community_index(data, sec)
        for s in data['states']:
            files[f'{sec}/{s["abbr"].lower()}.html'] = build_community_state(data, sec, s)
        if 'es' in COMMUNITY[sec]:
            files[f'es/{sec}/index.html'] = build_community_index(data, sec, 'es')
            for s in data['states']:
                files[f'es/{sec}/{s["abbr"].lower()}.html'] = build_community_state(data, sec, s, 'es')
    return files


def build_all(data):
    files = {
        'index.html': build_index(data), 'help.html': build_help(data), 'connect.html': build_connect(data),
        'states.html': build_states_index(data), 'christmas.html': build_christmas(data), 'inside.html': build_inside(data), 'kinship.html': build_kinship(data), 'yoga.html': build_yoga(data), 'about.html': build_about(data),
        'report.html': build_report(data), '404.html': build_404(data), 'county.html': build_county(data),
        'privacy.html': build_privacy(data), 'terms.html': build_terms(data),
    }
    for t in topics(data):
        files[topic_path(t['slug'])] = build_topic(data, t)
    es = topics_es(data)
    if es:  # the same guides in Spanish, and their landing page
        files[ES_HOME] = build_es_home(data)
        for t in topics(data):
            if t['slug'] in es:
                files[es_topic_path(t['slug'])] = build_topic_es(data, t, es[t['slug']])
    for s in data['states']:
        files[f'states/{s["abbr"].lower()}.html'] = build_state(data, s)
    files.update(build_county_pages(data))
    files.update(build_community_pages(data))
    for p in files:  # "in the District of Columbia", as it reads in a sentence
        if p == 'states/dc.html' or p.startswith('states/dc/') or p in ('latino/dc.html', 'aapi/dc.html'):
            files[p] = the_district(files[p])
    if data.get('world', {}).get('countries'):
        files['world.html'] = build_world(data)
        for c in data['world']['countries']:
            files[f'countries/{c["slug"]}.html'] = build_country(data, c)
    sayings = extras.approved_affirmations()
    if sayings:  # no page until the owner has approved a batch
        files['affirmations.html'] = build_affirmations(data, sayings)
        files['jokes.html'] = build_jokes_moved(data)
    days = trivia.approved_days()
    if days:  # no page until the owner has approved a day
        files[trivia.PATH] = build_trivia(data, days, trivia.load()['start'])
    domain = data['site']['domain']
    pages = sorted(p for p in files if p != '404.html' and 'name="robots" content="noindex"' not in files[p])
    # Pages that only pass the visitor on (marked noindex) stay out of the sitemap.
    ohio = sorted(str(p.relative_to(ROOT)) for p in (ROOT / 'ohio').rglob('*.html')
                  if 'name="robots" content="noindex"' not in p.read_text(encoding='utf-8'))
    pages += ohio + ['family-guide.html']

    def loc(p):
        # Wix serves a folder address only at the site root, so every other page is named in full.
        return '' if p == 'index.html' else p
    def text(p):
        return files[p] if p in files else (ROOT / p).read_text(encoding='utf-8')
    # A translated Ohio page prints its dates in its own language, so it takes the date of the English page it is made from.
    dates = {p: lastmod(text(TRANSLATED.sub('ohio/', p))) for p in set(pages)}

    def entry(p):
        when = f'<lastmod>{dates[p]}</lastmod>' if dates[p] else ''
        return f'  <url><loc>https://{domain}/{loc(p)}</loc>{when}</url>\n'
    urls = ''.join(entry(p) for p in sorted(set(pages)))
    files['sitemap.xml'] = f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{urls}</urlset>\n'
    files['robots.txt'] = f'User-agent: *\nAllow: /\n\nSitemap: https://{domain}/sitemap.xml\n'
    files[f'{INDEXNOW_KEY}.txt'] = INDEXNOW_KEY + '\n'
    if ads.ads_txt(data.get('adsense_client', '')):
        files['ads.txt'] = ads.ads_txt(data['adsense_client'])
    return files


# A page whose content prints no checked date still gets a true <lastmod>: the day its published file last changed. Each
# such page's final content is fingerprinted (SHA-256) and the fingerprint and day are kept in PAGE_DATES. The day moves to
# today only when the page's bytes change, so a rebuild that changes nothing changes no date, and --check stays exact.
# A page seen for the first time takes the day of the last commit that touched it, when the build leaves it as committed.
PAGE_DATES = 'data/ymt/page-dates.json'
SITEMAP_LOC = re.compile(r'<url><loc>https://[^/]+/([^<]*)</loc></url>')


def _git_day(rel, content):
    """The day of the last commit that touched rel, if this build leaves the file exactly as committed."""
    try:
        old = subprocess.run(['git', 'show', f'HEAD:{rel}'], cwd=ROOT, capture_output=True)
        if old.returncode != 0 or old.stdout != content.encode('utf-8'):
            return None
        out = subprocess.run(['git', 'log', '-1', '--format=%cs', '--', rel], cwd=ROOT, capture_output=True, text=True)
        return out.stdout.strip() or None
    except OSError:
        return None


def date_undated(files):
    """Give every sitemap page that has no lastmod yet the day its file last changed, and keep PAGE_DATES."""
    from datetime import date
    store_path = ROOT / PAGE_DATES
    store = json.loads(store_path.read_text(encoding='utf-8')) if store_path.exists() else {}
    kept = {}

    def one(m):
        rel = m.group(1) or 'index.html'
        content = files[rel] if rel in files else (ROOT / rel).read_text(encoding='utf-8') if (ROOT / rel).is_file() else None
        if content is None:
            return m.group(0)
        sha = hashlib.sha256(content.encode('utf-8')).hexdigest()
        old = store.get(rel)
        day = old['date'] if old and old['sha256'] == sha else ((None if old else _git_day(rel, content)) or date.today().isoformat())
        kept[rel] = {'sha256': sha, 'date': day}
        return m.group(0).replace('</loc></url>', f'</loc><lastmod>{day}</lastmod></url>')
    files['sitemap.xml'] = SITEMAP_LOC.sub(one, files['sitemap.xml'])
    files[PAGE_DATES] = json.dumps(dict(sorted(kept.items())), indent=1) + '\n'


def ohio_ad_files(data):
    """The OhioMom pages that may carry an ad, with this build's ad (or none) last in <main>. The rest of each page is
    hand-kept source and is left as it is (scripts/ads.py)."""
    running = running_ads(data)
    out = {}
    for rel, slots in ads.ohio_pages().items():
        text = (ROOT / rel).read_text(encoding='utf-8')
        text = ads.place(text, ads.pick(running, slots), '../' * rel.count('/'))
        out[rel] = ads.place_network(text, data.get('adsense_client', ''), slots)
    return out


def main():
    check = '--check' in sys.argv
    data = lib.load()
    problems = ads.check(data['ads']) + ads.check_client(data.get('adsense_client', ''))
    if problems:
        print('data/ads.json:\n' + '\n'.join(problems))
        sys.exit(1)
    files = build_all(data)
    files.update(ohio_ad_files(data))
    date_undated(files)
    stale = []
    for rel, content in files.items():
        p = ROOT / rel
        if check:
            if not p.exists() or p.read_text(encoding='utf-8') != content:
                stale.append(rel)
        else:
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(content, encoding='utf-8')
    if check:
        if stale:
            print('Out of date (run python3 scripts/build.py):\n' + '\n'.join(stale))
            sys.exit(1)
        print(f'OK: {len(files)} files match the data')
    else:
        print(f'Built {len(files)} files')


if __name__ == '__main__':
    main()
