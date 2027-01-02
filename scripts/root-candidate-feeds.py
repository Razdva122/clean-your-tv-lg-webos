#!/usr/bin/env python3
"""Prepare Root-only QA signing inputs from one successful trusted CI artifact.

No signing key is read here. This cannot publish a release or authorize No-root.
"""
import argparse,base64,gzip,hashlib,importlib.util,io,json,os,re,runpy,shutil,stat,subprocess,sys,tempfile,zipfile
from pathlib import Path
from urllib.parse import quote

ROOT=Path(__file__).resolve().parents[1]
REPO='Razdva122/clean-your-tv-lg-webos'
RELEASE_FLOW=runpy.run_path(str(ROOT/'scripts/release-flow.py'))
BUILD_JOBS=RELEASE_FLOW['BUILD_JOBS']
VERIFY_BUILD_INPUTS=RELEASE_FLOW['INPUTS']['verify_inputs']
MAX_ARCHIVE=128*1024*1024
# Common CLI carries both Home resolutions and normal/Beta Root runtimes.
MAX_CLI_ARCHIVE=384*1024*1024
MAX_PAYLOAD=384*1024*1024
MAX_TAR=96*1024*1024
DIRECT_WORKFLOW='.github/workflows/tv-candidate.yml'
DIRECT_JOB='build-root-tv'
PRELIMINARY_JOB='build (macos-15, cytv-macos-arm64, dist/cytv)'


def digest(raw):return hashlib.sha256(raw).hexdigest()

