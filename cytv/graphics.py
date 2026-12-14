"""Package graphics resolution from the TV's explicit UHD capability."""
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


def popup_resolution(selected, profile, info):
    # TODO(#1096): Remove this exception. Drop it before release if the
    # reporter cannot confirm full coverage on the test build (#1084).
    # Request the existing full-size pair. WAM can still constrain the viewport,
    # which HomeViewport fits. Never change Root or a System Updater baseline.
    if (selected == '1280x720' and profile.get('edition') == 'no-root'
            and not profile.get('connection')
            and info.get('modelName') == '32LQ631C0ZA'
            and info.get('sdkVersion') == '7.6.0'
            and info.get('firmwareVersion') == '04.60.92'):
        return '1920x1080'
    return selected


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
