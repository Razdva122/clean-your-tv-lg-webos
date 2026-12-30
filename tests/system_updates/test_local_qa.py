"""Private No-root transfer through the existing UI and the real reservation journals."""
import hashlib
import json
import os
from types import SimpleNamespace
from unittest.mock import Mock, patch

from test_bootstrap import BootstrapFixture
from test_core import single_tile_profile
from system_updater import bootstrap, core
from system_updater.device import Device


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


class LocalQATests(BootstrapFixture):
    def setUp(self):
        super().setUp()
        self.runtime.save(self.runtime.transaction(), 'aborted')
        self.owner.stage(self.owner.status(), 'aborted', terminal=True)
        self.stage = self.root / ('cytv-system-updater-' + '1'*32)
        self.stage.mkdir(mode=0o700)
        self.clock = ['boot', 100]
        proof = b'{"signature":"fixture"}'
        self.request = dict(stage=str(self.stage), catalogSha256=sha(proof), edition='no-root', release='v2.0.0')
        self.install = dict(edition='no-root', release='v2.0.0', profile=single_tile_profile())
        self.write('catalog.json', proof)
        self.components = []
        for name in ('home', 'helper'):
            data = name.encode()
            self.write(sha(data), data)
            self.components.append(dict(name=name, application='click.cytv.'+name, version='2.0.0',
                                        size=len(data), sha256=sha(data), kind='ipk'))
        self.write(sha(self.raw), self.raw)
        self.catalog['engine'].update(version='2.0.2', minimumNode=8, minimumPython='3.9.0')
        self.candidate = dict(edition='no-root', schema=2, release='v2.0.0', components=self.components,
                              notes='Unpublished System QA only; source '+'a'*40+'; build 123:1; artifact '+'f'*64+'.')
        self.catalog.update(schema=2, releases={'no-root': self.candidate})
        self.runtime.product.write('bootstrap', {'edition':'no-root', 'phase':'complete'})
        self.runtime.product.write('bootstrap-bundle', {'bundle':{'product_schema':2, 'engine_version':'2.0.1'}})
        self.prior = dict(self.candidate, release='v1.0.0',
                          components=[dict(c, version='1.0.0', local=True) for c in self.components])
        self.runtime.product.write('baseline', self.prior)
        self.summary = dict(edition='no-root', resolution='1920x1080', release='v1.0.0',
                            components=[dict(name=c['name'], version='1.0.0') for c in self.components])
        def engine(code, method, payload):
            if method == 'engine-state':
                return self.summary
            if method == 'engine-profile':
                return payload['profile']
            self.fail(method)
        def verify(method, payload=None, code=None):
            self.assertEqual(method, 'verify', 'unexpected network operation')
            self.assertEqual(payload, {'proof': json.loads(proof)})
            return self.catalog
        self.verifier = Mock(side_effect=verify)
        device_operation = self.installation.device_operation
        def operation(*args, **kwargs):
            return device_operation(*args, read=lambda path: self.runtime.store.read(path.name), **kwargs)
        for ctx in (patch.dict(core.IDENTITIES, home='click.cytv.home', helper='click.cytv.helper'),
                    patch.object(bootstrap, 'QA_PARENTS', (str(self.root),)),
                    patch.object(self.runtime, 'call', side_effect=engine),
                    patch.object(self.runtime, 'qa_clock', side_effect=lambda: tuple(self.clock)),
                    patch.object(bootstrap, 'policy', self.verifier),
                    patch.object(self.installation, 'device_operation', operation),
                    patch.object(bootstrap.subprocess, 'run', return_value=SimpleNamespace(stdout=b'v16.0.0')),
                    patch.dict(self.installation.JOURNALS, {'system-engine': (
                        self.runtime.state/'engine-state/transaction.json', 'phase', bootstrap.TERMINAL)})):
            ctx.start()
            self.addCleanup(ctx.stop)

    def write(self, name, data):
        file = self.stage/name
        file.write_bytes(data)
        file.chmod(0o600)
        return file

    def select(self):
        return self.runtime.qa_command('qa-stage', self.request)

    def check(self):
        return self.runtime.handle('check', {'edition':'no-root'})

    def test_ui_profile_required_and_window_consumed_once(self):
        self.assertEqual(self.select(), dict(state='ready', expiresIn=300, edition='no-root', release='v2.0.0'))
        with self.assertRaises(ValueError):
            self.select()
        with self.assertRaises(ValueError):
            self.runtime.handle('install', self.install)
        offer = self.check()
        self.assertTrue(offer['canInstall'])
        self.assertNotIn('stage', str(offer))
        self.assertFalse(offer['canRepair'])
        with self.assertRaises(ValueError):
            self.runtime.handle('install', dict(self.install, profile={}))
        with self.assertRaises(ValueError):
            self.runtime.handle('install', dict(self.install, release='v3.0.0'))
        result = self.runtime.handle('install', self.install)
        self.assertIsNone(self.runtime.store.read('qa-window'))
        tx = self.runtime.transaction()
        self.assertEqual(tx['id'], result['id'])
        self.assertEqual(self.runtime.store.read(tx['profile']), self.install['profile'])
        self.assertEqual(bootstrap.LocalQA.bound(tx, os.getuid()).asset(self.catalog['engine']), self.raw)
        with self.assertRaises(ValueError):
            self.runtime.qa_command('qa-cancel', {'stage': str(self.stage)})
        self.write(sha(self.raw), b'changed')
        self.runtime.worker()
        self.assertEqual(self.runtime.transaction()['phase'], 'recovery-required')
        self.assertTrue(all(c.args[0] == 'verify' for c in self.verifier.call_args_list))

    def test_engine_must_acknowledge_private_stage_before_reservation(self):
        from system_updater import cli
        self.select()
        self.check()
        self.runtime.handle('install', self.install)
        engine = self.runtime.save(self.runtime.transaction(), 'handoff')
        io = Mock()
        io.offer.return_value = dict(canInstall=True, release=engine['release'])
        request = dict(operation=engine['id'], qaStage=engine['qaStage'])
        with patch.object(bootstrap, 'Bootstrap', return_value=self.runtime), patch.object(cli, 'Manager') as manager:
            for invalid in ({'operation':engine['id']}, dict(request, qaStage={})):
                with self.assertRaises(ValueError):
                    cli.engine_request('engine-health', invalid, self.runtime.product, io)
            io.offer.assert_not_called()
            ready = cli.engine_request('engine-health', request, self.runtime.product, io)
            self.assertTrue(ready['ready'])
            cli.engine_request('engine-reserve', request, self.runtime.product, io)
            manager.return_value.install.assert_called_once_with(
                'no-root', engine['release'], self.install['profile'], operation=engine['id'], local_qa=True)

    def test_no_rpc_selection_or_user_url(self):
        for method in ('qa-stage', 'qa-cancel', 'qa-install'):
            with self.assertRaises(ValueError):
                self.runtime.handle(method, self.request)
        for change in (dict(stage=str(self.stage)+'/../other'), dict(url='file:///abc'),
                       dict(profile={}), dict(edition='root'), dict(catalogSha256='0'*64)):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.runtime.qa_command('qa-stage', dict(self.request, **change))
        self.verifier.assert_not_called()

    def test_reject_untrusted_or_incompatible_offer(self):
        for target, change in ((self.catalog, dict(schema=1)), (self.candidate, dict(notes='Public release')),
                               (self.components[0], dict(application='other')), (self.components[1], dict(version='0.9.9')),
                               (self.summary, dict(release='v2.0.0')), (self.catalog['engine'], dict(version='2.0.0'))):
            with self.subTest(change=change), patch.dict(target, change), self.assertRaises(ValueError):
                self.select()
        self.verifier.side_effect = ValueError('Signature rejected')
        with self.assertRaisesRegex(ValueError, 'Signature rejected'):
            self.select()
        self.assertIsNone(self.runtime.store.read('qa-window'))

    def test_reject_substitution_and_never_fetch_an_alternate(self):
        self.select()
        helper = self.stage/sha(b'helper')
        helper.chmod(0o644)
        with self.assertRaises(ValueError):
            self.check()
        helper.unlink()
        helper.symlink_to(self.stage/sha(b'home'))
        with self.assertRaises(OSError):
            self.check()
        helper.unlink()
        with self.assertRaises(ValueError):
            self.check()
        self.write(helper.name, b'HELPER')
        with self.assertRaises(ValueError):
            self.check()
        self.assertFalse(self.runtime.store.read('qa-window')['checked'])
        self.assertTrue(all(c.args[0] == 'verify' for c in self.verifier.call_args_list))

    def test_expiry_restart_and_explicit_cancel_restore_normal_check(self):
        for event in ('expiry', 'restart', 'cancel'):
            self.select()
            self.check()
            if event == 'cancel':
                with self.assertRaises(ValueError):
                    self.runtime.qa_command('qa-cancel', {'stage': str(self.stage)[:-1]+'2'})
                for _ in range(2):
                    self.assertEqual(self.runtime.qa_command('qa-cancel', {'stage': str(self.stage)}), {'state':'closed'})
            else:
                if event == 'expiry':
                    self.clock[1] += 300
                else:
                    self.clock[0] = 'other-boot'
                with self.assertRaises(ValueError):
                    self.runtime.handle('install', self.install)
            with patch.object(bootstrap, 'policy', return_value={'proof':{}, 'catalog':self.catalog}) as online:
                self.check()
                online.assert_called_once_with('offer', code=self.runtime.code)
            self.assertIsNone(self.runtime.store.read('qa-window'))

    def test_product_stage_bound_to_the_same_operation_and_proof(self):
        self.select()
        self.check()
        self.runtime.handle('install', self.install)
        engine = self.runtime.save(self.runtime.transaction(), 'complete')
        candidate = dict(self.candidate, proof={'bootstrap':engine['proof'], 'variant':engine['variant']})
        product = dict(edition='no-root', id=engine['id'], candidate=candidate, phase='downloading', localQA=True)
        store = self.runtime.product
        device = Device(store, uid=os.getuid())
        for method in ('require_normal_root', 'require_graphics', 'graphics_resolution', 'require_components',
                       'integrity', '_verify_release', 'inspect', 'cache_bytes', 'atomic'):
            setattr(device, method, Mock())
        device.fetch = Mock(side_effect=AssertionError('unexpected network'))
        from system_updater.support.package import NO_ROOT_RIBBON
        empty = {NO_ROOT_RIBBON: None}
        device.companion_targets = Mock(return_value=(empty, empty))
        store.write('transaction', {k:v for k,v in product.items() if k != 'localQA'})
        with self.assertRaisesRegex(ValueError, 'handoff mismatch'):
            device.prepare(candidate, self.prior)
        store.write('transaction', dict(product, id='d'*32))
        with self.assertRaises(ValueError):
            device.prepare(candidate, self.prior)
        store.write('transaction', product)
        self.write(sha(b'home'), b'junk')
        with self.assertRaises(ValueError):
            device.prepare(candidate, self.prior)
        self.write(sha(b'home'), b'home')
        device.prepare(candidate, self.prior)
        self.assertEqual([c.args[1] for c in device.atomic.call_args_list], [b'home', b'helper'])
        device.fetch.assert_not_called()
