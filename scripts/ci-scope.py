#!/usr/bin/env python3
"""Select CI checks from changed paths; unknown inputs keep all checks enabled."""
import json
import os
from pathlib import Path
import re
import subprocess

COMPONENTS = ('ui', 'tv', 'installer', 'android', 'setup', 'preview', 'tv-runtime', 'browser-core')
TEST_RUNNERS = dict(line.split() for line in Path(__file__).with_name('ci-test-membership.txt').read_text().splitlines())
ANDROID_WEBVIEW_PATHS = {
    f'android/app/src/main/assets/ui/{name}'
    for name in ('app.js', 'translations.js', 'index.html', 'style.css')
}
WEATHER_PR_PATHS = frozenset({
    'launcher/weather-data.js',
    'tests/weather/data.cjs',
    'tests/weather/providers.cjs',
    'tests/weather/ui.cjs',
})
WINDOWS_FIXTURE_PR_PATHS = frozenset({
    'cytv/cli.py',
    'cytv/gui.py',
    'cytv/helper_startup.py',
    'cytv/no_root_observer.py',
    'cytv/operations.py',
    'cytv/package.py',
    'cytv/python_runtime.py',
    'cytv/power_off.py',
    'cytv/transport.py',
    'cytv/root_no_root_handoff.py',
    'cytv/root_staging.py',
    'cytv/state.py',
    'cytv/storage.py',
    'cytv/system_bootstrap.py',
    'cytv/system_updater_remove.py',
    'cytv/requirements.txt',
    'cytv/build-requirements.txt',
    'scripts/build-requirements.txt',
    'tests/cytv/test_desktop_recovery.py',
    'tests/cytv/test_helper_startup.py',
    'tests/cytv/test_python_runtime.py',
    'tests/cytv/test_power_off.py',
    'tests/cytv/test_transport.py',
    'tests/cytv/test_system_updates.py',
    'scripts/ci-scope.py',
    '.github/workflows/cytv-runtime.yml',
    '.github/workflows/tests.yml',
})


def components(paths):
    selected = set()
    for path in paths:
        if path == 'README.md':
            selected.update(('setup', 'preview'))
            continue
        if (path.startswith('docs/i18n/')
                or path in ('docs/launcher-classic.jpg', 'docs/launcher-alpine.jpg',
                            'docs/launcher-ribbon.jpg', 'docs/launcher-liquid-glass.jpg',
                            'docs/COMPATIBILITY.md', 'docs/compatibility-reports.json',
                            'assets/brand/logo-dark.svg',
                            'assets/brand/symbol-color.svg')):
            selected.add('preview')
            continue
        if path in ('release-plan.json', 'docs/COMPONENTS.md', 'homebrew/README.md'):
            selected.add('setup')
            continue
        if path in ('LICENSE', 'THIRD_PARTY_NOTICES.md'):
            selected.update(('installer', 'preview'))
            continue
        if path == 'android/app/src/main/assets/ui/guide/README.md':
            selected.add('installer')
            continue
        if (path.startswith(('docs/', '.github/ISSUE_TEMPLATE/', '.github/PULL_REQUEST_TEMPLATE/'))
                or path.lower().endswith(('.md', '.rst'))):
            continue
        if path.startswith(('launcher/', 'root-edition/ui/', 'updater-app/')) and Path(path).suffix in ('.css', '.svg', '.png', '.jpg', '.woff', '.woff2', '.ttf'):
            selected.update(('ui', 'preview'))
        elif path == 'native/service/app-inventory.js':
            # Transport-only leaf: keep every TV safety/packaging check. Browser
            # suites consume fixed inventories, not this paired SSAP transport.
            selected.update(('tv-runtime', 'installer', 'setup'))
        elif path == 'sync-apps.py':
            selected.update(('installer', 'setup'))
        elif path == 'lgtv.py':
            selected.update(('installer', 'android', 'setup'))
        elif path.startswith('homebrew/'):
            selected.update(('installer', 'tv', 'setup'))
            if path == 'homebrew/app/report-format.js':
                selected.add('preview')
        elif path.startswith('cytv/'):
            selected.add('installer')
            if Path(path).name not in ('desktop.py', 'desktop_entry.py', 'gui_style.py', 'build-requirements.txt'):
                selected.update(('android', 'setup'))
        elif path.startswith(('launcher/', 'root-edition/', 'native/', 'renewal-service/', 'updater-app/', 'updater-service/', 'system-updater/')):
            selected.update(('tv', 'installer', 'setup'))
            if path.startswith(('launcher/', 'root-edition/ui/', 'updater-app/')) or path == 'root-edition/preview.py':
                selected.add('preview')
        elif runner := TEST_RUNNERS.get(path):
            selected.add(runner)
            if path.startswith('android/'):
                selected.add('android')
        elif path.startswith('android/'):
            selected.add('android')
            if path in ANDROID_WEBVIEW_PATHS:
                selected.add('browser-core')
        elif path.startswith('tests/cytv/'):
            selected.add('installer')
        elif path.startswith('tests/setup/') or path in ('scripts/support_review.py', 'scripts/legacy-pages.py'):
            selected.add('setup')
        elif path.startswith(('showcase/', 'tests/showcase/')) or path == 'scripts/check-theme-submissions.cjs':
            selected.add('preview')
        elif path.startswith('theme-api/') or path == 'scripts/export-theme-runtime.py':
            selected.update(COMPONENTS)
        elif path.startswith('preview/') or path in ('scripts/preview.py', 'tests/home-card-ui.cjs'):
            selected.add('preview')
        elif path.startswith('tests/updates/'):
            selected.update(('tv', 'setup'))
        elif path.startswith('tests/'):
            selected.add('tv')
        else:
            selected.update(COMPONENTS)
    return selected


