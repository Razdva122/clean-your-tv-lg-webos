import importlib.util
import contextlib
import io
from pathlib import Path
import unittest
import json
import os
import subprocess
import sys
import tempfile
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]


class CIScope(unittest.TestCase):
    def test_visual_assets_use_ui_checks_without_device_recovery_or_emulation(self):
        spec = importlib.util.spec_from_file_location('ci_scope', ROOT/'scripts/ci-scope.py')
        scope = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(scope)
        for path in ('launcher/style.css', 'root-edition/ui/logo.svg', 'updater-app/font.woff2'):
            with self.subTest(path=path):
                self.assertEqual(scope.components([path]), {'ui', 'preview'})
        for path in ('native/prototype/filter.c', 'root-edition/input/evdev.py',
                     'updater-service/service.js', 'system-updater/service.py'):
            with self.subTest(path=path):
                self.assertIn('tv', scope.components([path]))
        self.assertEqual(scope.components(['shared-unknown.py']), set(scope.COMPONENTS))

    @patch.dict(os.environ, {'GITHUB_REPOSITORY': 'owner/repo'})
    def test_full_candidate_is_an_explicit_same_repository_release_branch_freeze(self):
        spec = importlib.util.spec_from_file_location('ci_scope', ROOT/'scripts/ci-scope.py')
        scope = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(scope)
        event = {'inputs': {'full_candidate': True}, 'repository': {'full_name': 'owner/repo'}}
        plan = {'version': '1.1.0', 'acceptance': ''}
        self.assertTrue(scope.build_installers(event, 'workflow_dispatch', 'refs/heads/release/next', plan, '1.1.0', '1.0.0', True))
        for ref in ('refs/heads/main', 'refs/heads/codex/draft', 'refs/tags/v1.1.0'):
            with self.subTest(ref=ref):
                self.assertFalse(scope.build_installers(event, 'workflow_dispatch', ref, plan, '1.1.0', '1.0.0', True))
        self.assertFalse(scope.build_installers(event, 'push', 'refs/heads/release/next', plan, '1.1.0', '1.0.0', True))

    def test_draft_scope_retains_each_affected_safety_group(self):
        spec = importlib.util.spec_from_file_location('ci_scope', ROOT/'scripts/ci-scope.py')
        scope = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(scope)
        for path, expected in (
            ('scripts/support_review.py', {'setup'}),
            ('cytv/operations.py', {'installer', 'android', 'setup'}),
            ('launcher/style.css', {'ui', 'preview'}),
            ('native/prototype/filter.c', {'tv', 'installer', 'setup'}),
            ('shared-unknown.py', set(scope.COMPONENTS)),
        ):
            with self.subTest(path=path), patch.object(scope, 'git', return_value=(path + '\0').encode()):
                self.assertEqual(scope.draft_components(), expected)
        with patch.object(scope, 'git', side_effect=subprocess.CalledProcessError(1, ['git'])):
            self.assertEqual(scope.draft_components(), set(scope.COMPONENTS))

    def test_theme_catalog_changes_select_preview_checks(self):
        spec = importlib.util.spec_from_file_location('ci_scope', ROOT/'scripts/ci-scope.py')
        scope = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(scope)
        for name in ('showcase/registry/example.json', 'showcase/order.json',
                     'scripts/check-theme-submissions.cjs', 'tests/showcase/registry.cjs'):
            with self.subTest(name=name):
                self.assertEqual(scope.components([name]), {'preview'})

    @patch.dict(os.environ, {'GITHUB_REPOSITORY': 'owner/repo'})
    def test_manual_draft_build_produces_installers_without_claiming_acceptance(self):
        spec = importlib.util.spec_from_file_location('ci_scope', ROOT/'scripts/ci-scope.py')
        scope = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(scope)
        plan = {'version': '1.1.0', 'acceptance': ''}
        event = {'inputs': {'test_build': 'true'}, 'repository': {'full_name': 'owner/repo'}}
        self.assertTrue(scope.build_installers(event, 'workflow_dispatch',
            'refs/heads/release/next', plan, '1.1.0', '1.0.3', True))
        self.assertFalse(scope.is_candidate(plan, '1.1.0', '1.0.3'))
        self.assertFalse(scope.build_installers({}, 'push', 'refs/heads/release/next', plan, '1.1.0', '1.0.3', True))
        for kind, ref, inputs, version, notes in (
            ('pull_request', 'refs/heads/release/next', event, '1.1.0', True),
            ('workflow_dispatch', 'refs/heads/main', event, '1.1.0', True),
            ('workflow_dispatch', 'refs/heads/feature', {}, '1.1.0', True),
            ('workflow_dispatch', 'refs/heads/release/next', {}, '1.1.0', True),
            ('workflow_dispatch', 'refs/heads/release/next', {'inputs': {'test_build': 'false'}}, '1.1.0', True),
            ('workflow_dispatch', 'refs/heads/release/next', event, '1.0.3', True),
            ('workflow_dispatch', 'refs/heads/release/next', event, '1.1.0', False),
        ):
            with self.subTest(kind=kind, ref=ref, inputs=inputs, version=version, notes=notes):
                self.assertFalse(scope.build_installers(inputs, kind, ref, plan, version, '1.0.3', notes))

    def test_builds_require_dispatch_even_after_product_or_metadata_changes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            def git(*args):
                return subprocess.check_output(['git', *args], cwd=root, text=True, stderr=subprocess.DEVNULL).strip()
            def commit(message):
                git('add', '.'); git('commit', '-m', message)
                return git('rev-parse', 'HEAD')
            git('init', '-b', 'main')
            git('config', 'user.name', 'CI test')
            git('config', 'user.email', 'ci@example.invalid')
            (root / 'release-versions.json').write_text('{"release":"1.0.0"}')
            base = commit('published')
            git('update-ref', 'refs/remotes/origin/main', base)
            git('checkout', '-b', 'release/next')
            (root / 'docs').mkdir()
            (root / 'docs/RELEASE-1.1.0.md').write_text('candidate')
            (root / 'release-versions.json').write_text('{"release":"1.1.0"}')
            plan = {'version': '1.1.0', 'acceptance': ''}
            (root / 'release-plan.json').write_text(json.dumps(plan))
            (root / 'product.js').write_text('built product')
            source = commit('prepared candidate')
            event_path, output = root / '.git/event.json', root / '.git/output'
            env = {**os.environ, 'GITHUB_EVENT_NAME': 'push', 'GITHUB_REF': 'refs/heads/release/next',
                   'GITHUB_EVENT_PATH': str(event_path), 'GITHUB_OUTPUT': str(output), 'CI_FULL_SUITE': 'false'}
            def route(event, **updates):
                output.write_text('')
                event_path.write_text(json.dumps(event))
                subprocess.check_output([sys.executable, str(ROOT / 'scripts/ci-scope.py')], cwd=root, env={**env, **updates})
                return dict(line.split('=') for line in output.read_text().splitlines())
            self.assertEqual(route({'before': base, 'after': source})['installers'], 'false')
            draft_event = {'inputs': {'test_build': 'true'}, 'repository': {'full_name': 'owner/repo'}}
            draft_env = {'GITHUB_EVENT_NAME': 'workflow_dispatch', 'GITHUB_REF': 'refs/heads/codex/rc-fix', 'GITHUB_REPOSITORY': 'owner/repo'}
            draft = route(draft_event, **draft_env)
            self.assertEqual(draft['installers'], 'true', 'explicit branch feedback builds must not wait for PR integration')
            self.assertEqual(draft['candidate'], 'false', 'draft branch builds cannot claim release acceptance')
            def platforms(result):
                return [row['os'] for row in json.loads(result['desktop_matrix'])]
            ordinary = ['windows-latest', 'ubuntu-22.04']
            self.assertEqual(platforms(draft), ordinary)
            requested = dict(draft_event, inputs={'test_build': 'true', 'draft_arm64': 'true'})
            feedback = route(requested, **draft_env)
            self.assertEqual(platforms(feedback), ordinary + ['macos-15'])
            self.assertEqual(feedback['full'], 'false')
            self.assertEqual(route(dict(draft_event, inputs={'draft_arm64': 'true'}),
                                   **draft_env)['installers'], 'false')
            for ref, payload, kind in (
                ('refs/heads/codex/rc-fix', {}, 'workflow_dispatch'),
                ('refs/heads/codex/rc-fix', {'inputs': {'test_build': 'false'}, 'repository': {'full_name': 'owner/repo'}}, 'workflow_dispatch'),
                ('refs/tags/v1.1.0', draft_event, 'workflow_dispatch'),
                ('refs/pull/1/merge', draft_event, 'workflow_dispatch'),
                ('refs/heads/main', draft_event, 'workflow_dispatch'),
                ('refs/heads/codex/rc-fix', {'before': base, 'after': source}, 'push'),
                ('refs/heads/codex/rc-fix', {'inputs': {'test_build': True}, 'repository': {'full_name': 'other/repo'}}, 'workflow_dispatch'),
            ):
                with self.subTest(ref=ref, payload=payload, kind=kind):
                    rejected = route(payload, GITHUB_EVENT_NAME=kind, GITHUB_REF=ref, GITHUB_REPOSITORY='owner/repo')
                    self.assertEqual(rejected['installers'], 'false')
                    self.assertEqual(rejected['candidate'], 'false')
            plan.update(build={'run_id': 42, 'attempt': 1, 'source': source}, acceptance='Controls observed', acceptance_build='42:1')
            (root / 'release-plan.json').write_text(json.dumps(plan))
            pinned = commit('pin and evidence')
            draft = route(draft_event, **draft_env)
            self.assertEqual(draft['installers'], 'true', 'explicit draft builds do not reuse the selected release pin')
            self.assertEqual(draft['candidate'], 'false', 'even accepted release metadata cannot make another branch a candidate')
            result = route({'before': source, 'after': pinned})
            self.assertEqual(result['installers'], 'false')
            self.assertEqual(result['tv'], 'false')
            frozen_event = {'inputs': {'full_candidate': 'true'}, 'repository': {'full_name': 'owner/repo'}}
            frozen = route(frozen_event, GITHUB_EVENT_NAME='workflow_dispatch', GITHUB_REPOSITORY='owner/repo')
            self.assertEqual(frozen['installers'], 'true', 'explicit freeze must build even with an equivalent old pin')
            self.assertEqual(frozen['full'], 'true')
            self.assertEqual(platforms(frozen), ordinary + ['macos-15', 'macos-15-intel'])
            import runpy
            required = runpy.run_path(str(ROOT / 'scripts/release-flow.py'))['BUILD_JOBS']
            names = {'build ({os}, {asset}, {binary})'.format(**row)
                     for row in json.loads(frozen['desktop_matrix'])}
            self.assertEqual(names, {name for name in required if name.startswith('build (')})
            validation = route(frozen_event, GITHUB_EVENT_NAME='workflow_dispatch',
                               GITHUB_REPOSITORY='owner/repo', CI_FULL_SUITE='true')
            self.assertEqual([row['engines'] for row in json.loads(validation['heic_matrix'])],
                             ['chromium,firefox', 'webkit,chromium'])
            quick = route(draft_event, **draft_env, CI_QUICK_SUITE='true')
            self.assertEqual({name for name in ('ui', 'tv', 'installer', 'setup', 'android', 'preview') if quick[name] == 'true'}, {'ui', 'tv', 'installer', 'android', 'setup', 'preview'})
            self.assertEqual(quick['full'], 'false')
            self.assertEqual(platforms(quick), ordinary)
            self.assertEqual([row['engines'] for row in json.loads(quick['heic_matrix'])], ['chromium,firefox'])
            self.assertEqual(frozen['arm64_queue'], 'false')
            worker = root / '.github/workflows/cytv-arm64.yml'
            worker.parent.mkdir(parents=True)
            worker.write_text('name: first deployment')
            git('update-ref', 'refs/remotes/origin/main', commit('install dispatch workflow on main'))
            # Keep the published version behind the prepared candidate in the fixture.
            (root / 'release-versions.json').write_text('{"release":"1.2.0"}')
            plan['version'] = '1.2.0'
            (root / 'release-plan.json').write_text(json.dumps(plan))
            (root / 'docs/RELEASE-1.2.0.md').write_text('next candidate')
            routed = route(frozen_event, GITHUB_EVENT_NAME='workflow_dispatch', GITHUB_REPOSITORY='owner/repo')
            self.assertEqual(routed['arm64_queue'], 'true')
            self.assertEqual(platforms(routed), ordinary + ['macos-15-intel'])
            self.assertEqual(platforms(route(draft_event, **draft_env)), ordinary)
            git('update-ref', 'refs/remotes/origin/main', base)
            (root / 'product.js').write_text('new input')
            changed = commit('new code')
            self.assertEqual(route({'before': pinned, 'after': changed})['installers'], 'false')
            event = {'pull_request': {'base': {'sha': base, 'ref': 'main'}, 'head': {'sha': changed, 'ref': 'release/next'}}}
            checks = route(event, GITHUB_EVENT_NAME='pull_request', GITHUB_REF='refs/pull/1/merge')
            self.assertEqual({name for name in ('tv','installer','setup','android','preview') if checks[name] == 'true'}, {'setup'})
            full = route(event, GITHUB_EVENT_NAME='pull_request', GITHUB_REF='refs/pull/1/merge', CI_FULL_SUITE='true')
            self.assertTrue(all(full[name] == 'true' for name in ('tv','installer','setup','android','preview')))

    def test_draft_branch_build_requires_explicit_same_repository_branch_dispatch(self):
        spec = importlib.util.spec_from_file_location('ci_scope', ROOT/'scripts/ci-scope.py')
        scope = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(scope)
        plan = {'version': '1.1.0', 'acceptance': ''}
        event = {'inputs': {'test_build': True}, 'repository': {'full_name': 'owner/repo'}}
        branch = 'refs/heads/codex/rc-fix'
        with patch.dict(os.environ, {'GITHUB_REPOSITORY': 'owner/repo'}):
            self.assertTrue(scope.build_installers(event, 'workflow_dispatch', branch, plan, '1.1.0', '1.0.3', True))
            for kind, ref, payload in (
                ('push', branch, event), ('pull_request', branch, event),
                ('workflow_dispatch', 'refs/tags/v1.1.0', event),
                ('workflow_dispatch', 'refs/pull/1/head', event),
                ('workflow_dispatch', 'refs/heads/', event),
                ('workflow_dispatch', 'refs/heads/main', event),
                ('workflow_dispatch', branch, {'repository': event['repository']}),
                ('workflow_dispatch', branch, {'inputs': {'test_build': 'false'}, 'repository': event['repository']}),
                ('workflow_dispatch', branch, {'inputs': {'test_build': True}, 'repository': {'full_name': 'other/repo'}}),
                ('workflow_dispatch', branch, {'inputs': {'test_build': True}}),
            ):
                with self.subTest(kind=kind, ref=ref, payload=payload):
                    self.assertFalse(scope.build_installers(payload, kind, ref, plan, '1.1.0', '1.0.3', True))

    def test_event_diff_handles_documentation_renames_and_full_release_tests(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            def git(*args):
                return subprocess.check_output(['git', *args], cwd=root, text=True).strip()
            git('init', '-b', 'main')
            git('config', 'user.name', 'CI test')
            git('config', 'user.email', 'ci@example.invalid')
            (root / 'README.md').write_text('before')
            git('add', '.'); git('commit', '-m', 'base')
            base = git('rev-parse', 'HEAD')
            (root / 'README.md').write_text('after')
            git('commit', '-am', 'docs')
            docs = git('rev-parse', 'HEAD')
            event = root / 'event.json'
            output = root / 'output'
            env = {**os.environ, 'GITHUB_EVENT_NAME': 'pull_request', 'GITHUB_REF': 'refs/pull/1/merge',
                   'GITHUB_EVENT_PATH': str(event), 'GITHUB_OUTPUT': str(output), 'CI_FULL_SUITE': 'false'}
            def route(head, full=False):
                event.write_text(json.dumps({'pull_request': {'base': {'sha': base}, 'head': {'sha': head}}}))
                subprocess.check_output([sys.executable, str(ROOT / 'scripts/ci-scope.py')], cwd=root,
                                        env={**env, 'CI_FULL_SUITE': str(full).lower()})
                return dict(line.split('=') for line in output.read_text().splitlines())
            self.assertEqual(route(docs)['setup'], 'true', 'README changes must run release metadata validation')
            full = route(docs, full=True)
            self.assertTrue(all(full[name] == 'true'
                                for name in ('tv', 'installer', 'android', 'setup', 'preview')))
            (root / 'android').mkdir()
            git('mv', 'README.md', 'android/stage.py')
            git('commit', '-m', 'move doc to runtime code')
            result = route(git('rev-parse', 'HEAD'))
            self.assertEqual(result['android'], 'true')
            self.assertEqual(result['tv'], 'false')

    def test_inventory_and_legacy_paths_keep_runtime_and_shared_safety(self):
        import runpy
        scope = runpy.run_path(str(ROOT / 'scripts/ci-scope.py'))
        route = scope['components']
        self.assertEqual(route(['native/service/app-inventory.js']),
                         {'tv-runtime', 'installer', 'setup'})
        self.assertEqual(route(['sync-apps.py']), {'installer', 'setup'})
        self.assertEqual(route(['lgtv.py']), {'installer', 'android', 'setup'})
        for path in ('native/service/service.js', 'native/app/native.js',
                     'native/prototype/filter.c', 'root-edition/input/evdev.py',
                     'root-edition/service/service.js', 'updater-service/service.js'):
            with self.subTest(path=path):
                self.assertIn('tv', route([path]))
        for path in ('package.json', 'package-lock.json', 'scripts/test.sh',
                     'scripts/ci-scope.py', '.github/workflows/tests.yml',
                     'theme-api/runtime.js', 'unknown.py'):
            self.assertEqual(route([path]), set(scope['COMPONENTS']))
        self.assertIn('tv', route(['native/service/app-inventory.js', 'launcher/app.js']))
        self.assertEqual(route(['docs/development/README.md']), set())
        self.assertEqual(route(['release-plan.json']), {'setup'})

    def test_runtime_outputs_cover_leaf_metadata_unknown_and_full(self):
        import runpy
        scope = runpy.run_path(str(ROOT / 'scripts/ci-scope.py'))
        event = {'pull_request': {'base': {'sha': 'a' * 40, 'ref': 'release/next'},
                                  'head': {'sha': 'b' * 40, 'ref': 'codex/fix'}}}
        with tempfile.TemporaryDirectory() as directory:
            event_path, output = Path(directory) / 'event.json', Path(directory) / 'output'
            event_path.write_text(json.dumps(event))
            env = dict(GITHUB_EVENT_PATH=str(event_path), GITHUB_OUTPUT=str(output),
                       GITHUB_EVENT_NAME='pull_request', CI_QUICK_SUITE='false')
            for path, full, enabled in (
                ('native/service/app-inventory.js', 'false',
                 {'any', 'runtime', 'tv_runtime', 'installer', 'setup'}),
                ('release-plan.json', 'false', {'any', 'setup'}),
                ('tests/setup/test_reviewed_feedback.py', 'false', {'any', 'setup'}),
                ('tests/updates/sample.cjs', 'false', {'any', 'runtime', 'tv', 'setup', 'browser_core'}),
                ('launcher/style.css', 'false', {'any', 'runtime', 'ui', 'preview', 'browser_core'}),
                ('android/app/build.gradle', 'false', {'any', 'runtime', 'android'}),
                ('android/app/src/main/java/com/cleanyourtv/android/MainActivity.kt', 'false',
                 {'any', 'runtime', 'android'}),
                *((f'android/app/src/main/assets/ui/{name}', 'false',
                   {'any', 'runtime', 'android', 'browser_core'})
                  for name in ('app.js', 'translations.js', 'index.html', 'style.css')),
                ('android/tests/auto-recovery-journey.cjs', 'false',
                 {'any', 'runtime', 'android', 'browser_core'}),
                ('android/tests/recovery-action.cjs', 'false',
                 {'any', 'runtime', 'android', 'browser_core'}),
                ('android/tests/restart-result.cjs', 'false',
                 {'any', 'runtime', 'android', 'browser_core'}),
                ('android/tests/ui.cjs', 'false',
                 {'any', 'runtime', 'android', 'browser_core'}),
                ('android/tests/localization.cjs', 'false',
                 {'any', 'runtime', 'android', 'browser_core'}),
                ('tests/root-decoder-ui.cjs', 'false', {'any', 'runtime', 'preview'}),
                ('docs/development/README.md', 'false', set()),
                ('shared.json', 'false', {'any', 'runtime', 'ui', 'tv',
                                        'tv_runtime', 'installer', 'android', 'setup', 'preview', 'browser_core'}),
                ('native/service/app-inventory.js', 'true',
                 {'any', 'runtime', 'ui', 'tv', 'tv_runtime',
                  'installer', 'android', 'setup', 'preview', 'browser_core'}),
            ):
                output.write_text('')
                with self.subTest(path=path, full=full), \
                     patch.dict(os.environ, {**env, 'CI_FULL_SUITE': full}), \
                     patch.dict(scope['main'].__globals__, git=lambda *args: (path + '\0').encode()):
                    with contextlib.redirect_stdout(io.StringIO()):
                        scope['main']()
                result = dict(line.split('=') for line in output.read_text().splitlines())
                self.assertEqual({name for name, value in result.items() if value == 'true'}, enabled)
                matrix = json.loads(result['runtime_matrix'])
                expected = [{'os': 'ubuntu-latest', 'shard': i} for i in range(1, 5)]
                heic = json.loads(result['heic_matrix'])
                self.assertEqual([row['os'] for row in heic], ['ubuntu-24.04'] +
                                 (['macos-latest'] if full == 'true' else []))
                self.assertEqual(matrix, expected)

    def test_windows_fixture_pr_routing(self):
        import runpy
        scope = runpy.run_path(str(ROOT / 'scripts/ci-scope.py'))
        event = {'pull_request': {'base': {'sha': 'a' * 40, 'ref': 'release/next'},
                                  'head': {'sha': 'b' * 40, 'ref': 'codex/fix'}}}
        with tempfile.TemporaryDirectory() as directory:
            event_path, output = Path(directory) / 'event.json', Path(directory) / 'output'
            env = dict(GITHUB_EVENT_PATH=str(event_path), GITHUB_OUTPUT=str(output),
                       GITHUB_EVENT_NAME='pull_request', CI_FULL_SUITE='false', CI_QUICK_SUITE='false')
            def route(path):
                event_path.write_text(json.dumps(event))
                output.write_text('')
                with patch.dict(os.environ, env), contextlib.redirect_stdout(io.StringIO()), \
                     patch.dict(scope['main'].__globals__, git=lambda *args: (path + '\0').encode()):
                    scope['main']()
                return dict(line.split('=') for line in output.read_text().splitlines())
            for path in ('cytv/python_runtime.py', 'tests/cytv/test_python_runtime.py',
                         'cytv/desktop.py', 'cytv/desktop_entry.py', 'cytv/gui.py',
                         'cytv/cli.py', 'tests/cytv/test_desktop_recovery.py',
                         'cytv/helper_startup.py', 'tests/cytv/test_helper_startup.py',
                         'cytv/operations.py', 'cytv/package.py', 'cytv/root_staging.py',
                         'cytv/state.py', 'cytv/storage.py', 'cytv/system_bootstrap.py',
                         'cytv/transport.py', 'cytv/power_off.py',
                         'tests/cytv/test_transport.py', 'tests/cytv/test_power_off.py',
                         'cytv/system_updater_remove.py', 'tests/cytv/test_system_updates.py',
                         'cytv/no_root_observer.py', 'cytv/root_no_root_handoff.py',
                         '.github/workflows/cytv-runtime.yml'):
                with self.subTest(path=path):
                    result = route(path)
                    self.assertEqual(result.get('windows_fixtures'), 'true')
                    self.assertEqual(result['installers'], 'false')
            for path in ('launcher/style.css', 'native/contracts/boot-proof.js',
                         'cytv/discovery.py',
                         'tests/cytv/test_no_root_integration.py', 'docs/development/README.md'):
                with self.subTest(path=path):
                    result = route(path)
                    self.assertEqual(result.get('windows_fixtures'), 'false')
                    self.assertEqual(result['installers'], 'false')
            workflow = (ROOT / '.github/workflows/cytv-runtime.yml').read_text()
            fixtures = workflow.split('  windows-fixtures:', 1)[1].split('  runtime:', 1)[0]
            for module in ('test_transport', 'test_power_off'):
                self.assertIn(module, fixtures.split())
            event['pull_request']['base']['ref'] = 'main'
            event['pull_request']['head']['ref'] = 'release/next'
            self.assertEqual(route('cytv/gui.py').get('windows_fixtures'), 'false')

    def test_weather_pr_routing_preserves_mixed_shared_and_full_coverage(self):
        import runpy
        scope = runpy.run_path(str(ROOT / 'scripts/ci-scope.py'))
        event = {'pull_request': {'base': {'sha': 'a' * 40, 'ref': 'release/next'},
                                  'head': {'sha': 'b' * 40, 'ref': 'codex/weather'}}}
        weather = ('launcher/weather-data.js', 'tests/weather/data.cjs',
                   'tests/weather/providers.cjs', 'tests/weather/ui.cjs')
        cases = (
            (weather, False, {'weather'}),
            ((*weather, 'docs/i18n/en.md'), False, {'weather', 'preview'}),
            ((*weather, 'root-edition/install_device.py'), False,
             {'weather', 'tv', 'installer', 'setup', 'browser-core'}),
            ((*weather, 'package-lock.json'), False, {'weather', *scope['COMPONENTS']}),
            (('launcher/weather-transport.js',), False, {'tv', 'installer', 'setup', 'preview', 'browser-core'}),
            (weather, True, set(scope['COMPONENTS'])),
        )
        with tempfile.TemporaryDirectory() as directory:
            event_path, output = Path(directory) / 'event.json', Path(directory) / 'output'
            event_path.write_text(json.dumps(event))
            env = dict(GITHUB_EVENT_PATH=str(event_path), GITHUB_OUTPUT=str(output),
                       GITHUB_EVENT_NAME='pull_request', CI_QUICK_SUITE='false')
            for paths, full, expected in cases:
                output.write_text('')
                changed_paths = (chr(0).join(paths) + chr(0)).encode()
                with self.subTest(paths=paths, full=full), \
                     patch.dict(os.environ, {**env, 'CI_FULL_SUITE': str(full).lower()}), \
                     patch.dict(scope['main'].__globals__, git=lambda *args: changed_paths):
                    with contextlib.redirect_stdout(io.StringIO()):
                        scope['main']()
                result = dict(line.split('=', 1) for line in output.read_text().splitlines())
                checked = {'weather', *(name.replace('-', '_') for name in scope['COMPONENTS'])}
                self.assertEqual({name for name in checked if result.get(name) == 'true'},
                                 {name.replace('-', '_') for name in expected})

    def test_preview_test_changes_select_the_preview_runner(self):
        import runpy
        route = runpy.run_path(str(ROOT / 'scripts/ci-scope.py'))['components']
        for path in ('tests/home-presentation-ui.cjs', 'tests/home-card-ui.cjs',
                     'tests/root-decoder-ui.cjs',
                     'tests/preview-presentation-ui.cjs', 'tests/themes/ribbon-reference-ui.cjs',
                     'tests/themes/ribbon-edit-ui.cjs', 'tests/showcase/registry.cjs',
                     'tests/showcase/submission-security.cjs', 'tests/showcase/remote.cjs',
                     'tests/preview-bridge.cjs', 'tests/preview-themes-ui.cjs', 'tests/test_preview.py'):
            with self.subTest(path=path):
                self.assertEqual(route([path]), {'preview'})

    def test_document_inputs_route_to_their_consumers_on_pr_and_main(self):
        import runpy
        scope = runpy.run_path(str(ROOT / 'scripts/ci-scope.py'))
        base, head = 'a' * 40, 'b' * 40
        event_scopes = (
            ('pull_request', 'refs/pull/1/merge',
             {'pull_request': {'base': {'sha': base, 'ref': 'release/next'},
                               'head': {'sha': head, 'ref': 'codex/docs'}}}),
            ('push', 'refs/heads/main', {'before': base, 'after': head}),
        )
        cases = (
            # Both 9185293c and 074109f2 changed this pair.
            (('docs/COMPATIBILITY.md', 'docs/compatibility-reports.json'), {'preview'}),
            (('docs/COMPATIBILITY.md',), {'preview'}),
            (('docs/compatibility-reports.json',), {'preview'}),
            (('README.md',), {'setup', 'preview'}),
            (('docs/COMPONENTS.md',), {'setup'}),
            (('homebrew/README.md',), {'setup'}),
            (('LICENSE',), {'installer', 'preview'}),
            (('THIRD_PARTY_NOTICES.md',), {'installer', 'preview'}),
            (('android/app/src/main/assets/ui/guide/README.md',), {'installer'}),
            (('docs/development/README.md',), set()),
        )
        with tempfile.TemporaryDirectory() as directory:
            event_path, output = Path(directory) / 'event.json', Path(directory) / 'output'
            for kind, ref, event in event_scopes:
                event_path.write_text(json.dumps(event))
                env = dict(GITHUB_EVENT_NAME=kind, GITHUB_REF=ref,
                           GITHUB_EVENT_PATH=str(event_path), GITHUB_OUTPUT=str(output),
                           CI_QUICK_SUITE='false', CI_FULL_SUITE='false')
                for paths, expected in cases:
                    output.write_text('')
                    changed_paths = (chr(0).join(paths) + chr(0)).encode()
                    with self.subTest(kind=kind, paths=paths), patch.dict(os.environ, env), \
                         patch.dict(scope['main'].__globals__, git=lambda *args: changed_paths), \
                         contextlib.redirect_stdout(io.StringIO()):
                        scope['main']()
                        result = dict(line.split('=', 1) for line in output.read_text().splitlines())
                        self.assertEqual({name for name in scope['COMPONENTS']
                                          if result[name.replace('-', '_')] == 'true'}, expected)

    def test_routes_changes_and_shared_dependencies(self):
        path = ROOT / 'scripts/ci-scope.py'
        self.assertTrue(path.exists(), 'Component routing is missing')
        spec = importlib.util.spec_from_file_location('ci_scope', path)
        scope = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(scope)
        cases = [
            (['README.md', 'docs/INSTALL.md', 'android/README.md'], {'setup', 'preview'}),
            (['docs/INSTALL.md', 'android/README.md'], set()),
            (['launcher/app.js'], {'tv', 'installer', 'setup', 'preview'}),
            (['native/service/service.js'], {'tv', 'installer', 'setup'}),
            (['root-edition/ui/main.js'], {'tv', 'installer', 'setup', 'preview'}),
            (['root-edition/preview.py'], {'tv', 'installer', 'setup', 'preview'}),
            (['cytv/transport.py'], {'installer', 'android', 'setup'}),
            (['cytv/desktop.py'], {'installer'}),
            (['android/app/src/main/AndroidManifest.xml'], {'android'}),
            (['preview/settings.html'], {'preview'}),
            (['scripts/legacy-pages.py'], {'setup'}),
            (['homebrew/app/report-format.js'], {'installer', 'tv', 'setup', 'preview'}),
            (['docs/i18n/de.md'], {'preview'}),
            (['docs/launcher-classic.jpg'], {'preview'}),
            (['docs/launcher-liquid-glass.jpg'], {'preview'}),
            (['assets/brand/logo-dark.svg'], {'preview'}),
            (['preview/bridge.js'], {'preview'}),
            (['tests/preview-bridge.cjs'], {'preview'}),
            (['scripts/ci-scope.py'], set(scope.COMPONENTS)),
            (['new-component/main.py'], set(scope.COMPONENTS)),
            (['requirements.txt'], set(scope.COMPONENTS)),
            (['.gitignore'], set(scope.COMPONENTS)),
            (['docs/README.md', 'android/stage.py'], {'android'}),
        ]
        for paths, expected in cases:
            with self.subTest(paths=paths):
                self.assertEqual(scope.components(paths), expected)

    def test_only_final_new_release_is_a_candidate(self):
        path = ROOT / 'scripts/ci-scope.py'
        self.assertTrue(path.exists(), 'Candidate routing is missing')
        spec = importlib.util.spec_from_file_location('ci_scope', path)
        scope = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(scope)
        self.assertTrue(scope.is_candidate({'version': '1.0.2', 'acceptance': 'TV passed'}, '1.0.2', '1.0.1'))
        for plan, version, previous in [
            ({'version': None, 'acceptance': ''}, '1.0.1', '1.0.1'),
            ({'version': '1.0.2', 'acceptance': ''}, '1.0.2', '1.0.1'),
            ({'version': '1.0.2', 'acceptance': 'TV passed'}, '1.0.3', '1.0.1'),
            ({'version': '1.0.2', 'acceptance': 'TV passed'}, '1.0.2', '1.0.2'),
            *[({'version': '1.0.2', 'acceptance': value}, '1.0.2', '1.0.1')
              for value in (None, False, 0, {}, [])],
        ]:
            with self.subTest(plan=plan, version=version):
                self.assertFalse(scope.is_candidate(plan, version, previous))
