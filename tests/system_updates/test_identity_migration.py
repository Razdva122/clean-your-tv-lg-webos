"""Rehearse a package rename with real System Updater profile validation."""
import copy
import json
import unittest

from test_core import profile, single_tile_profile
from system_updater.identity_migration import rehearse

HOME = 'com.gathin.tvhome'
HELPER = 'com.local.nativehome'
TARGET = 'click.cytv.home'
PAIR = [HOME, HELPER]


class IdentityMigrationTests(unittest.TestCase):
    def setUp(self):
        self.data = single_tile_profile()
        self.data['inventory']['apps'] = [
            dict(id=HOME, title='Keep ' + HOME, icon='data:image/png;base64,YQ=='),
            dict(id='third.party', title='TV', icon='data:image/png;base64,Yg==')]
        self.data['inventory']['inputs'] = [dict(appId=HELPER, label=HELPER)]
        self.data['config'].update(dockApps=[HOME], hiddenApps=[HELPER])
        self.data['settings'] = {
            'tvhome.language': 'ru',
            'tvhome.layout': json.dumps(dict(version=1, ids=['input:' + HELPER, HOME],
                                              hidden=[HELPER], catalog=[dict(id=HOME, title=HELPER)])),
            'tvhome.order': json.dumps(dict(ids=[HOME], dock=HOME + ',third.party'))}
        self.local = self.data['browserState']['local']
        self.local.update(self.data['settings'])
        self.local.update({'tvhome.name': HOME, 'tvhome.no-root-connection.v1': 'root-ssh',
                           'tvhome.usage.v1': json.dumps(dict(enabled=True, counts={HOME: 9}))})
        self.data['browserState']['wallpapers'] = [
            dict(key='slot', value=dict(source='theme', envelope=None))]

    def test_round_trip_maps_typed_references_only(self):
        original = copy.deepcopy(self.data)
        plan = rehearse('desktop', PAIR + ['third.party'], self.data)
        self.assertEqual(self.data, original)
        self.assertNotIn('third.party', repr(plan))
        new = plan.preview()
        self.assertEqual(new['inventory']['apps'][0]['title'], 'Keep ' + HOME)
        self.assertEqual(new['inventory']['apps'][0]['id'], TARGET)
        self.assertEqual(new['inventory']['apps'][1], original['inventory']['apps'][1])
        self.assertEqual(new['inventory']['inputs'], [dict(appId='click.cytv.helper', label=HELPER)])
        self.assertEqual(new['config']['dockApps'], [TARGET])
        self.assertEqual(new['config']['hiddenApps'], ['click.cytv.helper'])
        local = new['browserState']['local']
        for source in (local, new['settings']):
            self.assertEqual(source['tvhome.language'], 'ru')
            self.assertEqual(json.loads(source['tvhome.order']), dict(ids=[TARGET], dock=TARGET + ',third.party'))
            self.assertEqual(json.loads(source['tvhome.layout']),
                             dict(version=1, ids=['input:click.cytv.helper', TARGET],
                                  hidden=['click.cytv.helper'], catalog=[dict(id=TARGET, title=HELPER)]))
        self.assertEqual(json.loads(local['tvhome.usage.v1'])['counts'], {TARGET: 9})
        self.assertEqual(local['tvhome.name'], HOME)
        self.assertNotIn('tvhome.no-root-connection.v1', local)
        self.assertEqual(new['browserState']['wallpapers'], original['browserState']['wallpapers'])
        self.assertEqual(plan.rollback(new), original)
        new['config']['columns'] = 1
        with self.assertRaises(ValueError):
            plan.rollback(new)
        self.data.clear()
        self.assertEqual(plan.rollback(plan.preview()), original)

    def test_same_destination_distinct_sources(self):
        old = 'io.github.razdva122.cytv'
        installed = [old + 'home', old + 'helper', old + 'desktopsetup']
        data = profile()
        data['config']['hiddenApps'] = installed
        plan = rehearse('standalone', installed, data)
        self.assertEqual(plan.preview()['config']['hiddenApps'],
                         [TARGET, 'click.cytv.helper', 'click.cytv.setup'])
        self.assertEqual(plan.rollback(plan.preview()), data)
        with self.assertRaises(ValueError):
            rehearse('desktop', PAIR + installed, self.data)
        with self.assertRaises(ValueError):
            rehearse('standalone', PAIR + installed, data)

    def test_root_and_setup_are_distinct(self):
        ids = ['com.cleanyourtv.root.preview', 'io.github.razdva122.cytvinstaller']
        data = profile()
        data['config']['dockApps'] = ids
        plan = rehearse('root', ids, data)
        self.assertEqual(plan.preview()['config']['dockApps'], ['click.cytv.root.home', 'click.cytv.installer'])

    def test_unknown_partial_mixed_or_existing_owner_blocks_planning(self):
        for other in (TARGET, 'click.cytv.helper', 'click.cytv.setup', 'click.cytv.unknown',
                      'com.cleanyourtv.system.updater', 'com.cleanyourtv.updater',
                      'com.cleanyourtv.root.preview', HOME):
            with self.subTest(other=other), self.assertRaises(ValueError):
                rehearse('desktop', PAIR + [other], self.data)
        for family, ids in [('unknown', PAIR), ('desktop', [HOME]), ('root', PAIR)]:
            with self.assertRaises(ValueError):
                rehearse(family, ids, self.data)

    def test_no_lossy_merge_or_pairing_import(self):
        for key, value in [('tvhome.layout', '{"version": 2}'),
                           ('tvhome.order', '{"dock":"","ids":["click.cytv.home"]}'),
                           ('tvhome.usage.v1', '{"enabled":true,"counts":{"x":1,"x":2}}'),
                           ('ssap-key', 'private')]:
            data = copy.deepcopy(self.data)
            data['browserState']['local'][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                rehearse('desktop', PAIR, data)
        for field in [dict(renewal={'enabled': True}), dict(pairing='private')]:
            with self.assertRaises(ValueError):
                rehearse('desktop', PAIR, dict(self.data, **field))

    def test_only_confirmed_companions_are_remapped(self):
        ribbon = HOME + '.ribbon'
        self.data['config']['dockApps'] = [ribbon]
        with self.assertRaises(ValueError):
            rehearse('desktop', PAIR, self.data)
        plan = rehearse('desktop', PAIR + [ribbon], self.data)
        self.assertEqual(plan.preview()['config']['dockApps'], ['click.cytv.ribbon'])
        self.data['config']['dockApps'] = ['io.github.razdva122.cytvhelper']
        with self.assertRaises(ValueError):
            rehearse('desktop', PAIR + [ribbon], self.data)