def validate_run(run,jobs,tag,versions,published,*,preliminary=False,source_sha=None,branch=None,direct_tv=False):
    if direct_tv and not preliminary:raise ValueError('Direct TV QA requires explicit preliminary mode')
    if preliminary:
        if (not isinstance(source_sha,str) or not re.fullmatch('[a-f0-9]{40}',source_sha)
                or not isinstance(branch,str) or not branch or branch.startswith(('refs/','-'))
                or subprocess.run(['git','check-ref-format','refs/heads/'+branch],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode
                or run.get('head_sha')!=source_sha or run.get('head_branch')!=branch
                or run.get('event')!='workflow_dispatch'
                or (run.get('status'),run.get('conclusion')) not in (('in_progress',None),('completed','success'))):
            raise ValueError('Explicit preliminary dispatch source and named branch required')
        matching=[j for j in jobs if j.get('name')==(DIRECT_JOB if direct_tv else PRELIMINARY_JOB)]
        if (len(matching)!=1 or matching[0].get('conclusion')!='success'
                or type(matching[0].get('id')) is not int or matching[0]['id']<=0
                or matching[0].get('status')!='completed' or matching[0].get('run_id')!=run.get('id')
                or matching[0].get('head_sha')!=source_sha or matching[0].get('run_attempt')!=run.get('run_attempt')
                or any(j.get('conclusion') not in (None,'success','skipped','neutral') for j in jobs)):
            raise ValueError('Exact successful preliminary package job required')
    elif source_sha is not None or branch is not None:
        raise ValueError('Preliminary source options require explicit preliminary mode')
    if (run.get('head_repository',{}).get('full_name')!=REPO
            or not preliminary and run.get('head_branch')!='release/next' or run.get('event') not in ('push','workflow_dispatch')
            or run.get('path')!=(DIRECT_WORKFLOW if direct_tv else '.github/workflows/cytv.yml')
            or direct_tv and (run.get('status')!='completed' or run.get('conclusion')!='success')
            or not preliminary and (run.get('status')!='completed' or run.get('conclusion')!='success')
            or type(run.get('id')) is not int or run['id']<=0
            or type(run.get('run_attempt')) is not int or run['run_attempt']<=0
            or not re.fullmatch('[a-f0-9]{40}',run.get('head_sha',''))):
        raise ValueError('A completed successful origin release/next candidate build is required')
    if not preliminary:
        try: RELEASE_FLOW['validate_build_jobs'](jobs, run)
        except ValueError as exc: raise ValueError('Required candidate jobs did not all succeed') from exc
    if not re.fullmatch(r'v\d{1,4}\.\d{1,4}\.\d{1,4}',tag) or tag!='v'+versions.get('release','') or tag in published:
        raise ValueError('Exact unpublished candidate version required')
    runpy.run_path(str(ROOT/'scripts/prepare-release.py'))['validate_versions'](versions)
    metadata={'schema':1,'release':tag,'source':run['head_sha'],'run_id':run['id'],'attempt':run['run_attempt'],'versions':versions}
    if preliminary:metadata.update(preliminary=True,branch=branch,package_job={k:matching[0][k] for k in ('id','name','status','conclusion','run_id','head_sha','run_attempt')})
    if direct_tv:metadata.update(direct_tv=True,workflow=DIRECT_WORKFLOW,public_key_sha256=digest((ROOT/'updater-service/release-public.pem').read_bytes()))
    return metadata

def artifact_info(artifacts,run,*,direct_tv=False,original=False):
    matches=[a for a in artifacts if a.get('name')==('root-tv-candidate' if direct_tv else 'cytv-original-system' if original else 'cytv-macos-arm64')]
    if len(matches)!=1:raise ValueError('Exactly one selected candidate artifact is required')
    a=matches[0]
    if (a.get('expired') is not False or type(a.get('id')) is not int or a['id']<=0
            or type(a.get('size_in_bytes')) is not int or not 0<a['size_in_bytes']<=(MAX_ARCHIVE if direct_tv else MAX_CLI_ARCHIVE)
            or not isinstance(a.get('digest'),str) or not re.fullmatch('sha256:[a-f0-9]{64}',a['digest'])
            or a.get('workflow_run',{}).get('id')!=run['id']
            or a['workflow_run'].get('head_sha')!=run['head_sha']):
        raise ValueError('Missing, expired or unbound candidate artifact digest')
    return {'id':a['id'],'sha256':a['digest'][7:],'size':a['size_in_bytes']}

def read_cli_archive(archive,expected,target):
    archive=Path(archive)
    if archive.stat().st_size>MAX_CLI_ARCHIVE or digest(archive.read_bytes())!=expected:raise ValueError('Candidate archive digest mismatch')
    with zipfile.ZipFile(archive) as z:
        entries=z.infolist()
        if len(entries)!=1 or entries[0].filename!='cytv' or entries[0].is_dir() or stat.S_ISLNK(entries[0].external_attr>>16) or not 0<entries[0].file_size<=MAX_CLI_ARCHIVE:
            raise ValueError('Unexpected candidate CLI archive layout')
        Path(target).write_bytes(z.read(entries[0]))

def payload_entries(toc):
    entries=[(name,entry) for name,entry in toc.items() if name.replace('\\','/').startswith('payload/')]
    if not entries or len(entries)>2048 or any(entry[2]>64*1024*1024 for _,entry in entries) or sum(entry[2] for _,entry in entries)>MAX_PAYLOAD:raise ValueError('Oversized embedded candidate payload')
    return entries

def bounded_package_module():
    spec=importlib.util.spec_from_file_location('trusted_candidate_package',ROOT/'root-edition/updater/package.py')
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    archive=module.archive
    def bounded(raw):
        with gzip.GzipFile(fileobj=io.BytesIO(raw)) as stream:
            if len(stream.read(MAX_TAR+1))>MAX_TAR:raise ValueError('Oversized expanded package archive')
        return archive(raw)
    module.archive=bounded
    return module

def infrastructure_paths():
    build=runpy.run_path(str(ROOT/'system-updater/build.py'));assigned=build['assigned']
    updater=ROOT/'root-edition/build_updater.py'
    return set(['support/'+n for n in ('python_binding.py','python_boot.js','package_data.py','package_identity.py','updater/store.py','updater/package.py','startup_guard.py')]+['service/'+n for n in assigned(ROOT/'root-edition/provision.py','PRIVATE_FILES')]+['runtime/'+n for n in assigned(ROOT/'root-edition/deploy.py','RUNTIME_FILES')]+['updater/updater/'+n for n in assigned(updater,'UPDATER_FILES')]+['updater/'+n for n in assigned(updater,'SUPPORT')+assigned(updater,'COORDINATOR_FILES')]+['updater/updater/release-public.pem','updater/service.js','updater/run-updater.py','updater/services.json','updater/package.json'])

def validate_tv_bundle(files,metadata):
    """Validate data only with trusted parsers, before any signing credential exists."""
    checker=runpy.run_path(str(ROOT/'scripts/root_qa_companion.py'))
    manifest=checker['object_from'](files['manifest.json'])
    provenance=checker['object_from'](files['PROVENANCE.json'])
    expected={k:metadata[k] for k in ('source','run_id','attempt','versions','public_key_sha256')}
    expected.update(schema=1,workflow=DIRECT_WORKFLOW,repository=REPO)
    # Python equates True, 1 and 1.0; preserve JSON types, including inside versions.
    if json.dumps(provenance,sort_keys=True)!=json.dumps(expected,sort_keys=True):
        raise ValueError('Direct artifact provenance mismatch')
    wire = manifest.get('supervisor')
    if wire == 3 and (metadata.get('preliminary') is not True or metadata.get('direct_tv') is not True
                      or metadata.get('workflow') != DIRECT_WORKFLOW or type(metadata.get('schema')) is not int
                      or metadata['schema'] != 1):
        raise ValueError('Ribbon requires explicit preliminary direct TV QA')
    if (type(manifest.get('schema')) is not int or manifest['schema']!=1 or manifest.get('edition')!='root' or manifest.get('release')!=metadata['release']
            or type(wire) is not int or wire not in (1,2,3) or manifest.get('minimumSupervisorVersion')!={1:'1.1.1',2:'1.2.10',3:'1.2.12'}[wire]
            or set(manifest)!={'schema','edition','release','supervisor','minimumSupervisorVersion','notes','components'}):raise ValueError('Invalid direct Root manifest')
    components=manifest['components']
    if not isinstance(components,list) or len(components)!=3 or {c.get('name') for c in components}!={'root','root-updater','root-infrastructure'}:raise ValueError('Incomplete direct TV component set')
    inventory={'manifest.json','PROVENANCE.json'};root_files=None;infra=None
    parser=bounded_package_module()
    for c in components:
        name=c['name'];version=metadata['versions']['updater' if name=='root-updater' else 'root']
        app={'root':'com.cleanyourtv.root.preview','root-updater':'com.cleanyourtv.root.updater'}.get(name)
        filename=(app+'_'+version+'_all.ipk') if app else ('root-infrastructure_'+version+'.tar.gz')
        url='https://github.com/'+REPO+'/releases/download/'+metadata['release']+'/'+filename
        allowed={'name','version','kind','sha256','size','url'}|({'application'} if app else set())
        if (set(c)!=allowed or c.get('version')!=version or c.get('url')!=url or c.get('kind')!=('ipk' if app else 'infrastructure')
                or app and c.get('application')!=app):raise ValueError('Direct component identity/version mismatch')
        raw=files.get(filename,b'');inventory.add(filename)
        if not raw or len(raw)>64*1024*1024 or type(c.get('size')) is not int or len(raw)!=c['size'] or digest(raw)!=c.get('sha256'):raise ValueError('Direct component hash/size mismatch')
        if app:
            parser.APP=app;parser.PREFIX='usr/palm/applications/'+app+'/';parser.SERVICE='usr/palm/services/'+app+'.service/';parser.INFO='usr/palm/packages/'+app+'/packageinfo.json'
            parser.inspect_package(raw,c)
            members=parser.members(raw);data=parser.archive(members['data.tar.gz'])
            if set(parser.archive(members['control.tar.gz']))!={'control'}:raise ValueError('Unexpected package scripts')
            for path in data:
                if any(part.endswith('-companion') for part in path.split('/')):
                    if name != 'root' or not path.startswith((parser.PREFIX+'ribbon-companion/',parser.PREFIX+'screensaver-companion/')):
                        raise ValueError('Companion outside the direct Root application')
            if name=='root':
                root_files=data
                checker['validate'](data,wire,parser.SCREENSAVER_FILES)
        else:
            infra=parser.archive(raw)
            if set(infra)!=infrastructure_paths():raise ValueError('Incomplete or foreign infrastructure inventory')
    if set(files)!=inventory:raise ValueError('Unexpected direct TV artifact inventory')
    key=(ROOT/'updater-service/release-public.pem').read_bytes()
    if metadata['public_key_sha256']!=digest(key) or infra['updater/updater/release-public.pem']!=key:raise ValueError('Candidate release key mismatch')
    for n,b in infra.items():
        if n.startswith('service/') and root_files.get('usr/palm/services/com.cleanyourtv.root.preview.service/'+n[8:])!=b:raise ValueError('Root/infrastructure service mismatch')
    info=json.loads(infra['updater/package.json'])
    if info.get('name')!='com.cleanyourtv.root.updater.service' or info.get('version')!=metadata['versions']['updater']:raise ValueError('Infrastructure updater version mismatch')
    # Candidate notes are untrusted; the signer records the verified run instead.
    manifest['notes']=notes_for(metadata)
    return manifest

def read_tv_archive(archive,expected,metadata,output):
    archive=Path(archive)
    if archive.stat().st_size>MAX_ARCHIVE or digest(archive.read_bytes())!=expected:raise ValueError('Candidate archive digest mismatch')
    with zipfile.ZipFile(archive) as z:
        entries=z.infolist();names=[e.filename for e in entries]
        if len(entries)!=5 or len(set(names))!=5 or any('/' in n or '\\' in n or n in ('.','..') for n in names):raise ValueError('Unexpected direct TV archive layout')
        if any(e.is_dir() or stat.S_IFMT(e.external_attr>>16) not in (0,stat.S_IFREG) or e.flag_bits&1 or not 0<e.file_size<=64*1024*1024 for e in entries) or sum(e.file_size for e in entries)>MAX_ARCHIVE:raise ValueError('Unsafe direct TV archive member')
        if not {'manifest.json','PROVENANCE.json'}<=set(names) or any(z.getinfo(n).file_size>65536 for n in ('manifest.json','PROVENANCE.json')):raise ValueError('Missing or oversized direct TV metadata')
        files={e.filename:z.read(e) for e in entries}
    manifest=validate_tv_bundle(files,metadata)
    output=Path(output);output.mkdir(parents=True,exist_ok=False)
    for c in manifest['components']:
        name=c['url'].rsplit('/',1)[1];(output/name).write_bytes(files[name])
    (output/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    signed_meta=dict(metadata,files={c['url'].rsplit('/',1)[1]:c['sha256'] for c in manifest['components']})
    (output/'PROVENANCE.json').write_text(json.dumps(signed_meta,indent=2)+'\n')

def prepare_direct(metadata,output):
    output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='root-tv-candidate-',dir=output.parent) as tmp:
        archive=Path(tmp)/'candidate.zip'
        with archive.open('wb') as stream:subprocess.run(['gh','api','repos/'+REPO+'/actions/artifacts/'+str(metadata['artifact']['id'])+'/zip'],stdout=stream,check=True)
        if archive.stat().st_size!=metadata['artifact']['size']:raise ValueError('Candidate archive size mismatch')
        read_tv_archive(archive,metadata['artifact']['sha256'],metadata,output)
    recheck(metadata)

def api(path,paginate=False):
    command=['gh','api','repos/'+REPO+'/'+path]
    if paginate:command+=['--paginate','--slurp']
    return json.loads(subprocess.check_output(command))

def content_bytes(name,source):
    value=api('contents/'+name+'?ref='+source)
    if value.get('encoding')!='base64':raise ValueError('Missing committed candidate metadata')
    return base64.b64decode(value['content'],validate=False)

def contents(name,source):return json.loads(content_bytes(name,source))

def verify_direct_workflow(source):
    if content_bytes(DIRECT_WORKFLOW,source)!=(ROOT/DIRECT_WORKFLOW).read_bytes():raise ValueError('Candidate workflow differs from trusted signing tools')

def inspect_build(run_id,tag,*,original=False,preliminary=False,source_sha=None,branch=None,direct_tv=False):
    if original and (preliminary or direct_tv):raise ValueError('Original channel requires a full candidate')
    run=api('actions/runs/'+str(run_id))
    attempt=run.get('run_attempt')
    if type(attempt) is not int or attempt<=0:raise ValueError('Exact positive build attempt required')
    jobs=[j for page in api('actions/runs/'+str(run_id)+'/attempts/'+str(attempt)+'/jobs?per_page=10',True) for j in page['jobs']]
    source=run.get('head_sha','')
    if not re.fullmatch('[a-f0-9]{40}',source):raise ValueError('Invalid candidate source')
    versions=contents('release-versions.json',source)
    releases=[r for page in api('releases?per_page=100',True) for r in page]
    metadata=validate_run(run,jobs,tag,versions,[r['tag_name'] for r in releases if not r['draft']],preliminary=preliminary,source_sha=source_sha,branch=branch,direct_tv=direct_tv)
    if preliminary:
        ref=api('git/ref/heads/'+quote(branch,safe='/'))
        if (ref.get('ref')!='refs/heads/'+branch or ref.get('object',{}).get('type')!='commit'
                or ref['object'].get('sha')!=source_sha):raise ValueError('Selected branch no longer points to the exact candidate source')
        try:api('git/ref/tags/'+quote(branch,safe='/'))
        except subprocess.CalledProcessError as error:
            try:missing=str(json.loads(error.output).get('status'))=='404'
            except (ValueError,TypeError,AttributeError):missing=False
            if not missing:raise
        else:raise ValueError('Candidate branch name also identifies a tag')
    if contents('release-plan.json',source).get('version')!=versions['release']:raise ValueError('Candidate plan/version mismatch')
    stable=contents('release-versions.json','main')['release']
    if tuple(map(int,versions['release'].split('.')))<=tuple(map(int,stable.split('.'))):raise ValueError('Candidate must advance the published baseline')
    artifacts=[a for page in api('actions/runs/'+str(run_id)+'/artifacts?per_page=100',True) for a in page['artifacts']]
    if direct_tv:verify_direct_workflow(source)
    metadata['artifact']=artifact_info(artifacts,run,direct_tv=direct_tv)
    if original:
        metadata['original_artifact']=artifact_info(artifacts,run,original=True)
        if metadata['original_artifact']['id']==metadata['artifact']['id']:
            raise ValueError('Original packages require a distinct artifact')
    return metadata

def recheck(metadata):
    options=dict(preliminary=True,source_sha=metadata['source'],branch=metadata['branch']) if metadata.get('preliminary') is True else {}
    if metadata.get('direct_tv') is True:options['direct_tv']=True
    if 'original_artifact' in metadata:options['original']=True
    if inspect_build(metadata['run_id'],metadata['release'],**options)!=metadata:raise ValueError('Candidate run, attempt or artifact changed')

def verify_system_pin(metadata):
    if metadata.get('preliminary') or metadata.get('direct_tv'):
        raise ValueError('System QA requires a complete pinned build')
    branch=api('git/ref/heads/release%2Fnext')
    head=branch.get('object', {}).get('sha','')
    checkout=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
    if branch.get('ref')!='refs/heads/release/next' or not re.fullmatch('[a-f0-9]{40}',head) or head!=checkout:
        raise ValueError('System QA requires the current release/next checkout')
    plan=contents('release-plan.json',head)
    expected={k:metadata[k] for k in ('source','run_id','attempt')}
    if plan.get('build')!=expected or 'v'+str(plan.get('version'))!=metadata['release']:
        raise ValueError('System QA requires the currently selected release build')
    VERIFY_BUILD_INPUTS(metadata['source'],head,ROOT)


def prepare_original(metadata, desktop, output):
    from cytv import package
    from homebrew.transition import original
    selected = metadata['original_artifact']
    manifest = package.verify_payload(desktop)
    if manifest.get('canonical_root') is not True or manifest.get('pair_catalog') is not True:
        raise ValueError('Expected the canonical desktop inventory')
    with tempfile.TemporaryDirectory(dir=desktop.parent) as tmp:
        tmp = Path(tmp)
        archive = tmp / 'original.zip'
        with archive.open('xb') as stream:
            subprocess.run(['gh','api','repos/'+REPO+'/actions/artifacts/'+str(selected['id'])+'/zip'],
                           stdout=stream,check=True)
        if archive.stat().st_size != selected['size'] or digest(archive.read_bytes()) != selected['sha256']:
            raise ValueError('Original artifact changed')
        payload = tmp / 'original'
        extract_original(archive, payload)
        original.stage(payload, desktop / 'original-system')
        prepare_catalog(metadata, desktop / 'original-system', output, single_tile=False)


def extract_original(archive, payload):
    from cytv.package import safe_name
    with zipfile.ZipFile(archive) as z:
        if len(z.infolist()) > 8192 or sum(x.file_size for x in z.infolist()) > 768*1024*1024:
            raise ValueError('Oversized original payload')
        payload.mkdir()
        for item in z.infolist():
            if item.is_dir():
                continue
            if stat.S_ISLNK(item.external_attr >> 16) or item.file_size > MAX_TAR:
                raise ValueError('Invalid original member')
            dest = payload / safe_name(item.filename)
            dest.parent.mkdir(parents=True,exist_ok=True)
            with z.open(item) as source, dest.open('xb') as target:
                shutil.copyfileobj(source, target)


def system_notes(metadata):
    return ('Unpublished System QA only; source '+metadata['source']+
            '; build '+str(metadata['run_id'])+':'+str(metadata['attempt'])+
            '; artifact '+metadata['artifact']['sha256']+
            ('; original '+metadata['original_artifact']['sha256'] if 'original_artifact' in metadata else '')+'.')


def check_desktop_root_route(manifest, metadata):
    """Explain unsupported offers before the protected signing step."""
    if manifest['supervisor'] == 3:
        if metadata.get('preliminary'):
            raise ValueError('Ribbon protocol 3 requires the direct TV workflow for preliminary Root QA')
        raise ValueError('Ribbon protocol 3 requires a pinned full build and system_candidate_qa=true '
                         'with publish=false. Check the TV product generation before device admission.')


def prepare(metadata,source,output,*,system_qa=False,single_tile=False):
    if single_tile and not system_qa:raise ValueError('Single-tile candidate requires full System QA provenance')
    source=Path(source).resolve(strict=True);output=Path(output).absolute()
    if subprocess.check_output(['git','rev-parse','HEAD'],cwd=source,text=True).strip()!=metadata['source'] or subprocess.check_output(['git','status','--porcelain'],cwd=source).strip():
        raise ValueError('Clean checkout of the exact build source is required')
    if (source/'updater-service/release-public.pem').read_bytes()!=(ROOT/'updater-service/release-public.pem').read_bytes():raise ValueError('Candidate release key differs from trusted signing tools')
    recheck(metadata)
    if system_qa:verify_system_pin(metadata)
    if metadata.get('direct_tv') is True:
        prepare_direct(metadata,output)
        return
    from PyInstaller.archive.readers import CArchiveReader
    output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='root-candidate-',dir=output.parent) as tmp:
        tmp=Path(tmp);archive=tmp/'cli.zip'
        with archive.open('wb') as stream:subprocess.run(['gh','api','repos/'+REPO+'/actions/artifacts/'+str(metadata['artifact']['id'])+'/zip'],stdout=stream,check=True)
        if archive.stat().st_size!=metadata['artifact']['size']:raise ValueError('Candidate archive size mismatch')
        cli=tmp/'cytv';read_cli_archive(archive,metadata['artifact']['sha256'],cli)
        packaged=CArchiveReader(str(cli));entries=payload_entries(packaged.toc)
        payload=tmp/'payload';payload.mkdir()
        sys.path.insert(0,str(ROOT))
        from cytv.package import safe_name
        for name,_ in entries:
            relative=safe_name(name.replace('\\','/')[len('payload/'):]);target=payload/relative
            target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(packaged.extract(name))
        if 'original_artifact' in metadata:
            if not system_qa or single_tile:raise ValueError('Invalid original channel selection')
            prepare_original(metadata,payload,output)
        elif system_qa:
            prepare_system_inputs(metadata,payload,output,single_tile=single_tile)
        else:
            prepare_inputs(metadata,source,payload,output,notes_for(metadata))
    if system_qa:
        metadata=dict(metadata,files={path.name:digest(path.read_bytes()) for path in sorted(output.iterdir())})
    else:
        manifest=json.loads((output/'manifest.json').read_text())
        check_desktop_root_route(manifest, metadata)
        metadata=dict(metadata,files={c['url'].rsplit('/',1)[1]:c['sha256'] for c in manifest['components']})
    (output/'PROVENANCE.json').write_text(json.dumps(metadata,indent=2)+'\n')
    recheck({k:v for k,v in metadata.items() if k!='files'})

