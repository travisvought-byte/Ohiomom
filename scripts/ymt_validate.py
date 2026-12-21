#!/usr/bin/env python3
"""Check the data before anything is published. Exit 1 on any problem."""
import re
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, __import__('os').path.dirname(__file__))
import ads  # noqa: E402
import ymt_lib as lib  # noqa: E402


ROOT = Path(__file__).resolve().parents[1]


def check_url(rid, u, errors):
    if not isinstance(u, str) or not u.startswith('https://'):
        errors.append(f'{rid}: link must be https: {u}')


# The plain guides (data/ymt/topics.json) take facts and links only from the agencies' own websites.
TOPIC_HOSTS = {'www.fna.usda.gov', 'www.acf.hhs.gov', 'www.medicaid.gov', 'www.healthcare.gov', 'www.irs.gov', 'www.ed.gov',
               'www2.ed.gov', 'www.uscis.gov', 'www.benefits.gov', 'www.federalregister.gov', 'www.justice.gov',
               # Medicaid after pregnancy, by state (data/ymt/postpartum.json): CMS and the state Medicaid agencies it cites.
               'www.cms.gov', 'www.dhs.wisconsin.gov', 'humanservices.arkansas.gov',
               # Help paying for child care: the federal Office of Child Care (acf.gov is ACF's own site since 2025).
               'acf.gov',
               # Leave and rights at work: the Department of Labor (Women's Bureau, Wage and Hour Division) and the EEOC.
               'www.dol.gov', 'www.eeoc.gov',
               # Health coverage for kids: Insure Kids Now, the U.S. Department of Health and Human Services' site for families.
               'www.insurekidsnow.gov',
               # Diabetes in the family (December 21, 2026): the CDC, NIDDK, Medicare, the Administration for Community Living
               # and the Justice Department's ADA site, plus the national groups and insulin makers whose own pages are cited for
               # their own programs (the American Diabetes Association, Breakthrough T1D, the Diabetes Education & Camping
               # Association, Lilly and Novo Nordisk).
               'www.cdc.gov', 'www.niddk.nih.gov', 'www.medicare.gov', 'acl.gov', 'eldercare.acl.gov', 'www.ada.gov',
               'diabetes.org', 'www.breakthrought1d.org', 'www.diabetescamps.org', 'insulinaffordability.lilly.com',
               'www.novocare.com'}
TOPIC_KEYS = ('slug', 'nav', 'icon', 'h1', 'title', 'desc', 'lede', 'glance', 'sections', 'steps_h2', 'steps', 'cards',
              'routes', 'related', 'sources')


def check_topics(data, errors):
    """Problems with data/ymt/topics.json: missing parts, links to anything but an agency's own website, a link that is
    not among the page's own sources, a sister guide or listing that does not exist."""
    import ymt_build  # noqa: E402
    from urllib.parse import urlparse
    block = data.get('topics', {})
    topics = block.get('topics', [])
    if not topics:
        return
    try:
        if date.fromisoformat(block.get('checked_on', '')) > date.today():
            errors.append('topics: checked_on is in the future')
    except ValueError:
        errors.append('topics: checked_on is YYYY-MM-DD')
    slugs = [t.get('slug') for t in topics]
    if len(set(slugs)) != len(slugs):
        errors.append('topics: duplicate slug')
    national = {r['id'] for r in data['resources']}
    icons = ymt_build.icon_names()
    for t in topics:
        who = f"topic {t.get('slug', '?')}"
        for key in TOPIC_KEYS:
            if not t.get(key):
                errors.append(f'{who}: missing {key}')
        if not re.fullmatch(r'[a-z0-9-]+', t.get('slug', '')):
            errors.append(f'{who}: slug is lower-case words and hyphens')
        if not ymt_build.fits(t.get('desc', '')):
            errors.append(f'{who}: desc is too long for a search result (158 characters at most)')
        if 'checked_on' in t:  # a guide added after the rest carries the day its own facts were checked
            try:
                if date.fromisoformat(t['checked_on']) > date.today():
                    errors.append(f'{who}: checked_on is in the future')
            except (TypeError, ValueError):
                errors.append(f'{who}: checked_on is YYYY-MM-DD')
        sources = [u for u, _label in t.get('sources', [])]
        texts = [t.get('lede', '')] + [x for _i, x in t.get('glance', [])] + [x for _i, x in t.get('steps', [])]
        texts += [x for _i, _w, x in t.get('routes', [])]
        for s in t.get('sections', []):
            if not s.get('id') or not s.get('h2'):
                errors.append(f'{who}: a section needs an id and an h2')
            texts += s.get('paras', []) + s.get('list', []) + s.get('paras_after', []) + [s.get('list_intro', '')]
        used = [i for i, _x in t.get('glance', []) + t.get('steps', [])] + [r[0] for r in t.get('routes', [])] + [t.get('icon')]
        for i in used:
            if i not in icons:
                errors.append(f'{who}: no icon {i} in assets/icons.svg')
        links = []
        for text in texts:
            for _label, target in ymt_build.TOPIC_LINK.findall(text):
                if target.startswith('guide:') and target[6:] not in ymt_build.GUIDES:
                    errors.append(f'{who}: no sister guide {target}')
                elif target.startswith('https://'):
                    links.append(target)
                elif not (target.startswith(('guide:', 'tel:', '#')) or target in ymt_build.SISTER_PAGES) and not (
                        target.startswith('help/') and target[5:-5] in slugs) and not (ROOT / target).is_file():
                    errors.append(f'{who}: no page {target}')
        for c in t.get('cards', []):
            if 'use' in c:
                if c['use'] not in national:
                    errors.append(f"{who}: no national listing {c['use']}")
                continue
            for key in ('id', 'name', 'org', 'what', 'how', 'sources'):
                if not c.get(key):
                    errors.append(f"{who} card {c.get('id', '?')}: missing {key}")
            if not c.get('url') and not c.get('phone'):
                errors.append(f"{who} card {c.get('id', '?')}: needs a website or a phone number")
            if c.get('phone') and not lib.PHONE.match(c['phone']):
                errors.append(f"{who} card {c.get('id')}: phone must be NNN-NNN-NNNN")
            links += ([c['url']] if c.get('url') else []) + c.get('sources', [])
        for u in links + sources:
            check_url(who, u, errors)
            if urlparse(u).hostname not in TOPIC_HOSTS:
                errors.append(f'{who}: {u} is not an agency\'s own website')
        for u in links:
            if u not in sources:
                errors.append(f'{who}: {u} is linked but not listed under the page\'s sources')
        for r in t.get('related', []):
            if r not in slugs or r == t.get('slug'):
                errors.append(f'{who}: related guide {r} does not exist')
    for sid, guides in ymt_build.TOPIC_NOTES.items():
        for g in guides:
            if g not in slugs:
                errors.append(f'TOPIC_NOTES {sid}: no guide {g}')


