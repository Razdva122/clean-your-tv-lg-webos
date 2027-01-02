#!/usr/bin/env node
'use strict';
// Normal publication delegates signing to the protected GitHub environment.
const fs = require('node:fs'),
  os = require('node:os'),
  path = require('node:path'),
  crypto = require('node:crypto');
const { execFileSync } = require('node:child_process');
const policy = require('../root-edition/updater/fetch'),
  homePolicy = require('../updater-service/policy'),
  systemPolicy = require('../system-updater/policy');
const {
  readPublishedAsset,
  requiresLegacyNotices,
  verifyLegacyNoticeFeeds
} = require('./legacy-update-notice.cjs');
// v1.5.4 is the immutable last published release before dual graphics packaging.
function verifyGraphicsInventory(build) {
  const required = systemPolicy.compare(build.tag.slice(1), '1.5.4') > 0;
  if (!required && !Object.prototype.hasOwnProperty.call(build, 'graphics'))
    return false;
  const expected = {
    '1920x1080': { launcher: 'launcher.ipk', root: 'root' },
    '1280x720': { launcher: 'launcher-720p.ipk', root: 'root-720p' }
  };
  if (!require('node:util').isDeepStrictEqual(build.graphics, expected))
    throw Error('release-graphics-inventory-required');
  if (!Object.prototype.hasOwnProperty.call(build, 'no_root_ota_720p'))
    throw Error('home-hd-lineage-required');
  return true;
}
function verifyHdHomeInventory(build, assets) {
  const present = assets.some((a) => a.name === 'update-720p.json'),
    prior = assets.some((a) => a.name === 'previous-update-720p.json'),
    record = build.no_root_ota_720p;
  if (present !== prior || present !== (record !== null))
    throw Error('home-hd-lineage-assets-mismatch');
  if (record === null) return false;
  if (
    !record ||
    record.version !== build.versions.home ||
    record.helper !== build.versions.helper ||
    !['sha256', 'previous_sha256', 'feed_sha256'].every((k) =>
      /^[a-f0-9]{64}$/.test(record[k] || '')
    ) ||
    homePolicy.compare(record.previous_version, record.version) >= 0
  )
    throw Error('home-hd-lineage-metadata-mismatch');
  return true;
}
function verifyRootRelease(
  feed,
  build,
  bytes,
  key = fs.readFileSync(
    path.join(__dirname, '../updater-service/release-public.pem')
  ),
  graphics = '1920x1080'
) {
  if (!build.versions || typeof build.versions.root !== 'string')
    throw Error('release-root-version-missing');
  const candidate = policy.verify(feed, key);
  if (
    path.basename(new URL(candidate.url).pathname) !==
    'com.cleanyourtv.root.preview_' +
      candidate.version +
      (graphics === '1280x720' ? '_720p' : '') +
      '_all.ipk'
  )
    throw Error('root-graphics-mismatch');
  if (candidate.version !== build.versions.root)
    throw Error(
      'stale-root-feed: signed ' +
        candidate.version +
        ', release ' +
        build.versions.root
    );
  if (
    bytes.length !== candidate.size ||
    crypto.createHash('sha256').update(bytes).digest('hex') !== candidate.sha256
  )
    throw Error('root-package-mismatch');
  return candidate;
}
function verifyHomeRelease(
  feed,
  build,
  bytes,
  key = fs.readFileSync(
    path.join(__dirname, '../updater-service/release-public.pem')
  ),
  graphics = '1920x1080'
) {
  if (
    !build.versions ||
    typeof build.versions.home !== 'string' ||
    typeof build.versions.helper !== 'string'
  )
    throw Error('release-home-version-missing');
  const candidate = homePolicy.verify(feed, key);
  if (
    path.basename(new URL(candidate.url).pathname) !==
    'com.gathin.tvhome_' +
      candidate.home +
      (graphics === '1280x720' ? '_720p' : '') +
      '_all.ipk'
  )
    throw Error('home-graphics-mismatch');
  if (candidate.home !== build.versions.home)
    throw Error(
      'stale-home-feed: signed ' +
        candidate.home +
        ', release ' +
        build.versions.home
    );
  if (candidate.helper !== build.versions.helper)
    throw Error('helper-feed-mismatch');
  if (
    crypto.createHash('sha256').update(bytes).digest('hex') !== candidate.sha256
  )
    throw Error('home-package-mismatch');
  const prior = homePolicy.verify(feed.previous, key);
  if (
    path.basename(new URL(prior.url).pathname) !==
    'com.gathin.tvhome_' +
      prior.home +
      (graphics === '1280x720' ? '_720p' : '') +
      '_all.ipk'
  )
    throw Error('home-graphics-mismatch');
  if (
    prior.helper !== candidate.helper ||
    homePolicy.compare(prior.home, candidate.home) >= 0
  )
    throw Error('incompatible-home-rollback');
  return candidate;
}
function verifySystemRelease(
  feed,
  build,
  assets,
  key = fs.readFileSync(
    path.join(__dirname, '../updater-service/release-public.pem')
  ),
  graphics = '1920x1080'
) {
  const manifest = systemPolicy.verify(
    feed,
    key,
    build.product_schema === 2 ? 2 : 1
  );
  if (
    manifest.edition === 'root' &&
    systemPolicy.compare(manifest.release.slice(1), '1.4.1') >= 0 &&
    manifest.minimumSupervisorVersion !==
      { 1: '1.1.1', 2: '1.2.10', 3: '1.2.12', 4: '1.2.13' }[manifest.supervisor]
  )
    throw Error('root-minimum-supervisor-required');
  if (
    manifest.edition === 'no-root' &&
    [2, 3, 4].includes(manifest.supervisor) &&
    manifest.minimumSupervisorVersion !==
      { 2: '1.2.11', 3: '1.2.12', 4: '1.2.13' }[manifest.supervisor]
  )
    throw Error('no-root-minimum-supervisor-required');
  if (manifest.release !== build.tag)
    throw Error('system-release-tag-mismatch');
  for (const item of manifest.components) {
    const version =
      build.versions[
        {
          'root-infrastructure': 'root',
          'root-updater': 'updater',
          overlay: 'home'
        }[item.name] || item.name
      ];
    if (typeof version !== 'string' || item.version !== version)
      throw Error('system-release-version-mismatch');
    const filename = path.basename(new URL(item.url).pathname),
      raw = assets[filename];
    if (['root', 'home', 'overlay'].includes(item.name)) {
      const suffix = graphics === '1280x720' ? '_720p_all.ipk' : '_all.ipk';
      if (
        !['1280x720', '1920x1080'].includes(graphics) ||
        filename !== item.application + '_' + item.version + suffix
      )
        throw Error('system-graphics-mismatch');
    }
    if (
      !raw ||
      raw.length !== item.size ||
      crypto.createHash('sha256').update(raw).digest('hex') !== item.sha256
    )
      throw Error('system-release-package-mismatch');
  }
  return manifest;
}
function verifyHomebrewApproval(build, committed) {
  if (!require('node:util').isDeepStrictEqual(build.homebrew, committed))
    throw Error('homebrew-source-approval-mismatch');
}
function verifyHomebrewSource(build, provider) {
  if (!/^[a-f0-9]{40}$/.test(build.source_commit || ''))
    throw Error('homebrew-source-commit-missing');
  const source = JSON.parse(
    provider([
      'api',
      'repos/Razdva122/clean-your-tv-lg-webos/contents/homebrew/release.json?ref=' +
        build.source_commit
    ])
  );
  verifyHomebrewApproval(
    build,
    JSON.parse(Buffer.from(source.content, 'base64').toString('utf8'))
  );
}
function verifyHomebrewRelease(folder, build) {
  const file = path.join(folder, 'homebrew-manifest.json');
  if (!build.homebrew) {
    if (fs.existsSync(file)) throw Error('unaccepted-homebrew-asset');
    return null;
  }
  const manifest = JSON.parse(fs.readFileSync(file));
  const match =
    /^https:\/\/github\.com\/Razdva122\/clean-your-tv-lg-webos\/releases\/download\/(v\d{1,4}\.\d{1,4}\.\d{1,4})\/(io\.github\.razdva122\.cytvinstaller_\d+\.\d+\.\d+_all\.ipk)$/.exec(
      manifest.ipkUrl
    );
  if (!match) throw Error('invalid-homebrew-url');
  // Repository-owned verifier reads archive data only, including the embedded offline inventory.
  execFileSync(
    process.env.PYTHON || 'python3',
    [
      path.join(__dirname, 'homebrew-manifest.py'),
      '--ipk',
      path.join(folder, match[2]),
      '--verify',
      file,
      '--build',
      path.join(folder, 'BUILD-INFO.json'),
      '--sums',
      path.join(folder, 'SHA256SUMS')
    ],
    { stdio: 'pipe' }
  );
  return { tag: match[1], filename: match[2], sha256: manifest.ipkHash.sha256 };
}
function verifyHomebrewOrigin(installer, folder, download) {
  const origin = path.join(folder, 'homebrew-origin');
  fs.mkdirSync(origin, { recursive: true });
  download([
    'release',
    'download',
    installer.tag,
    '--pattern',
    installer.filename,
    '--dir',
    origin
  ]);
  if (
    crypto
      .createHash('sha256')
      .update(fs.readFileSync(path.join(origin, installer.filename)))
      .digest('hex') !== installer.sha256
  )
    throw Error('homebrew-origin-package-mismatch');
}
function verifyEngineRelease(envelope, build, raw, releases, key) {
  const catalog = require('../system-updater/engine-policy').verify(
    envelope,
    key,
    build.product_schema === 2 ? 2 : 1
  );
  const equal = require('node:util').isDeepStrictEqual;
  if (
    !equal(catalog.engine, build.system_engine) ||
    Object.values(catalog.releases).some((m) => m.release !== build.tag)
  )
    throw Error('engine-build-mismatch');
  if (!equal(catalog.releases, releases))
    throw Error('engine-product-manifests-mismatch');
  if (
    raw.length !== catalog.engine.size ||
    crypto.createHash('sha256').update(raw).digest('hex') !==
      catalog.engine.sha256
  )
    throw Error('engine-package-mismatch');
  return catalog;
}
function verifyLegacyUpdateFeeds(
  folder,
  tag,
  build,
  dualGraphics,
  releaseAssets,
  gh,
  feed
) {
  const candidate = policy.verify(
    feed,
    fs.readFileSync(
      path.join(__dirname, '../updater-service/release-public.pem')
    )
  );
  const filename = path.basename(new URL(candidate.url).pathname);
  gh([
    'release',
    'download',
    candidate.release,
    '--pattern',
    filename,
    '--dir',
    folder
  ]);
  verifyRootRelease(feed, build, fs.readFileSync(path.join(folder, filename)));
  const homeFeed = JSON.parse(
    fs.readFileSync(path.join(folder, 'update.json'))
  );
  const previous = JSON.parse(
    fs.readFileSync(path.join(folder, 'previous-update.json'))
  );
  const key = fs.readFileSync(
    path.join(__dirname, '../updater-service/release-public.pem')
  );
  const home = homePolicy.verify(homeFeed, key),
    prior = homePolicy.verify(homeFeed.previous, key);
  if (
    previous.payload !== homeFeed.previous.payload ||
    previous.signature !== homeFeed.previous.signature
  )
    throw Error('home-rollback-feed-mismatch');
  for (const item of [home, prior]) {
    const file = path.basename(new URL(item.url).pathname);
    gh([
      'release',
      'download',
      item.release,
      '--pattern',
      file,
      '--dir',
      folder
    ]);
    const raw = fs.readFileSync(path.join(folder, file));
    if (crypto.createHash('sha256').update(raw).digest('hex') !== item.sha256)
      throw Error('home-package-mismatch');
    if (item === home) verifyHomeRelease(homeFeed, build, raw, key);
  }
  require('./sign-release-feeds.cjs').verifyLegacyPackages(folder, [
    home,
    prior
  ]);
  if (dualGraphics) {
    const expected = {
      '1920x1080': { launcher: 'launcher.ipk', root: 'root' },
      '1280x720': { launcher: 'launcher-720p.ipk', root: 'root-720p' }
    };
    if (!require('node:util').isDeepStrictEqual(build.graphics, expected))
      throw Error('release-graphics-inventory-mismatch');
    gh([
      'release',
      'download',
      tag,
      '--pattern',
      'root-update-720p.json',
      '--dir',
      folder
    ]);
    const hdFeed = JSON.parse(
        fs.readFileSync(path.join(folder, 'root-update-720p.json'))
      ),
      hd = policy.verify(hdFeed, key),
      name = path.basename(new URL(hd.url).pathname);
    if (
      hd.release !== tag ||
      name !==
        'com.cleanyourtv.root.preview_' + build.versions.root + '_720p_all.ipk'
    )
      throw Error('root-graphics-mismatch');
    gh(['release', 'download', tag, '--pattern', name, '--dir', folder]);
    verifyRootRelease(
      hdFeed,
      build,
      fs.readFileSync(path.join(folder, name)),
      key,
      '1280x720'
    );
    const hdHomePresent = verifyHdHomeInventory(build, releaseAssets);
    if (hdHomePresent) {
      gh([
        'release',
        'download',
        tag,
        '--pattern',
        'update-720p.json',
        '--pattern',
        'previous-update-720p.json',
        '--dir',
        folder
      ]);
      const feed = JSON.parse(
          fs.readFileSync(path.join(folder, 'update-720p.json'))
        ),
        previous = JSON.parse(
          fs.readFileSync(path.join(folder, 'previous-update-720p.json'))
        );
      if (!require('node:util').isDeepStrictEqual(feed.previous, previous))
        throw Error('home-rollback-feed-mismatch');
      const candidate = homePolicy.verify(feed, key),
        prior = homePolicy.verify(previous, key),
        record = build.no_root_ota_720p;
      if (
        candidate.home !== record.version ||
        candidate.helper !== record.helper ||
        candidate.sha256 !== record.sha256 ||
        prior.home !== record.previous_version ||
        prior.sha256 !== record.previous_sha256 ||
        crypto
          .createHash('sha256')
          .update(fs.readFileSync(path.join(folder, 'update-720p.json')))
          .digest('hex') !== record.feed_sha256
      )
        throw Error('home-hd-lineage-proof-mismatch');
      for (const m of [candidate, prior]) {
        const name = path.basename(new URL(m.url).pathname);
        if (
          m.release !== tag ||
          name !== 'com.gathin.tvhome_' + m.home + '_720p_all.ipk'
        )
          throw Error('home-graphics-mismatch');
        gh(['release', 'download', tag, '--pattern', name, '--dir', folder]);
        const raw = fs.readFileSync(path.join(folder, name));
        if (crypto.createHash('sha256').update(raw).digest('hex') !== m.sha256)
          throw Error('home-package-mismatch');
        if (m === candidate)
          verifyHomeRelease(feed, build, raw, key, '1280x720');
      }
      require('./sign-release-feeds.cjs').verifyLegacyPackages(folder, [
        candidate,
        prior
      ]);
    }
  }
}
function verifyLegacyNoticePublication(
  folder,
  tag,
  build,
  releaseAssets,
  gh,
  key
) {
  if (
    build.root_ota !== null ||
    build.no_root_ota !== null ||
    build.no_root_ota_720p !== null ||
    releaseAssets.some((asset) => asset.name === 'previous-update-720p.json')
  )
    throw Error('legacy-update-notice-metadata-mismatch');
  gh([
    'release',
    'download',
    tag,
    '--pattern',
    'root-update-720p.json',
    '--pattern',
    'update-720p.json',
    '--dir',
    folder
  ]);
  const readFeed = (name) =>
    JSON.parse(fs.readFileSync(path.join(folder, name)));
  const feeds = Object.fromEntries(
    [
      'root-update.json',
      'root-update-720p.json',
      'update.json',
      'update-720p.json'
    ].map((file) => [file, readFeed(file)])
  );
  verifyLegacyNoticeFeeds(feeds, readPublishedAsset, key);

  // The standalone No-root offers do not include a rollback. Release
  // preparation still consumes the separately signed FHD rollback descriptor.
  const prior = homePolicy.graphics(
    homePolicy.verify(readFeed('previous-update.json'), key),
    '1920x1080'
  );
  if (
    prior.release !== tag ||
    prior.helper !== build.versions.helper ||
    homePolicy.compare(prior.home, build.versions.home) >= 0
  )
    throw Error('legacy-update-notice-rollback-mismatch');
  const name = path.basename(new URL(prior.url).pathname);
  gh(['release', 'download', tag, '--pattern', name, '--dir', folder]);
  require('./sign-release-feeds.cjs').verifyLegacyPackages(folder, [prior]);
}
const cleanVariants = ['root', 'no-root', 'root-720p', 'no-root-720p'];
const cleanStaticAssets = [
  'BUILD-INFO.json',
  'SHA256SUMS',
  'RELEASE-INVENTORY.json',
  'RELEASE-NOTES.md',
  'cytv-windows-x64.exe',
  'cytv-windows-x64-desktop.zip',
  'cytv-android-arm64.apk',
  'cytv-android-arm64.build.json',
  'cytv-linux-x64',
  'cytv-linux-x64.deb',
  'cytv-macos-arm64',
  'cytv-macos-arm64.zip',
  'cytv-macos-x64',
  'cytv-macos-x64.zip',
  'system-bootstrap-v2.json',
  'system-bootstrap-manifest.json',
  'system-manifests.json'
];

