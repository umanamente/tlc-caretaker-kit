// The game's browser hands keys that the page leaves unhandled back to the game. Enter, Space or
// Escape could then act on the menu behind the window. Claim such keys once the page's own handlers
// have run, and repeat the effect that the browser would have given them.
(() => {
  "use strict";
  const textual = "textarea,[contenteditable=true],input:not([type=checkbox],[type=radio],[type=range],[type=color],[type=button])";
  const clickable = "button,summary,input:is([type=checkbox],[type=radio],[type=color])";
  const insert = text => document.execCommand("insertText",false,text);

  // The browser handles a scrolling key only while something under it can still move.
  function scrolls(node, key) {
    const down = ["ArrowDown","PageDown","End"].includes(key), up = ["ArrowUp","PageUp","Home"].includes(key);
    const right = key === "ArrowRight", left = key === "ArrowLeft";
    if (!down && !up && !right && !left) return false;
    for (; node; node = node.parentElement) {
      const vertical = down || up, page = node === document.scrollingElement;
      const overflow = getComputedStyle(node)[vertical ? "overflowY" : "overflowX"];
      if (page ? overflow === "hidden" : !["auto","scroll"].includes(overflow)) continue;
      const at = vertical ? node.scrollTop : node.scrollLeft;
      const end = vertical ? node.scrollHeight - node.clientHeight : node.scrollWidth - node.clientWidth;
      if (down || right ? at < end - 1 : at > 0) return true;
    }
    return false;
  }
  function rangeMoves(input, key) {
    if (["ArrowRight","ArrowUp","PageUp","End"].includes(key)) return input.valueAsNumber < Number(input.max);
    return ["ArrowLeft","ArrowDown","PageDown","Home"].includes(key) && input.valueAsNumber > Number(input.min);
  }
  // Keys whose own effect the browser performs. Letters must pass because the character arrives separately.
  function native(target, event) {
    const {key} = event;
    if (/^(Enter| |Escape|Control|Shift|Alt|AltGraph|Meta)$/.test(key)) return false;
    if (key === "Tab" || event.ctrlKey || event.metaKey || event.altKey) return true;
    const letter = key.length === 1 || ["Dead","Process","Unidentified"].includes(key);
    if (target.matches(textual)) return letter || /^(Arrow|Page|Home$|End$|Backspace$|Delete$)/.test(key);
    if (target.matches("select")) return letter || /^(Arrow|Page|Home$|End$|F4$)/.test(key);
    return target.matches("input[type=range]") ? rangeMoves(target,key) : scrolls(target,key);
  }
  function repeatEffect(target, event) {
    if (event.key === "Escape") {
      const dialog = [...document.querySelectorAll("dialog[open]")].pop();
      if (dialog?.dispatchEvent(new Event("cancel",{cancelable:true}))) dialog.close();
    } else if (event.key === "Enter" || event.key === " ") {
      const enter = event.key === "Enter";
      if (target.matches(textual)) {
        const text = !enter ? " " : target.matches("textarea") ? "\n" : "";
        if (text && !event.ctrlKey && !event.metaKey && !event.altKey) insert(text);
      } else if (!event.repeat && target.matches("select")) {
        try { if (!enter) target.showPicker?.(); } catch {}
      } else if (!event.repeat && !(enter && target.matches("[type=checkbox],[type=radio]"))) {
        target.closest(clickable)?.click();
      }
    }
  }
  window.addEventListener("keydown", event => {
    if (event.defaultPrevented || event.isComposing || event.keyCode === 229) return;
    const target = event.target instanceof Element ? event.target : document.body;
    if (native(target,event)) return;
    event.preventDefault();
    repeatEffect(target,event);
  });
  // Buttons are clicked on keydown above, so no control waits for a released key.
  window.addEventListener("keyup", event => { if (event.key !== "Tab") event.preventDefault(); });
})();
