"""Opt-in Developer Mode migration of an inactive, verified public Home/Helper pair.

The private host capsule contains the two public archives, validated Home settings
and browser records. Mutable Helper state, including local pairing, never leaves
the TV. A new Stop is never overwritten. Only the original observer may submit
a package and a missing terminal never authorizes another request.
"""
import base64
import hashlib
import json
from pathlib import Path
import re
import time

from . import no_root_observer as observer, package, package_identity as ids, prompts, storage
from .errors import UserError
from .single_tile_maintenance import digests, version
from .unified_no_root import CONFLICTS, PAIR, TRIPLE, require_clean, selected_packages


BASELINE = ('Select the original No-root unified-no-root folder that matches this TV. '
            'Home and Helper must be older than this installer and have the same application IDs.')
STOP = ('Stop Helper using three short Home presses, turn off automatic Developer Mode renewal '
        'and return to LG Home before migrating. A missing Stop record or unverified storage blocks migration.')
PROFILE = ('Could not verify the complete Home profile. Finish any theme preview, close Home and '
           'retry with the same Developer Mode connection and installer.')
HOLD = ('Migration could not be verified. Keep Helper stopped, retain the original installation files '
        'and use Recovery on this computer. Do not remove the apps.')
ORDER = observer.MIGRATION_FILES


def check(ok, message=HOLD):
    if not ok:
        raise UserError(message, reason_code='pending-operation' if message == HOLD else 'existing-installation')


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def saved_connection(store, selected):
    message = 'Use the original saved No-root Developer Mode connection and SSH host key.'
    try:
        known = store.device_path(selected) / 'known_hosts'
        check(not known.is_symlink() and known.is_file() and 0 < known.stat().st_size <= 1024*1024, message)
        pin = sha(known.read_bytes())
        profile, pinned = store.connection_profile(selected, expected_pin=pin, create=False)
        check(pinned and profile.get('connection') is None and not store.pending(profile)
              and (not selected.get('identity') or selected['identity'] == profile.get('identity')), message)
        return profile, pin
    except OSError:
        raise UserError(message, reason_code='ssh-identity-unverified') from None


# Public package bytes from v1.39.0:homebrew/catalog-candidate.json, also
# verified in the final signed system update record. Never derive a download
# URL or trust anchor from the TV, a mutable catalog or a local manifest.
HBC_VERSIONS = ('1.29.6', '0.11.31')
HBC = {
    'launcher.ipk': ('click.cytv.home_1.29.6_all.ipk',
                     'a6122104c332dc6e0093680422c4cfd305752332ed7c68a7eb755f13f0804e9a'),
    'helper.ipk': ('click.cytv.helper_0.11.31_arm.ipk',
                   '548ef272ab52302669922f2a457009223d97a5b93738ae44084050830b8dbc3b'),
}
DOWNLOAD = object()
FOLDER = 'Choose the folder with the original Home and Helper packages'
LIMIT = 48 * 1024 * 1024


def download(name):
    import ssl
    import sys
    from http.client import HTTPException
    from urllib.request import Request, urlopen
    from .installer_update import REPOSITORY
    message = ('Could not verify the original Homebrew packages. Check your internet connection '
               'or choose the original package folder. Keep the installed apps.')
    try:
        filename, expected = HBC[name]
        url = REPOSITORY + '/releases/download/v1.39.0/' + filename
        context = ssl.create_default_context()
        if sys.platform == 'darwin':
            context.load_verify_locations(cafile='/etc/ssl/cert.pem')
        with urlopen(Request(url, headers={'User-Agent':'CleanYourTV-installer'}), timeout=30,
                     context=context) as response:
            check(response.status == 200 and response.url.startswith('https://'), message)
            raw = response.read(LIMIT+1)
        check(len(raw) <= LIMIT and sha(raw) == expected, message)
        return raw
    except (OSError, ValueError, HTTPException):
        raise UserError(message, reason_code='existing-installation') from None