// The clean checkout binds policy.js to the new identities. Even a valid
// historical signature cannot select this route or supply a second feed.
function verifyCleanRelease(build, assets, read, key, bootstrapKey) {
  const equal = require('node:util').isDeepStrictEqual;
  const sha = (data) => crypto.createHash('sha256').update(data).digest('hex');
  if (
    build.product_schema !== 2 ||
    !verifyGraphicsInventory(build) ||
    build.tag !== 'v' + build.versions.release ||
    build.root_ota !== null ||
    build.no_root_ota !== null ||
    build.no_root_ota_720p !== null ||
    build.legacy_update_notice ||
    build.homebrew ||
    !equal(Object.keys(build.system_ota).sort(), [...cleanVariants].sort()) ||
    !/^\d{1,4}\.\d{1,4}\.\d{1,4}$/.test(build.system_engine.version)
  )
    throw Error('clean-release-metadata-mismatch');

  const expected = new Set(cleanStaticAssets);
  const names = new Map();
  for (const asset of assets) {
    if (
      !/^[a-zA-Z0-9][a-zA-Z0-9._-]*$/.test(asset.name) ||
      names.has(asset.name) ||
      !/^sha256:[a-f0-9]{64}$/.test(asset.digest) ||
      !Number.isSafeInteger(asset.size) ||
      asset.size <= 0
    )
      throw Error('invalid-clean-release-asset');
    names.set(asset.name, asset);
  }
  function check(name, hash) {
    if (!names.has(name) || names.get(name).digest !== 'sha256:' + hash)
      throw Error('clean-release-digest-mismatch');
    expected.add(name);
  }
  function load(name) {
    if (!names.has(name)) throw Error('missing-clean-release-asset');
    const raw = read(name);
    if (raw.length !== names.get(name).size)
      throw Error('clean-release-size-mismatch');
    check(name, sha(raw));
    return raw;
  }

  if (!equal(JSON.parse(load('BUILD-INFO.json')), build))
    throw Error('clean-build-info-changed');
  const sums = [...names.keys()]
    .filter((name) => name !== 'SHA256SUMS')
    .sort()
    .map((name) => names.get(name).digest.slice(7) + '  ' + name + '\n')
    .join('');
  if (load('SHA256SUMS').toString('utf8') !== sums)
    throw Error('clean-release-checksum-inventory-mismatch');

  const archives = [
    'clean-your-tv-no-root-' + build.versions.home + '.zip',
    'clean-your-tv-root-' + build.versions.root + '.tar.gz'
  ];
  if (!equal(Object.keys(build.archive_sha256).sort(), archives))
    throw Error('clean-release-archive-inventory-mismatch');
  for (const name of archives) check(name, build.archive_sha256[name]);
  // Approval and origin are independently checked by verify-release-catalogs.py.
  if (build.homebrew_catalogs) {
    for (const [member, hash] of Object.entries(
      build.homebrew_catalogs.sha256
    )) {
      if (member.startsWith('packages/'))
        check(member.slice('packages/'.length), hash);
    }
  }

  // Match Python's universal newlines and code-point truncation.
  const notes = [
    ...load('RELEASE-NOTES.md').toString('utf8').replace(/\r\n?/g, '\n')
  ]
    .slice(0, 3800)
    .join('');
  if (!notes.trim()) throw Error('missing-public-release-notes');
  const releases = {};
  for (const variant of cleanVariants) {
    const name = 'system-update-v2-' + variant + '.json';
    const raw = load(name);
    const envelope = JSON.parse(raw);
    const manifest = systemPolicy.verify(envelope, key, 2);
    const hd = variant.endsWith('-720p');
    const graphics = hd ? '1280x720' : '1920x1080';
    if (
      manifest.edition !== variant.replace(/-720p$/, '') ||
      manifest.supervisor !==
        (build.system_ota['no-root'].components.some(
          (c) => c.name === 'overlay'
        )
          ? 4
          : manifest.edition === 'root'
            ? 3
            : 1) ||
      manifest.notes !== notes ||
      manifest.notes.startsWith('Unpublished System QA only;') ||
      !equal(build.system_ota[variant], {
        release: build.tag,
        components: manifest.components,
        feed_sha256: sha(raw)
      })
    )
      throw Error('clean-system-manifest-mismatch');
    systemPolicy.graphics(manifest, graphics);
    const files = {};
    for (const item of manifest.components) {
      const file = item.url.split('/').pop();
      const app = {
        root: 'click.cytv.root.home',
        home: 'click.cytv.home',
        overlay: 'click.cytv.overlay',
        helper: 'click.cytv.helper'
      }[item.name];
      if (item.name === 'root-infrastructure') {
        const base = 'root-infrastructure_' + item.version;
        if (
          file !== base + '.tar.gz' &&
          !(hd && file === base + '_720p.tar.gz')
        )
          throw Error('clean-root-infrastructure-name');
      } else if (
        !app ||
        item.application !== app ||
        (item.name === 'helper' &&
          file !== app + '_' + item.version + '_arm.ipk')
      ) {
        throw Error('clean-system-identity-mismatch');
      }
      files[file] = load(file);
    }
    releases[variant] = verifySystemRelease(
      envelope,
      build,
      files,
      key,
      graphics
    );
  }
  const catalog = verifyEngineRelease(
    JSON.parse(load('system-bootstrap-v2.json')),
    build,
    load('system-engine_' + build.system_engine.version + '.tar.gz'),
    releases,
    bootstrapKey
  );
  if (
    !equal(JSON.parse(load('system-bootstrap-manifest.json')), catalog) ||
    !equal(JSON.parse(load('system-manifests.json')), releases)
  )
    throw Error('clean-system-catalog-mismatch');
  if (build.original_engine)
    require('./original-system.cjs').verify(
      build,
      load,
      key,
      bootstrapKey,
      require('../system-updater/original-policy'),
      notes
    );
  if (!equal([...names.keys()].sort(), [...expected].sort()))
    throw Error('clean-release-inventory-mismatch');
}

