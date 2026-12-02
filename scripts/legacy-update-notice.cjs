'use strict';

const { createHash } = require('node:crypto');
const { execFileSync } = require('node:child_process');
const path = require('node:path');
const { isDeepStrictEqual } = require('node:util');
const rootPolicy = require('../root-edition/updater/fetch');
const homePolicy = require('../updater-service/policy');
const systemPolicy = require('../system-updater/policy');

// The last pre-Ribbon release has valid packages even for clients that miss a release.
const sourceTag = 'v1.31.1';
const notes =
  'To get Ribbon Home, update Clean Your TV with cytv on your computer.\n\n' +
  'Чтобы получить Ribbon Home, обновите Clean Your TV через cytv на компьютере.';
const rootNotes =
  'To get Ribbon Home, choose **Update Root from this computer** in cytv. An update from this TV screen installs the older compatible Root Home.\n\n' +
  'Чтобы получить Ribbon Home, выберите **Обновить Root с этого компьютера** в cytv. Обновление с этого экрана ТВ установит предыдущую совместимую версию Root Home.';

function requiresLegacyNotices(system) {
  return Object.values(system || {}).some(
    (manifest) => manifest.supervisor === 3
  );
}

function readPublishedAsset(tag, name) {
  return execFileSync(
    'gh',
    [
      'release',
      'download',
      tag,
      '--repo',
      'Razdva122/clean-your-tv-lg-webos',
      '--pattern',
      name,
      '--output',
      '-'
    ],
    { maxBuffer: 64 * 1024 * 1024, stdio: ['ignore', 'pipe', 'pipe'] }
  );
}

function legacyNoticeDescriptors(readAsset, key) {
  const descriptors = {};
  for (const suffix of ['', '-720p']) {
    const graphics = suffix ? '1280x720' : '1920x1080';
    for (const edition of ['root', 'no-root']) {
      const feed = 'system-update-' + edition + suffix + '.json';
      const source = systemPolicy.verify(
        JSON.parse(readAsset(sourceTag, feed)),
        key,
        1
      );
      const root = edition === 'root';
      if (
        source.release !== sourceTag ||
        source.edition !== edition ||
        source.supervisor !== 2
      )
        throw Error('legacy-update-notice-source-mismatch');

      const launcher = source.components.find(
        (c) => c.name === (root ? 'root' : 'home')
      );
      const { url, sha256, size, version } = launcher;
      const common = {
        schema: 1,
        release: sourceTag,
        url,
        sha256,
        notes: root ? rootNotes : notes
      };
      const descriptor = root
        ? rootPolicy.graphics(
            rootPolicy.validate({
              ...common,
              edition,
              application: launcher.application,
              version,
              runtime: 1,
              updater: source.supervisor,
              profile: 1,
              size
            }),
            graphics
          )
        : homePolicy.graphics(
            {
              ...common,
              home: version,
              helper: source.components.find((c) => c.name === 'helper').version
            },
            graphics
          );
      const raw = readAsset(sourceTag, path.basename(new URL(url).pathname));
      if (
        raw.length !== size ||
        createHash('sha256').update(raw).digest('hex') !== sha256
      )
        throw Error('legacy-update-notice-package-mismatch');
      descriptors[(root ? 'root-update' : 'update') + suffix + '.json'] =
        descriptor;
    }
  }
  return descriptors;
}

function verifyLegacyNoticeFeeds(feeds, readAsset, key) {
  const descriptors = legacyNoticeDescriptors(readAsset, key);
  for (const [file, expected] of Object.entries(descriptors)) {
    const feed = feeds[file];
    if (!feed || Object.keys(feed).sort().join() !== 'payload,signature')
      throw Error('legacy-update-notice-envelope-mismatch');
    const policy = file.startsWith('root-') ? rootPolicy : homePolicy;
    if (!isDeepStrictEqual(policy.verify(feed, key), expected))
      throw Error('legacy-update-notice-descriptor-mismatch');
  }
}

module.exports = {
  legacyNoticeDescriptors,
  readPublishedAsset,
  requiresLegacyNotices,
  verifyLegacyNoticeFeeds
};