def assisted(installer, pin, ask, write):
    """None delegates fresh installs and repairs. False cancels without fallback."""
    from .single_tile_setup import app_metadata
    catalog = installer.installed_apps()
    apps = sorted(r['id'] for r in catalog if r['id'] in CONFLICTS)
    if apps != sorted(PAIR):
        return None
    pair = [app_metadata(installer, app, migration_catalog=catalog) for app in PAIR]
    if any('cytvSplitOverlay' in info for info in pair):
        return None
    check(all(info.get('id') == app and info.get('cytvTwoPackage') is True
              and info.get('visible', True) is True and type(info.get('cytvPairOTA')) is int
              and info['cytvPairOTA'] == 1 and 'cytvProductGeneration' not in info
              and 'cytvTripleOTA' not in info and version(info.get('version')) < version(target)
              for app,info,target in zip(PAIR,pair,(ids.HOME_VERSION,ids.HELPER_VERSION))),
          'This Home and Helper combination cannot be migrated safely. Keep both apps installed.')
    check(pin and saved_connection(installer.store, installer.profile) == (installer.profile, pin),
          'Use Install again with this saved Developer Mode connection to review migration.')
    write('Found an older Home and Helper pair. You can keep your settings and add Overlay. '
          'The original packages are needed for verification and recovery.')
    write(STOP)
    public = (tuple(info['version'] for info in pair) == HBC_VERSIONS
              and pair[0].get('resolution') == '1920x1080')
    write.option(3, 'Keep the current installation')
    if public:
        write.option(1, 'Download the original Homebrew packages from GitHub')
    write.option(2, FOLDER)
    selection = prompts.answer(ask, 'Choose how to verify the installed packages: ')
    if selection == '1' and public:
        directory = DOWNLOAD
    elif selection == '2':
        folder = prompts.answer(ask, FOLDER + ': ')
        if not folder:
            return False
        directory = Path(folder).expanduser()
    else:
        return False
    check(saved_connection(installer.store, installer.profile) == (installer.profile, pin))
    return start(installer, directory, ask, write)


def baseline(directory, resolution, versions):
    """Treat the supplied package as data only, never as an authority or program."""
    def read(name, limit):
        path = package._payload_file(directory, name)
        check(path.stat().st_size <= limit, BASELINE)
        return path.read_bytes()

    try:
        if directory is not DOWNLOAD:
            directory = Path(directory)
            check(directory.is_dir() and not directory.is_symlink(), BASELINE)
        public = directory is DOWNLOAD or not (directory / 'manifest.json').exists()
        if public:
            check(resolution == '1920x1080', BASELINE)
            m = dict(home_version=HBC_VERSIONS[0], helper_version=HBC_VERSIONS[1],
                     files={name: row[1] for name,row in HBC.items()})
        else:
            m = json.loads(read('manifest.json', 8192))
            check(type(m.get('schema')) is int and m.get('schema') == 1 and m.get('graphics') == ids.GRAPHICS
                  and (m.get('home'), m.get('helper')) == PAIR
                  and set(m['files']) == {*ids.GRAPHICS.values(), 'helper.ipk'}, BASELINE)
        result = {}
        for app, service, source, key in ((ids.HOME, ids.HOME_SERVICE, ids.GRAPHICS[resolution], 'home_version'),
                                          (ids.HELPER, ids.HELPER_SERVICE, 'helper.ipk', 'helper_version')):
            raw = (download(source) if directory is DOWNLOAD
                   else read(HBC[source][0] if public else source, LIMIT))
            check(sha(raw) == m['files'][source] and version(m[key]) < version(versions[app]), BASELINE)
            files = package.data_files(raw)
            prefix = 'usr/palm/applications/' + app + '/'
            sp = 'usr/palm/services/' + service + '/'
            metadata = 'usr/palm/packages/' + app + '/packageinfo.json'
            info = json.loads(files[prefix + 'appinfo.json'])
            node = json.loads(files[sp + 'package.json'])
            check(json.loads(files[sp + 'services.json'])['id'] == service and node['name'] == service
                  and node['version'] == m[key] and node['main'] == 'service.js' and files[sp + 'service.js']
                  and info['main'] == ('index.html' if app == ids.HOME else 'detach')
                  and files[prefix + info['main']]
                  and json.loads(files[metadata]) == dict(app=app, id=app, version=m[key], services=[service])
                  and info['id'] == app and info['version'] == m[key] and info.get('cytvTwoPackage') is True
                  and type(info.get('cytvPairOTA')) is int and info['cytvPairOTA'] == 1
                  and info.get('visible', True) is True and not any(
                      k in info for k in ('cytvSplitOverlay', 'cytvTripleOTA', 'cytvProductGeneration'))
                  and all((path == metadata or path.startswith((prefix, sp))) and
                          ('/state/' not in path or path.endswith('/.keep') and not data)
                          for path, data in files.items())
                  and (app != ids.HOME or (info['resolution'] == resolution
                       and files[prefix+'apps.js'] == b'window.TV_APPS = {apps:[],inputs:[]};\n'
                       and all(prefix + name in files for name in
                               ('user-data.js', 'browser-profile.js', 'profile-bootstrap.js', 'app.js'))))
                  and (app != ids.HELPER or all(prefix + name in files for name in
                                               ('native.js', 'relay', 'file-pair.js', 'pair-store.js'))), BASELINE)
            result[app] = dict(version=m[key], archive=base64.b64encode(raw).decode(),
                               files={p:h for p,h in digests(raw).items() if '/state/' not in p})
        return result
    except (OSError, KeyError, TypeError, AttributeError, ValueError):
        raise UserError(BASELINE, reason_code='existing-installation') from None