def check_system_bundle(bundle_manifest, generation, expected_engine):
    actual_generation=bundle_manifest.get('product_schema',1)
    if type(actual_generation) is not int or actual_generation!=generation:
        raise ValueError(f'Candidate product generation {actual_generation!r} does not match System QA '
                         f'generation {generation}. Use a matching build, never relabel the payload.')
    if bundle_manifest.get('engine_version')!=expected_engine:
        raise ValueError('Candidate engine version differs from signing tools')


def prepare_system_inputs(metadata,payload,output,*,single_tile=False):
    # Use only the signing workflow's source and parse the candidate as data.
    sys.path.insert(0,str(ROOT))
    from cytv import package
    manifest = package.verify_payload(payload)
    runpy.run_path(str(ROOT/'scripts/build-cytv.py'))['verify_release_versions'](payload,metadata['versions'])
    if manifest.get('canonical_root') is True:
        from cytv import package_identity as ids
        if not single_tile or package.ROOT_APP != ids.ROOT_HOME or manifest.get('pair_catalog') is not True:
            raise ValueError('Use clean_pair_qa with a complete clean installer')
        with tempfile.TemporaryDirectory(dir=payload.parent) as tmp:
            stage = Path(tmp)
            stage_pair_catalog(payload, stage, manifest)
            return prepare_catalog(metadata, stage, output, single_tile=True, clean_pair=True)
    if single_tile and package.ROOT_APP == 'click.cytv.root.home':
        raise ValueError('Clean QA cannot use historical packages')
    prepare_catalog(metadata, payload, output, single_tile=single_tile)


