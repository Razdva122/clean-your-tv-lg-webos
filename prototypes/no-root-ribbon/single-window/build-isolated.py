"""Repackage the exact No-root FHD Home for isolated, same-window WAM QA."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
from cytv import package

APP = 'com.cleanyourtv.lab.singlehome'
HOME = 'com.gathin.tvhome'
SERVICE = APP + '.service'
CATALOG = ['Music', 'Cinema', 'Photos', 'Games', 'Books', 'News']
CSP = ("default-src 'none'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; "
       "img-src 'self' data: blob:; media-src 'self' blob: data:; connect-src 'self'; font-src 'self' data:; "
       "object-src 'none'; frame-src 'none'; form-action 'none'; base-uri 'none'")
RISKS = re.compile(rb'\b(?:PalmServiceBridge|WebOSServiceBridge|LSRequest|webOS\.service|navigator\.service)\b')
IDENTITIES = {
    HOME+'.renewal': SERVICE, HOME+'.ribbon': APP+'.disabled-popup', HOME+'.inline': APP+'.unused', HOME: APP,
    'com.local.nativehome.service': 'fixture.helper', 'com.local.nativehome': 'fixture.helper',
    'com.cleanyourtv.system.updater.service': 'fixture.updates', 'com.cleanyourtv.updater.service': 'fixture.updates',
    'com.cleanyourtv.updater': 'fixture.updates', 'com.cleanyourtv.root.preview.service': 'fixture.root',
    'com.cleanyourtv.root.preview': 'fixture.root', 'com.cleanyourtv.root.updater': 'fixture.root',
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2)+'\n').encode()


def isolate(raw, expected, *, uhd=False):
    if sha(raw) != expected:
        raise ValueError('Input launcher SHA-256 differs')
    prefix = 'usr/palm/applications/'+HOME+'/'
    original = {p[len(prefix):]: data for p, data in package.data_files(raw).items() if p.startswith(prefix)}
    parent = json.loads(original['appinfo.json'])
    if (parent.get('id') != HOME or parent.get('main') != 'index.html' or parent.get('resolution') != '1920x1080'
            or parent.get('defaultWindowType') != 'popup' or parent.get('transparent') is not True
            or parent.get('handlesRelaunch') is not True or 'no-root-window.js' not in original):
        raise ValueError('Expected the canonical FHD single-window launcher')
    info = dict(parent, id=APP, title='Isolated Home QA', requiredACG=[])
    inventory = {'apps':[{'id':'qa.tile.'+name.lower(), 'title':name} for name in CATALOG], 'inputs':[]}
    appfiles = {}
    for name, data in original.items():
        if name.startswith(('ribbon-companion/', 'screensaver-companion/')):
            continue
        if name.endswith(('.html', '.js')):
            for identity, replacement in IDENTITIES.items():
                data = data.replace(identity.encode(), replacement.encode())
            data = data.replace(b'PalmServiceBridge', b'QAReadOnlyBridge')
            # Keep genuine native WAM launch, activate, visibility and hide.
            # Unrelated production operations are not registered on TV.
            data = data.replace(b'luna://com.webos.service.tv.systemproperty/', b'fixture://display/')
            data = data.replace(b'luna://fixture.updates/', b'fixture://updates/')
            if RISKS.search(data):
                raise ValueError('Unclassified renderer service transport: '+name)
        appfiles[name] = data
    appfiles['appinfo.json'] = encoded(info)
    appfiles['apps.js'] = package.inventory_script(inventory)
    # Exercise the original theme loader's verified local Blob/MSE fallback.
    # No production media-cache service, HTTP server or filesystem writer is included.
    appfiles['wallpaper-media-cache.js'] = b'/* QA uses Home packaged local playback. */\n'
    entry = appfiles['index.html']
    if b'<head>' not in entry or b'Content-Security-Policy' in entry:
        raise ValueError('Unrecognized entry page')
    gate = ('<head><meta http-equiv="Content-Security-Policy" content="'+CSP+'">'
            '<script src="isolated-bridge.js"></script>').encode()
    appfiles['index.html'] = entry.replace(b'<head>', gate, 1)
    display = (HERE/'isolated-bridge.js').read_bytes()
    if uhd:
        if display.count(b'UHD: false') != 1:
            raise ValueError('Unrecognized display capability fixture')
        display = display.replace(b'UHD: false', b'UHD: true')
    appfiles['isolated-bridge.js'] = display
    version = info['version']
    appprefix = 'usr/palm/applications/'+APP+'/'
    files = {appprefix+n: data for n,data in appfiles.items()}
    services = {'service.js': (HERE/'isolated-service.js').read_bytes(),
                'package.json': encoded(dict(name=SERVICE, version=version, main='service.js')),
                'services.json': encoded(dict(id=SERVICE, services=[dict(name=SERVICE)]))}
    files.update({'usr/palm/services/'+SERVICE+'/'+p: data for p, data in services.items()})
    files['usr/palm/packages/'+APP+'/packageinfo.json'] = encoded(dict(id=APP, app=APP, services=[SERVICE], version=version))
    archive = package.ipk(APP, version, files, shared_directories=True)
    if package.data_files(archive) != files:
        raise ValueError('Rebuilt package readback failed')
    report = dict(source_sha256=expected, package_sha256=sha(archive), app=APP, service=SERVICE,
                  resolution=info['resolution'], uhd_panel=uhd, version=version, requiredACG=info['requiredACG'],
                  unchanged=sorted(n for n,v in original.items() if appfiles.get(n)==v),
                  changed={n:[sha(v),sha(appfiles[n])] for n,v in original.items() if n in appfiles and v!=appfiles[n]},
                  removed=sorted(set(original)-set(appfiles)), added=sorted(set(appfiles)-set(original)),
                  service_files={p:sha(data) for p,data in services.items()})
    return archive, report


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--uhd', action='store_true',
                     help='Model a UHD-capable panel with a 1080p UI to exercise the bundled 4K MSE stream')
    cli.add_argument('--launcher', type=Path, required=True)
    cli.add_argument('--sha256', required=True)
    cli.add_argument('--output', type=Path, required=True)
    args = cli.parse_args()
    raw, report = isolate(args.launcher.read_bytes(), args.sha256, uhd=args.uhd)
    args.output.mkdir(parents=True, exist_ok=True)
    dest = args.output/(APP+'_'+report['version']+'_all.ipk')
    dest.write_bytes(raw)
    (args.output/'isolation.json').write_bytes(encoded(report))
    print(report['package_sha256'], dest)
