'use strict';

// Standalone Helper only. The pairing window and controller run as the app.
// The service must not need group access to this credential.
module.exports = function standalonePair(bus, root) {
  const vault = require('./pair-store')(bus, true);
  const files = require('./state-permissions');
  const directory = root + '/state';
  let selected, snapshot;

  async function credentialsReady() {
    let file = false;
    try {
      await vault.credentialsReady();
    } catch (error) {
      // Only a missing service during initial generation qualifies. A stored
      // proof uses begin/finish and can never enter this path.
      if (!error.missingKeymanager) throw error;
      file = true;
    }
    // Pin the storage provider between the ready screen and OK.
    if (selected !== undefined && selected !== file)
      throw Error('storage-provider-changed');
    if (file)
      files.localPair(
        directory,
        (await vault.evidence()).canarySha256,
        'probe'
      );
    selected = file;
    return true;
  }

  async function read() {
    const state = await vault.read();
    if (state.key) return state;
    const id = (await vault.evidence()).canarySha256;
    const record = files.localPair(directory, id, 'read');
    if (selected) snapshot = record;
    return Object.assign({}, state, { key: record && record.key });
  }

  async function write(state) {
    if (selected === false) {
      await vault.write(state);
      // A firmware upgrade can add Keymanager3. Retire a previous local
      // credential only after the new protected write is confirmed.
      files.localPair(
        directory,
        (await vault.evidence()).canarySha256,
        'retire'
      );
      return;
    }
    if (!selected || !snapshot) throw Error('storage-missing-probe');
    const id = (await vault.evidence()).canarySha256;
    if (id !== snapshot.id || (await vault.read()).key)
      throw Error('storage-provider-changed');
    files.localPair(directory, id, 'write', snapshot, state.key);
    snapshot = null;
  }

  return { credentialsReady, evidence: vault.evidence, read, write };
};
