(() => {
  "use strict";
  const mods = window.settingsCatalog;
  const byId = id => document.getElementById(id);
  const fields = mods.flatMap(mod => mod.sections.flatMap(section => section.fields));
  const editable = fields.filter(field => !["action", "readonly"].includes(field.type));
  const defaults = Object.fromEntries(editable.map(field => [field.id, field.default]));
  const clone = value => JSON.parse(JSON.stringify(value));
  const same = (left, right) => JSON.stringify(left) === JSON.stringify(right);
  const storageKey = "caretaker-kit.mod-settings.prototype.v1";
  let saved = clone(defaults);
  let mod = mods.find(item => item.id === "paint");
  let section = mod.sections[0];
  const lastSection = new Map();

  function validation(field, value) {
    const known = item => field.options.some(([key]) => item === key);
    function numeric(n) {
      if (!Number.isFinite(n) || n < field.min || n > field.max) return false;
      const ticks = (n - field.min) / (field.step || 1);
      return Math.abs(ticks - Math.round(ticks)) < 0.000001;
    }
    switch (field.type) {
      case "number": case "slider":
        return numeric(value) ? "" : `Enter a number from ${field.min} to ${field.max} in steps of ${field.step || 1}.`;
      case "rangePair":
        if (!Array.isArray(value) || value.length !== 2 || !value.every(numeric)) return `Both limits must be between ${field.min} and ${field.max} in steps of ${field.step || 1}.`;
        return value[0] <= value[1] ? "" : "The lower limit exceeds the upper limit.";
      case "select": case "segments": return known(value) ? "" : "Choose a value from the list.";
      case "toggle": return typeof value === "boolean" ? "" : "Choose a state.";
      case "color": return /^#[0-9A-F]{6}$/i.test(value) ? "" : "Enter a six-digit hex color, such as #65C8BA.";
      case "text": case "textarea":
        return typeof value === "string" && value.length <= field.maxLength ? "" : `Maximum ${field.maxLength} characters.`;
      case "multi": case "reorder":
        if (!Array.isArray(value) || new Set(value).size !== value.length || !value.every(known)) return "Check the list entries.";
        return field.type === "reorder" && value.length !== field.options.length ? "An item is missing from the list." : "";
      case "shortcut": return typeof value === "string" ? "" : "Choose a shortcut.";
      default: return "";
    }
  }
  let loadMessage = "";
  try {
    const stored = JSON.parse(localStorage.getItem(storageKey));
    if (stored && typeof stored === "object") {
      for (const field of editable) {
        if (Object.hasOwn(stored, field.id) && !validation(field, stored[field.id])) saved[field.id] = stored[field.id];
      }
    }
  } catch {
    loadMessage = "Could not read browser settings.";
  }
  let draft = clone(saved);

  function el(tag, cls, text) {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined) node.textContent = text;
    return node;
  }
  function button(text, cls, onClick) {
    const node = el("button", cls, text);
    node.type = "button";
    node.addEventListener("click", onClick);
    return node;
  }
  const dirty = () => editable.filter(field => !same(draft[field.id], saved[field.id]));
  function status(message, isError = false) {
    const count = dirty().length;
    byId("state").textContent = message ?? (count ? `Unsaved changes · ${count}` : "");
    byId("state").dataset.kind = isError ? "error" : "";
  }
  function conflict(ownerId, chord) {
    if (!chord) return "";
    if (chord.split("+").at(-1) === "F1") return "Caretaker Kit quick menu";
    for (const m of mods) {
      for (const tab of m.sections) {
        const match = tab.fields.find(f => f.type === "shortcut" && f.id !== ownerId && draft[f.id] === chord);
        if (match) return m.label + " · " + match.label;
      }
    }
    return "";
  }
  function errorFor(field) {
    if (field.enabledBy && !draft[field.enabledBy]) return "";
    const error = validation(field, draft[field.id]);
    if (error || field.type !== "shortcut") return error;
    const owner = conflict(field.id, draft[field.id]);
    return owner ? "Already assigned to — " + owner + "." : "";
  }
  function decorateField(field) {
    const row = byId("row-" + field.id);
    const error = errorFor(field);
    const errorLabel = row.querySelector(".error");
    errorLabel.textContent = error;
    errorLabel.hidden = !error;
    const disabled = Boolean(field.enabledBy && !draft[field.enabledBy]);
    row.querySelectorAll("input,select,textarea,button").forEach(node => {
      if (field.enabledBy) node.disabled = disabled || node.dataset.limit === "true";
      if (error) node.setAttribute("aria-invalid", "true");
      else node.removeAttribute("aria-invalid");
    });
  }
  function change(field, value) {
    draft[field.id] = value;
    section.fields.forEach(decorateField);
    updatePreview();
    status();
  }

  // Small line icons stay sharp in the navigation regardless of its current scale.
  function icon(canvas, name, ink) {
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    ctx.setTransform(canvas.width / 48, 0, 0, canvas.height / 48, 0, 0);
    ctx.clearRect(0, 0, 48, 48);
    ctx.lineWidth = 2.3;
    ctx.lineJoin = ctx.lineCap = "round";
    ctx.strokeStyle = ctx.fillStyle = ink;
    const stroke = path => ctx.stroke(new Path2D(path));
    if (name === "waves") {
      ctx.beginPath(); ctx.roundRect(2, 2, 44, 44, 6); ctx.stroke();
      ctx.lineWidth = 3.3;
      stroke("M9 21 Q15 15 21 19 T33 21 L39 17 M9 30 Q15 24 21 28 T33 30 L39 26");
    } else if (name === "paint") {
      stroke("M17 38 L34 12 Q35 10 37 12 L43 18 Q45 20 42 22 L17 40 M15 37 L23 8 Q24 6 26 7 L33 10 L18 38");
      ctx.beginPath(); ctx.roundRect(6, 5, 13, 37, 3); ctx.stroke();
      ctx.beginPath(); ctx.arc(12.5, 35.5, 2, 0, 2*Math.PI); ctx.fill();
    } else if (name === "ship") {
      stroke("M3 8 Q24 19 45 8 M4 8 L8 37 Q14 42 18 36 Q25 45 30 36 Q38 43 41 35 L44 8 M6 10 Q15 19 31 36 M16 13 L40 35 M41 11 Q34 20 18 36 M30 14 L9 36 M9 24 Q23 29 41 23");
    } else if (name === "shark") {
      ctx.fill(new Path2D("M7 31 Q15 14 36 6 Q29 20 33 30 Q26 34 21 30 Q15 34 7 31 Z"));
      stroke("M3 37 Q8 33 13 37 T23 37 T33 37 T44 37");
    } else {
      ctx.beginPath();
      for (let i=0; i<8; i++) {
        for (const [fraction,r] of [[0,15],[.17,15],[.25,20],[.60,20],[.69,15]]) {
          const a = (i+fraction)*Math.PI/4;
          ctx.lineTo(24+Math.cos(a)*r, 24+Math.sin(a)*r);
        }
      }
      ctx.closePath(); ctx.stroke();
      ctx.beginPath(); ctx.arc(24,24,7.4,0,2*Math.PI); ctx.stroke();
    }
  }
  function navigation() {
    const container = byId("mods");
    for (const item of mods) {
      const node = button("", "mod", () => navigate(item, lastSection.get(item.id) || item.sections[0]));
      node.dataset.mod = item.id;
      const canvas = el("canvas"); canvas.width = canvas.height = 84; canvas.setAttribute("aria-hidden","true");
      node.append(canvas, el("span", "", item.label));
      container.append(node);
    }
    icon(document.querySelector(".brand canvas"), "waves", "#7ce4d8");
  }
  function navigate(nextMod, nextSection) {
    mod = nextMod; section = nextSection;
    lastSection.set(mod.id, section);
    byId("mod-title").textContent = mod.label;
    for (const node of byId("mods").children) {
      const active = node.dataset.mod === mod.id;
      if (active) node.setAttribute("aria-current", "page");
      else node.removeAttribute("aria-current");
      icon(node.querySelector("canvas"), node.dataset.mod, active ? "#0b383a" : "#e3e6d4");
    }
    const sectionNav = byId("sections");
    const focusSection = sectionNav.contains(document.activeElement);
    sectionNav.replaceChildren();
    for (const tab of mod.sections) {
      const node = button(tab.label, "section-link", () => navigate(mod, tab));
      if (tab === section) node.setAttribute("aria-current", "page");
      sectionNav.append(node);
      if (tab === section && focusSection) node.focus();
    }
    render();
    byId("fields").scrollTop = 0;
    status();
  }

  function labeled(node, f, suffix) {
    node.setAttribute("aria-label", suffix ? f.label + " · " + suffix : f.label);
    node.setAttribute("aria-describedby", (f.help ? f.id+"-help " : "") + f.id+"-error");
    return node;
  }
  function numberBox(f, value, suffix, onChange) {
    const wrap = el("span", "number-box");
    const input = labeled(el("input"), f, suffix);
    input.type = "number"; input.min = f.min; input.max = f.max; input.step = f.step || 1;
    input.style.width = Math.max(3, String(f.max).length, String(f.step || 1).length) + ".5ch";
    input.value = value;
    input.addEventListener("input", () => onChange(input.value === "" ? "" : input.valueAsNumber));
    wrap.append(input);
    if (f.unit) wrap.append(el("span", "", f.unit));
    return wrap;
  }
  function rangeTrack(input) {
    const fraction = (Number(input.value) - Number(input.min)) / (Number(input.max) - Number(input.min));
    input.style.setProperty("--fill", (fraction * 100) + "%");
  }
  function keycaps(node, value) {
    const labels = {ZERO:"0",ONE:"1",TWO:"2",THREE:"3",FOUR:"4",FIVE:"5",SIX:"6",SEVEN:"7",EIGHT:"8",NINE:"9",SPACE:"Space",RETURN:"Enter",PRIOR:"PgUp",NEXT:"PgDn"};
    node.replaceChildren();
    if (value) for (const part of value.split("+")) node.append(el("kbd", "", labels[part] || part));
    else node.textContent = "Unassigned";
  }
  function control(f, host) {
    const value = draft[f.id];
    const set = next => change(f, next);
    if (f.type === "toggle") {
      const node = labeled(el("input","toggle"), f);
      node.type = "checkbox"; node.setAttribute("role","switch"); node.checked = value;
      node.onchange = () => set(node.checked); host.append(node);
    } else if (f.type === "select") {
      const node = labeled(el("select"), f);
      for (const [id,name] of f.options) node.add(new Option(name,id));
      node.value = value; node.onchange = () => set(node.value); host.append(node);
    } else if (f.type === "segments" || f.type === "multi") {
      const multi = f.type === "multi";
      const group = labeled(el("div", multi ? "checks" : "segment"), f);
      group.setAttribute("role", multi ? "group" : "radiogroup");
      for (const [id,name] of f.options) {
        const label = el("label");
        const node = el("input"); node.name = f.id; node.type = multi ? "checkbox" : "radio";
        node.value = id; node.checked = multi ? value.includes(id) : id === value;
        node.onchange = () => set(multi ? Array.from(group.querySelectorAll("input:checked"), item => item.value) : id);
        label.append(node,el("span","",name)); group.append(label);
      }
      host.append(group);
    } else if (f.type === "slider") {
      const slider = labeled(el("input"), f); slider.type = "range"; slider.min=f.min; slider.max=f.max;
      slider.step=f.step || 1; slider.value = value === "" ? f.default : value; rangeTrack(slider);
      const exact = numberBox(f,value,"exact value",n => {
        if (!validation(f,n)) { slider.value = n; rangeTrack(slider); }
        set(n);
      });
      slider.oninput = () => { exact.querySelector("input").value = slider.value; rangeTrack(slider); set(slider.valueAsNumber); };
      host.append(slider,exact);
    } else if (f.type === "number") {
      host.append(numberBox(f,value,"",set));
    } else if (f.type === "rangePair") {
      host.classList.add("pair");
      ["From","To"].forEach((name,index) => {
        const label = el("label","",name);
        label.append(numberBox(f,value[index],name,n => {
          const next = [...draft[f.id]]; next[index]=n; set(next);
        }));
        host.append(label);
      });
    } else if (f.type === "text" || f.type === "textarea") {
      const node = labeled(el(f.type === "text" ? "input" : "textarea","text"), f);
      node.maxLength = f.maxLength; node.value = value; node.oninput = () => set(node.value);
      host.append(node);
    } else if (f.type === "color") {
      const wrap = el("div","color-box");
      const swatch = labeled(el("input"), f, "palette"); swatch.type = "color";
      const hex = labeled(el("input"), f, "HEX"); hex.type = "text"; hex.maxLength = 7; hex.spellcheck = false;
      swatch.value = validation(f,value) ? f.default : value; hex.value = value;
      swatch.oninput = () => { hex.value = swatch.value.toUpperCase(); set(hex.value); };
      hex.oninput = () => {
        const next = hex.value.toUpperCase();
        if (!validation(f,next)) swatch.value = next;
        set(next);
      };
      wrap.append(swatch,hex); host.append(wrap);
    } else if (f.type === "reorder") {
      const order = el("div","order"); host.append(order);
      function drawOrder() {
        order.replaceChildren();
        const orderIds = draft[f.id];
        orderIds.forEach((id,i) => {
          const name = new Map(f.options).get(id);
          const entry = el("div"); entry.append(el("span","",name));
          [-1,1].forEach(direction => {
            const target = i + direction;
            const btn = button(direction < 0 ? "↑" : "↓","",() => {
              const next = [...orderIds]; [next[i],next[target]] = [next[target],next[i]];
              set(next); drawOrder();
              const dest = order.children[target];
              (dest.querySelector('[data-direction="'+direction+'"]:enabled') || dest.querySelector("button:enabled"))?.focus();
            });
            btn.title = (direction < 0 ? "Move up" : "Move down") + " · " + name;
            btn.setAttribute("aria-label", btn.title); btn.dataset.direction = direction;
            btn.disabled = target < 0 || target >= orderIds.length; btn.dataset.limit = btn.disabled;
            entry.append(btn);
          });
          order.append(entry);
        });
      }
      drawOrder();
    } else if (f.type === "shortcut") {
      const refresh = chord => {
        keycaps(node,chord);
        node.setAttribute("aria-label",f.label + " · " + (chord || "unassigned") + ". Choose shortcut");
      };
      const node = labeled(button("", "key-button", () => {
        window.ShortcutEditor.open({
          label: mod.label + " · " + f.label, value: draft[f.id], defaultValue:f.default,
          conflicts: chord => conflict(f.id,chord), onChange: next => { set(next); refresh(next); }
        });
      }), f, "choose shortcut");
      refresh(value); host.append(node);
    } else if (f.type === "readonly") {
      host.append(el("kbd","",f.default));
    } else if (f.type === "action") {
      host.append(button(f.buttonLabel,"button",() => runAction(f.action)));
    }
  }
  function render() {
    const host = byId("fields");
    host.replaceChildren();
    for (const f of section.fields) {
      const row = el("div","row"); row.id="row-"+f.id; row.dataset.kind=f.type;
      const caption = el("div");
      const singleInput = ["toggle","select","text","textarea","slider","number"].includes(f.type);
      const title = el(singleInput ? "label" : "span","row-title",f.label); caption.append(title);
      if (f.help) {
        const help = el("span","hint",f.help); help.id=f.id+"-help"; caption.append(help);
      }
      const inputs = el("div","control"); control(f,inputs);
      if (singleInput) {
        const primaryControl = inputs.querySelector("input,select,textarea");
        primaryControl.id = f.id+"-control";
        title.htmlFor = primaryControl.id;
      }
      const error = el("span","error"); error.id=f.id+"-error"; error.setAttribute("aria-live","polite");
      row.append(caption,inputs,error); host.append(row); decorateField(f);
    }
    if (mod.id === "paint" && section.id === "collection") {
      const preview = el("figure","preview"); preview.id="preview";
      preview.style.margin="0";
      preview.append(el("figcaption","group-label","Paint collection preview"),el("div","samples"));
      host.append(preview); updatePreview();
    }
  }
  const paints = [
    ["Coral","#d77f68",4,true],["Ochre","#d9a356",3,true],["Sand","#d6c8a9",6,false],
    ["Turquoise","#65b7ad",2,true],["Indigo","#788ba9",1,false],["Graphite","#6a7575",5,true]
  ];
  function samples(node,onPick) {
    node.replaceChildren();
    node.classList.toggle("compact",draft.paintDensity === "compact");
    let items = [...paints];
    if (draft.paintSort === "name") items.sort((a,b) => a[0].localeCompare(b[0],"en"));
    if (draft.paintSort === "added") items.reverse();
    for (const paint of items) {
      const [name,color] = paint;
      const item = onPick ? button("", "sample", () => {
        for (const card of node.children) card.setAttribute("aria-pressed", String(card === item));
        onPick(paint);
      }) : el("div","sample");
      if (onPick) item.setAttribute("aria-pressed","false");
      item.title = name; item.setAttribute("aria-label",name);
      item.style.setProperty("--paint",color); item.append(el("i"));
      if (draft.paintNames) item.append(el("small","",name));
      node.append(item);
    }
  }
  function palette() {
    const wrap = el("div","palette-dialog");
    const view = el("div","samples");
    const detail = el("div","palette-detail"); detail.setAttribute("role","status");
    const note = el("div","palette-note",draft.paintNote);
    wrap.style.setProperty("--accent",validation(fields.find(f => f.id === "paintColor"),draft.paintColor) ? "#65c8ba" : draft.paintColor);
    samples(view,([name,hex,stock,recipe]) => {
      const selected = draft.paintDetails;
      const parts = [name];
      if (selected.includes("code")) parts.push(hex.toUpperCase());
      if (selected.includes("stock")) parts.push("In stock: " + stock + " units");
      if (selected.includes("recipe")) parts.push(recipe ? "Recipe learned" : "Recipe unknown");
      detail.textContent = parts.join(" · ");
    });
    wrap.append(view,detail,note);
    view.firstElementChild.click();
    return wrap;
  }
  function updatePreview() {
    const node = document.querySelector("#preview .samples");
    if (node) samples(node);
  }
  function modal(title,content,actions) {
    const dlg = byId("message");
    byId("message-title").textContent=title;
    dlg.querySelector(".message-body").replaceChildren(content);
    const buttons = dlg.querySelector(".dialog-actions"); buttons.replaceChildren();
    for (const [label,callback,primary] of actions) {
      buttons.append(button(label,primary ? "button primary" : "button",() => {
        dlg.close(); callback?.();
      }));
    }
    dlg.showModal();
  }
  function runAction(id) {
    const done = [["Close",null,true]];
    if (id === "palette") {
      modal(draft.paintTitle?.trim() || "Paint collection",palette(),done);
    } else if (id === "diagnose") {
      const text = "Developer tools " + (draft.shipDev ? "enabled" : "disabled") +
        ". Panel shortcut — " + (draft.shipKey || "not assigned") + ".";
      modal("Settings check",document.createTextNode(text),done);
    } else if (id === "signal") {
      const target = new Map(fields.find(f => f.id === "sharkTarget").options).get(draft.sharkTarget);
      modal("Test signal",document.createTextNode(`Target — ${target}. Threat level +${draft.sharkDose}. This signal is simulated in the browser.`),done);
    }
  }
  function apply() {
    for (const m of mods) for (const s of m.sections) {
      const invalid = s.fields.find(f => errorFor(f));
      if (invalid) {
        navigate(m,s); const row = byId("row-"+invalid.id);
        row.querySelector("input,select,button,textarea")?.focus();
        status("Check the field “"+invalid.label+"”.",true); return;
      }
    }
    try {
      const next = clone(draft);
      localStorage.setItem(storageKey,JSON.stringify(next)); saved = next;
      status("Saved in browser");
    } catch { status("Could not save in the browser.",true); }
  }
  function closeWindow() {
    draft = clone(saved); byId("settings").hidden=true;
    byId("open").hidden=false; byId("open").focus();
  }
  function requestClose() {
    if (!dirty().length) { closeWindow(); return; }
    modal("Close without saving?",document.createTextNode("Edits on all tabs will be discarded."),[
      ["Continue editing"],["Discard edits",closeWindow,true]
    ]);
  }
  byId("defaults").onclick = () => {
    for (const f of section.fields) if (Object.hasOwn(defaults,f.id)) draft[f.id]=clone(f.default);
    render(); status(dirty().length ? undefined : "Defaults restored");
  };
  byId("apply").onclick=apply; byId("cancel").onclick=closeWindow; byId("close").onclick=requestClose;
  byId("open").onclick=() => {
    byId("open").hidden=true; byId("settings").hidden=false; navigate(mod,section);
    byId("mods").querySelector('[aria-current="page"]').focus();
  };
  document.addEventListener("keydown", event => {
    if (event.key === "Escape" && !event.defaultPrevented && !byId("settings").hidden && !document.querySelector("dialog[open]")) {
      event.preventDefault(); requestClose();
    }
  });
  navigation(); navigate(mod,section);
  if (loadMessage) status(loadMessage,true);
})();