def stage_pair_catalog(payload, stage, manifest):
    # This projection is limited to the exact CLI inventory. No independent
    # Homebrew artifact or executable from the candidate is loaded.
    from cytv import package, package_identity as ids
    def copy(name, target):
        raw = (payload / package.safe_name(name)).read_bytes()
        if digest(raw) != manifest['files'].get(name):
            raise ValueError('Unverified clean System QA member')
        dest = stage / package.safe_name(target)
        dest.parent.mkdir(parents=True, exist_ok=True)
        with dest.open('xb') as stream:
            stream.write(raw)
    extra = list(ids.OVERLAY_GRAPHICS.values()) if 'unified-no-root/overlay.ipk' in manifest['files'] else []
    for name in (*ids.GRAPHICS.values(), *extra, 'helper.ipk'):
        copy('unified-no-root/' + name, name)
    for name in manifest['files']:
        if name.startswith(('pair-catalog/root/', 'pair-catalog/root-720p/')):
            copy(name, name[len('pair-catalog/'):])
        elif name.startswith('pair-system-updater/'):
            copy(name, name[len('pair-'):])


def prepare_catalog(metadata, payload, output, *, single_tile, clean_pair=False, notes=None):
    build=runpy.run_path(str(ROOT/'system-updater/build.py'))
    verification=runpy.run_path(str(ROOT/'scripts/prepare-release.py'))
    bundle=payload/'system-updater'
    if (bundle/'system_updater/bootstrap-public.pem').read_bytes()!=(ROOT/'system-updater/bootstrap-public.pem').read_bytes():
        raise ValueError('Candidate bootstrap trust root mismatch')
    bundle_manifest=json.loads((bundle/'bundle.json').read_text())
    generation=2 if single_tile else 1
    expected_engine=build['SINGLE_TILE_ENGINE_VERSION' if single_tile else 'ENGINE_VERSION']
    check_system_bundle(bundle_manifest, generation, expected_engine)
    output.mkdir(parents=True,exist_ok=False)
    manifests=build['prepare_release'](payload,output,metadata['release'],system_notes(metadata) if notes is None else notes,single_tile=single_tile)
    if set(manifests)!={'root','root-720p','no-root','no-root-720p'}:
        raise ValueError('All four System variants are required')
    files={item.name:item.read_bytes() for item in output.iterdir()}
    verification['verify_system_assets'](manifests,{'tag':metadata['release'],'versions':metadata['versions']},files,single_tile=single_tile,clean_pair=clean_pair)
    catalog=json.loads(files['system-bootstrap-manifest.json'])
    raw=files['system-engine_'+expected_engine+'.tar.gz']
    verification['verify_engine_transition'](catalog['engine'],raw,build['engine_archive'](bundle),None)


