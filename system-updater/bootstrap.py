"""Stable entry point for signed engine transitions and product API dispatch.

The registered service and startup hook always execute this provisioned copy.
Product engines run in verified slots and cannot supply an executable path via RPC.
"""
import hashlib
import json
import os
import re
import stat
import time
from pathlib import Path
import subprocess
import sys
import uuid
from .activation import Slots
from .core import (version, FINISHED, RECOVERY_FIELDS, tile_product, check_tile_transaction,
                   profile_read_request, compact_applied_profile)
from .support.store import Store, encode
from .support.package import safe_bytes

STATE = Path('/var/lib/clean-your-tv-system-updater')
CODE = STATE / 'code'
LEGACY_NODE_BETA = False
FIELDS = {'check': {'edition'}, 'status': set(), 'install': {'edition', 'release', 'profile'},
          'healthy': {'edition', 'transaction', 'version'}, 'restoreProfile': {'edition'},
          'rollback': set(), 'reconcile': set(), 'repair': {'edition','profile'}}
TERMINAL = {'complete', 'aborted'}


def policy(method, payload=None, code=CODE):
    if method not in ('offer', 'verify', 'package'): raise ValueError('Invalid engine operation')
    result = subprocess.run(['/usr/bin/node', str(code/'system_updater/engine-policy.js'), method],
                            input=encode(payload or {}), stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, timeout=80, check=False)
    limit = 64*1024*1024 if method == 'package' else 524288
    if result.returncode or len(result.stdout) > limit:
        raise ValueError('System updater information could not be verified. Nothing was installed.')
    return result.stdout if method == 'package' else json.loads(result.stdout)


def pinned_integrity(state=STATE, *, allow_removal=False):
    store = Store(state)
    receipt = store.read('infrastructure')
    if not isinstance(receipt, dict) or receipt.get('schema') != 1 or not receipt.get('code'):
        raise ValueError('Missing bootstrap infrastructure receipt')
    for name, expected in receipt['code'].items():
        path = Path(name)
        if path.is_absolute() or '..' in path.parts or str(path) != name:
            raise ValueError('Unsafe bootstrap inventory')
        if hashlib.sha256(safe_bytes(state/'code'/name, limit=4*1024*1024, uid=0)).hexdigest() != expected:
            raise ValueError('Bootstrap infrastructure changed')
    if not allow_removal and os.path.lexists(state/'cytv-removal.json'): raise ValueError('System updater removal is pending')
    from python_binding import verify_binding
    verify_binding(state)
    return receipt


QA_PARENTS = ('/tmp', '/var/lib/clean-your-tv-root-staging')


def qa_schema():
    from .core import IDENTITIES
    return {'com.gathin.tvhome': 1, 'click.cytv.home': 2}[IDENTITIES['home']]


def qa_product(store, edition):
    if qa_schema() == 2:
        if edition != 'no-root':
            raise ValueError('Expected the clean No-root channel')
        return tile_product(store, edition)
    from .core import release_set
    bootstrap = store.read('bootstrap') or {}
    bundle = (store.read('bootstrap-bundle') or {}).get('bundle') or {}
    schema = bundle.get('product_schema', 1)
    if (bootstrap.get('phase') != 'complete' or bootstrap.get('edition') != edition
            or not bundle or type(schema) is not int or schema != 1
            or release_set(store.read('baseline'), edition)['schema'] != 1):
        raise ValueError('Expected an original managed installation')
    tx = store.read('transaction')
    if tx is not None and (tx.get('edition') != edition or any(
            release_set(tx.get(key), edition)['schema'] != 1 for key in ('prior', 'candidate'))):
        raise ValueError('Recovery belongs to another installation')


