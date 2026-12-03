"""Device side of the PC migration for the archived pre-Ribbon No-root installer."""
import hashlib
import json
import re

from . import no_root_observer, package
from .errors import UserError
from .operations import BASE, HELPER, HELPER_STATE, HOME, SYSTEM_UPDATER_APP
from .state import private_write, require_original_ssh_identity
from .tv import SSAP


# Derived from the two-resolution desktop archive identified by ORIGINAL_SHA in
# scripts/prepare-gen2-migration.py (24599b87). Hash the sorted name/hash map
# of each original IPK, excluding writable state and the personalized Home apps.js.
ORIGINAL_BUNDLE = 'a69ddf111f6793d582ea58eec1c0e8a371b7628ac62c3f25618a67661d80e443'
ORIGINAL_HOME = {
    '1920x1080': '36a6aa72ff61648e0205bdbe86deb01353283b2daa7712b0787592e1f9181adb',
    '1280x720': 'edaa7e1008bbe24a88aebd5899a19fd8d4ba106f822dc499923abbf4962c68f9',
}
ORIGINAL_TREES = {
    HELPER: '61bef8c0b68be8561aa2affce0e785566d00fc18dd7355056b70335c937e4d21',
    package.TILE_APP: '59259bbe593ac20c409791c295b3ad4c40b67952a326118b9d808c60f1ab2cb8',
    package.SCREENSAVER_APP: 'b7b4a58fc71c05e07337d8008d92ad0b7b64a04c38ed9fec2ebc38e9ff1d4935',
    SYSTEM_UPDATER_APP: 'dfcadf9f653afef43e70e17c0ca184c9793bea1f5d47cd8acf6bfacacce794fe',
}
ORIGINAL_VERSIONS = {HOME: '1.22.0', HELPER: '0.11.0', package.TILE_APP: '1.29.1',
                     package.SCREENSAVER_APP: '0.0.7', SYSTEM_UPDATER_APP: '1.2.11'}
OTHER_OWNERS = (package.ROOT_APP, 'com.cleanyourtv.root.updater', 'com.cleanyourtv.updater')
ALL_APPS = (*ORIGINAL_VERSIONS, package.RIBBON_APP, *OTHER_OWNERS)


def refuse():
    raise UserError('The original No-root installation, its saved connection or the migration payload could not be verified.',
                    reason_code='unsupported-operation')


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def descriptor(resolution, engine, value):
    return dict(edition='no-root', generation=2, resolution=resolution, engine=engine, sha256=digest(encoded(value)))