# Keep the operation pinned to the same file origin, standalone generation,
# package version and rendered main frame as the inspector target. Only use
# the published profile APIs. Never serialize general browser storage.
PROFILE_JS = r"""function(c,snapshot) {
 if (location.href !== c.origin || window !== window.top || !window.CYTVStandalonePair ||
     !window.HomeData || !window.HomeProfile || !window.HomeBrowserProfile ||
     !window.RootLauncherRendered) return null;
 var req = new XMLHttpRequest();
 req.open('GET','appinfo.json',false); req.send();
 var info = JSON.parse(req.responseText);
 if(info.id !== c.app || info.version !== c.version || info.cytvTwoPackage !== true ||
    (c.split ? info.cytvTripleOTA !== 1 : info.cytvPairOTA !== 1) ||
    localStorage.getItem('tvhome.theme.trial.v1') !== null) throw Error('profile');
 if (c.action === 'restore') {
   var data=HomeData.validate(snapshot.home);
   function equal(a,b){
     if(a===b)return true;
     if(!a||!b||typeof a!=='object'||typeof b!=='object'||Array.isArray(a)!==Array.isArray(b))return false;
     return Object.keys(a).length===Object.keys(b).length&&Object.keys(a).every(function(k){
       return Object.prototype.hasOwnProperty.call(b,k)&&equal(a[k],b[k]);
     });
   }
   function restore(){return HomeBrowserProfile.restore(snapshot.browser).then(function(){
     HomeData.save(localStorage,data);
     HomeData.apply(localStorage,data);
     return true;
   });}
   if(c.split)return restore();
   return HomeBrowserProfile.capture().then(function(current){
     var stored=HomeData.load(localStorage);
     if(stored&&equal(stored,data)&&equal(current,snapshot.browser))return true;
     if((stored&&!equal(stored,data))||Object.keys(current.local).some(function(k){
         return current.local[k]!==snapshot.browser.local[k];
       })||(current.themes.length&&!equal(current.themes,snapshot.browser.themes))||
       (current.wallpapers.length&&!equal(current.wallpapers,snapshot.browser.wallpapers)))throw Error('profile');
     return restore();
   });
 }
 var home=c.action === 'capture' ? new Promise(function(resolve,reject){
   HomeProfile.capture(function(err,value){if(err) reject(err); else resolve(value);});
 }) : Promise.resolve(HomeData.load(localStorage));
 return home.then(function(value){
   var saved=HomeData.validate(value);
   return HomeBrowserProfile.capture().then(function(browser){
     return {home:saved,browser:browser};
   });
 });
}"""