class LocalQA:
    """One private transfer directory. No URLs, filenames or policy from the caller."""

    def __init__(self, stage, uid):
        if (not isinstance(stage, str) or not any(re.fullmatch(
                re.escape(parent) + '/cytv-system-updater-[a-f0-9]{32}', stage) for parent in QA_PARENTS)):
            raise ValueError('Invalid QA stage')
        self.stage = stage
        self.uid = uid

    def directory(self):
        # Reuse the store's no-follow ancestor checks without creating a missing directory.
        store = object.__new__(Store)
        store.root, store.uid = self.stage, self.uid
        fd = store._directory()
        if stat.S_IMODE(os.fstat(fd).st_mode) != 0o700:
            os.close(fd)
            raise ValueError('Private QA directory required')
        return fd

    def read(self, name, limit):
        directory = self.directory()
        try:
            fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
        finally:
            os.close(directory)
        with os.fdopen(fd, 'rb') as stream:
            info = os.fstat(fd)
            if (not stat.S_ISREG(info.st_mode) or info.st_uid != self.uid or info.st_nlink != 1
                    or stat.S_IMODE(info.st_mode) != 0o600 or not 0 < info.st_size <= limit):
                raise ValueError('Invalid local QA file')
            return stream.read(limit + 1)

    def asset(self, item):
        size, digest = item['size'], item['sha256']
        if (type(size) is not int or not 0 < size <= 64 * 1024 * 1024
                or not isinstance(digest, str) or not re.fullmatch('[a-f0-9]{64}', digest)):
            raise ValueError('Invalid signed QA descriptor')
        raw = self.read(digest, size)
        if len(raw) != size or hashlib.sha256(raw).hexdigest() != digest:
            raise ValueError('Local QA asset differs from the signed catalog')
        return raw

    def catalog(self, expected, code):
        raw = self.read('catalog.json', 524288)
        if hashlib.sha256(raw).hexdigest() != expected:
            raise ValueError('QA catalog selection changed')
        proof = json.loads(raw)
        catalog = policy('verify', {'proof': proof}, code)
        if catalog['schema'] != qa_schema():
            raise ValueError('QA catalog generation mismatch')
        return {'proof': proof, 'catalog': catalog}

    def check(self, engine, candidate):
        items = [engine, *candidate['components']]
        from .core import SETS, release_set
        edition = candidate['edition']
        generation = qa_schema()
        release_set(candidate, edition)
        names = SETS[edition] if generation == 1 else (
            ('overlay', 'home', 'helper') if candidate.get('supervisor') == 4 else ('home', 'helper'))
        suffix = r'; original [a-f0-9]{64}' if generation == 1 else ''
        if (candidate['schema'] != generation or generation == 2 and edition != 'no-root'
                or tuple(c['name'] for c in candidate['components']) != names
                or not re.fullmatch(r'Unpublished System QA only; source [a-f0-9]{40}; build [1-9][0-9]*:[1-9][0-9]*; artifact [a-f0-9]{64}' + suffix + r'\.', candidate['notes'])):
            raise ValueError('Expected an unpublished signed candidate for this generation')
        directory = self.directory()
        try:
            if set(os.listdir(directory)) != {'catalog.json', *(item['sha256'] for item in items)}:
                raise ValueError('Unexpected QA stage inventory')
        finally:
            os.close(directory)
        for item in items:
            self.asset(item)

    @classmethod
    def bound(cls, tx, uid):
        if (tx['edition'] not in ('no-root', 'root') or qa_schema() == 2 and tx['edition'] != 'no-root'
                or tx['qaStage']['operation'] != tx['id']):
            raise ValueError('Local QA operation changed')
        return cls(tx['qaStage']['stage'], uid)


