'use strict';
// Local fixtures only. No GitHub publication, TV connection or release keys.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const crypto = require('node:crypto');
const { execFileSync } = require('node:child_process');
const root = path.resolve(__dirname, '../..');
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'cytv-clean-publication-'));
const sha = (data) => crypto.createHash('sha256').update(data).digest('hex');
const release = 'v1.39.0';
const url =
  'https://github.com/Razdva122/clean-your-tv-lg-webos/releases/download/' +
  release +
  '/';
const versions = {
  release: '1.39.0',
  home: '1.29.5',
  helper: '0.11.30',
  root: '0.34.2'
};
const graphics = {
  '1920x1080': { launcher: 'launcher.ipk', root: 'root' },
  '1280x720': { launcher: 'launcher-720p.ipk', root: 'root-720p' }
};
const signing = crypto.generateKeyPairSync('rsa', { modulusLength: 2048 });
const bootstrap = crypto.generateKeyPairSync('rsa', { modulusLength: 2048 });
try {
  // Exercise the same policy bindings as the separate trusted QA checkout.
  for (const name of [
    'scripts/publish-release.cjs',
    'scripts/sign-release-feeds.cjs',
    'scripts/legacy-update-notice.cjs',
    'root-edition/updater/fetch.js',
    'updater-service/policy.js',
    'system-updater/engine-policy.js',
    'system-updater/bootstrap-trust.js'
  ]) {
    const destination = path.join(tmp, name);
    fs.mkdirSync(path.dirname(destination), { recursive: true });
    fs.copyFileSync(path.join(root, name), destination);
  }
  fs.writeFileSync(
    path.join(tmp, 'system-updater/policy.js'),
    execFileSync(
      process.env.PYTHON || 'python3',
      [
        '-c',
        'from homebrew.transition.identity import bind_current; import sys; sys.stdout.buffer.write(bind_current(sys.stdin.buffer.read()))'
      ],
      {
        cwd: root,
        input: fs.readFileSync(path.join(root, 'system-updater/policy.js'))
      }
    )
  );
  const { signFeeds } = require(
    path.join(tmp, 'scripts/sign-release-feeds.cjs')
  );
  const { verifyCleanRelease } = require(
    path.join(tmp, 'scripts/publish-release.cjs')
  );

  function verify(
    change = () => {},
    adjust = () => {},
    key = bootstrap.publicKey,
    split = false
  ) {
    const files = {};
    function content(name) {
      files[name] = Buffer.from(name);
      return {
        url: url + name,
        sha256: sha(files[name]),
        size: files[name].length
      };
    }
    function json(name, value) {
      files[name] = Buffer.from(JSON.stringify(value));
    }
    for (const name of [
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
      'cytv-macos-x64.zip'
    ])
      content(name);
    files['RELEASE-NOTES.md'] = Buffer.from('Changes');
    const system = {};
    for (const suffix of ['', '-720p']) {
      const ext = suffix ? '_720p_all.ipk' : '_all.ipk';
      for (const edition of ['root', 'no-root']) {
        const isRoot = edition === 'root';
        const name = isRoot ? 'root' : 'home';
        const app = isRoot ? 'click.cytv.root.home' : 'click.cytv.home';
        const components = [
          {
            name,
            application: app,
            version: versions[name],
            kind: 'ipk',
            ...content(app + '_' + versions[name] + ext)
          },
          isRoot
            ? {
                name: 'root-infrastructure',
                version: versions.root,
                kind: 'infrastructure',
                ...content('root-infrastructure_' + versions.root + '.tar.gz')
              }
            : {
                name: 'helper',
                application: 'click.cytv.helper',
                version: versions.helper,
                kind: 'ipk',
                ...content('click.cytv.helper_' + versions.helper + '_arm.ipk')
              }
        ];
        if (split && !isRoot)
          components.unshift({
            name: 'overlay',
            application: 'click.cytv.overlay',
            version: versions.home,
            kind: 'ipk',
            ...content('click.cytv.overlay_' + versions.home + ext)
          });
        system[edition + suffix] = {
          schema: 2,
          release,
          edition,
          supervisor: split ? 4 : isRoot ? 3 : 1,
          ...(split
            ? { minimumSupervisorVersion: '1.2.13' }
            : isRoot
              ? { minimumSupervisorVersion: '1.2.12' }
              : {}),
          notes: 'Changes',
          components
        };
      }
    }
    const engine = {
      version: '2.0.2',
      bootstrap: 2,
      minimumPython: '3.9.0',
      minimumNode: 8,
      ...content('system-engine_2.0.2.tar.gz')
    };
    const catalog = { schema: 2, engine, releases: system };
    adjust(system);
    const feeds = signFeeds(
      { productSchema: 2, graphics, system, bootstrap: catalog },
      signing.privateKey,
      signing.publicKey,
      bootstrap
    );
    for (const [name, feed] of Object.entries(feeds)) json(name, feed);
    json('system-bootstrap-manifest.json', catalog);
    json('system-manifests.json', system);
    const build = {
      product_schema: 2,
      tag: release,
      versions,
      graphics,
      system_engine: engine,
      root_ota: null,
      no_root_ota: null,
      no_root_ota_720p: null,
      archive_sha256: {},
      system_ota: {}
    };
    for (const name of [
      'clean-your-tv-no-root-' + versions.home + '.zip',
      'clean-your-tv-root-' + versions.root + '.tar.gz'
    ]) {
      build.archive_sha256[name] = content(name).sha256;
    }
    for (const [variant, manifest] of Object.entries(system)) {
      build.system_ota[variant] = {
        release,
        components: manifest.components,
        feed_sha256: sha(files['system-update-v2-' + variant + '.json'])
      };
    }
    change(files, build);
    json('BUILD-INFO.json', build);
    files.SHA256SUMS = Buffer.from(
      Object.keys(files)
        .sort()
        .map((n) => sha(files[n]) + '  ' + n + '\n')
        .join('')
    );
    const assets = Object.entries(files).map(([name, data]) => ({
      name,
      digest: 'sha256:' + sha(data),
      size: data.length
    }));
    verifyCleanRelease(build, assets, (n) => files[n], signing.publicKey, key);
  }
  verify();
  verify(undefined, undefined, undefined, true);
  assert.throws(
    () =>
      verify(
        (f) => {
          f['click.cytv.overlay_' + versions.home + '_720p_all.ipk'] =
            Buffer.from('changed');
        },
        undefined,
        undefined,
        true
      ),
    /package-mismatch/
  );
  assert.throws(
    () =>
      verify((f) => {
        f['update.json'] = Buffer.from('extra');
      }),
    /inventory/
  );
  assert.throws(
    () =>
      verify((f) => {
        delete f['system-update-v2-root-720p.json'];
      }),
    /missing/
  );
  assert.throws(
    () =>
      verify((f) => {
        f['click.cytv.helper_0.11.30_arm.ipk'] = Buffer.from('changed');
      }),
    /package-mismatch/
  );
  assert.throws(
    () =>
      verify((f) => {
        f['system-engine_2.0.2.tar.gz'] = Buffer.from('changed');
      }),
    /engine-package/
  );
  assert.throws(
    () =>
      verify((_, b) => {
        delete b.system_ota['no-root-720p'];
      }),
    /metadata/
  );
  assert.throws(
    () =>
      verify((_, b) => {
        b.versions = { ...versions, helper: '0.11.31' };
      }),
    /system-release-version/
  );
  assert.throws(
    () =>
      verify((_, b) => {
        b.product_schema = 1;
      }),
    /metadata/
  );
  assert.throws(
    () =>
      verify(undefined, (s) => {
        s['no-root'].components[1].url = url + 'wrong.ipk';
      }),
    /identity/
  );
  assert.throws(
    () =>
      verify(undefined, (s) => {
        s.root.notes = 'Unpublished System QA only; source ...';
      }),
    /manifest-mismatch/
  );
  assert.throws(
    () => verify(undefined, undefined, signing.publicKey),
    /signature/
  );
  assert.throws(
    () =>
      verify((f) => {
        f['system-manifests.json'] = Buffer.from('{}');
      }),
    /catalog-mismatch/
  );
} finally {
  fs.rmSync(tmp, { recursive: true, force: true });
}
