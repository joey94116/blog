// One row of language buttons above the admin form instead of a tab strip on
// every translated field. It drives modeltranslation's own (hidden) main
// switch, which flips every field — and every question/choice row — at once.
(function () {
  "use strict";
  var NAMES = { ja: "日本語", ko: "한국어", "zh-hant": "中文" };
  var STORE = "adminLangTab";

  function init() {
    var main = document.getElementById("modeltranslation-main-switch");
    var form = document.querySelector("#content-main form");
    if (!main || !form || !window.django || !django.jQuery) return;
    var $ = django.jQuery;

    var bar = document.createElement("div");
    bar.className = "mt-lang-bar";
    var label = document.createElement("span");
    label.className = "mt-lang-bar-label";
    label.textContent = "Editing:";
    bar.appendChild(label);

    var buttons = Array.prototype.map.call(main.options, function (opt, i) {
      var b = document.createElement("button");
      b.type = "button";
      b.textContent = NAMES[opt.text.toLowerCase()] || opt.text;
      b.dataset.lang = opt.text.toLowerCase();   // read by the Translate button
      b.addEventListener("click", function () { select(i); });
      bar.appendChild(b);
      return b;
    });

    function select(i) {
      $(main).val(String(i)).trigger("change");
      buttons.forEach(function (b, j) { b.setAttribute("aria-pressed", i === j ? "true" : "false"); });
      try { sessionStorage.setItem(STORE, String(i)); } catch (e) {}
    }

    // A language whose fields have errors gets a red mark on its button.
    document.querySelectorAll(".ui-tabs-nav").forEach(function (nav) {
      nav.querySelectorAll("li").forEach(function (li, j) {
        if (li.classList.contains("ui-tab-has-errors") && buttons[j]) buttons[j].classList.add("has-errors");
      });
    });

    var first = form.querySelector("fieldset");
    (first ? first.parentNode : form).insertBefore(bar, first);

    var start = 0;
    var errored = buttons.findIndex(function (b) { return b.classList.contains("has-errors"); });
    if (errored >= 0) {
      start = errored;
    } else {
      try { start = parseInt(sessionStorage.getItem(STORE) || "0", 10) || 0; } catch (e) {}
    }
    select(Math.min(start, buttons.length - 1));
  }

  // modeltranslation builds its tabs in a jQuery ready callback, and jQuery
  // runs those asynchronously (sometimes after window "load"). Registering
  // our own ready callback later queues it behind theirs.
  var started = false;
  function start() { if (!started) { started = true; init(); } }
  if (window.django && django.jQuery) {
    django.jQuery(function () { setTimeout(start, 0); });
  } else {
    window.addEventListener("load", start);
  }
})();
