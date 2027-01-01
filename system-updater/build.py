#!/usr/bin/env python3
"""Reproducible independent supervisor, offline baselines and public release sets."""
import argparse
import ast
import hashlib
import json
import runpy
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from cytv import package

SERVICE='com.cleanyourtv.system.updater.service'
APP='com.cleanyourtv.system.updater'
VERSION='1.2.13'
ENGINE_VERSION='1.2.32'
SINGLE_TILE_ENGINE_VERSION='2.0.4'
APPS={'home':'com.gathin.tvhome','helper':'com.local.nativehome','updater':'com.cleanyourtv.updater','root':'com.cleanyourtv.root.preview','root-updater':'com.cleanyourtv.root.updater'}

if APPS['home'] == 'click.cytv.home':
    APPS['overlay'] = 'click.cytv.overlay'

def digest(raw):return hashlib.sha256(raw).hexdigest()

def source(path):
    if any(p.is_symlink() for p in (path,*path.parents)) or not path.is_file():raise ValueError('Missing or indirect source: '+str(path))
    return path.read_bytes()

def assigned(path,name):
    for node in ast.parse(source(path)).body:
        if isinstance(node,ast.Assign) and any(isinstance(t,ast.Name) and t.id==name for t in node.targets):return ast.literal_eval(node.value)
    raise ValueError('Missing inventory')


def build(output, legacy_node_prototype=False, legacy_node_beta=False, *, single_tile=False):
    output=Path(output).absolute()
    if '..' in output.parts or any(p.is_symlink() for p in (output,*output.parents)):raise ValueError('Indirect output')
    code={'system_updater/__init__.py':b'', 'system_updater/support/__init__.py':b''}
    for name in ('core.py','device.py','cli.py','policy.js','engine-policy.js','bootstrap-trust.js','bootstrap-public.pem','bootstrap.py','activation.py','bootstrap_migration.py','supervisor_io.py'):
        code['system_updater/'+name]=source(ROOT/'system-updater'/name)
    for name in ('store.py','package.py','profile.py','luna.py'):
        code['system_updater/support/'+name]=source(ROOT/'root-edition/updater'/name)
    for name in ('startup_hook.py','package_data.py','package_identity.py','startup_guard.py','installation.py','observed_install.py','installer_status.py','python_binding.py','python_boot.js'):
        code[name]=source(ROOT/'root-edition'/name)
    for name in ('release-public.pem','ca-bundle.crt','ca-LICENSE.txt'):
        code['system_updater/'+name]=source(ROOT/'updater-service'/name)
    runtime=assigned(ROOT/'root-edition/deploy.py','RUNTIME_FILES')
    updater=assigned(ROOT/'root-edition/build_updater.py','UPDATER_FILES')
    support=assigned(ROOT/'root-edition/build_updater.py','SUPPORT')+assigned(ROOT/'root-edition/build_updater.py','COORDINATOR_FILES')
    private=assigned(ROOT/'root-edition/provision.py','PRIVATE_FILES')
    infra=['support/python_binding.py','support/python_boot.js','support/package_data.py','support/package_identity.py','support/updater/store.py','support/updater/package.py','support/startup_guard.py']+['service/'+n for n in private]+['runtime/'+n for n in runtime]+['updater/updater/'+n for n in updater]+['updater/'+n for n in support]+['updater/updater/release-public.pem','updater/service.js','updater/run-updater.py','updater/services.json','updater/package.json']
    if single_tile:
        if legacy_node_beta or legacy_node_prototype:raise ValueError('Legacy Root OTA is unavailable')
        infra = [name for name in infra if not name.startswith('updater/')]
        code['system_updater/product-generation.json'] = b'2\n'
        code['root-provision.py'] = source(ROOT/'root-edition/provision.py')
    code['infrastructure-paths.json']=(json.dumps(sorted(infra))+'\n').encode()
    code['service.js']=source(ROOT/'system-updater/service.js')
    if single_tile:
        code['local-data.js']=source(ROOT/'system-updater/local-data.js')
        code['local-catalog.js']=source(ROOT/'root-edition/service/app-inventory.js')
        code['service.js'] += b"\nrequire('./local-data')(service);\n"
    code['run-system-updater.py']=b'import sys\nsys.dont_write_bytecode = True\nfrom system_updater.bootstrap import entry\nentry()\n'
    code['engine-entry.py']=b'import sys\nsys.dont_write_bytecode = True\nfrom system_updater.cli import entry\nentry()\n'
    code['service-entry.py']=b'import sys\nsys.dont_write_bytecode = True\nfrom system_updater.bootstrap import service_entry\nservice_entry()\n'
    code['services.json']=(json.dumps({'id':SERVICE,'services':[{'name':SERVICE}]})+'\n').encode()
    code['package.json']=(json.dumps({'name':SERVICE,'version':VERSION,'main':'service.js'})+'\n').encode()
    sp='usr/palm/services/'+SERVICE+'/'
    ap='usr/palm/applications/'+APP+'/'
    files={sp+'service.js':b"'use strict';require('/var/lib/clean-your-tv-system-updater/code/service.js');\n",
           sp+'package.json':code['package.json'], sp+'services.json':code['services.json'],
           ap+'appinfo.json':json.dumps({'id':APP,'version':VERSION,'type':'web','main':'index.html','title':'System Updater','visible':False,'icon':'icon.png'}).encode(),
           ap+'index.html':b'<!doctype html><title>System Updater</title><p>Open Software updates from Home.</p>',
           ap+'icon.png':source(ROOT/'updater-app/updater-icon.png') if (ROOT/'updater-app/updater-icon.png').exists() else source(ROOT/'assets/icons/installer.png'),
           'usr/palm/packages/'+APP+'/packageinfo.json':json.dumps({'id':APP,'version':VERSION,'app':APP,'services':[SERVICE]}).encode()}
    sys.path.insert(0,str(ROOT/'root-edition'))
    from startup_hook import packaged_content
    permissions=runpy.run_path(str(ROOT/'system-updater/setup.py'))['permission_plan'](single_tile=single_tile, local_data=single_tile)
    code['permissions.json']=(json.dumps(permissions,sort_keys=True)+'\n').encode()
    files[ap+'startup.sh']=packaged_content(APP)
    code['system-updater.ipk']=package.ipk(APP,VERSION,files,executable={ap+'startup.sh'})
    code['setup-system-updater.py']=source(ROOT/'system-updater/setup.py')
    if legacy_node_beta:
        from scripts.root_node_build import compile_root_beta
        key = 'system_updater/policy.js'
        marker = b'var ROOT_NODE012 = false;'
        if code[key].count(marker) != 1:
            raise ValueError('Missing fixed Root update policy')
        code[key] = code[key].replace(marker, b'var ROOT_NODE012 = true;')
        code = compile_root_beta(code)
    elif legacy_node_prototype:
        from scripts.root_node_build import compile_root_node
        code = compile_root_node(code)
    output.mkdir(parents=True,exist_ok=False)
    for name,raw in code.items():
        target=output/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(raw)
    (output/'bundle.json').write_text(json.dumps({'schema':1,'supervisor':1,'engine_version':SINGLE_TILE_ENGINE_VERSION if single_tile else ENGINE_VERSION,**({'product_schema':2} if single_tile else {}),'health_lock_wait_seconds':10,'files':{n:digest(b) for n,b in sorted(code.items())}},indent=2)+'\n')
    return output/'system-updater.ipk'

