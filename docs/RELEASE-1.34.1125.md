# Clean Your TV 1.34.1125 device test

This unpublished build of the draft branch includes #1125 for #1089. The current stable release remains 1.34.0.

The desktop installer (cytv 0.28.125) checks input readiness during Root diagnostics even with a pending activation. The bundled Root runtime filters the Magic Remote cursor notification when checking for held buttons. Real buttons and IR still block startup.

For #1089, leave LG Home active and use Diagnostics only. Save the diagnostic report. Do not retry activation, resume recovery or install packages. Running diagnostics does not update the TV runtime. The original device cause remains unconfirmed.
