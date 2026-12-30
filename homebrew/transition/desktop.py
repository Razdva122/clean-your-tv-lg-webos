"""Private clean Desktop build. Retain the SSH installer and visible Root ABI."""
import argparse
from pathlib import Path
import runpy
import shutil
import tempfile

from cytv import package_identity as ids
from homebrew.transition.components import bind_sources, replace_once, verify_ipk
from homebrew.transition.identity import bind_current
from homebrew.transition.root import ROOT, isolated, run_tree

DESKTOP = '''diagnostic_context.py home_chooser.py home_handoff.py operations.py
    recovery_state.py root_activation_diagnostics.py root_activity.py root_gate.py
    root_no_root_handoff.py root_passive.py root_runtime.py startup_remove.py
    system_rollback_recovery.py'''


def prepare(tree):
    bind_sources(tree)
    for name in DESKTOP.split():
        path = tree / 'cytv' / name
        path.write_bytes(bind_current(path.read_bytes()))
    for name in ('gate.c', 'keyfilter.c'):
        path = tree / 'root-edition/gate' / name
        path.write_bytes(bind_current(path.read_bytes()))
    # Desktop gen 1 has a visible Root updater. Never authorize the retired
    # Home-only companion or import a previous system's supervisor.
    path = tree / 'system-updater/setup.py'
    path.write_text(replace_once(path.read_text(),
        "homes + ('com.cleanyourtv.updater','click.cytv.root.updater')",
        "homes + ('click.cytv.root.updater',)"))


def assemble(tree, *, freeze):
    # Compile the shared pair once, from the original guarded source tree.
    stage = runpy.run_path(str(ROOT / 'scripts/build-cytv.py'))['stage_unified_no_root_packages']
    stage(tree / 'build')
    prepare(tree)
    run_tree(tree, '-c', """import json, runpy, sys, shutil, tempfile
from pathlib import Path
from cytv import package, package_identity as ids, root_policy
tools = runpy.run_path('scripts/build-cytv.py')
work = Path('build/cytv').resolve()
payload = work / 'payload'
payload.mkdir(parents=True)
versions = json.loads(Path('release-versions.json').read_bytes())
tools['_prepare_payload'](payload, work, versions, fresh_pair=Path('build/unified-no-root'))
manifest = package.verify_payload(payload)
updaters = root_policy.verify_root_build(lambda name: (payload/name).read_bytes(), manifest,
                                         versions['root'], variant=None)
if (updaters['root-updater'] != versions['updater'] or package.ROOT_APP != ids.ROOT_HOME
        or not manifest['canonical_root'] or not manifest['unified_no_root']):
    raise ValueError('Incorrect Desktop component baseline')
# Exercise the exact Desktop personalization and rollback checks on copies.
for relative in ('root', 'root-720p', 'root-c1', 'root-c1-720p'):
    with tempfile.TemporaryDirectory() as tmp:
        selected = Path(tmp) / 'root'
        shutil.copytree(payload / relative, selected)
        package.personalize_root(selected, {'apps': [{'id':'fixture.app', 'title':'Fixture'}], 'inputs':[]})
        raw = (selected / json.loads((selected / 'bundle.json').read_bytes())['package']).read_bytes()
        package.verify_root_rollback_format(raw)
        files = package.data_files(raw)
        if b'fixture.app' not in files['usr/palm/applications/' + ids.ROOT_HOME + '/apps.js']:
            raise ValueError('Inventory readback failed')
if sys.argv[1] == 'freeze':
    tools['build_host'](payload, False)
""", 'freeze' if freeze else 'payload')
    payload = tree / 'build/cytv/payload'
    for resolution, name in [('1920x1080', 'root'), ('1280x720', 'root-720p')]:
        ipk, = (payload / name).glob('*.ipk')
        verify_ipk(ipk.read_bytes(), ids.ROOT_HOME, ids.ROOT_HOME + '.service', resolution)
    for name, app in [('root-updater', ids.ROOT_UPDATER), ('system-updater', ids.SYSTEM_UPDATER)]:
        verify_ipk((payload / name / (name + '.ipk')).read_bytes(), app, app + '.service')
    return payload


def build(output, *, freeze=True):
    output = output.resolve()
    if output.exists():
        raise ValueError('Choose an unused directory')
    output.parent.mkdir(exist_ok=True, parents=True)
    with isolated() as tree, tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        payload = assemble(tree, freeze=freeze)
        stage = Path(tmp) / 'desktop'
        shutil.copytree(payload, stage / 'payload')
        if freeze:
            shutil.copytree(tree / 'dist', stage / 'dist')
        stage.rename(output)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--payload-only', action='store_true')
    args = parser.parse_args()
    build(args.output, freeze=not args.payload_only)