# The Spanish guides may also link to the agencies' own Spanish sites.
TOPIC_HOSTS_ES = TOPIC_HOSTS | {'www.cuidadodesalud.gov', 'espanol.insurekidsnow.gov', 'headstart.gov'}
FIGURE = re.compile(r'\$[\d,]+|\b\d[\d,]*(?= por ciento| percent)|\b(?:19|20)\d\d\b')
TOPIC_ES_KEYS = ('slug', 'nav', 'h1', 'title', 'desc', 'lede', 'glance', 'sections', 'steps_h2', 'steps', 'routes', 'sources')


def check_postpartum(data, errors):
    """Problems with data/ymt/postpartum.json: a state that is not one of the 50 and D.C., a length that is not a whole
    number of months or days, a source that is not an agency page listed under the guide's own sources."""
    from urllib.parse import urlparse
    pp = data.get('postpartum') or {}
    if not pp.get('states'):
        return
    try:
        if date.fromisoformat(pp.get('checked_on', '')) > date.today():
            errors.append('postpartum: checked_on is in the future')
    except ValueError:
        errors.append('postpartum: checked_on is YYYY-MM-DD')
    guide = next((t for t in data['topics']['topics'] if t['slug'] == 'pregnancy-coverage'), None)
    listed = {u for u, _label in guide['sources']} if guide else set()
    if guide and not any(s.get('table') == 'postpartum' for s in guide['sections']):
        errors.append('postpartum: help/pregnancy-coverage has no section with "table": "postpartum"')
    for key, src in pp.get('sources', {}).items():
        u = src.get('url', '')
        check_url(f'postpartum source {key}', u, errors)
        if urlparse(u).hostname not in TOPIC_HOSTS:
            errors.append(f"postpartum source {key}: {u} is not an agency's own website")
        if u not in listed:
            errors.append(f'postpartum source {key}: {u} is not listed under the pregnancy-coverage guide\'s sources')
        if not src.get('name') or not src.get('name_es'):
            errors.append(f'postpartum source {key}: missing name or name_es')
    codes = {s['abbr'] for s in data['states']}
    for st, e in pp['states'].items():
        who = f'postpartum {st}'
        if st not in codes:
            errors.append(f'{who}: not a state code')
        if e.get('source') not in pp.get('sources', {}):
            errors.append(f'{who}: no source {e.get("source")}')
        lengths = [k for k in ('months', 'days') if k in e]
        if len(lengths) != 1 or not isinstance(e[lengths[0]], int) or e[lengths[0]] < 1:
            errors.append(f'{who}: give months or days, one whole number')


# Help paying for child care (data/ymt/childcare.json): an agency page must be a government site. These are the state
# agencies' own sites that are not on .gov, and the apply portals the agencies' pages send families to.
CC_AGENCY_HOSTS = {'www.fldoe.org',  # Florida Department of Education, Division of Early Learning
                   'nmececd.org'}  # New Mexico Early Childhood Education and Care Department
CC_APPLY_HOSTS = {'akccis.com',  # Alaska's child care assistance application, linked from health.alaska.gov
                  'family.childcareportals.org',  # Georgia CAPS family portal, linked from georgia.gov
                  'familyservices.floridaearlylearning.com',  # Florida's family portal, linked from fldoe.org
                  'www.getchildcareil.org',  # Illinois CCAP application, linked from idec.illinois.gov
                  'www.okdhslive.org',  # Oklahoma Human Services' application site, linked from oklahoma.gov
                  'www.washingtonconnection.org'}  # Washington's benefits application, linked from dcyf.wa.gov


def gov_host(h):
    return bool(h) and (h.endswith('.gov') or h.endswith('.us') or h in CC_AGENCY_HOSTS)