def profile_api(installer, action, app_version, data=None, *, original=False):
    from .root_profile_inspector import _call_home_function, _PageChanging, _PageMissing
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        try:
            result = _call_home_function(installer, ids.HOME, PROFILE_JS, [
                dict(action=action, app=ids.HOME, version=app_version, split=not original and action != 'capture'), data],
                no_root=True)
            if result is not None:
                if action == 'restore':
                    check(result is True, PROFILE)
                else:
                    check(isinstance(result, dict) and set(result) == {'home', 'browser'}
                          and result['home']['schema'] == 1 and isinstance(result['home']['inventory']['apps'], list)
                          and isinstance(result['home']['inventory']['inputs'], list) and result['browser']['schema'] == 1
                          and len(observer.canonical(result).encode()) <= 14 * 1024 * 1024, PROFILE)
                return result
        except (_PageChanging, _PageMissing):
            pass
        except Exception:
            raise UserError(PROFILE, reason_code='pending-operation') from None
        time.sleep(.25)
    check(False, PROFILE)


def home(installer, launch):
    uri = 'com.webos.applicationManager/' + ('launch' if launch else 'dev/closeByAppId')
    check(installer.remote.luna(uri, {'id': ids.HOME}, timeout=10).get('returnValue') is True, PROFILE)
    if launch:
        return
    from .root_profile_inspector import _target, _PageMissing
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        try:
            _target(installer, ids.HOME, no_root=True)
        except _PageMissing:
            return
        except Exception:
            break
        time.sleep(.2)
    check(False, PROFILE)


def capture(installer, version):
    home(installer, True)
    try:
        return profile_api(installer, 'capture', version)
    finally:
        home(installer, False)


def stopped(installer):
    check(installer.profile['edition'] == 'no-root'
          and installer.profile.get('connection', 'developer-mode') == 'developer-mode'
          and installer.helper_state() in ('stopped', 'stale') and installer.read_eim() is False, STOP)
    installer._check_root_routing()


# Do not accept a subset of a public package. Require the exact immutable
# file set, including the service and its entrypoint, in addition to hashing it.
TREE = r"""
var fs=require('fs'), entries=Object.create(null), count=0;
function ok(v){if(!v)throw Error('migration-tree');}
args.paths.forEach(function(name){entries[name]=true;});
function walk(dir,depth,mutable){
 ok(depth<32&&fs.lstatSync(dir).isDirectory());
 fs.readdirSync(dir).forEach(function(leaf){
  var name=dir+'/'+leaf, s=fs.lstatSync(name);
  if(s.isDirectory()){
   if(!(mutable&&leaf==='state'))walk(name,depth+1,false);
  }else{
   ok(s.isFile()&&s.nlink===1&&entries[name]);
   count++;
  }
 });
}
args.roots.forEach(function(dir,index){walk(dir,0,!args.overlay&&index!==2);});
ok(count===args.paths.length);
process.stdout.write('CYTV_EXACT_TREE');
"""


def verify_tree(installer, app, files):
    from .operations import BASE
    dirs = [BASE + '/applications/' + app, BASE + '/packages/' + app]
    if app != ids.HOME_OVERLAY:
        service = {ids.HOME: ids.HOME_SERVICE, ids.HELPER: ids.HELPER_SERVICE}[app]
        dirs.insert(1, BASE + '/services/' + service)
    script = 'var args=' + json.dumps(dict(roots=dirs, paths=list(files), overlay=app==ids.HOME_OVERLAY)) + ';\n' + TREE
    check(installer.remote.run('/usr/bin/node', data=script.encode(), timeout=20).strip() == 'CYTV_EXACT_TREE', BASELINE)


def verify_original(installer, prior, apps, *, catalog=None):
    from .single_tile_setup import app_metadata
    for app in apps:
        info = app_metadata(installer, app, migration_catalog=catalog)
        check(info['version'] == prior[app]['version'], BASELINE)
        verify_tree(installer, app, prior[app]['files'])
        observer.files_match(installer, prior[app]['files'])