function checkCleanPublication(folder, tag, build, gh, key) {
  const { databaseId } = JSON.parse(
    gh(['release', 'view', tag, '--json', 'databaseId'])
  );
  if (!Number.isSafeInteger(databaseId) || databaseId <= 0)
    throw Error('invalid-release-id');
  const release = JSON.parse(
    gh(['api', 'repos/Razdva122/clean-your-tv-lg-webos/releases/' + databaseId])
  );
  if (release.tag_name !== tag || release.prerelease !== false)
    throw Error('clean-release-target-mismatch');
  const read = (name) => {
    const file = path.join(folder, name);
    if (!fs.existsSync(file))
      gh(['release', 'download', tag, '--pattern', name, '--dir', folder]);
    return fs.readFileSync(file);
  };
  verifyCleanRelease(
    build,
    release.assets,
    read,
    key,
    fs.readFileSync(
      path.join(__dirname, '../system-updater/bootstrap-public.pem')
    )
  );
}

function checkHistoricalPublication(
  folder,
  tag,
  build,
  releaseAssets,
  dualGraphics,
  gh,
  key
) {
  gh([
    'release',
    'download',
    tag,
    '--pattern',
    'root-update.json',
    '--pattern',
    'update.json',
    '--pattern',
    'previous-update.json',
    '--pattern',
    'system-update-root.json',
    '--pattern',
    'system-update-no-root.json',
    '--dir',
    folder
  ]);
  const feed = JSON.parse(
    fs.readFileSync(path.join(folder, 'root-update.json'))
  );
  const homebrewAssets = releaseAssets.filter(
    (a) =>
      a.name === 'homebrew-manifest.json' ||
      a.name.startsWith('io.github.razdva122.cytvinstaller_') ||
      a.name.startsWith('com.cleanyourtv.installer_')
  );
  if (!build.homebrew && homebrewAssets.length)
    throw Error('unaccepted-homebrew-asset');
  if (build.homebrew) {
    verifyHomebrewSource(build, gh);
    gh([
      'release',
      'download',
      tag,
      '--pattern',
      'homebrew-manifest.json',
      '--pattern',
      'io.github.razdva122.cytvinstaller_*.ipk',
      '--dir',
      folder
    ]);
    const installer = verifyHomebrewRelease(folder, build);
    if (
      homebrewAssets.length !== 2 ||
      !homebrewAssets.some((a) => a.name === installer.filename)
    )
      throw Error('unexpected-homebrew-assets');
    // Also verify the immutable URL retained by a carried manifest, not just the latest copy.
    verifyHomebrewOrigin(installer, folder, gh);
  }

  const legacyNotice = build.legacy_update_notice === true;
  const variants = dualGraphics
    ? ['root', 'no-root', 'root-720p', 'no-root-720p']
    : ['root', 'no-root'];
  if (dualGraphics)
    gh([
      'release',
      'download',
      tag,
      '--pattern',
      'system-update-root-720p.json',
      '--pattern',
      'system-update-no-root-720p.json',
      '--dir',
      folder
    ]);
  if (legacyNotice) {
    if (!dualGraphics) throw Error('legacy-update-notice-graphics-required');
    verifyLegacyNoticePublication(folder, tag, build, releaseAssets, gh, key);
  } else {
    verifyLegacyUpdateFeeds(
      folder,
      tag,
      build,
      dualGraphics,
      releaseAssets,
      gh,
      feed
    );
  }
  const verifiedSystem = {};
  for (const variant of variants) {
    const edition = variant.replace(/-720p$/, '');
    const envelope = JSON.parse(
      fs.readFileSync(path.join(folder, 'system-update-' + variant + '.json'))
    );
    const system = systemPolicy.verify(envelope, key),
      assets = {};
    if (system.edition !== edition) throw Error('system-edition-mismatch');
    for (const item of system.components) {
      const filename = path.basename(new URL(item.url).pathname);
      if (!fs.existsSync(path.join(folder, filename)))
        gh([
          'release',
          'download',
          tag,
          '--pattern',
          filename,
          '--dir',
          folder
        ]);
      assets[filename] = fs.readFileSync(path.join(folder, filename));
    }
    verifiedSystem[variant] = verifySystemRelease(
      envelope,
      build,
      assets,
      key,
      variant.endsWith('-720p') ? '1280x720' : '1920x1080'
    );
  }
  if (legacyNotice !== requiresLegacyNotices(verifiedSystem))
    throw Error('legacy-update-notice-mode-mismatch');
  const hasBootstrap = releaseAssets.some(
    (a) => a.name === 'system-bootstrap-v1.json'
  );
  if (hasBootstrap !== Boolean(build.system_engine))
    throw Error('engine-assets-mismatch');
  if (build.system_engine) {
    const name = 'system-engine_' + build.system_engine.version + '.tar.gz';
    gh([
      'release',
      'download',
      tag,
      '--pattern',
      'system-bootstrap-v1.json',
      '--pattern',
      name,
      '--dir',
      folder
    ]);
    verifyEngineRelease(
      JSON.parse(
        fs.readFileSync(path.join(folder, 'system-bootstrap-v1.json'))
      ),
      build,
      fs.readFileSync(path.join(folder, name)),
      verifiedSystem,
      fs.readFileSync(
        path.join(__dirname, '../system-updater/bootstrap-public.pem')
      )
    );
  }
}

