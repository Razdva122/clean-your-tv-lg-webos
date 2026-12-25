// Run with the Sharp version installed by npm ci --prefix website.
const fs = require('node:fs');
const path = require('node:path');
const root = path.join(__dirname, '..');
const sharp = require(
  require.resolve('sharp', { paths: [path.join(root, 'website')] })
);
const master = fs.readFileSync(
  path.join(root, 'assets/icons/installer.svg'),
  'utf8'
);
// Outlined glyphs keep the badges identical without a host font.
const glyphs = {
  R: 'M0 32V0H10Q21 0 21 9Q21 18 10 18H0M10 18L22 32',
  O: 'M11 0Q0 0 0 16T11 32T22 16T11 0Z',
  T: 'M0 0H22M11 0V32',
  D: 'M0 0H7Q22 0 22 16T7 32H0Z',
  E: 'M21 0H0V32H21M0 16H18',
  V: 'M0 0L11 32L22 0'
};
async function render(name, label, color) {
  const left = 256 - (label.length * 33 + 21);
  const letters = Array.from(
    label,
    (c, i) =>
      `<path transform="translate(${left + 16 + i * 33} 205)" d="${glyphs[c]}"/>`
  ).join('');
  const svg = master.replace(
    '</svg>',
    `<rect x="${left}" y="186" width="${256 - left}" height="70" rx="13" fill="${color}"/><g stroke="#142028" stroke-width="7" stroke-linecap="round" stroke-linejoin="round" fill="none">${letters}</g></svg>`
  );
  await sharp(Buffer.from(svg))
    .png()
    .toFile(path.join(root, 'assets/icons', name + '.png'));
}
Promise.all([
  render('setup-root', 'ROOT', '#ffbb83'),
  render('setup-no-root', 'DEV', '#95dfed')
]).catch((err) => {
  console.error(err);
  process.exitCode = 1;
});
