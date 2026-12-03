#!/usr/bin/env python3
"""Build the Latino and Hispanic, and the Asian American and Pacific Islander, sections from published lists.

Nothing here is typed in by hand except the short list of national groups in data/ymt/communities.json, and each of
those is kept only when its own website loads and names it. Everything else comes from public federal files:

    IRS Exempt Organizations Business Master File   every tax-exempt group, by state: name, city, kind of work (NTEE)
    IRS Form 990-N (e-Postcard) bulk file           the website small groups give the IRS each year
    IRS Form 990 and 990-EZ e-file returns          the website and phone number larger groups give the IRS
    NCES IPEDS directory and fall enrollment        colleges, and the share of their undergraduates by race

A group is listed when its name says it is a Latino or Hispanic group (or an Asian American, Pacific Islander or
Native Hawaiian group), it is a public charity, civic group or business league in good standing, it has filed with
the IRS since 2022, it is not a congregation, and either its website loads or it gave the IRS a phone number.
Colleges are listed when at least a quarter of their undergraduates are Hispanic or Latino (the share the federal
government uses for Hispanic-Serving Institutions), or at least one in ten is Asian American, Native Hawaiian or
Pacific Islander (the share it uses for AANAPISIs). The pages say "share of students", not that a college holds
either federal designation, because the designation takes an application this build cannot see.

    python3 scripts/communities.py SRC            download what is missing into SRC, then build
    python3 scripts/communities.py SRC --recheck  check every website again, not only new ones

SRC holds the raw files (about 700 MB; not kept in the repo). The build writes data/ymt/communities/latino.json and
aapi.json, and keeps the website answers in data/community-links.json (ok and refused are shown, as on the county
pages). Run it in GitHub Actions (.github/workflows/communities-refresh.yml); it needs irs.gov and nces.ed.gov.
"""
import argparse
import csv
import io
import json
import re
import struct
import sys
import time
import urllib.error
import urllib.request
import zipfile
import zlib
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from county_data import clean_url, phone10, smart_title, zip5  # noqa: E402
from us_geo import STATE_FIPS  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
CURATED = ROOT / 'data' / 'ymt' / 'communities.json'
OUT = ROOT / 'data' / 'ymt' / 'communities'
LEDGER = ROOT / 'data' / 'community-links.json'
SHOWN = ('ok', 'refused')
UA = 'YogaMomTalk community data build (+https://www.yogamomtalk.com/about.html)'
csv.field_size_limit(10 ** 8)

BMF = 'https://www.irs.gov/pub/irs-soi/eo_{st}.csv'
BMF_PAGE = 'https://www.irs.gov/charities-non-profits/exempt-organizations-business-master-file-extract-eo-bmf'
EPOSTCARD = 'https://apps.irs.gov/pub/epostcard/data-download-epostcard.zip'
EPOSTCARD_PAGE = 'https://www.irs.gov/charities-non-profits/tax-exempt-organization-search-bulk-data-downloads'
XML_DIR = 'https://apps.irs.gov/pub/epostcard/990/xml/{year}/'
IPEDS = 'https://nces.ed.gov/ipeds/datacenter/data/{name}.zip'
IPEDS_PAGE = 'https://nces.ed.gov/ipeds/datacenter/DataFiles.aspx'

# ------------------------------------------------------------------ who a group is for, from its name
LATINO = re.compile(
    r"\b(hispan(ic|ics|o|a|os|as)|latin[oaex]s?|latinx|latin americ(a|an|ans)|latinoameric\w*|chican[oa]s?|"
    r"mexican[oa]?s?|mexican[- ]american|puerto ric(o|an|ans)|boricua|nuyorican|dominican[oa]?s?|"
    r"salvador(an|eno|ena|enos|anos)|el salvador|guatemal(a|an|teco|tecos|ans)|hondur(as|an|eno|enos|ans)|"
    r"nicaragu(a|an|ans|ense)|colombi(a|an|ans|ano|anos)|venezuel(a|an|ans|ano|anos)|cuban[oa]?s?|"
    r"peruvian[s]?|ecuador(ian|ians|eno|enos)?|argentin(a|e|ian|ians|o|os)|chilean[s]?|bolivi(a|an|ans|ano)|"
    r"paragua(y|yan|yans)|urugua(y|yan|yans)|costa ric(a|an|ans)|panamanian[s]?|brazilian[s]?|"
    r"la raza|barrio|little havana|little village|mestiz[oa]s?|campesin[oa]s?|"
    r"mujeres latinas|familias latinas|hispano[- ]americ\w*)\b", re.I)
