"""Explicit clean transition from an eligible ordinary No-root installation."""

import hashlib
import json
import shlex

from . import package, prompts
from .errors import UserError
from .operations import require_root_reinstall_cleanup


def select_source(installer, write, ask, *, non_interactive):
    source = installer.single_tile_source()
    if not source:
        return True
    if 'maintenance' in source:
        from .single_tile_maintenance import run
        if non_interactive or not prompts.confirm('Update or repair the installed tile?', ask, write, default=False):
            return False
        run(installer, source)
        write('The Clean Your TV tile is ready to open.')
        return 'maintained'

    # A's built-in snapshot excludes browser media and service/pairing state.
    # The existing complete-removal path is a separate owner choice. It cannot
    # confer approval to start the new install, even after verified removal.
    write('A clean installation removes your CYTV layout, themes, personal wallpapers, preferences and TV pairing. Returning to the previous version requires uninstalling and installing that version again.')
    if non_interactive or not prompts.confirm('Remove this No-root installation to switch to one tile?', ask, write, default=False):
        return False
    installer.select_graphics()
    installer.preflight(install=True, defer_helper=True)
    if installer.single_tile_source() != source:
        raise UserError('The Clean Your TV installation changed.',
                        reason_code='pending-operation')
    result = installer.uninstall_project()
    require_root_reinstall_cleanup(result)
    installer.tv_info['previous_no_root_removed'] = True
    write('The previous No-root installation was removed.')
    installer.require_fresh_single_tile()
    return prompts.confirm('Install Clean Your TV with one tile now?', ask, write, default=False)


def read_app_file(installer, app, name, *, inventory=False):
    """Read fixed SDK metadata, the transport marker or the installed Home catalog."""
    from .operations import BASE
    from .operations import HOME, HELPER
    from . import previous_no_root
    marker = ((app, name) == (HOME, 'apps.js')
              or (not inventory and (app, name) == (previous_no_root.HOME, 'apps.js')))
    if inventory and not marker:
        raise ValueError('Inventory must come from the installed Home')
    from .package_identity import HOME_OVERLAY
    if not marker and (app not in (HOME, HELPER, package.TILE_APP, HOME_OVERLAY) or name != 'appinfo.json'):
        raise ValueError('Unexpected application file')
    path = BASE + '/applications/' + app + '/' + name
    script = r"""
var fs=require('fs'),p=require('path'),c=require('constants');
var file=process.argv[1],catalog=p.basename(file)==='apps.js',marker=catalog&&process.argv[2]!=='inventory',limit=catalog?16*1024*1024+128:65536;
for(var parent=p.dirname(file);;parent=p.dirname(parent)){
  if(!fs.lstatSync(parent).isDirectory())throw Error('indirect directory');
  if(parent===p.dirname(parent))break;
}
var opened=fs.openSync(file,c.O_RDONLY|c.O_NOFOLLOW|c.O_NONBLOCK);
try {
  var s=fs.fstatSync(opened);
  if(!s.isFile()||s.nlink!==1||s.size>limit)throw Error('invalid metadata');
  var size=marker?Math.min(128,s.size):s.size,bytes=new Buffer(size),offset=0;
  while(offset<size){var n=fs.readSync(opened,bytes,offset,size-offset,s.size-size+offset);if(!n)throw Error('changed metadata');offset+=n;}
  var now=fs.lstatSync(file);
  if(now.ino!==s.ino||now.dev!==s.dev||now.size!==s.size)throw Error('changed entry');
  if(marker){
    var match=/\nwindow\.CYTVNoRootConnection = "(developer-mode|root-ssh)";\n$/.exec(bytes.toString('utf8'));
    process.stdout.write(match?match[1]:'unknown');
  } else if(catalog){
    var start=Number(process.argv[3]),end=Math.min(start+4*1024*1024,size);
    var digest=require('crypto').createHash('sha256').update(bytes).digest('hex');
    process.stdout.write(size+' '+digest+'\n');
    process.stdout.write(bytes.slice(start,end));
  } else process.stdout.write(bytes);
} finally {fs.closeSync(opened);}
"""
    command = '/usr/bin/node -e ' + shlex.quote(script) + ' ' + shlex.quote(path)
    if not inventory:
        return installer.remote.run(command)
    # Packaged apps.js uses ASCII JSON. Keep each response comfortably
    # below SSH's 8 MiB limit and reject mixed snapshots or a missing tail.
    parts, offset, expected = [], 0, None
    while True:
        reply = installer.remote.run(command + ' inventory ' + str(offset))
        header, _, chunk = reply.partition('\n')
        length, _, digest = header.partition(' ')
        if (not length.isascii() or not length.isdecimal() or len(length) > 8
                or not 0 < int(length) <= package.MAX_INVENTORY_BYTES + 128
                or (expected is not None and header != expected) or not chunk.isascii()
                or len(chunk) != min(4 * 1024 * 1024, int(length) - offset)):
            raise UserError('The TV package result could not be verified.', reason_code='version-mismatch')
        expected = header
        parts.append(chunk)
        offset += len(chunk)
        if offset == int(length):
            result = ''.join(parts)
            if hashlib.sha256(result.encode('ascii')).hexdigest() != digest:
                raise UserError('The TV package result could not be verified.', reason_code='version-mismatch')
            return result


