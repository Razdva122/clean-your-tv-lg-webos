"""Portable SSH, bounded Luna replies and verified atomic file transfer."""
import base64
import codecs
from contextlib import contextmanager
import hashlib
import http.client
import io
import json
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Optional
import shlex
import stat
import threading
import time
import urllib.request

from .state import private_write, require_original_ssh_identity
from .errors import reports_storage_full, UserError, TVRejected, DeveloperKeyError, TVCommandError


class AgentLoginFailed(UserError):
    """An automatic agent attempt needs an explicit fresh manual connection."""


class LunaReplyUnconfirmed(UserError):
    """The command exited normally without an accepted Luna reply."""

    def __init__(self, message, *, received_output=False):
        super().__init__(message)
        self.received_output = received_output


class _OperationTimeout(UserError):
    def __init__(self):
        super().__init__('TV operation timed out. Run cytv status before retrying.', reason_code='operation-timeout')


def _remaining(deadline):
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise _OperationTimeout()
    return remaining


def _send_input(channel, data, deadline):
    # Paramiko sendall applies its timeout to each packet and repeatedly
    # copies the unsent suffix. Keep one deadline even for a slow reader.
    pending = memoryview(data)
    while pending:
        channel.settimeout(min(30, _remaining(deadline)))
        try:
            sent = channel.send(pending[:65536])
        except TimeoutError:
            _remaining(deadline)
            raise
        if not sent:
            raise ConnectionError('SSH channel closed during write')
        pending = pending[sent:]


@contextmanager
def command_output(remote, command, timeout):
    """Read a command with stdin open and a shared startup/response deadline."""
    deadline = time.monotonic() + timeout
    channel = remote.channel(command, deadline)
    try:
        yield remote.chunks(channel, _remaining(deadline))
    finally:
        channel.close()


class CredentialPrompt(str):
    """A string-compatible secret prompt with a language-independent type."""
    def __new__(cls, text, credential_type):
        if credential_type not in ('key', 'root', 'developer'):
            raise ValueError('Unsupported credential type')
        prompt = super().__new__(cls, text)
        prompt.credential_type = credential_type
        return prompt


def inspection_secret(prompt):
    import getpass
    import warnings
    # Refuse getpass's echoed fallback, including in frozen console builds.
    with warnings.catch_warnings():
        warnings.simplefilter('error', getpass.GetPassWarning)
        return getpass.getpass(prompt)


class JsonReplies:
    def __init__(self):
        self.text = ''
        self.utf8 = codecs.getincrementaldecoder('utf-8')()
        self.received_output = False

    def feed(self, data):
        self.received_output = self.received_output or bool(data.strip())
        self.text += self.utf8.decode(data)
        if len(self.text) > 1024 * 1024:
            raise ValueError('Oversized TV response')
        result, decoder = [], json.JSONDecoder()
        while self.text.strip():
            self.text = self.text.lstrip()
            try:
                value, offset = decoder.raw_decode(self.text)
            except ValueError:
                break
            if not isinstance(value, dict):
                raise ValueError('Invalid TV response')
            result.append(value)
            self.text = self.text[offset:]
        return result


def terminal_reply(reply, terminal=None, uri=None, *, allow_missing_return=False):
    details = reply.get('details', {})
    if not isinstance(details, dict) or reply.get('returnValue') is False or 'errorCode' in reply or 'errorCode' in details:
        raise TVRejected('TV rejected the operation. Run cytv doctor; no automatic retry was attempted.', reply, uri)
    status = str(details.get('state', '')).lower()
    if 'fail' in status or 'error' in status:
        raise TVRejected('TV package operation failed. Run cytv status before retrying.', reply, uri)
    if terminal:
        return status in (terminal, 'success')
    return reply.get('returnValue') is True or (allow_missing_return and 'returnValue' not in reply)


def fingerprint(key):
    return 'SHA256:' + base64.b64encode(hashlib.sha256(key.asbytes()).digest()).decode().rstrip('=')