# Two of these Spanish words in one name: "Casa de Esperanza", "Centro de la Familia", "Proyecto Vida".
SPANISH = {'centro', 'casa', 'familia', 'familias', 'comunidad', 'comunidades', 'mujeres', 'ninos', 'salud', 'unidos',
           'unidas', 'esperanza', 'juntos', 'nuestra', 'nuestro', 'nuestras', 'nuestros', 'voz', 'puente', 'raices',
           'gente', 'servicios', 'ayuda', 'educacion', 'proyecto', 'alianza', 'fundacion', 'clinica', 'accion', 'causa',
           'derechos', 'trabajadores', 'campesinos', 'migrante', 'migrantes', 'inmigrantes', 'jovenes', 'futuro', 'vida',
           'cultura', 'hermanas', 'hermanos', 'padres', 'madres', 'escuelita', 'apoyo', 'nueva', 'nuevo', 'sociedad'}
AAPI = re.compile(
    r"\b(asian|asians|asian[- ]americ\w*|pacific islanders?|pacific island(s)?|asian pacific|asia pacific|"
    r"pan[- ]asian|aapi|apia|aanhpi|chinese|taiwanese|hong kong|korean|koreans|japanese|nikkei|"
    r"filipin[oa]s?|filipino[- ]americ\w*|philippines?|pilipin[oa]s?|fil[- ]am|vietnamese|hmong|cambodian[s]?|khmer|"
    r"lao|laotian[s]?|thai|burmese|myanmar|nepali|nepalese|bhutanese|bangladeshi[s]?|bangladesh|pakistani[s]?|"
    r"pakistan|sri lanka(n|ns)?|india|indian[- ]americ\w*|asian indian|indo[- ]americ\w*|south asian|desi|"
    r"gujarati|punjabi|tamil|telugu|malayal(ee|ees|i)|kannada|marathi|bengali|sindhi|odia|konkani|sikh|"
    r"indonesian|indonesia|malaysian|malaysia|singapore(an)?|mongolian|tibetan|uyghur|uighur|"
    r"samoan[s]?|samoa|tongan[s]?|tonga|fijian[s]?|fiji|marshallese|marshall islands|micronesian[s]?|micronesia|"
    r"chamorro|chamoru|guamanian|palauan|chuukese|native hawaiians?|hawaiian civic|kanaka maoli|halau|polynesian|"
    r"okinawan|east asian|southeast asian|chinatown|koreatown|japantown|nihonmachi|little saigon|little tokyo|"
    r"little manila|manilatown|little india|thai town)\b", re.I)
# Names those words also turn up in that are not what the section is for.
NOT_LATINO = re.compile(
    r"\bdominican (sisters|friars|fathers|brothers|order|province|priory|nuns|monaster\w*|laity|college|university|"
    r"academy|high school|school|congregation|community of|retreat|sisters)\b|\bsisters? of\b|"
    r"\bdominicans of\b|\bital(y|ian[oa]?s?)\b|\bdella\b|"
    r"\bbrazilian (jiu|jiu-jitsu|bjj)|\bjiu[- ]?jitsu\b|\bpanama city\b|\bbarrio (logan )?brewing\b", re.I)
NOT_AAPI = re.compile(
    r"\bvietnam (veterans|vets|era|memorial|war)\b|\bkorean war\b|\bchina paint|\bfine china\b|\bchinese crested\b|"
    r"\bjapanese chin\b|\btibetan (terrier|spaniel|mastiff)|\bkarate\b|\bkung fu\b|\btae ?kwon ?do\b|\btaekwondo\b|"
    r"\bjudo\b|\baikido\b|\bkendo\b|\bjiu[- ]?jitsu\b|\bkick ?boxing\b|\bmuay thai\b|\bwushu\b|\bhapkido\b|"
    r"\btang soo do\b|\bmartial arts?\b|\bindiana\b|\bindian (river|lake|hills?|creek|trails?|guides?|princess|"
    r"motorcycles?|springs?|head|harbor|valley|rocks?|wells|land|mound|ridge)\b|\bamerican indian\b|"
    r"\bjapanese (beetle|maple)\b|\bthai (restaurant|kitchen)\b|\bsamoa (joe)\b", re.I)
# Groups whose names say their work is in another country ("Hope for Honduras", "Teach for Bangladesh", "Friends of
# Fiji"): good work, but not help for a family here. A local "India Association" or "Friends of Tibetan Culture" stays.
_LAND = (r"mexico|el salvador|guatemala|honduras|nicaragua|colombia|venezuela|cuba|peru|ecuador|argentina|chile|bolivia|"
         r"paraguay|uruguay|costa rica|panama|brazil|latin america|central america|south america|dominican republic|"
         r"china|taiwan|korea|japan|vietnam|philippines|cambodia|laos|thailand|burma|myanmar|nepal|bhutan|bangladesh|"
         r"pakistan|sri lanka|india|indonesia|malaysia|singapore|mongolia|tibet|samoa|tonga|fiji|micronesia|"
         r"marshall islands|palau|asia|hong kong")
