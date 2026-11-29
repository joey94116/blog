// お知らせ popup (templates/_notice.html). Opens by itself once: closing it
// remembers the current notices' key in this browser, and a new or edited
// notice changes the key, so the popup comes back. The footer link reopens it.
(function () {
  "use strict";
  var STORE = "noticeSeen";

  function init() {
    var dialog = document.querySelector("[data-notice]");
    if (!dialog || typeof dialog.showModal !== "function") return;
    var key = dialog.getAttribute("data-notice-key");

    function open() { if (!dialog.open) dialog.showModal(); }
    function remember() {
      try { localStorage.setItem(STORE, key); } catch (e) {}
    }
    dialog.addEventListener("close", remember);
    // A notice's button leaves the page without closing the popup: count it as seen.
    dialog.querySelectorAll("[data-notice-seen]").forEach(function (a) {
      a.addEventListener("click", remember);
    });
    dialog.querySelectorAll("[data-notice-close]").forEach(function (b) {
      b.addEventListener("click", function () { dialog.close(); });
    });
    // A click on the dimmed backdrop (outside the box) closes it too.
    dialog.addEventListener("click", function (e) {
      if (e.target !== dialog) return;
      var r = dialog.getBoundingClientRect();
      if (e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom) dialog.close();
    });
    document.querySelectorAll("[data-notice-open]").forEach(function (b) {
      b.addEventListener("click", open);
    });

    // On the お知らせ page itself the notices are already in view: no popup.
    if (dialog.hasAttribute("data-notice-here")) { remember(); return; }
    var seen = null;
    try { seen = localStorage.getItem(STORE); } catch (e) {}
    if (seen !== key) open();
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
