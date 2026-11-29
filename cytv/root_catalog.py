"""Fixed Root catalog reads over SSH, without TV Node child processes."""
import base64
import re
import shlex

from .errors import UserError, TVCommandError, connection_interrupted
from .transport import JsonReplies


READS = {
    'applications': ('luna://com.webos.applicationManager/listApps', 1024 * 1024),
    'inputs': ('luna://com.webos.service.eim/getAllInputStatus', 256 * 1024),
}

TUNER_ID = 'com.webos.app.livetv'
TUNER_FOLDER = f'/usr/palm/applications/{TUNER_ID}'
TUNER_ICON_LIMIT = 32 * 1024


def read_tuner_icon(remote):
    """Read optional stock tuner artwork over the existing Root SSH session."""
    from paramiko import SSHException
    from .tv import resize_icon

    read_errors = (UserError, OSError, EOFError, ValueError, SSHException)
    try:
        reply = remote.luna('com.webos.applicationManager/getAppInfo', {'id': TUNER_ID}, timeout=5)
    except read_errors:
        return None
    if not isinstance(reply, dict) or reply.get('returnValue') is not True or reply.get('appId', TUNER_ID) != TUNER_ID:
        return None
    info = reply.get('appInfo', reply)
    if (not isinstance(info, dict) or info.get('id', TUNER_ID) != TUNER_ID
            or info.get('folderPath', TUNER_FOLDER) not in (TUNER_FOLDER, TUNER_FOLDER + '/')):
        return None

    for key in ('largeIcon', 'icon'):
        relative = info.get(key)
        if (not isinstance(relative, str) or len(relative) > 256
                or not re.fullmatch(r'(?:[a-z0-9][a-z0-9_.-]*/)*[a-z0-9][a-z0-9_.-]*\.png', relative, re.I | re.A)):
            continue
        path = shlex.quote(f'{TUNER_FOLDER}/{relative}')
        command = (f'path={path}; [ "$(readlink -f "$path")" = "$path" ] && [ -f "$path" ] || exit 1; '
                   f'head -c {TUNER_ICON_LIMIT + 1} "$path" | base64')
        try:
            encoded = remote.run(command, timeout=5)
            png = base64.b64decode(''.join(encoded.split()), validate=True)
            if (len(png) > TUNER_ICON_LIMIT or not png.startswith(b'\x89PNG\r\n\x1a\n')
                    or not png.endswith(b'\0\0\0\0IEND\xae\x42\x60\x82')):
                continue
            resize_icon(png)  # Reuse the bounded image decoder and retain the LG bytes.
        except (*read_errors, SyntaxError):
            continue
        return png
    return None


def read(remote, kind):
    uri, limit = READS[kind]
    channel = None
    try:
        channel = remote.channel(shlex.join(['/usr/bin/luna-send', '-n', '1', '-w', '8000', uri, '{}']))
        parser, size, reply = JsonReplies(), 0, None
        # Keep stdin open until the reply: EOF makes some TV luna-send builds
        # exit successfully without returning anything.
        for chunk in remote.chunks(channel, 8):
            size += len(chunk)
            if size > limit:
                return None, {'reason': 'oversized-reply'}
            replies = parser.feed(chunk)
            if replies:
                if reply is not None or len(replies) != 1:
                    return None, {'reason': 'malformed-reply'}
                reply = replies[0]
        # Drain through the SSH command's successful exit, not just a JSON
        # prefix. Also reject a truncated UTF-8 suffix held by the decoder.
        parser.utf8.decode(b'', final=True)
        if reply is None or parser.text.strip():
            return None, {'reason': 'malformed-reply'}
        return reply, None
    except TVCommandError as error:
        return None, {'reason': 'client-start-failed' if error.exit_status in (126, 127) else 'client-error'}
    except UserError as error:
        if connection_interrupted(error):
            raise
        return None, {'reason': 'timeout' if error.reason_code == 'operation-timeout' else 'client-error'}
    except ValueError:
        return None, {'reason': 'malformed-reply'}
    finally:
        if channel is not None:
            channel.close()


def capture(remote):
    replies, failures = [], {}
    for kind in READS:
        reply, failure = read(remote, kind)
        replies.append(reply)
        if failure:
            failures[kind] = failure
    return replies, failures
