# 0011. Adapters and explicit import for existing configs

Status `Accepted`.

**Context and alternatives.** Moving every mod to JSON would strand existing settings. Embedding every config parser in the core SDK would increase the cost for all consumers.

**Decision.** Use local JSON by default. Authors can retain an existing source through `read` and `apply`, or use `settingsFile` with a codec. Ship INI as an optional file. An author can opt into a one-time validated import when the target JSON and its backup are absent.

**Consequences and verification.** Mapped INI edits preserve unrelated keys, comments and line endings. Import retains the source for rollback. Malformed or newer documents are left for recovery. [Existing files and import](../../developers/README.md#existing-files-and-one-time-import)