def _migration_identity(installer, app, catalog):
    """Only a unique, complete Developer Mode record can replace getAppInfo."""
    from .no_root_cleanup import _developer_app_status
    from .operations import BASE
    from .package_identity import HOME, HELPER, HOME_OVERLAY
    from .single_tile_maintenance import version

    if (installer.profile['edition'] != 'no-root'
            or installer.profile.get('connection', 'developer-mode') != 'developer-mode'
            or app not in (HOME, HELPER, HOME_OVERLAY)):
        return 'invalid', None
    rows = [row for row in catalog if row['id'] == app]
    if len(rows) != 1:
        return 'incomplete', None
    row = rows[0]
    folder = BASE + '/applications/' + app
    if (row.get('appId', app) != app or
            ('folderPath' in row and row['folderPath'] not in (folder, folder + '/'))):
        return 'location', None
    if 'version' in row:
        try:
            version(row['version'])
        except UserError:
            return 'invalid', None
    if 'folderPath' not in row or 'version' not in row:
        # Some SDKs only return a summary. Never infer the path from the ID.
        return _developer_app_status(installer, app), row.get('version')
    return 'verified', row['version']


def app_metadata(installer, app, *, migration_catalog=None):
    from .no_root_cleanup import _exact_developer_app
    expected_version = None
    if migration_catalog is not None:
        status, expected_version = _migration_identity(installer, app, migration_catalog)
        verified = status == 'verified'
    else:
        verified = _exact_developer_app(installer, app)
    if verified:
        info = json.loads(read_app_file(installer, app, 'appinfo.json'))
        if (isinstance(info, dict) and info.get('id') == app
                and (expected_version is None or info.get('version') == expected_version)):
            return info
        status = 'manifest'
    if migration_catalog is not None:
        from .package_identity import HOME, HOME_OVERLAY
        if app == HOME_OVERLAY:
            raise UserError('The TV package result could not be verified.', reason_code=f'migration-overlay-{status}')
        component = 'home' if app == HOME else 'helper'
        raise UserError('Could not verify the installed Home and Helper pair. Keep both apps installed.',
                        reason_code=f'migration-{component}-{status}')
    raise UserError('The TV package result could not be verified.', reason_code='cleanup-check-failed')


def installed_role(installer, *, require_tile_protocol=False):
    info = app_metadata(installer, package.TILE_APP)
    if require_tile_protocol and (type(info.get('cytvTileProtocol')) is not int or info['cytvTileProtocol'] != 1):
        raise UserError('Use the installer for the installed Clean Your TV version.',
                        reason_code='unsupported-operation')
    if info.get('type') == 'web' and 'cytvTileEdition' not in info:
        return 'homebrew'
    if info.get('type') == 'web' and info.get('cytvTileProtocol') == 1 and info.get('cytvTileEdition') in ('root', 'no-root'):
        return info['cytvTileEdition']
    raise UserError('The TV package result could not be verified.', reason_code='cleanup-check-failed')
