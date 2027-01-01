"""Neither legacy pin nor preliminary tests authorize a clean release."""
import hashlib
import json
from unittest import TestCase
from unittest.mock import patch

from homebrew.transition import compatibility as gate
from cytv import package_identity as ids


class PairApproval(TestCase):
    def test_preflight_separate_from_signed_result(self):
        record = json.loads(gate.RECORD.read_bytes())
        self.assertEqual((record['home_id'], record['helper_id']), (ids.HOME, ids.HELPER))
        with self.assertRaises((ValueError, KeyError)):
            gate.check_preflight({'release': '0.0.0'}, b'', record)

    def test_update_and_rollback_must_name_all_exact_inputs(self):
        sha = lambda raw: hashlib.sha256(raw).hexdigest()
        versions = dict(release='2.0.0', home='1.0.0', helper='1.0.0')
        files = {ids.HOME + '_1.0.0_all.ipk': b'home', ids.HELPER + '_1.0.0_arm.ipk': b'helper'}
        build = dict(tag='v2.0.0', versions=versions, product_schema=2, build_source_commit='a'*40,
                     acceptance_build='25:2')
        result = dict(build='25:2', helper_sha256=sha(b'helper'), home_sha256=sha(b'home'),
                      rollback_home_sha256=sha(b'old'), rollback_helper_sha256=sha(b'prior'),
                      signed_update=True, rollback=True, layout_preserved=True, preferences_preserved=True,
                      pairing_preserved=True, home_after_update=True, home_after_rollback=True)
        record = dict(rollback_sha256=sha(b'old'),prior_helper_sha256=sha(b'prior'))
        plan = dict(version='2.0.0', acceptance_build='25:2', build=dict(run_id=25, attempt=2, source='a'*40))
        def verify(evidence, candidate=build):
            data = [json.dumps(record).encode(), json.dumps(dict(plan,clean_pair_acceptance=evidence)).encode()]
            with patch.object(gate, 'check_preflight'), patch.object(gate.Path, 'read_bytes', side_effect=data):
                gate.verify_approval(candidate, files)
        verify(result)
        for key in result:
            with self.subTest(key=key), self.assertRaises(ValueError):
                verify(dict(result, **{key: False}))
        with self.assertRaises(ValueError):
            verify(result, dict(build, acceptance_build='25:1'))

        record['overlay_id'] = ids.HOME_OVERLAY
        files.update({ids.HOME + '_1.0.0_720p_all.ipk': b'home hd',
                      ids.HOME_OVERLAY + '_1.0.0_all.ipk': b'overlay',
                      ids.HOME_OVERLAY + '_1.0.0_720p_all.ipk': b'overlay hd'})
        def read_component(slot, raw):
            app = {'overlay':ids.HOME_OVERLAY, 'launcher':ids.HOME, 'helper':ids.HELPER}
            return app[slot.split('.')[0].split('-')[0]], '1.0.0'
        with patch('cytv.unified_no_root.verify_split_package', side_effect=read_component):
            with self.assertRaisesRegex(ValueError, 'acceptance evidence'):
                verify(result)
            result.update(overlay_sha256=sha(b'overlay'), overlay_720p_sha256=sha(b'overlay hd'),
                          home_720p_sha256=sha(b'home hd'))
            verify(result)
            for key in ('overlay_sha256', 'overlay_720p_sha256', 'home_720p_sha256'):
                with self.subTest(key=key), self.assertRaisesRegex(ValueError, 'acceptance evidence'):
                    verify(dict(result, **{key: sha(b'other')}))
            del files[ids.HOME_OVERLAY + '_1.0.0_720p_all.ipk']
            with self.assertRaisesRegex(ValueError, 'Missing candidate'):
                verify(result)

    def test_prepare_review_checks_graphics_and_never_grants_approval(self):
        import tempfile
        from pathlib import Path
        from cytv import package, unified_no_root
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            hashes = {}
            for name in unified_no_root.SPLIT_NAMES:
                helper, overlay = name == 'helper.ipk', name.startswith('overlay')
                app = ids.HELPER if helper else ids.HOME_OVERLAY if overlay else ids.HOME
                version = ids.HELPER_VERSION if helper else ids.HOME_VERSION
                info = dict(id=app, version=version, cytvTripleOTA=1, cytvSplitOverlay=1, visible=not overlay)
                prefix = 'usr/palm/applications/' + app + '/'
                files, services = {}, []
                if not helper:
                    info.update(resolution='1280x720' if '720p' in name else '1920x1080',
                                defaultWindowType='overlay' if overlay else 'card', transparent=overlay)
                    files[prefix+'apps.js'] = b'window.TV_APPS = {apps:[],inputs:[]};\n'
                    files[prefix+('split-overlay.js' if overlay else 'split-card.js')] = b'fixture'
                if not overlay:
                    info['cytvTwoPackage'] = True
                    service = ids.HELPER_SERVICE if helper else ids.HOME_SERVICE
                    services.append(service)
                    folder = 'usr/palm/services/' + service + '/'
                    files[folder+'services.json'] = json.dumps(dict(id=service)).encode()
                    files[folder+'package.json'] = json.dumps(dict(name=service, main='service.js', version=version)).encode()
                    files[folder+'service.js'] = b'fixture'
                files[prefix+'appinfo.json'] = json.dumps(info).encode()
                files['usr/palm/packages/' + app + '/packageinfo.json'] = json.dumps(
                    dict(id=app,app=app,version=version,services=services)).encode()
                raw = package.ipk(app, version, files, architecture='arm' if helper else 'all')
                (root/name).write_bytes(raw)
                hashes[name] = hashlib.sha256(raw).hexdigest()
            manifest = root/'manifest.json'
            manifest.write_text(json.dumps(unified_no_root.split_manifest(hashes)))
            original = manifest.read_bytes()
            result = gate.prepare_review(root)
            self.assertEqual(set(result), {'candidate_hashes','candidate_archive_sha256','release','overlay_id'})
            self.assertEqual(len(result['candidate_hashes']), 5)
            self.assertEqual(result['candidate_hashes']['overlay_720p_sha256'], hashes['overlay-720p.ipk'])
            from homebrew.transition import release
            catalog = root/'catalog'
            names = json.loads((gate.ROOT/release.CANDIDATE).read_bytes())['sha256']
            assets = {k:k.encode() for k in names if not k.startswith('packages/click.cytv.')}
            assets.update({'ipk/overlay.json':b'overlay', 'ipk/overlay.png':b'icon',
                           'packages/click.cytv.installer_1.0.0_all.ipk':b'installer',
                           'packages/click.cytv.setup_1.0.0_all.ipk':b'setup',
                           'packages/click.cytv.home_'+ids.HOME_VERSION+'_all.ipk':(root/'launcher.ipk').read_bytes(),
                           'packages/click.cytv.overlay_'+ids.HOME_VERSION+'_all.ipk':(root/'overlay.ipk').read_bytes(),
                           'packages/click.cytv.helper_'+ids.HELPER_VERSION+'_arm.ipk':(root/'helper.ipk').read_bytes(),
                           'build.json':json.dumps(dict(release=result['release'], source='a'*40)).encode()})
            def stage():
                for path, data in assets.items():
                    (catalog/path).parent.mkdir(exist_ok=True, parents=True)
                    (catalog/path).write_bytes(data)
                (catalog/'SHA256SUMS').write_text(''.join(
                    f'{release.digest(assets[k])}  {k}\n' for k in sorted(assets)))
            stage()
            self.assertEqual(len(gate.prepare_review(root, catalog)['catalog_candidate']['sha256']), 17)
            assets['packages/click.cytv.overlay_'+ids.HOME_VERSION+'_all.ipk'] = b'changed'
            stage()
            with self.assertRaisesRegex(ValueError, 'differs from the Desktop'):
                gate.prepare_review(root, catalog)
            self.assertEqual(manifest.read_bytes(), original)
            (root/'overlay-720p.ipk').write_bytes((root/'overlay.ipk').read_bytes())
            with self.assertRaisesRegex(ValueError, 'manifest differs'):
                gate.prepare_review(root)
            hashes['overlay-720p.ipk'] = hashes['overlay.ipk']
            manifest.write_text(json.dumps(unified_no_root.split_manifest(hashes)))
            with self.assertRaisesRegex(ValueError, 'Unexpected unified'):
                gate.prepare_review(root)
