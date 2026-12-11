// The input owner calls this before changing foreground focus.
const { content } = require('../service/presentation-context');
const home = 'com.cleanyourtv.root.ribbon.home';
const popup = 'com.cleanyourtv.root.ribbon.popup';

function destination(reason, foreground) {
  if (reason !== 'home' || content(foreground) !== true) return home;
  const ownCard = foreground.foregroundAppInfo.some(surface =>
    !surface.displayId && surface.appId === home);
  return ownCard ? home : popup;
}

module.exports = { destination, home, popup };

if (require.main === module) {
  const foreground = JSON.parse(require('node:fs').readFileSync(0, 'utf8'));
  process.stdout.write(destination(process.argv[2], foreground));
}
