"""Re-read immutable approval, checksums and assets before and after publication."""
import json
from pathlib import Path
import runpy
import sys
import tempfile


if __name__ == '__main__':
    tools = runpy.run_path(str(Path(__file__).with_name('prepare-release.py')))
    tag, metadata = sys.argv[1:]
    with tempfile.TemporaryDirectory() as tmp:
        tools['verify_catalog_assets'](tools['release_metadata'](tag),
                                       json.loads(Path(metadata).read_bytes()), Path(tmp))
