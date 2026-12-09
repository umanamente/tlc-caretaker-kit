# 0021. Independent host and SDK versions in GitHub Releases

Status `Accepted`. [Release procedure and local verification](../releases.md)

**Context and alternatives.** Players update the host when its menus, controls or game integration change. Mod authors vendor the SDK and need to know when to update their private copy. A shared version would make a menu fix look like an SDK update. Separate GitHub Releases would give the two components independent schedules, but authors would need to find the SDK associated with a particular host. The last internal baseline was host `0.16.0` with SDK `0.14.1`. [Project manifest](../../../project.json) · [ADR 0020, release artifacts](0020-release-artifacts.md)

**Decision.** Publish one GitHub Release per host version. Attach `CaretakerKit-<hostVersion>-player.zip` for players and `CaretakerKit-SDK-<clientVersion>.zip` for authors. Publish only the player ZIP on Nexus Mods. Send mod authors to the [latest GitHub Release](https://github.com/umanamente/tlc-caretaker-kit/releases/latest) for the SDK. Tag each host release as `vX.Y.Z`. When an SDK version first ships, also tag that release commit as `sdk-vA.B.C`. Start the public release series at `v1.0.0` and `sdk-v1.0.0` in `tlc-caretaker-kit`.

### Version rules

After CI passes on the release branch, GitHub Actions analyses Conventional Commits since the last tag for each component. Use the highest applicable bump for each component in the release.

| Commit | Host bump | SDK bump |
|---|---|---|
| `fix(menu)`, `perf(wheel)` or a host fix revert | Patch | None |
| `feat(wheel)` | Minor | None |
| Breaking host change marked with `!` or a `BREAKING CHANGE:` footer | Major | None for a host-only change |
| `fix(sdk)`, `perf(sdk)` or an SDK fix revert | At least patch | Patch |
| `feat(sdk)` | At least patch | Minor |
| Breaking SDK change, e.g. `feat(sdk)!` | At least patch | Major |
| `docs(sdk)` | None | Queue the edit for the next SDK ZIP |

Every SDK release also ships a host release because the host embeds the Lua client. Removing a Lua method used by authors calls for an SDK major. If the host also drops support for previously shipped clients, record that host change as breaking as well. Runtime feature checks continue to use negotiated capabilities. [ADR 0005, compatibility diagnostics](0005-compatibility-diagnostics.md)

Check pull requests that change either distributed Lua module for an SDK release classification, including the commit message that will survive a squash merge. A mixed SDK and host commit can specify the host bump with a `Host-Change:` footer. A documentation correction that needs immediate distribution can explicitly request an SDK patch with `fix(sdk)`.

### SDK distribution and changelog

Give each SDK version one immutable ZIP. On a host-only release, download the ZIP from the host release that introduced that SDK version, verify its SHA-256 and attach those same bytes. For example, a menu fix taking Kit from `1.0.0` to `1.0.1` would carry forward `CaretakerKit-SDK-1.0.0.zip` with the same checksum.

Build the SDK ZIP with a dedicated `python tools/build.py --sdk` target. Include both Lua modules, the MIT license, a root README explaining what to copy, the SDK changelog, the developer guides under `docs/developers/`, the runnable examples and fixtures those guides use, and the icon catalog. Keep the existing prototype and integration bundles available for local development. [SDK contents](../../../sdk/README.md) · [Developer guides](../../developers/README.md)

Maintain `CHANGELOG.md` for the host and `sdk/CHANGELOG.md` for SDK consumers. Generate the SDK entries from changes since the preceding SDK tag, including migration instructions for breaking changes. Each host release note names the bundled SDK version and states whether the SDK changed.

### Implementation and acceptance plan

1. Establish the starting tags. Adapt the release planning used by PaintManager and Ship Net Automation to calculate both bumps. Stamp `project.json`, the corresponding Lua version constants and headers, and the affected changelog sections. Set the public `sdkUrl` to the versioned SDK asset.
2. Build both packages and inspect their contents before publication. Compare the embedded client with the released client, verify SHA-256, and follow the quick start and example links from an extracted SDK ZIP.
3. Push the tested release commit and its tags together. Publish the verified assets. A retry for an existing tag must complete missing uploads and verify existing assets using the versions already recorded.
4. Exercise a host-only fix followed by an SDK fix. For the first release, verify that the player ZIP changes and the SDK ZIP has the previous checksum. For the second, verify the SDK patch version in both packages, the new SDK changelog entry and the download link in the host manifest.