def trusted_host_keys(known, host, port, standard=None, *, import_standard=True):
    """Reuse exact OpenSSH host/port records without replacing a cytv pin."""
    import paramiko
    from paramiko.hostkeys import HostKeyEntry
    keys = paramiko.HostKeys(str(known)) if Path(known).exists() else paramiko.HostKeys()
    name = host if port == 22 else f'[{host}]:{port}'
    pinned = keys.lookup(name) is not None
    standard = Path(standard) if standard is not None else Path.home() / '.ssh/known_hosts'
    if not standard.exists():
        return keys
    def matches(pattern):
        if pattern == name:
            return True
        if pattern.startswith('|1|'):
            try:
                return paramiko.HostKeys.hash_host(name, pattern) == pattern
            except (ValueError, AssertionError):
                pass
        return False

    with standard.open(encoding='utf-8', errors='replace') as stream:
        for line in stream:
            fields = line.split()
            if not fields or fields[0].startswith('#'):
                continue
            marker = fields.pop(0) if fields[0].startswith('@') else None
            if not fields or not any(matches(pattern) for pattern in fields[0].split(',')):
                continue
            if marker:
                raise UserError('This TV has a revoked or unsupported SSH trust record. Verify it through your existing trusted SSH setup before continuing.', reason_code='ssh-trust-record')
            try:
                entry = HostKeyEntry.from_line(' '.join(fields))
            except (paramiko.SSHException, paramiko.hostkeys.InvalidHostKey, ValueError):
                raise UserError('The saved SSH key for this TV could not be read. Verify the entry through your existing trusted SSH setup before continuing.', reason_code='ssh-trust-record') from None
            if entry is None:
                raise UserError('The saved SSH key for this TV is unsupported. Verify it through your existing trusted SSH setup before continuing.', reason_code='ssh-trust-record')
            if not pinned and import_standard:
                keys.add(name, entry.key.get_name(), entry.key)
    return keys


def save_host_keys(keys, path):
    stream = io.StringIO()
    for name, values in keys.items():
        for kind, value in values.items():
            stream.write(f'{name} {kind} {value.get_base64()}\n')
    private_write(path, stream.getvalue().encode())


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, msg, headers, newurl):
        raise DeveloperKeyError('Key Server redirected unexpectedly. Check the TV address and Key Server.', 'response-redirect')


def developer_key(host, passphrase):
    import paramiko
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    try:
        with opener.open(f'http://{host}:9991/webos_rsa', timeout=10) as response:
            data = response.read(65537)
    except (OSError, http.client.HTTPException):
        raise DeveloperKeyError('Could not reach Key Server. Check the TV address, network and Key Server switch.', 'key-server-unavailable') from None
    if len(data) > 65536:
        raise DeveloperKeyError('Key Server returned an oversized response. Check the TV address and Key Server.', 'response-size')
    try:
        text = data.decode('utf-8')
    except UnicodeError:
        text = ''
    if not any(line in text.splitlines() for line in ('-----BEGIN RSA PRIVATE KEY-----', '-----BEGIN OPENSSH PRIVATE KEY-----')):
        raise DeveloperKeyError('Key Server did not return a supported private key. Check the TV address and Key Server.', 'response-format')
    try:
        key = paramiko.RSAKey.from_private_key(io.StringIO(text), password=passphrase)
    except (ValueError, paramiko.SSHException):
        raise DeveloperKeyError('Could not unlock the TV key. Enter the current six-character passphrase exactly, including letter case. The key may also be damaged or unsupported.', 'key-unlock') from None
    result = io.StringIO()
    key.write_private_key(result)
    return key, result.getvalue().encode()


def _saved_developer_key(path):
    """Only absence permits first sign-in. A bad local key is not a network outage."""
    import paramiko
    try:
        try:
            info = path.lstat()
        except FileNotFoundError:
            return None
        if not stat.S_ISREG(info.st_mode) or info.st_size > 65536:
            raise ValueError('Invalid saved key file')
        return paramiko.RSAKey.from_private_key_file(str(path))
    except (OSError, ValueError, paramiko.SSHException):
        raise UserError('The local SSH key or connection data could not be read.',
                        reason_code='ssh-key-file') from None


def load_identity(path, secret):
    import paramiko
    try:
        return paramiko.PKey.from_path(path)
    except (TypeError, ValueError, paramiko.PasswordRequiredException):
        return paramiko.PKey.from_path(path, passphrase=secret(CredentialPrompt('SSH key passphrase: ', 'key')).encode())


