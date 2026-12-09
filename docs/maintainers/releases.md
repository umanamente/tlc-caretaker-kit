# Releasing Caretaker Kit

The GitHub Release carries a player ZIP named for the host and a developer ZIP named for the SDK. Each release note identifies the bundled SDK and gives the SHA-256 of both downloads. The root changelog describes host releases. The SDK changelog travels inside the developer ZIP. [Release decision](adr/0021-independent-host-and-sdk-releases.md)

## Commits and versions

Use a Conventional Commit subject. Examples include `fix(menu): restore the selected tab`, `feat(wheel): add a layout` and `fix(sdk): preserve an empty INI value`. Fixes, performance improvements and reverts produce a patch. Features produce a minor version. An exclamation mark before the subject colon or a `BREAKING CHANGE:` footer produces a major version.

Use the exact `sdk` scope for distributed Lua changes. An SDK release also bumps the host by at least a patch. For a mixed change, record one commit per component or add a `Host-Change: minor` or `Host-Change: major` footer to the SDK commit. For example, `feat(sdk): add range sliders` with `Host-Change: minor` releases a minor version of both components. Each component takes its highest applicable bump. For squash merges, keep the checked PR title and footers in the resulting commit. Describe how to migrate in a `BREAKING CHANGE:` footer on a breaking SDK commit.

`docs(sdk)` queues a guide or example update for the next SDK release. Use `fix(sdk)` for a documentation correction that needs immediate distribution. Each host-only release reuses the original SDK ZIP, including the original guides. The workflow checks its digest against the checksums stored at the originating host tag.

## Local verification

1. Install the packages in `requirements-dev.txt` into a Python 3.12 environment. The browser tests use Chrome, Edge or Chromium. The compatibility tests read the frozen pre-release host and SDK from `tests/fixtures/host-0.7.6/`. The release CLI tests use Git in temporary repositories.
2. Run `python -m unittest discover -s tests -v`, `python tools/build.py`, `python tools/build.py --player` and `python tools/build.py --sdk`. The release tests use disposable local repositories.
3. Run `python tools/release.py plan` to preview both bumps without stamping files. Before the initial tags exist, `plan --bootstrap` previews the versions from `project.json`.

## First publication and subsequent releases

The intended repository name is `tlc-caretaker-kit`. The first public host and SDK versions are both `1.0.0`, with release tags `v1.0.0` and `sdk-v1.0.0`.

On the default branch, choose **CI and release → Run workflow → bootstrap** when ready for the first public release. Ordinary pushes run CI before that point. Bootstrap uses the current manifest versions, sets the SDK download URL, verifies both archives, and pushes a release commit with its host and SDK tags atomically. The release job needs permission to write contents and to push the release commit and tags. The workflow uses the repository's actual default branch.

After bootstrap, a successful push check on the default branch calculates releases automatically. The workflow stamps the versions and changelogs, tests the stamped source and records both asset hashes in `release-checksums.txt` in the release commit. A draft becomes public once both downloads have been read back and verified. The SDK tag points to the host release commit that first shipped that SDK version.

To resume after tags have been pushed, select **resume** on the default branch and supply the existing host tag, for example `v1.0.0`. The workflow checks out that tag, verifies its packages against the recorded hashes, supplies missing assets and verifies existing downloads. A checksum mismatch stops publication. For an offline rehearsal of a host-only release, `package --sdk-archive <original-sdk.zip>` reads a local copy and performs the same origin and digest checks.
