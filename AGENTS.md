# Working on Caretaker Kit

Caretaker Kit is an optional UE4SS host for The Last Caretaker. Each consumer ships a private copy of the Lua SDK. Authors integrating it into another repository should start with the [consumer integration workflow](docs/developers/ai-integration.md).

## Keep the public contract and examples current

- **Update documentation and usage examples in the same change** whenever you change the public API, SDK, negotiated capabilities, lifecycle, settings or persistence semantics, errors, defaults, supported environments, or package layout. Update the matching SDK header/comments, reference, guides, and any affected player or maintainer instructions. Include a working code example of new or changed behavior. For an incompatible change, show migration from the previous form and the behavior on older hosts or SDKs.
- Verify signatures, return values, limits and compatibility against `sdk/CaretakerKitClient.lua`, `sdk/CaretakerKitIni.lua` and the implementing host code. The API reference is one short article per call under `docs/developers/api/`, so a reader loads only the call they need. Put a new call in its own article with its signature, results, failure reasons, limits, capability and example, and add a row for it to the index in `docs/developers/api.md`. Change an existing call in its article. Keep the index a list of pointers. Treat wire helpers and host internals as implementation details. [Developer guides](docs/developers/README.md)
- Keep runnable examples under `demos/` and reusable recipes and fixtures under `docs/developers/examples/`. Update their expected observable results and focused tests when the contract changes. Include new files in the developer archive. Keep the documented paths and links usable from both a checkout and the extracted package.
- Write documentation, comments and source examples in English. Put translated UI text in the appropriate catalogs. Preserve translation keys, placeholders and stable consumer IDs.
- Use `project.json` for release versions, reference game build and UE4SS revision. Keep embedded copies consistent and use capabilities for runtime decisions. GitHub Actions generates the release changelogs from commit messages. Keep documentation focused on how to use, test and maintain Kit. Put observations from a particular run in the CI output or the relevant issue.

## Prepare each release on develop

1. Fetch the latest remote branches. At the start of a release cycle, verify that `develop` contains the latest `main`. [CI and release](docs/maintainers/releases.md#keeping-develop-current) normally creates or updates `develop` automatically. If it is missing, create and publish it from `main`. If synchronization stopped, preserve pending work and resolve any conflicts in a PR targeting `develop`.
2. Branch each change from the current `develop`. Open every feature, fix, SDK and documentation pull request against `develop` and merge it there after the checks pass.
3. [Prepare release PR](docs/maintainers/releases.md#release-pull-request) opens or refreshes one pull request from `develop` into `main`. Reuse it and keep manual notes outside the generated preview. When the full release is ready for publication, validate the combined changes and use a merge commit to preserve individual Conventional Commits and SDK footers. A push to `main` triggers automated release processing.

## Validate and publish

From a source checkout, run `python tools/build.py`, `python tools/build.py --player`, `python tools/build.py --sdk` and `python -m unittest discover -s tests -v`. Exercise affected example files, including standalone and hosted routes, and inspect the SDK ZIP. Report the tested versions when sharing an in-game result. Use Conventional Commits and preserve SDK migration footers when squashing. [Build instructions](docs/maintainers/README.md) · [Versioning and releases](docs/maintainers/releases.md)

List consumer mods once their integrations are released and their source is public. Follow the [integration listing procedure](docs/maintainers/README.md#listing-published-integrations).
