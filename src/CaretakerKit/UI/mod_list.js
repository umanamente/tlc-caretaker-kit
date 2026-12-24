// The mod list in Mod Settings. Authors suggest categories, the player owns the layout.
// Entries are "m:<modId>" for mods and "c:<categoryId>" for categories. Categories nest one level.
// IDs from mods start with a letter or digit, so a leading underscore marks Kit and player categories.
(() => {
  "use strict";
  const FAVORITES = "_fav", UNCATEGORIZED = "_none", ROOT = "_root", PLAYER = "_p";
  const collator = new Intl.Collator(document.documentElement.lang || "en", {numeric:true, sensitivity:"base"});
  const byId = id => document.getElementById(id);
  const keyOf = entry => entry.slice(2);
  const isMod = entry => entry[0] === "m";
  const fixed = id => id === FAVORITES || id === UNCATEGORIZED;

  // What the player changed. IDs of absent mods and categories stay for when they return.
  const layout = {favorites:[], placed:new Map(), order:new Map(), names:new Map(), parents:new Map(), closed:new Set()};
  let unsaved = false, changed = () => {};
  // What is on screen, derived from the installed mods and the layout.
  let ui, menu, mods = new Map(), boxes = new Map(), declared = new Map(), root = [];
  const peek = new Set(); // Collapsed categories opened to show a mod, without changing the layout.
  let query = "", search, renaming, editor, popup, drag, revealed;

  function node(tag, cls, text) {
    const result = document.createElement(tag);
    if (cls) result.className = cls;
    if (text !== undefined) result.textContent = text;
    return result;
  }
  function control(cls, text, title, activate) {
    const result = node("button", cls, text);
    result.type = "button";
    if (title) { result.title = title; result.setAttribute("aria-label", title); }
    result.onclick = activate;
    return result;
  }

  function load(text) {
    let raw;
    try { raw = JSON.parse(text); } catch { raw = null; }
    const strings = list => Array.isArray(list) ? [...new Set(list.filter(id => typeof id === "string"))] : [];
    const pairs = (value, read) => new Map(Object.entries(value && typeof value === "object" ? value : {})
      .map(([key, item]) => [key, read(item)]).filter(([, item]) => item));
    const string = value => typeof value === "string" ? value : "";
    layout.favorites = strings(raw?.favorites);
    layout.placed = pairs(raw?.placed, string);
    layout.order = pairs(raw?.order, strings);
    layout.names = pairs(raw?.names, value => string(value).trim().slice(0, 80));
    layout.parents = pairs(raw?.parents, string);
    layout.closed = new Set(strings(raw?.closed));
    unsaved = false;
  }
  // Return the layout once after each change.
  function take() {
    if (!unsaved) return null;
    unsaved = false;
    const {favorites, placed, order, names, parents, closed} = layout;
    return JSON.stringify({favorites, placed:Object.fromEntries(placed), order:Object.fromEntries(order),
      names:Object.fromEntries(names), parents:Object.fromEntries(parents), closed:[...closed]});
  }
  function commit() {
    unsaved = true;
    draw();
    changed();
  }

  const nameOf = entry => (isMod(entry) ? mods : boxes).get(keyOf(entry))?.label ?? keyOf(entry);
  const itemsOf = id => id === ROOT ? root : boxes.get(id)?.items ?? [];
  const modsIn = box => box.items.flatMap(entry => isMod(entry) ? [keyOf(entry)] : modsIn(boxes.get(keyOf(entry))));
  const isOpen = box => !layout.closed.has(box.id) || peek.has(box.id);
  const homeOf = id => boxes.has(layout.placed.get(id)) ? layout.placed.get(id) : declared.get(id) ?? UNCATEGORIZED;
  const boxOf = entry => isMod(entry)
    ? layout.favorites.includes(keyOf(entry)) ? FAVORITES : homeOf(keyOf(entry))
    : boxes.get(keyOf(entry))?.parent || ROOT;

  function arrange() {
    boxes = new Map(); declared = new Map(); root = [];
    const add = (id, label, extra) => boxes.set(id, {id, label, original:label, items:[], parent:"", ...extra});
    add(FAVORITES, ckText("Favorites"));
    for (const [id, category] of Object.entries(window.ckModCategories || {})) {
      add(id, ckText(category.label), {icon:{preset:category.icon}});
    }
    const listed = [...mods.values()].filter(mod => !mod.own);
    // A label creates the author's category. Another mod can then refer to it by ID alone.
    const authored = listed.map(mod => mod.category).filter(category => category?.label && !boxes.has(category.id));
    authored.sort((left, right) => collator.compare(left.label, right.label));
    for (const category of authored) if (!boxes.has(category.id)) add(category.id, category.label);
    for (const {id, category} of listed) {
      if (!boxes.has(category?.id)) continue;
      let target = category.id;
      if (category.nested) {
        target += "/" + category.nested.id;
        if (!boxes.has(target)) add(target, category.nested.label, {parent:category.id});
      }
      declared.set(id, target);
    }
    for (const [id, name] of layout.names) {
      if (boxes.has(id)) { if (!fixed(id)) boxes.get(id).label = name; }
      else if (id.startsWith(PLAYER)) add(id, name, {player:true});
    }
    add(UNCATEGORIZED, ckText("Uncategorized"));
    // Nest one level. A category whose parent is absent moves to the top until the parent returns.
    const nests = box => Boolean(box.parent || box.player && layout.parents.has(box.id));
    const nested = [...boxes.values()].filter(nests);
    for (const box of nested) {
      const parent = boxes.get(layout.parents.get(box.id));
      if (parent && !nested.includes(parent) && !fixed(parent.id)) box.parent = parent.id;
    }
    for (const box of boxes.values()) (box.parent ? boxes.get(box.parent).items : root).push("c:" + box.id);
    for (const {id} of listed) boxes.get(boxOf("m:" + id)).items.push("m:" + id);

    for (const box of boxes.values()) {
      arrangeItems(box.items, box.id === FAVORITES ? layout.favorites.map(id => "m:" + id) : layout.order.get(box.id),
        (left, right) => isMod(left) - isMod(right) || collator.compare(nameOf(left), nameOf(right)));
    }
    arrangeItems(root, layout.order.get(ROOT), () => 0);
    const pin = (id, index) => { root.splice(root.indexOf("c:" + id), 1); root.splice(index, 0, "c:" + id); };
    pin(FAVORITES, 0); pin(UNCATEGORIZED, root.length);
  }
  // The player's order comes first. New entries follow in their natural order.
  function arrangeItems(items, order, natural) {
    const rank = new Map((order || []).map((entry, index) => [entry, index]));
    items.sort((left, right) => {
      const a = rank.get(left), b = rank.get(right);
      if (a === undefined && b === undefined) return natural(left, right);
      return (a ?? Infinity) < (b ?? Infinity) ? -1 : 1;
    });
  }

  // Edits
  function reorder(id, entry, before) {
    const order = [...layout.order.get(id) || []];
    for (const item of itemsOf(id)) if (!order.includes(item)) order.push(item);
    if (order.includes(entry)) order.splice(order.indexOf(entry), 1);
    order.splice(before ? order.indexOf(before) : order.length, 0, entry);
    layout.order.set(id, order);
  }
  function setHome(id, target) {
    if ((declared.get(id) ?? UNCATEGORIZED) === target) layout.placed.delete(id);
    else layout.placed.set(id, target);
  }
  // A drop on a heading has no "before". The entry then takes its place in the category's current order.
  function moveMod(id, target, before) {
    layout.favorites = layout.favorites.filter(other => other !== id);
    if (target === FAVORITES) {
      const index = before ? layout.favorites.indexOf(keyOf(before)) : -1;
      layout.favorites.splice(index < 0 ? layout.favorites.length : index, 0, id);
      return;
    }
    setHome(id, target);
    if (before !== undefined) reorder(target, "m:" + id, before);
  }
  function moveBox(id, target, before) {
    if (target !== ROOT) layout.parents.set(id, target);
    if (before !== undefined) reorder(target, "c:" + id, before === "c:" + UNCATEGORIZED ? null : before);
  }
  function createBox(parent, mod) {
    if (query) search.value = query = "";
    let number = 1;
    while (layout.names.has(PLAYER + number)) number++;
    const id = PLAYER + number;
    layout.names.set(id, ckText("New category"));
    if (parent) { layout.parents.set(id, parent); layout.closed.delete(parent); }
    // A new category starts at the top. Nested ones already do, unless the player ordered the parent.
    const siblings = itemsOf(parent || ROOT).filter(entry => entry !== "c:" + FAVORITES);
    if (!parent || layout.order.has(parent)) reorder(parent || ROOT, "c:" + id, siblings[0]);
    if (mod) moveMod(mod, id);
    renaming = id;
    if (!parent) menu.scrollTop = 0;
    commit();
  }
  // Mods return to the enclosing category, or to the one their author chose.
  function removeBox(id) {
    const parent = boxes.get(id).parent;
    for (const [mod, target] of layout.placed) {
      if (target !== id) continue;
      if (parent) setHome(mod, parent); else layout.placed.delete(mod);
    }
    for (const [child, target] of layout.parents) if (target === id) layout.parents.delete(child);
    for (const store of [layout.names, layout.parents, layout.order, layout.closed]) store.delete(id);
    commit();
  }
  function rename(box, name) {
    name = name.replace(/\p{Surrogate}|\p{Cc}/gu, "").trim();
    if (!name || name === box.label) return;
    if (name === box.original && !box.player) layout.names.delete(box.id);
    else layout.names.set(box.id, name);
    box.label = name;
    unsaved = true;
    changed();
  }
  function toggleFavorite(id) {
    if (layout.favorites.includes(id)) layout.favorites = layout.favorites.filter(other => other !== id);
    else layout.favorites.push(id);
    commit();
  }
  function foldAll(value) {
    peek.clear();
    for (const id of boxes.keys()) if (value) layout.closed.add(id); else layout.closed.delete(id);
    commit();
  }
  function confirmReset() {
    const dialog = byId("message");
    byId("message-title").textContent = ckText("Restore the authors’ layout?");
    dialog.querySelector(".message-body").textContent =
      ckText("This undoes your categories, names and order. Favorites stay.");
    dialog.querySelector(".dialog-actions").replaceChildren(
      control("button primary", ckText("Restore layout"), "", () => {
        dialog.close();
        for (const store of [layout.placed, layout.order, layout.names, layout.parents]) store.clear();
        commit();
      }),
      control("button", ckText("Cancel"), "", () => dialog.close()));
    dialog.showModal();
  }

  // Rows
  function marked(cls, text) {
    const span = node("span", cls), at = query ? text.toLocaleLowerCase().indexOf(query) : -1;
    if (at < 0) span.textContent = text;
    else span.append(text.slice(0, at), node("mark", "", text.slice(at, at + query.length)), text.slice(at + query.length));
    return span;
  }
  const matches = text => text.toLocaleLowerCase().includes(query);
  // A category found by name keeps all its contents.
  function shownIn(box) {
    if (!query || matches(box.label) || box.parent && matches(boxes.get(box.parent).label)) return box.items;
    return box.items.filter(entry => isMod(entry) ? matches(nameOf(entry)) : shownIn(boxes.get(keyOf(entry))).length);
  }
  const countIn = box => shownIn(box).reduce((sum, entry) => sum + (isMod(entry) ? 1 : countIn(boxes.get(keyOf(entry)))), 0);
  function modRow(id) {
    const mod = mods.get(id), row = node("div", "mod-row"), select = control("mod", undefined, "", () => ui.select(id));
    row.dataset.entry = "m:" + id;
    select.id = "mod-" + id;
    select.title = mod.label;
    const slot = node("span", "mod-icon-slot"), mark = ui.icon(mod.icon);
    slot.setAttribute("aria-hidden", "true");
    if (mark) slot.append(mark);
    select.append(slot, marked("mod-label", mod.label));
    if (ui.current === id) select.setAttribute("aria-current", "page");
    row.append(select);
    if (mod.own) return row;
    const on = layout.favorites.includes(id), text = on ? ckText("Remove from favorites") : ckText("Add to favorites");
    const star = control("star", on ? "★" : "☆", text, () => toggleFavorite(id));
    star.id = "star-" + id;
    star.classList.toggle("on", on);
    star.setAttribute("aria-label", text + " · " + mod.label);
    row.append(star);
    row.oncontextmenu = event => { event.preventDefault(); modMenu(id, event.clientX, event.clientY); };
    return row;
  }
  function chevron() {
    const ns = "http://www.w3.org/2000/svg", mark = document.createElementNS(ns, "svg"), path = document.createElementNS(ns, "path");
    mark.setAttribute("viewBox", "0 0 10 10");
    mark.setAttribute("class", "chevron");
    path.setAttribute("d", "M3 1l4 4-4 4");
    mark.append(path);
    return mark;
  }
  function renameField(box) {
    const input = editor = node("input");
    input.type = "text";
    input.value = box.label;
    input.maxLength = 40;
    input.setAttribute("aria-label", ckText("Category name"));
    const finish = keep => {
      if (editor !== input) return false;
      editor = renaming = null;
      if (keep) rename(box, input.value);
      return true;
    };
    const close = keep => {
      finish(keep);
      draw();
      byId("cat-" + box.id)?.focus({preventScroll:true});
    };
    input.onkeydown = event => {
      event.stopPropagation();
      if (event.key !== "Enter" && event.key !== "Escape") return;
      event.preventDefault(); // Focus moves to the heading, which Enter would collapse.
      close(event.key === "Enter");
    };
    // Replace just the heading, so the click that ended the edit still reaches its row.
    input.onblur = () => { if (finish(true)) input.parentElement.replaceWith(boxHead(box)); };
    return input;
  }
  function boxHead(box) {
    const head = node("div", "cat-head");
    if (renaming === box.id) {
      head.append(renameField(box));
      return head;
    }
    const toggle = control("cat-toggle", undefined, "", () => {
      const open = isOpen(box);
      peek.delete(box.id);
      if (open) layout.closed.add(box.id); else layout.closed.delete(box.id);
      commit();
    });
    toggle.id = "cat-" + box.id;
    toggle.title = box.label;
    toggle.setAttribute("aria-expanded", String(Boolean(query) || isOpen(box)));
    toggle.append(chevron());
    const mark = box.id === FAVORITES ? node("span", "fav-mark", "★") : ui.icon(box.icon);
    if (mark) { mark.setAttribute("aria-hidden", "true"); toggle.append(mark); }
    const dot = node("span", "cat-dot");
    dot.hidden = true;
    toggle.append(marked("cat-name", box.label), dot, node("span", "cat-count", String(countIn(box))));
    head.append(toggle);
    if (!fixed(box.id)) {
      const more = control("cat-menu", "⋯", ckText("Category options"), () => {
        const rect = more.getBoundingClientRect();
        boxMenu(box, rect.left, rect.bottom + 4, more);
      });
      more.setAttribute("aria-label", ckText("Category options") + " · " + box.label);
      head.append(more);
      head.oncontextmenu = event => { event.preventDefault(); boxMenu(box, event.clientX, event.clientY, toggle); };
    }
    return head;
  }
  // Hide empty built-in and author categories. Keep the player's own as drop targets.
  function boxSection(box) {
    const items = shownIn(box);
    if (!items.length && (query || !box.player)) return null;
    const section = node("section", box.parent ? "sub" : "cat");
    section.dataset.entry = "c:" + box.id;
    section.classList.toggle("cat-fav", box.id === FAVORITES);
    section.classList.toggle("collapsed", !query && !isOpen(box));
    const body = node("div", "cat-body");
    fill(body, items);
    if (!items.length) body.append(node("div", "cat-empty", ckText("Drag mods here")));
    section.append(boxHead(box), body);
    return section;
  }
  function fill(host, items) {
    for (const entry of items) {
      const part = isMod(entry) ? modRow(keyOf(entry)) : boxSection(boxes.get(keyOf(entry)));
      if (part) host.append(part);
    }
  }
  function draw() {
    // Keep the dragged row and the open name field in place. Both redraw when they finish.
    if (!menu || drag?.active || editor?.isConnected) return;
    const top = menu.scrollTop, focus = document.activeElement?.id;
    arrange();
    search.nextSibling.hidden = !search.value;
    menu.replaceChildren();
    for (const mod of mods.values()) if (mod.own && (!query || matches(mod.label))) menu.append(modRow(mod.id));
    // Until there is a category, the list needs no headings.
    if (root.every(entry => keyOf(entry) === UNCATEGORIZED || !boxes.get(keyOf(entry)).items.length && !boxes.get(keyOf(entry)).player)) {
      const list = node("div", "cat-body");
      fill(list, shownIn(boxes.get(UNCATEGORIZED)));
      menu.append(list);
    } else fill(menu, root);
    if (query && !menu.querySelector(".mod-row")) menu.append(node("div", "cat-empty", ckText("No mods found")));
    menu.scrollTop = top;
    if (focus) byId(focus)?.focus({preventScroll:true});
    if (editor?.isConnected) { editor.focus(); editor.select(); }
    marks();
  }
  // Mark mods with pending edits, and collapsed categories that contain them or the open mod.
  function marks() {
    if (!menu) return;
    const dirty = new Set(ui.dirty().map(id => id.split("/")[0]));
    for (const row of menu.querySelectorAll(".mod")) row.classList.toggle("mod-dirty", dirty.has(row.id.slice(4)));
    for (const section of menu.querySelectorAll("section")) {
      const box = boxes.get(keyOf(section.dataset.entry)), dot = section.querySelector(":scope > .cat-head .cat-dot");
      if (!box || !dot) continue;
      const hidden = section.classList.contains("collapsed") ? modsIn(box) : [];
      dot.hidden = !hidden.some(id => dirty.has(id));
      section.classList.toggle("has-current", hidden.includes(ui.current));
    }
  }

  // Menus
  function closePopup(refocus) {
    if (!popup) return;
    const {panel, opener} = popup;
    popup = null;
    panel.remove();
    opener?.classList.remove("menu-open");
    if (refocus) opener?.focus({preventScroll:true});
  }
  function openPopup(x, y, opener, rows) {
    closePopup();
    const panel = node("div", "list-popup");
    panel.setAttribute("role", "menu");
    for (const [text, run, cls] of rows) {
      if (!run) { panel.append(node("div", "title", text)); continue; }
      const item = control(cls || "", text, "", () => { closePopup(true); run(); });
      item.setAttribute("role", "menuitem");
      panel.append(item);
    }
    panel.onkeydown = event => {
      const step = {ArrowDown:1, ArrowUp:-1}[event.key];
      if (!step) return;
      event.preventDefault();
      const items = [...panel.querySelectorAll("button")];
      items[(items.indexOf(document.activeElement) + step + items.length) % items.length].focus();
    };
    popup = {panel, opener};
    opener?.classList.add("menu-open");
    byId("settings").parentElement.append(panel);
    panel.style.left = Math.max(4, Math.min(x, innerWidth - panel.offsetWidth - 8)) + "px";
    panel.style.top = Math.max(4, Math.min(y, innerHeight - panel.offsetHeight - 8)) + "px";
    panel.querySelector("button").focus({preventScroll:true});
  }
  function modMenu(id, x, y) {
    const current = boxOf("m:" + id), rows = [];
    rows.push([current === FAVORITES ? ckText("Remove from favorites") : ckText("Add to favorites"), () => toggleFavorite(id)]);
    rows.push([ckText("Move to category")]);
    const add = entry => {
      const box = boxes.get(keyOf(entry));
      if (box.id !== current && box.id !== FAVORITES) rows.push([box.label, () => {
        moveMod(id, box.id);
        if (box.parent) layout.closed.delete(box.parent);
        layout.closed.delete(box.id);
        commit();
      }, box.parent && "inner"]);
      box.items.filter(item => !isMod(item)).forEach(add);
    };
    root.forEach(add);
    rows.push(["＋ " + ckText("New category"), () => createBox("", id)]);
    openPopup(x, y, byId("mod-" + id), rows);
  }
  function boxMenu(box, x, y, opener) {
    const rows = [[ckText("Rename"), () => { renaming = box.id; draw(); }],
      [ckText("Sort A–Z"), () => { layout.order.delete(box.id); commit(); }]];
    if (!box.parent) rows.push(["＋ " + ckText("New nested category"), () => createBox(box.id)]);
    if (box.player) rows.push([ckText("Delete category"), () => removeBox(box.id)]);
    openPopup(x, y, opener, rows);
  }

  // Dragging. Capture on the list because its rows are replaced on redraw.
  function dropAt(y) {
    const moving = isMod(drag.entry) ? null : boxes.get(keyOf(drag.entry));
    if (moving && !moving.parent) {
      const sections = [...menu.querySelectorAll(":scope > section")].filter(section => section.dataset.entry !== "c:" + FAVORITES);
      for (const section of sections) {
        const rect = section.getBoundingClientRect();
        if (y < rect.top + rect.height / 2 || section.dataset.entry === "c:" + UNCATEGORIZED) {
          return {target:ROOT, before:section.dataset.entry, y:rect.top - 5, rect};
        }
      }
      const rect = sections[sections.length - 1].getBoundingClientRect();
      return {target:ROOT, before:null, y:rect.bottom + 2, rect};
    }
    let found;
    for (const item of menu.querySelectorAll("section > .cat-head, .mod-row, .cat-empty")) {
      if (item.offsetHeight && y >= item.getBoundingClientRect().top - 3) found = item;
    }
    if (!found) return null;
    const rect = found.getBoundingClientRect(), section = found.closest("section");
    if (!found.classList.contains("mod-row")) {
      if (!section) return null;
      const box = boxes.get(keyOf(section.dataset.entry));
      if (moving && fixed(box.id)) return null;
      if (moving && box.parent) return {target:box.parent, before:"c:" + box.id, y:rect.top - 2, rect};
      return {target:box.id, into:section, box};
    }
    let entry = found.dataset.entry, after = y > rect.top + rect.height / 2;
    if (mods.get(keyOf(entry))?.own) return null;
    let target = boxOf(entry);
    if (moving) {
      if (boxes.get(target).parent) { entry = "c:" + target; target = boxes.get(target).parent; after = true; }
      if (fixed(target)) return null;
    }
    const items = itemsOf(target);
    return {target, before:after ? items[items.indexOf(entry) + 1] ?? null : entry, y:after ? rect.bottom + .5 : rect.top - 3.5, rect};
  }
  function trackDrag(x, y) {
    drag.x = x; drag.y = y;
    const list = menu.getBoundingClientRect(), {line, ghost} = drag;
    const drop = drag.drop = x > list.right + 60 || x < list.left - 60 ? null : dropAt(y);
    menu.querySelector(".drop-into")?.classList.remove("drop-into");
    line.hidden = !drop || Boolean(drop.into);
    if (drop?.into) drop.into.classList.add("drop-into");
    else if (drop) {
      line.style.left = drop.rect.left - list.left + "px";
      line.style.width = drop.rect.width + "px";
      line.style.top = drop.y - list.top + menu.scrollTop - 1 + "px";
    }
    if (drag.hover !== drop?.box) {
      clearTimeout(drag.expand);
      const box = drag.hover = drop?.box;
      if (box && !isOpen(box)) drag.expand = setTimeout(() => {
        peek.add(box.id);
        drop.into.classList.remove("collapsed");
        trackDrag(drag.x, drag.y);
      }, 550);
    }
    ghost.style.left = Math.min(innerWidth - ghost.offsetWidth - 4, x + 14) + "px";
    ghost.style.top = Math.min(innerHeight - ghost.offsetHeight - 4, y + 12) + "px";
  }
  function beginDrag() {
    drag.active = true;
    menu.setPointerCapture(drag.pointer);
    document.body.classList.add("dragging");
    const box = isMod(drag.entry) ? null : boxes.get(keyOf(drag.entry));
    menu.querySelector('[data-entry="' + CSS.escape(drag.entry) + '"]').classList.add("drag-source");
    if (box && !box.parent) menu.classList.add("drag-cats");
    const ghost = drag.ghost = node("div", "drag-ghost"), mark = ui.icon(box ? box.icon : mods.get(keyOf(drag.entry)).icon);
    if (mark) ghost.append(mark);
    ghost.append(node("span", "", nameOf(drag.entry)));
    byId("settings").parentElement.append(ghost);
    drag.line = node("div", "drop-line");
    menu.append(drag.line);
    drag.scroll = setInterval(() => {
      const rect = menu.getBoundingClientRect(), edge = 44;
      const step = drag.y < rect.top + edge ? drag.y - rect.top - edge : drag.y > rect.bottom - edge ? drag.y - rect.bottom + edge : 0;
      if (!step) return;
      menu.scrollTop += Math.max(-14, Math.min(14, step / 3));
      trackDrag(drag.x, drag.y);
    }, 16);
  }
  function endDrag(keep) {
    if (!drag) return;
    const {active, drop, entry, pointer, ghost, line, expand, scroll} = drag;
    drag = null;
    if (!active) return;
    clearTimeout(expand);
    clearInterval(scroll);
    if (menu.hasPointerCapture(pointer)) menu.releasePointerCapture(pointer);
    document.body.classList.remove("dragging");
    menu.classList.remove("drag-cats");
    ghost.remove();
    line.remove();
    // The release also produces a click on the row under the pointer.
    const swallow = event => { event.preventDefault(); event.stopImmediatePropagation(); };
    menu.addEventListener("click", swallow, true);
    setTimeout(() => menu.removeEventListener("click", swallow, true));
    if (keep && drop) {
      const items = itemsOf(drop.target), index = items.indexOf(entry);
      const stays = index >= 0 && (drop.before === entry || drop.before === undefined || (items[index + 1] ?? null) === drop.before);
      if (!stays) {
        if (isMod(entry)) moveMod(keyOf(entry), drop.target, drop.before);
        else moveBox(keyOf(entry), drop.target, drop.before);
        commit();
      }
    }
    draw();
    // Category contents reappear after a drop, so keep the moved heading in view.
    if (!isMod(entry)) byId("cat-" + keyOf(entry))?.parentElement.scrollIntoView({block:"nearest"});
  }

  function start() {
    const title = byId("mods-title"), head = node("div", "list-head");
    title.before(head);
    const more = control("list-tool", "⋯", ckText("Mod list options"), () => {
      const rect = more.getBoundingClientRect();
      openPopup(rect.left, rect.bottom + 4, more, [[ckText("Collapse all"), () => foldAll(true)],
        [ckText("Expand all"), () => foldAll(false)], [ckText("Restore authors’ layout"), confirmReset]]);
    });
    head.append(title, control("list-tool", "＋", ckText("New category"), () => createBox("")), more);
    search = node("input");
    search.type = "text";
    search.id = "list-search";
    search.placeholder = ckText("Search mods");
    search.setAttribute("aria-label", search.placeholder);
    search.oninput = () => {
      query = search.value.trim().toLocaleLowerCase();
      menu.scrollTop = 0;
      draw();
    };
    const reset = () => { search.value = ""; search.oninput(); search.focus(); };
    search.onkeydown = event => {
      if (event.key !== "Escape" || !search.value) return;
      event.preventDefault();
      event.stopPropagation();
      reset();
    };
    const field = node("div", "list-search");
    field.append(search, control("", "×", ckText("Clear search"), reset));
    head.after(field);

    menu.addEventListener("pointerdown", event => {
      if (event.button !== 0 || !event.isPrimary || drag || query || event.target.closest(".star,.cat-menu,input")) return;
      const entry = event.target.closest(".cat-head,.mod-row")?.closest("[data-entry]")?.dataset.entry;
      if (!entry || (isMod(entry) ? mods.get(keyOf(entry))?.own : fixed(keyOf(entry)))) return;
      drag = {entry, pointer:event.pointerId, x:event.clientX, y:event.clientY};
    });
    addEventListener("pointermove", event => {
      if (drag?.pointer !== event.pointerId) return;
      if (!(event.buttons & 1)) return endDrag(false);
      if (!drag.active) {
        if (Math.hypot(event.clientX - drag.x, event.clientY - drag.y) < 6) return;
        beginDrag();
      }
      event.preventDefault();
      trackDrag(event.clientX, event.clientY);
    }, {passive:false});
    addEventListener("pointerup", event => { if (drag?.pointer === event.pointerId) endDrag(true); });
    addEventListener("pointercancel", () => endDrag(false));
    addEventListener("blur", () => endDrag(false));
    // Escape closes the innermost thing first and leaves the window open.
    addEventListener("keydown", event => {
      if (event.key !== "Escape" || !(drag?.active || popup)) return;
      event.preventDefault();
      event.stopImmediatePropagation();
      endDrag(false);
      closePopup(true);
    }, true);
    addEventListener("pointerdown", event => { if (popup && !popup.panel.contains(event.target)) closePopup(); }, true);
  }

  window.ckModList = {
    load, take,
    onChange(listener) { changed = listener; },
    // Offer the same layout again after a failed save.
    keep() { unsaved = true; },
    render(host, context) {
      const first = !menu;
      menu = host;
      ui = context;
      mods = new Map(context.mods.map(mod => [mod.id, mod]));
      if (first) start();
      const jump = ui.current && revealed !== ui.current;
      if (jump) {
        // Settings can open another mod directly. Leave collapsed categories closed on the first screen.
        if (!first && !query) {
          arrange();
          for (let id = boxOf("m:" + ui.current); boxes.has(id); id = boxes.get(id).parent) {
            if (layout.closed.has(id)) peek.add(id);
          }
        }
        revealed = ui.current;
      }
      draw();
      // The filters under the list are added later in this render and shrink it.
      if (jump) requestAnimationFrame(() => byId("mod-" + ui.current)?.parentElement.scrollIntoView({block:"nearest"}));
    },
    marks
  };
})();
