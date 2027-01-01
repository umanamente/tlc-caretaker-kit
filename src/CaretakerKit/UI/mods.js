(() => {
  "use strict";
  const known = {
    paintmanager: { label: "PaintManager", settings: ckText("Paint collection") },
    shipnetautomation: { label: "Ship Net Automation", settings: ckText("Controls") },
    sharklure: { label: "SharkLure", settings: ckText("Lure") }
  };
  // Public mod IDs start with a letter or digit.
  const kit = { id: "_caretakerkit", label: "Caretaker Kit", icon: {preset:"settings"}, settings: ckText("Quick actions") };
  const names = {
    "paintmanager/showNames": ckText("Show paint names"),
    "shipnetautomation/debugTools": ckText("Developer tools"),
    "sharklure/target": ckText("Lure target"),
    "sharklure/threat": ckText("Threat increase")
  };
  const options = { "sharklure/target": [ckText("Barge"), ckText("Character")], "sharklure/threat": ["+1", "+10", "+100", "+400"] };
  const drafts = new Map();
  const availability = new Map();
  const readTimeout = 7000;
  const previews = new Map();
  const byId = id => document.getElementById(id);
  const list = window.ckModList;
  let data, pending, listTimer, sequence = 0;
  const outbox = [], maxEncoded = 98304;
  let modId, page = "settings";
  let displayedMod, displayedPage;
  let beforeRestartPage = "settings", revealedField;
  const modList = () => [kit, ...Array.from(new Set([...data.actions, ...data.preferences].map(row => row.mod)), id => ({
    id, label: known[id]?.label ?? data.actions.find(action => action.mod === id)?.page
      ?? data.preferences.find(group => group.mod === id)?.modName ?? data.preferences.find(group => group.mod === id)?.label ?? id,
    icon: data.icons?.[id], category: data.categories?.[id], settings: known[id]?.settings ?? ckText("Actions")
  }))];

  function element(tag, cls, content) {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (content !== undefined) node.textContent = content;
    return node;
  }
  function button(text, cls, id, activate) {
    const node = element("button", cls, text);
    node.type = "button";
    if (id) node.id = id;
    node.onclick = activate;
    return node;
  }
  function status(message = "", error = false) {
    byId("state").textContent = message;
    byId("state").dataset.kind = error ? "error" : "";
  }
  // The document title carries one command at a time. Layout saves run in the background:
  // they leave the controls enabled, and a player's command waits for one in progress.
  const busy = () => Boolean(pending && !pending.quiet) || outbox.some(command => !command.quiet);
  function post(command) {
    command.seq = ++sequence;
    outbox.push(command);
    if (!pending) next();
    return command.seq;
  }
  function next() {
    pending = outbox.shift();
    if (!pending) return;
    const {seq, name, id, encoded} = pending;
    if (encoded.length > 1400) {
      pending.parts = encoded.match(/.{1,1400}/g);
      sendPart(1);
    } else {
      document.title = ["CKM", seq, name, encodeURIComponent(id), encoded].join("|");
    }
  }
  function saveList() {
    clearTimeout(listTimer);
    const text = list.take();
    if (text === null) return;
    const encoded = encodeURIComponent(text);
    if (encoded.length > maxEncoded) return status(ckText("Could not save settings."), true);
    post({name:"modlist", id:"", encoded, quiet:true, done:ok => { if (!ok) list.keep(); }});
  }
  list.onChange(() => {
    clearTimeout(listTimer);
    listTimer = setTimeout(saveList, 400);
  });
  function send(name, id = "", value = "", done) {
    if (busy()) return;
    const encoded = encodeURIComponent(value);
    if (encoded.length > maxEncoded) {
      status(ckText("Too many changes. Apply them in smaller groups."), true);
      return;
    }
    saveList(); // This command may close or reload the page.
    const seq = post({name, id, encoded, done});
    status(ckText("Working…"));
    updateFooter();
    return seq;
  }
  function sendPart(index) {
    pending.index = index;
    document.title = ["CKM", pending.seq, "part", pending.name, index, pending.parts.length,
      pending.parts[index - 1], ""].join("|");
  }
  window.ckModsPart = (seq, index) => {
    if (pending?.seq === seq && pending.index === index && index < pending.parts.length) sendPart(index + 1);
  };
  function hasInvalidDraft() {
    return (data?.preferences || []).some(group => group.status === "ready" && group.fields.some(field => {
      const edit = drafts.get(field.id);
      return edit && !(edit.interrupted && edit.before !== group.version) && issue(field,edit.target);
    }));
  }
  function updateFooter() {
    const available = drafts.size ? availableDrafts().length : 0;
    const held = drafts.size - available;
    byId("close").disabled = byId("cancel").disabled = busy();
    byId("apply").disabled = busy() || hasInvalidDraft() || (drafts.size > 0 && !available);
    byId("defaults").disabled = busy() || drafts.size === 0;
    restartNotice.disabled = busy();
    if (busy()) restoreAll.disabled = true;
    byId("defaults").title = ckText("Discard changes in all sections");
    byId("dirty-count").textContent = drafts.size ? ckText("Changed settings: ") + drafts.size
      + (held ? " · " + ckText("Edits on hold: {0}",held) : "") : "";
    list.marks();
  }
  function availableDrafts() {
    const ids = new Set(data.actions.filter(a => a.setting != null && a.available !== false).map(a => a.id));
    for (const group of data.preferences) {
      if (group.status !== "ready") continue;
      for (const field of group.fields) {
        const edit = drafts.get(field.id);
        if (edit && !(edit.interrupted && edit.before !== group.version)) ids.add(field.id);
      }
    }
    return [...drafts].filter(([id]) => ids.has(id));
  }
  function serialize(entries = drafts) {
    return Array.from(entries, ([id, edit]) => [id, edit.before, encodeURIComponent(edit.target)].join(":")).join(",");
  }
  function restoreDraft(text) {
    for (const field of (text || "").split(",")) {
      const [id, before, target] = field.split(":");
      if (!id || !before || target == null) continue;
      if (before.includes(".")) drafts.set(id, { before, target: decodeURIComponent(target) });
      else drafts.set(id, { before: Number(before), target: Number(target) });
    }
  }
  function section(name, label) {
    const node = button(label, "section-link", "section-" + name, () => select(modId, name));
    if (page === name) node.setAttribute("aria-current", "page");
    return node;
  }
  let hotkeyGroups = [], hotkeyWarnings = [], hotkeyScan, scanStatus, hasHotkeyResults = false;
  let conflictCount = 0, gameBindingsAvailable = true, showAllMatches = false;
  function hotkeyCommand(id) {
    // Keep navigation and cancellation available while the host acknowledges the command.
    post({name:"hotkeys", id, encoded:"", quiet:true});
  }
  function startHotkeys(id) {
    if (id === "refresh" || !hasHotkeyResults) hotkeyScan = {done:0, total:null};
    scanStatus = null;
    hotkeyCommand(id);
    render();
  }
  function updateHotkeyBar() {
    const bar = byId("hotkey-progress");
    if (!bar) return;
    const {done, total} = hotkeyScan;
    const label = byId("hotkey-progress-label");
    if (!total) {
      label.textContent = ckText("Finding mod files…");
      bar.removeAttribute("aria-valuenow");
      return;
    }
    const percent = Math.floor(done * 100 / total);
    label.textContent = ckText("Files checked: {0} of {1}", done, total) + " · " + percent + "%";
    bar.setAttribute("aria-valuenow", String(percent));
    bar.firstChild.style.width = percent + "%";
  }
  window.ckHotkeyProgress = (done, total) => {
    if (page !== "external") return;
    if (!hotkeyScan) {
      hotkeyScan = {done, total};
      render();
    } else {
      hotkeyScan.done = done;
      hotkeyScan.total = total;
      updateHotkeyBar();
    }
  };
  window.ckExternalHotkeys = (groups, warnings, scanning, count, hasGameBindings, status) => {
    hotkeyGroups = groups;
    hotkeyWarnings = warnings;
    hotkeyScan = scanning ? {done:0, total:null} : null;
    if (!scanning && !status) hasHotkeyResults = true;
    scanStatus = status;
    conflictCount = count;
    gameBindingsAvailable = hasGameBindings;
    if (page === "external") render();
  };
  function externalHotkeys(host, expanded) {
    if (hotkeyScan) {
      const panel = element("div","hotkey-scan");
      const label = element("span");
      label.id = "hotkey-progress-label";
      const bar = element("div");
      bar.id = "hotkey-progress";
      bar.setAttribute("role","progressbar");
      bar.setAttribute("aria-labelledby",label.id);
      bar.append(element("span"));
      const cancel = button(ckText("Cancel scan"),"button","cancel-hotkeys",() => {
        hotkeyScan.cancelling = true;
        cancel.disabled = true;
        hotkeyCommand("cancel");
      });
      cancel.disabled = Boolean(hotkeyScan.cancelling);
      panel.append(label, bar, cancel);
      host.append(panel);
      updateHotkeyBar();
    }
    const toolbar = element("div","hotkey-toolbar");
    if (!hotkeyScan) {
      const refresh = button(ckText("Refresh"),"button","refresh-hotkeys",() => startHotkeys("refresh"));
      refresh.disabled = busy();
      toolbar.append(refresh);
    }
    const filter = element("label","hotkey-filter");
    const check = element("input");
    check.type = "checkbox";
    check.id = "show-all-hotkey-matches";
    check.checked = showAllMatches;
    check.onchange = () => { showAllMatches = check.checked; render(); };
    filter.append(check, document.createTextNode(ckText("Show all matches")));
    toolbar.append(filter);
    if (hotkeyGroups.length || (!hotkeyScan && !scanStatus)) {
      const count = element("span","hint",ckText("Conflicting shortcuts — {0}", conflictCount));
      count.setAttribute("role","status");
      toolbar.append(count);
    }
    if (hotkeyGroups.length || !hotkeyScan) host.append(toolbar);
    if (scanStatus === "cancelled") host.append(element("p","hint",ckText("Scan cancelled.")));
    if (scanStatus === "failed") host.append(element("p","hint",ckText("Scan failed. Select Refresh to retry.")));
    if (!gameBindingsAvailable) host.append(element("p","hint",ckText("Game bindings unavailable. Refresh to check again.")));
    if (hotkeyWarnings.length) {
      const report = element("details","availability-details");
      report.append(element("summary","",ckText("Incomplete scan")),element("pre","",hotkeyWarnings.join("\n")));
      host.append(report);
    }
    if (!hotkeyScan && !scanStatus && !hotkeyGroups.length && !hotkeyWarnings.length) host.append(element("p","hint",ckText("No external hotkeys found.")));
    for (const [name, rows] of hotkeyGroups) {
      let computed;
      host.append(element("h3","preference-heading",name));
      for (const [key, label, file, line, peers] of rows) {
        const item = element("details","external-hotkey");
        item.dataset.source = JSON.stringify([name, file, line, key]);
        item.open = expanded.has(item.dataset.source);
        const summary = element("summary");
        summary.append(element("kbd","",key || ckText("Computed key")));
        if (label) summary.append(document.createTextNode(" · " + ckText(label)));
        for (const [owner, actions, status] of peers) {
          const warning = status === "warn";
          if (!warning && !showAllMatches) continue;
          let caption;
          if (warning) {
            item.classList.add("hotkey-conflict");
            caption = owner === null ? ckText("Conflicts with the game") : ckText("Conflicts with {0}", owner);
          } else {
            const possible = status === "both" || status === "unknown";
            caption = (possible ? ckText("Possible match") : ckText("Expected match")) + " · " + (owner ?? ckText("Game"));
          }
          if (actions.length) caption += " — " + actions.join(", ");
          if (!warning) {
            const reasons = {both:"If both windows are open", unknown:"Context could not be verified",
              window:"Only while the window accepts input", separate:"Different input contexts"};
            caption += " (" + ckText(reasons[status]) + ")";
          }
          summary.append(element("span",warning ? "hotkey-peer" : "hotkey-peer hotkey-note",caption));
        }
        item.append(summary,element("code","",file + ":" + line));
        if (!key && !computed) {
          computed = element("details","availability-details");
          computed.append(element("summary","",ckText("Computed key")));
          host.append(computed);
        }
        (key ? host : computed).append(item);
      }
    }
  }
  // The SDK sends Unicode character positions. Convert once to JS string indices,
  // including markup delimiters that the help renderer removes later.
  function wordRanges(text, styles) {
    if (!text || typeof styles !== "string" || !styles || styles.length > 1280 ||
        (previewHighlights ?? data.highlights) === false) return [];
    const units = [0], ranges = [];
    for (const c of text) units.push(units[units.length-1] + c.length);
    let end = 0;
    for (const part of styles.split(",")) {
      const match = /^(\d{1,4}):([1-9]\d{0,3}):(key|accent|info|success|warning|danger|muted|#[a-fA-F0-9]{6})$/.exec(part);
      if (!match || ranges.length >= 64) return [];
      const from = Number(match[1]), to = from + Number(match[2]);
      if (from < end || to >= units.length) return [];
      ranges.push({from:units[from],to:units[to],tone:match[3]});
      end = to;
    }
    return ranges;
  }
  // Use the lighter hover surface as a conservative background for dark themes.
  const contrastFloors = new Map();
  function readable(hex) {
    const root = document.documentElement, theme = root.dataset.theme;
    const rgb = color => (color.length === 4 ? color.slice(1).replace(/./g,"$&$&") : color.slice(1))
      .match(/../g).map(v => parseInt(v,16));
    const light = channels => channels.reduce((sum,v,i) => {
      const c = v/255;
      return sum + [.2126,.7152,.0722][i] * (c <= .04045 ? c/12.92 : Math.pow((c+.055)/1.055,2.4));
    },0);
    if (!contrastFloors.has(theme)) {
      const background = getComputedStyle(root).getPropertyValue("--hover").trim() || "#204044";
      contrastFloors.set(theme,(theme === "contrast" ? 7 : 4.5) * (light(rgb(background))+.05)-.05);
    }
    const color = rgb(hex), floor = contrastFloors.get(theme);
    for (let step=0; step<100; step+=2) {
      const adjusted = color.map(v => Math.round(v + (255-v)*step/100));
      if (light(adjusted) >= floor) return "rgb(" + adjusted.join(",") + ")";
    }
    return "white";
  }
  function appendWords(node, text, ranges, offset=0) {
    let cursor = 0;
    for (const {from,to,tone} of ranges) {
      if (to <= offset) continue;
      if (from >= offset+text.length) break;
      const start = Math.max(0,from-offset), end = Math.min(text.length,to-offset);
      if (cursor < start) node.append(text.slice(cursor,start));
      const word = element(tone === "key" ? "kbd" : "span","word",text.slice(start,end));
      if (tone[0] === "#") word.style.color = readable(tone);
      else word.dataset.tone = tone;
      node.append(word);
      cursor = end;
    }
    if (cursor < text.length) node.append(text.slice(cursor));
  }
  function styled(tag, cls, text, styles) {
    if (!styles) return element(tag,cls,text);
    const node = element(tag,cls);
    appendWords(node,text,wordRanges(text,styles));
    return node;
  }
  function row(host, title, ctrl, hint, picture, formats={}) {
    const box = element("div","row");
    const description = element("div");
    const label = styled(ctrl.tagName === "SELECT" || ctrl.tagName === "INPUT" ? "label" : "span", "row-title", title,formats.labelStyle);
    const changed = element("span","row-change",ckText("Changed")); changed.hidden = true;
    if (label.tagName === "LABEL") label.htmlFor = ctrl.id;
    description.append(label,changed);
    if (hint) description.append(styled("span","hint",hint,formats.hintStyle));
    const controls = element("div","control"); controls.append(ctrl);
    box.append(description,controls); host.append(box);
    if (picture) {
      box.classList.add("row-illustrated");
      const image = element("img","row-image");
      image.alt = picture.alt;
      image.decoding = "async";
      image.onerror = () => { image.remove(); box.classList.remove("row-illustrated"); };
      image.src = picture.src;
      box.prepend(image);
    }
    return box;
  }
  const themes = {classic:"Classic", midnight:"Midnight", ocean:"Deep Ocean", industrial:"Industrial", contrast:"High Contrast"};
  const highlightsExample = "RMB · BOOST · +50%";
  let previewTheme, previewHighlights;
  function paintTheme() {
    const id = previewTheme ?? data.theme ?? "classic";
    document.documentElement.dataset.theme = id;
    for (const item of document.querySelectorAll(".theme-choice")) {
      item.setAttribute("aria-pressed",String(item.dataset.skin === id));
      item.disabled = !!previewTheme || previewHighlights != null || busy();
    }
    const toggle = byId("kit-highlights");
    if (toggle) {
      toggle.disabled = !!previewTheme || previewHighlights != null || busy();
      toggle.checked = (previewHighlights ?? data.highlights) !== false;
      const sample = toggle.closest(".row").querySelector(".hint");
      sample.replaceChildren();
      appendWords(sample,highlightsExample,wordRanges(highlightsExample,"0:3:key,6:5:accent,14:4:warning"));
    }
  }
  function themePicker(host) {
    const block = element("div","theme-picker");
    block.setAttribute("role","group");
    block.setAttribute("aria-label",ckText("Interface theme"));
    block.append(element("span","row-title",ckText("Interface theme")));
    const choices = element("div","theme-choices");
    for (const [id,label] of Object.entries(themes)) {
      const item = button(label,"theme-choice","theme-"+id,() => {
        if (previewTheme || busy() || id === data.theme) return;
        previewTheme = id;
        paintTheme();
        post({name:"theme",id:"",encoded:id,quiet:true,done:ok => {
          if (ok) data.theme = id;
          previewTheme = null;
          paintTheme();
          if (!ok && !byId("kit-highlights")) render();
        }});
      });
      item.dataset.skin = id;
      const mini = element("span","theme-sample");
      mini.setAttribute("aria-hidden","true");
      item.prepend(mini);
      choices.append(item);
    }
    block.append(choices);
    host.append(block);
    const toggle = element("input","toggle");
    toggle.type = "checkbox"; toggle.id = "kit-highlights"; toggle.setAttribute("role","switch");
    toggle.onchange = () => {
      previewHighlights = toggle.checked;
      paintTheme();
      post({name:"highlights",id:"",encoded:toggle.checked ? "1" : "0",quiet:true,done:ok => {
        if (ok) data.highlights = previewHighlights;
        previewHighlights = null;
        paintTheme();
        if (!ok && !byId("kit-highlights")) render();
      }});
    };
    row(host,ckText("Text highlights"),toggle,highlightsExample);
    paintTheme();
  }
  function wheel(host) {
    const picker = element("select","text");
    picker.id = "kit-language";
    const languages = window.ckLanguages || {};
    const auto = ckText("Use game language") + (languages[data.gameLanguage] ? " — " + languages[data.gameLanguage] : "");
    picker.add(new Option(auto,"auto"));
    for (const [code,name] of Object.entries(languages)) picker.add(new Option(name,code));
    picker.value = data.kitLanguage || "auto";
    picker.onchange = () => send("kitLanguage","",picker.value+";"+serialize());
    row(host,ckText("Interface language"),picker);
    themePicker(host);
    showShortcut(host, {id:"quick-open", label:ckText("Opening shortcut"), assigned:data.opening ?? "F1", defaultKey:"F1"}, true);
    const layout = row(host,ckText("Quick-action layout"),button(ckText("Open settings"), "button primary", "edit-layout", () => send("wheel","",serialize())),
      ckText("Sets, pages, wheel and list."),
      { src: window.ckWheelPreview, alt: ckText("Example eight-slot quick wheel with assigned actions") });
    layout.classList.add("wheel-link");
    const preview = layout.querySelector(".row-image");
    if (preview) layout.append(preview);
  }
  async function copyReport(report, control) {
    try {
      if (navigator.clipboard?.writeText) {
        await navigator.clipboard.writeText(report);
        status(ckText("Report copied."));
        return;
      }
    } catch {
      // Local CEF pages may deny the async Clipboard API.
    }
    const dialog = byId("message");
    const text = element("textarea");
    text.value = report;
    text.readOnly = true;
    text.rows = 9;
    text.setAttribute("aria-label", ckText("Report text"));
    byId("message-title").textContent = ckText("Report for the author");
    const body = dialog.querySelector(".message-body");
    body.replaceChildren(text);
    dialog.querySelector(".dialog-actions").replaceChildren(
      button(ckText("Select all text"), "button", null, () => { text.focus(); text.select(); }),
      button(ckText("Close"), "button primary", null, () => dialog.close())
    );
    dialog.addEventListener("close", () => { control.focus(); }, {once:true});
    dialog.showModal();
    text.focus();
    text.select();
    try {
      if (document.execCommand("copy")) {
        dialog.close();
        status(ckText("Report copied."));
        return;
      }
    } catch {
      // Leave the selected, readable report available to keyboard and mouse users.
    }
    body.prepend(element("p", "hint", ckText("Press Ctrl+C or choose Copy from the context menu.")));
  }
  function showCompatibility(host) {
    const mods = data.compatibility ?? [];
    if (!mods.length) host.append(element("p", "hint", ckText("No mods with an embedded SDK detected yet.")));
    mods.forEach((mod, index) => {
      const title = mod.name === mod.id ? mod.id : `${mod.name} · ${mod.id}`;
      const copy = button(ckText("Copy for author"), "button", `copy-compatibility-${index}`,
        () => copyReport(mod.report, copy));
      copy.setAttribute("aria-label", ckText("Copy for author · {0}", title));
      const item = row(host, title, copy,
        ckText("Mod {0} · SDK {1} · Caretaker Kit {2} · Protocol {3}", mod.modVersion, mod.clientVersion, mod.hostVersion, mod.protocol ?? ckText("not negotiated")));
      item.classList.add("compatibility-row");
      const description = item.firstElementChild;
      description.append(element("span", "hint", ckText("Features · {0}", mod.features || ckText("none"))));
      if (mod.outdated) description.append(element("span", "hint", ckText("Recommended SDK {0}", mod.recommended)));
      for (const reason of mod.reasons) description.append(element("span", "hint compatibility-reason", reason));
    });
  }
  function showAction(host, action) {
    const id = "action-" + action.id;
    if (action.setting != null && names[action.id]) {
      const labels = options[action.id];
      const selected = drafts.get(action.id)?.target ?? action.setting;
      const control = labels ? element("select") : element("input","toggle");
      control.id = id;
      if (labels) {
        labels.forEach((name, index) => control.add(new Option(name, index + 1, false, index + 1 === selected)));
      } else {
        control.type = "checkbox"; control.setAttribute("role","switch"); control.checked = selected === 2;
      }
      control.disabled = busy();
      const box = row(host,names[action.id],control,action.label.includes("(session)") ? ckText("Applies until you exit the game.") : "",action.image);
      const mark = () => {
        const edited = drafts.has(action.id);
        box.classList.toggle("row-dirty", edited);
        box.querySelector(".row-change").hidden = !edited;
      };
      mark();
      control.onchange = () => {
        const target = labels ? Number(control.value) : (control.checked ? 2 : 1);
        const original = drafts.get(action.id)?.before ?? action.setting;
        if (target === action.setting) drafts.delete(action.id);
        else drafts.set(action.id, {before: original, target});
        mark(); status(); updateFooter();
      };
      return;
    }
    const caption = action.value ?? action.buttonLabel ?? ckText("Open");
    const control = button(caption, "button action-button", id, () => {
      const edited = action.gameplay && drafts.size > 0;
      const run = () => send("action", action.id, action.confirm || "");
      if (!edited && !action.confirm) return run();
      const dialog = byId("message");
      const custom = action.buttonLabel != null || action.confirm;
      byId("message-title").textContent = !edited ? ckText("Confirm") :
        custom ? ckText("Run this action with edited settings?") : ckText("Open with edited settings?");
      const body = dialog.querySelector(".message-body");
      body.replaceChildren();
      appendWords(body,action.label,wordRanges(action.label,action.labelStyle));
      if (action.confirmText) body.append(styled("p", "action-question", action.confirmText,action.confirmStyle));
      const cancel = button(edited ? ckText("Stay") : ckText("Cancel"), "button", null, () => dialog.close());
      const choices = dialog.querySelector(".dialog-actions");
      if (edited) {
        const apply = button(custom ? ckText("Apply and run") : ckText("Apply and open"),"button primary",null,()=>{
          const stamp = action.confirm ? "@" + action.confirm : "";
          dialog.close(); send("applyAction","",action.id + stamp + ";" + serialize());
        });
        apply.disabled = hasInvalidDraft() || availableDrafts().length !== drafts.size;
        choices.replaceChildren(apply,
          button(custom ? ckText("Discard and run") : ckText("Discard and open"),"button",null,()=>{dialog.close();run();}),
          cancel);
      } else {
        choices.replaceChildren(cancel, button(ckText("Confirm"),"button primary",null,()=>{dialog.close();run();}));
      }
      dialog.showModal();
      if (action.confirm) cancel.focus();
    });
    control.disabled = !action.available;
    const hint = action.buttonHint ?? (action.value ? ckText("Click to change the value.") : "");
    row(host,action.label,control,action.available ? hint : ckText("Available from the pause menu."),action.image,
      {labelStyle:action.labelStyle,hintStyle:action.available && action.buttonHint && action.hintStyle});
  }
  const settingErrors = {
    settings_account_unavailable: ckText("The game did not return the active account."),
    settings_path_unavailable: ckText("UE4SS cannot open the Windows profile path in the current character encoding."),
    settings_invalid_file: ckText("The settings file is damaged."),
    settings_schema_version: ckText("Unsupported settings file version."),
    settings_invalid_value: ckText("The file contains an invalid value."),
    settings_import_invalid: ckText("The previous config contains invalid values."),
    settings_import_failed: ckText("Could not read the previous config."),
    settings_read_failed: ckText("Could not read settings."),
    settings_loading: ckText("Waiting for settings from the loaded game."),
    settings_storage_unavailable: ckText("Settings storage is unavailable."),
    settings_world_anchor: ckText("Save this world in the game first."),
    settings_replica_conflict: ckText("The game save and local settings differ."),
    result_unknown: ckText("The game did not confirm the write. Reload the world.")
  };
  const persistenceText = {
    staged: ckText("Waiting for game save."),
    staged_local: ckText("Saved locally. Waiting for game save."),
    local_saved: ckText("Saved locally. Transfer to game save pending."),
    save_failed: ckText("The game did not save the changes. Try again at the next save."),
    saved: ckText("Written to game save."),
    mirror_error: ckText("The save is available. Could not update the local copy.")
  };

  function waitingReason(group) {
    return group.status === "settings_loading" || group.status === "settings_waiting_account";
  }
  function clearRead(id) {
    clearTimeout(availability.get(id)?.timer);
    availability.delete(id);
  }
  function refreshNotice(group) {
    if (modId === group.mod && page === "settings") render();
  }
  function startWait(group, state, phase = "waiting") {
    clearTimeout(state.timer);
    state.phase = phase;
    state.timer = setTimeout(() => {
      state.phase = "timeout";
      state.request = null;
      refreshNotice(group);
    }, readTimeout);
  }
  function noticeRow(host, title, hint, tone) {
    const node = element("div", "availability-notice " + tone);
    const icon = element("span", "availability-icon", tone === "waiting" ? "" : tone === "error" ? "!" : "ⓘ");
    icon.setAttribute("aria-hidden","true");
    const body = element("div");
    const summary = element("strong", "", title);
    summary.setAttribute("role", "status");
    body.append(summary, element("span","hint",hint));
    node.append(icon, body);
    host.append(node);
    return body;
  }
  function showUnavailable(host, group) {
    if (group.status === "settings_requires_world" ||
        (group.scope === "world" && waitingReason(group) && data.context === "title")) {
      noticeRow(host,ckText("Load a saved game"),ckText("These settings become available in the loaded world."),"info");
      return;
    }
    if (group.status === "settings_world_anchor") {
      noticeRow(host,settingErrors.settings_world_anchor,ckText("Return to these settings after saving this world."),"info");
      return;
    }
    let state = availability.get(group.id);
    if (!state) {
      state = {registration: group.version.slice(0,group.version.lastIndexOf(".")), status: group.status, phase: "error"};
      availability.set(group.id,state);
      if (group.status === "settings_polling_paused") state.phase = "stopped";
      else if (waitingReason(group)) startWait(group,state);
    }
    const account = group.status === "settings_waiting_account" || group.scope === "profile" && waitingReason(group);
    const code = state.reason || group.status;
    let title, hint;
    if (state.phase === "pausing") {
      title = ckText("Stopping polling…");
      hint = ckText("Waiting for the mod to confirm.");
    } else if (state.phase === "waiting") {
      title = state.request ? ckText("Reading settings again…") : account ? ckText("Identifying the active account…") : ckText("Waiting for the mod…");
      hint = ckText("Values will appear when the mod responds.");
    } else if (state.phase === "stopped") {
      title = ckText("Waiting stopped");
      hint = ckText("Polling is paused for this group. Retry to resume.");
    } else {
      title = state.phase === "timeout" ? (account ? ckText("The game did not return the active account.") : ckText("The settings request timed out."))
        : (Object.hasOwn(settingErrors, code) ? settingErrors[code] : ckText("The mod could not provide these settings."));
      hint = ckText("Retry. If the problem persists, send the report to the mod author.");
    }
    const failed = state.phase === "error" || state.phase === "timeout";
    const waiting = state.phase === "waiting" || state.phase === "pausing";
    const body = noticeRow(host,title,hint,failed ? "error" : waiting ? "waiting" : "info");
    const actions = element("div","availability-actions");
    body.append(actions);
    if (group.canPause && (state.phase === "waiting" || state.phase === "timeout") && group.status !== "settings_polling_paused") {
      const stop = button(ckText("Stop waiting"), "button", group.id+"-stop", () => {
        const seq = send("pauseSettings",group.id,group.version);
        if (!seq) return;
        state.request = seq;
        startWait(group,state,"pausing");
        render();
      });
      stop.disabled = busy();
      actions.append(stop);
    }
    if (waiting) return;
    const retry = button(ckText("Retry"),"button",group.id+"-retry",() => {
      const seq = send("refreshSettings",group.id,group.version);
      if (!seq) return;
      state.request = seq; state.details = false; state.reason = null;
      startWait(group,state);
      render();
    });
    retry.disabled = busy();
    actions.append(retry);
    if (!failed) return;
    const details = element("details", "availability-details");
    details.open = Boolean(state.details);
    details.ontoggle = () => {state.details = details.open};
    const summary = element("summary","",ckText("Details for the mod author"));
    // Only predefined codes and catalog metadata belong in a player-shareable report.
    const diagnostic = state.phase === "timeout" ? (account ? "ACCOUNT_ID_UNAVAILABLE" : "SETTINGS_TIMEOUT")
      : (Object.hasOwn(settingErrors,code) ? code : "MOD_PROVIDER_ERROR");
    const report = [group.mod+" "+(group.modVersion || ""), "Caretaker Kit "+(data.kitVersion || ""),
      group.id, data.context === "game" ? "pause_menu" : "main_menu", diagnostic].join("\n");
    const copy = button(ckText("Copy for author"),"button",group.id+"-copy",() => copyReport(report,copy));
    details.append(summary,element("pre","",report),copy);
    body.append(details);
  }

  window.ckModsReadResult = (seq,id,code) => {
    const state = availability.get(id);
    if (!state || state.request !== seq) return;
    // The SDK may publish its recovered values on the next tick.
    if (code === "ok" || (state.phase !== "pausing" &&
        ["settings_conflict","settings_loading","settings_waiting_account"].includes(code))) return;
    clearTimeout(state.timer);
    state.phase = code === "result_unknown" ? "timeout" : "error";
    state.request = null; state.reason = code;
    const group = data.preferences.find(g => g.id === id);
    if (group) refreshNotice(group);
  };
  const tagLabel = tag => tag === "debug" ? ckText("Debug") : tag === "cheat" ? ckText("Cheats") : tag;
  function fieldTag(tag) {
    const mark = element("span","field-tag",tag === "debug" ? "⚒" : tag === "cheat" ? "ϟ" : "•");
    mark.title = tagLabel(tag); mark.setAttribute("aria-label",tagLabel(tag));
    return mark;
  }
  function fieldTags(field) { return [...new Set((field.tags || "").split(",").filter(Boolean))]; }
  function equalValue(field, left, right) {
    if (field.type === "number" && left !== "" && right !== null) return Number(left) === Number(right);
    return String(left) === String(right);
  }
  function issue(field, value) {
    if (field.type === "number") {
      const n = Number(value);
      if (value === "" || !Number.isFinite(n) || (field.integer && !Number.isInteger(n))) return ckText("Enter a valid number.");
      if ((field.min != null && n < field.min) || (field.max != null && n > field.max)) return ckText("Outside the allowed range.");
      const steps = (n - (field.min ?? 0)) / field.step;
      if (field.step && Math.abs(steps - Math.round(steps)) > 1e-7) return ckText("Use the specified step.");
    }
    if (field.type === "string" && !field.multiple && new TextEncoder().encode(value).length > 192)
      return ckText("Text is too long.");
    if (field.widget === "quantity" && value !== "all" && (!/^[1-9]\d*$/.test(value) || Number(value) > 2147483647))
      return ckText("Enter a whole number from 1 to 2147483647 or choose All.");
    return "";
  }
  function helpButton(text, name, id, styles) {
    const wrap = element("span","preference-help");
    const info = button("ⓘ","field-symbol",null,() => {
      wrap.classList.remove("dismissed");
      const pinned = wrap.classList.toggle("pinned");
      info.setAttribute("aria-expanded",String(pinned));
    });
    info.setAttribute("aria-label",ckText("More information") + " · " + name);
    info.setAttribute("aria-expanded","false");
    const tip = element("span","field-tooltip");
    tip.setAttribute("role","tooltip"); tip.id="help-"+id;
    info.setAttribute("aria-describedby",tip.id);
    info.onfocus = wrap.onmouseenter = () => wrap.classList.remove("dismissed");
    const ranges = wordRanges(text,styles);
    let offset = 0;
    for (const line of text.split("\n")) {
      const paragraph = element("span","help-line");
      const content = line.replace(/\r$/,"").replace(/^[-*] /, "• ");
      let pos = offset;
      for (const token of content.split(/(\*\*[^*]+\*\*|`[^`]+`)/g)) {
        const trim = token.startsWith("**") && token.endsWith("**") ? 2 :
          token.startsWith("`") && token.endsWith("`") ? 1 : 0;
        if (trim) {
          const inline = element(trim === 2 ? "strong" : "code");
          appendWords(inline,token.slice(trim,-trim),ranges,pos+trim);
          paragraph.append(inline);
        } else appendWords(paragraph,token,ranges,pos);
        pos += token.length;
      }
      offset += line.length+1;
      tip.append(paragraph);
    }
    wrap.append(info,tip); return wrap;
  }

  function sliderTrack(input) {
    const track = element("div","field-track");
    track.setAttribute("aria-hidden","true");
    const span = Number(input.max) - Number(input.min);
    const intervals = span / Number(input.step);
    if (span > 0 && Number.isFinite(intervals) && intervals >= 1 - 1e-9) {
      const last = Math.floor(intervals + 1e-9);
      // Sample actual stops for dense ranges without changing what the slider can select.
      const divisions = Math.min(last,16);
      for (let i = 0; i <= divisions; i++) {
        const index = Math.round(i / divisions * last);
        const mark = element("span","field-stop");
        mark.style.left = Math.min(100,index / intervals * 100) + "%";
        track.append(mark);
      }
    }
    return track;
  }

  function preferenceEditor(field, disabled, change) {
    const options = field.options || [];
    const widget = field.widget || (field.multiple ? "checkboxes" : options.length ? "select" :
      field.type === "boolean" ? "toggle" : "input");
    const root = element("div","preference-editor");
    let current, paint;
    const input = element(widget === "select" ? "select" : widget === "textarea" ? "textarea" : "input");
    input.id = "preference-" + field.id;
    const name = node => { node.setAttribute("aria-label",field.label); node.disabled = disabled; };
    name(input);
    const set = value => { current = String(value); paint(); };
    const choose = value => { set(value); change(current); };
    if (widget === "segments" || widget === "checkboxes") {
      root.classList.add("field-choices");
      root.setAttribute("role","group");
      root.setAttribute("aria-label",field.label);
      if (widget === "checkboxes") {
        const checks = options.map(opt => {
          const box = element("input");
          box.type = "checkbox"; box.value = opt.id; box.disabled = disabled;
          const item = element("label","field-check");
          item.append(box,document.createTextNode(opt.label));
          root.append(item);
          box.onchange = () => choose(checks.filter(check => check.checked).map(check => check.value).join(","));
          return box;
        });
        paint = () => {
          const selected = new Set(current.split(","));
          checks.forEach(box => { box.checked = selected.has(box.value); });
        };
      } else {
        const buttons = options.map(opt => {
          const node = button(opt.label,"button",null,() => choose(opt.id));
          node.disabled = disabled; root.append(node); return node;
        });
        paint = () => buttons.forEach((node,i) => node.setAttribute("aria-pressed",String(current === options[i].id)));
      }
    } else if (widget === "slider") {
      // Choices and declared stops are evenly spaced, so the range input holds an index into them.
      const stops = options.length ? options : (field.stops || []).map(n => ({id:String(n),label:String(n)}));
      const step = field.step ?? (field.integer ? 1 : "any");
      input.type = "range";
      input.min = stops.length ? 0 : field.min; input.max = stops.length ? stops.length-1 : field.max;
      input.step = stops.length ? 1 : step;
      const scale = element("div","field-scale"), ticks = element("div","field-ticks");
      const output = element(field.editable ? "input" : "output"), reading = element("div","field-reading");
      if (field.editable) {
        reading.classList.add("editable");
        name(output);
        output.id = input.id + "-value"; output.type = "number"; output.className = "text";
        output.min = field.min; output.max = field.max; output.step = step; output.required = true;
        output.oninput = () => choose(output.value);
      }
      // Invisible copies of the widest readings keep the track in place while the value changes.
      const readings = options.length ? options.map(opt => opt.label)
        : [field.min, field.max, field.min + (field.step ?? 0), field.max - (field.step ?? 0), field.defaultValue, field.value]
          .map(value => String(Number((Number(value) || 0).toFixed(6))));
      for (const text of [...new Set(readings)].sort((a,b) => b.length - a.length).slice(0,6)) {
        const size = element("span","",text);
        size.setAttribute("aria-hidden","true");
        reading.append(size);
      }
      reading.append(output);
      const pick = () => choose(stops.length ? stops[Math.round(input.valueAsNumber)].id : input.value);
      input.oninput = pick;
      const rail = element("div","field-rail");
      const track = sliderTrack(input);
      rail.append(track,input);
      scale.append(rail);
      input.onclick = () => {
        if (input.classList.contains("legacy-position")) pick();
      };
      input.onkeydown = event => {
        // Between stops, the first arrow press moves to the neighbouring stop on that side.
        const at = input.valueAsNumber, up = ["ArrowRight","ArrowUp"].includes(event.key);
        if (!stops.length || Number.isInteger(at) || !up && !["ArrowLeft","ArrowDown"].includes(event.key)) return;
        event.preventDefault();
        choose(stops[up ? Math.ceil(at) : Math.floor(at)].id);
      };
      // The thumb's position, or null for a value the slider cannot show.
      const locate = () => {
        const exact = stops.findIndex(stop => equalValue(field,stop.id,current));
        if (exact >= 0) return exact;
        if (options.length) return null;
        const value = Number(current);
        if (!stops.length && !field.editable) return current;
        if (current === "" || !(value >= field.min && value <= field.max)) return null;
        if (!stops.length) return value;
        const next = stops.findIndex(stop => Number(stop.id) > value);
        const from = Number(stops[next-1].id), to = Number(stops[next].id);
        return next - 1 + (value - from) / (to - from);
      };
      // Long catalogs still use the slider. fitCaptions makes room for the captions of short ones.
      if (stops.length && stops.length <= 8) {
        stops.forEach((opt,i) => {
          const tick = button(opt.label,"field-tick",null,() => choose(opt.id));
          tick.style.left = (stops.length > 1 ? i / (stops.length-1) * 100 : 0) + "%";
          tick.disabled = disabled; ticks.append(tick);
        });
        scale.append(ticks);
      }
      root.append(scale,reading);
      paint = () => {
        const pos = locate(), legacy = pos === null;
        // Leave an old off-grid value intact until the player chooses a stop.
        if (stops.length) input.step = Number.isInteger(pos) ? 1 : "any";
        input.value = legacy ? input.min : pos;
        input.classList.toggle("legacy-position",legacy);
        const span = Number(input.max) - Number(input.min);
        const fraction = span > 0 && !legacy ? (input.valueAsNumber - Number(input.min)) / span : 0;
        track.style.setProperty("--fill",fraction * 100 + "%");
        const text = options[pos]?.label ?? current;
        if (!field.editable) output.textContent = text;
        else if (output.value !== current) output.value = current;
        input.setAttribute("aria-valuetext",[text,field.unit].filter(Boolean).join(" "));
        [...ticks.children].forEach((b,i) => b.setAttribute("aria-pressed",String(i===pos)));
      };
    } else if (widget === "quantity") {
      const mode = element("select");
      name(mode);mode.add(new Option(ckText("Quantity"),"count"));mode.add(new Option(ckText("All"),"all"));
      input.type="text";input.inputMode="numeric";input.className="text";
      let previous = field.defaultValue === "all" ? "1" : String(field.defaultValue);
      mode.onchange = () => choose(mode.value === "all" ? "all" : previous);
      input.oninput = () => choose(input.value);
      root.append(mode,input);
      paint = () => {
        mode.value=current==="all"?"all":"count";input.hidden=current==="all";
        if (!input.hidden) { previous=current;input.value=current; }
      };
    } else {
      if (widget === "select") for (const opt of options) input.add(new Option(opt.label,opt.id));
      else if (widget === "toggle") { input.type="checkbox";input.className="toggle";input.setAttribute("role","switch"); }
      else {
        if (widget !== "textarea") input.type = widget === "color" ? "color" : field.type === "number" ? "number" : "text";
        input.className="text";
        if (field.type === "number") {
          if (field.min != null) input.min=field.min;
          if (field.max != null) input.max=field.max;
          input.step=field.step ?? (field.integer ? 1 : "any");input.required=true;
        } else input.maxLength=192;
      }
      input.oninput = () => choose(widget === "toggle" ? String(input.checked) : input.value);
      root.append(input);
      paint = () => { if (widget==="toggle") input.checked=current==="true";else if(input.value!==current) input.value=current; };
    }
    if (field.unit) root.append(element("span","field-unit",field.unit === "meter" ? ckText("m") : field.unit));
    return {root,set,focus:() => root.querySelector("input:not([hidden]),select,button,textarea")?.focus()};
  }
  // A slider whose captions would touch takes the whole row. If that is still too narrow,
  // keep the ends and the captions that fit between them. The reading always names the current stop.
  function fitCaptions() {
    for (const ticks of byId("fields").querySelectorAll(".field-ticks")) {
      const row = ticks.closest(".preference-row"), captions = [...ticks.children], last = captions.length - 1;
      const fitting = wide => {
        row.classList.toggle("wide-choices",wide);
        for (const node of captions) { node.hidden = false; node.style.removeProperty("--shift"); }
        const scale = ticks.parentElement.getBoundingClientRect();
        // The caption's padding may reach past the ends of the scale. Its text may not.
        const from = scale.left - 4, to = scale.right + 4;
        const spans = captions.map(node => {
          const box = node.getBoundingClientRect(), shift = Math.max(from - box.left,0) + Math.min(to - box.right,0);
          return {shift,left:box.left + shift,right:box.right + shift};
        });
        const kept = new Set(), end = last ? spans[last].left : to + 1;
        if (spans[0].right > end) return kept;
        kept.add(0).add(last);
        let edge = spans[0].right;
        for (let i = 1; i < last; i++) {
          const {left,right} = spans[i], nudge = edge > left ? edge - left : Math.min(end - right,0);
          // A caption may move a little while its stop stays above it.
          if (Math.abs(nudge) > (right - left) / 4 || left + nudge < edge || right + nudge > end) continue;
          spans[i].shift += nudge; kept.add(i); edge = right + nudge;
        }
        captions.forEach((node,i) => { if (spans[i].shift) node.style.setProperty("--shift",spans[i].shift + "px"); });
        return kept;
      };
      let kept = fitting(false);
      if (kept.size < captions.length) kept = fitting(true);
      captions.forEach((node,i) => { node.hidden = !kept.has(i); });
    }
  }
  function visibleSetting(field, hidden) {
    if (field.alwaysVisible || field.id === revealedField) return true;
    const blocked = fieldTags(field).filter(tag => !data.visibility?.[tag]);
    for (const tag of blocked) hidden.set(tag, (hidden.get(tag) || 0) + 1);
    return blocked.length === 0;
  }
  function fieldValue(field, value) {
    const choices = field.options || [];
    let text;
    if (field.multiple) {
      const selected = String(value).split(",").filter(Boolean);
      text = selected.map(id => choices.find(o => o.id === id)?.label ?? id).join(", ") || ckText("None");
    } else {
      text = choices.find(o => equalValue(field,o.id,value))?.label;
      if (text == null && field.type === "boolean") text = ckText(String(value) === "true" ? "On" : "Off");
      if (text == null && field.widget === "quantity" && value === "all") text = ckText("All");
      if (text == null) text = value === "" ? '""' : String(value);
    }
    return [text,field.unit === "meter" ? ckText("m") : field.unit].filter(Boolean).join(" ");
  }
  function restartChanges() {
    const changes = [];
    for (const group of data.preferences) {
      if (group.status !== "ready") continue;
      for (const field of group.fields) {
        if (field.restart && field.restartFrom != null) changes.push({group,field});
      }
    }
    return changes;
  }
  function toggleRestarts() {
    if (busy()) return;
    if (page === "restart") select(modId,beforeRestartPage);
    else {
      beforeRestartPage = page;
      select(modId,"restart");
    }
  }
  const restartNotice = button("","restart-notice","restart-notice",toggleRestarts);
  const restartCount = element("span","restart-count");
  const restartLink = element("span","restart-link");
  const restartMark = element("span","restart-mark","↻");
  restartMark.setAttribute("aria-hidden","true");
  restartNotice.hidden = true;
  restartNotice.setAttribute("aria-controls","fields");
  restartNotice.append(restartMark,element("span","",ckText("Game restart required")),restartCount,restartLink);
  byId("settings").querySelector(".topbar").after(restartNotice);
  const restoreAll = button(ckText("Restore startup values"),"button restart-restore","restore-startup",
    () => restoreStartup(restartChanges()));
  restoreAll.hidden = true;
  byId("mod-title").after(restoreAll);

  function jumpToSetting({group,field}) {
    if (busy()) return;
    // Reveal just this row until the player navigates away. Keep global filters intact.
    modId = group.mod;
    page = "settings";
    revealedField = field.id;
    render();
    const row = byId("field-" + field.id);
    row?.scrollIntoView({block:"center"});
    row?.querySelector(".preference-editor :is(input:not([hidden]),select,button,textarea)")?.focus({preventScroll:true});
  }
  function canRestore({group,field}) {
    const edit = drafts.get(field.id);
    return (!edit || (edit.before === group.version && !equalValue(field,edit.target,field.restartFrom))) &&
      !issue(field,String(field.restartFrom));
  }
  function restoreStartup(changes) {
    if (busy()) return;
    for (const {group,field} of changes.filter(canRestore)) {
      drafts.set(field.id,{before:group.version,saved:field.value,target:String(field.restartFrom)});
    }
    status();
    render();
    byId("apply").focus({preventScroll:true});
  }
  function showRestarts(host,tabs,changes) {
    const header = element("div","restart-grid restart-heading");
    header.append(element("span","",ckText("Setting")),element("span","",ckText("At launch")),
      element("span","",ckText("After restart")));
    host.append(header);
    let previous;
    for (const item of changes) {
      const {group,field} = item;
      if (previous !== group) {
        const mod = tabs.find(tab => tab.id === group.mod);
        const name = group.modName || mod?.label || group.mod;
        const heading = element("h3","restart-group");
        const mark = icon(mod?.icon);
        if (mark) heading.append(mark);
        heading.append(document.createTextNode(name === group.label ? name : name + " · " + group.label));
        host.append(heading);
        if (group.scope) host.append(element("div","hint",[group.scope === "world" ? ckText("This world") :
          ckText("Profile"),persistenceText[group.persistence]].filter(Boolean).join(" · ")));
        previous = group;
      }
      const row = element("div","restart-item");
      const jump = button("","restart-grid restart-jump","jump-"+field.id,() => jumpToSetting(item));
      jump.disabled = busy();
      const label = styled("span","restart-name",field.label,field.labelStyle);
      const edit = drafts.get(field.id);
      if (edit) {
        const restoring = edit.before === group.version && equalValue(field,edit.target,field.restartFrom);
        label.append(element("span","hint",restoring ? ckText("Restore on OK") : ckText("Changed")));
      }
      const from = fieldValue(field,field.restartFrom), to = fieldValue(field,field.value);
      jump.append(label,element("span","restart-before",from),element("span","restart-after",to));
      jump.title = ckText("Settings") + " · " + field.label;
      const restore = button("↶","button restart-one","restore-"+field.id,() => restoreStartup([item]));
      restore.title = ckText("Restore startup value") + " · " + field.label;
      restore.setAttribute("aria-label",restore.title);
      restore.disabled = busy() || !canRestore(item);
      row.append(jump,restore);
      host.append(row);
    }
    restoreAll.disabled = busy() || !changes.some(canRestore);
  }
  function showPreferences(host, group, hidden) {
    const fields = group.fields.filter(field => visibleSetting(field, hidden));
    if (!fields.length) return;
    host.append(styled("h3", "preference-heading", group.label,group.labelStyle));
    if (group.scope) {
      const scope = group.scope === "profile" ? ckText("Profile") : ckText("This world");
      host.append(element("p", "hint", [scope, group.status === "ready" && persistenceText[group.persistence]].filter(Boolean).join(" · ")));
    }
    if (group.status === "settings_replica_conflict") {
      const body = noticeRow(host,settingErrors.settings_replica_conflict,ckText("Choose which copy to use."),"info");
      for (const [choice, label] of [["save", ckText("Use game data")], ["local", ckText("Use local copy")]]) {
        const control = button(label, "button", group.id + "-" + choice,
          () => send("resolvePreference", group.id, group.version + "/" + choice));
        control.disabled = busy();
        body.append(control);
      }
      return;
    }
    if (group.status !== "ready") return showUnavailable(host,group);
    for (const field of fields) {
      const tags = fieldTags(field);
      const edit = drafts.get(field.id);
      let current = edit?.target ?? (field.value == null ? "" : String(field.value));
      const disabled = busy();
      const editor = preferenceEditor(field,disabled,value => update(value));
      const hint = [field.hint,field.restart && field.restartFrom == null && ckText("Takes effect after restart.")].filter(Boolean).join(" · ");
      const box = row(host,field.label,editor.root,hint,null,field);
      box.id = "field-" + field.id;
      box.classList.toggle("restart-destination",field.id === revealedField);
      if (field.restartFrom != null) {
        box.firstChild.append(element("span","hint restart-saved","↻ " + ckText("At launch") + " · " + fieldValue(field,field.restartFrom)));
      }
      box.classList.add("preference-row");
      box.classList.toggle("wide-choices",editor.root.classList.contains("field-choices") && field.options.length > 3);
      const controls = box.querySelector(".control"), title = box.querySelector(".row-title");
      for (const tag of tags) title.after(fieldTag(tag));
      if (field.description) title.after(helpButton(field.description,field.label,field.id,field.helpStyle));
      const error = element("span","field-error");error.setAttribute("role","alert");controls.after(error);
      let conflictNote, keepDraft;
      const reset = button("↶","button field-reset",null,() => { update(String(field.defaultValue)); editor.focus(); });
      reset.title=ckText("Default") + " · " + fieldValue(field,field.defaultValue);
      reset.setAttribute("aria-label",ckText("Reset · ")+field.label);
      controls.append(reset);
      function mark() {
        const changed=drafts.has(field.id),atDefault=equalValue(field,current,field.defaultValue);
        box.classList.toggle("row-dirty",changed);box.querySelector(".row-change").hidden=!changed;
        reset.disabled=disabled||atDefault;reset.classList.toggle("at-default",atDefault||field.value==null);
        error.textContent=changed ? issue(field,current) : "";error.hidden=!error.textContent;
        editor.set(current);
      }
      function update(value) {
        current=value;
        if(equalValue(field,value,field.value)) drafts.delete(field.id);
        else drafts.set(field.id,{before:group.version,saved:field.value,target:value});
        conflictNote?.remove();keepDraft?.remove();mark();status();updateFooter();
        if (field.language) {
          if (drafts.has(field.id)) send("previewLanguage",field.id,group.version + "/" + value);
          render();
        }
      }
      if(edit && edit.before!==group.version) {
        conflictNote=element("span","hint",ckText("Current saved value: ")+JSON.stringify(field.value));
        title.parentElement.append(conflictNote);
        keepDraft=button(ckText("Keep my value"),"button",null,()=>update(current));
        keepDraft.setAttribute("aria-label",ckText("Keep my value · ")+field.label);keepDraft.disabled=disabled;
        controls.append(keepDraft);
      }
      mark();
    }
  }
  function showShortcut(host, action, opening = false) {
    const id = "shortcut-" + action.id;
    const control = button("", "key-button", id, () => {
      window.ShortcutEditor.open({
        label: action.label, modName: byId("mod-title").textContent, value: action.assigned, defaultValue: action.defaultKey,
        conflicts: chord => {
          const canonical = window.ShortcutEditor.canonical;
          chord = canonical(chord);
          const base = chord.split("+").pop();
          if (!opening && canonical(data.opening ?? "F1").split("+").pop() === base) return ckText("Quick actions");
          return data.actions.find(other => other.id !== action.id && (opening
            ? canonical(other.assigned || "").split("+").pop() === base : canonical(other.assigned || "") === chord))?.label ?? "";
        },
        onChange: (chord, reset) => send(opening ? "quickkey" : "shortcut",action.id,reset ? "@default" : chord, () => byId(id)?.focus())
      });
    });
    const parts = window.ShortcutEditor.partsFor(action.assigned);
    if (action.assigned) for (const key of parts) control.append(element("kbd","",key));
    else control.textContent = ckText("Unassigned");
    control.setAttribute("aria-label",action.label + " · " + (parts.join(" + ") || ckText("Unassigned")));
    row(host,action.label,control,action.conflict ? ckText("The default shortcut is already in use.") : "",null,{labelStyle:action.labelStyle});
  }
  function icon(spec) {
    if (!spec) return;
    let node;
    if (spec.src && /^data:image\/(?:png|jpeg|webp|svg\+xml);base64,[A-Za-z0-9+/]+=*$/u.test(spec.src)) {
      node = element("img");
      node.alt = "";
      node.onerror = () => node.remove();
      node.src = spec.src;
    } else {
      const path = window.ckModIcons?.[spec.preset]?.path;
      if (!path) return;
      const ns = "http://www.w3.org/2000/svg";
      node = document.createElementNS(ns,"svg");
      node.setAttribute("viewBox","0 0 24 24");
      node.setAttribute("fill","none");
      node.setAttribute("stroke","currentColor");
      node.setAttribute("stroke-width","1.65");
      node.setAttribute("stroke-linecap","round");
      node.setAttribute("stroke-linejoin","round");
      const shape = document.createElementNS(ns,"path");
      shape.setAttribute("d",path);
      node.append(shape);
    }
    node.setAttribute("class","mod-icon");
    node.setAttribute("aria-hidden","true");
    return node;
  }
  function render() {
    const focus = document.activeElement?.id;
    const tabs = modList();
    const changes = restartChanges();
    if (!changes.length && page === "restart") page = beforeRestartPage;
    const reviewing = page === "restart";
    restoreAll.hidden = !reviewing;
    restoreAll.parentElement.classList.toggle("restart-review",reviewing);
    restartNotice.hidden = !changes.length;
    restartNotice.setAttribute("aria-expanded",String(reviewing));
    restartCount.textContent = String(changes.length);
    restartLink.textContent = reviewing ? ckText("Back to settings") : ckText("Show changes");
    const mod = tabs.find(item => item.id === modId) || tabs[0];
    const cache = previews.get(mod.id);
    const preview = cache && drafts.get(cache.field)?.target === cache.language &&
      cache.groups.every(group => data.preferences.some(live => live.id === group.id && live.version === group.version)) ? cache : null;
    const actions = data.actions.filter(action => action.mod === mod.id).map(action =>
      preview?.actions[action.id] ? {...action,labelStyle:null,hintStyle:null,confirmStyle:null,...preview.actions[action.id]} : action);
    const visibleActions = actions.filter(action => fieldTags(action).every(tag => data.visibility?.[tag]));
    const keys = visibleActions.filter(action => action.keyVisible);
    modId = mod.id;
    const showCompatibilityTab = modId === kit.id && data.visibility?.debug;
    if ((page === "keys" && !keys.length) || (page === "compatibility" && !showCompatibilityTab)) page = "settings";
    const menu = byId("mods"), sections = byId("sections"), host = byId("fields");
    const scrollTop = displayedMod === modId && displayedPage === page ? host.scrollTop : 0;
    displayedMod = modId; displayedPage = page;
    byId("mod-title").textContent = reviewing ? ckText("After restart") : mod.label;
    list.render(menu, {
      mods: tabs.map(item => ({...item, own:item === tabs[0]})), current: reviewing ? null : mod.id,
      icon, select: id => select(id,"settings"), dirty: () => [...drafts.keys()]
    });
    sections.hidden = reviewing;
    sections.replaceChildren(section("settings",mod.settings));
    if (mod.id === kit.id) {
      const tab = section("external",ckText("Other mods’ hotkeys"));
      tab.append(fieldTag("debug"));
      sections.append(tab);
    }
    if (showCompatibilityTab) {
      const tab = section("compatibility", ckText("Compatibility"));
      const mark = fieldTag("debug");
      mark.setAttribute("aria-hidden","true");
      tab.title = ckText("Developer tools");
      tab.append(mark);
      sections.append(tab);
    }
    if (keys.length) sections.append(section("keys",ckText("Shortcuts")));
    const expanded = new Set(Array.from(host.querySelectorAll(".external-hotkey[open]"), item => item.dataset.source));
    host.replaceChildren();
    const tags = new Set(["debug","cheat",...data.preferences.flatMap(g => g.fields.flatMap(fieldTags)),...data.actions.flatMap(fieldTags)]);
    let filters=byId("field-filters");
    if(!filters){filters=element("div","field-filters");filters.id="field-filters";menu.after(filters);}
    filters.replaceChildren(element("span","hint",ckText("Show in all mods")));
    for(const tag of tags){
      const caption=element("label"); const check=element("input");check.type="checkbox";
      check.checked=Boolean(data.visibility?.[tag]);check.disabled=busy();
      check.onchange=()=>send("visibility",tag,check.checked?"1":"0");
      const icon = fieldTag(tag);
      icon.setAttribute("aria-hidden","true");
      caption.append(check,icon,document.createTextNode(tagLabel(tag)));filters.append(caption);
    }
    if (reviewing) showRestarts(host,tabs,changes);
    else if (page === "external" && mod.id === kit.id) externalHotkeys(host, expanded);
    else if (page === "compatibility") showCompatibility(host);
    else if (mod.id === kit.id) wheel(host);
    else if (page === "settings") {
      const groups = preview?.groups ?? data.preferences.filter(group => group.mod === mod.id);
      const hidden = new Map();
      groups.forEach(group => showPreferences(host,group,hidden));
      for (const action of actions) {
        if (action.setting != null && !action.replaced) visibleSetting(action, hidden);
      }
      const worldActions = [];
      for (const action of visibleActions.filter(a => !a.replaced)) {
        if (data.context === "title" && action.gameplay && !action.available) worldActions.push(action.label);
        else showAction(host,action);
      }
      if (worldActions.length) {
        host.append(element("h3","preference-heading",ckText("In game")));
        noticeRow(host,ckText("Load a saved game"),ckText("Available after loading: {0}",worldActions.join(", ")),"info");
      }
      if (hidden.size) {
        const summary = element("div","hidden-settings");
        summary.setAttribute("role","status");
        summary.append(element("span","hint",ckText("Hidden settings")));
        for (const tag of tags) {
          if (!hidden.has(tag)) continue;
          const count = element("span","hidden-count");
          const icon = fieldTag(tag);
          icon.setAttribute("aria-hidden","true");
          count.append(icon,document.createTextNode(tagLabel(tag) + " " + hidden.get(tag)));
          summary.append(count);
        }
        host.append(summary);
      }
    }
    else keys.forEach(action => showShortcut(host,action));
    fitCaptions();
    host.scrollTop = scrollTop;
    if (focus) byId(focus)?.focus({preventScroll:true});
    updateFooter();
  }
  function select(id, nextPage) {
    if (busy() || id === modId && nextPage === page && !revealedField) return;
    if (page === "external") {
      hotkeyScan = null;
      hotkeyCommand("leave");
    }
    revealedField = null;
    modId = id; page = nextPage;
    if (nextPage === "external") startHotkeys("");
    else render();
  }
  function close() {
    send("close");
  }
  const dirtyCount = element("span","dirty-count");
  dirtyCount.id = "dirty-count"; dirtyCount.setAttribute("aria-live","polite");
  byId("state").before(dirtyCount);
  byId("defaults").textContent = ckText("Revert");
  byId("apply").textContent = ckText("OK");
  byId("close").onclick = byId("cancel").onclick = close;
  byId("apply").onclick = () => {
    const edits = availableDrafts();
    send(edits.length < drafts.size ? "applyKeep" : "apply","",serialize(edits)); render();
  };
  byId("defaults").onclick = () => {
    if (busy() || drafts.size === 0) return;
    drafts.clear(); status(ckText("Unsaved changes discarded.")); render();
  };
  status();
  window.addEventListener("resize",fitCaptions);
  document.addEventListener("keydown", event => {
    if (event.key === "Escape") {
      const tips = document.querySelectorAll(".preference-help:not(.dismissed):is(.pinned,:hover,:focus-within)");
      if (tips.length) {
        event.preventDefault();
        for (const tip of tips) {
          tip.classList.remove("pinned"); tip.classList.add("dismissed");
          tip.firstChild.setAttribute("aria-expanded","false");
        }
        return;
      }
    }
    if (event.key === "Escape" && !document.querySelector("dialog[open]")) {
      event.preventDefault();
      if (page === "restart") toggleRestarts();
      else close();
    }
  });
  window.ckModsUpdate = model => {
    if (model.modList !== undefined) {
      list.load(model.modList);
      delete model.modList;
    }
    const changed = JSON.stringify(model) !== JSON.stringify(data);
    data = model;
    paintTheme();
    for (const [id,state] of availability) {
      const group = model.preferences.find(g => g.id === id);
      if (!group || group.status !== state.status ||
          group.version.slice(0,group.version.lastIndexOf(".")) !== state.registration) clearRead(id);
    }
    if (!modId) {
      modId = model.initialMod || (model.actions.some(action => action.mod === "paintmanager") ? "paintmanager" : kit.id);
      if (model.showRestarts) page = "restart";
      restoreDraft(model.draft);
    }
    for (const action of model.actions) {
      if (drafts.get(action.id)?.target === action.setting) drafts.delete(action.id);
    }
    for (const group of model.preferences) {
      for (const field of group.fields) {
        const edit = drafts.get(field.id);
        if (!edit) continue;
        if (group.status !== "ready") { edit.interrupted = true; continue; }
        if (edit.target === String(field.value)) drafts.delete(field.id);
        else if (edit.before === group.version) edit.saved = field.value;
        // A group revision also changes when a different field is edited. Keep this
        // draft valid only while its own saved value and registration still match.
        else if (!edit.interrupted && !group.scope && edit.saved === field.value &&
          edit.before.slice(0, edit.before.lastIndexOf(".")) === group.version.slice(0, group.version.lastIndexOf("."))) {
          edit.before = group.version;
        }
      }
    }
    if (changed) render();
  };
  window.ckModsPreview = (field,language,groups,actions) => {
    previews.set(field.split("/")[0],{field,language,groups,actions});
  };
  window.ckModsResult = (seq, ok, message) => {
    if (!pending || pending.seq !== seq) return;
    const {done, quiet} = pending;
    pending = null;
    next();
    if (quiet) {
      if (!ok) status(message,true);
      done?.(ok);
      return;
    }
    status(message,!ok);
    render();
    done?.(ok);
    updateFooter();
  };
  window.ckModsSaving = seq => {
    if (pending?.seq === seq) status(ckText("Saving…"));
  };
  const brandIcon = icon({preset:"waves"});
  if (brandIcon) document.querySelector(".brand canvas")?.replaceWith(brandIcon);
  byId("settings").hidden = true;
  const update = window.ckModsUpdate;
  window.ckModsUpdate = model => { byId("settings").hidden = false; update(model); };
  document.title = "CKM|ready";
})();