_PEOPLE = (r"mexican|salvadoran|guatemalan|honduran|nicaraguan|colombian|venezuelan|cuban|peruvian|ecuadorian|argentine|"
           r"argentinian|chilean|bolivian|paraguayan|uruguayan|costa rican|panamanian|brazilian|dominican|chinese|"
           r"taiwanese|korean|japanese|vietnamese|filipino|cambodian|laotian|thai|burmese|nepali|nepalese|bhutanese|"
           r"bangladeshi|pakistani|sri lankan|indian|indonesian|malaysian|mongolian|tibetan|samoan|tongan|fijian")
ABROAD = re.compile(
    rf"\b(in|for|to|into)\s+(the\s+)?(rural\s+|northern\s+|southern\s+)?({_LAND})\b"
    rf"|\b({_LAND})\s+(relief|missions?|orphan\w*|aid|outreach|projects?|children|kids|villages?|water|medical mission|clinics?)\b"
    rf"|\b(hope for|help(ing)? (the )?|aid (to|for)|relief for|support for|schools for|water for|bridges? to)\s*(the\s+)?({_LAND}|{_PEOPLE})\b"
    rf"|\b(of|for)\s+({_PEOPLE})\s+(children|orphans|kids|villages?|girls|daughters)\b"
    rf"|\b(us|u\.s\.|usa|america|american|united states)[- ]+({_LAND})\s+(friendship|partnership|business council|relations|"
    rf"alliance|exchange|society|foundation|council)\b|\bpartners of the americas\b", re.I)
FRIENDS_ABROAD = re.compile(rf"\bfriends of (the )?({_LAND})\b", re.I)
LOCAL_WORDS = re.compile(r"\b(association|club|community|center|centre)\b", re.I)
# A country's name with nothing that says the group meets here ("Light of Honduras", "Smile Bangladesh", "Cambodian
# Kids Foundation") is work abroad too; a "Casa Argentina de Houston", "Bangladesh Mela" or "Dances of India" stays.
_STATES = (r"alabama|alaska|arizona|arkansas|california|colorado|connecticut|delaware|florida|georgia|hawaii|idaho|"
           r"illinois|indiana|iowa|kansas|kentucky|louisiana|maine|maryland|massachusetts|michigan|minnesota|mississippi|"
           r"missouri|montana|nebraska|nevada|new hampshire|new jersey|new mexico|new york|north carolina|north dakota|"
           r"ohio|oklahoma|oregon|pennsylvania|rhode island|south carolina|south dakota|tennessee|texas|utah|vermont|"
           r"virginia|washington|west virginia|wisconsin|wyoming|nueva york|nuevo mexico")
LAND_ONLY = re.compile(rf"(?<!new )(?<!nuevo )\b({_LAND})\b|\b({_PEOPLE})\s+(kids|children|orphans)\b", re.I)
HERE_WORDS = re.compile(
    rf"\b(associations?|asociacion|club|clubs|community|communities|comunidad|center|centre|centro|casa|society|council|"
    rf"chamber|schools?|escuela|academy|festival|mela|parade|fair|americans?|usa|u\.s\.a?|united states|eeuu|language|"
    rf"league|federation|alliance|coalition|sangam|samaj|mandal|alumni|nurses|physicians|professionals?|arts?|cultural|"
    rf"culture|dances?|danza|ballet|folklorico|teatro|theater|theatre|music|forum|gagana|of greater|of metropolitan|"
    rf"of (north|south|east|west|central)\w*|{_STATES})\b", re.I)


def abroad(name):
    return bool(ABROAD.search(name) or (FRIENDS_ABROAD.search(name) and not LOCAL_WORDS.search(name))
                or (LAND_ONLY.search(name) and not HERE_WORDS.search(name)))


# Congregations and religious orders: a family guide lists help and community, not places of worship.
RELIGIOUS = re.compile(
    r"\b(church|churches|iglesias?|ministr(y|ies)|ministerios?|parish(es)?|parroquia|temples?|templo|gurdwara|mosques?|masjid|"
    r"islamic|buddhis[tm]s?|buddha|hindus?|mandir|sangha|dharma|catholics?|baptists?|bautista|methodists?|presbyterians?|"
    r"lutherans?|evangel\w*|pentecost\w*|apostol\w*|christians?|cristian[oa]s?|congregations?|congregacion|missions?|"
    r"mision(es)?|bible|biblia|gospel|worship|seminary|diocese|cathedral|chapel|capilla|asamblea|adventist|"
    r"jehovah|calvary|nazarene|assembly of god|asambleas de dios|monaster\w*|jesus|cristo|christ|god)\b", re.I)