def check_childcare(data, errors):
    """Problems with data/ymt/childcare.json: a state that is not one of the 50 and D.C., a page that is not a government
    site, a phone that is not NNN-NNN-NNNN, an income line with no Spanish, a guide with no list of every state."""
    from urllib.parse import urlparse
    cc = data.get('childcare') or {}
    if not cc.get('states'):
        return
    try:
        if date.fromisoformat(cc.get('checked_on', '')) > date.today():
            errors.append('childcare: checked_on is in the future')
    except ValueError:
        errors.append('childcare: checked_on is YYYY-MM-DD')
    if urlparse(cc.get('acf_source', '')).hostname not in TOPIC_HOSTS:
        errors.append('childcare: acf_source is not the federal list of CCDF administrators on acf.gov')
    guide = next((t for t in data['topics']['topics'] if t['slug'] == 'child-care-help'), None)
    if guide and not any(s.get('table') == 'childcare' for s in guide['sections']):
        errors.append('childcare: help/child-care-help has no section with "table": "childcare"')
    codes = {s['abbr'] for s in data['states']}
    for st, e in cc['states'].items():
        who = f'childcare {st}'
        if st not in codes:
            errors.append(f'{who}: not a state code')
        for key in ('program', 'agency', 'acf'):
            if not e.get(key):
                errors.append(f'{who}: missing {key}')
        if not e.get('page') and not e.get('phone'):
            errors.append(f'{who}: needs the agency page or a phone number')
        for u in [e.get('page')] + e.get('sources', []):
            if u is None:
                continue
            check_url(who, u, errors)
            if not gov_host(urlparse(u).hostname):
                errors.append(f'{who}: {u} is not a government site')
        if e.get('apply_url'):
            check_url(who, e['apply_url'], errors)
            h = urlparse(e['apply_url']).hostname
            if not (gov_host(h) or h in CC_APPLY_HOSTS):
                errors.append(f"{who}: {e['apply_url']} is neither a government site nor a known state apply portal")
            if not e.get('apply_label'):
                errors.append(f'{who}: apply_url needs an apply_label')
        if e.get('phone') and not lib.PHONE.match(e['phone']):
            errors.append(f'{who}: phone must be NNN-NNN-NNNN')
        for key in ('income', 'note'):
            if bool(e.get(key)) != bool(e.get(key + '_es')):
                errors.append(f'{who}: {key} and {key}_es go together')


# Cash help for families (data/ymt/tanf.json): every field comes from ACF's list of state and tribal TANF programs.
def check_tanf(data, errors):
    """Problems with data/ymt/tanf.json: a state that is not one of the 50 and D.C., a missing program, agency or link,
    a phone that is not NNN-NNN-NNNN, a source that is not on acf.gov, a guide without the two lists."""
    from urllib.parse import urlparse
    t = data.get('tanf') or {}
    if not t.get('states'):
        return
    for key in ('checked_on', 'acf_updated'):
        try:
            if date.fromisoformat(t.get(key, '')) > date.today():
                errors.append(f'tanf: {key} is in the future')
        except ValueError:
            errors.append(f'tanf: {key} is YYYY-MM-DD')
    for key in ('acf_source', 'overview_source'):
        if urlparse(t.get(key, '')).hostname != 'acf.gov':
            errors.append(f'tanf: {key} is not on acf.gov')
    guide = next((g for g in data['topics']['topics'] if g['slug'] == 'cash-help'), None)
    if guide and {s.get('table') for s in guide['sections']} < {'tanf', 'tanf_tribal'}:
        errors.append('tanf: help/cash-help needs sections with "table": "tanf" and "table": "tanf_tribal"')
    codes = {s['abbr'] for s in data['states']}
    for st, e in t['states'].items():
        who = f'tanf {st}'
        if st not in codes:
            errors.append(f'{who}: not a state code')
        for key in ('program', 'agency', 'agency_url', 'program_url'):
            if not e.get(key):
                errors.append(f'{who}: missing {key}')
        for key in ('agency_url', 'program_url', 'benefits_url', 'offices_url', 'program2_url', 'apply_url'):
            u = e.get(key)
            if u and urlparse(u).scheme not in ('http', 'https'):
                errors.append(f'{who}: {key} is not a web address')
        if not (lib.https(e.get('program_url')) or lib.https(e.get('agency_url'))):
            errors.append(f'{who}: neither the program page nor the agency site is https, so the card has no link')
        for key in ('phone', 'phone2', 'tty'):
            if e.get(key) and not lib.PHONE.match(e[key]):
                errors.append(f'{who}: {key} must be NNN-NNN-NNNN')
        if bool(e.get('benefits_url')) != bool(e.get('benefits_label')):
            errors.append(f'{who}: benefits_url and benefits_label go together')
        for tr in e.get('tribal', []):
            if not tr.get('name') or not tr.get('url'):
                errors.append(f'{who}: a tribal program needs its name and site')
            for pair in tr.get('programs', []):
                if len(pair) != 2 or not pair[0] or urlparse(pair[1]).scheme not in ('http', 'https'):
                    errors.append(f'{who}: tribal program link is [label, address]')


