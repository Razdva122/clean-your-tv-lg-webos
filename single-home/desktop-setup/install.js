'use strict';

async function installDesktopComponents(components, api) {
  async function inspect(c) {
    const present = await api.exists(c.id);
    const receipt = api.get(c);
    if (receipt === 'pending') throw Error('unconfirmed');
    if (present && receipt !== 'installed') throw Error('existing');
    return present;
  }
  // Check the entire set before touching a TV that already has an installation.
  for (const c of components) await inspect(c);
  for (const c of components) {
    if (await inspect(c)) continue;
    api.progress(c);
    api.set(c, 'pending');
    try {
      await api.install(c);
    } catch (e) {
      if (e.message === 'denied') api.set(c, 'denied');
      throw e;
    }
    if (!(await api.exists(c.id))) throw Error('unconfirmed');
    api.set(c, 'installed');
  }
}

if (typeof module !== 'undefined') module.exports = installDesktopComponents;
