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
        # Help paying for child care, by state: the agency that runs the state's Child Care and Development Fund program,
        # its page for families, where to apply and the income limit where the agency states one (childcare.json "_how").
        'childcare': read_json('childcare.json') if (DATA / 'childcare.json').exists() else {'states': {}},
        # Cash help for families (TANF), by state: the agency, benefits portal, phone, the state's TANF program, its local
        # office finder and the tribal TANF programs, all from ACF's list of state and tribal TANF programs (tanf.json "_how").
        'tanf': read_json('tanf.json') if (DATA / 'tanf.json').exists() else {'states': {}},
        # Help with heating and energy bills (LIHEAP), by state: the state's LIHEAP office, its public line and web site, from
        # ACF's LIHEAP state and territory contact listing (liheap.json "_how").
        'liheap': read_json('liheap.json') if (DATA / 'liheap.json').exists() else {'states': {}},
        # The 13 states and D.C. with a paid family leave program, each read on the program's own page (paidleave.json "_how").
        'paidleave': read_json('paidleave.json') if (DATA / 'paidleave.json').exists() else {'states': {}},
        # Diabetes camps for children and families, by state, each read on its own page (diabetes-camps.json "_how").
        'dcamps': read_json('diabetes-camps.json') if (DATA / 'diabetes-camps.json').exists() else {'camps': []},
        # Health coverage for kids, by state: the state's own name for its children's Medicaid and CHIP coverage, the agency,
        # its page for families, where to apply, the phone and the income limit where the state's page states one (chip.json "_how").
        'chip': read_json('chip.json') if (DATA / 'chip.json').exists() else {'states': {}},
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


def childcare_record(state, data):
    """The state's own child care assistance program (data/ymt/childcare.json) as a listing in the single parent row, or
    None when the state has no entry. Every fact comes from the agency's page ("page"), the extra "sources", or the
    federal list of the agencies that run the Child Care and Development Fund."""
    block = data.get('childcare') or {}
    e = block.get('states', {}).get(state['abbr'])
    if not e:
        return None
    where = 'the District of Columbia' if state['abbr'] == 'DC' else state['name']
    what = (f"{e['program']} helps families with low income in {where} pay for child care while they work or "
            "go to school or job training. You choose the provider.")
    what += ' ' + e['income'] if e.get('income') else ' Ask the agency about the income limit for your family size.'
    if e.get('note'):
        what += ' ' + e['note']
    how = ('Read who qualifies on the agency\'s page, then apply online or call.' if e.get('apply_url') and e.get('page')
           else 'Call the agency and ask how to apply.')
    r = {'id': f"{state['abbr'].lower()}-ccdf", 'section': 'single-parent', 'scope': state['abbr'],
         'name': f"Help paying for child care in {state['name']}", 'org': e['agency'], 'what': what, 'how': how,
         'sources': [u for u in [e.get('page')] + e.get('sources', []) + [block.get('acf_source')] if u],
         'reviewed_on': block['checked_on']}
    if e.get('page'):
        r['url'] = e['page']
    if e.get('apply_url') and e.get('apply_url') != e.get('page'):
        r['links'] = [{'label': e.get('apply_label') or 'Apply', 'url': e['apply_url']}]
    for k in ('phone', 'phone_label'):
        if e.get(k):
            r[k] = e[k]
    return r


def https(u):
    """A link the site may show: ACF's list keeps a few addresses that are not https, and those stay in the data only."""
    return u if isinstance(u, str) and u.startswith('https://') else ''


def tanf_record(state, data):
    """The state's own cash assistance program for families (data/ymt/tanf.json) as a listing in the food and bills row,
    or None when the state has no entry. Every fact comes from the Administration for Children and Families' list of
    state and tribal TANF programs ("acf_source") and its TANF overview ("overview_source")."""
    block = data.get('tanf') or {}
    e = block.get('states', {}).get(state['abbr'])
    if not e:
        return None
    where = 'the District of Columbia' if state['abbr'] == 'DC' else state['name']
    what = (f"{e['program']} is the cash assistance program for families with children and low income in {where}, "
            f"run by {e['agency']} with federal TANF money. Besides monthly cash help, states use that money for services "
            "such as work programs and child care.")
    tribes = e.get('tribal') or []
    if tribes:
        n = len(tribes)
        what += (f" {n} tribal TANF program{'s' if n != 1 else ''} also serve{'' if n != 1 else 's'} families in {where}; "
                 "the cash help guide lists them.")
    portal = https(e.get('benefits_url'))
    how = (f"Read who qualifies on the program page, then apply online through {e['benefits_label']}, or call or visit your "
           "local office." if portal else "Read who qualifies on the program page, then call or visit your local office to apply.")
    r = {'id': f"{state['abbr'].lower()}-tanf", 'section': 'food-bills', 'scope': state['abbr'],
         'name': f"Cash help for families in {state['name']}", 'org': e['agency'], 'what': what, 'how': how,
         'sources': [u for u in [block.get('acf_source'), block.get('overview_source')] if u],
         'reviewed_on': block['checked_on']}
    page = https(e.get('program_url')) or https(e.get('agency_url'))
    if page:
        r['url'] = page
    links = []
    if portal:
        links.append({'label': f"Apply: {e['benefits_label']}", 'url': portal})
    if https(e.get('program2_url')):
        links.append({'label': e['program2'], 'url': e['program2_url']})
    if https(e.get('apply_url')):
        links.append({'label': e.get('apply_label') or 'Apply', 'url': e['apply_url']})
    if https(e.get('offices_url')):
        links.append({'label': 'Find your local office', 'url': e['offices_url']})
    if links:
        r['links'] = links
    if e.get('phone'):
        r['phone'] = e['phone']
        r['phone_label'] = e.get('phone_label') or 'General information'
    return r