# ------------------------------------------------------------------ what a group does, from its NTEE code
# Four rows on a state page. A group's row comes from the first letter of its NTEE code, with a few named
# exceptions: chambers and business leagues are "business", scholarship funds "youth".
BUCKETS = ('help', 'youth', 'culture', 'business')
BUSINESS = re.compile(r"\b(chamber|business|businesses|entrepreneur\w*|professionals?|bar association|lawyers|attorneys|"
                      r"nurses|physicians|doctors|medical association|engineers|contractors|realtors|accountants|"
                      r"cpas|journalists|executives|merchants|commerce|economic development)\b", re.I)
SCHOLAR = re.compile(r"\b(scholarships?|students?|youth|kids|children|ninos|jovenes|school|schools|escuelita|"
                     r"university|college|alumni|education|educational)\b", re.I)
NTEE_LINE = {
    'A': 'Arts, culture and heritage.', 'B': 'Education.', 'E': 'Health care.', 'F': 'Mental health and counseling.',
    'G': 'Health.', 'I': 'Legal help and safety.', 'J': 'Jobs and job training.', 'K': 'Food.', 'L': 'Housing.',
    'N': 'Sports and recreation.', 'O': 'Youth programs.', 'P': 'Family and community services.',
    'Q': 'Ties abroad and community.', 'R': 'Civil rights and advocacy.', 'S': 'Community building.',
    'T': 'Grants and scholarships.', 'W': 'Civic life.',
}
SKIP_NTEE = set('CDHMUVXY')     # environment, animals, research, public safety, science, religion, mutual benefit


def bucket(name, ntee, subsection):
    major = (ntee or 'Z')[0]
    if BUSINESS.search(name) or subsection == '06' or (ntee or '').startswith(('S41', 'S43', 'S46', 'J')) and BUSINESS.search(name):
        return 'business'
    if major in 'BNO' or (major == 'T' and SCHOLAR.search(name)) or re.search(r'\bscholarships?\b', name, re.I):
        return 'youth'
    if major in 'AQ':
        return 'culture'
    return 'help'


def who_for(name):
    """'latino', 'aapi', both, or neither, from a group's names alone."""
    out = set()
    words = set(re.findall(r'[a-z]+', name.lower()))
    if (LATINO.search(name) or len(words & SPANISH) >= 2) and not NOT_LATINO.search(name):
        out.add('latino')
    if AAPI.search(name) and not NOT_AAPI.search(name):
        out.add('aapi')
    return out


# ------------------------------------------------------------------ downloads
def get(url, timeout=180, headers=None):
    req = urllib.request.Request(url, headers={'User-Agent': UA, **(headers or {})})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read()
        except urllib.error.HTTPError as exc:
            if exc.code in (404, 410) or attempt == 3:
                raise
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            if attempt == 3:
                raise
        time.sleep(5 * (attempt + 1))


def fetch_to(dest, url, member=None):
    if dest.exists() and dest.stat().st_size > 0:
        return True
    print('fetching', url, flush=True)
    try:
        blob = get(url, timeout=600)
    except urllib.error.HTTPError as exc:
        print(f'  not there ({exc.code})', flush=True)
        return False
    if member:
        zf = zipfile.ZipFile(io.BytesIO(blob))
        names = [n for n in zf.namelist() if re.fullmatch(member, n.split('/')[-1], re.I)]
        if not names:
            print('  no member like', member, 'in', zf.namelist()[:10], flush=True)
            return False
        blob = zf.read(sorted(names)[-1])
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(blob)
    return True


def fetch_all(src):
    for st in sorted(STATE_FIPS):
        fetch_to(src / 'bmf' / f'eo_{st.lower()}.csv', BMF.format(st=st.lower()))
    fetch_to(src / 'epostcard.txt', EPOSTCARD, r'.*\.txt')
    this = date.today().year
    for year in range(this - 3, this + 1):
        fetch_to(src / 'xml' / f'index_{year}.csv', XML_DIR.format(year=year) + f'index_{year}.csv')
    for year in range(this - 1, this - 5, -1):     # the newest year with both files
        if (fetch_to(src / 'ipeds' / f'hd{year}.csv', IPEDS.format(name=f'HD{year}'), rf'hd{year}(_rv)?\.csv')
                and fetch_to(src / 'ipeds' / f'ef{year}a.csv', IPEDS.format(name=f'EF{year}A'), rf'ef{year}a(_rv)?\.csv')):
            break


def read_csv(path):
    raw = path.read_bytes()
    for enc in ('utf-8-sig', 'latin-1'):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    return list(csv.DictReader(io.StringIO(text)))


