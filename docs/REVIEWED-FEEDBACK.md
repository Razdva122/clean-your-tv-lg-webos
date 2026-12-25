# Reviewed Apple Silicon feedback builds

This opt-in path is for an unfrozen release/next. It produces one preliminary
macOS ARM64 desktop ZIP. The Finder version in the extracted app is the exact request
label. For example, 1.34.1142 and 1.34.1144 have distinct CFBundleVersion values
134.11.42 and 134.11.44. Contents/Info.plist also records CYTVFeedbackSource
and CYTVInstallerVersion. The installer itself still reports its component
version. Only the feedback workflow relabels the app, signs it ad hoc and
rechecks the extracted ZIP before upload.
Continue to use [the release process](RELEASE-FLOW.md) for release validation,
other platforms, signing and publication.

## Request a build

1. Check the integrated product PR, its checks and any existing build for the
   same change. Record the current release/next tip as 40 lowercase hex digits.
2. Create a same-repository branch at that tip. In one commit add exactly
   `.github/feedback/<version>.json` using an unused three-part numeric label
   above stable (major 1–99, minor 0–99, patch 0–9999). Use the following canonical UTF-8 format with one final LF.
   Replace the example SHA with the actual tip.

   ```json
   {"source": "0123456789abcdef0123456789abcdef01234567", "platform": "macos-arm64"}
   ```

3. Open a normal PR into release/next. Include feedback notes, the related issue,
   source PR, CI links and test limits in its description. Review the single
   addition and the source. Wait for required checks. Use a merge commit attributed to
   the repository owner. An authorized connector acting as the owner can
   perform the merge within a previously delegated scope. This checks identity
   and does not prove a human clicked Merge. A distinct bot account fails. If the base moves,
   recreate the request on the new reviewed tip before merging. Do not squash.
4. Check **Reviewed Mac feedback** for the merge SHA. The request job runs the
   previous tip's verifier. It requires an owner push, the exact merge parents,
   identical request-head and merge trees and a matching GitHub merged PR.
   Missing API access, stale requests, extra changes and repeat attempts fail
   closed. Keep the request file for audit. A deliberate replacement needs a
   new reviewed request with a new label.
5. Require successful validation and desktop jobs and an actual artifact.
   Match its source suffix to the first parent, verify the outer Actions
   digest and compare the inner ZIP SHA-256 to the step summary. Check payload
   provenance before sharing. A skipped run cannot serve as evidence.

## Trust boundary

This assumes trusted maintainers of release/next and the workflow definitions.
The repository currently allows direct writes to release/next. This gate
rejects direct request pushes but cannot stop a writer from replacing the
workflow itself. Enforce branch rules separately if that threat is in scope.
Only GitHub's job-scoped read token is needed. No dispatch, credentials supplied
by users, signing secrets, publication or candidate receipt are involved.
A GitHub App able to create ordinary branches and PRs can propose JSON requests.
Installing this workflow initially also needs permission to change workflows.
A GitHub Actions token that suppresses push events cannot trigger this path.

## Connector evidence and limits

[PR 1142](https://github.com/Razdva122/clean-your-tv-lg-webos/pull/1142) was
merged through the connected tool. Its [push run](https://github.com/Razdva122/clean-your-tv-lg-webos/actions/runs/50214123282)
reports the same owner ID for actor and triggering_actor as the PR's merged_by.
The original push payload's sender is unavailable from those records. Keep the
sender check. Confirm it on the first authorized request before promising
unattended operation. A request must still go through a normal PR and CI.
