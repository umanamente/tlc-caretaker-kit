# Releasing Caretaker Kit

Every GitHub Release carries both the player ZIP named for the host and the developer ZIP named for the SDK, including host-only updates. Nexus Mods carries only the player ZIP. Direct mod authors to **Assets** in the [latest GitHub Release](https://github.com/umanamente/tlc-caretaker-kit/releases/latest). Each release note identifies the bundled SDK and gives the SHA-256 of both downloads. The root changelog describes host releases. The SDK changelog travels inside the developer ZIP.

## Commits and versions

GitHub Actions maintains both changelogs from Conventional Commit messages on the default branch. On a successful push without a release, it refreshes the **Unreleased** sections. A release commit moves the relevant entries under the new version and retains earlier releases. Host-only releases keep pending SDK entries in the repository and distribute the original tagged SDK archive. To preview the pending entries locally, run `python tools/release.py changelog`.

Bootstrap reads the repository's commit history. The first SDK entry set includes commits that touched the SDK, its developer guides or demos. After the first SDK tag, use the `sdk` scope for SDK changes. The workflow excludes its own changelog and tagging commits from the notes.

Use a Conventional Commit subject. Examples include `fix(menu): restore the selected tab`, `feat(wheel): add a layout` and `fix(sdk): preserve an empty INI value`. Fixes, performance improvements and reverts produce a patch. Features produce a minor version. An exclamation mark before the subject colon or a `BREAKING CHANGE:` footer produces a major version.

Use the exact `sdk` scope for distributed Lua changes. An SDK release also bumps the host by at least a patch. For a mixed change, record one commit per component or add a `Host-Change: minor` or `Host-Change: major` footer to the SDK commit. For example, `feat(sdk): add range sliders` with `Host-Change: minor` releases a minor version of both components. Each component takes its highest applicable bump. For squash merges, keep the checked PR title and footers in the resulting commit. Describe how to migrate in a `BREAKING CHANGE:` footer on a breaking SDK commit.

`docs(sdk)` queues a guide or example update for the next SDK release. Use `fix(sdk)` for a documentation correction that needs immediate distribution. Each host-only release reuses the original SDK ZIP, including the original guides. The workflow checks its digest against the checksums stored at the originating host tag.

## Local verification

1. Install the packages in `requirements-dev.txt` into a Python 3.12 environment. The browser tests use Chrome, Edge or Chromium. The compatibility tests read the frozen pre-release host and SDK from `tests/fixtures/host-0.7.6/`. The release CLI tests use Git in temporary repositories.
2. Run `python -m unittest discover -s tests -v`, `python tools/build.py`, `python tools/build.py --player` and `python tools/build.py --sdk`. The release tests use disposable local repositories.
3. Run `python tools/release.py plan` to preview both bumps without stamping files. Before the initial tags exist, `plan --bootstrap` previews the versions from `project.json`.

## First publication and subsequent releases

Tag the host as `vX.Y.Z` and the SDK as `sdk-vA.B.C`. Bootstrap takes both starting versions from `project.json`.

On the default branch, choose **CI and release → Run workflow → bootstrap** when ready for the first public release. Ordinary pushes run CI before that point. Bootstrap uses the current manifest versions, sets the SDK download URL, verifies both archives, and pushes a release commit with its host and SDK tags atomically. The release job needs permission to write contents and to push the release commit and tags. The workflow uses the repository's actual default branch.

After bootstrap, a successful push check on the default branch calculates releases automatically. The workflow stamps the versions and changelogs, tests the stamped source and records both asset hashes in `release-checksums.txt` in the release commit. A draft becomes public once both downloads have been read back and verified. The SDK tag points to the host release commit that first shipped that SDK version.

To resume after tags have been pushed, select **resume** on the default branch and supply the existing host tag, for example `v1.0.0`. The workflow checks out that tag, verifies its packages against the recorded hashes, supplies missing assets and verifies existing downloads. A checksum mismatch stops publication. For an offline rehearsal of a host-only release, `package --sdk-archive <original-sdk.zip>` reads a local copy and performs the same origin and digest checks.

## Release pull request

**Prepare release PR** runs on pushes to `develop`. It opens one pull request into `main` when the branch has pending changes. Later pushes refresh the release versions, change summaries, included PRs and recorded game checks in that PR. A plain synchronization with no pending changes skips PR creation. The preview also lists documentation-only changes while no version bump is planned.

Keep manual notes outside the `caretaker-kit:release-preview` comment markers. The job preserves a custom title and never approves or merges the PR. If the branches diverge, synchronize them to restore the version preview. After the workflow has reached the default branch, you can also select **Run workflow** on `develop` to refresh the preview.

In **Settings → Actions → General**, enable **Allow GitHub Actions to create and approve pull requests**. Leave default permissions read-only. This job requests read access to contents and write access to pull requests. If GitHub asks for approval of the CI run on a bot-created PR, inspect the changes and select **Approve workflows to run**.

Release CI checks the individual commits with `tools/release.py plan`. Other PRs still check the proposed squash message. When publishing, use **Create a merge commit** to retain the history. The push to `main` runs the release and synchronization jobs.

## Keeping develop current

After a successful default branch check, **CI and release** records the final commit, including any version or changelog update made by the workflow. The synchronization jobs use that commit even if publishing the archives needs a retry. They run independently of the Nexus upload.

If `develop` is missing, the workflow creates it. If it is behind, the workflow fast-forwards it. If it already contains the release commit, the jobs have nothing to push.

When the branches diverge, **check-develop** runs the tests and all three builds on the merged files with read-only permissions. **sync-develop** verifies the same parent commits and file tree before pushing a merge commit to `develop`. A newer default branch commit supersedes the old run.

If the merge conflicts, check the file list in **check-develop**. Create a branch from the latest `develop`, merge `main` into it, resolve the conflicts and open a PR against `develop`. Use a merge commit to preserve both histories. If `develop` moved during validation, repeat the integration from its new tip and run the checks again.

## Nexus Mods player file

For the first release, take `CaretakerKit-<hostVersion>-player.zip` from the verified GitHub Release and add it to the Caretaker Kit page as its Main File. The developer SDK, demos and offline guides are available together in the SDK ZIP on GitHub.

To enable subsequent Nexus uploads, set the repository variables `NEXUSMODS_MOD_ID` and `NEXUSMODS_FILE_ID` to the Nexus API IDs of this mod and its player Main File. Set `NEXUSMODS_API_KEY` as a secret in the `nexus` environment. The job runs after GitHub publication when the repository file ID is configured. It downloads the exact player asset from that tag, checks its SHA-256 and uploads it as the new main version. Resuming the same release skips an existing main version. A newer main version prevents a downgrade.

The Nexus job verifies the main file and synchronizes the changelog from the tagged host release after upload, including when the file is already present. Existing changelog lines are preserved. To restore changelogs without building, tagging or uploading packages, run **CI and release → Run workflow → changelog** on the default branch. Leave the tag blank to restore all published host versions, or enter one existing tag.

Set `testTarget` in `project.json` to the target game version, Steam BuildID and UE4SS revision. After a successful in-game test, record the tested environment under `gameplayTests` for the intended host release, for example:

```json
{"hostVersion": "1.5.0", "gameVersion": "Update 8", "steamBuild": 27464364,
 "ue4ssCommit": "527a483b", "date": "2026-12-23"}
```

Use observed values and record multiple entries when testing multiple environments. CI generates compatibility notes from the target and the test records matching the host version. A missing test record is reported explicitly. CI's automated tests do not count as an in-game test.

The `historicalPreReleaseChecks` entries preserve recovered notes about tests of earlier release candidates. The Nexus changelog workflow includes those notes alongside the tagged release's target and recorded test status.