# ------------------------------------------------------------------ the IRS lists
def load_bmf(src):
    """Every group in good standing whose name says who it is for. {ein: row}"""
    out = {}
    seen = Counter()
    for path in sorted((src / 'bmf').glob('eo_*.csv')):
        for r in read_csv(path):
            seen['rows'] += 1
            st = r.get('STATE', '')
            if st not in STATE_FIPS:
                continue
            name, alt = r.get('NAME', '').strip(), (r.get('SORT_NAME') or '').strip()
            both = f'{name} {alt}'
            groups = who_for(both)
            if not groups:
                continue
            seen['named'] += 1
            ntee = (r.get('NTEE_CD') or '').strip().upper()
            if r.get('SUBSECTION') not in ('03', '04', '06') or r.get('STATUS') != '01':
                seen['not a charity, civic group or business league in good standing'] += 1
                continue
            if r.get('FOUNDATION') in ('02', '03', '04'):
                seen['private foundation'] += 1
                continue
            if ntee[:1] in SKIP_NTEE or RELIGIOUS.search(both):
                seen['congregation, or not family help'] += 1
                continue
            if abroad(both) or ntee[:1] == 'Q' and not re.search(r'\b(association|community|society|club|center|centre|council|alliance|'
                                                 r'league|federation|organization|asociacion|comunidad)\b', both, re.I):
                seen['aid sent abroad'] += 1
                continue
            out[r['EIN']] = {'ein': r['EIN'], 'name': name, 'alt': alt if alt and alt not in name else '',
                             'city': r.get('CITY', ''), 'state': st, 'zip': zip5(r.get('ZIP')), 'ntee': ntee,
                             'sub': r.get('SUBSECTION'), 'groups': sorted(groups),
                             'period': (r.get('TAX_PERIOD') or '').strip(), 'url': '', 'phone': '', 'filed': ''}
    print('IRS Business Master File:', dict(seen), 'kept', len(out), flush=True)
    return out


def load_epostcard(src, orgs):
    """Website and latest year from the 990-N e-Postcards. The file is pipe-delimited, one row per postcard:
    EIN | tax year | name | gross receipts under | terminated | period begin | period end | website | ..."""
    path = src / 'epostcard.txt'
    if not path.exists():
        return
    hits = 0
    with path.open(encoding='latin-1') as fh:
        for line in fh:
            f = line.rstrip('\r\n').split('|')
            if len(f) < 8 or f[0] not in orgs:
                continue
            o = orgs[f[0]]
            year = f[1].strip()
            if f[4].strip().upper() in ('T', 'TRUE', 'Y'):
                o['terminated'] = True
            if year >= o.get('postcard', ''):
                o['postcard'] = year
                url = clean_url(f[7])
                if url:
                    o['url'] = url
                    hits += 1
    print('990-N e-Postcards: websites for', hits, 'groups', flush=True)


class Remote:
    """Read parts of a file on a web server that answers byte-range requests, without downloading all of it."""

    def __init__(self, url):
        self.url = url
        req = urllib.request.Request(url, method='HEAD', headers={'User-Agent': UA})
        with urllib.request.urlopen(req, timeout=60) as resp:
            self.size = int(resp.headers['Content-Length'])

    def range(self, start, length):
        end = min(start + length, self.size) - 1
        req = urllib.request.Request(self.url, headers={'User-Agent': UA, 'Range': f'bytes={start}-{end}'})
        for attempt in range(4):
            try:
                with urllib.request.urlopen(req, timeout=120) as resp:
                    if resp.status != 206:   # the whole file is coming: stop before reading gigabytes
                        raise IOError(f'{self.url} does not answer byte ranges')
                    blob = resp.read()
                break
            except (urllib.error.URLError, TimeoutError, ConnectionError):
                if attempt == 3:
                    raise
                time.sleep(3 * (attempt + 1))
        if len(blob) != end - start + 1:
            raise IOError(f'{self.url} sent {len(blob)} bytes for a range of {end - start + 1}')
        return blob


class RemoteFile(io.RawIOBase):
    """Enough of a file for zipfile to read a zip's directory over the network."""

    def __init__(self, remote):
        self.r, self.pos = remote, 0

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self, off, whence=0):
        self.pos = off if whence == 0 else self.pos + off if whence == 1 else self.r.size + off
        return self.pos

    def readinto(self, b):
        n = min(len(b), self.r.size - self.pos)
        if n <= 0:
            return 0
        data = self.r.range(self.pos, n)
        b[:n] = data
        self.pos += n
        return n


def zip_members(url):
    """{object id: (remote, ZipInfo)} for one batch of e-filed returns."""
    remote = Remote(url)
    zf = zipfile.ZipFile(io.BufferedReader(RemoteFile(remote), buffer_size=1 << 20))
    out = {}
    for info in zf.infolist():
        base = info.filename.split('/')[-1]
        if base.endswith('.xml'):
            out[base.split('_')[0]] = (remote, info)
    return out


