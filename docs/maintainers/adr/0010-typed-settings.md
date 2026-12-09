# 0010. One typed schema for settings and validation

Status `Accepted`.

**Context and alternatives.** Hand-built forms and toggle actions forced each mod to keep display, validation and stored values in sync. Cycling a setting repeatedly to reach a selected value could apply intermediate states.

**Decision.** Declare typed fields, defaults, limits and choices with `settings.define`. The host builds the form from the schema. SDK calls and form edits validate the same values and apply changes by field ID.

**Consequences and verification.** A simple mod needs one declaration for its API and editor. Existing action-based integrations can identify a replacement via `legacyAction` to prevent duplicate controls. [Settings API](../../developers/README.md#settings)
