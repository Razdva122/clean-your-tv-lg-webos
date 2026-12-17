# Clean Your TV 1.34.1135 diagnostic build

This unpublished build contains cytv 0.28.135 and the read-only status
change from [#1135](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1135).
Stable downloads remain at 1.34.0. The Root setup failure in #410 remains open.

Use the same saved Root Beta profile. On Linux x64 run only the following
command from the folder containing the extracted executable.

```sh
./cytv status --read-only --edition root --root-variant node012-beta --no-discovery
```

The status shows the last saved provisioning stage. An optional
`unbound_finalize_failure` can predate the current attempt. Neither field
authorizes another setup or removal. Leave the saved operation intact.
