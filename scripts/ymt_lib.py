"""Shared loading and record-building for the national Yoga Mom Talk pages.

All site content comes from data/*.json. Nothing here fetches anything.
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data' / 'ymt'

PHONE = re.compile(r'^(\d{3}|\d{3}-\d{3}-\d{4})$')
REQUIRED = ('id', 'section', 'scope', 'name', 'org', 'what', 'how', 'sources', 'reviewed_on')
MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July',
          'August', 'September', 'October', 'November', 'December']


FEATURED = ROOT / 'data' / 'featured-nonprofits.json'
EIN = re.compile(r'^\d{2}-\d{7}$')
ISO_DAY = re.compile(r'^\d{4}-\d\d-\d\d$')


def featured_shown(entries):
    """The highlighted nonprofits a page may show: confirmed, with an EIN, the day it was found on the IRS search
    and the day the organization confirmed. Anything short of that stays off the pages."""
    return [e for e in entries if isinstance(e, dict) and e.get('status') == 'confirmed'
            and all(str(e.get(k) or '').strip() for k in ('ein', 'irs_checked', 'confirmed'))]


def check_featured(entries, counties):
    """Problems with data/featured-nonprofits.json. counties: the county list from load()."""
    from datetime import date
    errors = []
    names = {(c['state'], c['name']) for c in counties}
    for i, e in enumerate(entries):
        who = f"featured {e.get('name') or i}" if isinstance(e, dict) else f'featured {i}'
        if not isinstance(e, dict):
            errors.append(f'{who}: an entry is an object')
            continue
        for key in ('name', 'ein', 'state', 'city', 'url', 'summary', 'irs_checked', 'status'):
            if not str(e.get(key) or '').strip():
                errors.append(f'{who}: missing {key}')
        if 'county' not in e:
            errors.append(f'{who}: county is the county\'s name, or null for the state page')
        if e.get('ein') and not EIN.match(str(e['ein'])):
            errors.append(f'{who}: ein is NN-NNNNNNN')
        if e.get('status') not in ('confirmed', 'pending'):
            errors.append(f'{who}: status is confirmed or pending')
        if e.get('status') == 'confirmed' and not e.get('confirmed'):
            errors.append(f'{who}: a confirmed entry needs the day the organization confirmed')
        st = e.get('state')
        if not any(c['state'] == st for c in counties):
            errors.append(f'{who}: state is two capital letters, like OH')
        elif e.get('county') is not None and (st, e.get('county')) not in names:
            errors.append(f'{who}: no county named {e.get("county")!r} in {st} (use the name its page shows, like Morrow County)')
        if not str(e.get('url') or '').startswith('https://'):
            errors.append(f'{who}: url must be https')
        if len(str(e.get('summary') or '')) > 300:
            errors.append(f'{who}: summary is 300 characters at most')
        for key in ('irs_checked', 'confirmed'):
            if e.get(key):
                try:
                    if not ISO_DAY.match(str(e[key])) or date.fromisoformat(e[key]) > date.today():
                        raise ValueError
                except ValueError:
                    errors.append(f'{who}: {key} is a past day, YYYY-MM-DD')
    return errors


def read_json(name):
    return json.loads((DATA / name).read_text(encoding='utf-8'))


def load():
    res = read_json('resources.json')
    states = read_json('states.json')
    tmpl = read_json('state-templates.json')
    return {
        'site': res['site'],
        'sections': res['sections'],
        'attribution': res.get('attribution', ''),
        'resources': res['resources'],
        'states': states['states'],
        'states_meta': states,
        'templates': tmpl['templates'],
        # Built by scripts/county_data.py from Census files: every county with its code, state and population.
        'counties': read_json('counties.json') if (DATA / 'counties.json').exists() else [],
        # Plain guides to one program or one kind of family each (help/<slug>.html), checked on the agencies' own pages.
        'topics': read_json('topics.json') if (DATA / 'topics.json').exists() else {'topics': []},
        # The same guides in Spanish (es/help/<slug>.html and es/help.html): words only; figures, icons and phone
        # numbers come from topics.json.
        'topics_es': read_json('topics-es.json') if (DATA / 'topics-es.json').exists() else {'topics': []},
        # How long Medicaid lasts after a pregnancy ends, by state, each read on an official page (postpartum.json "_how").
        'postpartum': read_json('postpartum.json') if (DATA / 'postpartum.json').exists() else {'states': {}, 'sources': {}},
        # Help for moms outside the U.S.: listings that work anywhere, then a page per country.
        'world': read_json('world.json') if (DATA / 'world.json').exists() else {'worldwide': [], 'countries': []},
        # The ads for the ad slots (scripts/ads.py). The list is empty until an ad is sold.
        'ads': json.loads((ROOT / 'data' / 'ads.json').read_text(encoding='utf-8')).get('ads', []) if (ROOT / 'data' / 'ads.json').exists() else [],
        # Google AdSense publisher ID (ca-pub-...). Empty until the owner's AdSense account exists; then scripts/ads.py
        # puts Google's ad code on the pages that may carry an ad and writes ads.txt.
        'adsense_client': json.loads((ROOT / 'data' / 'ads.json').read_text(encoding='utf-8')).get('adsense_client', '') if (ROOT / 'data' / 'ads.json').exists() else '',
        # Registered 501(c)(3) nonprofits highlighted on a county or state page (data/featured-nonprofits.json, rules in
        # its "_how"). Empty until an organization is checked on the IRS search and confirms it wants the listing.
        'featured': json.loads(FEATURED.read_text(encoding='utf-8')).get('entries', []) if FEATURED.exists() else [],
    }


def pretty_date(iso):
    y, m, d = (int(x) for x in iso.split('-'))
    return f'{MONTHS[m - 1]} {d}, {y}'


MESES = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre',
         'noviembre', 'diciembre']


def fecha(iso):
    """A date as Spanish writes it: 30 de noviembre de 2026."""
    y, m, d = (int(x) for x in iso.split('-'))
    return f'{d} de {MESES[m - 1]} de {y}'


def _fill(value, state):
    if isinstance(value, list):
        return [_fill(v, state) for v in value]
    if not isinstance(value, str):
        return value
    return (value.replace('{state}', state['name'])
                 .replace('{slug}', state['slug'])
                 .replace('{snap_slug}', state['snap_slug'])
                 .replace('{st}', state['abbr'].lower()))


def state_records(state, data):
    """Every card shown on one state's page, in display order within a section."""
    meta = data['states_meta']
    rev = data['site']['reviewed_on']
    out = []
    for t in data['templates']:
        r = {k: _fill(v, state) for k, v in t.items()}
        r['id'] = f"{state['abbr'].lower()}-{t['id']}"
        r['scope'] = state['abbr']
        r['reviewed_on'] = rev
        out.append(r)
    src = meta['special_needs_sources']
    srev = meta['reviewed_on']

    def special(kind, entry, org, what, how):
        r = {'id': f"{state['abbr'].lower()}-{kind}", 'section': 'kids-differently',
             'scope': state['abbr'], 'name': entry['name'], 'org': org, 'what': what,
             'how': how, 'sources': src, 'reviewed_on': srev}
        # A program's own website can go away while its phone line still works.
        # Such an entry is listed by phone alone, with no Website button.
        if entry.get('url'):
            r['url'] = entry['url']
        if entry.get('phone'):
            r['phone'] = entry['phone']
        return r

    ei = state.get('early_intervention')
    if ei:
        out.append(special('ei', ei, f"{state['name']} early intervention program (birth to age 3)",
                           "Free early intervention for children under 3 who are behind or have a disability. You can call yourself. You do not need a doctor's note.",
                           "Call and ask for a free evaluation. If your child is 3 or older, call your public school district instead."))
    pc = state.get('parent_center')
    if pc:
        out.append(special('pti', pc, 'Parent Training and Information Center',
                           "A free parent center for families of children with any disability, from birth to age 26. Staff help with school plans, meetings and your rights.",
                           "Call before your next school meeting."))
    else:
        out.append({'id': f"{state['abbr'].lower()}-pti", 'section': 'kids-differently',
                    'scope': state['abbr'], 'name': f"Parent centers in {state['name']}",
                    'org': 'Center for Parent Information and Resources',
                    'what': f"{state['name']} has several regional parent centers that help families of children with any disability with school plans, meetings and your rights.",
                    'how': f"Open the national map and choose {state['name']} to find the center that serves your area.",
                    'url': 'https://www.parentcenterhub.org/find-your-center/', 'sources': src,
                    'reviewed_on': srev})
    pa = state.get('protection_advocacy')
    if pa:
        out.append(special('pa', pa, 'Protection and Advocacy agency (disability rights)',
                           "The federally funded disability rights agency for your state. Call if your child with a disability is being denied services, education or fair treatment.",
                           "Call or open the website and ask for help for your child."))
    return out


def all_records(data):
    recs = list(data['resources'])
    for s in data['states']:
        recs.extend(state_records(s, data))
    return recs


def tel_href(phone):
    return 'tel:' + (phone if len(phone) == 3 else '+1' + phone.replace('-', ''))
