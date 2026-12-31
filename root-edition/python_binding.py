"""Private pinned Python binding shared by Root and its update workers."""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shlex
import stat
import sys

SYSTEM = '/usr/bin/python3'
ARCHIVE_SHA256 = '4a71641c8d5536175e404a961624e8656eba30e97b5026f6bd7dc31e4bbeaaea'
MANAGED_ROOT = Path('/var/lib/clean-your-tv-python')
EXPECTED_UID = 0


def _managed(executable):
    return executable == str(MANAGED_ROOT/ARCHIVE_SHA256/'bin/python3.13')


def current_executable():
    """Host test interpreters and environment variables never select TV executables."""
    return sys.executable if _managed(sys.executable) else SYSTEM


def launcher_bytes(executable=None):
    executable = current_executable() if executable is None else executable
    if executable != SYSTEM and not _managed(executable):
        raise ValueError('Unapproved Python executable')
    return ('#!/bin/sh\nunset PYTHONHOME PYTHONPATH\n'
            'export PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1\nexec '+shlex.quote(executable)+' "$@"\n').encode()


def _directory(path):
    info = path.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != EXPECTED_UID or info.st_mode & 0o022:
        raise ValueError('Unsafe Python directory: '+str(path))


def _read(path, limit=1048576):
    for parent in path.parents:
        _directory(parent)
    try: fd = os.open(path, os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    except OSError as exc: raise ValueError('Unsafe Python file: '+str(path)) from exc
    with os.fdopen(fd, 'rb') as stream:
        info = os.fstat(stream.fileno())
        if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1
                or info.st_uid != EXPECTED_UID or info.st_mode & 0o022 or info.st_size > limit):
            raise ValueError('Unsafe Python file: '+str(path))
        # The inventory contains thousands of small files. The absolute cap
        # (256 MiB) must never be the requested allocation for every member.
        raw = stream.read(info.st_size+1)
        if len(raw) != info.st_size: raise ValueError('Python file length changed')
        return raw


def _runtime_inventory(executable):
    """Read bounded owned inventory as data, without authorizing execution."""
    if not _managed(executable): raise ValueError('Unapproved managed Python')
    slot = Path(executable).parents[1]
    raw = _read(slot/'.cytv-runtime.json', 4*1024*1024)
    inventory = json.loads(raw)
    files = inventory.get('files')
    if (inventory.get('schema') != 1 or inventory.get('archive_sha256') != ARCHIVE_SHA256
            or not isinstance(files, dict) or not files or len(files) > 20000
            or 'bin/python3.13' not in files):
        raise ValueError('Invalid Python runtime inventory')
    for name, digest in files.items():
        path = PurePosixPath(name)
        if (not name or path.is_absolute() or str(path) != name or '..' in path.parts
                or '\\' in name or '\x00' in name or name == '.cytv-runtime.json'
                or not isinstance(digest,str) or not re.fullmatch('[0-9a-f]{64}',digest)):
            raise ValueError('Unsafe Python inventory entry')
    return raw, inventory


def _cache_identity(path):
    info = path.lstat()
    if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1
            or info.st_uid != EXPECTED_UID or info.st_mode & 0o022):
        raise ValueError('Unsafe Python cache file')
    return info.st_dev, info.st_ino, info.st_size, info.st_ctime_ns


def _remove_generated_cache(slot, extras, files):
    # A child may have imported a listed module since host verification.
    # Validate the entire set before unlinking anything. Never import cache data.
    pending = {}
    for name in extras:
        path = slot/name
        match = re.fullmatch(r'(.+)\.cpython-313(?:\.opt-[12])?\.pyc', path.name)
        if (path.parent.name != '__pycache__' or not match or
                str((path.parent.parent/(match[1]+'.py')).relative_to(slot)) not in files):
            raise ValueError('Unexpected Python runtime inventory')
        pending[path] = _cache_identity(path)
    for path, identity in pending.items():
        for parent in path.parents: _directory(parent)
        if _cache_identity(path) != identity:
            raise ValueError('Python cache changed')
        path.unlink()


def _runtime(executable, full=True, *, repair_cache=False):
    raw, inventory = _runtime_inventory(executable)
    files = inventory['files']
    slot = Path(executable).parents[1]
    # Cheap launch checks still prove the executable and inventory identity.
    selected = files if full else ('bin/python3.13',)
    for name in selected:
        if hashlib.sha256(_read(slot/name, 256*1024*1024)).hexdigest() != files[name]:
            raise ValueError('Python runtime digest mismatch: '+name)
    if not Path(executable).stat().st_mode & 0o111:
        raise ValueError('Python runtime is not executable')
    if full:
        actual = set()
        def scan_failed(error):
            raise ValueError('Unreadable Python runtime inventory') from error
        for parent, dirs, names in os.walk(slot, followlinks=False, onerror=scan_failed):
            for directory in dirs: _directory(Path(parent)/directory)
            actual.update(str((Path(parent)/name).relative_to(slot)) for name in names)
        expected = set(files)|{'.cytv-runtime.json'}
        if repair_cache and expected < actual:
            _remove_generated_cache(slot, actual - expected, files)
            # One repair attempt only. Require an exact, freshly hashed tree.
            evidence = _runtime(executable)
            if evidence['inventory_sha256'] != hashlib.sha256(raw).hexdigest():
                raise ValueError('Python inventory changed during cache repair')
            return evidence
        if actual != expected:
            raise ValueError('Unexpected Python runtime inventory')
    return {'schema':1, 'executable':executable, 'archive_sha256':ARCHIVE_SHA256,
            'inventory_sha256':hashlib.sha256(raw).hexdigest()}


def _binding(state, full=True):
    state = Path(state)
    launcher, receipt = state/'python-launcher', state/'python-runtime.json'
    present = (os.path.lexists(launcher), os.path.lexists(receipt))
    if present == (False,False): return SYSTEM
    if present != (True,True): raise ValueError('Incomplete Python binding')
    saved = json.loads(_read(receipt))
    executable = saved.get('executable')
    if executable == SYSTEM:
        expected = {'schema':1, 'executable':SYSTEM}
    else:
        expected = _runtime(executable, full)
    if saved != expected or _read(launcher) != launcher_bytes(executable):
        raise ValueError('Python binding drift')
    if stat.S_IMODE(launcher.lstat().st_mode) != 0o700:
        raise ValueError('Unsafe Python launcher mode')
    return executable


def verify_binding(state):
    """Prove all managed bytes at provisioning, activation and recovery gates."""
    return _binding(state)


def command(state):
    """Return the persisted launcher; never silently bypass damaged evidence."""
    executable = _binding(state, full=False)
    return str(Path(state)/'python-launcher') if os.path.lexists(Path(state)/'python-launcher') else executable


def install_launcher(state, write, *, repair_cache=False):
    """Persist once; never switch an existing transaction or adopt partial evidence."""
    state = Path(state)
    if any(os.path.lexists(state/name) for name in ('python-launcher','python-runtime.json')):
        return verify_binding(state)
    executable = current_executable()
    if executable == SYSTEM: return SYSTEM  # Preserve legacy system installations.
    _directory(state)
    for parent in state.parents: _directory(parent)
    evidence = _runtime(executable, repair_cache=repair_cache)
    write(state/'python-runtime.json', (json.dumps(evidence,sort_keys=True)+'\n').encode())
    write(state/'python-launcher', launcher_bytes(executable), mode=0o700)
    return executable