def component(name,raw,local=True,release=None,graphics="1920x1080",*,single_tile=False):
    result={'name':name,'kind':'ipk','application':APPS[name],'sha256':digest(raw),'size':len(raw)}
    info=json.loads(package.data_files(raw)['usr/palm/applications/'+APPS[name]+'/appinfo.json'])
    if name in ('home', 'helper','overlay') and APPS['home'] == 'click.cytv.home':
        runpy.run_path(str(ROOT/'system-updater/setup.py'))['require_generation'](info, 2 if single_tile else 1)
        if name == 'home' and info.get('systemUpdateProtocol') != 1:
            raise ValueError('Missing Home restore protocol')
    elif name in ('home','root','helper'):
        schema = info.get('cytvProductGeneration', 1)
        if type(schema) is not int or schema != (2 if single_tile else 1):
            raise ValueError('Package product generation differs from release channel')
        if single_tile and info.get('visible') is not False:
            raise ValueError('Single-tile edition needs hidden product packages')
        if single_tile and name in ('home','root') and info.get('systemUpdateProtocol') != 1:
            raise ValueError('Single-tile Home profile protocol mismatch')
    if info['id']!=APPS[name]:raise ValueError('Package identity mismatch')
    result['version']=info['version']
    if name in ('home','root','overlay') and info.get('resolution', '1920x1080')!=graphics:raise ValueError('Package graphics resolution mismatch')
    if local:result['local']=True
    else:
        arch='arm' if name=='helper' else 'all'
        result['url']='https://github.com/Razdva122/clean-your-tv-lg-webos/releases/download/'+release+'/'+APPS[name]+'_'+info['version']+('_720p' if graphics=='1280x720' and name in ('home','root','overlay') else '')+'_'+arch+'.ipk'
    return result

