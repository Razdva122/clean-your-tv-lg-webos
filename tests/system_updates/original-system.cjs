'use strict';
// Exercise both signing and publication verification on unsent local builds.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { sign, verify } = require('../../scripts/original-system.cjs');
const policy = require('../../system-updater/policy');
const keys = () =>
  require('node:crypto').generateKeyPairSync('rsa', { modulusLength: 2048 });
const update = keys(),
  bootstrap = keys();
const read = (name) => fs.readFileSync(path.join(process.argv[2], name));
const catalog = JSON.parse(read('original-bootstrap-manifest.json'));
const versions = require('../../release-versions.json');
const build = {
  versions,
  tag: 'v' + versions.release,
  original_engine: catalog.engine
};
const feeds = sign(
  catalog,
  update.privateKey,
  update.publicKey,
  bootstrap.privateKey,
  bootstrap.publicKey,
  []
);
build.original_ota = {};
for (const [variant, manifest] of Object.entries(catalog.releases)) {
  build.original_ota[variant] = {
    release: build.tag,
    components: manifest.components,
    feed_sha256: require('node:crypto')
      .createHash('sha256')
      .update(JSON.stringify(feeds['system-update-' + variant + '.json']))
      .digest('hex')
  };
}
const check = (override) =>
  verify(
    build,
    (n) =>
      override[n] ??
      (feeds[n] ? Buffer.from(JSON.stringify(feeds[n])) : read(n)),
    update.publicKey,
    bootstrap.publicKey,
    policy,
    catalog.releases.root.notes
  );
check({});
assert.throws(() =>
  check({
    'system-update-root.json': JSON.stringify(
      feeds['system-update-root-720p.json']
    )
  })
);
const component = catalog.releases.root.components.find(
  (c) => c.name === 'root-infrastructure'
);
assert.throws(() =>
  check({ [component.url.split('/').pop()]: Buffer.from('changed') })
);
assert.throws(() =>
  check({ 'system-bootstrap-v1.json': read('system-bootstrap-manifest.json') })
);

build.original_ota.root.feed_sha256 = 'f'.repeat(64);
assert.throws(() => check({}), /original-feed-mismatch/);
