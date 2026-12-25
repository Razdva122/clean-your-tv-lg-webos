const assert = require('assert/strict'),
  fs = require('fs'),
  vm = require('vm');
const ctx = {
  Promise,
  Uint8Array,
  ArrayBuffer,
  DataView,
  ThemeData: require('../../launcher/theme-data.js'),
  Blob,
  URL,
  StorageBudget: { check: async () => ({}) },
  atob,
  btoa,
  setTimeout,
  clearTimeout,
  document: { dispatchEvent() {} },
  CustomEvent: function () {}
};
assert(
  fs.existsSync('launcher/personal-wallpaper.js'),
  'personal manager exists'
);
vm.runInNewContext(
  fs.readFileSync('launcher/personal-wallpaper.js', 'utf8'),
  ctx
);
(async () => {
  assert.equal(typeof ctx.PersonalWallpaper.receive, 'function');
  for (const input of [
    null,
    {},
    {
      schemaVersion: 1,
      kind: 'wallpaper',
      source: 'phone',
      image: {},
      variants: [{}]
    }
  ])
    await assert.rejects(ctx.PersonalWallpaper.receive(input));
  assert.equal(ctx.PersonalWallpaper.state().installed, false);
  console.log('PASS malformed personal input fails without persistence');

  // Use the same UHD JPEG as Black Hole, delivered by the desktop installer.
  const ribbon = require('../../launcher/themes/ribbon/cytv-theme.json');
  const poster = ribbon.assets.find(
    (a) => a.id === ribbon.defaults.wallpaperAssetId
  );
  const photo = {
    schemaVersion: 1,
    kind: 'wallpaper',
    source: 'cytv',
    image: {
      mediaType: poster.mediaType,
      width: poster.width,
      height: poster.height,
      size: poster.size,
      sha256: poster.sha256,
      data: fs.readFileSync('launcher/themes/ribbon/' + poster.path, 'base64')
    },
    variants: []
  };
  let dimensions = [1920, 1080];
  ctx.Image = class {
    set src(url) {
      [this.naturalWidth, this.naturalHeight] = dimensions;
      queueMicrotask(() => this.onload());
    }
  };
  const manager = ctx.PersonalWallpaper;
  await assert.rejects(
    manager.receive({ ...photo, source: 'phone' }),
    /Invalid/
  );
  await assert.rejects(
    manager.receive({
      ...photo,
      image: { ...photo.image, width: 1920, height: 1080 }
    }),
    /Invalid/
  );
  const preview = await manager.receive(photo);
  assert.deepEqual([preview.width, preview.height], [3840, 2160]);
  for (dimensions of [
    [0, 0],
    [1920, 1079],
    [7680, 4320]
  ]) {
    await assert.rejects(manager.receive(photo), /dimensions mismatch/);
    assert.equal(manager.state().pending, null);
  }
  console.log(
    'PASS verified UHD personal poster downscaling and invalid dimensions'
  );
})().catch((e) => {
  console.error(e);
  process.exit(1);
});