def member_bytes(remote, info):
    head_len = 30 + len(info.filename.encode()) + 1024
    blob = remote.range(info.header_offset, head_len + info.compress_size)
    if blob[:4] != b'PK\x03\x04':
        raise IOError('not a zip entry')
    n, m = struct.unpack('<HH', blob[26:30])
    data = blob[30 + n + m:30 + n + m + info.compress_size]
    return zlib.decompress(data, -15) if info.compress_type == zipfile.ZIP_DEFLATED else data


def tag(xml, name):
    m = re.search(rf'<(?:\w+:)?{name}>([^<]*)</', xml)
    return m.group(1).strip() if m else ''


def looks_cut(name):
    """The IRS file keeps up to 70 characters of a name: one that nearly fills them, or ends on a joining word, may have
    been cut short (its 990 has the whole name)."""
    return len(name) >= 64 or bool(re.search(r'\b(and|of|for|the|in|on|to|at|de|del|la|las|los|y)$', name.strip(), re.I))


def load_efile(src, orgs):
    """Website and phone from each group's newest Form 990 or 990-EZ, read straight out of the IRS zips."""
    cache_path = src / 'xml' / 'found.json'
    cache = json.loads(cache_path.read_text()) if cache_path.exists() else {}
    newest = {}
    for path in sorted((src / 'xml').glob('index_*.csv')):
        for r in read_csv(path):
            ein = (r.get('EIN') or '').strip().zfill(9)
            if ein not in orgs or r.get('RETURN_TYPE', '').strip() not in ('990', '990EZ'):
                continue
            key = (r.get('TAX_PERIOD', ''), r.get('SUB_DATE', ''))
            if ein not in newest or key > newest[ein][0]:
                newest[ein] = (key, r.get('OBJECT_ID', '').strip(), (r.get('XML_BATCH_ID') or '').strip(), path.stem[-4:])
    print('e-filed 990 or 990-EZ since', min((v[3] for v in newest.values()), default='-'), 'for', len(newest), 'groups', flush=True)
    for ein, (key, obj, batch, year) in newest.items():
        orgs[ein]['filed'] = key[0]
    # a return read before names were kept is read again only for a name the IRS file cut short
    todo = {ein: v for ein, v in newest.items()
            if v[1] not in cache or ('name' not in cache[v[1]] and looks_cut(orgs[ein]['name']))}
    by_batch = defaultdict(list)
    unbatched = []
    for ein, (key, obj, batch, year) in todo.items():
        (by_batch[(year, batch)] if batch else unbatched).append((ein, obj))
    if unbatched:   # an index without the batch column: look through every zip of the year
        for year in sorted({newest[e][3] for e, _ in unbatched}):
            for mm in range(1, 13):
                for letter in 'ABCDEFGH':
                    by_batch[(year, f'{year}_TEOS_XML_{mm:02d}{letter}')].extend(
                        [(e, o) for e, o in unbatched if newest[e][3] == year])
    jobs = []
    for (year, batch), items in sorted(by_batch.items()):
        url = XML_DIR.format(year=year) + f'{batch}.zip'
        try:
            members = zip_members(url)
        except urllib.error.HTTPError as exc:
            if exc.code not in (404, 403):
                print('  ', batch, 'HTTP', exc.code, flush=True)
            continue
        except Exception as exc:
            print('  ', batch, 'could not be read:', str(exc)[:120], flush=True)
            continue
        for ein, obj in items:
            if obj in members:
                jobs.append((ein, obj) + members[obj])
        print('  ', batch, len(members), 'returns', flush=True)

    def one(job):
        ein, obj, remote, info = job
        xml = member_bytes(remote, info).decode('utf-8', 'replace')
        filer = re.search(r'<(?:\w+:)?Filer>(.*?)</(?:\w+:)?Filer>', xml, re.S)
        f = filer.group(1) if filer else ''
        name = ' '.join(x for x in (tag(f, 'BusinessNameLine1Txt') or tag(f, 'BusinessNameLine1'),
                                    tag(f, 'BusinessNameLine2Txt') or tag(f, 'BusinessNameLine2')) if x)
        return obj, {'url': tag(xml, 'WebsiteAddressTxt'), 'phone': tag(f, 'PhoneNum'), 'name': name,
                     'mission': (tag(xml, 'ActivityOrMissionDesc') or tag(xml, 'MissionDesc')
                                 or tag(xml, 'PrimaryExemptPurposeTxt'))[:240]}

    done = 0
    with ThreadPoolExecutor(max_workers=12) as pool:
        for fut in as_completed([pool.submit(one, j) for j in jobs]):
            try:
                obj, found = fut.result()
            except Exception as exc:
                print('   a return could not be read:', str(exc)[:100], flush=True)
                continue
            cache[obj] = found
            done += 1
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache_path.write_text(json.dumps(cache))
    print('read', done, 'new returns;', len(cache), 'in all', flush=True)
    for ein, (key, obj, batch, year) in newest.items():
        found = cache.get(obj)
        if not found:
            continue
        o = orgs[ein]
        if clean_url(found['url']):
            o['url'] = clean_url(found['url'])
        o['phone'] = phone10(found['phone']) or o['phone']
        o['mission'] = found.get('mission', '')
        o['name990'] = found.get('name', '')