class Bootstrap:
    def __init__(self, state=STATE, uid=0):
        self.state = Path(state)
        self.code = self.state/'code'
        self.product = Store(self.state, uid=uid)
        self.store = Store(self.state/'engine-state', uid=uid)
        self.slots = Slots(self.store, self.code, lambda proof: policy('verify', {'proof': proof}, self.code))

    def call(self, code, method, payload=None):
        result = subprocess.run([sys.executable, '-B', str(code/'engine-entry.py'), method],
                                input=encode(payload or {}), stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, timeout=90, check=False)
        if len(result.stdout) > 12*1024*1024: raise ValueError('Oversized engine response')
        try: response = json.loads(result.stdout)
        except ValueError: raise ValueError('System updater engine did not reply') from None
        if result.returncode or response.get('returnValue') is not True:
            raise ValueError(response.get('errorText', 'System updater engine failed'))
        return response.get('result')

    def current_version(self):
        active = self.store.read('active')
        if active: return policy('verify', {'proof': active['proof']}, self.code)['engine']['version']
        binding = self.product.read('bootstrap-bundle')
        value = binding.get('bundle', {}).get('engine_version') if binding else None
        version(value)
        return value

    def transaction(self):
        tx = self.store.read('transaction')
        if tx is None: return None
        if (tx.get('schema') != 1 or tx.get('edition') not in ('root','no-root')
                or tx.get('phase') not in ('preparing','staging','activating','ready','migrating','handoff','complete','aborted','recovery-required')
                or not isinstance(tx.get('id'),str) or not re.fullmatch('[a-f0-9]{32}',tx['id'])
                or not isinstance(tx.get('lease'),str) or not re.fullmatch('[a-f0-9]{32}',tx['lease'])
                or not isinstance(tx.get('profileDigest'),str) or not re.fullmatch('[a-f0-9]{64}',tx['profileDigest'])
                or tx.get('profile') != 'profile-' + tx['id']):
            raise ValueError('Invalid engine transaction')
        return tx

    def active_transition(self):
        tx = self.transaction()
        return tx if tx and tx['phase'] not in TERMINAL else None

    def save(self, tx, phase, error=None):
        tx = dict(tx, phase=phase)
        if error is not None: tx['error'] = str(error)[:512]
        else: tx.pop('error', None)
        self.store.write('transaction', tx)
        return tx

    def capability(self, edition):
        return {'selfUpdate':True,'engineVersion':self.current_version(),'executor':'root','edition':edition}

    def summary(self, tx):
        rollback = tx['phase'] not in TERMINAL and self.product.read('transaction') == tx['previousTransaction']
        migration=self.store.read('supervisor-migration')
        if migration and migration.get('operation')==tx['id']:
            evidence=migration['forwardEvidence']
            if evidence['intent'] and evidence['terminal'] is None:rollback=False
        return dict(self.capability(tx['edition']), id=tx['id'], release=tx['release'],
                    phase=tx['phase'] if tx['phase'] in TERMINAL|{'recovery-required'} else 'preparing',
                    canRollback=rollback, error=tx.get('error'), engineUpdate=True, repair=tx.get('repair',False))

    @staticmethod
    def qa_clock():
        from .device import Device
        return Device.boot(), time.clock_gettime(time.CLOCK_BOOTTIME)

    def close_window(self):
        # Only called under the shared installation lock.
        directory = self.store._directory()
        try:
            os.unlink('qa-window.json', dir_fd=directory)
            os.fsync(directory)
        finally:
            os.close(directory)

    def qa_command(self, method, payload):
        # Direct root CLI only. No profile, installation or new service method.
        from installation import Ownership, pending_journals
        cancel = method == 'qa-cancel'
        fields = {'stage'} if cancel else {'edition', 'release', 'stage', 'catalogSha256'}
        if (LEGACY_NODE_BETA
                or method not in ('qa-stage', 'qa-cancel') or not isinstance(payload, dict)
                or set(payload) != fields or not cancel and payload['edition'] not in ('no-root', 'root')):
            raise ValueError('Invalid local QA request')
        LocalQA(payload['stage'], self.store.uid)
        if not cancel:
            qa_product(self.product, payload['edition'])
            if self.active_transition():
                raise ValueError('Unfinished engine update requires recovery')
            self.offer(payload['edition'], qa=payload)
        owner = Ownership()
        with owner._lock(create=False):
            current = owner.status()
            product = self.product.read('transaction')
            if ((current and not current['terminal']) or self.active_transition() or
                    (product and (product['phase'] not in FINISHED or product.get('homeResumePhase') != product['phase']))):
                raise ValueError('Unfinished update requires recovery')
            active = self.store.read('qa-window')
            if cancel:
                if active:
                    if active['stage'] != payload['stage']:
                        raise ValueError('Different QA stage selected')
                    self.close_window()
                return {'state': 'closed'}
            pending_journals('system-engine')
            boot, now = self.qa_clock()
            if active and active['boot'] == boot and now < active['expires']:
                raise ValueError('QA window already open')
            self.store.write('qa-window', dict(payload, boot=boot, expires=now + 300, checked=False))
        return dict(state='ready', edition=payload['edition'], release=payload['release'], expiresIn=300)

    def qa_window(self, edition, *, checking=False):
        if qa_schema() == 2 and edition != 'no-root':
            return None
        window = self.store.read('qa-window')
        if window is None:
            return None
        if (LEGACY_NODE_BETA
                or not isinstance(window, dict) or set(window) !=
                {'edition', 'release', 'stage', 'catalogSha256', 'boot', 'expires', 'checked'}
                or window['edition'] != edition or type(window['checked']) is not bool):
            raise ValueError('Invalid QA window')
        boot, now = self.qa_clock()
        if window['boot'] != boot or not now < window['expires'] <= now + 300:
            if checking:
                from installation import Ownership
                with Ownership()._lock(create=False):
                    if self.store.read('qa-window') != window:
                        raise ValueError('QA window changed')
                    self.close_window()
                return None
            raise ValueError('QA window expired. Check for updates again.')
        qa_product(self.product, edition)
        return window

    def offer(self, edition, *, qa=None):
        baseline=self.call(self.slots.active(),'engine-state',{'edition':edition})
        if (not isinstance(baseline,dict) or set(baseline)!={'edition','release','resolution','components'}
                or baseline['edition']!=edition or baseline['resolution'] not in ('1920x1080','1280x720')
                or not isinstance(baseline['release'],str) or not baseline['release'].startswith('v')
                or not isinstance(baseline['components'],list) or not 1<=len(baseline['components'])<=32):
            raise ValueError('Invalid installed engine summary')
        version(baseline['release'][1:])
        seen=set()
        for component in baseline['components']:
            if (not isinstance(component,dict) or set(component)!={'name','version'}
                    or not isinstance(component['name'],str) or not re.fullmatch('[a-z][a-z0-9-]{0,63}',component['name'])
                    or component['name'] in seen):raise ValueError('Invalid installed engine components')
            seen.add(component['name']);version(component['version'])
        resolution=baseline['resolution']
        variant = edition + ('-720p' if resolution == '1280x720' else '')
        if qa:
            source = LocalQA(qa['stage'], self.store.uid)
            found = source.catalog(qa['catalogSha256'], self.code)
        else:
            found = policy('offer', code=self.code)
        engine = found['catalog']['engine']; candidate = found['catalog']['releases'][variant]
        if sys.version_info[:3] < version(engine['minimumPython']): raise ValueError('Installed Python does not support this updater')
        node = subprocess.run(['/usr/bin/node','--version'], stdout=subprocess.PIPE, check=True, timeout=5).stdout.decode().strip().lstrip('v')
        if version(node)[0] < engine['minimumNode']: raise ValueError('Installed TV runtime does not support this updater')
        installed_engine = version(self.current_version())
        offered_engine = version(engine['version'])
        if offered_engine < installed_engine: raise ValueError('Engine downgrade refused')
        components = [{ 'name':c['name'], 'version':c['version'],
            'installed':next((p['version'] for p in baseline['components'] if p['name']==c['name']),None)}
            for c in candidate['components']]
        for component in components:
            if component['installed'] and version(component['version'])<version(component['installed']):raise ValueError('Component downgrade refused')
        product = version(candidate['release'][1:]) > version(baseline['release'][1:]) and any(c['installed']!=c['version'] for c in components)
        if qa:
            from .core import SETS
            allowed = (set(SETS[edition]),) if qa_schema() == 1 else ({'home', 'helper'}, {'home','helper','overlay'})
            if (not product or seen not in allowed or candidate['edition'] != edition
                    or qa['edition'] != edition or qa['release'] != candidate['release']):
                raise ValueError('QA requires a newer compatible release')
            source.check(engine, candidate)
        engine_update = offered_engine > installed_engine
        available = product or engine_update
        return {'edition':edition, 'release':candidate['release'], 'notes':candidate['notes'],
                'components':components, 'canInstall':available, 'reason':'available' if available else 'current',
                'proof':found['proof'], 'variant':variant, 'engine':engine,
                'engineOnly':not product, 'canRepair':not engine_update and not qa, **self.capability(edition)}

    @staticmethod
    def reservation_stage(previous, product):
        # A crash before transaction.json is durable must not bind the new
        # lease to the last completed update. Pin both unchanged journals.
        return 'reserving-' + hashlib.sha256(encode([previous, product])).hexdigest()

    def reserve(self, payload, repair=False):
        from installation import device_operation
        self.reconcile_terminal()
        old = self.product.read('transaction')
        if old and (old.get('phase') not in FINISHED or old.get('homeResumePhase') != old.get('phase')):
            raise ValueError('Finish the existing product update before changing its engine')
        if self.active_transition(): raise ValueError('Finish the existing engine update in Recovery')
        qa = self.qa_window(payload['edition'])
        if qa and (repair or qa['checked'] is not True):
            raise ValueError('Check the local QA update first')
        offer = self.offer(payload['edition'], qa=qa) if qa else self.offer(payload['edition'])
        if repair and not offer['canRepair']:
            raise ValueError('Signed same-version System Updater package is unavailable')
        if not repair and (not offer['canInstall'] or offer['release'] != payload['release']): raise ValueError('Signed update offer changed')
        profile = self.call(self.slots.active(),'engine-profile',{'edition':payload['edition'],'profile':payload['profile']})
        if not isinstance(profile,dict) or len(encode(profile))>10*1024*1024:raise ValueError('Invalid captured profile')
        if qa and ('browserState' in profile) != (qa_schema() == 2):
            raise ValueError('Wrong profile format for QA generation')
        previous = self.transaction()
        def unchanged():
            if self.qa_window(payload['edition']) != qa:
                raise ValueError('QA window changed')
            if (self.product.read('transaction') != old or self.transaction() != previous
                    or self.active_transition()):
                raise ValueError('Update ownership changed')
        with device_operation('system-engine', check=unchanged,
                              initial_stage=self.reservation_stage(previous, old)) as lease:
            identifier = uuid.uuid4().hex
            self.store.write('profile-'+identifier, profile)
            tx = dict(schema=1, id=identifier, lease=lease['id'], edition=payload['edition'], release=offer['release'], repair=repair, engineOnly=repair or offer['engineOnly'],
                      previousGeneration=self.store.read('supervisor-generation'),
                      variant=offer['variant'], proof=offer['proof'], profile='profile-'+identifier,
                      profileDigest=hashlib.sha256(encode(profile)).hexdigest(),
                      previousTransaction=old, phase='preparing')
            if qa:
                self.close_window()
                tx['qaStage'] = {'stage': qa['stage'], 'operation': identifier}
            self.store.write('transaction', tx)
            # Both current rollback profiles stay pinned. Only the superseded
            # terminal engine and its superseded product predecessor can retire.
            if previous:
                try:
                    self.store.retire_profile(previous, tx)
                    predecessor = previous.get('previousTransaction')
                    if (predecessor and predecessor.get('homeResumePhase') == predecessor.get('phase')
                            and old and old.get('homeResumePhase') == old.get('phase')):
                        self.product.retire_profile(predecessor, old)
                except (OSError, ValueError, TypeError, AttributeError):
                    pass  # Retention is best effort. Never interrupt a reservation.
        self.wake()
        return self.summary(tx)

    def wake(self):
        subprocess.Popen([sys.executable, '-B', str(self.code/'run-system-updater.py'), 'worker'],
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         start_new_session=True, close_fds=True)

    def reconcile_terminal(self, scope=None):
        """Close only the exact owner whose terminal journal reached disk first."""
        from installation import Ownership
        tx=self.transaction()
        if tx and tx['phase'] not in TERMINAL:return False
        owner=Ownership();lease=owner.status()
        if not lease or lease['owner']!='system-engine' or lease['terminal']:return False
        if lease['stage'].startswith('reserving-') and (not tx or tx['lease'] != lease['id']):
            from installation import pending_journals
            with owner.operation('system-engine','transaction.json',resume=lease['id']) as record:
                product = self.product.read('transaction')
                if (record != lease or self.transaction() != tx
                        or lease['stage'] != self.reservation_stage(tx, product)
                        or product and (product.get('phase') not in FINISHED
                                        or product.get('homeResumePhase') != product['phase'])):
                    raise ValueError('Changed journals during engine reservation')
                if scope: self.recovery_scope(scope, tx if not product and tx and tx.get('engineOnly') else None)
                pending_journals('system-engine')
                owner.stage(record, 'aborted', terminal=True)
            return True
        if not tx:return False
        if lease['id']!=tx['lease']:raise ValueError('Terminal engine journal belongs to another lease')
        with owner.operation('system-engine','transaction.json',resume=lease['id']) as record:
            if scope:
                self.recovery_scope({'edition':scope['edition']}, tx)
                check_tile_transaction(self.product.read('transaction') or tx, scope)
            if self.transaction()!=tx or self.product.read('transaction')!=tx['previousTransaction']:
                raise ValueError('Terminal engine state changed before ownership completion')
            migration=self.store.read('supervisor-migration')
            trial=self.store.read('trial')
            if tx['phase']=='complete':
                if (not tx.get('engineOnly') or not migration or migration.get('operation')!=tx['id']
                        or migration.get('phase')!='complete' or not trial or trial.get('operation')!=tx['id']
                        or trial.get('confirmed') is not True or self.store.read('active')!=trial['candidate']):
                    raise ValueError('Engine completion proof is incomplete')
                from .supervisor_io import generation_inventory
                generation_inventory(self.state,self.store.uid)
                self.slots.active()
            else:
                if migration and migration.get('operation')==tx['id'] and migration.get('phase') not in ('aborted','rolled-back'):
                    raise ValueError('Supervisor rollback is not terminal')
                if trial and trial.get('operation')==tx['id']:
                    if trial.get('cancelled') is not True or self.store.read('active')!=trial['previous']:
                        raise ValueError('Engine cancellation proof is incomplete')
                    self.slots.active()
            owner.stage(record,tx['phase'],terminal=True)
        return True

    def worker(self):
        from installation import Ownership, pending_journals
        owner = Ownership()
        tx = self.active_transition()
        if not tx:
            if self.reconcile_terminal():return
            os.execv(sys.executable, [sys.executable, '-B', str(self.slots.active()/'engine-entry.py'), 'worker'])
        if tx['phase'] == 'recovery-required': return
        lease = owner.status()
        if not lease or lease['id']!=tx.get('lease') or lease['owner'] not in ('system-engine','system-update'):
            raise ValueError('Engine update ownership missing')
        if lease['owner'] == 'system-update':
            product = self.product.read('transaction')
            if not product or product.get('id') != tx['id']: raise ValueError('Engine handoff conflict')
            self.save(tx, 'complete')
            os.execv(sys.executable, [sys.executable, '-B', str(self.slots.active()/'engine-entry.py'), 'worker'])
        def eligible():
            nonlocal tx
            current=self.active_transition()
            if not current or current['id']!=tx['id'] or current['lease']!=lease['id']:
                raise ValueError('Engine ownership changed before worker admission')
            tx=current
            # An exact prepared child transaction can coexist only during handoff.
            product = self.product.read('transaction')
            if product != tx['previousTransaction'] and (not product or product.get('id') != tx['id']):
                raise ValueError('Product transaction changed during engine replacement')
            pending_journals('system-engine', read=lambda path:
                tx['previousTransaction'] if str(path)==str(self.state/'transaction.json') else __import__('installation').read_journal(path))
        with owner.operation('system-engine', 'transaction.json', resume=lease['id'], check=eligible) as record:
            if tx['phase']=='recovery-required':return
            try:
                catalog = policy('verify', {'proof':tx['proof']}, self.code)
                profile = self.store.read(tx['profile'])
                if hashlib.sha256(encode(profile)).hexdigest() != tx['profileDigest']: raise ValueError('Saved engine profile changed')
                if tx['phase'] in ('preparing','staging'):
                    tx = self.save(tx, 'staging')
                    raw = (LocalQA.bound(tx, self.store.uid).asset(catalog['engine']) if 'qaStage' in tx
                           else policy('package', {'proof':tx['proof']}, self.code))
                    import shutil
                    if shutil.disk_usage(self.state).free < len(raw)*4 + 128*1024*1024: raise ValueError('Insufficient space for updater recovery')
                    slot = self.slots.stage(tx['proof'], raw)
                    self.slots.begin(tx['id'], slot)
                    tx = self.save(tx, 'activating')
                trial = self.store.read('trial')
                if not trial or trial['operation'] != tx['id']: raise ValueError('Engine activation journal missing')
                slot = self.slots.verify_slot(trial['candidate'])
                request = {'operation': tx['id']}
                if 'qaStage' in tx:
                    # An older engine must refuse this request before slot confirmation.
                    request['qaStage'] = tx['qaStage']
                if tx['phase'] == 'activating':
                    ready = self.call(slot, 'engine-health', request)
                    if ready != {'operation':tx['id'], 'ready':True}: raise ValueError('Engine readiness mismatch')
                    self.slots.confirm(tx['id'])
                    tx = self.save(tx, 'ready')
                if tx['phase'] in ('ready','migrating'):
                    tx = self.save(tx, 'migrating')
                    from .supervisor_io import SupervisorIO
                    from .bootstrap_migration import Migration
                    io = SupervisorIO(self, slot)
                    migration = Migration(self.store, io)
                    candidate, prior = io.descriptors()
                    migration.begin(tx['id'], candidate, prior, repair=tx.get('repair',False))
                    result = migration.run()
                    if result['phase'] != 'complete':raise ValueError(result.get('error') or 'Supervisor migration requires recovery')
                    if tx.get('engineOnly'):
                        tx = self.save(tx, 'complete')
                        owner.stage(record, 'complete', terminal=True)
                        return
                    tx = self.save(tx, 'handoff')
                if tx['phase'] == 'handoff':
                    tx = self.save(tx, 'handoff')
                    prepared = self.call(slot, 'engine-reserve', request)
                    if (not prepared or prepared.get('id') != tx['id']
                            or ('qaStage' in tx and prepared.get('localQA') is not True)):
                        raise ValueError('Product reservation mismatch')
                    # The single shared mutex protects transfer. A crash before this
                    # write returns here; after it, the exact product worker resumes.
                    successor = dict(record, owner='system-update', journal='transaction.json', stage=prepared['phase'], terminal=False)
                    owner.store.write('operation', successor)
                    self.save(tx, 'complete')
                elif tx['phase'] == 'recovery-required': return
            except Exception as error:
                # Ownership transfer is the commit boundary. Once it happened,
                # the child journal owns recovery; never overwrite that lease.
                if owner.status().get('owner') == 'system-update':
                    raise
                tx['resumePhase'] = tx['phase']
                failed = self.save(tx, 'recovery-required', error)
                owner.stage(record, failed['phase'], terminal=False)
                return
        os.execv(sys.executable, [sys.executable, '-B', str(self.slots.active()/'engine-entry.py'), 'worker'])

    def recovery_scope(self, payload, engine=None):
        current = tile_product(self.product, payload['edition'])
        if engine is not None:
            variant = engine.get('variant')
            if engine.get('edition') != payload['edition'] or variant not in (payload['edition'], payload['edition']+'-720p'):
                raise ValueError('Recovery belongs to another edition')
            catalog = self.slots.verify(engine['proof'])
            manifest = catalog['releases'][variant]
            if catalog.get('schema') != 2 or manifest.get('edition') != payload['edition'] or manifest.get('schema') != 2 or manifest.get('release') != engine['release']:
                raise ValueError('Recovery belongs to another product')
        check_tile_transaction(engine or current, payload)

    def recover(self, abort=False, scope=None):
        from installation import Ownership
        owner = Ownership()
        lease = owner.status()
        if lease and lease['owner']=='system-update' and not abort:
            tx=self.active_transition();product=self.product.read('transaction')
            if tx and tx['lease']==lease['id'] and product and product.get('id')==tx['id']:
                if scope:self.recovery_scope(scope, tx)
                self.wake();return self.summary(tx)
        if not lease or lease['owner'] != 'system-engine' or lease['terminal']:
            raise ValueError('Original engine ownership required')
        with owner.operation('system-engine', 'transaction.json', resume=lease['id']) as record:
            tx = self.active_transition()
            if not tx or tx.get('lease')!=record['id']: raise ValueError('Engine transition no longer pending')
            if scope:self.recovery_scope(scope, tx)
            current = self.product.read('transaction')
            if current != tx['previousTransaction'] and (not current or current.get('id') != tx['id']):
                raise ValueError('Product transaction changed during recovery')
            if abort:
                if current != tx['previousTransaction']:
                    raise ValueError('Product update already reserved; resume its original handoff')
                trial = self.store.read('trial')
                migration=self.store.read('supervisor-migration')
                if migration and migration.get('operation')==tx['id']:
                    from .supervisor_io import SupervisorIO
                    from .bootstrap_migration import Migration
                    slot=self.slots.verify_slot(trial['candidate'])
                    manager=Migration(self.store,SupervisorIO(self,slot))
                    manager.rollback()
                    result=manager.run()
                    if result['phase'] not in ('aborted','rolled-back'):raise ValueError(result.get('error') or 'Supervisor rollback pending')
                if trial and trial.get('operation') == tx['id']: self.slots.cancel(tx['id'])
                tx = self.save(tx, 'aborted')
                owner.stage(record, 'aborted', terminal=True)
            elif tx['phase'] == 'recovery-required':
                phase = tx.get('resumePhase')
                if phase not in ('preparing','staging','activating','ready','migrating','handoff'):
                    raise ValueError('Unknown engine recovery phase')
                tx = self.save(tx, phase)
                owner.stage(record, phase, terminal=False)
        if not abort: self.wake()
        return self.summary(tx)

    def handle(self, method, payload):
        # The permanent dispatcher handles offers and engine repairs itself.
        # The product CLI guard alone cannot prevent a standard catalog lookup.
        if LEGACY_NODE_BETA and method in ('check', 'install', 'repair'):
            raise ValueError('Root automatic updates are unavailable. Keep the saved connection for recovery.')
        if (method not in FIELDS or not isinstance(payload, dict) or
                (set(payload) not in (FIELDS[method], RECOVERY_FIELDS.get(method)) and
                 not (method == 'restoreProfile' and profile_read_request(payload)))):
            raise ValueError('Invalid bootstrap request')
        if 'edition' in payload and payload['edition'] not in ('root','no-root'): raise ValueError('Invalid edition')
        tx = self.active_transition()
        scope = payload if method in RECOVERY_FIELDS and 'edition' in payload else None
        last = self.transaction()
        if scope:
            engine = tx or (last if not self.product.read('transaction') and last and last.get('engineOnly') else None)
            self.recovery_scope(scope, engine)
        if method == 'status' and tx:return self.summary(tx)
        if method == 'check':
            qa = self.qa_window(payload['edition'], checking=True)
            offer = self.offer(payload['edition'], qa=qa) if qa else self.offer(payload['edition'])
            if qa:
                from installation import Ownership
                with Ownership()._lock(create=False):
                    if self.qa_window(payload['edition']) != qa:
                        raise ValueError('QA window changed')
                    self.store.write('qa-window', dict(qa, checked=True))
            return {k:v for k,v in offer.items() if k not in ('proof','variant','engine','engineOnly')}
        if method == 'install': return self.reserve(payload)
        if method == 'repair': return self.reserve(payload,repair=True)
        if method == 'reconcile' and tx: return self.recover(scope=scope)
        if method == 'reconcile' and self.reconcile_terminal(scope=scope):
            return self.handle('status', {'edition': scope['edition']} if scope else {})
        if method == 'rollback' and tx: return self.recover(abort=True, scope=scope)
        if tx and method not in ('restoreProfile',): raise ValueError('System updater replacement is pending')
        code = self.slots.active()
        if method == 'restoreProfile' and tx is None and code == self.code:
            # The bundled engine is already in the verified bootstrap inventory.
            # Use its ordinary read handler without another interpreter and JSON hop.
            from .cli import handle
            from .device import Device
            device = Device(self.product, code=code, uid=self.product.uid)
            return handle(method, payload, self.product, device)
        if method == 'restoreProfile' and 'startup' in payload:
            # Only the verified bundled engine supplies combined startup state.
            payload = {key: value for key, value in payload.items() if key != 'startup'}
        if method == 'restoreProfile' and 'applied' in payload:
            # Independently signed engines may predate the optional startup hint.
            edition = payload['edition']
            result = self.call(code, method, {'edition': edition})
            if not tx and isinstance(result, dict) and {'profile', 'transaction', 'version', 'phase'} <= result.keys():
                try:
                    product = self.product.read('transaction')
                except ValueError:
                    return result
                return compact_applied_profile(product, result, edition, payload['applied']) or result
            return result
        result=self.call(code, method, payload)
        if method=='status':
            if result is None and last and last.get('engineOnly'):return self.summary(last)
            if isinstance(result,dict):
                result.update(self.capability(result['edition']))
                if last and last.get('engineOnly'):
                    result['lastEngineUpdate']={'id':last['id'],'phase':last['phase'],'repair':last.get('repair',False)}
        return result