def root_auth(secret, profile=None, identity_prompt=None, automatic=True, password_fallback=False):
    import paramiko
    from paramiko.auth_strategy import AuthResult, AuthStrategy, InMemoryPrivateKey, NoneAuth, OnDiskPrivateKey, Password, SourceResult
    if profile is None:
        profile = {}

    class RootAuth(AuthStrategy):
        def get_sources(self):
            if profile.get('identity'):
                path = Path(profile['identity'])
                yield OnDiskPrivateKey('root', 'python-config', path, load_identity(path, secret))
                if not password_fallback:
                    return
            elif automatic:
                yield NoneAuth(username='root')
                try:
                    self.agent = paramiko.Agent()
                    keys = self.agent.get_keys()
                except (OSError, paramiko.SSHException):
                    keys = ()
                # Bound automatic key attempts to avoid exhausting server auth limits.
                for key in keys[:3]:
                    yield InMemoryPrivateKey(username='root', pkey=key)
            path = identity_prompt() if identity_prompt else None
            if path:
                yield OnDiskPrivateKey('root', 'python-config', Path(path), load_identity(Path(path), secret))
            else:
                yield Password(username='root', password_getter=lambda: secret(CredentialPrompt('Root SSH password (hidden): ', 'root')))

        def authenticate(self, transport):
            self.agent = None
            overall = AuthResult(strategy=self)
            try:
                for source in self.get_sources():
                    try:
                        result = source.authenticate(transport)
                    except paramiko.AuthenticationException as exc:
                        # Paramiko 3.5 also uses this exception for timeout/EOF.
                        # Only a resolved negative reply permits another method.
                        event = getattr(getattr(transport, 'auth_handler', None), 'auth_event', None)
                        if (not transport.is_active() or event is None or not event.is_set()
                                or transport.is_authenticated()):
                            raise
                        overall.append(SourceResult(source, exc))
                        continue
                    except paramiko.SSHException:
                        if isinstance(source, InMemoryPrivateKey):
                            raise AgentLoginFailed('Automatic agent sign-in was interrupted. Retry interactively with a password or --identity.') from None
                        raise
                    if result:
                        raise UserError('TV requires additional SSH authentication. Use your existing trusted SSH setup; no installation was submitted.')
                    overall.append(SourceResult(source, result))
                    if isinstance(source, OnDiskPrivateKey):
                        profile['identity'] = str(source.path)
                    return overall
                raise paramiko.AuthenticationException('Root SSH authentication failed')
            finally:
                if self.agent is not None:
                    self.agent.close()

    return RootAuth(ssh_config=None)


@dataclass(repr=False)
class CommandResult:
    stdout: str
    stderr: str
    exit_code: Optional[int]
    truncated: bool
    error: str = ''