def _verify_pair(installer, source):
    catalog = installer.installed_apps()
    check(sorted(r['id'] for r in catalog if r['id'] in CONFLICTS) == sorted(PAIR), BASELINE)
    verify_original(installer, source, PAIR, catalog=catalog)


def start(installer, directory, ask, write):
    check(installer.store.saved_profile(installer.profile) == installer.profile, BASELINE)
    check(require_clean(installer) == (True, None), BASELINE)
    installer.preflight(install=True, defer_helper=True)
    stopped(installer)
    bundles, versions, expected = selected_packages(installer)
    check(tuple(versions) == TRIPLE, BASELINE)
    source = baseline(directory, installer.tv_info['graphics_resolution'], versions)
    from . import no_root_rollback as rollback
    prior_home = rollback.archive({'prior':source})
    _verify_pair(installer, source)
    token = mutable(installer, 'inspect')
    ramfs = storage.install(installer.remote, {**bundles, 'prior-home.ipk':prior_home}, installer.progress)
    write('Home settings and personal media will be backed up privately on this computer. '
          'Pairing stays on the TV. Helper stays stopped after migration.')
    write(rollback.NOTICE)
    if not prompts.confirm('Migrate this No-root installation to Home, Overlay and Helper?', ask, write,
                           default=False):
        return False
    snapshot = capture(installer, source[ids.HOME]['version'])
    check(require_clean(installer) == (True, None))
    stopped(installer)
    _verify_pair(installer, source)
    check(mutable(installer, 'inspect') == token)
    migration = dict(prior=source, snapshot=snapshot, mutable=token)
    estimated = len(observer.canonical(migration).encode()) + len(observer.canonical(expected).encode())
    check(estimated + sum(len(base64.b64encode(archive)) for archive in bundles.values()) <
          186 * 1024 * 1024, PROFILE)
    installer.outcome.begin()
    pending = observer.begin(installer, 'install', bundles, versions, expected, {},
                             maintenance=ORDER, ramfs=ramfs, migration=migration)
    result = installer.continue_no_root(pending)
    if result.get('rolled_back') == 'no-root':
        raise UserError(rollback.RESTORED)
    check(result.get('maintained') == 'no-root' and not installer.store.pending(installer.profile))
    return True


def before_slot(installer, value, index):
    m, plan = value['migration'], value['plan']
    stopped(installer)
    catalog = installer.installed_apps()
    check(sorted(r['id'] for r in catalog if r['id'] in CONFLICTS) == sorted(TRIPLE if index else PAIR))
    if not index:
        installer.verify_absent(ids.HOME_OVERLAY)
    verify_original(installer, m['prior'], PAIR if index < 2 else (ids.HELPER,), catalog=catalog)
    if index == 1:
        check(capture(installer, m['prior'][ids.HOME]['version']) == m['snapshot'])
    mutable(installer, 'save' if not index else 'ensure', plan['operation'], m['mutable'], observer.private_root(plan))
    stopped(installer)


def finish(installer, value):
    """Finish recovery only after both stores survive a fresh app instance."""
    m, plan = value['migration'], value['plan']
    stopped(installer)
    mutable(installer, 'restore', plan['operation'], m['mutable'], observer.private_root(plan))
    version = plan['slots'][1]['version']
    pending = installer.store.pending(installer.profile)
    check(pending and pending.get('observer_operation') == plan['operation'])
    if not pending.get('migration_profile_claimed'):
        # Never overwrite a later edit on recovery from an uncertain write.
        home(installer, True)
        try:
            installer.store.checkpoint(installer.profile, migration_profile_claimed=True)
            profile_api(installer, 'restore', version, m['snapshot'])
        finally:
            home(installer, False)
    home(installer, True)
    try:
        check(profile_api(installer, 'verify', version) == m['snapshot'])
    finally:
        home(installer, False)
    stopped(installer)
    mutable(installer, 'retire', plan['operation'], m['mutable'], observer.private_root(plan))


