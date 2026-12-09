# Working on Caretaker Kit

Caretaker Kit is an optional UE4SS host for The Last Caretaker. Each consumer ships a private copy of the Lua SDK. Authors integrating it into another repository should start with the [consumer integration workflow](docs/developers/ai-integration.md).

## Keep the public contract and examples current

- **Update documentation and usage examples in the same change** whenever you change the public API, SDK, negotiated capabilities, lifecycle, settings or persistence semantics, errors, defaults, supported environments, or package layout. Update the matching SDK header/comments, reference, guides, and any affected player or maintainer instructions. Include a working code example of new or changed behavior. For an incompatible change, show migration from the previous form and the behavior on older hosts or SDKs.
- Verify signatures, return values, limits and compatibility against `sdk/CaretakerKitClient.lua`, `sdk/CaretakerKitIni.lua` and the implementing host code. Keep the API reference and capability matrix discoverable from the developer index. Treat wire helpers and host internals as implementation details. [Developer guides](docs/developers/README.md)
- Keep runnable examples under `demos/` and reusable recipes and fixtures under `docs/developers/examples/`. Update their expected observable results and focused tests when the contract changes. Include new files in the developer archive. Keep the documented paths and links usable from both a checkout and the extracted package.
- Write documentation, comments and source examples in English. Put translated UI text in the appropriate catalogs. Preserve translation keys, placeholders and stable consumer IDs.
- Use `project.json` for release versions, reference game build and UE4SS revision. Update the affected version labels, embedded copies and release notes when versions change. Use capabilities for runtime decisions. Keep unverified behavior identified in the test record.

## Validate and publish

From a source checkout, run `python tools/build.py`, `python tools/build.py --player`, `python tools/build.py --sdk` and `python -m unittest discover -s tests -v`. Exercise affected example files, including standalone and hosted routes, and inspect the SDK ZIP. Record in-game checks separately with the tested versions. Use Conventional Commits and preserve SDK migration footers when squashing. [Build instructions](docs/maintainers/README.md) · [Versioning and releases](docs/maintainers/releases.md)

Publish the framework first. After the updated PaintManager is released and its integration source is public, update the framework documentation with its GitHub repository and permanent links to the released implementation. Add subsequent mods when their integration source is public. Follow the [integration listing procedure](docs/maintainers/README.md#listing-published-integrations).