def prepare_inputs(metadata,source,payload,output,notes):
    # Preliminary branches supply data only. Never execute candidate code in a
    # job that will later receive a signing key, even before the key is exposed.
    tools=ROOT
    program='''import json,runpy,sys\nfrom pathlib import Path\nroot,payload,out=map(Path,sys.argv[1:4]);sys.path.insert(0,str(root))\nfrom cytv import package\npackage.verify_payload(payload)\nversions=json.loads(sys.argv[6])\nrunpy.run_path(str(root/'scripts/build-cytv.py'))['verify_release_versions'](payload,versions)\nbuild=runpy.run_path(str(root/'system-updater/build.py'))\nmanifest,raws=build['release_set'](payload,'root',sys.argv[4],local=False,notes=sys.argv[5])\nout.mkdir(parents=True,exist_ok=False)\n(out/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\\n')\nfor c in manifest['components']:(out/package.safe_name(c['url'].rsplit('/',1)[1])).write_bytes(raws[c['name']])\n'''
    subprocess.run([sys.executable,'-c',program,str(tools),str(payload),str(output),metadata['release'],notes,json.dumps(metadata['versions'])],check=True,cwd=tools)


def notes_for(metadata):
    prefix='PRELIMINARY Root QA; package job '+str(metadata['package_job']['id'])+'; full validation not required or established; not final release acceptance. ' if metadata.get('preliminary') is True else ''
    return prefix+'Unpublished Root QA only; source '+metadata['source']+'; build '+str(metadata['run_id'])+':'+str(metadata['attempt'])+'; artifact '+metadata['artifact']['sha256']+'. No stable publication or No-root approval.'