class SSH:
    def __init__(self, client, root=False):
        self.client = client
        self.root = root

    @classmethod
    def connect(cls, profile, directory, secret, trust, identity_prompt=None, automatic=True, persist=True, *,
                previous_host_key_type=None, require_pin=False):
        import paramiko
        root_ssh = profile['edition'] == 'root' or profile.get('connection') == 'root-ssh'
        directory = Path(directory)
        require_original_ssh_identity(directory)
        known = directory / 'known_hosts'
        # A first sign-in interrupted after host approval can still need its
        # client key. Like inspection, it must never accept a replacement pin.
        pinned = not persist or require_pin
        if pinned and (known.is_symlink() or not known.is_file()):
            raise UserError('SSH host key was not verified. Connection cancelled.', reason_code='ssh-identity-unverified')
        keys = trusted_host_keys(known, profile['host'], profile['port'],
                                 import_standard=not pinned and previous_host_key_type is None)
        if pinned:
            name = profile['host'] if profile['port'] == 22 else f"[{profile['host']}]:{profile['port']}"
            if not keys.lookup(name):
                raise UserError('SSH host key was not verified. Connection cancelled.', reason_code='ssh-identity-unverified')
            profile = dict(profile)
        client = paramiko.SSHClient()
        for name, values in keys.items():
            for kind, value in values.items():
                client.get_host_keys().add(name, kind, value)

        class PinnedPolicy(paramiko.MissingHostKeyPolicy):
            def missing_host_key(self, connection, hostname, key):
                if pinned or not trust(fingerprint(key), root_ssh):
                    raise UserError('SSH host key was not verified. Connection cancelled.', reason_code='ssh-identity-unverified')
                connection.get_host_keys().add(hostname, key.get_name(), key)
                save_host_keys(connection.get_host_keys(), known)

        client.set_missing_host_key_policy(PinnedPolicy())
        options = dict(hostname=profile['host'], port=profile['port'],
                       username='root' if root_ssh else 'prisoner',
                       timeout=10, banner_timeout=10, auth_timeout=15,
                       allow_agent=False, look_for_keys=False)
        if previous_host_key_type is not None:
            def select_host_key_type(*args, **kwargs):
                transport = paramiko.Transport(*args, **kwargs)
                # Use the same algorithm preference as a pinned connection.
                security = transport.get_security_options()
                security.key_types = (previous_host_key_type, *(kind for kind in security.key_types
                                                               if kind != previous_host_key_type))
                return transport

            options['transport_factory'] = select_host_key_type
        raw = None
        if not root_ssh:
            # Developer Mode SSH servers may accept only ssh-rsa and omit
            # server-sig-algs; Paramiko otherwise attempts an RSA SHA-2 signature.
            options['disabled_algorithms'] = {'pubkeys': ['rsa-sha2-512', 'rsa-sha2-256']}
            keyfile = directory / 'developer-key.pem'

            def new_client_key():
                nonlocal raw
                prompt = CredentialPrompt('Developer Mode passphrase: ', 'developer')
                key, raw = developer_key(profile['host'], secret(prompt))
                return key

            key = _saved_developer_key(keyfile)
            if key is None and not persist:
                client.close()
                raise UserError('The saved Developer Mode key is required for recovery. Recovery data was kept.', reason_code='ssh-identity-unverified')
            if require_pin:
                # The strategy runs after the host key check. A previous attempt
                # may already have written the client key before it lost power.
                class PinnedDeveloperAuth:
                    def authenticate(self, transport):
                        credential = key if key is not None else new_client_key()
                        remaining = transport.auth_publickey('prisoner', credential)
                        if remaining or not transport.is_authenticated():
                            raise paramiko.AuthenticationException('Developer Mode sign-in was not confirmed')

                options['auth_strategy'] = PinnedDeveloperAuth()
            else:
                options['pkey'] = key if key is not None else new_client_key()
        else:
            options['auth_strategy'] = root_auth(secret, profile, identity_prompt, automatic, password_fallback=not persist)
        try:
            client.connect(**options)
            if not pinned:
                save_host_keys(client.get_host_keys(), known)
            if raw is not None:
                if keyfile.exists() or keyfile.is_symlink():
                    raise UserError('The local SSH key or connection data could not be read.',
                                    reason_code='ssh-key-file')
                private_write(keyfile, raw)
            return cls(client, root=root_ssh)
        except AgentLoginFailed:
            client.close()
            if pinned or not automatic or identity_prompt is None:
                raise
            # Signing refusal can close Paramiko's transport. The user explicitly
            # chooses a manual retry; its new connection verifies the pin again.
            path = identity_prompt()
            retry = dict(profile)
            if path:
                retry['identity'] = path
            remote = cls.connect(retry, directory, secret, trust, automatic=False)
            profile.update(retry)
            return remote
        except BaseException:
            client.close()
            raise

    def close(self):
        self.client.close()

    def channel(self, command, deadline=None, *, session_timeout=10):
        if deadline is None:
            deadline = time.monotonic() + 30
        transport = self.client.get_transport()
        if transport is None or not transport.is_active():
            raise UserError('TV SSH connection closed. Run cytv status before retrying.',reason_code='connection-interrupted')
        try:
            channel = transport.open_session(timeout=min(session_timeout, _remaining(deadline)))
        except Exception:
            _remaining(deadline)
            raise
        try:
            remaining = _remaining(deadline)
            channel.settimeout(min(30, remaining))
            # Paramiko's exec acknowledgement waits on an Event independently
            # of settimeout. Closing this channel wakes the waiter while keeping
            # other sessions and their recovery/readback paths available.
            finished = threading.Event()

            def expire():
                # Timer waits can finish before the monotonic deadline.
                while (delay := deadline - time.monotonic()) > 0:
                    if finished.wait(delay):
                        return
                if not finished.is_set():
                    channel.close()

            watchdog = threading.Timer(remaining, expire)
            watchdog.start()
            try:
                channel.exec_command(command)
            except Exception:
                _remaining(deadline)
                raise
            else:
                _remaining(deadline)
            finally:
                finished.set()
                watchdog.cancel()
                watchdog.join()
            return channel
        except BaseException:
            channel.close()
            raise

    def chunks(self, channel, timeout):
        deadline, total = time.monotonic() + timeout, 0
        stderr_tail, storage_full = b'', False
        while time.monotonic() < deadline:
            # Snapshot termination before inspecting buffers. A final packet
            # can arrive between either readiness probe and the exit status.
            finished = channel.closed or (channel.eof_received and channel.exit_status_ready())
            if channel.recv_ready():
                data = channel.recv(65536)
                total += len(data)
                if total > 8 * 1024 * 1024:
                    raise UserError('TV response exceeded the size limit.')
                yield data
            elif channel.recv_stderr_ready():
                data = channel.recv_stderr(65536)
                total += len(data)
                stderr_tail = (stderr_tail + data)[-65536:]
                storage_full = storage_full or reports_storage_full(stderr_tail)
                stderr_tail = stderr_tail[-64:]
                if total > 8 * 1024 * 1024:
                    raise UserError('TV response exceeded the size limit.')
            elif finished:
                # Paramiko wakes its exit-status waiter on close, even without a status.
                status = channel.recv_exit_status()
                if status != 0:
                    raise TVCommandError(status, storage_full=storage_full)
                return
            else:
                time.sleep(0.02)
        raise _OperationTimeout()

    def _command_channel(self, command, data, deadline):
        # Some TV SSH servers disconnect on large exec requests. A builtin read
        # consumes only the command header; binary stdin stays on the channel.
        if len(command.encode('utf-8')) > 4096:
            data = base64.b64encode(command.encode('utf-8')) + b'\n' + (data or b'')
            command = ('IFS= read -r cytv_ssh_source || exit 1; '
                       'cytv_ssh_source=$(printf %s "$cytv_ssh_source" | base64 -d && printf .) || exit 1; '
                       'exec /bin/sh -c "${cytv_ssh_source%.}"')
        channel = self.channel(command, deadline)
        try:
            if data is not None:
                _send_input(channel, data, deadline)
            _remaining(deadline)
            channel.shutdown_write()
        except BaseException:
            channel.close()
            raise
        return channel

    def run_command(self, command, timeout=30):
        """Capture both streams for the desktop SSH command runner."""
        stdout, stderr = bytearray(), bytearray()
        limit = 256 * 1024
        deadline = time.monotonic() + timeout
        truncated = False
        status = None
        error = ''
        timeout_message = 'Timed out waiting for the SSH command. It may still be running on the TV.'
        try:
            channel = self._command_channel(command, None, deadline)
        except _OperationTimeout:
            return CommandResult('', '', None, False, timeout_message)
        try:
            while time.monotonic() < deadline:
                # Once EOF/close is visible, all buffered bytes can be drained.
                finished = channel.closed or (channel.eof_received and channel.exit_status_ready())
                received = False
                for ready, read, buffer in ((channel.recv_ready, channel.recv, stdout),
                                             (channel.recv_stderr_ready, channel.recv_stderr, stderr)):
                    if ready():
                        data = read(65536)
                        remaining = limit - len(buffer)
                        truncated |= len(data) > remaining
                        buffer.extend(data[:remaining])
                        received = True
                if received:
                    continue
                if finished:
                    status = channel.recv_exit_status()
                    if status == -1:
                        status = None
                        error = 'SSH closed without reporting an exit code.'
                    break
                time.sleep(0.02)
            else:
                error = timeout_message
            return CommandResult(stdout.decode('utf-8', errors='replace'),
                                 stderr.decode('utf-8', errors='replace'), status, truncated, error)
        finally:
            channel.close()

    def run(self, command, data=None, timeout=30, *, cleanup_tail=None, cleanup_inspect=None):
        deadline = time.monotonic() + timeout
        channel = self._command_channel(command, data, deadline)
        try:
            output=[]
            try:
                for chunk in self.chunks(channel, _remaining(deadline)):
                    output.append(chunk)
            except TVCommandError as error:
                # Keep only the fixed envelope, never raw failed stdout/stderr.
                if sum(map(len,output))<=4096:
                    try:
                        from .errors import root_driver_details, root_restore_failure_details, root_beta_repair_details
                        reply=json.loads(b''.join(output))
                        if (cleanup_inspect is not None and error.exit_status == 1 and isinstance(reply, dict)
                                and (reply.get('operation'), reply.get('removal')) == cleanup_inspect
                                and reply.get('state') == 'recovery_required'
                                and reply.get('reason') == 'private-cleanup-incomplete'):
                            from .errors import cleanup_inspect_failure_details
                            detail = cleanup_inspect_failure_details(reply.get('cleanup_error'))
                            if detail:
                                error.cleanup_inspect_failure = detail['cleanup_inspect_failure']
                        if (cleanup_tail is not None and error.exit_status == 1 and isinstance(reply, dict)
                                and (reply.get('operation'), reply.get('removal')) == cleanup_tail):
                            from .errors import cleanup_readback_details, home_conflict_details
                            if reply.get('cleanup_error') == 'owned-process-still-used':
                                from .errors import process_guard_details
                                detail = process_guard_details(reply.get('process_guard'))
                                if detail:
                                    error.process_guard = detail['process_guard']
                            elif reply.get('cleanup_error') == 'cleanup-readback-unavailable':
                                detail = cleanup_readback_details(reply.get('cleanup_readback'))
                                if detail:
                                    error.cleanup_readback = detail['cleanup_readback']
                            elif reply.get('cleanup_error') == 'route-changed':
                                paths = home_conflict_details(reply.get('home_conflict_paths'))
                                if paths:
                                    error.home_conflict_paths = paths['home_conflict_paths']
                        if isinstance(reply,dict) and reply.get('returnValue') is False:
                            enable = reply.get('root_enable_failure')
                            if error.exit_status == 1 and isinstance(enable, dict):
                                from .root_action_failure import enable_failure_details
                                attempt = enable.get('attempt')
                                detail = enable_failure_details(enable)
                                if detail and isinstance(attempt, str) and re.fullmatch('[a-f0-9]{32}', attempt):
                                    error._root_enable_failure = (attempt, detail)
                            retry = reply.get('retained_retry_attempt')
                            if (set(reply) == {'returnValue', 'retained_retry_attempt'} and type(retry) is list
                                    and len(retry) == 2 and retry[0] != retry[1]
                                    and all(isinstance(item, str) and re.fullmatch('[a-f0-9]{32}', item) for item in retry)):
                                error._retained_retry_attempt = tuple(retry)
                            detail=root_driver_details(reply.get('root_install_failure'),keep_attempt=True)
                            if detail:error._root_driver_failure=detail
                            detail = root_restore_failure_details(reply.get('root_restore_failure'))
                            if detail:
                                error.root_restore_failure = detail
                            for key in ('root_beta_repair_failure', 'root_retained_repair_failure'):
                                detail = root_beta_repair_details(reply.get(key))
                                if detail:
                                    setattr(error, key, detail)
                    except (ValueError, TypeError, RecursionError):pass
                # Root's historic <=4096 parser above remains independent.
                from .contract_events import export_events, record, envelope_failure
                size = sum(map(len, output))
                if size <= 16480:
                    try:
                        reply = json.loads(b''.join(output))
                        if type(reply) is dict and reply.get('error') == 'contract-error':
                            clean = export_events(reply.get('events'), strict=True)
                            if (set(reply) == {'schema', 'error', 'events'} and type(reply['schema']) is int
                                    and reply['schema'] == 1 and type(reply['events']) is list
                                    and len(clean) == len(reply['events'])):
                                error.contract_events = clean
                                for event in clean: record(event)
                            else: record(envelope_failure('invalid'))
                    except (ValueError, TypeError):
                        pass
                else: record(envelope_failure('oversized'))
                raise
            return b''.join(output).decode('utf-8')
        finally:
            channel.close()

    @staticmethod
    def _upload_command(path, digest, mode):
        permissions_by_mode = {0o600: '-rw-------', 0o640: '-rw-r-----', 0o644: '-rw-r--r--',
                               0o700: '-rwx------', 0o755: '-rwxr-xr-x'}
        if mode not in permissions_by_mode:
            raise ValueError('Unsupported TV file mode')
        path = str(path)
        permissions = permissions_by_mode[mode]
        parent = path.rsplit('/', 1)[0]
        return (
            'set -e; umask 077; tmp=$(mktemp ' + shlex.quote(parent + '/.cytv.XXXXXX') + '); '
            'trap \'rm -f "$tmp"\' EXIT; cat > "$tmp"; '
            f'chmod {mode:o} "$tmp"; '
            '[ "$(LC_ALL=C ls -ld "$tmp" | cut -c1-10)" = ' + shlex.quote(permissions) + ' ]; '
            '[ "$(sha256sum "$tmp" | cut -d " " -f 1)" = ' + shlex.quote(digest) + ' ]; '
            'mv -f "$tmp" ' + shlex.quote(path) + '; printf CYTV_UPLOAD_OK')
    def upload(self, path, data, mode=0o600):
        command = self._upload_command(path, hashlib.sha256(data).hexdigest(), mode)
        if self.run(command, data=data, timeout=90).strip() != 'CYTV_UPLOAD_OK':
            raise UserError('TV upload could not be verified. Existing destination was not confirmed.')

    def upload_file(self, path, source, mode=0o600, timeout=600, *, expected_digest=None, ack_timeout=None):
        """Transfer a large verified asset without keeping another copy in memory."""
        if expected_digest is not None and not (
                isinstance(expected_digest, str) and re.fullmatch('[a-f0-9]{64}', expected_digest)):
            raise ValueError('Invalid expected upload digest')
        source = Path(source)
        info = source.lstat()
        if not stat.S_ISREG(info.st_mode):
            raise ValueError('Upload source must be a regular file')
        fd = os.open(source, os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0) | getattr(os, 'O_NONBLOCK', 0))
        with os.fdopen(fd, 'rb') as stream:
            opened = os.fstat(stream.fileno())
            if not stat.S_ISREG(opened.st_mode) or (opened.st_dev, opened.st_ino) != (info.st_dev, info.st_ino):
                raise ValueError('Upload source changed')
            if expected_digest is None:
                from .package import stream_sha256
                expected_digest = stream_sha256(stream)
                stream.seek(0)
            command = self._upload_command(path, expected_digest, mode)
            deadline = time.monotonic() + timeout

            def ack_deadline():
                return deadline if ack_timeout is None else min(deadline, time.monotonic() + ack_timeout)

            channel = None
            boundary = 'upload-open'
            try:
                # Root session setup and exec acknowledgement share one startup deadline.
                if ack_timeout is None:
                    channel = self.channel(command, deadline)
                else:
                    channel = self.channel(command, ack_deadline(), session_timeout=ack_timeout)
                boundary = 'upload-deadline'
                # _send_input limits each wait for progress to 30 seconds.
                # Partial writes never restart the absolute file deadline.
                for chunk in iter(lambda: stream.read(256 * 1024), b''):
                    _send_input(channel, chunk, deadline)
                _remaining(deadline)
                boundary = 'upload-receipt'
                receipt_deadline = ack_deadline()
                channel.shutdown_write()
                reply = b''.join(self.chunks(channel, _remaining(receipt_deadline))).decode('utf-8').strip()
                if ack_timeout is not None:
                    _remaining(receipt_deadline)
                if reply != 'CYTV_UPLOAD_OK':
                    raise UserError('TV upload could not be verified. Existing destination was not confirmed.')
            except (_OperationTimeout, TimeoutError) as error:
                if ack_timeout is None:
                    raise
                failure = _OperationTimeout()
                failure.upload_boundary = ('upload-stalled' if boundary == 'upload-deadline'
                                           and isinstance(error, TimeoutError) else boundary)
                raise failure from error
            finally:
                if channel is not None:
                    channel.close()

    def luna(self, uri, payload, terminal=None, timeout=30, app_id=None, *, allow_missing_return=False):
        args = ['/usr/bin/luna-send' if self.root else '/usr/bin/luna-send-pub', '-i' if terminal else '-n', *([] if terminal else ['1']),
                *(['-a', app_id, '-m', app_id + '-cytv'] if app_id else []),
                'luna://' + uri, json.dumps(payload, separators=(',', ':'))]
        parser = JsonReplies()
        # On the tested TV luna-send exits before replying if stdin receives EOF.
        with command_output(self, shlex.join(args), timeout) as chunks:
            for chunk in chunks:
                for reply in parser.feed(chunk):
                    if terminal_reply(reply, terminal, uri, allow_missing_return=allow_missing_return):
                        return reply
            raise LunaReplyUnconfirmed('TV command ended without a confirmed result. Run cytv status.',
                                       received_output=parser.received_output)
