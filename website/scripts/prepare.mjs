import {
  mkdirSync,
  copyFileSync,
  rmSync,
  readFileSync,
  writeFileSync,
  cpSync
} from 'node:fs';
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
const root = fileURLToPath(new URL('../../', import.meta.url));
const pub = fileURLToPath(new URL('../public/', import.meta.url));
// This directory belongs to this build; never remove repository or user files.
rmSync(pub, { recursive: true, force: true });
mkdirSync(pub + 'assets', { recursive: true });
execFileSync(
  process.env.PYTHON || 'python3',
  ['-m', 'homebrew.pages', 'stage', pub],
  {
    cwd: root,
    stdio: 'inherit'
  }
);
cpSync(root + 'website/assets/previews', pub + 'assets/previews', {
  recursive: true
});
cpSync(root + 'website/vendor/taste', pub + 'assets/taste', {
  recursive: true
});
cpSync(root + 'website/assets/fonts', pub + 'assets/fonts', {
  recursive: true
});
writeFileSync(
  pub + 'assets/fonts/manrope.css',
  readFileSync(pub + 'assets/fonts/manrope.css', 'utf8').replaceAll(
    '__BASE__',
    '/clean-your-tv-lg-webos/'
  )
);
execFileSync(
  process.env.PYTHON || 'python3',
  ['scripts/preview.py', '--build', pub + 'demo'],
  { cwd: root, stdio: 'inherit' }
);
for (const page of [
  'index.html',
  'launcher/index.html',
  'root-launcher/index.html'
]) {
  const path = pub + 'demo/' + page;
  writeFileSync(
    path,
    readFileSync(path, 'utf8')
      .replace(
        '<html lang="en">',
        '<html lang="en">\n<meta name="robots" content="noindex">'
      )
      .replace('<head>', '<head>\n<meta name="robots" content="noindex">')
  );
}
for (const name of ['logo-dark.svg', 'symbol-color.svg'])
  copyFileSync(root + 'assets/brand/' + name, pub + 'assets/' + name);
mkdirSync(pub + 'assets/downloads', { recursive: true });
for (const name of ['windows', 'macos-arm64', 'macos-x64', 'linux', 'android'])
  copyFileSync(
    root + 'assets/brand/downloads/' + name + '.svg',
    pub + 'assets/downloads/' + name + '.svg'
  );
for (const theme of ['classic', 'liquid-glass', 'ribbon'])
  copyFileSync(
    root + 'docs/launcher-' + theme + '.jpg',
    pub + 'assets/' + theme + '.jpg'
  );
for (const name of ['outfit-400.ttf', 'outfit-700.ttf', 'OFL.txt']) {
  copyFileSync(root + 'launcher/fonts/' + name, pub + 'assets/' + name);
}
writeFileSync(pub + '.nojekyll', '');
