"""Select Home graphics by UHD capability and, for Developer Mode windows, compositor mode."""
from .errors import TVRejected, UserError
from .transport import LunaReplyUnconfirmed


URI = 'com.webos.service.tv.systemproperty/getSystemInfo'
PROBE_OUTCOMES = ('verified', 'missing-field', 'invalid-format', 'service-rejected',
                  'no-response', 'request-failed')


def resolution(info):
    if isinstance(info, dict) and info.get('returnValue') is True:
        value = info.get('UHD')
        if value is True or type(value) is str and value == 'true':
            return '1920x1080'
        if value is False or type(value) is str and value == 'false':
            return '1280x720'
    raise ValueError('TV graphics capability could not be verified')


def compositor_resolution(selected, profile, remote, tv_info):
    """Use compositor pixels for Developer Mode windows. Keep Root and OTA baselines intact."""
    if selected != '1280x720' or profile.get('edition') != 'no-root' or profile.get('connection'):
        return selected
    from . import compositor_output
    output = compositor_output.probe(remote)
    tv_info['compositor_output'] = output
    return '1920x1080' if output == '1920x1080' else selected


def probe(remote, tv_info):
    """Read UHD once and keep only the classified outcome for diagnostic export."""
    selected = None
    try:
        reply = remote.luna(URI, {'keys': ['UHD']})
        if isinstance(reply, dict) and reply.get('returnValue') is True and 'UHD' not in reply:
            outcome = 'missing-field'
        else:
            selected = resolution(reply)
            outcome = 'verified'
    except TVRejected as error:
        outcome = 'invalid-format' if error.malformed_reply else 'service-rejected'
    except LunaReplyUnconfirmed as error:
        outcome = 'invalid-format' if error.received_output else 'no-response'
    except (ValueError, TypeError):
        outcome = 'invalid-format'
    except TimeoutError:
        outcome = 'no-response'
    except UserError as error:
        outcome = 'no-response' if error.reason_code == 'operation-timeout' else 'request-failed'
    except (OSError, RuntimeError):
        outcome = 'request-failed'
    except Exception:
        tv_info['graphics_probe'] = 'request-failed'
        raise
    tv_info['graphics_probe'] = outcome
    return selected