def prepared_version(plan, version, previous):
    def number(value):
        return tuple(map(int, value.split('.'))) if re.fullmatch(r'\d{1,4}\.\d{1,4}\.\d{1,4}', value or '') else ()
    return bool(number(version) and number(previous) and plan.get('version') == version
                and number(version) > number(previous))


def is_candidate(plan, version, previous):
    acceptance = plan.get('acceptance')
    return bool(prepared_version(plan, version, previous)
                and isinstance(acceptance, str) and acceptance.strip())


def draft_branch_build(event, kind, ref):
    requested = event.get('inputs', {}).get('test_build')
    repository = event.get('repository', {}).get('full_name')
    expected = os.environ.get('GITHUB_REPOSITORY')
    return bool(kind == 'workflow_dispatch' and (requested is True or requested == 'true')
                and isinstance(ref, str) and ref.startswith('refs/heads/')
                and ref not in ('refs/heads/', 'refs/heads/main')
                and expected and isinstance(repository, str) and repository.lower() == expected.lower())


def full_candidate(event, kind, ref):
    requested = event.get('inputs', {}).get('full_candidate')
    repository = event.get('repository', {}).get('full_name')
    expected = os.environ.get('GITHUB_REPOSITORY')
    return bool(kind == 'workflow_dispatch' and requested in (True, 'true')
                and ref == 'refs/heads/release/next' and expected
                and isinstance(repository, str) and repository.lower() == expected.lower())


def build_installers(event, kind, ref, plan, version, previous, notes):
    if not notes or not (full_candidate(event, kind, ref) or draft_branch_build(event, kind, ref)):
        return False
    return prepared_version(plan, version, previous)


def git(*args):
    return subprocess.check_output(['git', *args])


def draft_components():
    # A preliminary build still exercises every affected safety group.
    try:
        paths = git('diff', '--name-only', '--no-renames', '-z', 'origin/main...HEAD').decode().split('\0')[:-1]
        return components(paths)
    except subprocess.CalledProcessError:
        return set(COMPONENTS)  # Unknown base must broaden coverage.


def runner_matrices(full_build, full_suite, arm_feedback, arm64_queue):
    desktop = [
        dict(os='windows-latest', asset='cytv-windows-x64', binary='dist/cytv.exe'),
        dict(os='ubuntu-22.04', asset='cytv-linux-x64', binary='dist/cytv'),
    ]
    if not arm64_queue and (full_build or arm_feedback):
        desktop.append(dict(os='macos-15', asset='cytv-macos-arm64', binary='dist/cytv'))
    if full_build:
        desktop.append(dict(os='macos-15-intel', asset='cytv-macos-x64', binary='dist/cytv'))
    heic = [dict(os='ubuntu-24.04', browsers='chromium firefox', engines='chromium,firefox')]
    if full_suite:
        heic.append(dict(os='macos-latest', browsers='webkit chromium', engines='webkit,chromium'))
    return {
        'runtime_matrix': [dict(os='ubuntu-latest', shard=i) for i in range(1, 5)],
        'desktop_matrix': desktop,
        'heic_matrix': heic,
    }


