// Language dropdown in the topbar. Each option is a submit button of a form
// that posts to Django's set_language view, which stores the choice in a
// cookie and redirects back. This script only opens/closes the menu.
(function () {
  "use strict";

  function init() {
    var box = document.querySelector("[data-lang]");
    if (!box) return;
    var btn = box.querySelector("[data-lang-toggle]");
    var menu = box.querySelector(".lang-menu");
    var options = Array.prototype.slice.call(box.querySelectorAll("[data-lang-option]"));

    function setOpen(open) {
      menu.hidden = !open;
      btn.setAttribute("aria-expanded", open ? "true" : "false");
      if (open) {
        (menu.querySelector('[aria-pressed="true"]') || options[0]).focus();
      }
    }

    btn.addEventListener("click", function () { setOpen(menu.hidden); });

    // Fade the page out, then submit; the next page fades in (see base.html).
    var reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    menu.addEventListener("submit", function (e) {
      if (reduceMotion || !e.submitter) return;
      e.preventDefault();
      // form.submit() drops the clicked button's name/value, so carry it in a hidden field.
      var field = document.createElement("input");
      field.type = "hidden";
      field.name = "language";
      field.value = e.submitter.value;
      menu.appendChild(field);
      try { sessionStorage.setItem("langFade", "1"); } catch (err) {}
      document.documentElement.classList.add("lang-fade-out");
      setTimeout(function () { menu.submit(); }, 180);
    });
    // Back button restoring this page from the bfcache: undo the fade-out.
    window.addEventListener("pageshow", function (e) {
      if (e.persisted) document.documentElement.classList.remove("lang-fade-out");
    });

    // Close on outside click, Escape, or when focus leaves the dropdown.
    document.addEventListener("click", function (e) {
      if (!menu.hidden && !box.contains(e.target)) setOpen(false);
    });
    box.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && !menu.hidden) { setOpen(false); btn.focus(); }
      if ((e.key === "ArrowDown" || e.key === "ArrowUp") && !menu.hidden) {
        e.preventDefault();
        var i = options.indexOf(document.activeElement);
        var next = e.key === "ArrowDown" ? i + 1 : i - 1;
        options[(next + options.length) % options.length].focus();
      }
    });
    box.addEventListener("focusout", function (e) {
      if (!menu.hidden && !box.contains(e.relatedTarget)) setOpen(false);
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
