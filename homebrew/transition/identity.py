"""Rebind exact current identifiers in build inputs, never similarly named apps."""
import re

from cytv.package_identity import CURRENT_COMPONENTS

# LS2 registrations, activities and generated file-name stems. Historical
# release names with actual versions and arbitrary child IDs do not match.
_REFERENCES = {
    (app + suffix).encode(): (target + suffix).encode()
    for app, target in CURRENT_COMPONENTS.items()
    for suffix in ('', '-', '_', '.boot', '.inline', '.renewal', '.renewal.hourly',
                   '.screensaver', '.service', '.service.api.json', '.service.service',
                   '.service.service.json', '.service.recovery', '.recovery', '.recovery.json')
}
_ID = re.compile(rb'(?<![\w.-])(?:' + b'|'.join(map(re.escape, _REFERENCES)) + rb')(?![\w.-])')


def bind_current(data):
    return _ID.sub(lambda match: _REFERENCES[match[0]], data)
