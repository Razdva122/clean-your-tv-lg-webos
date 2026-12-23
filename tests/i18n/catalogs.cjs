const fs = require('fs'),
  vm = require('vm'),
  assert = require('assert/strict');
const catalogs = {},
  ctx = {
    HomeI18n: {
      add(values) {
        for (const [locale, items] of Object.entries(values))
          Object.assign(catalogs[locale] || (catalogs[locale] = {}), items);
      }
    }
  };
ctx.window = ctx;
for (const file of [
  'launcher/catalogs.js',
  'root-edition/ui/root-locales.js',
  'launcher/theme-locales.js'
])
  vm.runInNewContext(fs.readFileSync(file, 'utf8'), ctx);
const sources = Object.keys(catalogs.en),
  tags = [
    'en',
    'cs',
    'de',
    'es',
    'pt-BR',
    'fr',
    'it',
    'ko',
    'hi',
    'pl',
    'ro',
    'ru',
    'zh-Hans',
    'zh-Hant'
  ];
for (const tag of tags)
  for (const key of sources) {
    assert.equal(
      typeof catalogs[tag]?.[key],
      'string',
      tag + ' missing ' + key
    );
    assert(catalogs[tag][key].trim(), tag + ' empty ' + key);
    assert.deepEqual(
      (catalogs[tag][key].match(/\{\w+\}/g) || []).sort(),
      (key.match(/\{\w+\}/g) || []).sort(),
      tag + ' placeholders ' + key
    );
  }
console.log(
  'PASS complete catalogs and interpolation placeholders for ' +
    sources.length +
    ' UI strings × fourteen TV languages'
);

// Hungarian covers the shared launcher catalogs. Edition-specific keys fall back to English.
for (const file of [
  'catalogs',
  'theme-locales',
  'wallpaper-locales',
  'weather-locales'
]) {
  const values = {};
  const scope = {
    HomeI18n: {
      add(entries) {
        for (const [locale, items] of Object.entries(entries))
          Object.assign(values[locale] || (values[locale] = {}), items);
      }
    }
  };
  scope.window = scope;
  vm.runInNewContext(
    fs.readFileSync('launcher/' + file + '.js', 'utf8'),
    scope
  );
  const table = scope.HomeWallpaperLocales || scope.WeatherLocales || values;
  // Wallpaper uses English source keys without a separate English dictionary.
  const keys = Object.keys(table.en || table.ro).sort();
  assert.deepEqual(Object.keys(table.hu).sort(), keys, file);
  for (const key of keys) {
    const text = table.hu[key];
    assert(text.trim(), key);
    assert.doesNotMatch(text, /[<>]/, key);
    assert.deepEqual(
      (text.match(/\{\w+\}/g) || []).sort(),
      (key.match(/\{\w+\}/g) || []).sort(),
      key
    );
  }
  console.log('PASS Hungarian ' + file + ' (' + keys.length + ')');
}
