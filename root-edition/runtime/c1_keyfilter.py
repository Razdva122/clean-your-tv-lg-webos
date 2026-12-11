"""Source-tree alias for the module's installed filename."""
import sys

if __package__:
    from . import compositor_home
else:
    import compositor_home

sys.modules[__name__] = compositor_home