def alive(o):
    """Filed something with the IRS since 2022, and not marked as ended."""
    if o.get('terminated'):
        return False
    return max(o.get('period', ''), o.get('filed', ''), (o.get('postcard') or '') + '12') >= '202201'


# ------------------------------------------------------------------ colleges
def load_colleges(src):
    hd = sorted((src / 'ipeds').glob('hd*.csv'))
    ef = sorted((src / 'ipeds').glob('ef*a.csv'))
    if not hd or not ef:
        return {}, ''
    year = ef[-1].stem[2:6]
    colleges = {}
    for r in read_csv(hd[-1]):
        if r.get('STABBR') in STATE_FIPS and r.get('CYACTIVE') == '1' and r.get('CONTROL') in ('1', '2') \
                and r.get('DEGGRANT', '1') == '1':
            colleges[r['UNITID']] = r
    levels = defaultdict(dict)
    for r in read_csv(ef[-1]):
        if r.get('UNITID') in colleges:
            levels[r['UNITID']][r.get('EFALEVEL', '').strip()] = r
    out = {'latino': defaultdict(list), 'aapi': defaultdict(list)}
    for uid, r in colleges.items():
        e = levels[uid].get('2') or levels[uid].get('1')
        if not e:
            continue
        try:
            total, hisp = int(e['EFTOTLT']), int(e['EFHISPT'])
            asian = int(e['EFASIAT']) + int(e.get('EFNHPIT') or 0)
        except (KeyError, ValueError):
            continue
        if total < 500:
            continue
        row = {'name': r['INSTNM'].strip(), 'city': r.get('CITY', '').strip(), 'state': r['STABBR'],
               'phone': phone10(r.get('GENTELE')), 'url': clean_url(r.get('WEBADDR', '')), 'id': uid, 'total': total}
        if hisp / total >= 0.25:
            out['latino'][r['STABBR']].append({**row, 'share': round(100 * hisp / total)})
        if asian / total >= 0.10:
            out['aapi'][r['STABBR']].append({**row, 'share': round(100 * asian / total)})
    return out, year


# ------------------------------------------------------------------ website checks
def check_links(urls, recheck=False):
    import linkcheck
    from county_links import check_one
    ledger = json.loads(LEDGER.read_text()) if LEDGER.exists() else {'checked_on': '', 'urls': {}}
    todo = sorted(u for u in set(urls) if recheck or u not in ledger['urls'])
    print('checking', len(todo), 'website addresses', flush=True)
    checker = linkcheck.Checker()
    with ThreadPoolExecutor(max_workers=16) as pool:
        for fut in as_completed([pool.submit(check_one, checker, u) for u in todo]):
            try:
                ledger['urls'].update(fut.result())
            except Exception as exc:
                print('  check failed:', str(exc)[:100], flush=True)
    keep = set(urls) | {('http://' + u[8:]) for u in urls if u.startswith('https://')}
    ledger['urls'] = {u: a for u, a in ledger['urls'].items() if u in keep}
    ledger['checked_on'] = date.today().isoformat()
    LEDGER.write_text(json.dumps(ledger, separators=(',', ':'), sort_keys=True) + '\n', encoding='utf-8')
    return ledger['urls']


def working(url, answers):
    """The address to link, the plain http one when only that loads, or ''."""
    if not url:
        return ''
    if answers.get(url) in SHOWN:
        return url
    plain = 'http://' + url[8:] if url.startswith('https://') else ''
    return plain if answers.get(plain) in SHOWN else ''


def check_national(entries):
    """A national group is kept when its own page loads and says its name."""
    kept = []
    for e in entries:
        try:
            req = urllib.request.Request(e['url'], headers={'User-Agent': 'Mozilla/5.0 (compatible; ' + UA + ')',
                                                            'Accept': 'text/html'})
            with urllib.request.urlopen(req, timeout=30) as resp:
                text = resp.read(400000).decode('utf-8', 'replace')
            if re.search(e['match'], text, re.I):
                kept.append(e['id'])
            else:
                print('  national:', e['id'], 'loaded without its name', flush=True)
        except Exception as exc:
            print('  national:', e['id'], str(exc)[:90], flush=True)
    return kept


