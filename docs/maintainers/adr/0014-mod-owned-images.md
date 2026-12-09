# 0014. Mod-supplied icons and row illustrations

Status `Accepted`.

**Context and alternatives.** Hard-coded icons only covered known mods. Requiring every mod to ship an image would burden simple integrations. Variable-width artwork displaced titles, and missing images left inconsistent spacing.

**Decision.** Accept a built-in icon ID or a bounded image from the declaring mod's directory. Allow optional illustrations on individual settings rows. Fit icons proportionally into a fixed cell and render an outline ring when a mod icon is missing or unusable.

**Consequences and verification.** A new mod can supply its own identity without a host release. Names align for built-in, custom and missing images. Older clients can still show the page and actions. [Image API](../../developers/README.md#mod-icons-in-the-settings-list)
