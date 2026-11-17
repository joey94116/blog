// Toolbar editor (EasyMDE) for the post body. The text is still Markdown, so
// the site renderer, the sanitizer and the Gemini translation are unchanged.
// The preview asks the server to render it, so it matches the site exactly.
(function () {
  "use strict";
  var script = document.currentScript;
  var PREVIEW_URL = script && script.dataset.previewUrl;
  var SIZE_LINE = /^\{:\s*\.(large|small)\s*\}\s*$/;

  function csrfToken() {
    var input = document.querySelector("input[name=csrfmiddlewaretoken]");
    return input ? input.value : "";
  }

  // A+ / A−: mark the paragraph under the cursor with `{: .large }` or
  // `{: .small }` on the line after it. Clicking the same size again removes it.
  function setSize(size) {
    return function (editor) {
      var cm = editor.codemirror;
      var line = cm.getCursor().line;
      var last = cm.lastLine();
      var blank = function (n) { return !cm.getLine(n).trim(); };
      if (blank(line) || SIZE_LINE.test(cm.getLine(line))) return;
      var end = line;
      while (end < last && !blank(end + 1) && !SIZE_LINE.test(cm.getLine(end + 1))) end++;
      var next = end + 1 <= last ? cm.getLine(end + 1) : null;
      var match = next !== null && next.match(SIZE_LINE);
      if (match) {
        var from = { line: end, ch: cm.getLine(end).length };
        var to = { line: end + 1, ch: next.length };
        cm.replaceRange(match[1] === size ? "" : "\n{: ." + size + " }", from, to);
      } else {
        cm.replaceRange("\n{: ." + size + " }", { line: end, ch: cm.getLine(end).length });
      }
      cm.focus();
    };
  }

  function serverPreview() {
    var lastText = null, lastHtml = "", timer = null;
    return function (text, pane) {
      if (text === lastText) return lastHtml;
      clearTimeout(timer);
      timer = setTimeout(function () {
        var body = new URLSearchParams({ text: text });
        fetch(PREVIEW_URL, {
          method: "POST",
          headers: { "X-CSRFToken": csrfToken() },
          body: body,
          credentials: "same-origin",
        })
          .then(function (r) { return r.ok ? r.json() : Promise.reject(r.status); })
          .then(function (data) {
            lastText = text;
            lastHtml = data.html;
            pane.innerHTML = '<div class="md-preview">' + data.html + "</div>";
          })
          .catch(function () { pane.textContent = "Preview failed. Your text is not affected."; });
      }, 250);
      return lastHtml ? '<div class="md-preview">' + lastHtml + "</div>" : "…";
    };
  }

  function attach(textarea) {
    var editor = new EasyMDE({
      element: textarea,
      forceSync: true,              // the hidden <textarea> is what the form submits
      spellChecker: false,          // English-only; it would underline all Japanese
      status: false,
      minHeight: "320px",
      sideBySideFullscreen: false,  // preview beside the text, inside the form
      autoDownloadFontAwesome: true,
      previewRender: serverPreview(),
      toolbar: [
        "bold", "italic", "|",
        { name: "h2", action: EasyMDE.toggleHeading2, className: "md-size", text: "H2", title: "Heading" },
        { name: "h3", action: EasyMDE.toggleHeading3, className: "md-size", text: "H3", title: "Subheading" },
        { name: "large", action: setSize("large"), className: "md-size md-size-large", text: "A+", title: "Large paragraph (click again to undo)" },
        { name: "small", action: setSize("small"), className: "md-size md-size-small", text: "A−", title: "Small paragraph (click again to undo)" },
        "|", "quote", "unordered-list", "ordered-list", "|",
        "link", "image", "table", "horizontal-rule", "|",
        "preview", "side-by-side", "fullscreen", "|", "guide",
      ],
    });
    // Fields of the other languages start hidden (language bar). CodeMirror
    // cannot measure itself while hidden, so redraw it whenever it appears.
    var box = editor.codemirror.getWrapperElement().closest(".EasyMDEContainer");
    if (box && "IntersectionObserver" in window) {
      new IntersectionObserver(function (entries) {
        if (entries.some(function (e) { return e.isIntersecting; })) editor.codemirror.refresh();
      }).observe(box);
    }
  }

  function init() {
    if (!window.EasyMDE) return;
    document.querySelectorAll('textarea[name^="body_"]').forEach(attach);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
