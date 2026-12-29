# Clean Your TV v1.38.3

- The Homebrew build tools now support separate clean-install packages for
  Root Setup, No-root Setup, Home and Helper under the click.cytv namespace.
- The standalone Helper cancels its own startup activity on Stop and removes
  its registered input. On a new Root installation with Home Chooser, Setup
  exits after registration so Recovery starts with current permissions.

These packages are separate review builds. This candidate does not change
the public Homebrew catalogs, move settings, or replace installed apps.
Existing desktop and Android installations keep their current identities.

Full candidate builds include both Homebrew catalogs and all four packages
in the homebrew-catalogs artifact for review before publication.
