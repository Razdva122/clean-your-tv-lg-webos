// Startup presentation is part of readiness, including bounded recovery.
'use strict';
const assert = require('node:assert/strict'),
  fs = require('node:fs'),
  vm = require('node:vm');
const turn = () => new Promise((resolve) => setImmediate(resolve));
function fixture(beforeRequest = () => Promise.resolve()) {
  const values = new Map([
      [
        'tvhome.theme.choice.v1',
        JSON.stringify({ id: 'builtin:alpine', title: 'Alpine' })
      ]
    ]),
    frames = [],
    timers = new Map(),
    state = {
      visual: 'builtin:classic',
      presented: [],
      loads: [],
      disposed: 0
    };
  let serial = 0;
  const ctx = {
    Promise,
    Date,
    CustomEvent: function (type) {
      this.type = type;
    },
    document: { dispatchEvent() {} },
    requestAnimationFrame: (fn) => frames.push(fn),
    setTimeout: (fn, delay) => {
      timers.set(++serial, { fn, delay });
      return serial;
    },
    clearTimeout: (id) => timers.delete(id),
    localStorage: {
      getItem: (key) => (values.has(key) ? values.get(key) : null),
      setItem: (key, value) => values.set(key, value),
      removeItem: (key) => values.delete(key)
    },
    ThemeRuntime: {
      reset: () => (state.visual = 'builtin:classic'),
      apply: (input) => (state.visual = input.manifest.id)
    },
    ThemeData: {
      request: async (url) => {
        await beforeRequest(url);
        return url === 'appinfo.json'
          ? { themeEngineVersion: '1.6.0' }
          : {
              schemaVersion: 1,
              themes: [
                {
                  id: 'builtin:alpine',
                  title: 'Alpine',
                  version: '1.0.0',
                  url: 'themes/alpine/cytv-theme.json',
                  digest: 'b'.repeat(64)
                }
              ]
            };
      },
      decode: JSON.stringify,
      load: async (entry) => {
        state.loads.push(entry.id);
        if (state.failNextLoad) {
          state.failNextLoad = false;
          throw Error('temporary bundled asset read failure');
        }
        return { digest: 'b'.repeat(64) };
      },
      prepare: () =>
        new Promise((resolve) => {
          state.release = () =>
            resolve({
              manifest: { id: 'builtin:alpine', title: 'Alpine' },
              assetHandles: {}
            });
        }),
      dispose() {
        state.disposed++;
      }
    }
  };
  vm.runInNewContext(fs.readFileSync('launcher/theme-manager.js', 'utf8'), ctx);
  return {
    m: ctx.ThemeManager,
    state,
    values,
    frames,
    timers,
    present: () => state.presented.push(state.visual),
    async paint() {
      while (frames.length) {
        frames.shift()();
        await turn();
      }
    }
  };
}
(async () => {
  const requests = [];
  let releaseMetadata;
  const metadata = new Promise((resolve) => (releaseMetadata = resolve));
  const early = fixture((url) => {
    requests.push(url);
    return metadata;
  });
  const preload = early.m.preloadBundledAppearance();
  await turn();
  assert.deepEqual(requests, ['appinfo.json', 'builtin-themes.json']);
  assert(!early.values.has(early.m.trialKey));
  assert.deepEqual(early.state.presented, []);
  releaseMetadata();
  await preload;
  await turn();
  assert.deepEqual(early.state.loads, ['builtin:alpine']);
  assert.equal(
    typeof early.state.release,
    'function',
    'decode while the profile is pending'
  );
  early.state.release();
  await turn();
  assert.deepEqual(early.state.presented, []);
  assert.equal(early.state.visual, 'builtin:classic');
  assert(!early.values.has(early.m.trialKey));
  const afterProfile = early.m.start(early.present);
  await turn();
  assert.equal(requests.length, 2, 'startup reuses the two early reads');
  assert.deepEqual(early.state.loads, ['builtin:alpine']);
  await early.paint();
  await afterProfile;
  assert.deepEqual(early.state.presented, ['builtin:alpine']);

  const replaced = fixture();
  await replaced.m.preloadBundledAppearance();
  await turn();
  replaced.state.release();
  await turn();
  replaced.values.delete(replaced.m.choiceKey);
  const replacedBoot = replaced.m.start(replaced.present);
  await turn();
  await replaced.paint();
  await replacedBoot;
  assert.deepEqual(replaced.state.presented, ['builtin:classic']);
  assert.equal(
    replaced.state.disposed,
    1,
    'release a decoded theme if restoration changed the choice'
  );

  const abandoned = fixture();
  await abandoned.m.preloadBundledAppearance();
  await turn();
  abandoned.m.abortBundledAppearance();
  abandoned.m.abortBundledAppearance();
  abandoned.state.release();
  await turn();
  assert.equal(abandoned.state.disposed, 1);
  assert.deepEqual(abandoned.state.presented, []);
  assert(!abandoned.values.has(abandoned.m.trialKey));

  const interrupted = fixture();
  interrupted.values.set(interrupted.m.trialKey, 'interrupted');
  await interrupted.m.preloadBundledAppearance();
  await turn();
  assert.deepEqual(interrupted.state.loads, []);
  assert.equal(interrupted.values.get(interrupted.m.trialKey), 'interrupted');

  const failedEarlyLoad = fixture();
  failedEarlyLoad.state.failNextLoad = true;
  await failedEarlyLoad.m.preloadBundledAppearance();
  await turn();
  const loadRetry = failedEarlyLoad.m.start(failedEarlyLoad.present);
  await turn();
  assert.deepEqual(failedEarlyLoad.state.loads, [
    'builtin:alpine',
    'builtin:alpine'
  ]);
  failedEarlyLoad.state.release();
  await turn();
  await failedEarlyLoad.paint();
  await loadRetry;
  assert.deepEqual(failedEarlyLoad.state.presented, ['builtin:alpine']);

  let rejectMetadata = true;
  const retry = fixture(async () => {
    if (rejectMetadata) throw Error('temporary local read failure');
  });
  await assert.rejects(retry.m.preloadBundledAppearance(), /temporary/);
  rejectMetadata = false;
  const retryBoot = retry.m.start(retry.present);
  await turn();
  retry.state.release();
  await turn();
  await retry.paint();
  await retryBoot;
  assert.deepEqual(retry.state.presented, ['builtin:alpine']);

  let f = fixture(),
    ready = false;
  const boot = f.m.start(f.present).then(() => (ready = true));
  await turn();
  assert.equal(ready, false);
  assert.equal(f.state.presented.length, 0);
  assert(f.values.has(f.m.trialKey));
  f.state.release();
  await turn();
  assert.deepEqual(
    f.state.presented,
    ['builtin:alpine'],
    'saved appearance must be applied before exposing Home'
  );
  assert.equal(ready, false, 'readiness must wait for presentation frames');
  assert(f.values.has(f.m.trialKey), 'boot marker survives until presentation');
  await f.paint();
  await boot;
  assert.equal(ready, true);
  assert(!f.values.has(f.m.trialKey));
  assert.equal(f.timers.size, 0);
  f = fixture();
  const timed = f.m.start(f.present);
  await turn();
  const deadline = Array.from(f.timers.values()).find((t) => t.delay === 8000);
  assert(deadline, 'startup has a bounded fallback');
  deadline.fn();
  await turn();
  await f.paint();
  await timed;
  assert.deepEqual(f.state.presented, ['builtin:classic']);
  assert.equal(f.m.current().id, 'builtin:classic');
  assert.match(f.m.current().notice, /timed out/i);
  assert(!f.values.has(f.m.trialKey));
  f.state.release();
  await turn();
  await f.paint();
  assert.equal(
    f.m.current().id,
    'builtin:classic',
    'late successful preparation cannot replace timeout fallback'
  );
  assert.deepEqual(f.state.presented, ['builtin:classic']);
  f = fixture();
  const cancelled = f.m.start(f.present);
  await turn();
  await f.m.cancel();
  f.state.release();
  await turn();
  await f.paint();
  await cancelled;
  assert.equal(f.m.current().id, 'builtin:classic');
  assert(
    !f.values.has(f.m.trialKey),
    'safe cancelled startup retires only its own boot marker after fallback presentation'
  );
  assert(
    f.values.has(f.m.choiceKey),
    'no-op cancellation does not discard the accepted saved choice'
  );
  f = fixture();
  let presentRelease;
  ready = false;
  const delayed = f.m
    .start(
      () =>
        new Promise((resolve) => {
          presentRelease = resolve;
        })
    )
    .then(() => (ready = true));
  await turn();
  f.state.release();
  await turn();
  await f.paint();
  assert.equal(
    ready,
    false,
    'theme readiness must wait for async appearance before counting painted frames'
  );
  assert(
    f.values.has(f.m.trialKey),
    'boot marker survives pending async appearance'
  );
  presentRelease();
  await turn();
  assert.equal(
    ready,
    false,
    'resolved appearance still requires presentation frames'
  );
  assert.equal(f.frames.length, 1);
  await f.paint();
  await delayed;
  f = fixture();
  const rejected = f.m.start(() =>
    Promise.reject(Error('presentation failed'))
  );
  await turn();
  f.state.release();
  await assert.rejects(rejected, /presentation failed/);
  assert(
    f.values.has(f.m.trialKey),
    'failed presentation cannot retire boot recovery marker'
  );
  console.log(
    'PASS theme startup presentation, first-frame marker/readiness ordering, bounded fallback and stale completion'
  );
})().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