# Heating help (data/ymt/liheap.json): every field comes from ACF's LIHEAP state and territory contact listing.
def check_liheap(data, errors):
    """Problems with data/ymt/liheap.json: a state that is not one of the 50 and D.C., no agency, no way to reach the
    office, a phone that is not NNN-NNN-NNNN (or 211), a source that is not on acf.gov, a staff name or staff email."""
    from urllib.parse import urlparse
    h = data.get('liheap') or {}
    if not h.get('states'):
        return
    for key in ('checked_on', 'acf_updated'):
        try:
            if date.fromisoformat(h.get(key, '')) > date.today():
                errors.append(f'liheap: {key} is in the future')
        except ValueError:
            errors.append(f'liheap: {key} is YYYY-MM-DD')
    if urlparse(h.get('acf_source', '')).hostname != 'acf.gov':
        errors.append('liheap: acf_source is not on acf.gov')
    codes = {s['abbr'] for s in data['states']}
    for st, e in h['states'].items():
        who = f'liheap {st}'
        if st not in codes:
            errors.append(f'{who}: not a state code')
        if not e.get('agency'):
            errors.append(f'{who}: missing agency')
        if not (e.get('public_phone') or e.get('tel')):
            errors.append(f'{who}: needs the public line or the office phone')
        phones = [e.get('public_phone'), e.get('public_phone2'), e.get('tdd')] + list(e.get('tel') or [])
        phones += [n for key in ('county_phones', 'area_phones', 'other_phones') for _, n in e.get(key, [])]
        for p in phones:
            if p and not lib.PHONE.match(p):
                errors.append(f'{who}: {p} must be NNN-NNN-NNNN')
        for key in ('name', 'coordinator', 'staff', 'staff_email'):
            if e.get(key):
                errors.append(f'{who}: staff names and work emails stay out (see "_how")')
        for key in ('web', 'apply_url', 'offices_url', 'public_contact_url'):
            u = e.get(key)
            if u and urlparse(u).scheme not in ('http', 'https'):
                errors.append(f'{who}: {key} is not a web address')


# Paid family leave (data/ymt/paidleave.json): a program page must be a government site, or the Connecticut Paid Leave
# Authority's own site (a state authority whose site is not on .gov).
PL_HOSTS = {'www.ctpaidleave.org'}


# Diabetes camps (data/ymt/diabetes-camps.json): each camp from its own page, the ADA's for an ADA camp.
DC_HOSTS = {'diabetes.org', 'www.ohio.edu', 'campknokoma.com', 'www.bartoncenter.org', 'www.camphendon.org', 'www.campkudzu.org',
            'www.campsweeney.org', 'www.campnejeda.org', 'www.setebaidservices.org', 'www.dyf.org', 'www.floridadiabetescamp.org',
            'www.campsealeharris.org', 'www.hodia.org'}


def check_dcamps(data, errors):
    """Problems with data/ymt/diabetes-camps.json: a state that is not one of the 50 and D.C., a camp page that is not one
    named in DC_HOSTS, a page that is not among the camp's sources, a session kind the build does not know, a date that
    is not YYYY-MM-DD or ends before it starts, a phone that is not NNN-NNN-NNNN, English text with no Spanish."""
    import ymt_build  # noqa: E402
    from urllib.parse import urlparse
    dc = data.get('dcamps') or {}
    if not dc.get('camps'):
        return
    guide = next((t for t in data['topics']['topics'] if t['slug'] == 'diabetes'), None)
    if guide and not any(s.get('table') == 'diabetes_camps' for s in guide['sections']):
        errors.append('diabetes camps: help/diabetes has no section with "table": "diabetes_camps"')
    codes = {s['abbr'] for s in data['states']}
    ids = [c.get('id') for c in dc['camps']]
    if len(set(ids)) != len(ids):
        errors.append('diabetes camps: duplicate id')
    for c in dc['camps']:
        who = f"diabetes camp {c.get('id', '?')}"
        for key in ('id', 'name', 'org', 'state', 'url', 'sources', 'checked_on'):
            if not c.get(key):
                errors.append(f'{who}: missing {key}')
        if c.get('state') not in codes:
            errors.append(f'{who}: not a state code')
        try:
            if date.fromisoformat(c.get('checked_on', '')) > date.today():
                errors.append(f'{who}: checked_on is in the future')
        except ValueError:
            errors.append(f'{who}: checked_on is YYYY-MM-DD')
        if c.get('url') not in c.get('sources', []):
            errors.append(f'{who}: url is not among its sources')
        for u in c.get('sources', []):
            check_url(who, u, errors)
            if urlparse(u).hostname not in DC_HOSTS:
                errors.append(f"{who}: {u} is not the ADA's or the camp's own page (DC_HOSTS)")
        for k in ('phone', 'phone2'):
            if c.get(k) and not lib.PHONE.match(c[k]):
                errors.append(f'{who}: {k} must be NNN-NNN-NNNN')
        for k in ('note', 'programs'):
            if bool(c.get(k)) != bool(c.get(k + '_es')):
                errors.append(f'{who}: {k} and {k}_es go together')
        if not c.get('sessions') and not c.get('programs'):
            errors.append(f'{who}: needs sessions or programs')
        for x in c.get('sessions', []):
            if x.get('label'):
                if not x.get('label_es'):
                    errors.append(f'{who}: label and label_es go together')
            elif x.get('kind') not in ymt_build.DC_KINDS:
                errors.append(f"{who}: no session kind {x.get('kind')!r}")
            if bool(x.get('where')) != bool(x.get('where_es')):
                errors.append(f'{who}: where and where_es go together')
            for k in ('start', 'end'):
                if k in x and not lib.ISO_DAY.match(str(x[k])):
                    errors.append(f'{who}: {k} is YYYY-MM-DD')
            if x.get('end') and x.get('start', '') > x['end']:
                errors.append(f'{who}: a session ends before it starts')
            if 'end' in x and 'start' not in x:
                errors.append(f'{who}: a session with an end needs a start')