def main():
    event = json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_text())
    kind = os.environ['GITHUB_EVENT_NAME']
    if kind == 'pull_request':
        pr = event['pull_request']
        diff = (pr['base']['sha'] + '...' + pr['head']['sha'],)
    elif kind == 'push' and event.get('before', '').strip('0'):
        diff = (event['before'], event['after'])
    else:
        diff = None
    full_suite = os.environ.get('CI_FULL_SUITE') == 'true'
    quick_suite = os.environ.get('CI_QUICK_SUITE') == 'true'
    paths = set()
    weather_paths = set()
    windows_fixture_paths = set()
    if diff and not full_suite:
        paths = set(git('diff', '--name-only', '--no-renames', '-z', *diff).decode().split('\0')[:-1])
        if kind == 'pull_request' and not quick_suite:
            weather_paths = paths & WEATHER_PR_PATHS
            windows_fixture_paths = {path for path in paths if path in WINDOWS_FIXTURE_PR_PATHS
                                     or re.fullmatch(r'cytv/desktop[^/]*\.py', path)}
        selected = components(paths - weather_paths)
    else:
        selected = set(COMPONENTS)
    if quick_suite and not full_suite:
        selected = draft_components()
    candidate = installers = False
    ref = os.environ.get('GITHUB_REF')
    release_branch = ref == 'refs/heads/release/next'
    if kind in ('push', 'workflow_dispatch') and (release_branch or draft_branch_build(event, kind, ref)):
        plan = json.loads(Path('release-plan.json').read_text())
        version = json.loads(Path('release-versions.json').read_text())['release']
        previous = json.loads(git('show', 'origin/main:release-versions.json'))['release']
        notes = Path('docs/RELEASE-' + version + '.md').is_file()
        candidate = release_branch and is_candidate(plan, version, previous) and notes
        installers = build_installers(event, kind, ref, plan, version, previous, notes)
    if (kind == 'pull_request' and event['pull_request']['base'].get('ref') == 'main'
            and event['pull_request']['head'].get('ref') == 'release/next'
            and not full_suite):
        selected = {'setup'}  # Release policy requires full tests from the trusted build.
        paths.clear()
        weather_paths.clear()
        windows_fixture_paths.clear()
    outputs = {name.replace('-', '_'): name in selected for name in COMPONENTS}
    outputs.update(weather=bool(weather_paths), windows_fixtures=bool(windows_fixture_paths), any=bool(selected),
                   runtime=bool(selected - {'setup', 'browser-core'}), candidate=candidate, installers=installers,
                   browser_core=bool(selected & {'browser-core', 'tv', 'ui'}),
                   full=installers and full_candidate(event, kind, ref))
    # A new dispatch target must first ship on the default branch. Keep
    # the original mandatory native job for that first release and drafts.
    worker = '.github/workflows/cytv-arm64.yml'
    outputs['arm64_queue'] = (outputs['full'] and
                              git('ls-tree', '--name-only', 'origin/main', '--', worker).strip() == worker.encode())
    lines = ''.join(f'{name}={str(value).lower()}\n' for name, value in outputs.items())
    # The caller admits the build. Its reusable validation gets CI_FULL_SUITE
    # separately, including when validating an exact feedback source.
    arm_feedback = (installers and draft_branch_build(event, kind, ref)
                    and event['inputs'].get('draft_arm64') in (True, 'true'))
    matrices = runner_matrices(outputs['full'], full_suite, arm_feedback, outputs['arm64_queue'])
    lines += ''.join(f'{name}={json.dumps(rows)}\n' for name, rows in matrices.items())
    print(lines, end='')
    with open(os.environ['GITHUB_OUTPUT'], 'a') as output:
        output.write(lines)
    if summary := os.environ.get('GITHUB_STEP_SUMMARY'):
        groups = ', '.join(sorted(selected)) or 'None'
        with open(summary, 'a') as output:
            output.write(f'### CI scope\n\nSelected groups: {groups}\n')
            if weather_paths:
                paths = ', '.join(f'`{path}`' for path in sorted(weather_paths))
                output.write(f'\nFocused weather checks selected for {paths}.\n')
            if windows_fixture_paths:
                paths = ', '.join(f'`{path}`' for path in sorted(windows_fixture_paths))
                output.write(f'\nWindows installer fixture checks selected for {paths}.\n')


if __name__ == '__main__':
    main()
