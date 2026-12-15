# Clean Your TV 1.34.1115 device test

This unpublished installer (cytv 0.28.7) combines PRs #1108 through #1115. The current stable release remains 1.34.0.

No-root changes cover obsolete launch requests, Home launch timing, wake transitions, and a fullscreen Pause request on webOS 5. Root changes cover recovery payload verification, saved activation failure categories, Home Chooser selection and settings, a live registration check before removal, C3 Home resumption, and interrupted Beta cleanup.

Physical TV confirmation is pending. The initial activation failure in #1089 and the cause of the system restart reported on #1085 remain under investigation. Do not trigger a reinstall to reproduce a restart. Follow the instructions in your own issue.
