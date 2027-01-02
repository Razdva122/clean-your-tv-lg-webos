# Ribbon presentation

Root and No-root use a Home CARD and a separate, service-free Overlay.
The CARD owns preferences, app discovery, artwork, editing and the full
wallpaper. It checks the companion identity, version and window type before
accepting Ribbon. If the companion is missing, keep the current selection
and repair the installation. A saved Ribbon layout can still open in Home.

## Home routing

Startup opens the CARD. With Ribbon enabled, Home can open the Overlay over
the current application. Back dismisses it without launching another app.
Settings and editing return to the CARD. Desktop native Root and C1 retain
their Home key handling. Home Chooser and No-root Helper have separate
routing owners. A theme cannot change permissions or install a companion.

## Verification

Check the visible primary-display layers as well as the foreground app.
An Overlay can leave the underlying application reported as foreground.
Confirm appearance, focus, repeated Home, Back, editing, application
switching, startup and wake on the selected packages. A successful launch
response alone does not establish that the panel appeared.

See [Root packaging and browser checks](../../root-edition/ribbon/README.md),
[No-root installation](NO-ROOT-DESKTOP-SPLIT.md) and
[No-root updates](../../homebrew/SPLIT-OTA.md).