# Return only digests of fixed project trees and the receipt. Never copy installed
# inventory, package data or credentials to the host. Additional/missing code
# changes the fingerprint. Writable app/service state is outside the IPK proof.
SOURCE_READ = r"""
import hashlib, io, json, os, re, stat, sys, tarfile
from pathlib import Path
def digest(value):
    return hashlib.sha256(value).hexdigest()
def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':')).encode()
def file(path, limit, protected=False):
    for parent in path.parents:
        info = parent.lstat()
        if not stat.S_ISDIR(info.st_mode) or protected and (info.st_uid or info.st_mode & 0o022):
            raise ValueError('Unverified parent')
    fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
    with os.fdopen(fd, 'rb') as stream:
        info = os.fstat(fd)
        if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > limit
                or protected and (info.st_uid or info.st_mode & 0o022)):
            raise ValueError('Unverified file')
        data = stream.read(limit + 1)
        if len(data) > limit: raise ValueError('File changed size')
        return data
def receipt(name):
    return json.loads(file(state/(name+'.json'), 4*1024*1024, True))
def cached_home_inventory(baseline):
    home, = [c for c in baseline['components'] if c['name'] == 'home']
    sha = home['sha256']
    if not re.fullmatch('[a-f0-9]{64}', sha): raise ValueError('Invalid Home cache')
    raw = file(state/'cache'/sha, 64*1024*1024, True)
    if digest(raw) != sha or len(raw) != home['size'] or raw[:8] != b'!<arch>\n':
        raise ValueError('Unverified Home cache')
    position = 8
    for expected in ('debian-binary', 'control.tar.gz', 'data.tar.gz'):
        header = raw[position:position+60]
        if len(header) != 60 or header[:16].strip().rstrip(b'/').decode() != expected:
            raise ValueError('Invalid Home cache')
        size = int(header[48:58])
        position += 60
        if not 0 < size <= len(raw)-position: raise ValueError('Invalid Home cache')
        if expected == 'data.tar.gz':
            with tarfile.open(fileobj=io.BytesIO(raw[position:position+size]), mode='r|gz') as archive:
                budget = 128*1024*1024
                for member in archive:
                    budget -= member.size
                    if budget < 0: raise ValueError('Oversized Home cache')
                    if member.name == 'usr/palm/applications/com.gathin.tvhome/apps.js':
                        if not member.isfile() or not 0 < member.size <= 16*1024*1024:
                            raise ValueError('Invalid cached inventory')
                        script = archive.extractfile(member).read()
                        lines = script.decode('ascii').splitlines()
                        if (len(lines) not in (2, 3) or lines[-1] != 'window.CYTVNoRootConnection = "root-ssh";'
                                or not lines[0].startswith('window.TV_APPS = ') or not lines[0].endswith(';')
                                or not isinstance(json.loads(lines[0][len('window.TV_APPS = '):-1]), dict)):
                            raise ValueError('Unverified original inventory')
                        if len(lines) == 3 and (not lines[1].startswith('window.CYTVPackagedIconFallback = ')
                                or not lines[1].endswith(';')
                                or not isinstance(json.loads(lines[1][len('window.CYTVPackagedIconFallback = '):-1]), str)):
                            raise ValueError('Unverified original fallback')
                        return digest(script)
        position += size + size%2
    raise ValueError('Missing cached Home inventory')
def trees(sdk, apps):
    result = {}
    personalized = None
    for app, service in apps.items():
        hashes = {}
        groups = [('applications', app), ('packages', app)]
        if service:
            groups.append(('services', service))
        for group, identifier in groups:
            root = sdk/'usr/palm'/group/identifier
            if not stat.S_ISDIR(root.lstat().st_mode): raise ValueError('Unverified package')
            def failed(error): raise error
            for folder, dirs, files in os.walk(root, onerror=failed):
                folder = Path(folder)
                if (folder == root and 'state' in dirs and (group, identifier) in {
                        ('applications', 'com.local.nativehome'), ('services', 'com.local.nativehome.service'),
                        ('services', 'com.gathin.tvhome.renewal')}):
                    dirs.remove('state')
                if any(not stat.S_ISDIR((folder/name).lstat().st_mode) for name in dirs):
                    raise ValueError('Indirect directory')
                for name in files:
                    member = folder/name
                    if len(hashes) > 1000: raise ValueError('Unexpected package inventory')
                    key = member.relative_to(sdk).as_posix()
                    value = digest(file(member, 16*1024*1024))
                    if key == 'usr/palm/applications/com.gathin.tvhome/apps.js':
                        personalized = value
                    else:
                        hashes[key] = value
        result[app] = digest(canonical(hashes))
    if not personalized: raise ValueError('Missing personalized Home')
    return result, personalized
state = Path('/var/lib/clean-your-tv-system-updater')
for name in ('transaction.json', 'engine-state/active.json', 'engine-state/trial.json',
             'engine-state/transaction.json','engine-state/supervisor-migration.json','engine-state/supervisor-generation.json'):
    if os.path.lexists(state/name): raise ValueError('Previously updated installation')
baseline = receipt('baseline')
if receipt('current-no-root') != baseline: raise ValueError('Original baseline is no longer current')
lease = json.loads(file(Path('/var/lib/clean-your-tv-installation/operation.json'), 65536, True))
terminal = receipt('installed-terminal')
anchor = receipt('bootstrap-bundle')
request = anchor.get('request')
if 'request' in anchor and (not isinstance(request, dict) or set(request) != {'id', 'lease'}
        or request['lease'] != lease.get('id') or not re.fullmatch('[a-f0-9]{32}', request['id'])):
    raise ValueError('Different original setup lease')
result = dict(lease=lease, baseline=baseline, terminal=terminal)
if sys.argv[1] == 'source':
    result['trees'], result['personalized'] = trees(Path('/media/developer/apps'), {
        'com.gathin.tvhome':'com.gathin.tvhome.renewal', 'com.local.nativehome':'com.local.nativehome.service',
        'com.cleanyourtv.system.updater':'com.cleanyourtv.system.updater.service',
        'io.github.razdva122.cytvinstaller':None, 'com.cleanyourtv.screensaver':None,
    })
    if result['personalized'] != cached_home_inventory(baseline): raise ValueError('Original personalized Home changed')
print(json.dumps(result))
"""


