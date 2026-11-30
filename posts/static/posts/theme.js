// Night-mode toggle. The saved choice is applied by an inline script in
// <head> before the stylesheet (dark unless "light" was saved), so this only
// wires up the button.
(function () {
  "use strict";
  var root = document.documentElement;

  function isDark() { return root.dataset.theme === "dark"; }

  function sync(btn) {
    btn.setAttribute("aria-pressed", isDark() ? "true" : "false");
    btn.setAttribute("aria-label", siteT(isDark() ? "theme_to_light" : "theme_to_dark"));
  }

  function init() {
    var btn = document.querySelector("[data-theme-toggle]");
    if (!btn) return;
    sync(btn);
    btn.hidden = false;
    btn.addEventListener("click", function () {
      if (isDark()) {
        delete root.dataset.theme;
      } else {
        root.dataset.theme = "dark";
      }
      try { localStorage.setItem("theme", isDark() ? "dark" : "light"); } catch (e) {}
      sync(btn);
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