# ------------------------------------------------------------------ the build
def display_name(o):
    name = o['name']
    if looks_cut(name):
        full = o.get('name990', '')
        if len(full) > len(name) and full.lower().startswith(name.lower()[:20]):
            name = full
        else:   # drop the cut-off word and any joining word left at the end
            if len(name) >= 70:
                name = name.rsplit(' ', 1)[0]
            name = re.sub(r'(\s+(and|of|for|the|in|on|to|at|de|del|la|las|los|y|&|-|,))+$', '', name.strip(), flags=re.I)
    name = smart_title(name)
    if o['alt'] and len(o['alt']) < 60 and not re.fullmatch(r'[%#\d\s-]*', o['alt']):
        name += ', ' + smart_title(o['alt'])
    return name


def peek(path, lines=2):
    """The first lines of a raw file, in the log, so a change in its layout shows."""
    if path.exists():
        with path.open(encoding='latin-1') as fh:
            for _ in range(lines):
                print('  ', path.name, '|', fh.readline().strip()[:300], flush=True)


def build(src, recheck=False):
    curated = json.loads(CURATED.read_text(encoding='utf-8'))
    for f in [src / 'bmf' / 'eo_oh.csv', src / 'epostcard.txt'] + sorted((src / 'xml').glob('index_*.csv')) + \
            sorted((src / 'ipeds').glob('*.csv')):
        peek(f)
    orgs = load_bmf(src)
    for step in (load_epostcard, load_efile):
        try:
            step(src, orgs)
        except Exception as exc:   # one source failing still leaves the others
            print('!!', step.__name__, 'failed:', repr(exc)[:300], flush=True)
    living = {e: o for e, o in orgs.items() if alive(o)}
    print('filed since 2022:', len(living), 'of', len(orgs), flush=True)
    try:
        colleges, college_year = load_colleges(src)
    except Exception as exc:
        print('!! colleges failed:', repr(exc)[:300], flush=True)
        colleges, college_year = {}, ''
    urls = [o['url'] for o in living.values() if o['url']]
    urls += [c['url'] for sec in colleges.values() for rows in sec.values() for c in rows if c['url']]
    answers = check_links(urls, recheck)
    today = date.today().isoformat()
    OUT.mkdir(parents=True, exist_ok=True)
    for sec in ('latino', 'aapi'):
        states = defaultdict(list)
        for o in living.values():
            if sec not in o['groups']:
                continue
            url = working(o['url'], answers)
            if not url and not o['phone']:
                continue
            states[o['state']].append([display_name(o), smart_title(o['city']), o['zip'], o['phone'], url,
                                       bucket(f"{o['name']} {o['alt']}", o['ntee'], o['sub']), o['ntee'][:1], o['ein']])
        cols = defaultdict(list)
        for st, rows in colleges.get(sec, {}).items():
            for c in rows:
                url = working(c['url'], answers)
                if url or c['phone']:
                    cols[st].append([c['name'], c['city'], c['phone'], url, c['share'], c['id']])
        for st in states:
            states[st].sort(key=lambda r: (r[1].lower(), r[0].lower()))
        for st in cols:
            cols[st].sort(key=lambda r: (-r[4], r[0].lower()))
        data = {
            'built_on': today,
            'about': 'Built by scripts/communities.py from IRS and NCES files. Do not edit by hand.',
            'fields': {'groups': ['name', 'city', 'zip', 'phone', 'website', 'row', 'ntee', 'ein'],
                       'colleges': ['name', 'city', 'phone', 'website', 'share of undergraduates', 'unitid']},
            'college_year': college_year,
            'national': check_national(curated[sec]['national']),
            'groups': {st: states[st] for st in sorted(states)},
            'colleges': {st: cols[st] for st in sorted(cols)},
        }
        (OUT / f'{sec}.json').write_text(json.dumps(data, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8')
        n = sum(len(v) for v in states.values())
        c = sum(len(v) for v in cols.values())
        print(f'{sec}: {n} groups in {len(states)} states, {c} colleges, {len(data["national"])} national groups', flush=True)
        print('  by state:', ', '.join(f'{st} {len(states.get(st, []))}' for st in sorted(STATE_FIPS)), flush=True)
        print('  rows:', dict(Counter(r[5] for v in states.values() for r in v)), flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('src', type=Path)
    ap.add_argument('--recheck', action='store_true')
    ap.add_argument('--no-fetch', action='store_true', help='use only what is already in SRC')
    a = ap.parse_args()
    if not a.no_fetch:
        fetch_all(a.src)
    build(a.src, a.recheck)


if __name__ == '__main__':
    main()