def infrastructure(payload,graphics="1920x1080",*,single_tile=False):
    root_folder="root-720p" if graphics=="1280x720" else "root"
    installer_only=assigned(ROOT/'root-edition/coordinator_inventory.py','INSTALLER_ONLY_FILES')
    files={}
    for folder,prefix in ((root_folder,''),('root-updater','updater/')):
        if single_tile and prefix == 'updater/':continue
        root=Path(payload)/folder
        manifest=json.loads(source(root/'bundle.json'))
        for name,expected in manifest['files'].items():
            package.safe_name(name)
            if (folder==root_folder and not name.startswith('runtime/')) or (folder=='root-updater' and name in ('root-updater.ipk','setup-updater.py',*installer_only)):continue
            raw=source(root/name)
            if digest(raw)!=expected:raise ValueError('Infrastructure bundle hash mismatch')
            files[prefix+name]=raw
    root=Path(payload)/root_folder;manifest=json.loads(source(root/'bundle.json'))
    for name in ('python_binding.py','python_boot.js','package_data.py','package_identity.py','updater/store.py','updater/package.py','startup_guard.py'):
        binding=source(root/name)
        if digest(binding)!=manifest['files'].get(name):raise ValueError('Root Python binding helper hash mismatch')
        files['support/'+name]=binding
    raw=source(root/manifest['package'])
    if manifest['package'] in manifest['files'] and digest(raw)!=manifest['files'][manifest['package']]:raise ValueError('Root package hash mismatch')
    package_files=package.data_files(raw)
    for name in assigned(ROOT/'root-edition/provision.py','PRIVATE_FILES'):
        files['service/'+name]=package_files['usr/palm/services/com.cleanyourtv.root.preview.service/'+name]
    return package.tgz(files,directories=False),{n:digest(b) for n,b in sorted(files.items())}

def release_set(payload,edition,release,local=True,notes='Computer-provisioned baseline.',graphics='1920x1080', *, single_tile=False):
    if graphics not in ('1920x1080','1280x720'):raise ValueError('Invalid graphics resolution')
    root_folder='root-720p' if graphics=='1280x720' else 'root'
    if edition not in ('root','no-root'):raise ValueError('Invalid edition')
    payload=Path(payload);raws={}
    split_triple = False
    if edition=='no-root':
        if single_tile and APPS['home'] == 'click.cytv.home':
            overlay = payload/('overlay-720p.ipk' if graphics=='1280x720' else 'overlay.ipk')
            if overlay.exists():
                split_triple = True
                raws['overlay'] = source(overlay)
        for name,filename in (('home','launcher-720p.ipk' if graphics=='1280x720' else 'launcher.ipk'),('helper','helper.ipk'),('updater','updater.ipk')):
            if name != 'updater' or not single_tile:raws[name]=source(payload/filename)
        if single_tile and APPS['home'] == 'click.cytv.home':
            setup = runpy.run_path(str(ROOT/'system-updater/setup.py'))
            for name, raw in raws.items():
                files = package.data_files(raw)
                info = json.loads(files['usr/palm/applications/' + APPS[name] + '/appinfo.json'])
                if ('cytvTripleOTA' in info) != split_triple:
                    raise ValueError('Mixed pair and triple assets')
                if split_triple:
                    setup['check_split_package'](files, info)
                    if name != 'helper' and files['usr/palm/applications/' + APPS[name] + '/apps.js'] != b'window.TV_APPS = {apps:[],inputs:[]};\n':
                        raise ValueError('Private app inventory in public release')
    if edition=='root':
        root=json.loads(source(payload/root_folder/'bundle.json'))
        raws['root']=source(payload/root_folder/root['package'])
        if not local:
            # The public feed has no runtime or Home backend selector. Local
            # recovery baselines must remain available for other combinations.
            metadata = source(payload/root_folder/'release.json')
            descriptor = json.loads(metadata)
            if (digest(metadata) != root['files'].get('release.json')
                    or digest(raws['root']) != root['files'].get(root['package'])
                    or descriptor.get('runtime_variant') is not None
                    or descriptor.get('home_backend') is not None
                    or descriptor.get('automatic_updates') is False):
                raise ValueError('Root bundle is ineligible for the standard update feed')
        if not single_tile:raws['root-updater']=source(payload/'root-updater/root-updater.ipk')
    components=[component(n,b,local,release,graphics,single_tile=single_tile) for n,b in raws.items()]
    if edition=='root':
        raw,files=infrastructure(payload,graphics,single_tile=single_tile);raws['root-infrastructure']=raw
        item={'name':'root-infrastructure','kind':'infrastructure','version':components[0]['version'],'sha256':digest(raw),'size':len(raw)}
        if local:item.update(local=True,files=files,absent=[])
        else:item['url']='https://github.com/Razdva122/clean-your-tv-lg-webos/releases/download/'+release+'/root-infrastructure_'+item['version']+('_720p' if graphics=='1280x720' and raw!=infrastructure(payload,single_tile=single_tile)[0] else '')+'.tar.gz'
        components.append(item)
    app_component = 'root' if edition == 'root' else 'home'
    protocol = 1 if local else package.companion_protocol(package.data_files(raws[app_component]), APPS[app_component])
    if split_triple:
        if components[0]['version'] != components[1]['version']:
            raise ValueError('Incompatible Overlay release')
        protocol = 4
    if edition == 'root' and protocol == 4:
        if (not single_tile or descriptor.get('home_chooser_required') is not True
                or descriptor.get('companion') != 'click.cytv.root.overlay'
                or descriptor.get('inventory') == 'personalized'):
            raise ValueError('Only generic Home Chooser packages can use the split update protocol')
    manifest={'schema':2 if single_tile else 1,'edition':edition,'release':release,'supervisor':protocol,'notes':notes,'components':components}
    if protocol == 4:
        manifest['minimumSupervisorVersion'] = '1.2.13'
    elif protocol == 3:
        manifest['minimumSupervisorVersion'] = '1.2.12'
    elif edition == 'root' and not local:
        manifest['minimumSupervisorVersion'] = '1.2.10' if protocol == 2 else '1.1.1'
    elif edition == 'no-root' and protocol == 2:
        manifest['minimumSupervisorVersion'] = '1.2.11'
    return manifest,raws