def entry():
    try:
        if os.geteuid() != 0: raise PermissionError('Root System Updater required')
        method = sys.argv[1] if len(sys.argv)==2 else None
        pinned_integrity(allow_removal=method=='own-package')
        runtime = Bootstrap()
        if method == 'worker': return runtime.worker()
        if method == 'own-package':
            from .supervisor_io import generation_inventory
            print(json.dumps({'returnValue':True,'result':generation_inventory(STATE)}),flush=True);return
        if method == 'engine-recovery':
            print(json.dumps({'returnValue':True,'result':engine_recovery_allowed(STATE)}),flush=True);return
        limit = (10 if method in ('install', 'repair') else 4) * 1024 * 1024
        raw = sys.stdin.buffer.read(limit+1)
        if len(raw)>limit: raise ValueError('Bootstrap request too large')
        payload = json.loads(raw or b'{}')
        if method in ('qa-stage', 'qa-cancel'):
            result = runtime.qa_command(method, payload)
        else:
            result = runtime.handle(method, payload)
        sys.stdout.buffer.write(encode({'returnValue':True,'result':result}) + b'\n')
    except Exception as error:
        print(json.dumps({'returnValue':False,'errorText':str(error)[:512]}),flush=True)
        sys.exit(1)


def engine_recovery_allowed(state=STATE):
    from installation import Ownership
    pinned_integrity(state)
    runtime=Bootstrap(state)
    tx=runtime.active_transition()
    owner=Ownership().status()
    if not tx or not owner or owner['id']!=tx.get('lease') or owner['owner']!='system-engine' or owner['terminal'] or owner['journal']!='transaction.json':return False
    migration=runtime.store.read('supervisor-migration')
    if migration and migration.get('phase') not in ('complete','rolled-back','aborted'):
        from .bootstrap_migration import Migration
        if Migration(runtime.store,None)._load()['operation']!=tx['id']:raise ValueError('Foreign supervisor migration')
    return True


def service_entry():
    """Permanent root-owned dispatcher: verify the selected service before exec."""
    if os.geteuid()!=0:raise PermissionError('Root service required')
    pinned_integrity()
    runtime=Bootstrap()
    from .supervisor_io import generation_inventory
    generation_inventory(STATE)
    generation=runtime.store.read('supervisor-generation')
    selected=runtime.slots.verify_slot(generation['slot']) if generation and generation['slot'] else CODE
    os.chdir(selected)
    os.environ['NODE_PATH']='/usr/palm/frameworks:/usr/lib/nodejs:/usr/lib/node_modules'
    os.execv('/usr/bin/node',['/usr/bin/node','/usr/palm/services/jsservicelauncher/bootstrap-node.js','--',
        str(STATE/'bootstrap.pid'),'/var/palm/ls2-dev',str(selected)])
