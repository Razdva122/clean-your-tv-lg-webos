"""Conservative, per-filesystem installation budgets; never remove user data."""
import io
import re
import shlex
import tarfile
from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR
from typing import NamedTuple, Optional

from . import package
from .errors import TV_STORAGE_RAMFS, UserError

RESERVE = 16 * 1024 * 1024
RAMFS_MAGIC = '858458f6'  # Linux statfs filesystem type.
SUMMARY = 'Storage estimate ({location}): required {required} MiB; available {available} MiB; shortfall {shortfall} MiB.'
UNKNOWN = 'Storage estimate ({location}): required {required} MiB; available and shortfall could not be determined.'


MEDIA_BLOCKERS = {
    'app-catalogs': '1080p unavailable. The TV app lists could not confirm a fresh installation.',
    'tv-inputs': '1080p unavailable. The TV input list could not be verified.',
    'installation-state': '1080p unavailable. Developer Mode checks could not confirm a fresh installation.',
    'compact-shortfall': 'The 1080p package also needs more space. The shortfall shown is for 1080p.',
}


MEDIA_DETAILS = {
    'pending': 'Previous operation is unresolved.',
    'project-listed': 'The TV still lists a Clean Your TV component.',
    'catalog': 'Could not read installed applications.',
    'project-path': 'Developer Mode could not rule out leftover Clean Your TV files.',
    'inspection-blocked': 'Developer Mode could not check all project paths.',
    'root-path': 'Root files may still be present.',
    'installer-state': 'The TV installer may still have a saved operation.',
    'update-state': 'A TV update or its recovery may still be active.',
    'registration': 'Project startup or service registrations remain.',
    'project-residue': 'Clean Your TV files or registrations may still be present.',
    'legacy-unverified': 'Developer Mode could not inspect all legacy service registration directories.',
}


def media_blocker(value):
    return value if type(value) is str and value in MEDIA_BLOCKERS else None


def media_evidence(blocker, detail):
    reason = media_blocker(blocker)
    result = {'media_blocker': reason} if reason else {}
    if reason == 'installation-state' and type(detail) is str and detail in MEDIA_DETAILS:
        result['media_blocker_detail'] = detail
    return result


def media_messages(blocker, detail):
    evidence = media_evidence(blocker, detail)
    if 'media_blocker' in evidence:
        yield MEDIA_BLOCKERS[blocker]
    if 'media_blocker_detail' in evidence:
        yield MEDIA_DETAILS[detail]


class TVStorageShortfall(UserError):
    """Measured shortfalls formatted from installer-owned locations and budgets."""

    def __init__(self, estimates, measurements):
        self.media_blocker = None
        self.media_blocker_detail = None
        self.measurements = measurements
        super().__init__('\n'.join(estimates), reason_code='tv-storage-full')

    def __str__(self):
        message = super().__str__()
        return '\n'.join([*media_messages(self.media_blocker, self.media_blocker_detail), message])


def _rounded_mib(value, up, places):
    return (Decimal(value) / 1048576).quantize(
        Decimal(1).scaleb(-places), rounding=ROUND_CEILING if up else ROUND_FLOOR)


def mib(value, up=True):
    return str(_rounded_mib(value, up, 1))


def _disk_summary(location, needed, available):
    # Keep both bounds conservative without displaying a deficit for a fit.
    # df -Pk reports whole KiB, exactly representable in ten MiB decimals.
    for places in range(1, 11):
        required = _rounded_mib(needed, True, places)
        free = _rounded_mib(available, False, places)
        if needed > available or required <= free:
            break
    return SUMMARY.format(location=location, required=required, available=free,
                          shortfall=mib(max(0, needed - available)))


