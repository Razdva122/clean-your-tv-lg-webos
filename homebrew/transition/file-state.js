// Appended to the standalone state module so all I/O uses its pinned directory,
// no-follow descriptors, bounded reads, exclusive staging and atomic publish.
module.exports.localPair = function (directory, id, action, previous, key) {
  const name = 'standalone-pair.json';
  const limit = 8192;
  function valid(value) {
    return (
      typeof value === 'string' &&
      value.length > 0 &&
      Buffer.byteLength(value, 'utf8') <= 1024
    );
  }
  if (!/^[a-f0-9]{64}$/.test(id)) throw Error('storage-invalid-id');
  // A protected pairing with no local record has no dependency on file writes.
  if (action !== 'probe' && action !== 'write') {
    try {
      fs.lstatSync(directory + '/' + name);
    } catch (error) {
      if (error.code === 'ENOENT') return null;
      throw error;
    }
  }
  return session(directory, { operation: 'pair' }, function (s) {
    function load() {
      const file = s.read(name, limit);
      if (!file) return null;
      if (
        file.stat.uid !== s.uid ||
        file.stat.gid !== s.stat.gid ||
        (file.stat.mode & 4095) !== 384
      )
        throw Error('storage-unsafe-file');
      let record;
      try {
        record = JSON.parse(file.bytes.toString('utf8'));
      } catch (_) {
        throw Error('storage-invalid-file');
      }
      if (
        !record ||
        record.id !== id ||
        !(record.key === null || valid(record.key))
      )
        throw Error('storage-invalid-file');
      return { file, record };
    }
    const current = load();
    if (action === 'read') return current && current.record;
    if (action === 'retire') {
      if (!current || current.record.key === null) return;
      key = null;
    } else if (action === 'probe') {
      if (current) return;
      key = null;
    } else if (
      action !== 'write' ||
      !valid(key) ||
      !current ||
      previous.id !== id ||
      current.record.key !== previous.key
    ) {
      throw Error('storage-stale-pair');
    }
    const bytes = buffer(JSON.stringify({ id, key }));
    if (!s.write(name, bytes, 384, limit, !current, current && current.file))
      throw Error('storage-conflict');
    const saved = load();
    if (!saved || saved.record.key !== key)
      throw Error('storage-write-not-confirmed');
  });
};