function main(args) {
  const [tag, option] = args;
  if (
    !/^v\d{1,4}\.\d{1,4}\.\d{1,4}$/.test(tag || '') ||
    args.length > 2 ||
    (option && !['--check-only', '--publish-verified'].includes(option))
  )
    throw Error(
      'Usage: node scripts/publish-release.cjs vX.Y.Z [--check-only|--publish-verified]'
    );
  if (!option) {
    execFileSync(
      'gh',
      [
        'workflow',
        'run',
        'publish-release.yml',
        '--ref',
        'main',
        '-f',
        'tag=' + tag,
        '-f',
        'publish=true'
      ],
      { stdio: 'inherit' }
    );
    process.stdout.write(
      'Queued signing and checked publication of ' +
        tag +
        '. Follow the Sign and publish release workflow in GitHub Actions.\n'
    );
    return;
  }
  if (option === '--publish-verified' && process.env.GITHUB_ACTIONS !== 'true')
    throw Error('Publication requires the protected signing workflow');
  const folder = fs.mkdtempSync(path.join(os.tmpdir(), 'cytv-release-'));
  const gh = (argv) =>
    execFileSync('gh', argv, {
      encoding: 'utf8',
      maxBuffer: 1024 * 1024,
      stdio: ['ignore', 'pipe', 'pipe']
    });
  try {
    gh([
      'release',
      'download',
      tag,
      '--pattern',
      'BUILD-INFO.json',
      '--pattern',
      'SHA256SUMS',
      '--dir',
      folder
    ]);
    const build = JSON.parse(
      fs.readFileSync(path.join(folder, 'BUILD-INFO.json'))
    );
    if (build.tag !== tag) throw Error('release-tag-mismatch');
    const dualGraphics = verifyGraphicsInventory(build);
    execFileSync(
      'python3',
      [
        path.join(__dirname, 'verify-release-catalogs.py'),
        tag,
        path.join(folder, 'BUILD-INFO.json')
      ],
      { stdio: 'inherit' }
    );
    const key = fs.readFileSync(
      path.join(__dirname, '../updater-service/release-public.pem')
    );
    if (build.product_schema === 2) {
      checkCleanPublication(folder, tag, build, gh, key);
    } else {
      if (Object.hasOwn(build, 'product_schema') && build.product_schema !== 1)
        throw Error('unknown-release-product-schema');
      const releaseAssets = JSON.parse(
        gh(['release', 'view', tag, '--json', 'assets'])
      ).assets;
      checkHistoricalPublication(
        folder,
        tag,
        build,
        releaseAssets,
        dualGraphics,
        gh,
        key
      );
    }
    process.stdout.write(
      'Verified ' +
        tag +
        ': Root ' +
        build.versions.root +
        ', Home ' +
        build.versions.home +
        ', Helper ' +
        build.versions.helper +
        ' and signed update feeds match release metadata and packages.\n'
    );
    if (option !== '--check-only')
      process.stdout.write(
        gh(['release', 'edit', tag, '--draft=false', '--latest'])
      );
  } finally {
    fs.rmSync(folder, { recursive: true, force: true });
  }
}
module.exports = {
  verifyCleanRelease,
  verifyEngineRelease,
  verifyHdHomeInventory,
  verifyGraphicsInventory,
  verifyRootRelease,
  verifyHomeRelease,
  verifyLegacyNoticeFeeds,
  verifySystemRelease,
  verifyHomebrewRelease,
  verifyHomebrewOrigin,
  verifyHomebrewApproval,
  verifyHomebrewSource
};
if (require.main === module) {
  try {
    main(process.argv.slice(2));
  } catch (error) {
    process.stderr.write(String(error.message) + '\n');
    process.exitCode = 1;
  }
}
