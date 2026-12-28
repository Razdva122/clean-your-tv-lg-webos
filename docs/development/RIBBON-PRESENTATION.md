# Ribbon presentation

The standard Root build embeds a service-free Ribbon popup recipe alongside
the screensaver recipe. The installer and compatible updaters reconstruct both
from verified Home resources. Ribbon uses Root's graphics variant and shares
the visible card order from the canonical Home at each launch. The canonical
window owns profile restoration, settings, editing and the startup wallpaper.
A popup Back hides the window and returns focus to the existing application.
See the [routing conditions and C3 cases](../../root-edition/ribbon/README.md).

## No-root installer and Home routing

The current No-root installer uses the canonical Home window for both
presentations. The matching hidden Ribbon package is retained for compatibility.
The default popup can draw an overlay over eligible content. The optional
[Developer Mode card](INSTALLER-SETTINGS.md#full-screen-home) always draws
full Home after the same physical launch validation. Back closes the card.
See [launch evidence](INSTALLER-DIAGNOSTICS.md#no-root-home-launch-evidence)
for the limits of automated observations.

### Earlier two-window implementation

The desktop installer selects a hidden service-free Ribbon IPK at the same
resolution and version as Home. It personalizes both from the same TV app
inventory. The install receipt includes the popup and its expected files, so
a retry can resume the original install and full removal can account for it.
The Homebrew No-root payload uses the same package builder.

Full Home handles startup, wallpaper and the saved card layout. On a physical
Home press, the No-root Helper supplies a fresh foreground observation for that
activation. The canonical Home passes its layout to the popup. A short Back
from ordinary popup navigation returns focus to the underlying application.
The popup edits the canonical layout through Home. The signed No-root Home
package includes the recipe its compatible System Updater uses to install or
roll back the matching popup. Hardware acceptance for that path is tracked
separately from the desktop install.

The No-root popup checks that its launch belongs to the running Helper session
before showing cards. Stop and watchdog recovery invalidate that session.
The candidate C3 check must exercise the popup caller on webOS, a physical
Home and Back in the YouTube catalog, and Stop while a popup launch is pending.

In the development run on 2026-11-29, before the popup session check was
added, the macOS arm64 CLI installed No-root Home and Ribbon 1.23.4
with Helper 0.11.2 in one operation on a clean LG OLED55C3RLA (firmware
43.21.71, SDK 11.2.0) using the saved Root SSH connection. The installed
1080p popup metadata and renderer matched the bundled files. After settings
restoration, full Home displayed the saved wallpaper and all 35 cards in
order. With the YouTube catalog open, the Magic Remote Home test showed the
35-card popup above YouTube for at least 3.5 seconds. One network Back
dismissed it. Before and after captures showed the same focused recommendation.
This device run covered the desktop CLI and the 1080p variant.

## Historical published single-Home contract

This is the published single-Home contract from v1.8.2. Historical prototype and device
observations retain their original scope in dated acceptance records.

### Native host

Both editions use their existing application identity and an ordinary persistent
CARD window, as in v1.7.1. Ribbon changes layout and the Home wallpaper, not native
window type. There is no companion application, extra component, cross-app
profile transport or new installer protocol.

The former global OVERLAY metadata and transient presentation ownership are
removed from the canonical Home path. CSS full/overlay state cannot substitute
for the native window contract. A normal launch/relaunch must not toggle or
forcibly close Home. Launching another application uses platform app switching;
Home does not request its own close merely because foreground changes.

Normal menus, settings and card-editing keep their existing navigation priority.
Explicit Helper Stop/emergency, independent watchdog cleanup and Root recovery
retain their own bounded control and key-release behavior. They are not theme
presentation actions.

### Appearance and media

Theme and personal-wallpaper restoration run concurrently. Presentation,
activation where required and updater health still wait for both validated
appearance barriers. Optional video preparation does not delay the first Home
appearance. Theme recovery and saved-personal-wallpaper ownership remain intact.

Ribbon always uses Home's own background. It does not expose an external player
or HDMI surface. The Home decoder path therefore follows the ordinary foreground
CARD lifecycle, not an underlay snapshot or a synthetic content:false response.
Visibility and focus suspension still detach media and release its resources.

The known built-in Black Hole 4K stream can use the existing independently
hash-verified packaged MSE route before an unrelated native cache acquisition.
Other media retain normal validated transport. Unsupported or failed playback
uses the existing supported fallback or a static poster; never an unchecked URL
or an undefined media handle. Package/video hashes, decoded dimensions,
first-frame handoff, cancellation and stale-callback fences remain required.

### Verification and acceptance

Compare native manifests and launch/lifecycle behavior with v1.7.1. Exercise the
actual compiled Root and No-root interfaces as CARD hosts. A browser clock does
not verify the TV compositor's lifetime; device persistence and responsiveness
must be observed on the exact versioned candidate. Cover settings/editing,
Home/app transitions, retained profile, wallpaper/input ownership, Stop/emergency,
standby and update/rollback. Host-only results never establish TV acceptance.

The discarded two-host/four-component proposal requires no package, permission,
provisioning or Supervisor change in this candidate.
