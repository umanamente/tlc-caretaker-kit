// The game's browser hands keys that the page leaves unhandled back to the game. Enter could then
// press Continue in the menu behind the window. Claim it here and repeat its usual effect.
(() => {
  "use strict";
  window.addEventListener("keydown", event => {
    if (event.key !== "Enter" || event.defaultPrevented || event.isComposing) return;
    event.preventDefault();
    const target = event.target;
    if (target.matches?.("textarea")) document.execCommand("insertText",false,"\n");
    else if (!event.repeat) target.closest?.("button,summary,input[type=color]")?.click();
  });
  window.addEventListener("keyup", event => { if (event.key === "Enter") event.preventDefault(); });
})();
