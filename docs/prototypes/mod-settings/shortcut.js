(() => {
  "use strict";

  const digits = ["ZERO", "ONE", "TWO", "THREE", "FOUR", "FIVE", "SIX", "SEVEN", "EIGHT", "NINE"];
  const specialKeys = {
    Space: "SPACE", Enter: "RETURN", Backspace: "BACKSPACE", Delete: "DELETE",
    ArrowLeft: "LEFT", ArrowRight: "RIGHT", ArrowUp: "UP", ArrowDown: "DOWN",
    Home: "HOME", End: "END", Insert: "INSERT", PageUp: "PRIOR", PageDown: "NEXT"
  };
  const keyLabels = {
    SPACE: "Space", RETURN: "Enter", BACKSPACE: "Backspace", DELETE: "Delete",
    LEFT: "←", RIGHT: "→", UP: "↑", DOWN: "↓", HOME: "Home", END: "End",
    INSERT: "Insert", PRIOR: "PgUp", NEXT: "PgDn", TAB: "Tab"
  };
  digits.forEach((key, index) => { keyLabels[key] = String(index); });

  function eventCode(event) {
    if (event.code && event.code !== "Unidentified") return event.code;
    // Update 7's embedded browser omits code. Its Windows keyCode still
    // identifies letters and the number row even on non-Latin layouts.
    if (event.location === KeyboardEvent.DOM_KEY_LOCATION_NUMPAD) return "";
    const vk = event.keyCode;
    if (vk >= 65 && vk <= 90) return "Key" + String.fromCharCode(vk);
    if (vk >= 48 && vk <= 57) return "Digit" + String.fromCharCode(vk);
    if (vk >= 112 && vk <= 135) return "F" + (vk - 111);
    if (vk >= 96 && vk <= 111) return "";
    const key = event.key;
    if (key === " ") return "Space";
    if (/^[a-z]$/i.test(key)) return "Key" + key.toUpperCase();
    if (/^[0-9]$/.test(key)) return "Digit" + key;
    return key;
  }

  function baseKey(code) {
    if (/^Key[A-Z]$/.test(code)) return code.slice(3);
    if (/^Digit[0-9]$/.test(code)) return digits[Number(code.slice(5))];
    if (/^F(?:[1-9]|1[0-9]|2[0-4])$/.test(code)) return code;
    return Object.hasOwn(specialKeys, code) ? specialKeys[code] : undefined;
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

  function open({ label, value = "", defaultValue = "", conflicts = () => "", onChange }) {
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
    head.append(title, labelEl);

    const capture = button("", "shortcut-capture");
    capture.setAttribute("aria-describedby", "shortcut-status");
    const keys = element("span", "shortcut-keys");
    capture.append(keys);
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
    dialog.append(head, capture, status, tools, footer);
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
    }

    function showKeys() {
      keys.replaceChildren();
      const parts = candidate ? candidate.split("+").map(part => keyLabels[part] ?? part) : [];
      const spoken = parts.length ? parts.join(" + ") : ckText("Unassigned");
      capture.setAttribute("aria-label", spoken + ckText(". Record shortcut"));
      if (!candidate) {
        keys.textContent = ckText("Unassigned");
        return;
      }
      for (const part of parts) keys.append(element("kbd", "", part));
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

    function stage(next, restore = false) {
      candidate = next;
      restoreDefault = restore;
      showKeys();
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
        message(ckText("Choose a chord with Ctrl, Shift or Alt."), "error");
        return;
      }
      if (/^(Control|Shift|Alt)(Left|Right)?$/.test(code)) return;
      const base = baseKey(code);
      if (!base) {
        message(ckText("This key is unavailable. Press another key."), "error");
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
    showKeys();
    dialog.showModal();
    listen();
    validate();
    window.addEventListener("keydown", onKeyDown, true);
    window.addEventListener("keyup", onKeyUp, true);
    window.addEventListener("blur", cancelOnBlur);
  }

  window.ShortcutEditor = { open };
})();