def offline_root_candidate(payload, release, version, graphics='1920x1080'):
    """Build input for offline signature and recovery tests. Never publish this set."""
    from cytv.root_policy import LEGACY_VARIANT, verify_root_build
    payload = Path(payload)
    updaters = verify_root_build(lambda name: source(payload/name), package.verify_payload(payload),
                                 version, variant=LEGACY_VARIANT)
    if updaters['system-updater'] != VERSION:
        raise ValueError('Root compatibility supervisor version mismatch')
    candidate, raws = release_set(payload, 'root', release, local=True, graphics=graphics,
                                  notes='Offline Root compatibility verification only.')
    protocol = package.companion_protocol(package.data_files(raws['root']), APPS['root'])
    if protocol != 3:
        raise ValueError('Incompatible Root companion protocol')
    candidate.update(runtime='0.12.2', homeBackend='system-profile', resolution=graphics,
                     supervisor=protocol, minimumSupervisorVersion=VERSION)
    for item in candidate['components']:
        for field in ('local', 'files', 'absent'):
            item.pop(field, None)
        suffix = '_720p' if graphics == '1280x720' and item['name'] != 'root-updater' else ''
        extension = '_all.ipk' if item['kind'] == 'ipk' else '.tar.gz'
        filename = item.get('application', item['name']) + '_' + item['version'] + '_node012' + suffix + extension
        item['url'] = 'https://github.com/Razdva122/clean-your-tv-lg-webos/releases/download/' + release + '/' + filename
    return candidate, raws


def prepare_baseline(payload,edition,output,release=None,graphics="1920x1080",*,single_tile=False):
    release=release or 'v'+json.loads((ROOT/'release-versions.json').read_text())['release']
    manifest,raws=release_set(payload,edition,release,graphics=graphics,single_tile=single_tile)
    output=Path(output);output.mkdir(parents=True,exist_ok=False);(output/'cache').mkdir()
    for item in manifest['components']:(output/'cache'/item['sha256']).write_bytes(raws[item['name']])
    (output/'baseline.json').write_text(json.dumps(manifest,indent=2)+'\n')
    return output


def engine_archive(bundle):
    """Package exactly the engine code retained in the complete installer."""
    bundle = Path(bundle)
    manifest = json.loads(source(bundle / 'bundle.json'))
    return engine_archive_files(manifest, lambda name: source(bundle / name))