def check_paidleave(data, errors):
    """Problems with data/ymt/paidleave.json: a state that is not one of the 50 and D.C., a page that is not the
    program's own government site, weeks that are not a whole number, a note with no Spanish."""
    from urllib.parse import urlparse
    pl = data.get('paidleave') or {}
    if not pl.get('states'):
        return
    try:
        if date.fromisoformat(pl.get('checked_on', '')) > date.today():
            errors.append('paidleave: checked_on is in the future')
    except ValueError:
        errors.append('paidleave: checked_on is YYYY-MM-DD')
    guide = next((t for t in data['topics']['topics'] if t['slug'] == 'leave-at-work'), None)
    if guide and not any(s.get('table') == 'paidleave' for s in guide['sections']):
        errors.append('paidleave: help/leave-at-work has no section with "table": "paidleave"')
    if guide and pl.get('dol_source') not in [u for u, _l in guide['sources']]:
        errors.append("paidleave: dol_source is not listed under the leave-at-work guide's sources")
    codes = {s['abbr'] for s in data['states']}
    for st, e in pl['states'].items():
        who = f'paidleave {st}'
        if st not in codes:
            errors.append(f'{who}: not a state code')
        for key in ('program', 'agency', 'page', 'note', 'note_es'):
            if not e.get(key):
                errors.append(f'{who}: missing {key}')
        if not isinstance(e.get('weeks'), int) or not 1 <= e['weeks'] <= 52:
            errors.append(f'{who}: weeks is a whole number of weeks')
        for u in [e.get('page', '')] + e.get('sources', []):
            check_url(who, u, errors)
            h = urlparse(u).hostname or ''
            if not (h.endswith('.gov') or h in PL_HOSTS):
                errors.append(f'{who}: {u} is not the program\'s own government site')
        if e.get('phone') and not lib.PHONE.match(e['phone']):
            errors.append(f'{who}: phone must be NNN-NNN-NNNN')
        if bool(e.get('starts')) != bool(e.get('starts_es')):
            errors.append(f'{who}: starts and starts_es go together')


# Health coverage for kids (data/ymt/chip.json): a state's page must be a government site, or one of these state program
# sites that are not on .gov, or an apply portal a state's page sends families to.
CHIP_HOSTS = {'www.floridakidcare.org',  # Florida KidCare, run by Florida Healthy Kids Corporation for the state
              'portal.floridakidcare.org',  # Florida KidCare's application, linked from floridakidcare.org
              'www.accesshealthct.com',  # Connecticut's marketplace and HUSKY application, linked from portal.ct.gov
              'www.yourtexasbenefits.com',  # Texas HHSC's application site, linked from hhs.texas.gov
              'alaskaconnect.ilinx.com',  # Alaska's online application, linked from health.alaska.gov
              'www.mnsure.org'}  # MNsure, Minnesota's state health insurance marketplace, where Medical Assistance is applied for


def check_chip(data, errors):
    """Problems with data/ymt/chip.json: a state that is not one of the 50 and D.C., a page that is not a government
    site, a phone that is not NNN-NNN-NNNN, an income line or note with no Spanish, a state both listed and missing,
    a guide with no list of every state."""
    from urllib.parse import urlparse
    c = data.get('chip') or {}
    if not c.get('states'):
        return
    try:
        if date.fromisoformat(c.get('checked_on', '')) > date.today():
            errors.append('chip: checked_on is in the future')
    except ValueError:
        errors.append('chip: checked_on is YYYY-MM-DD')
    guide = next((t for t in data['topics']['topics'] if t['slug'] == 'kids-health-coverage'), None)
    if guide and not any(s.get('table') == 'chip' for s in guide['sections']):
        errors.append('chip: help/kids-health-coverage has no section with "table": "chip"')
    if guide and c.get('federal_source') not in [u for u, _l in guide['sources']]:
        errors.append("chip: federal_source is not listed under the kids-health-coverage guide's sources")
    codes = {s['abbr'] for s in data['states']}
    for st in c.get('missing', {}):
        if st in c['states']:
            errors.append(f'chip {st}: both listed and missing')
        if st not in codes:
            errors.append(f'chip missing {st}: not a state code')
    for st, e in c['states'].items():
        who = f'chip {st}'
        if st not in codes:
            errors.append(f'{who}: not a state code')
        for key in ('program', 'agency', 'page'):
            if not e.get(key):
                errors.append(f'{who}: missing {key}')
        for u in [e.get('page')] + e.get('sources', []):
            if not u:
                continue
            check_url(who, u, errors)
            h = urlparse(u).hostname or ''
            if not (h.endswith('.gov') or h.endswith('.us') or h in CHIP_HOSTS):
                errors.append(f'{who}: {u} is not a government site')
        if e.get('apply_url'):
            check_url(who, e['apply_url'], errors)
            h = urlparse(e['apply_url']).hostname or ''
            if not (h.endswith('.gov') or h.endswith('.us') or h in CHIP_HOSTS):
                errors.append(f"{who}: {e['apply_url']} is neither a government site nor a known state apply portal")
            if not e.get('apply_label'):
                errors.append(f'{who}: apply_url needs an apply_label')
        if e.get('phone') and not lib.PHONE.match(e['phone']):
            errors.append(f'{who}: phone must be NNN-NNN-NNNN')
        for key in ('income', 'note'):
            if bool(e.get(key)) != bool(e.get(key + '_es')):
                errors.append(f'{who}: {key} and {key}_es go together')


