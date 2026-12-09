// English is the source language. Only Kit-owned strings are passed to ckText.
(() => {
  "use strict";
  const messages = window.ckMessages || {};
  window.ckText = (english, ...values) => {
    const text = Object.prototype.hasOwnProperty.call(messages, english) ? messages[english] : english;
    return values.length ? text.replace(/\{(\d+)\}/g, (_, i) => String(values[i])) : text;
  };
  // Translate the static shell before scripts populate it with mod or player data.
  if (document.documentElement.lang !== "en") {
    const nodes = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    while (nodes.nextNode()) {
      const node = nodes.currentNode;
      if (!["SCRIPT", "STYLE"].includes(node.parentElement.tagName)) {
        node.nodeValue = node.nodeValue.replace(/^(\s*)(.*?)(\s*)$/s,
          (_, before, value, after) => before + ckText(value) + after);
      }
    }
    for (const node of document.querySelectorAll("[title], [aria-label]")) {
      for (const attr of ["title", "aria-label"]) {
        if (node.hasAttribute(attr)) node.setAttribute(attr, ckText(node.getAttribute(attr)));
      }
    }
  }
})();
