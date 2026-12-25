# `mod.ui.setCategory(category, nested)`

Suggests where the mod appears in the Mod Settings list. [API index](../api.md)

Call it after `connect`. Pass a built-in category ID or your own `{id=…, label=…}` table. The optional `nested` table has the same form and adds one nested level. Pass `nil` to clear the suggestion. Returns `true` or `nil, reason`, for example `invalid_category` or `disconnected`.

Kit translates the headings of its built-in categories. Choose one of them when it fits, so mods by different authors share a heading.

```lua
if mod.ui.setCategory then assert(mod.ui.setCategory("power")) end
```

| ID | English heading | Typical mods |
|---|---|---|
| `interface` | Interface & HUD | HUD panels, markers, radars, maps |
| `character` | Character & skills | Movement, health, skills, camera, clothing |
| `inventory` | Inventory & storage | Stack sizes, storage, hauling, sorting |
| `crafting` | Crafting & production | Recipes, fabricators, production, recycling |
| `building` | Building | Build grids, placement, structures, decoration |
| `power` | Generators & batteries | Generators, turbines, batteries, charging |
| `wiring` | Cables & sockets | Cables, sockets, extenders, wireless links |
| `fluids` | Fluids & heating | Pumps, tanks, water, fuel, heaters |
| `ship` | Ship | Autopilot, hull, mooring, winches, cranes |
| `transport` | Transport & portals | Rockets, small vehicles, portals, teleports |
| `salvage` | Salvage & fishing | Nets, fishing, loot, resources |
| `creatures` | Creatures & companions | Sea life, drones, robots, pets |
| `weapons` | Weapons & defense | Weapons, turrets, mines, armor |
| `world` | World & weather | Weather, day and night, locations |
| `visuals` | Graphics & sound | Paint, textures, lighting, sound |
| `tools` | Tools & cheats | Developer menus, item spawners, utilities |

For a group of your own mods, pass a stable ID and a label. Mods with the same ID share the category even when their authors differ, so start the ID with your author name. IDs ignore case. The label accepts text up to 160 bytes or a `mod.i18n` key. Use the same label in each mod.

```lua
assert(mod.ui.setCategory({ id = "author.mods", label = "Author's Mods" }))
```

The second argument places the mod in a nested category, inside a built-in one or your own. Kit supports one nested level.

```lua
assert(mod.ui.setCategory("wiring", { id = "author.sockets", label = "Longer sockets" }))
```

A mod without a category, or with a built-in ID this Kit does not know, appears under **Uncategorized**. The category is a starting point: players can move and reorder mods, rename categories and add their own. Kit keeps a player's placement when you change the suggestion. Set `modName` in `connect` for the name shown in the list.

Support is negotiated as `ui/1/modCategories`. Older hosts show the mod in a plain list. When supporting an embedded SDK without this call, check for `mod.ui.setCategory` first, as in the first example.