def topic_words(t):
    """Every sentence of a guide, English or Spanish, as a list."""
    texts = [t.get('lede', '')] + [x if isinstance(x, str) else x[-1] for x in t.get('glance', []) + t.get('steps', [])]
    texts += [r[-1] for r in t.get('routes', [])]
    for s in t.get('sections', []):
        texts += s.get('paras', []) + s.get('list', []) + s.get('paras_after', []) + [s.get('list_intro', '')]
    return texts


def figures(text):
    return sorted(set(FIGURE.findall(re.sub(r'\(tel:[^)]*\)', '', text))))


def check_topics_es(data, errors):
    """Problems with data/ymt/topics-es.json: a guide with no Spanish twin, a part that does not match its English
    guide, a figure the English guide does not give, an outside link that is not the agency's own page or not among
    the page's sources, and an English source with neither itself nor its Spanish page listed."""
    import ymt_build  # noqa: E402
    from urllib.parse import urlparse
    block = data.get('topics_es', {})
    if not block.get('topics'):
        return
    en = {t['slug']: t for t in data['topics']['topics']}
    es = {t.get('slug'): t for t in block['topics']}
    spanish = block.get('spanish_pages', {})
    listings = block.get('listings', {})
    if block.get('checked_on') != data['topics'].get('checked_on'):
        errors.append('topics-es: checked_on differs from topics.json')
    for u, twin in spanish.items():
        check_url('topics-es spanish_pages', u, errors)
        if urlparse(u).hostname not in TOPIC_HOSTS_ES:
            errors.append(f"topics-es: {u} is not an agency's own website")
    for slug in en:
        if slug not in es:
            errors.append(f'topic {slug}: no Spanish twin in topics-es.json')
    for slug, w in es.items():
        who = f'topic-es {slug}'
        t = en.get(slug)
        if not t:
            errors.append(f'{who}: no English guide with this slug')
            continue
        for key in TOPIC_ES_KEYS:
            if not w.get(key):
                errors.append(f'{who}: missing {key}')
        if not ymt_build.fits(w.get('desc', '')):
            errors.append(f'{who}: desc is too long for a search result (158 characters at most)')
        for key in ('glance', 'steps', 'routes'):
            if len(w.get(key, [])) != len(t.get(key, [])):
                errors.append(f'{who}: {key} has {len(w.get(key, []))} items, the English guide {len(t.get(key, []))}')
        if [s.get('id') for s in w.get('sections', [])] != [s['id'] for s in t['sections']]:
            errors.append(f'{who}: sections differ from the English guide (same ids, same order)')
        for s_en, s_es in zip(t['sections'], w.get('sections', [])):
            for key in ('paras', 'list', 'paras_after', 'list_intro'):
                if bool(s_en.get(key)) != bool(s_es.get(key)) or (
                        isinstance(s_en.get(key), list) and len(s_en[key]) != len(s_es.get(key, []))):
                    errors.append(f'{who} section {s_en["id"]}: {key} does not match the English guide')
        # Figures are never translated from memory: every amount, percentage and year is the English guide's.
        en_figs, es_figs = figures(' '.join(topic_words(t))), figures(' '.join(topic_words(w)))
        if en_figs != es_figs:
            errors.append(f'{who}: figures differ from the English guide: only in English {sorted(set(en_figs) - set(es_figs))}, '
                          f'only in Spanish {sorted(set(es_figs) - set(en_figs))}')
        sources = [u for u, _label in w.get('sources', [])]
        for u in [u for u, _label in t['sources']]:
            if u not in sources and not any(spanish.get(x) == u for x in sources):
                errors.append(f'{who}: English source {u} is listed neither itself nor as its Spanish page')
        links = []
        for text in topic_words(w):
            for _label, target in ymt_build.TOPIC_LINK.findall(text):
                if target.startswith('guide:') and target[6:] not in ymt_build.GUIDES:
                    errors.append(f'{who}: no sister guide {target}')
                elif target.startswith('https://'):
                    links.append(target)
                elif target.startswith('help/'):
                    errors.append(f'{who}: {target} is the English guide; link es/{target}')
                elif not (target.startswith(('guide:', 'tel:', '#')) or target in ymt_build.SISTER_PAGES) and not (
                        target.startswith('es/help/') and target[8:-5] in es) and not (ROOT / target).is_file():
                    errors.append(f'{who}: no page {target}')
        cards = w.get('cards', {})
        for c in t['cards']:
            if 'use' in c:
                if c['use'] not in listings:
                    errors.append(f"{who}: no Spanish words for the listing {c['use']} (topics-es.json listings)")
                continue
            words = cards.get(c['id'])
            if not words:
                errors.append(f"{who}: no Spanish words for the card {c['id']}")
                continue
            for key in ('name', 'org', 'what', 'how'):
                if not words.get(key):
                    errors.append(f"{who} card {c['id']}: missing {key}")
            if c.get('phone_label') and not words.get('phone_label'):
                errors.append(f"{who} card {c['id']}: missing phone_label")
            if figures(words.get('what', '')) != figures(c['what']):
                errors.append(f"{who} card {c['id']}: figures differ from the English card")
            url = words.get('url', c.get('url'))
            if url and url != c.get('url') and spanish.get(url) != c.get('url'):
                errors.append(f"{who} card {c['id']}: {url} is neither the English link nor its Spanish page")
            links += ([url] if url else []) + words.get('sources', c['sources']) + [x['url'] for x in words.get('links', [])]
        for u in links + sources:
            check_url(who, u, errors)
            if urlparse(u).hostname not in TOPIC_HOSTS_ES:
                errors.append(f"{who}: {u} is not an agency's own website")
        for u in links:
            if u not in sources:
                errors.append(f"{who}: {u} is linked but not listed under the page's sources")
    national = {r['id']: r for r in data['resources']}
    for rid, words in listings.items():
        r = national.get(rid)
        if not r:
            errors.append(f'topics-es listing {rid}: no national listing with this id')
            continue
        for key in ('name', 'org', 'what', 'how'):
            if not words.get(key):
                errors.append(f'topics-es listing {rid}: missing {key}')
        if r.get('phone_label') and not words.get('phone_label'):
            errors.append(f'topics-es listing {rid}: missing phone_label')
        for u in [words['url']] if words.get('url') else []:
            if spanish.get(u) != r.get('url'):
                errors.append(f'topics-es listing {rid}: {u} is not the Spanish page of {r.get("url")}')
        for u in words.get('sources', []):
            if spanish.get(u) not in r['sources']:
                errors.append(f'topics-es listing {rid}: source {u} is not the Spanish page of one of its sources')
        for link in words.get('links', []):
            if link['url'] not in [x['url'] for x in r.get('links', [])] + list(spanish):
                errors.append(f"topics-es listing {rid}: {link['url']} is neither its own link nor a checked Spanish page")


