# Read an interrupted Root worker failure without recovery actions

Use this initial diagnostic for a `root-deploy` / `recovery_required` report
such as [#161](https://github.com/Razdva122/clean-your-tv-lg-webos/issues/161),
when the original worker error is missing. It is separate from
[cancellation admission](ROOT-READONLY-ADMISSION.md). Working Home+ or another
launcher is not confirmation of LG Home and does not satisfy cancellation gates.

## One bounded read through the owner's existing Root SSH shell

Ask the owner to use their already working Root SSH session. This command uses
the system Node runtime (Root requires Node 8+) and built-in read APIs only.
It creates no TV files, stages no code, calls no Luna service and executes no
retained installer/recovery module. It does not launch/change Home, alter root,
reboot, install, remove, resume or reconcile anything. Filesystem reads may
update access timestamps; product/recovery contents and permissions are not changed.

Paste the complete block inside that existing TV shell, including the final
`CYTV_DIAGNOSTIC` line. Do not change permissions or paths if it refuses.

```sh
env -u NODE_OPTIONS -u NODE_PATH /usr/bin/node <<'CYTV_DIAGNOSTIC'
(function () {
  'use strict';
  var fs = require('fs'), c = require('constants');
  var base = '/var/lib/clean-your-tv-installation', out = {schema: 1};
  function directory(p) {
    var s = fs.lstatSync(p);
    if (!s.isDirectory() || s.uid !== 0 || (s.mode & 18)) throw Error('unsafe');
  }
  function read(p, limit, tail) {
    for (var parent = p.slice(0, p.lastIndexOf('/')); parent; parent = parent.slice(0, parent.lastIndexOf('/'))) directory(parent);
    directory('/');
    var fd = fs.openSync(p, c.O_RDONLY | c.O_NOFOLLOW | c.O_NONBLOCK);
    try {
      var s = fs.fstatSync(fd);
      if (!s.isFile() || s.uid !== 0 || s.nlink !== 1 || (s.mode & 63) || s.size > limit) throw Error('unsafe');
      var size = tail ? Math.min(tail, s.size) : s.size;
      var b = Buffer.alloc(size), offset = 0;
      while (offset < size) {
        var n = fs.readSync(fd, b, offset, size - offset, s.size - size + offset);
        if (n <= 0) throw Error('short-read');
        offset += n;
      }
      var after = fs.fstatSync(fd), current = fs.lstatSync(p);
      if (!current.isFile() || current.dev !== s.dev || current.ino !== s.ino ||
          after.size !== s.size || after.mtime.getTime() !== s.mtime.getTime()) throw Error('changed');
      return b.toString('utf8');
    } finally { fs.closeSync(fd); }
  }
  try {
    if (process.getuid() !== 0) throw Error('root-required');
    var failure;
    try { failure = JSON.parse(read('/var/lib/clean-your-tv-root/recovery-failure.json', 4096)); }
    catch (e) { if (e.code !== 'ENOENT') throw e; failure = null; }
    out.recovery = failure === null ? 'missing' : {};
    var allowed = {
      phase: ['manifest','stock-home','status','register','startup-hook','publish'],
      reason: ['failed','negative-reply','invalid-reply','oversized-reply','oversized-client-output','client-exited','client-start-failed','timeout'],
      luna_reason: ['permission-denied','service-missing','method-missing']
    };
    if (failure) Object.keys(allowed).forEach(function (k) {
      if (allowed[k].indexOf(failure[k]) >= 0) out.recovery[k] = failure[k];
    });
    directory(base);
    var names = fs.readdirSync(base), matches = [];
    if (names.length > 512) throw Error('too-many-records');
    names.forEach(function (name) {
      var m = /^request-([a-f0-9]{32})[.]json$/.exec(name);
      if (!m) return;
      var r = JSON.parse(read(base + '/' + name, 65536));
      if (r.operation !== m[1]) throw Error('mismatched-record');
      if (r.action === 'install' && r.stage === 'root-deploy' && r.state === 'recovery_required') matches.push(m[1]);
    });
    out.operation = matches.length === 1 ? 'one-root-deploy-failure' : matches.length ? 'ambiguous' : 'not-found';
    if (matches.length === 1) {
      var text = read(base + '/request-' + matches[0] + '/worker.log', 16777216, 8192);
      out.worker = {exception: 'unknown', frames: [], child: 'unknown'};
      var children = [];
      out.recovery_binding = 'unverified';
      text.split('\n').forEach(function (line) {
        var e = /^(?:(?:subprocess|builtins)[.])?(ValueError|RuntimeError|CalledProcessError|OSError|PermissionError|FileNotFoundError|TypeError|KeyError):/.exec(line);
        if (e) out.worker.exception = e[1];
        // Parse only the complete fixed child command, never evaluate its repr.
        var child = /^subprocess[.]CalledProcessError: Command '\['(?:\/usr\/bin\/python3|\/var\/lib\/clean-your-tv-root\/python-launcher|\/var\/lib\/clean-your-tv-python\/4a71641c8d5536175e404a961624e8656eba30e97b5026f6bd7dc31e4bbeaaea\/bin\/python3[.]13)', '\/var\/lib\/clean-your-tv-root\/provision[.]py', '(apply|refresh|finalize|rollback)'\]' returned non-zero exit status ([1-9][0-9]{0,2})[.]$/.exec(line);
        if (e) children.push(child && Number(child[2]) <= 255 ? {program: 'provision', action: child[1], exit_status: Number(child[2])} : 'unknown');
        var f = /^\s*File "[^"\r\n]*\/(install_driver[.]py|install_device[.]py|deploy[.]py|provision[.]py)", line [0-9]+, in (_run|perform|deploy|install|command|finalize|main|run)$/.exec(line);
        if (f) { out.worker.frames.push(f[1] + ':' + f[2]); out.worker.frames = out.worker.frames.slice(-8); }
      });
      if (children.length === 1) out.worker.child = children[0];
    }
    out.status = 'read';
  } catch (_) { out = {schema: 1, status: 'unavailable-or-unsafe'}; }
  console.log(JSON.stringify(out));
}());
CYTV_DIAGNOSTIC
```

The output contains fixed categories and allowlisted traceback frame names. It
omits addresses, keys, passwords, commands, original UUIDs, paths, raw exception
messages and full logs. Ask for only this small JSON response, after owner review.
Do not ask for private profiles, snapshots or the entire worker log. If it says
`unavailable-or-unsafe`, stop and review privately; do not chmod, delete evidence,
guess another operation, run a retained helper or bypass the check.

## Interpretation and next step

`worker.child` classifies only one complete, allowlisted `CalledProcessError`
terminal for a fixed provisioning child in that selected worker's bounded tail.
Unknown, repeated, truncated or other commands remain `unknown`; no command or
exception text is exported or executed. This is an untrusted saved-log category,
not authenticated execution evidence. It can distinguish a reported finalize
child from a generic worker exception without collecting a raw command.

`recovery_binding: unverified` is deliberate, even when the child is `finalize`.
The legacy worker does not persist a matching per-operation attempt token in
this separate failure record. A matching phase or timestamps cannot create that
missing binding. Before using a cancellation path, the reviewed admission tool
must authenticate the original UUID, submission/candidate/snapshot, exact deploy
journal and provisioning snapshot/registrations together. Never infer that the
failure belongs to this operation from `phase=status/negative-reply` alone.

`recovery` reads a separate saved failure file. It is not cryptographically bound
to the selected worker here and may describe an older attempt. `ambiguous` never
selects the newest operation; `not-found`, unknown fields and missing files are
not successful recovery. A live writer can make the bounded snapshot refuse.

This diagnostic does not authenticate original candidate/package/snapshot bytes,
confirm process quiescence or inspect routing/LS2/activities. It is **not an
admission proof**, a cancellation authorization, evidence of preserved root or
firmware support. Even a `stock-home/service-missing` result only identifies a
possible next investigation; it does not admit the #133/#143 cancellation path.

After reviewing the result, prepare the exact reviewed-source admission procedure
for that operation with the owner. If third-party Home routing is active, retain
the existing refusal and investigate it separately; do not disable Home+ or write
Settings merely to satisfy admission. No Restore, Uninstall, reinstall, firmware
update, re-root or journal editing is requested by this diagnostic.

The procedure is source documentation, not a new installer command or package.
No TV has been contacted or recovered by its local fixture tests. Any later
installation/recovery report still requires the owner's approved text/destination.

## Original-operation bootstrap and path selection

For #240, #216 and the Windows Root follow-up in #200, use the internal host
entry only after agreeing a bounded read with that particular owner. This is
review material, not permission to connect or to repeat installation:

```sh
python3 scripts/root-passive-inspection.py --operation ORIGINAL_UUID
```

Resolve `ORIGINAL_UUID` locally under the original installer account using the
[local lookup](ROOT-READONLY-ADMISSION.md#prepare-locally-without-a-tv-connection).
Exactly one saved Root install must match. Never post a profile, address, UUID or
key. No `--host` override, replacement profile or latest-stage selection exists.
The original local cytv host pin is mandatory. If separately agreed, add
`--interactive-auth` for hidden local password/key-passphrase entry; echoed input,
new host trust and automatic agent reconnect are refused. Nothing is staged
before or after authentication. EOF, cancellation, timeout and partial SSH auth
stop the invocation without changing pending/trust/profile bytes.

The trusted host Node program reads the exact UUID's request, submission,
root/updater manifests, pinned worker driver bytes and bounded worker-log tail.
It compares UUID/action, candidate and worker-manifest hashes; this is internal
consistency, not authentication of every original package or an admission proof.
It never scans other operations or `/tmp`. For a failed `root-updater` step
it also checks the product lease and unchanged Home flag. The saved exception
type and a recognized check in the worker traceback are separate observations.
A blocked request or an unknown candidate layout cannot supply a worker diagnosis.

For a desktop Home migration, the worker can rebuild its Root rollback copy
after deployment. At a failed Updater step, the reader checks the original
Root manifest retained by deploy against the submission's staging digest
and uses that digest to check the original candidate. The worker manifest
must keep the same package name, file list and support digests. Only the IPK,
release descriptor and checksums can have different digests. This check
does not authenticate the rebuilt package or admit it for continuation.

The global Updater bootstrap journal may belong to another attempt.
If it retains an acceptance at `accepted-updater`, the reader compares
`installed-terminal.json` with that event and checks both files again.
The export records only the comparison. A match links the two events to
one another. It cannot bind the journal to the failed operation or establish
registration, current installation or eligibility for recovery.

Python path selection reads binding/launcher/inventory/executable as data in the
normal Root, Root Updater and System Updater order. Only exact archive paths
retained in the matching original local pending record may extend that list.
Symlinks, hardlinks, unsafe owners/modes, malformed/oversized/short/replaced files,
incomplete bindings and digest mismatches refuse. Private launcher bytes, pinned
archive identity, inventory digest and executable hash/mode must match. It does
not execute Python, a shell launcher, retained code or a worker, call Luna,
acquire a device lease, create files or change permissions. Reads may update
access times. The snapshot does not prove process quiescence or rule out a live
writer after the read.

Only fixed JSON categories are exported:

| Field | Meaning |
| --- | --- |
| `status: read` | Bounded exact-operation reads and internal comparisons completed |
| `missing`, `unsafe`, `inconsistent`, `unavailable` | Stop; preserve all evidence and review privately |
| `operation: consistent-not-admission` | Request/submission/snapshot identities agree; no cancellation authority |
| `worker: exception-recorded` / `unclassified` | A complete allowlisted exception line was present / no such classification; no raw text |
| `python: system-default-unverified` | No retained private binding was selected; system Python is neither executed nor verified |
| `python: private-bytes-match-unexecuted` | Selected pinned private bytes agree; interpreter/ELF-loader execution remains untested |

Current Root install status at host stage `coordinator-submitted` uses this same
passive read and returns recovery-required with resume disabled. It does not
stage another coordinator, execute retained binding helpers, finish the host
pending record or repeat a worker after SSH exit 127. Successful normal installs
continue through their original foreground path; this is no recovery shortcut.
Other maintenance states keep existing guards. Alongside `product.passive`,
the report can include `product.failure.exception_type` and
`product.updater_failure` for the [failed Root Updater step](INSTALLER-DIAGNOSTICS.md#passive-root-submission-status-next-cycle).
Do not ask owners to rerun status just to collect them.

Any refusal stops. Do not chmod, patch journals, replace runtime, guess another
path, replay status through an older installer or infer no Home effects. Neither
this summary nor a successful manual Python invocation establishes the original
deployment cause, supported routing, cancellation, preserved root or installation
success. #133's separately pinned admission handoff and #161's foreign-Home
refusal remain unchanged. A later executable probe or recovery needs a separate
reviewed scope and owner agreement.
