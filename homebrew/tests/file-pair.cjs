'use strict';
// Run against the compiled click.cytv.helper from the private transition feed.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const app = path.join(process.argv[2], 'applications/click.cytv.helper');
const create = require(path.join(app, 'tv-enrollment'));
const missing = 'Service does not exist: com.webos.service.keymanager3.';
let prompts = 0;
let refuse = false;
require.cache[require.resolve(path.join(app, 'pair-local'))] = {
  exports: async () => {
    prompts++;
    if (refuse) throw Error('declined');
    return { key: 'fixture-' + prompts };
  }
};

function fixture() {
  const root = fs.mkdtempSync(
    path.join(fs.realpathSync(process.argv[2]), 'test-')
  );
  const dir = path.join(root, 'state');
  fs.mkdirSync(dir, { mode: 0o770 });
  let row, encrypt;
  const bus = {
    error: missing,
    call(uri, args, done) {
      const method = uri.split('/').pop();
      let reply = {};
      if (method === 'putKind') assert.equal(args.owner, 'click.cytv.helper');
      else if (method === 'find')
        reply.results = row ? [structuredClone(row)] : [];
      else if (method === 'put') {
        row = {
          ...structuredClone(args.objects[0]),
          _id: 'one',
          _rev: (row ? row._rev : 0) + 1
        };
        reply.results = [{ id: 'one', rev: row._rev }];
      } else if (bus.error) {
        reply = { returnValue: false, errorCode: -1, errorText: bus.error };
      } else if (method === 'begin') {
        encrypt = args.params.purpose[0] === 'encrypt';
        reply = { handle: '1', iv: Buffer.alloc(12).toString('base64') };
      } else if (method === 'finish') {
        // Model the reply sizes only. The platform owns actual encryption.
        const data = Buffer.from(args.data, 'base64');
        reply.output = (
          encrypt
            ? Buffer.concat([data, Buffer.alloc(16)])
            : data.subarray(0, -16)
        ).toString('base64');
      } else assert.equal(method, 'generateKey');
      done({ payload: { returnValue: true, ...reply } });
    }
  };
  return {
    bus,
    dir,
    file: path.join(dir, 'standalone-pair.json'),
    open: () => create(bus, root)
  };
}

(async () => {
  const f = fixture();
  const first = f.open();
  await first.perform('pairingProbe');
  assert.equal(prompts, 0);
  assert.equal(await first.savedKey(), null);
  assert.match((await first.perform('pairWithTV')).generation, /^I/);
  assert.equal(fs.statSync(f.file).mode & 0o7777, 0o600);
  assert.equal(await f.open().savedKey(), 'fixture-1');
  assert.ok(!fs.existsSync(path.join(f.dir, 'ssap-key.json')));
  refuse = true;
  await assert.rejects(f.open().perform('pairWithTV'), /declined/);
  refuse = false;
  assert.equal(await f.open().savedKey(), 'fixture-1');
  fs.writeFileSync(path.join(f.dir, 'blocked'), 'stop');
  assert.equal((await f.open().perform('pairWithTV')).generation, null);
  assert.equal(fs.readFileSync(path.join(f.dir, 'blocked'), 'utf8'), 'stop');
  assert.equal(await f.open().savedKey(), 'fixture-3');
  fs.chmodSync(f.file, 0o640);
  await assert.rejects(f.open().savedKey());
  await assert.rejects(f.open().perform('pairWithTV'));
  fs.chmodSync(f.file, 0o600);
  fs.linkSync(f.file, f.file + '.alias');
  await assert.rejects(f.open().savedKey());
  fs.unlinkSync(f.file + '.alias');
  const g = fixture();
  fs.symlinkSync(f.file, g.file);
  await assert.rejects(g.open().perform('pairWithTV'));
  const denied = fixture();
  denied.bus.error = 'Denied method call';
  await assert.rejects(denied.open().perform('pairWithTV'));
  assert.ok(!fs.existsSync(denied.file));
  assert.equal(prompts, 3);
  f.bus.error = null;
  await f.open().perform('pairWithTV');
  assert.equal(await f.open().savedKey(), 'fixture-4');
  assert.equal(JSON.parse(fs.readFileSync(f.file)).key, null);
  f.bus.error = missing;
  await assert.rejects(f.open().perform('pairWithTV'));
  await assert.rejects(f.open().savedKey());
  assert.equal(prompts, 4);
  const fresh = fixture();
  fresh.bus.error = null;
  await fresh.open().perform('pairWithTV');
  assert.equal(await fresh.open().savedKey(), 'fixture-5');
  assert.ok(!fs.existsSync(fresh.file));
  const cancelled = fixture();
  await assert.rejects(
    cancelled.open().perform('pairWithTV', () => false),
    /cancelled/
  );
  assert.equal(await cancelled.open().savedKey(), null);
  const unsafe = fixture();
  fs.chmodSync(unsafe.dir, 0o777);
  await assert.rejects(unsafe.open().perform('pairWithTV'));
  assert.ok(!fs.existsSync(unsafe.file));
  const changed = fixture();
  const window = changed.open();
  await window.perform('pairingProbe');
  changed.bus.error = null;
  await assert.rejects(
    window.perform('pairWithTV'),
    /storage-provider-changed/
  );
  assert.equal(prompts, 6);
  console.log('Standalone pairing storage passed');
})().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