def main():
    data = lib.load()
    errors, seen = [], set()
    sections = {s['id'] for s in data['sections']}
    site = data['site']
    for key in ('name', 'domain', 'founder', 'corrections_email', 'reviewed_on', 'ohio_path', 'ohio_yoga_path'):
        if not site.get(key):
            errors.append(f'site: missing {key}')
    for key in ('ohio_path', 'ohio_yoga_path'):
        if site.get(key) and not (ROOT / site[key]).is_file():
            errors.append(f'site: {key} {site[key]} does not exist')

    states = data['states']
    if len(states) != 51:
        errors.append(f'expected 50 states plus DC, found {len(states)}')
    abbrs = [s['abbr'] for s in states]
    slugs = [s['slug'] for s in states]
    if len(set(abbrs)) != len(abbrs) or len(set(slugs)) != len(slugs):
        errors.append('states: duplicate abbr or slug')
    for s in states:
        for k in ('early_intervention', 'parent_center', 'protection_advocacy'):
            e = s.get(k)
            if e:
                if e.get('url'):
                    check_url(f"{s['abbr']}.{k}", e.get('url'), errors)
                elif not e.get('phone'):
                    errors.append(f"{s['abbr']}.{k}: needs a website or a phone number")
                if e.get('phone') and not lib.PHONE.match(e['phone']):
                    errors.append(f"{s['abbr']}.{k}: bad phone {e['phone']}")
        if s.get('local_site'):
            path = s['local_site'].get('path', '')
            if not (ROOT / path).is_file():
                errors.append(f"{s['abbr']}.local_site: {path} does not exist")

    records = lib.all_records(data)
    for r in records:
        rid = r.get('id', '?')
        for key in lib.REQUIRED:
            if not r.get(key):
                errors.append(f'{rid}: missing {key}')
        if rid in seen:
            errors.append(f'{rid}: duplicate id')
        seen.add(rid)
        if r.get('section') not in sections:
            errors.append(f'{rid}: unknown section {r.get("section")}')
        for a in r.get('also', []):
            if a not in sections:
                errors.append(f'{rid}: unknown also-section {a}')
        if r.get('phone') and not lib.PHONE.match(r['phone']):
            errors.append(f'{rid}: phone must be NNN or NNN-NNN-NNNN')
        if r.get('urgent') and not r.get('phone'):
            errors.append(f'{rid}: urgent listings need a phone number')
        if r.get('url'):
            check_url(rid, r.get('url'), errors)
        elif not r.get('phone'):
            errors.append(f'{rid}: needs a website or a phone number')
        for u in r.get('sources', []):
            check_url(rid, u, errors)
        for link in r.get('links', []):
            check_url(rid, link.get('url'), errors)
            if not link.get('label'):
                errors.append(f'{rid}: link missing label')
        for field in ('name', 'org', 'what', 'how'):
            v = r.get(field, '')
            if '{' in v or '}' in v:
                errors.append(f'{rid}: unfilled placeholder in {field}')
        try:
            d = date.fromisoformat(r.get('reviewed_on', ''))
            if d > date.today():
                errors.append(f'{rid}: reviewed_on is in the future')
        except ValueError:
            errors.append(f'{rid}: bad reviewed_on')
        # closes: the last day to sign up, as the listing itself says it. The page shows "Sign-up closed" after it.
        if 'closes' in r:
            try:
                last = date.fromisoformat(r['closes'])
                written = lib.pretty_date(r['closes'])
                if written not in r.get('how', '') + r.get('what', ''):
                    errors.append(f'{rid}: closes is {r["closes"]} but the listing does not say {written}')
            except (ValueError, TypeError):
                errors.append(f'{rid}: bad closes date')

    # Outside the U.S. (data/ymt/world.json): each listing needs a source, a date, and digits that a phone can dial.
    world = data.get('world', {})
    dial = re.compile(r'^\+?\d{3,15}$')
    emergency_dial = re.compile(r'^\d{2,15}$')  # some countries' police number is two digits (Morocco: 19)
    codes = set()
    for c in world.get('countries', []):
        for key in ('code', 'slug', 'name', 'flag'):
            if not c.get(key):
                errors.append(f'world {c.get("code", "?")}: missing {key}')
        if c.get('code') in codes:
            errors.append(f'world {c["code"]}: duplicate country')
        codes.add(c.get('code'))
        # The language the country page shows the day's affirmation in (en for English only). A language the affirmations
        # are not in yet (data/affirmations-i18n/) keeps the page in English until they are.
        if 'lang' in c and not (isinstance(c['lang'], str) and re.match(r'^[a-z]{2,3}(-[A-Za-z0-9]{2,8})*$', c['lang'])):
            errors.append(f'world {c.get("code")}: lang is a language tag such as en, es or zh-Hant')
        # A country that shares its name with a U.S. state (Georgia) names the state, and its pages link to each other.
        bare = re.sub(r'\s*\(.*\)$', '', c.get('name', ''))
        if bare in {s['name'] for s in states} and ('us_state' not in c or bare == c.get('name')):
            errors.append(f'world {c.get("code")}: {bare} is also a U.S. state: name it "{bare} (the country)" and set us_state')
        if 'us_state' in c and c['us_state'] not in {s['abbr'] for s in states}:
            errors.append(f'world {c.get("code")}: us_state is the two letters of a U.S. state')
        if 'us_state' in c and c.get('slug') in {s['slug'] for s in states}:
            errors.append(f'world {c.get("code")}: slug {c["slug"]} is also a state\'s slug')
        e = c.get('emergency') or {}
        if not emergency_dial.match(e.get('number', '')) or not e.get('label'):
            errors.append(f'world {c.get("code")}: emergency needs a number and a label')
        check_url(f'world {c.get("code")} emergency', e.get('source'), errors)
    listings = list(world.get('worldwide', [])) + [dict(r, scope=c['code']) for c in world.get('countries', []) for r in c['resources']]
    for r in listings:
        rid = r.get('id', '?')
        for key in lib.REQUIRED:
            if not r.get(key):
                errors.append(f'{rid}: missing {key}')
        if rid in seen:
            errors.append(f'{rid}: duplicate id')
        seen.add(rid)
        if r.get('section') not in sections or any(a not in sections for a in r.get('also', [])):
            errors.append(f'{rid}: unknown section')
        if r.get('phone') and not dial.match(r.get('dial', '')):
            errors.append(f'{rid}: a phone number needs "dial", the digits to call')
        if r.get('urgent') and not r.get('phone'):
            errors.append(f'{rid}: urgent listings need a phone number')
        if not r.get('url') and not r.get('phone'):
            errors.append(f'{rid}: needs a website or a phone number')
        for u in [r.get('url')] * bool(r.get('url')) + r.get('sources', []):
            check_url(rid, u, errors)
        try:
            if date.fromisoformat(r.get('reviewed_on', '')) > date.today():
                errors.append(f'{rid}: reviewed_on is in the future')
        except ValueError:
            errors.append(f'{rid}: bad reviewed_on')
    errors += [f'data/ads.json: {e}' for e in ads.check(data['ads'])]
    errors += ads.check_client(data.get('adsense_client', ''))
    on = ads.today()
    for ad in data['ads']:
        if isinstance(ad, dict) and ad.get('end') and str(ad['end']) < on:
            print(f"note: the ad for {ad.get('sponsor')} ended on {ad['end']}; take it out of data/ads.json")

    # Help for moms and babies: the mined table, its county index and its source registry (scripts/local_help.py).
    import local_help  # noqa: E402
    errors += [f'local help: {e}' for e in local_help.check()]

    # The plain guides to programs (data/ymt/topics.json).
    check_topics(data, errors)
    # The same guides in Spanish (data/ymt/topics-es.json).
    check_topics_es(data, errors)
    # Medicaid after pregnancy, by state (data/ymt/postpartum.json).
    check_postpartum(data, errors)
    check_childcare(data, errors)
    check_tanf(data, errors)
    check_liheap(data, errors)
    check_paidleave(data, errors)
    check_dcamps(data, errors)
    check_chip(data, errors)

    # Highlighted local nonprofits (data/featured-nonprofits.json).
    errors += lib.check_featured(data['featured'], data['counties'])

    if errors:
        print('\n'.join(errors))
        sys.exit(1)
    print(f'OK: {len(records)} listings ({len(data["resources"])} national, '
          f'{len(records) - len(data["resources"])} state) in {len(sections)} sections, {len(states)} states')


if __name__ == '__main__':
    main()
