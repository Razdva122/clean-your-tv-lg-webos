import sys

from cytv.cli import entry

if __name__ == '__main__':
    if sys.argv[1:2] == ['upgrade-root-reader']:
        from cytv import upgrade_root_reader
        raise SystemExit(upgrade_root_reader.entry(sys.argv[2:]))
    raise SystemExit(entry())
