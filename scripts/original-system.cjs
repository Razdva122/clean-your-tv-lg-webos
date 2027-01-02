'use strict';
// This code only handles the original desktop channel. The clean release
// checkout retains a separate copy of the trusted policy before rebinding.
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const equal = require('node:util').isDeepStrictEqual;
const engine = require('../system-updater/engine-policy');
const variants = ['root', 'root-720p', 'no-root', 'no-root-720p'];

function sign(catalog, key, publicKey, bootstrapKey, bootstrapPublic, chain) {
  const policy = require('../system-updater/policy');
  engine.validate(catalog, 1);
  const feeds = {};
  for (const variant of variants) {
    const m = catalog.releases[variant];
    policy.validate(m, 1);
    policy.graphics(m, variant.endsWith('-720p') ? '1280x720' : '1920x1080');
    const raw = Buffer.from(JSON.stringify(m, null, 2) + '\n');
    const envelope = {
      payload: raw.toString('base64'),
      signature: crypto.sign('RSA-SHA256', raw, key).toString('base64')
    };
    policy.verify(envelope, publicKey, 1);
    feeds['system-update-' + variant + '.json'] = envelope;
  }
  feeds['system-bootstrap-v1.json'] =
    require('./sign-release-feeds.cjs').signBootstrap(
      catalog,
      catalog.releases,
      bootstrapKey,
      bootstrapPublic,
      chain,
      1
    );
  return feeds;
}

function verify(build, load, key, bootstrapKey, policy, notes) {
  const catalog = engine.verify(
    JSON.parse(load('system-bootstrap-v1.json')),
    bootstrapKey,
    1
  );
  if (
    !equal(catalog, JSON.parse(load('original-bootstrap-manifest.json'))) ||
    !equal(catalog.engine, build.original_engine)
  )
    throw Error('original-catalog-mismatch');
  function check(item) {
    const raw = load(item.url.split('/').pop());
    if (
      raw.length !== item.size ||
      crypto.createHash('sha256').update(raw).digest('hex') !== item.sha256
    )
      throw Error('original-component-mismatch');
  }
  if (
    !equal(Object.keys(build.original_ota || {}).sort(), [...variants].sort())
  )
    throw Error('missing-original-version-record');
  check(catalog.engine);
  for (const variant of variants) {
    const raw = load('system-update-' + variant + '.json');
    const m = policy.verify(JSON.parse(raw), key, 1);
    if (
      !equal(build.original_ota[variant], {
        release: build.tag,
        components: m.components,
        feed_sha256: crypto.createHash('sha256').update(raw).digest('hex')
      }) ||
      !equal(m, catalog.releases[variant]) ||
      m.release !== build.tag ||
      m.notes !== notes ||
      m.edition !== variant.replace(/-720p$/, '')
    )
      throw Error('original-feed-mismatch');
    policy.graphics(m, variant.endsWith('-720p') ? '1280x720' : '1920x1080');
    for (const item of m.components) {
      const field =
        { 'root-infrastructure': 'root', 'root-updater': 'updater' }[
          item.name
        ] || item.name;
      if (item.version !== build.versions[field])
        throw Error('original-version-mismatch');
      check(item);
    }
  }
}

module.exports = { sign, verify };
if (require.main === module) {
  const [source, output] = process.argv.slice(2);
  const key = process.env.UPDATE_SIGNING_PRIVATE_KEY;
  const feeds = sign(
    JSON.parse(fs.readFileSync(source)),
    key,
    fs.readFileSync('updater-service/release-public.pem'),
    process.env.BOOTSTRAP_SIGNING_PRIVATE_KEY || key,
    fs.readFileSync('system-updater/bootstrap-public.pem'),
    JSON.parse(process.env.BOOTSTRAP_SIGNING_KEY_CHAIN || '[]')
  );
  for (const [name, feed] of Object.entries(feeds))
    fs.writeFileSync(
      path.join(output, name),
      JSON.stringify(feed, null, 2) + '\n',
      { flag: 'wx' }
    );
}
