# Calling conventions, IDs and labels

Read this once before using any call. [API index](../api.md)

Use a dot on namespace functions (`mod.actions.register`, `mod.ui.image`) and a colon on object methods (`mod:disconnect()`, `group:get("enabled")`). An action reference is a local action ID string or its **current action registration**. A binding handle and an action handle serve different purposes. Use the same private client to create and invoke them.

IDs are 1–64 ASCII letters, digits, underscores, periods or hyphens, starting with a letter or digit. Keep identifiers stable across versions.

Public labels are nonempty, control-free UTF-8 up to 160 bytes. Use a literal string, a `{fallback="…"}` table or a live label from `L:key(...)`. [Live labels](i18n-catalog.md)

The optional host and each mod run in separate Lua states. Handlers run in the owning mod. Make Unreal calls on its game thread.

Most calls return a value or handle on success and `nil, reason` on failure. Each article lists the reasons of its call. [Diagnostic statuses](../troubleshooting.md)