def main():
    os.umask(0o077)
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=('inspect','prepare','recheck'));p.add_argument('--run-id',type=int);p.add_argument('--tag');p.add_argument('--metadata',type=Path,required=True);p.add_argument('--source',type=Path);p.add_argument('--output',type=Path);p.add_argument('--preliminary',action='store_true');p.add_argument('--direct-tv',action='store_true');p.add_argument('--system-qa',action='store_true');p.add_argument('--original',action='store_true');p.add_argument('--single-tile',action='store_true');p.add_argument('--source-sha');p.add_argument('--branch');args=p.parse_args()
    if args.original and (not args.system_qa or args.single_tile):p.error('Expected original System QA only')
    if args.single_tile and not args.system_qa:p.error('--single-tile requires --system-qa')
    if args.action=='inspect':
        if not args.run_id or not args.tag:p.error('inspect needs --run-id and --tag')
        value=inspect_build(args.run_id,args.tag,original=args.original,preliminary=args.preliminary,source_sha=args.source_sha,branch=args.branch,direct_tv=args.direct_tv)
        if args.system_qa:verify_system_pin(value)
        args.metadata.parent.mkdir(parents=True,exist_ok=True);args.metadata.write_text(json.dumps(value,indent=2)+'\n')
        if os.environ.get('GITHUB_OUTPUT'):
            with open(os.environ['GITHUB_OUTPUT'],'a') as f:f.write('source='+value['source']+'\nattempt='+str(value['attempt'])+'\n')
    else:
        value=json.loads(args.metadata.read_text())
        if args.original != ('original_artifact' in value):
            raise ValueError('Selected original channel and provenance disagree')
        if args.action=='recheck':
            recheck(value)
            if args.system_qa:verify_system_pin(value)
        else:
            if not args.source or not args.output:p.error('prepare needs --source and --output')
            prepare(value,args.source,args.output,system_qa=args.system_qa,single_tile=args.single_tile)
    scope='System catalog' if args.system_qa else 'Root-only'
    print('Verified '+scope+' candidate inputs; no release published.')

if __name__=='__main__':main()
