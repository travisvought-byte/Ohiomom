"""The local-help pipeline (scripts/local_help.py): parsers, normalizing, placing in counties, removing duplicates,
the safety screen, and the county page row it feeds. Runs offline on small made-up rows shaped like each source.
Run: python3 -m unittest discover tests"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import local_help as lh  # noqa: E402

REG = {s['id']: s for s in lh.load_registry()['sources']}


class Geo(lh.Geo):
    """The real ZIP -> county files, with a couple of town and ZIP centres instead of the Census gazetteer."""

    def __init__(self):
        super().__init__(Path(tempfile.mkdtemp()))
        self.places = {('OH', 'columbus'): (39.9612, -82.9988)}
        self.zc = {'43215': (39.96, -83.0), '43016': (40.1, -83.15)}
        self.cents = {'39049': (39.97, -83.01), '39041': (40.28, -83.0)}


GEO = Geo()


class Registry(unittest.TestCase):
    def test_registry_and_table_pass_the_check(self):
        self.assertEqual(lh.check(), [])

    def test_every_blocked_or_queued_source_says_why(self):
        for s in REG.values():
            if s['status'] != 'active':
                self.assertTrue(s.get('why'), s['id'])

    def test_active_sources_say_what_and_next(self):
        for s in REG.values():
            if s['status'] == 'active':
                self.assertTrue(s.get('what') and s.get('next'), s['id'])
                self.assertTrue(s['homepage'].startswith('https://'), s['id'])


class Parsers(unittest.TestCase):
    def test_parents_as_teachers_serves_its_zip_codes(self):
        raw = json.dumps([
            {'id': 682, 'title': '18 Degrees', 'street': '480 West Street', 'city': 'Pittsfield', 'state': 'MA',
             'postal_code': '01201-5865', 'country_code': 'US', 'lat': '42.4515', 'lng': '-73.2694',
             'phone': '(413) 448-8281', 'email': 'someone@example.org', 'website': '',
             'description_2': '01201| 01238| O6450| 01262', 'categories': '19'},
            {'id': 9, 'title': 'Pending one', 'state': 'MA', 'postal_code': '01201', 'phone': '413-448-8282', 'categories': '20'},
        ]).encode()
        rows = lh.parse(REG['pat-affiliates'], raw)
        self.assertEqual(len(rows), 1)
        r = lh.normalize(REG['pat-affiliates'], rows[0], GEO, '2026-11-23')
        self.assertEqual(r['county_fips'], '25003')   # Berkshire County
        self.assertEqual(r['phone'], '413-448-8281')
        self.assertNotIn('example.org', json.dumps(r))  # staff emails are never copied
        self.assertEqual(r['recheck_on'], '2026-12-23')

    def test_diaper_bank_page(self):
        body = ('<h4>Ohio</h4><ul><li>Columbus &#8211; <a href="https://columbusdiaperbank.org">Columbus Diaper Bank</a></li></ul>'
                '<h4>Alabama</h4><ul><li>Birmingham – <a href="http://bundlesdiaperbank.org/">Bundles of Hope Diaper Bank</a></li></ul>')
        rows = lh.parse(REG['ndbn-members'], json.dumps({'content': {'rendered': body}}).encode())
        self.assertEqual([(r['state'], r['city'], r['name']) for r in rows],
                         [('OH', 'Columbus', 'Columbus Diaper Bank'), ('AL', 'Birmingham', 'Bundles of Hope Diaper Bank')])
        r = lh.normalize(REG['ndbn-members'], rows[0], GEO, '2026-11-23')
        self.assertEqual(r['county_fips'], '39049')   # placed by its town: Franklin County
        self.assertEqual(r['website'], 'https://columbusdiaperbank.org')

    def test_la_leche_league_keeps_no_leader_contacts(self):
        raw = json.dumps([
            {'id': '113', 'map_id': '3', 'title': 'Bakersfield', 'address': 'Bakersfield, CA 93301', 'lat': '35.38',
             'lng': '-119.01', 'link': 'https://lllusa.org/groups/bakersfield', 'description': 'Call Jane at 661-555-0100'},
            {'id': '7', 'map_id': '1', 'title': 'Live Love Latch', 'address': 'Somewhere'},
        ]).encode()
        rows = lh.parse(REG['lllusa-groups'], raw)
        self.assertEqual(len(rows), 1)
        r = lh.normalize(REG['lllusa-groups'], rows[0], GEO, '2026-11-23')
        self.assertEqual(r['county_fips'], '06029')   # Kern County, from the ZIP code
        self.assertNotIn('Jane', json.dumps(r))
        self.assertEqual(r['name'], 'La Leche League: Bakersfield')

    def test_npi_registry_keeps_primary_public_health_only(self):
        raw = json.dumps([
            {'number': 1316506900, 'basic': {'organization_name': 'ASHLAND COUNTY GENERAL HEALTH DISTRICT'},
             'taxonomies': [{'code': '261QP0905X', 'primary': True}],
             'addresses': [{'address_purpose': 'MAILING', 'city': 'X'},
                           {'address_purpose': 'LOCATION', 'address_1': '1763 STATE ROUTE 60', 'city': 'ASHLAND',
                            'state': 'OH', 'postal_code': '448059239', 'telephone_number': '419-282-4357', 'country_code': 'US'}]},
            {'number': 3, 'basic': {'organization_name': 'State of Alaska'}, 'taxonomies': [{'code': '261QP0905X', 'primary': True}],
             'addresses': [{'address_purpose': 'LOCATION', 'state': 'AK', 'postal_code': '99503', 'telephone_number': '907-334-2283'}]},
            {'number': 2, 'basic': {'organization_name': 'SOME HOSPITAL'}, 'taxonomies': [{'code': '282N00000X', 'primary': True}],
             'addresses': [{'address_purpose': 'LOCATION', 'state': 'OH', 'postal_code': '44805', 'telephone_number': '419-282-0000'}]},
        ]).encode()
        rows = lh.parse(REG['nppes-public-health'], raw)
        self.assertEqual(len(rows), 1)
        r = lh.normalize(REG['nppes-public-health'], rows[0], GEO, '2026-11-23')
        self.assertEqual((r['name'], r['city'], r['county_fips']), ('Ashland County General Health District', 'Ashland', '39005'))

    def test_texas_regions_serve_counties_with_no_local_health_department(self):
        raw = json.dumps([{'GISCNTYN': 'Anderson', 'FIPS': '001', 'LHD': 0, 'PHRupdate': '4/5N'},
                          {'GISCNTYN': 'Angelina', 'FIPS': '005', 'LHD': 1, 'PHRupdate': '4/5N'},
                          {'GISCNTYN': 'Bowie', 'FIPS': '037', 'LHD': 0, 'PHRupdate': '4/5N'},
                          {'GISCNTYN': 'Archer', 'FIPS': 9, 'LHD': 0, 'PHRupdate': '2/3'}]).encode()
        rows = lh.parse(REG['tx-dshs-phr'], raw)
        self.assertEqual([r['record'] for r in rows], ['PHR 2/3', 'PHR 4/5N'])
        r = lh.normalize(REG['tx-dshs-phr'], rows[1], GEO, '2026-12-07')
        self.assertEqual((r['county_fips'], r['serves_fips'], r['phone']), ('48423', '48001;48037', '903-533-5264'))
        self.assertEqual(r['checked_on'], REG['tx-dshs-phr']['read_on'])   # copied by hand: dated the day it was read

    def test_a_hand_copied_list_names_the_counties_it_serves(self):
        src = REG['ne-dhhs-lhd']
        raw = lh.fetch_source.__globals__['ROOT'].joinpath(src['fetch']['path']).read_bytes()
        rows = {r['record']: r for r in lh.parse(src, raw)}
        r = lh.normalize(src, rows['Two Rivers Public Health Department'], GEO, '2026-12-07')
        self.assertEqual(r['county_fips'], '31137')   # Phelps County, where the office is
        self.assertEqual(len(r['serves_fips'].split(';')), 6)
        self.assertIn('31019', r['serves_fips'])   # Buffalo County

    def test_offices_that_share_a_phone_keep_their_own_cards(self):
        src = REG['sd-doh-phn']
        rows = lh.parse(src, (lh.ROOT / src['fetch']['path']).read_bytes())
        made = [lh.normalize(src, d, GEO, '2026-12-07') for d in rows]
        kept = lh.dedupe([r for r in made if r])
        self.assertEqual(len(kept), len(rows))
        self.assertIn('46049', {r['county_fips'] for r in kept})   # Faulk County shares Beadle County's phone

    def test_clinics_of_one_wic_agency_each_keep_their_card(self):
        src = REG['mn-mdh-wic']
        rows = lh.parse(src, (lh.ROOT / src['fetch']['path']).read_bytes())
        kept = lh.dedupe([r for r in (lh.normalize(src, d, GEO, '2026-12-07') for d in rows) if r])
        self.assertEqual(len(kept), len(rows))   # Countryside's five offices share one phone line
        horizon = next(r for r in kept if r['name'].startswith('Horizon Public Health - Douglas'))
        self.assertEqual(len(horizon['serves_fips'].split(';')), 4)   # Grant, Pope, Stevens and Traverse
        self.assertIn('27011', {r['county_fips'] for r in kept})   # Big Stone County

    def test_a_branch_office_named_for_a_county_is_listed_there(self):
        src = REG['nd-hhs-lphu']
        rows = {r['record']: r for r in lh.parse(src, (lh.ROOT / src['fetch']['path']).read_bytes())}
        r = lh.normalize(src, rows['Western Plains Public Health - Sioux County | Mandan'], GEO, '2026-12-07')
        self.assertEqual(r['county_fips'], '38059')   # the office is in Mandan, Morton County
        self.assertEqual(r['serves_fips'], '38085')   # and it serves Sioux County

    def test_a_unit_with_no_street_is_placed_by_its_county(self):
        src = REG['ar-adh-lhu']
        rows = {r['record']: r for r in lh.parse(src, (lh.ROOT / src['fetch']['path']).read_bytes())}
        r = lh.normalize(src, rows['Pulaski County/West L.R. WIC Unit'], GEO, '2026-12-07')
        self.assertEqual((r['county_fips'], r['city'], r['phone']), ('05119', 'Little Rock', '501-224-1254'))

    def test_a_wic_office_listed_under_several_counties_serves_them_all(self):
        src = REG['wi-dhs-wic']
        rows = {r['record']: r for r in lh.parse(src, (lh.ROOT / src['fetch']['path']).read_bytes())}
        r = lh.normalize(src, rows['Bay Area WIC | Ashland'], GEO, '2026-12-07')
        self.assertEqual((r['county_fips'], r['serves_fips']), ('55003', '55007;55051'))

    def test_a_row_gathered_from_its_own_page_cites_that_page(self):
        src = REG['ks-county-hd']
        rows = {r['record']: r for r in lh.parse(src, (lh.ROOT / src['fetch']['path']).read_bytes())}
        ness = lh.normalize(src, rows['Ness'], GEO, '2026-12-07')
        self.assertEqual(ness['source_url'], 'https://www.nesscountyks.gov/departments/health-department')
        no_own = dict(rows['Ness'], source_url='')
        self.assertEqual(lh.normalize(src, no_own, GEO, '2026-12-07')['source_url'], src['homepage'])

    def test_indiana_contact_file_leaves_out_the_health_officer(self):
        raw = (b'"county","name","street","city","state","zip","medical_officer","phone","web_address"\n'
               b'"Posey","Posey County Health Department","100 Vista Dr.","Mount Vernon","IN","47620","Dr. Someone",'
               b'"(812) 838-1328","/localhealth/poseycounty/"\n')
        r = lh.normalize(REG['in-idoh-lhd'], lh.parse(REG['in-idoh-lhd'], raw)[0], GEO, '2026-12-07')
        self.assertEqual((r['county_fips'], r['phone'], r['website']), ('18129', '812-838-1328', ''))
        self.assertNotIn('Someone', json.dumps(r))

    def test_arcgis_layer_with_column_map(self):
        raw = json.dumps([{'FACILITY': 'Andrew County Health Department', 'ADDRESS': '106 North 5th Street', 'CITY': 'Savannah',
                           'ZIP': '64485', 'COUNTY': 'Andrew', 'PHONE': '(816) 324-3139', '_lat': 39.94, '_lon': -94.83}]).encode()
        rows = lh.parse(REG['mo-dhss-wic'], raw)
        r = lh.normalize(REG['mo-dhss-wic'], rows[0], GEO, '2026-11-23')
        self.assertEqual((r['state'], r['county_fips'], r['phone']), ('MO', '29003', '816-324-3139'))


class Normalize(unittest.TestCase):
    def src(self):
        return REG['wa-doh-wic']

    def test_shelters_and_confidential_sites_are_never_listed(self):
        for name in ('Hope Domestic Violence Shelter', 'Confidential Location'):
            self.assertIsNone(lh.normalize(self.src(), {'name': name, 'state': 'WA', 'zip': '98101', 'phone': '206-296-4600'},
                                           GEO, '2026-11-23'))

    def test_a_row_with_no_phone_or_website_is_dropped(self):
        self.assertIsNone(lh.normalize(self.src(), {'name': 'WIC', 'state': 'WA', 'zip': '98101'}, GEO, '2026-11-23'))

    def test_placeholder_phones_are_dropped(self):
        for raw in ('000-000-0000', '206-555-1234', '1234567'):
            self.assertEqual(lh.phone10(raw), '')
        self.assertEqual(lh.phone10('1 (206) 296-4600 ext 3'), '206-296-4600')

    def test_websites_are_https_and_not_social(self):
        self.assertEqual(lh.clean_url('www.kingcounty.gov/wic'), 'https://www.kingcounty.gov/wic')
        self.assertEqual(lh.clean_url('https://facebook.com/somegroup'), '')

    def test_a_zip_in_another_state_does_not_place_a_listing(self):
        r = lh.normalize(self.src(), {'name': 'Clinic', 'state': 'WA', 'zip': '43215', 'phone': '206-296-4600'}, GEO, '2026-11-23')
        self.assertIsNone(r)

    def test_duplicates_keep_the_government_row(self):
        a = lh.normalize(REG['oh-odh-lhd'], {'name': 'Delaware Public Health District', 'state': 'OH', 'zip': '43015',
                                             'phone': '740-368-1700'}, GEO, '2026-11-23')
        b = lh.normalize(REG['nppes-public-health'], {'name': 'DELAWARE PUBLIC HEALTH DISTRICT', 'state': 'OH', 'zip': '43015',
                                                     'phone': '(740) 368-1700', 'record': '1'}, GEO, '2026-11-23')
        kept = lh.dedupe([b, a])
        self.assertEqual(len(kept), 1)
        self.assertEqual(kept[0]['source_id'], 'oh-odh-lhd')
        self.assertIn('nppes-public-health', kept[0]['note'])

    def test_ids_are_stable(self):
        d = {'name': 'Clinic', 'state': 'OH', 'zip': '43215', 'phone': '614-555-0199', 'record': 'A1'}
        d2 = dict(d, phone='614-645-7417')
        self.assertEqual(lh.normalize(REG['oh-odh-lhd'], d2, GEO, '2026-11-23')['id'],
                         lh.normalize(REG['oh-odh-lhd'], d2, GEO, '2026-12-23')['id'])

    def test_index_tops_up_from_neighbours(self):
        r = lh.normalize(REG['ndbn-members'], {'name': 'Columbus Diaper Bank', 'state': 'OH', 'city': 'Columbus',
                                               'website': 'https://columbusdiaperbank.org'}, GEO, '2026-11-23')
        idx = lh.build_index([r], GEO)
        self.assertEqual(idx['39049'], [[r['id'], 0]])     # in Franklin County
        self.assertEqual(idx['39041'][0][0], r['id'])      # Delaware County: the nearest one, outside it
        self.assertGreater(idx['39041'][0][1], 0)


class CountyRow(unittest.TestCase):
    """The row on a county page, fed a single made-up listing."""

    def setUp(self):
        import ymt_build
        self.yb = ymt_build
        self.saved = getattr(ymt_build.local_help, 'cache', 'unset')
        r = lh.normalize(REG['ndbn-members'], {'name': 'Columbus Diaper Bank', 'state': 'OH', 'city': 'Columbus',
                                               'website': 'https://columbusdiaperbank.org'}, GEO, '2026-11-23')
        r = {k: str(v) for k, v in r.items()}
        self.row = r
        ymt_build.local_help.cache = {'rows': {r['id']: r}, 'index': {'39049': [[r['id'], 0]], '39041': [[r['id'], 22]]},
                                      'sources': REG, 'links': {'https://columbusdiaperbank.org': 'ok'}}

    def tearDown(self):
        if self.saved == 'unset':
            del self.yb.local_help.cache
        else:
            self.yb.local_help.cache = self.saved

    def test_the_row_shows_the_listing_with_its_source(self):
        html = self.yb.mh_row('OH', '39049', {'n': 'Franklin County'}, 'Ohio', 'oh', '../../')
        self.assertIn('id="county-moms"', html)
        self.assertIn('Columbus Diaper Bank', html)
        self.assertIn('https://columbusdiaperbank.org', html)
        self.assertIn('National Diaper Bank Network', html)
        self.assertIn('<p class="nextstep"><strong>Next step:</strong>', html)   # said once for the group, like every row
        self.assertIn('<p class="org">', html)
        self.assertIn('not confirmed by phone', html)
        self.assertIn('Diapers in or near Franklin County', html)

    def test_a_neighbouring_county_says_how_far(self):
        html = self.yb.mh_row('OH', '39041', {'n': 'Delaware County'}, 'Ohio', 'oh', '../../')
        self.assertIn('About 22 miles away', html)
        self.assertIn('Diapers near Delaware County', html)

    def test_a_listing_whose_only_website_did_not_load_waits(self):
        self.yb.local_help.cache['links'] = {'https://columbusdiaperbank.org': 'broken'}
        html = self.yb.mh_row('OH', '39049', {'n': 'Franklin County'}, 'Ohio', 'oh', '../../')
        self.assertNotIn('Columbus Diaper Bank', html)   # nothing left to do with it, so not shown until it loads
        self.assertIn('not found a local listing', html)

    def test_a_long_card_keeps_its_short_part_short(self):
        import re
        r = dict(self.row, name='Chugachmiut Birth to Five/Ukut Ilanka Parents as Teachers Home Visiting', phone='907-248-5006',
                 county_fips='02020', need='home-visiting', source_id='pat-affiliates', city='Anchorage', state='AK')
        self.yb.local_help.cache.update(rows={r['id']: r}, index={'02063': [[r['id'], 0]]})
        html = self.yb.mh_row('AK', '02063', {'n': 'Chugach Census Area'}, 'Alaska', 'ak', '../../')
        card = re.search(r'<article class="card[^"]*" id="[^"]+">(.*?)</article>', html, re.S).group(1)
        visible = re.sub(r'<[^>]+>', '', card.split('<details class="more">')[0])
        self.assertLessEqual(len(visible), 330)
        self.assertIn('Chugach Census Area', visible)

    def test_no_listings_yet_means_no_row(self):
        self.yb.local_help.cache = None
        self.assertIsNone(self.yb.mh_row('OH', '39049', {'n': 'Franklin County'}, 'Ohio', 'oh', '../../'))


if __name__ == '__main__':
    unittest.main()
