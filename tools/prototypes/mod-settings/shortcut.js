(() => {
  "use strict";

  const digits = ["ZERO", "ONE", "TWO", "THREE", "FOUR", "FIVE", "SIX", "SEVEN", "EIGHT", "NINE"];
  // Use one catalog for capture (DOM code or CEF Windows keyCode), list and
  // display. Only persistent names travel over the wire, never glyphs or "+".
  const groups = [
    [ckText("Punctuation"), [
      ["Comma",188,"OEM_COMMA",",",ckText("Comma")], ["Period",190,"OEM_PERIOD",".",ckText("Period")],
      ["Semicolon",186,"OEM_ONE",";",ckText("Semicolon")], ["Quote",222,"OEM_SEVEN","'",ckText("Apostrophe")],
      ["Slash",191,"OEM_TWO","/",ckText("Slash")], ["Backslash",220,"OEM_FIVE","\\",ckText("Backslash")],
      ["BracketLeft",219,"OEM_FOUR","[",ckText("Left bracket")], ["BracketRight",221,"OEM_SIX","]",ckText("Right bracket")],
      ["Minus",189,"OEM_MINUS","-",ckText("Minus")], ["Equal",187,"OEM_PLUS","=",ckText("Equals")],
      ["Backquote",192,"OEM_THREE",String.fromCharCode(96),ckText("Backquote")]
    ]],
    [ckText("Numeric keypad"), [
      ...digits.map((key,i) => ["Numpad"+i,96+i,"NUM_"+key,"Num "+i]),
      ["NumpadAdd",107,"ADD","Num +"], ["NumpadSubtract",109,"SUBTRACT","Num -"],
      ["NumpadMultiply",106,"MULTIPLY","Num *"], ["NumpadDivide",111,"DIVIDE","Num /"],
      ["NumpadDecimal",110,"DECIMAL","Num ."]
    ]],
    [ckText("Function keys"), Array.from({length:24},(_,i) => ["F"+(i+1),112+i,"F"+(i+1)])],
    [ckText("Other keys"), [
      ["Space",32,"SPACE","Space"], ["Enter",13,"RETURN","Enter"], ["Tab",9,"TAB","Tab"],
      ["Backspace",8,"BACKSPACE","Backspace"],
      ["Delete",46,"DELETE","Delete"], ["ArrowLeft",37,"LEFT","←"], ["ArrowRight",39,"RIGHT","→"],
      ["ArrowUp",38,"UP","↑"], ["ArrowDown",40,"DOWN","↓"], ["Home",36,"HOME","Home"],
      ["End",35,"END","End"], ["Insert",45,"INSERT","Insert"], ["PageUp",33,"PRIOR","PgUp"],
      ["PageDown",34,"NEXT","PgDn"], ["CapsLock",20,"CAPS_LOCK","Caps Lock"],
      ["NumLock",144,"NUM_LOCK","Num Lock"], ["ScrollLock",145,"SCROLL_LOCK","Scroll Lock"]
    ]],
    [ckText("Letters"), Array.from("ABCDEFGHIJKLMNOPQRSTUVWXYZ",k => ["Key"+k,k.charCodeAt(0),k])],
    [ckText("Number row"), digits.map((key,i) => ["Digit"+i,48+i,key,String(i)])]
  ];
  const aliases = { LEFT_ARROW:"LEFT", RIGHT_ARROW:"RIGHT", UP_ARROW:"UP", DOWN_ARROW:"DOWN",
    PAGE_UP:"PRIOR", PAGE_DOWN:"NEXT", INS:"INSERT", DEL:"DELETE" };
  const canonical = chord => chord.replace(/[^+]+$/, base => aliases[base] ?? base);
  const byCode = new Map(), byVK = new Map(), keyLabels = new Map(), punctuation = new Map();
  for (const [,entries] of groups) for (const [code,vk,base,glyph=base] of entries) {
    byCode.set(code,base);
    byVK.set(vk,code);
    keyLabels.set(base,glyph);
    if (base.startsWith("OEM_")) punctuation.set(glyph,code);
  }
  function partsFor(chord) {
    return chord ? canonical(chord).split("+").map(part => keyLabels.get(part) ?? part) : [];
  }

  function eventCode(event) {
    const vk = event.keyCode;
    if (event.code && event.code !== "Unidentified") return event.code;
    // Update 7's embedded browser omits code. Never confuse keypad digits
    // with the number row, or keypad Enter with the main Enter key.
    if (event.location === KeyboardEvent.DOM_KEY_LOCATION_NUMPAD && !(vk >= 96 && vk <= 111) && vk !== 144) return "";
    if (byVK.has(vk)) return byVK.get(vk);
    const key = event.key;
    if (!vk && punctuation.has(key)) return punctuation.get(key);
    if (key === " ") return "Space";
    if (/^[a-z]$/i.test(key)) return "Key" + key.toUpperCase();
    if (/^[0-9]$/.test(key)) return "Digit" + key;
    return key;
  }

  function element(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text) node.textContent = text;
    return node;
  }

  function button(text, className = "shortcut-button") {
    const node = element("button", className, text);
    node.type = "button";
    return node;
  }

  function open({ label, modName, value = "", defaultValue = "", conflicts = () => "", onChange }) {
    if (document.querySelector("dialog.shortcut-dialog[open]")) return;
    const opener = document.activeElement;
    const dialog = element("dialog", "shortcut-dialog");
    dialog.setAttribute("aria-labelledby", "shortcut-title");
    dialog.setAttribute("aria-describedby", "shortcut-label");
    const head = element("div", "shortcut-head");
    const title = element("h2", "shortcut-title", ckText("Choose shortcut"));
    title.id = "shortcut-title";
    const labelEl = element("p", "shortcut-label", label);
    labelEl.id = "shortcut-label";
    if (modName) head.append(element("div", "shortcut-mod", modName));
    head.append(title, labelEl);

    const tabs = element("div", "shortcut-tabs");
    tabs.setAttribute("role", "tablist");
    tabs.setAttribute("aria-labelledby", title.id);
    const record = button(ckText("Press keys"),"shortcut-tab");
    const choose = button(ckText("Choose from list"),"shortcut-tab");
    tabs.append(record, choose);

    const recorder = element("div", "shortcut-recorder");
    const capture = button("", "shortcut-capture");
    recorder.append(capture);
    capture.setAttribute("aria-describedby", "shortcut-status");
    const picker = element("div", "shortcut-picker");
    const select = element("select", "shortcut-select");
    const field = element("label", "shortcut-field", ckText("Key"));
    field.append(select);
    select.add(new Option(ckText("Unassigned"), ""));
    for (const [caption,entries] of groups) {
      const group = element("optgroup");
      group.label = caption;
      for (const [,,base,glyph=base,name] of entries) {
        group.append(new Option(name ? glyph+"  ·  "+name : glyph,base));
      }
      select.append(group);
    }
    const modifiers = ["Ctrl","Shift","Alt"].map(name => button(name));
    const toggles = element("div","shortcut-modifiers");
    toggles.setAttribute("role","group");
    toggles.setAttribute("aria-label",ckText("Modifiers"));
    toggles.append(...modifiers);
    const modField = element("div","shortcut-field",ckText("Modifiers"));
    modField.append(toggles);
    picker.append(field,modField);
    for (const [tab,panel,id] of [[record,recorder,"record"],[choose,picker,"list"]]) {
      tab.id = "shortcut-tab-"+id;
      tab.setAttribute("role","tab");
      panel.id = "shortcut-panel-"+id;
      panel.setAttribute("role","tabpanel");
      panel.setAttribute("aria-labelledby",tab.id);
      tab.setAttribute("aria-controls",panel.id);
    }
    const preview = element("div","shortcut-preview");
    const current = element("div","shortcut-current",ckText("Current shortcut"));
    const proposed = element("div","shortcut-proposed",ckText("New shortcut"));
    const before = element("div","shortcut-keys");
    const keys = element("div","shortcut-keys");
    keys.setAttribute("aria-live","polite");
    current.append(before);
    proposed.append(keys);
    preview.append(current,element("span","","→"),proposed);
    const status = element("p", "shortcut-status");
    status.id = "shortcut-status";
    status.setAttribute("role", "status");
    const tools = element("div", "shortcut-tools");
    const clear = button(ckText("Clear binding"));
    const reset = button(ckText("Restore default"));
    tools.append(clear, reset);
    const footer = element("div", "shortcut-footer");
    const cancel = button(ckText("Cancel"));
    const apply = button(ckText("Confirm"), "shortcut-button shortcut-primary");
    footer.append(cancel, apply);
    dialog.append(head, tabs, recorder, picker, preview, status, tools, footer);
    document.body.append(dialog);

    let candidate = value;
    let listening = false;
    let lastCode = "";
    let restoreDefault = false;

    function message(text, kind = "info") {
      status.dataset.kind = kind;
      status.textContent = text;
    }

    function setListening(active) {
      listening = active;
      capture.dataset.listening = String(active);
      capture.textContent = active ? ckText("Press keys…") : ckText("Press keys");
    }

    function keycaps(node, chord) {
      node.replaceChildren();
      if (!chord) node.textContent = ckText("Unassigned");
      for (const part of partsFor(chord)) {
        if (node.childElementCount) node.append(" + ");
        node.append(element("kbd","",part));
      }
    }

    function showKeys() {
      keycaps(keys,candidate);
      const parts = canonical(candidate).split("+");
      const base = parts.pop();
      select.value = base;
      if (base && select.selectedIndex < 0) {
        // Preserve defaults outside this editor's supported set until changed.
        const custom = new Option(base,base,true,true);
        custom.disabled = true;
        select.add(custom);
      }
      for (const toggle of modifiers) {
        toggle.disabled = !keyLabels.has(base);
        toggle.setAttribute("aria-pressed",String(parts.includes(toggle.textContent)));
      }
      const spoken = candidate ? partsFor(candidate).join(" + ") : ckText("Unassigned");
      capture.setAttribute("aria-label", spoken + ckText(". Record shortcut"));
    }

    function validate() {
      const owner = candidate && conflicts(candidate);
      apply.disabled = Boolean(owner);
      if (owner) message(ckText("Already assigned to — ") + owner + ckText(". Choose another."), "error");
      return !owner;
    }

    function listen() {
      setListening(true);
      capture.focus();
      message(ckText("Press a key or a chord with Ctrl, Shift or Alt. Tab moves to the buttons. Esc cancels."));
    }

    function mode(list) {
      setListening(false);
      recorder.hidden = list;
      picker.hidden = !list;
      for (const tab of [record,choose]) {
        const selected = (tab === choose) === list;
        tab.setAttribute("aria-selected",String(selected));
        tab.tabIndex = selected ? 0 : -1;
      }
      if (!dialog.open) return;
      if (list) {
        select.focus();
        listStatus();
      } else listen();
      validate();
    }

    function listStatus() {
      if (candidate) message(ckText("No shortcut conflict detected."),"available");
      else message(ckText("Confirm to clear the binding."));
    }

    function stage(next, restore = false) {
      candidate = next;
      restoreDefault = restore;
      showKeys();
      if (!picker.hidden) {
        if (validate()) listStatus();
        return;
      }
      if (!validate()) {
        setListening(true);
        capture.focus();
        return;
      }
      setListening(false);
      message(candidate ? ckText("Confirm this binding or click the shortcut to record another.")
        : ckText("Confirm to clear the binding."));
      apply.focus();
    }

    function onKeyDown(event) {
      const code = eventCode(event);
      if (code === "Escape") {
        event.preventDefault();
        event.stopImmediatePropagation();
        dialog.close();
        return;
      }
      if (event.repeat && lastCode && code === lastCode) {
        event.preventDefault();
        event.stopImmediatePropagation();
        return;
      }
      if (!listening || code === "Tab") {
        // Keep the current dialog's native focus and activation behavior.
        return;
      }
      event.preventDefault();
      event.stopImmediatePropagation();
      if (event.repeat || event.isComposing) return;
      if (event.metaKey || /^Meta/.test(code)) {
        apply.disabled = true;
        message(ckText("Choose a chord with Ctrl, Shift or Alt."), "error");
        return;
      }
      if (/^(Control|Shift|Alt)(Left|Right)?$/.test(code)) return;
      const base = byCode.get(code);
      if (!base) {
        apply.disabled = true;
        message(ckText("This key is unavailable. Try another key or choose from the list."), "error");
        return;
      }
      const parts = [];
      if (event.ctrlKey) parts.push("Ctrl");
      if (event.shiftKey) parts.push("Shift");
      if (event.altKey) parts.push("Alt");
      parts.push(base);
      lastCode = code;
      stage(parts.join("+"));
    }

    function onKeyUp(event) {
      if (!lastCode || eventCode(event) !== lastCode) return;
      event.preventDefault();
      event.stopImmediatePropagation();
      lastCode = "";
    }
    function cancelOnBlur() {
      if (dialog.open) dialog.close();
    }

    // Keep the capture hint in place until the click lands. A blur on
    // mousedown can resize a translated dialog and move the button away.
    dialog.addEventListener("mousedown", event => {
      if (listening && event.target.closest("button")) event.preventDefault();
    });
    record.addEventListener("click", () => mode(false));
    choose.addEventListener("click", () => mode(true));
    tabs.addEventListener("keydown", event => {
      if (!["ArrowLeft","ArrowRight","Home","End"].includes(event.key)) return;
      event.preventDefault();
      mode(event.key === "End" || (event.key !== "Home" && picker.hidden));
    });
    function fromList() {
      const parts = modifiers.filter(b => b.getAttribute("aria-pressed") === "true").map(b => b.textContent);
      stage(select.value ? [...parts,select.value].join("+") : "");
    }
    select.addEventListener("change",fromList);
    for (const toggle of modifiers) toggle.addEventListener("click", () => {
      toggle.setAttribute("aria-pressed", String(toggle.getAttribute("aria-pressed") !== "true"));
      fromList();
    });
    capture.addEventListener("click", listen);
    capture.addEventListener("blur", () => {
      if (!listening) return;
      setListening(false);
      if (status.dataset.kind !== "error") message(ckText("Select the shortcut field to record again."));
    });
    clear.addEventListener("click", () => stage(""));
    reset.addEventListener("click", () => stage(defaultValue, true));
    cancel.addEventListener("click", () => dialog.close());
    apply.addEventListener("click", () => {
      if (!validate()) return;
      dialog.close();
      onChange(candidate, restoreDefault);
    });
    dialog.addEventListener("close", () => {
      window.removeEventListener("keydown", onKeyDown, true);
      window.removeEventListener("keyup", onKeyUp, true);
      window.removeEventListener("blur", cancelOnBlur);
      dialog.remove();
      if (opener?.isConnected) opener.focus();
    }, { once: true });
    keycaps(before,value);
    showKeys();
    mode(false);
    dialog.showModal();
    listen();
    validate();
    window.addEventListener("keydown", onKeyDown, true);
    window.addEventListener("keyup", onKeyUp, true);
    window.addEventListener("blur", cancelOnBlur);
  }

  window.ShortcutEditor = { open, partsFor, canonical };
})();