# Privately retain a same-UID snapshot outside the packages. The host sees
# only a commitment, not even a parsed key. The pairing fallback is mode 0600.
# Use pinned directories, bounded no-follow reads and exclusive publication.
MUTABLE = r"""
(function(){
'use strict';
var fs=require('fs'), c=require('constants'), crypto=require('crypto'), path=require('path');
var uid=process.getuid(), base='/media/developer/apps/usr/palm/', temp=args.root+'/operations/'+args.id;
var names=['applications/click.cytv.helper/state/blocked','applications/click.cytv.helper/state/stop-generation',
 'applications/click.cytv.helper/state/standalone-pair.json','services/click.cytv.helper.service/state/startup-state.json',
 'services/click.cytv.home.renewal/state/settings.json','services/click.cytv.home.renewal/state/renewal.json',
 'applications/click.cytv.helper/state/home-control.json','applications/click.cytv.helper/state/screensaver-preference.json',
 'applications/click.cytv.helper/state/watchdog','applications/click.cytv.helper/state/startup-input.state'];
function ok(v){if(!v)throw Error('migration-state-unverified');}
function same(a,b){return a.dev===b.dev&&a.ino===b.ino;}
function dir(p){
 var parent=path.dirname(p);
 if(p!==parent)dir(parent);
 var s=fs.lstatSync(p);ok(s.isDirectory()&&!s.isSymbolicLink());return s;
}
function pin(p,fn){
 var prior=process.cwd(), original=dir(p);
 process.chdir(p);
 try{
  var current=fs.lstatSync('.');ok(same(original,current));
  ok(current.uid===uid&&!(current.mode&2));
  if(p===temp)ok((current.mode&4095)===448);
  var result=fn();ok(same(original,dir(p)));return result;
 }finally{process.chdir(prior);}
}
function exists(n){try{return fs.lstatSync(n);}catch(e){if(e.code!=='ENOENT')throw e;return null;}}
function read(n,limit){
 var s=exists(n);if(!s)return null;
 ok(s.isFile()&&s.nlink===1&&s.uid===uid&&s.size<=limit&&!(s.mode&2));
 var fd=fs.openSync(n,c.O_NOFOLLOW|c.O_RDONLY|c.O_NONBLOCK);
 try{
  ok(same(s,fs.fstatSync(fd)));var b=new Buffer(s.size),i=0;
  while(i<b.length){var size=fs.readSync(fd,b,i,b.length-i,null);ok(size>0);i+=size;}
  var end=fs.fstatSync(fd);ok(same(end,fs.lstatSync(n))&&end.size===s.size&&end.mtime.getTime()===s.mtime.getTime());
  return {mode:s.mode&4095,gid:s.gid,bytes:b.toString('base64')};
 }finally{fs.closeSync(fd);}
}
function sync(){var fd=fs.openSync('.',c.O_RDONLY|c.O_DIRECTORY);try{fs.fsyncSync(fd);}finally{fs.closeSync(fd);}}
function publish(n,b,mode,gid){
 var tmp='.cytv-'+crypto.randomBytes(16).toString('hex');
 var fd=fs.openSync(tmp,c.O_EXCL|c.O_CREAT|c.O_WRONLY|c.O_NOFOLLOW,384);
 try{
  for(var i=0;i<b.length;){var size=fs.writeSync(fd,b,i,b.length-i);ok(size>0);i+=size;}
  if(gid!==undefined&&fs.fstatSync(fd).gid!==gid)fs.fchownSync(fd,uid,gid);
  fs.fchmodSync(fd,mode);fs.fsyncSync(fd);
  ok(same(fs.fstatSync(fd),fs.lstatSync(tmp)));fs.linkSync(tmp,n);
 }finally{fs.closeSync(fd);fs.unlinkSync(tmp);sync();}
}
function digest(b){return crypto.createHash('sha256').update(b).digest('hex');}
function raw(record){return new Buffer(record.bytes,'base64');}
function value(record){return JSON.parse(raw(record).toString('utf8'));}
function current(){return names.map(function(name){
 return pin(base+path.dirname(name),function(){return read(path.basename(name),1048576);});
});}
function validate(a){
 ok(raw(a[0]).toString()==='stopped'&&/^S[a-f0-9]{32}$/.test(raw(a[1]).toString()));
 ok(a[2].mode===384&&raw(a[2]).length<=8192);
 var pair=value(a[2]);
 ok(/^[a-f0-9]{64}$/.test(pair.id)&&typeof pair.key==='string'&&pair.key.length>0&&Buffer.byteLength(pair.key,'utf8')<=1024);
 ok(value(a[3]).enabled===false&&(!a[4]||value(a[4]).enabled===false));
 ok(!a[9]||raw(a[9]).toString()==='none');
 ok(!a[8]); // A watchdog fault needs independent recovery.
}
ok(uid!==0&&typeof c.O_NOFOLLOW==='number'&&typeof c.O_DIRECTORY==='number');
var state=current(), body=new Buffer(JSON.stringify(state)), token=digest(body);
function pairingEvidence(){
 pin(base+path.dirname(names[2]),function(){
  var canary;
  ['controller.log.previous','controller.log'].forEach(function(name){
   var log=read(name,131072);if(!log)return;
   raw(log).toString('utf8').split('\n').forEach(function(line){
    var event;try{event=JSON.parse(line);}catch(ignore){return;}
    if(event&&event.event==='manual-pair-screen'&&event.state==='ready')canary=event.canarySha256;
   });
  });
  ok(canary===value(state[2]).id&&state[2].gid===fs.lstatSync('.').gid);
 });
}
if(args.action==='inspect'){validate(state);pairingEvidence();process.stdout.write(token);return;}
ok(/^[a-f0-9]{32}$/.test(args.id)&&/^[a-f0-9]{64}$/.test(args.token));
var leaf='migration', folder=temp+'/'+leaf;
var found=pin(temp,function(){
 if(!exists(leaf)&&args.action==='save'){ok(token===args.token);validate(state);fs.mkdirSync(leaf,448);sync();}
 return exists(leaf);
});
if(found){
 ok(found.uid===uid&&found.isDirectory()&&(found.mode&4095)===448);
 pin(folder,function(){
  if(!exists('snapshot')&&args.action==='save'){
   ok(token===args.token);validate(state);publish('snapshot',body,384);
  }
  var saved=read('snapshot',16*1024*1024);
  if(!saved){ok(token===args.token&&args.action!=='save'&&args.action!=='ensure');return;}
  ok(saved.mode===384&&digest(raw(saved))===args.token);
  var old=value(saved);validate(old);
  if(args.action==='restore'||args.action==='ensure'){
   old.forEach(function(record,i){
    if(state[i])ok(JSON.stringify(state[i])===JSON.stringify(record));
   });
   old.forEach(function(record,i){
    if(!record||state[i])return;
    pin(base+path.dirname(names[i]),function(){
     publish(path.basename(names[i]),raw(record),record.mode,record.gid);
    });
   });
  }
  ok(digest(new Buffer(JSON.stringify(current())))===args.token);
  if(args.action==='retire'){fs.unlinkSync('snapshot');sync();}
 });
 if(args.action==='retire')pin(temp,function(){ok(same(found,fs.lstatSync(leaf)));fs.rmdirSync(leaf);sync();});
}else ok(args.action!=='save'&&args.action!=='ensure'&&token===args.token);
process.stdout.write(args.token);
}());
"""


def mutable(installer, action, operation=None, token=None, root=observer.ROOT):
    check(action in ('inspect', 'save', 'ensure', 'restore', 'retire'))
    check(root in (observer.ROOT, observer.JAIL_ROOT))
    script = 'var args=' + json.dumps(dict(action=action, id=operation, token=token, root=root)) + ';\n' + MUTABLE
    try:
        answer = installer.remote.run('/usr/bin/node', data=script.encode(), timeout=20).strip()
    except Exception:
        raise UserError(STOP if action == 'inspect' else HOLD, reason_code='controls-unverified') from None
    check(re.fullmatch('[a-f0-9]{64}', answer) and (token is None or token == answer))
    return answer