def liheap_record(state, data):
    """The state's own LIHEAP office (data/ymt/liheap.json) as a listing in the food and bills row, before the national
    energy help line, or None when the state has no entry. Every fact comes from ACF's LIHEAP state and territory contact
    listing ("acf_source"); what LIHEAP pays for comes from ACF's LIHEAP page, the national card's source."""
    block = data.get('liheap') or {}
    e = block.get('states', {}).get(state['abbr'])
    if not e:
        return None
    where = 'the District of Columbia' if state['abbr'] == 'DC' else state['name']
    office = e['agency'] + (f", {e['division']}" if e.get('division') else '')
    what = (f"LIHEAP helps families with low income pay heating and cooling bills. The state LIHEAP office for {where} is "
            f"{office}.")
    extra = []
    if e.get('public_phone_ext'):
        extra.append(f"When you call, ask for extension {e['public_phone_ext']}.")
    if e.get('public_phone2'):
        extra.append(f"You can also call {e['public_phone2']}.")
    for label, key in (('', 'county_phones'), ('', 'area_phones'), ('', 'other_phones')):
        for name, num in e.get(key, []):
            extra.append(f"{name}: {num}.")
    if e.get('tdd'):
        extra.append(f"TDD: {e['tdd']}.")
    if e.get('public_email'):
        extra.append(f"Email: {e['public_email']}.")
    if e.get('apply_info_email'):
        extra.append(f"For how to apply, email {e['apply_info_email']}.")
    if e.get('public_note'):
        extra.append(e['public_note'])
    if extra:
        what += ' ' + ' '.join(extra)
    phone = e.get('public_phone') or (e.get('tel') or [''])[0]
    how = ('Call the public line and ask how and where to apply for the area you live in.'
           if e.get('public_phone') else 'Call the state LIHEAP office and ask how and where to apply for the area you live in.')
    r = {'id': f"{state['abbr'].lower()}-liheap", 'section': 'food-bills', 'scope': state['abbr'],
         'name': f"Heating help in {state['name']}: the state LIHEAP office", 'org': office, 'what': what, 'how': how,
         'sources': [u for u in [block['acf_source'], block.get('program_source')] if u], 'reviewed_on': block['checked_on']}
    web = https(e.get('web'))
    if web:
        r['url'] = web
    links = [{'label': 'Apply online', 'url': e['apply_url']}] if https(e.get('apply_url')) else []
    if https(e.get('offices_url')):
        links.append({'label': 'Find your local office', 'url': e['offices_url']})
    if https(e.get('public_contact_url')):
        links.append({'label': 'Contact form', 'url': e['public_contact_url']})
    if links:
        r['links'] = links
    if phone:
        r['phone'] = phone
        r['phone_label'] = 'Public inquiries' if e.get('public_phone') else 'State LIHEAP office'
    return r


def chip_record(state, data):
    """The state's own children's Medicaid and CHIP coverage (data/ymt/chip.json) as the health coverage listing in the
    pregnancy and new baby row, in place of the national Insure Kids Now link, or None when the state has no entry. Every
    fact comes from the state's page ("page") or the extra "sources"; what every state's CHIP covers and that families can
    apply any time of year come from HealthCare.gov ("federal_source")."""
    block = data.get('chip') or {}
    e = block.get('states', {}).get(state['abbr'])
    if not e:
        return None
    where = 'the District of Columbia' if state['abbr'] == 'DC' else state['name']
    what = (f"{e['program']} is free or low-cost health coverage for children and teens in {where}: check-ups, shots, "
            "doctor and hospital care, prescriptions and dental care. You can apply any time of year.")
    what += ' ' + e['income'] if e.get('income') else ' Ask the agency about the income limit for your family size.'
    if e.get('note'):
        what += ' ' + e['note']
    how = ('Read who qualifies on the agency\'s page, then apply online or call.' if e.get('apply_url')
           else 'Read who qualifies on the agency\'s page, then call or apply the way it says.' if e.get('phone')
           else 'Read who qualifies on the agency\'s page and apply the way it says.')
    r = {'id': f"{state['abbr'].lower()}-coverage", 'section': 'pregnancy-baby', 'scope': state['abbr'],
         'name': f"Health coverage for kids in {state['name']}", 'org': e['agency'], 'what': what, 'how': how,
         'url': e['page'], 'sources': [e['page']] + e.get('sources', []) + [u for u in [block.get('federal_source')] if u],
         'reviewed_on': block['checked_on']}
    if e.get('apply_url') and e['apply_url'] != e['page']:
        r['links'] = [{'label': e.get('apply_label') or 'Apply', 'url': e['apply_url']}]
    for k in ('phone', 'phone_label'):
        if e.get(k):
            r[k] = e[k]
    return r


def state_records(state, data):
    """Every card shown on one state's page, in display order within a section."""
    meta = data['states_meta']
    rev = data['site']['reviewed_on']
    out = []
    cc = childcare_record(state, data)
    kids = chip_record(state, data)
    cash = tanf_record(state, data)
    heat = liheap_record(state, data)
    for t in data['templates']:
        if t['id'] == 'energy' and cash:  # after SNAP and WIC, the state's cash help for families
            out.append(cash)
        if t['id'] == 'energy' and heat:  # the state's own LIHEAP office comes before the national energy help line
            out.append(heat)
        if t['id'] == 'childcare' and cc:
            out.append(cc)
        if t['id'] == 'coverage' and kids:  # the state's own program takes the place of the national link
            out.append(kids)
            continue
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
