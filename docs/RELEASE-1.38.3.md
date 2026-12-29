# Clean Your TV v1.38.3

- The Homebrew build tools now support separate clean-install packages for
  Root Setup, No-root Setup, Home and Helper under the click.cytv namespace.
- The standalone Helper cancels its own startup activity on Stop and removes
  its registered input. On a new Root installation with Home Chooser, Setup
  exits after registration so Recovery starts with current permissions.

Use [Setup](https://cytv.click/get/apps.json) for a clean installation.
No-root Setup opens [Home and Helper](https://cytv.click/ipk/apps.json).
The new IDs install separately. Settings and LG pairing do not transfer.
For an existing computer-managed installation use the original installer
to restore LG Home and remove the old edition before switching.

Both Setup paths were tested on the project C3. Developer Mode on a TV
without root, other Home managers, upgrade and rollback, emergency remote
input, standby and cold boot remain outside this clean-install result.
The catalogs retain webOS 5 for Root and webOS 9 for standalone No-root.