def engine_archive_files(manifest, read):
    files = {}
    for name, expected in sorted(manifest['files'].items()):
        package.safe_name(name)
        raw = read(name)
        if digest(raw) != expected:
            raise ValueError('Engine bundle hash mismatch: ' + name)
        if name != 'setup-system-updater.py':
            files[name] = raw
    generation = manifest.get('product_schema', 1)
    marker = files.get('system_updater/product-generation.json')
    if type(generation) is not int or generation not in (1, 2) or marker != (b'2\n' if generation == 2 else None):
        raise ValueError('Engine product generation marker mismatch')
    if b'LEGACY_NODE_BETA = True' in files.get('system_updater/cli.py', b'').splitlines():
        raise ValueError('Compatibility engine is excluded from the standard update feed')
    if 'engine-entry.py' not in files:
        raise ValueError('Engine entry point missing')
    inventory = {name: digest(raw) for name, raw in files.items()}
    files['engine.json'] = (json.dumps({'schema': 1, 'version': manifest.get('engine_version', ENGINE_VERSION),
                                      'files': inventory}, sort_keys=True) + '\n').encode()
    return package.tgz(files, directories=False)


def engine_catalog(raw, manifests, release, *, single_tile=False):
    expected = {'root', 'root-720p', 'no-root', 'no-root-720p'}
    if set(manifests) != expected or any(m.get('release') != release for m in manifests.values()):
        raise ValueError('Complete matching engine release inventory required')
    generation = 2 if single_tile else 1
    if any(m.get('schema') != generation for m in manifests.values()):raise ValueError('Mixed product generations')
    if any('runtime' in m for m in manifests.values()):
        raise ValueError('Compatibility release is excluded from the standard update feed')
    engine_version = SINGLE_TILE_ENGINE_VERSION if single_tile else ENGINE_VERSION
    return {'schema': generation, 'engine': {
        'version': engine_version, 'bootstrap': generation, 'minimumPython': '3.9.0',
        'minimumNode': 8, 'sha256': digest(raw), 'size': len(raw),
        'url': 'https://github.com/Razdva122/clean-your-tv-lg-webos/releases/download/'
               + release + '/system-engine_' + engine_version + '.tar.gz'},
        'releases': manifests}

def prepare_release(payload,output,release,notes,*,historical=False,single_tile=False):
    bundle = Path(payload) / 'system-updater'
    if not historical and not (bundle / 'engine-entry.py').is_file():
        raise ValueError('Complete self-updating engine bundle required')
    if (bundle/'engine-entry.py').is_file():
        generation = json.loads(source(bundle/'bundle.json')).get('product_schema', 1)
        if generation != (2 if single_tile else 1):raise ValueError('Engine and release product generation mismatch')
    output=Path(output);output.mkdir(parents=True,exist_ok=True)
    manifests={}
    variants=('1920x1080','1280x720') if (Path(payload)/'launcher-720p.ipk').exists() else ('1920x1080',)
    for key in (edition+('-720p' if graphics=='1280x720' else '') for graphics in variants for edition in ('root','no-root')):
        edition=key.removesuffix('-720p');graphics='1280x720' if key.endswith('-720p') else '1920x1080'
        manifest,raws=release_set(payload,edition,release,local=False,notes=notes,graphics=graphics,single_tile=single_tile)
        manifests[key]=manifest
        for item in manifest['components']:
            filename=item['url'].rsplit('/',1)[1];raw=raws[item['name']];target=output/filename
            if target.exists() and target.read_bytes()!=raw:raise ValueError('Release asset collision')
            target.write_bytes(raw)
    (output/'system-manifests.json').write_text(json.dumps(manifests,indent=2)+'\n')
    if (bundle / 'engine-entry.py').is_file():
        raw = engine_archive(bundle)
        catalog = engine_catalog(raw, manifests, release, single_tile=single_tile)
        (output / ('system-engine_' + catalog['engine']['version'] + '.tar.gz')).write_bytes(raw)
        (output / 'system-bootstrap-manifest.json').write_text(json.dumps(catalog, indent=2) + '\n')
    return manifests

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--legacy-node-prototype',action='store_true',help='Host-only Node 0.12 prototype; admission remains Node 8+')
    parser.add_argument('--legacy-node-beta',action='store_true',help='Node 0.12.2 Beta with ordinary OTA disabled')
    parser.add_argument('--single-tile',action='store_true',help='Build the separate signed single-tile product generation')
    args=parser.parse_args()
    print(build(args.output,legacy_node_prototype=args.legacy_node_prototype,legacy_node_beta=args.legacy_node_beta,single_tile=args.single_tile))
