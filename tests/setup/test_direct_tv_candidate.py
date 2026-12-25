"""Direct TV QA is bounded, source-bound data; never release acceptance."""
import hashlib, importlib.util, json, tempfile, unittest, zipfile
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('feeds_direct',ROOT/'scripts/root-candidate-feeds.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class DirectAdmission(unittest.TestCase):
 def setUp(self):
  self.versions=json.loads((ROOT/'release-versions.json').read_text())
  self.run={'id':12,'run_attempt':2,'head_sha':'a'*40,'head_branch':'codex/qa','head_repository':{'full_name':m.REPO},'event':'workflow_dispatch','path':'.github/workflows/tv-candidate.yml','status':'completed','conclusion':'success'}
  self.job={'id':56,'name':'build-root-tv','run_id':12,'run_attempt':2,'head_sha':'a'*40,'status':'completed','conclusion':'success'}
 def validate(self,run=None,jobs=None):
  return m.validate_run(run or self.run,jobs or [self.job],'v'+self.versions['release'],self.versions,[],preliminary=True,direct_tv=True,source_sha='a'*40,branch='codex/qa')
 def test_direct_job_is_bound_to_origin_source_workflow_and_attempt(self):
  value=self.validate();self.assertIs(value['direct_tv'],True);self.assertEqual(value['workflow'],self.run['path'])
  for field,val in [('path','.github/workflows/cytv.yml'),('head_repository',{'full_name':'other/repo'}),('head_sha','b'*40),('run_attempt',3),('status','in_progress')]:
   with self.subTest(field=field),self.assertRaises(ValueError):self.validate(run=dict(self.run,**{field:val}))
  for field,val in [('run_id',13),('run_attempt',1),('name','other'),('head_sha','b'*40)]:
   with self.subTest(field=field),self.assertRaises(ValueError):self.validate(jobs=[dict(self.job,**{field:val})])
 def test_direct_mode_requires_preliminary_and_explicit_source(self):
  with self.assertRaises(ValueError):m.validate_run(self.run,[self.job],'v'+self.versions['release'],self.versions,[],direct_tv=True)
 def test_exact_direct_artifact_and_digest_required(self):
  a={'id':8,'name':'root-tv-candidate','expired':False,'size_in_bytes':30,'digest':'sha256:'+'b'*64,'workflow_run':{'id':12,'head_sha':'a'*40}}
  self.assertEqual(m.artifact_info([a],self.run,direct_tv=True)['id'],8)
  for changed in [dict(a,name='cytv-macos-arm64'),dict(a,digest='bad'),dict(a,workflow_run={'id':13,'head_sha':'a'*40})]:
   with self.assertRaises(ValueError):m.artifact_info([changed],self.run,direct_tv=True)
 def test_workflow_source_must_match_trusted_tools(self):
  with patch.object(m,'content_bytes',return_value=b'foreign workflow'),self.assertRaises(ValueError):m.verify_direct_workflow('a'*40)
  raw=(ROOT/'.github/workflows/tv-candidate.yml').read_bytes()
  with patch.object(m,'content_bytes',return_value=raw):m.verify_direct_workflow('a'*40)
 def test_zip_rejects_traversal_symlink_duplicate_and_oversize(self):
  for name,mode,duplicate in [('../manifest.json',0,False),('manifest.json',0o120777,False),('manifest.json',0,True)]:
   with tempfile.TemporaryDirectory() as temp:
    archive=Path(temp)/'candidate.zip'
    with zipfile.ZipFile(archive,'w') as z:
     info=zipfile.ZipInfo(name);info.external_attr=mode<<16;z.writestr(info,b'{}')
     if duplicate:z.writestr(name,b'{}')
    with self.assertRaises(ValueError):m.read_tv_archive(archive,hashlib.sha256(archive.read_bytes()).hexdigest(),{},Path(temp)/'out')
 def test_recheck_binds_direct_mode_and_attempt_artifact(self):
  meta=dict(self.validate(),artifact={'id':8,'sha256':'b'*64,'size':30})
  with patch.object(m,'inspect_build',return_value=meta) as check:
   m.recheck(meta);self.assertTrue(check.call_args.kwargs['direct_tv'])
  for field,value in [('attempt',3),('artifact',{'id':9,'sha256':'c'*64,'size':30})]:
   with patch.object(m,'inspect_build',return_value=dict(meta,**{field:value})),self.assertRaises(ValueError):m.recheck(meta)
 def bundle(self):
  import sys
  sys.path.insert(0,str(ROOT))
  from cytv import package
  metadata=dict(self.validate(),artifact={'id':8,'sha256':'b'*64,'size':30})
  infra={n:b'fixture' for n in m.infrastructure_paths()};infra['updater/updater/release-public.pem']=(ROOT/'updater-service/release-public.pem').read_bytes();infra['updater/package.json']=json.dumps({'name':'com.cleanyourtv.root.updater.service','version':self.versions['updater']}).encode()
  components=[];files={}
  for name,app in [('root','com.cleanyourtv.root.preview'),('root-updater','com.cleanyourtv.root.updater')]:
   version=self.versions['root' if name=='root' else 'updater'];prefix='usr/palm/applications/'+app+'/'
   payload={prefix+'appinfo.json':json.dumps({'id':app,'version':version,'type':'web','main':'index.html'}).encode(),prefix+'index.html':b'fixture','usr/palm/packages/'+app+'/packageinfo.json':json.dumps({'id':app,'app':app,'version':version,'services':[app+'.service']}).encode()}
   if name=='root':payload.update({'usr/palm/services/'+app+'.service/'+n[8:]:b for n,b in infra.items() if n.startswith('service/')})
   raw=package.ipk(app,version,payload);filename=app+'_'+version+'_all.ipk';files[filename]=raw
   components.append({'name':name,'kind':'ipk','application':app,'version':version,'url':'https://github.com/'+m.REPO+'/releases/download/'+metadata['release']+'/'+filename,'size':len(raw),'sha256':m.digest(raw)})
  filename='root-infrastructure_'+self.versions['root']+'.tar.gz';raw=package.tgz(infra,directories=False);files[filename]=raw
  components.append({'name':'root-infrastructure','kind':'infrastructure','version':self.versions['root'],'url':'https://github.com/'+m.REPO+'/releases/download/'+metadata['release']+'/'+filename,'size':len(raw),'sha256':m.digest(raw)})
  files['manifest.json']=json.dumps({'schema':1,'release':metadata['release'],'edition':'root','supervisor':1,'minimumSupervisorVersion':'1.1.1','notes':'fixture','components':components}).encode()
  p={k:metadata[k] for k in ('source','run_id','attempt','versions','public_key_sha256')};p.update(schema=1,workflow=m.DIRECT_WORKFLOW,repository=m.REPO);files['PROVENANCE.json']=json.dumps(p).encode()
  return files,metadata
 def test_complete_bundle_preserves_package_bytes_and_replaces_untrusted_notes(self):
  files,meta=self.bundle()
  with tempfile.TemporaryDirectory() as temp:
   archive=Path(temp)/'candidate.zip'
   with zipfile.ZipFile(archive,'w') as z:
    for n,b in files.items():z.writestr(n,b)
   out=Path(temp)/'result';m.read_tv_archive(archive,m.digest(archive.read_bytes()),meta,out)
   signed=json.loads((out/'PROVENANCE.json').read_text());self.assertEqual(signed['source'],meta['source'])
   self.assertEqual(json.loads((out/'manifest.json').read_text())['notes'],m.notes_for(meta))
   for n,b in files.items():
    if n not in ('manifest.json','PROVENANCE.json'):self.assertEqual((out/n).read_bytes(),b)
   with self.assertRaises(ValueError):m.read_tv_archive(archive,'0'*64,meta,Path(temp)/'bad')
 def test_bundle_rejects_changed_provenance_versions_key_and_incomplete_packages(self):
  for field,value in [('source','c'*40),('run_id',13),('attempt',1),('workflow','.github/workflows/cytv.yml'),('public_key_sha256','0'*64)]:
   files,meta=self.bundle();p=json.loads(files['PROVENANCE.json']);p[field]=value;files['PROVENANCE.json']=json.dumps(p).encode()
   with self.subTest(field=field),self.assertRaises(ValueError):m.validate_tv_bundle(files,meta)
  files,meta=self.bundle();manifest=json.loads(files['manifest.json']);manifest['components'][0]['version']='9.9.9';files['manifest.json']=json.dumps(manifest).encode()
  with self.assertRaises(ValueError):m.validate_tv_bundle(files,meta)
  files,meta=self.bundle();del files[next(n for n in files if n.endswith('.ipk'))]
  with self.assertRaises(ValueError):m.validate_tv_bundle(files,meta)
 def test_complete_zip_rejects_link_and_oversized_metadata(self):
  for damage in ('link','metadata','path'):
   files,meta=self.bundle()
   with tempfile.TemporaryDirectory() as temp:
    archive=Path(temp)/'candidate.zip'
    with zipfile.ZipFile(archive,'w') as z:
     for n,b in files.items():
      info=zipfile.ZipInfo('../'+n if damage=='path' and n=='manifest.json' else n)
      if damage=='link' and n=='manifest.json':info.external_attr=0o120777<<16
      z.writestr(info,b'x'*65537 if damage=='metadata' and n=='manifest.json' else b)
    with self.subTest(damage=damage),self.assertRaises(ValueError):m.read_tv_archive(archive,m.digest(archive.read_bytes()),meta,Path(temp)/'out')
 def test_nested_archives_reject_missing_runtime_foreign_paths_and_changed_key(self):
  from cytv import package
  for damage in ('key','missing','path','version','service'):
   files,meta=self.bundle();manifest=json.loads(files['manifest.json']);c=manifest['components'][2];name=c['url'].rsplit('/',1)[1];infra=m.bounded_package_module().archive(files[name])
   if damage=='key':infra['updater/updater/release-public.pem']=b'foreign key'
   if damage=='missing':del infra[next(n for n in infra if n.startswith('runtime/'))]
   if damage=='path':infra['foreign/file']=b'foreign'
   if damage=='version':infra['updater/package.json']=b'{"name":"com.cleanyourtv.root.updater.service","version":"9.9.9"}'
   if damage=='service':infra[next(n for n in infra if n.startswith('service/'))]=b'changed'
   raw=package.tgz(infra,directories=False);files[name]=raw;c['size']=len(raw);c['sha256']=m.digest(raw);files['manifest.json']=json.dumps(manifest).encode()
   with self.subTest(damage=damage),self.assertRaises(ValueError):m.validate_tv_bundle(files,meta)

 def companion_bundle(self, wire, mutate=None):
  from cytv import package
  from scripts.home_assets import ROOT_HOME_FILES, ROOT_UI_FILES
  files,meta=self.bundle()
  manifest=json.loads(files['manifest.json'])
  manifest.update(supervisor=wire,minimumSupervisorVersion={1:'1.1.1',2:'1.2.10',3:'1.2.12'}[wire])
  component=next(c for c in manifest['components'] if c['name']=='root')
  archive=component['url'].rsplit('/',1)[1]
  data=package.data_files(files[archive])
  prefix='usr/palm/applications/'+component['application']+'/'
  parent=json.loads(data[prefix+'appinfo.json'])
  parent.update(resolution='1920x1080',defaultWindowType='card',handlesRelaunch=True)
  data[prefix+'appinfo.json']=json.dumps(parent).encode()
  def companion(slug,names,info,overrides):
   directory=prefix+slug+'-companion/'
   sources={n:(directory+'files/'+n if n in overrides else prefix+n) for n in names}
   for n,source in sources.items():
    data.setdefault(source,b'fixture')
   data[sources['appinfo.json']]=json.dumps(info).encode()
   data[directory+'manifest.json']=json.dumps({'schema':1,'version':info['version'],'files':sources}).encode()
  if wire>=2:
   saver=json.loads((ROOT/'screensaver/appinfo.json').read_text())
   companion('screensaver',m.bounded_package_module().SCREENSAVER_FILES,saver,{'appinfo.json','index.html','icon.png'})
  if wire==3:
   names={n for n in (*ROOT_HOME_FILES,*ROOT_UI_FILES) if n!='root-profile.js' and not n.startswith('themes/ribbon/videos/')}
   names.update(('apps.js','config.js','compat-LICENSE.txt','compat-polyfills.js','ribbon-popup.js',
                 'screensaver-config.js','home-root-icon.png','home-root-largeIcon.png'))
   info=dict(parent,id='com.cleanyourtv.root.ribbon.popup',visible=False,defaultWindowType='popup',transparent=True,
             keepAlive=True,icon='home-root-icon.png',largeIcon='home-root-largeIcon.png',requiredACG=['application.launcher','network.query'])
   companion('ribbon',names,info,{'appinfo.json','index.html','app.js','ribbon-popup.js','builtin-themes.json',
                                 'builtin-theme-files.json','themes/ribbon/cytv-theme.json'})
   for n in ('ribbon-card.js','ribbon-home-entry.js'):
    data[prefix+n]=b'fixture'
  if mutate:mutate(manifest,data,prefix)
  raw=package.ipk(component['application'],component['version'],data)
  files[archive]=raw;component.update(size=len(raw),sha256=m.digest(raw));files['manifest.json']=json.dumps(manifest).encode()
  return files,meta

 def test_direct_root_all_three_wire_versions(self):
  for wire in (1,2,3):
   with self.subTest(wire=wire):
    files,meta=self.companion_bundle(wire)
    self.assertEqual(m.validate_tv_bundle(files,meta)['supervisor'],wire)

 def test_older_wire3_ribbon_inventory_remains_supported(self):
  # Older packages carry Minimal's catalogue files from the maintainer fork.
  current='theme-catalog/invrnt--tv-themes--minimal/bc0a3706e58d9592d763b5f96d0e29b004d703fd9930792a96ad326ffd5583a2/'
  fork='theme-catalog/razdva122--tv-themes--minimal/47e4bdcdb3ab8dd3e28c6d0088125c67e2c994fe532d541970d13b1c173aacc8/'
  def older(visibility):
   def change(_manifest, data, prefix):
    recipe=prefix+'ribbon-companion/manifest.json'
    spec=json.loads(data[recipe])
    for name in [n for n in spec['files'] if n.startswith(current)]:
     source=spec['files'].pop(name)
     renamed=name.replace(current,fork)
     spec['files'][renamed]=prefix+renamed
     data[prefix+renamed]=data.pop(source)
    if not visibility:
     del data[spec['files'].pop('page-visibility.js')]
    data[recipe]=json.dumps(spec).encode()
   return change
  for visibility in (True,False):
   with self.subTest(visibility=visibility):
    files,meta=self.companion_bundle(3,older(visibility))
    self.assertEqual(m.validate_tv_bundle(files,meta)['supervisor'],3)

 def test_direct_single_window_root_requires_a_closed_compatibility_popup(self):
  def single_window(active, extra=False):
   def change(manifest,data,prefix):
    parent=json.loads(data[prefix+'appinfo.json'])
    parent.update(defaultWindowType='popup',transparent=True,keepAlive=True)
    data[prefix+'appinfo.json']=json.dumps(parent).encode()
    for filename in ('ribbon-card.js','ribbon-home-entry.js'):
     del data[prefix+filename]
    data[prefix+'root-window.js']=b'fixture'
    data[prefix+'index.html']=b'<script src="root-window.js"></script>'
    companion=prefix+'ribbon-companion/files/'
    page=(b'<!DOCTYPE html><html><head>'
          b'<meta charset="utf-8"><title>Ribbon</title>'
          b'<script src="ribbon-popup.js"></script></head><body>\n</body></html>')
    data[companion+'index.html']=page.replace(b'</body>',b'<script src="app.js"></script></body>') if extra else page
    data[companion+'ribbon-popup.js']=b'window.activate();\n' if active else b'window.close();\n'
   return change
  files,meta=self.companion_bundle(3,single_window(False))
  self.assertEqual(m.validate_tv_bundle(files,meta)['supervisor'],3)
  for change in (single_window(True),single_window(False,extra=True)):
   files,meta=self.companion_bundle(3,change)
   with self.assertRaisesRegex(ValueError,'inert Ribbon companion'):
    m.validate_tv_bundle(files,meta)

 def test_wire3_requires_both_explicit_direct_and_preliminary(self):
  files,meta=self.companion_bundle(3)
  for key,val in [('direct_tv',False),('preliminary',False),('workflow','.github/workflows/cytv.yml'),('schema',True)]:
   with self.subTest(key=key),self.assertRaises(ValueError):m.validate_tv_bundle(files,dict(meta,**{key:val}))

 def test_wire3_rejects_relabelled_incomplete_or_foreign_companions(self):
  def damage(case):
   def change(manifest,data,p):
    slug='screensaver' if case.startswith('saver') else 'ribbon'
    key=p+slug+'-companion/manifest.json';spec=json.loads(data[key]);mapping=spec['files']
    if case=='floor':manifest['minimumSupervisorVersion']='1.2.11'
    elif case=='downgrade':manifest.update(supervisor=2,minimumSupervisorVersion='1.2.10')
    elif case=='saver-missing':del data[key];return
    elif case=='saver-partial':del mapping['renderer.js']
    elif case=='saver-script-redirect':
     mapping['settings.js']=p+'apps.js'
    elif case=='incomplete':del mapping['apps.js']
    elif case=='shared-replaced':
     mapping['apps.js']=p+'ribbon-companion/files/apps.js';data[mapping['apps.js']]=b'unreviewed override'
    elif case=='private-redirected':
     del data[mapping['app.js']];mapping['app.js']=p+'app.js';data[p+'app.js']=b'foreign role'
    elif case=='incorrect-name':
     mapping['new-runtime.js']=mapping.pop('apps.js')
    elif case=='wrong-parent-generation':
     parent=json.loads(data[p+'appinfo.json']);parent['cytvProductGeneration']=2;data[p+'appinfo.json']=json.dumps(parent).encode()
    elif case=='stray-alias':
     data[p+'other/ribbon-companion/manifest.json']=data[key]
    elif case=='old-wire':manifest.update(supervisor=1,minimumSupervisorVersion='1.1.1')
    elif case=='stale-routes':
     manifest.update(supervisor=2,minimumSupervisorVersion='1.2.10')
     for path in list(data):
      if path.startswith(p+'ribbon-companion/'):del data[path]
     return
    elif case=='duplicate-json':
     data[key]=data[key].replace(b'"schema": 1',b'"schema": 999, "schema": 1');return
    elif case=='missing-data':del data[mapping['ribbon-popup.js']]
    elif case=='foreign-source':mapping['ribbon-popup.js']=next(n for n in data if n.startswith('usr/palm/services/'))
    elif case=='extra-file':data[p+'ribbon-companion/files/unmapped.js']=b'orphan'
    elif case=='service-file':mapping['services.json']=p+'apps.js'
    elif case=='traversal':mapping['../app.js']=mapping.pop('app.js')
    elif case=='version':spec['version']='9.9.9'
    else:
     info=json.loads(data[mapping['appinfo.json']])
     field,value={'wrong-id':('id','com.gathin.tvhome.ribbon'),'hd':('resolution','1280x720'),
                  'permissions':('requiredACG',['application.launcher','network.query','extra']),
                  'privileged':('privilegedJail',True),'services':('services',['unexpected']),
                  'saver-services':('services',['unexpected']), 'saver-acg-type':('requiredACG',False)}[case]
     info[field]=value;data[mapping['appinfo.json']]=json.dumps(info).encode()
    data[key]=json.dumps(spec).encode()
   return change
  for case in ('floor','downgrade','saver-missing','saver-partial','incomplete','missing-data','foreign-source',
               'extra-file','service-file','traversal','version','wrong-id','hd','permissions','privileged','services','saver-services',
               'shared-replaced','private-redirected','incorrect-name','wrong-parent-generation','stray-alias','old-wire',
               'stale-routes','duplicate-json','saver-acg-type','saver-script-redirect'):
   with self.subTest(case=case),self.assertRaises(ValueError):
    m.validate_tv_bundle(*self.companion_bundle(3,damage(case)))

 def test_direct_wire3_binds_icons_added_by_runtime_projection(self):
  def add_icon(manifest,data,prefix):
   data[prefix+'icons/ordinary.png']=(ROOT/'launcher/brand-v2-icon.png').read_bytes()

  with self.assertRaisesRegex(ValueError,'Unapproved projected Ribbon icon'):
   m.validate_tv_bundle(*self.companion_bundle(3,add_icon))
  for wire in (1,2):
   with self.subTest(wire=wire):
    self.assertEqual(m.validate_tv_bundle(*self.companion_bundle(wire,add_icon))['supervisor'],wire)

 def test_direct_provenance_matches_integer_types_and_rejects_duplicate_fields(self):
  files,meta=self.companion_bundle(3)
  meta=dict(meta,attempt=1)
  proof=json.loads(files['PROVENANCE.json']);proof['attempt']=1
  files['PROVENANCE.json']=json.dumps(proof).encode()
  self.assertEqual(m.validate_tv_bundle(files,meta)['supervisor'],3)
  for key,val in (('schema',True),('schema',1.0),('attempt',True),('attempt',1.0),
                  ('run_id',float(proof['run_id'])),('versions',dict(proof['versions'],
                   android_version_code=float(proof['versions']['android_version_code'])))):
   changed=dict(files);changed['PROVENANCE.json']=json.dumps(dict(proof,**{key:val})).encode()
   with self.subTest(key=key,value=val),self.assertRaises(ValueError):m.validate_tv_bundle(changed,meta)
  for name in ('PROVENANCE.json','manifest.json'):
   changed=dict(files);changed[name]=b'{"schema":999,'+files[name][1:]
   with self.subTest(name=name),self.assertRaises(ValueError):m.validate_tv_bundle(changed,meta)

 def test_previous_wire_rejects_orphan_companion_resources(self):
  for wire,slug in ((1,'screensaver'),(1,'ribbon'),(2,'ribbon'),(2,'screensaver')):
   def orphan(manifest,data,p):
    data[p+slug+'-companion/files/unused.js']=b'orphan'
   with self.subTest(wire=wire,slug=slug),self.assertRaises(ValueError):
    m.validate_tv_bundle(*self.companion_bundle(wire,orphan))

 def test_updater_cannot_carry_another_companion_recipe(self):
  from cytv import package
  files,meta=self.companion_bundle(3)
  manifest=json.loads(files['manifest.json'])
  component=next(c for c in manifest['components'] if c['name']=='root-updater')
  name=component['url'].rsplit('/',1)[1]
  data=package.data_files(files[name])
  data['usr/palm/applications/'+component['application']+'/ribbon-companion/manifest.json']=b'{}'
  raw=package.ipk(component['application'],component['version'],data)
  files[name]=raw;component.update(size=len(raw),sha256=m.digest(raw));files['manifest.json']=json.dumps(manifest).encode()
  with self.assertRaisesRegex(ValueError,'outside the direct Root'):m.validate_tv_bundle(files,meta)

 def test_nested_gzip_expansion_is_bounded_before_tar_parsing(self):
  import gzip
  with patch.object(m,'MAX_TAR',1024):
   parser=m.bounded_package_module()
   with self.assertRaisesRegex(ValueError,'expanded'):parser.archive(gzip.compress(b'0'*1025))
 def test_builder_refuses_uncommitted_source(self):
  spec=importlib.util.spec_from_file_location('builder',ROOT/'scripts/build-tv-candidate.py');builder=importlib.util.module_from_spec(spec);spec.loader.exec_module(builder)
  with tempfile.TemporaryDirectory() as temp,patch.object(builder.subprocess,'check_output',side_effect=['a'*40+'\n',b' M source.py\n']):
   with self.assertRaisesRegex(ValueError,'Clean'):builder.build(Path(temp)/'out','a'*40,12,2)

if __name__=='__main__':unittest.main()
