"""Trusted SSH Stop adapter; never require retained installed TV source."""
from .tv_sources import node_adapter

PROGRAM = node_adapter('state-permissions', r"""
var state = '/media/developer/apps/usr/palm/applications/com.local.nativehome/state';
var fs = require('fs'), directory = fs.lstatSync(state);
function stop() {
    contract.requestStop(state, {expectedDirectory: directory});
    process.stdout.write('CYTV_HELPER_STOP_REQUESTED');
}
try {
    stop();
} catch (error) {
    // When the controller observes our Stop generation it also retains blocked.
    // Its atomic link/unlink briefly exposes two links. Retry the full contract
    // only once, on the same directory, after that latch has settled.
    var events = error.contractEvents, event = events && events.length === 1 && events[0];
    if (!event || event.component !== 'storage' || event.operation !== 'stop' ||
        event.phase !== 'read' || event.field !== 'blocked' ||
        event.expected !== 'single-regular-file') throw error;
    setTimeout(function() {
        try {
            var latch = fs.lstatSync(state + '/blocked');
            if (!latch.isFile() || latch.nlink !== 1) throw error;
            stop();
        } catch (failure) {
            // The synchronous adapter's catch cannot observe a timer callback.
            var safe = load('./contract-events').safeEvents(failure.contractEvents || []);
            process.stdout.write(JSON.stringify({schema:1, error:'contract-error', events:safe}));
            process.exit(1);
        }
    }, 50);
}
""")

INSTALL_PROGRAM = node_adapter('state-permissions', r"""
process.stdout.write(contract.requestStop(
    '/media/developer/apps/usr/palm/applications/com.local.nativehome/state', {forInstall:true}));
""")