def terminal_install(terminal):
    if not isinstance(terminal, dict) or terminal.get('completed') is not True:
        return False
    event = terminal.get('event')
    details = event.get('details') if isinstance(event, dict) else None
    return (isinstance(details, dict) and event.get('id') == SYSTEM_UPDATER_APP
            and type(event.get('statusValue')) is int and event['statusValue'] == 30
            and event.get('returnValue') is not False and 'errorCode' not in event
            and details.get('packageId') == SYSTEM_UPDATER_APP and 'errorCode' not in details
            and isinstance(details.get('client'), str) and re.fullmatch(r'com.webos.lunasend-[0-9]+', details['client'])
            and isinstance(details.get('ipkFile'), str) and re.fullmatch(
                r'/var/lib/clean-your-tv-installer/cytv-root-install-[A-Za-z0-9_-]+/package.ipk', details['ipkFile']))


def check_bootstrap_terminal(value, versions):
    lease, baseline = value['lease'], value['baseline']
    if (set(lease) != {'schema', 'id', 'terminal', 'owner', 'journal', 'stage'}
            or type(lease['schema']) is not int or lease['schema'] != 1 or not re.fullmatch('[0-9a-f]{32}', lease['id'])
            or lease['terminal'] is not True or (lease['owner'], lease['journal'], lease['stage'])
            != ('system-bootstrap', 'bootstrap.json', 'complete') or not terminal_install(value['terminal'])
            or baseline.get('release') != 'v0.0.0' or baseline.get('edition') != 'no-root'
            or {row['name']: row['version'] for row in baseline['components']} != versions):
        refuse()


def original_receipt(value, resolution):
    check_bootstrap_terminal(value, {'home': ORIGINAL_VERSIONS[HOME], 'helper': ORIGINAL_VERSIONS[HELPER]})
    if (value['trees'] != {**ORIGINAL_TREES, HOME: ORIGINAL_HOME[resolution]}
            or not re.fullmatch('[a-f0-9]{64}', value['personalized'])):
        refuse()
    return descriptor(resolution, '2.0.0', [ORIGINAL_BUNDLE, value])


def supervisor_ready(status, pin):
    return (status.get('present') is True and status.get('bootstrap_complete') is True
            and status.get('ownership_verified') is True and status.get('disabled') is False
            and status.get('edition') == 'no-root' and status.get('product_schema') == 2
            and status.get('bootstrap_digest') == pin)