def unpacked(data):
    """Round archive entries to blocks; include directories and metadata reserve."""
    with tarfile.open(fileobj=io.BytesIO(package.read_ar(data)['data.tar.gz']), mode='r:gz') as archive:
        return sum(max(4096, (member.size + 4095) // 4096 * 4096) for member in archive)


def _tmp_is_ramfs(remote, *, strict=False):
    try:
        filesystem = remote.run("LC_ALL=C stat -f -c '%t' /tmp", timeout=5)
    except (UserError, OSError):
        if strict:
            raise UserError('Temporary storage type could not be verified.', reason_code='tv-storage-unavailable') from None
        return False
    if strict and (not isinstance(filesystem, str) or not re.fullmatch(r'[0-9a-fA-F]{1,16}', filesystem.strip())):
        raise UserError('Temporary storage type could not be verified.', reason_code='tv-storage-unavailable')
    return isinstance(filesystem, str) and filesystem.strip().lower() == RAMFS_MAGIC


def check(remote, requirements, progress, *, allow_tmp_ramfs=False, root_staging=None):
    """Add requirements sharing a filesystem, rather than testing each in isolation."""
    groups = {}
    ramfs_tmp = False
    internal = None
    for location, required in requirements.items():
        try:
            reply = remote.run('LC_ALL=C df -Pk ' + shlex.quote(location))
        except (UserError, OSError):
            reply = ''
        rows = reply.strip().splitlines() if isinstance(reply, str) else []
        fields = rows[-1].split() if rows else []
        if len(fields) != 6 or not re.fullmatch(r'[0-9]{1,16}', fields[3]):
            progress(UNKNOWN.format(location=location, required=mib(required + RESERVE)))
            raise UserError('Available TV storage could not be determined. Installation stopped before package submission.',
                            reason_code='tv-storage-unavailable')
        if (location == fields[5] == '/tmp' and fields[1:4] == ['0', '0', '0']
                and _tmp_is_ramfs(remote)):
            ramfs_tmp = True
            if allow_tmp_ramfs:
                progress(TV_STORAGE_RAMFS)
            else:
                progress(UNKNOWN.format(location=location, required=mib(required + RESERVE)))
            continue
        key = (fields[0], fields[5])
        group = groups.setdefault(key, {'location': location, 'required': RESERVE, 'available': int(fields[3]) * 1024})
        group['required'] += required
        if location == '/var/lib':
            internal = group
        group['available'] = min(group['available'], int(fields[3]) * 1024)
    # Charge the disk copy before emitting any estimates, even if the
    # internal volume is shared with the app directory or already too full.
    if ramfs_tmp and root_staging is not None:
        staged, scratch = root_staging
        if internal is None:
            raise ValueError('Root staging requires an internal disk budget')
        internal['required'] += staged
    failed = []
    measurements = []
    for group in groups.values():
        needed, available = group['required'], group['available']
        message = _disk_summary(group['location'], needed, available)
        progress(message)
        if needed > available:
            failed.append(message)
            measurements.append(dict(location=group['location'], required_bytes=needed, available_bytes=available))
    if ramfs_tmp and root_staging is not None:
        if not failed:
            from .root_staging import inspect
            inspect(remote)
        try:
            ramfs_budget(remote, scratch, progress)
        except TVStorageShortfall as error:
            failed.append(str(error))
            measurements.extend(error.measurements)
        except UserError:
            # Unknown RAM must not hide a measured disk deficit.
            if not failed:
                raise
    if failed:
        raise TVStorageShortfall(failed, measurements)
    if ramfs_tmp and not allow_tmp_ramfs:
        raise UserError(TV_STORAGE_RAMFS + ' Installation stopped before package submission.',
                        reason_code='tv-storage-ramfs')
    return ramfs_tmp


def ramfs_budget(remote, required, progress, *, clean_removal=False):
    """Bound vendor scratch by current RAM, never invent ramfs disk blocks."""
    try:
        reply = remote.run('LC_ALL=C cat /proc/meminfo', timeout=5)
        values = {}
        for line in reply.splitlines():
            if line.startswith(('MemAvailable:', 'MemFree:')):
                match = re.fullmatch(r'(MemAvailable|MemFree):\s+([0-9]{1,16}) kB', line)
                if match is None or match[1] in values:
                    raise ValueError('Unknown RAM capacity')
                values[match[1]] = int(match[2])*1024
        available = values['MemAvailable'] if 'MemAvailable' in values else values['MemFree']
    except (UserError, OSError, ValueError, KeyError, AttributeError):
        message = 'Temporary RAM capacity could not be verified.'
        if not clean_removal:
            message += ' Installation stopped before package submission.'
        raise UserError(message, reason_code='tv-storage-ramfs') from None
    needed = required + RESERVE
    message = SUMMARY.format(location='Temporary RAM', required=mib(needed),
        available=mib(available, False), shortfall=mib(max(0, needed-available)))
    progress(message)
    if needed > available:
        raise TVStorageShortfall([message], [dict(location='Temporary RAM', required_bytes=needed, available_bytes=available)])


class InstallBudget(NamedTuple):
    requirements: dict
    root_staging: Optional[tuple]

    def verify(self, remote, progress):
        return check(remote, self.requirements, progress, allow_tmp_ramfs=True, root_staging=self.root_staging)

    def select_staging(self, remote, progress):
        ramfs = self.verify(remote, progress)
        if self.root_staging is not None:
            remote.__dict__['_cytv_root_ramfs'] = ramfs
        return ramfs


def install_budget(bundles, root=False, *, no_root_root_ssh=False):
    """Budget new bytes alongside existing installs, including staging and rollback copies.

    This is a conservative estimate, not a promise about appinstalld's private
    scratch files or the size of an existing device-specific backup.
    """
    staged = sum(len(data) for data in bundles.values())
    sizes = [unpacked(data) for name, data in bundles.items() if name.endswith('.ipk')]
    expanded = sum(sizes)
    root_edition = root
    root = root or no_root_root_ssh
    if root:
        requirements = {'/tmp': staged + max(sizes, default=0),
                        '/var/lib': 2 * (staged + expanded),
                        '/media/developer/apps': 2 * expanded}
    else:
        requirements = {'/media/developer': staged + 2 * expanded,
                        '/tmp': max(sizes, default=0)}
    # Full Root can stage on internal disk when /tmp is confirmed ramfs. Charge
    # the extra retained support copy there, and bound vendor scratch by RAM.
    staging = (staged, max(sizes, default=0)) if root_edition else None
    return InstallBudget(requirements, staging)


def install(remote, bundles, progress, root=False, *, no_root_root_ssh=False):
    budget = install_budget(bundles, root, no_root_root_ssh=no_root_root_ssh)
    return budget.select_staging(remote, progress)


def local(required, progress):
    import shutil
    import tempfile
    available = shutil.disk_usage(tempfile.gettempdir()).free
    message = SUMMARY.format(location='Computer temporary storage', required=mib(required),
                             available=mib(available, False), shortfall=mib(max(0, required-available)))
    progress(message)
    if required > available:
        raise UserError(message, reason_code='computer-storage-full')