class Device:
    def __init__(self, installer, *, reconnect=None):
        self.i = installer
        self.reconnect = reconnect
        self.inputs = None

    def identity(self):
        from paramiko import HostKeys
        profile = self.i.profile
        directory = self.i.store._capsule_directory(profile, create=False)
        require_original_ssh_identity(directory)
        if profile.get('connection') != 'root-ssh' or profile.get('edition') != 'no-root' or not self.i.remote.root:
            refuse()
        transport = self.i.remote.client.get_transport()
        if not transport or not transport.is_authenticated() or transport.get_username() != 'root':
            refuse()
        host, port = profile['host'], profile['port']
        name = host if port == 22 else '[%s]:%d' % (host, port)
        key = transport.get_remote_server_key()
        path = directory/'known_hosts'
        if path.is_symlink() or not path.is_file() or not HostKeys(str(path)).check(name, key):
            refuse()
        return digest(encoded([host, port, key.get_name(), digest(key.asbytes())]))

    def _apps(self):
        rows = [row for row in self.i.installed_apps() if row['id'] in ALL_APPS]
        apps = {row['id']: row.get('version') for row in rows}
        if len(rows) != len(apps):
            refuse()
        return apps

    def _bootstrap_receipt(self, lane):
        command = self.i._python_command([self.i._python(), '-I', '-B', '-', lane])
        return json.loads(self.i.remote.run(command, data=SOURCE_READ.encode(), timeout=90))

    def source(self):
        self.identity()
        if self._apps() != ORIGINAL_VERSIONS:
            refuse()
        for app in (package.RIBBON_APP, *OTHER_OWNERS):
            self.i.verify_absent(app)
        if not supervisor_ready(self.i.system_updater_cleanup('status'), ORIGINAL_BUNDLE):
            refuse()
        self.i.select_graphics()
        original = original_receipt(self._bootstrap_receipt('source'), self.i.tv_info['graphics_resolution'])
        from .gen2_pc_reboot import preflight
        preflight(self.i)
        no_root_observer.guard_helper(self.i)
        return original

    def _metadata(self):
        return json.loads((self.i.payload/'system-updater/bundle.json').read_bytes())

    def target(self):
        self.i.select_graphics()
        manifest = package.verify_payload(self.i.payload)
        resolution = self.i.tv_info['graphics_resolution']
        if resolution not in ORIGINAL_HOME or manifest != self.i.manifest or not manifest.get('single_tile'):
            refuse()
        metadata = self._metadata()
        engines = {'2.0.1': '1.2.12', '2.0.2': '1.2.13'}
        if (metadata.get('engine_version') not in engines or metadata.get('product_schema') != 2
                or metadata.get('supervisor') != 1 or not metadata.get('files')
                or any(manifest['files'].get('system-updater/'+package.safe_name(name)) != sha
                       for name, sha in metadata['files'].items())):
            refuse()
        required = {'system-updater.ipk', 'setup-system-updater.py', 'service-entry.py', 'system_updater/bootstrap.py',
                    'system_updater/policy.js', 'system_updater/support/package.py', 'system_updater/product-generation.json'}
        if not required <= metadata['files'].keys():
            refuse()
        supervisor_prefix = 'usr/palm/applications/' + SYSTEM_UPDATER_APP + '/'
        supervisor = package.data_files((self.i.payload/'system-updater/system-updater.ipk').read_bytes())
        info = json.loads(supervisor[supervisor_prefix+'appinfo.json'])
        if info.get('id') != SYSTEM_UPDATER_APP or info.get('version') != engines[metadata['engine_version']]:
            refuse()
        files = package.data_files((self.i.payload/self.i._graphics_paths['launcher']).read_bytes())
        if package.companion_protocol(files, HOME) != 3:
            refuse()
        prefix = 'usr/palm/applications/' + HOME + '/'
        recipe = json.loads(files[prefix+'ribbon-companion/manifest.json'])
        popup, version = package.ribbon_payload(self.i.payload, manifest, resolution)
        popup_prefix = 'usr/palm/applications/' + package.RIBBON_APP + '/'
        contents = {n[len(popup_prefix):]: v for n, v in package.data_files(popup).items() if n.startswith(popup_prefix)}
        if (recipe.get('schema') != 1 or recipe.get('version') != version
                or any(not path.startswith(prefix) for path in recipe['files'].values())
                or {n: files[path] for n, path in recipe['files'].items()} != contents):
            refuse()
        return descriptor(resolution, metadata['engine_version'], manifest)

    def prepare_install_inputs(self, expected=None):
        from .gen2_pc_migration import local_json
        device = self.identity()
        directory = self.i.store._capsule_directory(self.i.profile, create=False)
        saved = local_json(directory/'ssap.json', 8192, mode=0o600)
        if not saved or not saved.get('key'):
            refuse()
        if expected is not None and not re.fullmatch('[0-9a-f]{64}', expected):
            refuse()
        with SSAP(self.i.profile['host'], directory, self.i.progress, reuse_only=True) as tv:
            if tv.key != saved['key']:
                refuse()
            if expected is None:
                inventory = tv.inventory((self.i.payload/'fallback.png').read_bytes(),
                                         allow_missing_inputs=self.i.may_omit_no_root_inputs, live_tv_remote=self.i.remote)
            else:
                inventory = local_json(directory/('gen2-inputs-'+expected+'.json'), 16*1024*1024, mode=0o600)
            package.inventory_script(inventory)
            # Keep order for package.personalize, which writes apps.js verbatim.
            raw = json.dumps(inventory, ensure_ascii=True, allow_nan=False, separators=(',', ':')).encode()
            pin = digest(encoded([device, digest(raw), digest(tv.key.encode())]))
            if expected is None:
                private_write(directory/('gen2-inputs-'+pin+'.json'), raw)
            elif pin != expected:
                refuse()
            self.inputs = inventory, tv.key
            return pin

    def capture_boot(self, operation):
        from .gen2_pc_reboot import capture
        return capture(self.i, operation)

    def restarted(self, proof):
        from .gen2_pc_reboot import changed
        return changed(self.i, proof)

    def restart(self, proof):
        from .gen2_pc_reboot import restart
        return restart(self.i, self.reconnect, proof)

    def remove(self, pending, source):
        operation = pending.get('removal_operation')
        if (pending != self.i.store.pending(self.i.profile) or self.i.profile.get('edition') != 'no-root'
                or self.i.profile.get('connection') != 'root-ssh' or not self.i.remote.root
                or pending.get('recovery_protocol') != 'clean-removal-v1' or pending.get('action') != 'uninstall'
                or pending.get('full_project') is not True or pending.get('previous') is not None
                or not re.fullmatch('[a-f0-9]{32}', operation or '') or pending.get('product_operation') != operation):
            refuse()
        lease = pending.get('gen2_original_lease')
        if lease is None:
            if pending.get('stage') != 'requested' or 'root_cleanup_lease' in pending or self._apps() != ORIGINAL_VERSIONS:
                refuse()
            value = self._bootstrap_receipt('source')
            if original_receipt(value, source['resolution']) != source:
                refuse()
            lease = value['lease']['id']
            self.i.store.checkpoint(self.i.profile, gen2_original_lease=lease, gen2_source_receipt=value)
            pending = self.i.store.pending(self.i.profile)
        saved = pending.get('gen2_source_receipt')
        if (not isinstance(saved, dict) or original_receipt(saved, source['resolution']) != source
                or saved['lease']['id'] != lease):
            refuse()
        return self.i._continue_root_clean_removal(pending, gen2_original_lease=lease)

    def clean_readback(self, operation):
        from .gen2_pc_migration import local_json
        from .gen2_pc_tile import tile_action
        if self._apps():
            return False
        for app in ALL_APPS:
            self.i.verify_absent(app)
        # Verify the completed removal with its native gate. Managed Python may
        # already be retired and a valid supervisor cancellation journal retained.
        path = self.i.store.device_path(self.i.profile)/'clean-removal.json'
        record = local_json(path, 4*1024*1024)
        if not record or record.get('removal_operation') != operation or record.get('tile_removal') != 'terminal':
            return False
        tile_action(self.i, operation, record['gen2_original_lease'], 'terminal')
        return True

    def install(self):
        if self.inputs is None:
            refuse()
        return self.i.install(*self.inputs)

    def resume_install(self, pending):
        if pending != self.i.store.pending(self.i.profile) or not re.fullmatch('[0-9a-f]{32}', pending.get('gen2_pc_parent', '')):
            refuse()
        if pending['action'] == 'install' and pending.get('recovery_protocol') == no_root_observer.PROTOCOL:
            return self.i.continue_no_root(pending)
        if pending['action'] == 'enable-system-updates':
            if pending.get('stage') == 'upload':
                return self.i.enable_system_updates(original_migration_upload=pending)
            try:
                return self.i.enable_system_updates()
            except (RuntimeError, OSError, ValueError):
                # The original may already have retired its staging directory.
                # Only its exact independent bootstrap terminal may finish it.
                if self.i.store.pending(self.i.profile) != pending or pending.get('stage') != 'setup':
                    raise
                status = self.i.system_updater_cleanup('status')
                if (not supervisor_ready(status, pending.get('bootstrap_digest'))
                        or status.get('setup_id') != pending.get('diagnostic_id')):
                    raise
                result = self.i.status()
                if result.get('reconciled') != 'system-updater-bootstrap-verified':
                    refuse()
                return result
        refuse()

    def _products(self, provisioned):
        if self.inputs is None:
            refuse()
        inventory, key = self.inputs
        manifest, root = self.i.manifest, self.i.payload
        home = (root/self.i._graphics_paths['launcher']).read_bytes()
        popup, popup_version = package.ribbon_payload(root, manifest, self.i.tv_info['graphics_resolution'])
        packages = {
            HOME: (package.personalize(home, HOME, inventory, no_root_connection='root-ssh')[0], manifest['home_version']),
            HELPER: ((root/manifest['helper']).read_bytes(), manifest['helper_version']),
            package.RIBBON_APP: (package.personalize(popup, package.RIBBON_APP, inventory)[0], popup_version),
            package.SCREENSAVER_APP: package.screensaver_payload(root, manifest),
            package.TILE_APP: package.tile_payload(root, manifest, 'no-root'),
        }
        if provisioned:
            supervisor = (root/'system-updater/system-updater.ipk').read_bytes()
            info = json.loads(package.data_files(supervisor)['usr/palm/applications/'+SYSTEM_UPDATER_APP+'/appinfo.json'])
            packages[SYSTEM_UPDATER_APP] = (supervisor, info['version'])
        if self._apps() != {name: version for name, (_, version) in packages.items()}:
            return False
        for raw, _ in packages.values():
            hashes = {BASE.removesuffix('/usr/palm')+'/'+n: digest(data) for n, data in package.data_files(raw).items()
                      if '/state/' not in n}
            paths = sorted(hashes)
            for offset in range(0, len(paths), 48):
                no_root_observer.files_match(self.i, {p: hashes[p] for p in paths[offset:offset+48]})
        no_root_observer.files_match(self.i, {HELPER_STATE+'/ssap-key.json': digest(json.dumps({'key': key}).encode())})
        return True

    def resume_provision(self, operation):
        from .root_no_root_handoff import probe
        if self.i.store.pending(self.i.profile) or not self._products(False):
            refuse()
        self.i.verify_absent(SYSTEM_UPDATER_APP)
        stamp = probe(self.i)
        if stamp['operation'] != operation or stamp['removal'] != operation:
            refuse()
        # The normal bootstrap verifies the completed No-root successor and
        # archives only its own cancellation journals under the component locks.
        return self.i.enable_system_updates()

    def installed_readback(self, setup_id):
        if not isinstance(setup_id, str) or not re.fullmatch('[0-9a-f]{32}', setup_id):
            refuse()
        status = self.i.system_updater_cleanup('status')
        if (not supervisor_ready(status, digest(encoded(self._metadata()))) or status.get('setup_id') != setup_id
                or not self._products(True)):
            return False
        check_bootstrap_terminal(self._bootstrap_receipt('installed'), {
            'home': self.i.manifest['home_version'], 'helper': self.i.manifest['helper_version']})
        return True
