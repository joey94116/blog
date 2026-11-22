// 理解度チェック: client-side single-choice quiz shown in a modal dialog.
// Nothing is stored.
(function () {
  "use strict";

  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) node.className = className;
    if (text != null) node.textContent = text;
    return node;
  }

  function init() {
    var dataNode = document.getElementById("quiz-data");
    var root = document.querySelector("[data-quiz]");
    if (!dataNode || !root) return;

    var questions;
    try {
      questions = JSON.parse(dataNode.textContent);
    } catch (e) {
      return;
    }
    if (!Array.isArray(questions) || questions.length === 0) return;

    var startBtn = root.querySelector("[data-quiz-start]");
    var dialog = root.querySelector("[data-quiz-dialog]");
    var closeBtn = root.querySelector("[data-quiz-close]");
    var body = root.querySelector("[data-quiz-body]");
    var result = root.querySelector("[data-quiz-result]");
    if (!dialog || typeof dialog.showModal !== "function") return;

    var total = questions.length;
    var index = 0;
    var correctCount = 0;
    var missed = false;

    function renderQuestion() {
      var q = questions[index];
      missed = false;
      body.replaceChildren();
      result.replaceChildren();

      body.appendChild(el("p", "quiz-progress", siteT("quiz_progress", {i: index + 1, n: total})));
      var heading = el("h3", "quiz-question", q.text);
      heading.tabIndex = -1;
      body.appendChild(heading);
      // The same short instruction under every question (authors don't write one).
      body.appendChild(el("p", "quiz-hint", siteT("quiz_pick")));

      var list = el("ul", "quiz-choices");
      var buttons = q.choices.map(function (choice) {
        var li = el("li");
        var btn = el("button", "quiz-choice");
        btn.type = "button";
        btn.appendChild(el("span", "quiz-choice-text", choice.text));
        var mark = el("span", "quiz-mark");
        mark.setAttribute("aria-hidden", "true");
        btn.appendChild(mark);
        btn.addEventListener("click", function () { answer(btn, choice, buttons, q); });
        li.appendChild(btn);
        list.appendChild(li);
        return { btn: btn, choice: choice };
      });
      body.appendChild(list);
      heading.focus();
    }

    // Wrong picks turn red and stay locked; the correct answer is never
    // revealed — the reader keeps choosing until they find it. Only a
    // first-try correct answer counts toward the score.
    function answer(picked, choice, buttons, q) {
      var feedback = body.querySelector(".quiz-feedback");
      if (!feedback) {
        feedback = el("p", "quiz-feedback");
        body.appendChild(feedback);
      }

      if (!choice.correct) {
        missed = true;
        picked.disabled = true;
        picked.classList.add("is-wrong");
        picked.querySelector(".quiz-mark").textContent = "✕";
        feedback.className = "quiz-feedback is-wrong";
        feedback.textContent = siteT("quiz_wrong");
        result.replaceChildren(el("span", "visually-hidden", feedback.textContent));
        return;
      }

      buttons.forEach(function (b) {
        b.btn.disabled = true;
        if (b.btn === picked) {
          b.btn.classList.add("is-correct");
          b.btn.querySelector(".quiz-mark").textContent = "✓";
        } else if (!b.btn.classList.contains("is-wrong")) {
          b.btn.classList.add("is-dim");
        }
      });
      if (!missed) correctCount++;

      feedback.className = "quiz-feedback is-correct";
      feedback.textContent = siteT(missed ? "quiz_correct_retry" : "quiz_correct");
      if (q.explanation) body.appendChild(el("p", "quiz-explanation", q.explanation));

      var isLast = index === total - 1;
      var next = el("button", "quiz-next", siteT(isLast ? "quiz_see_result" : "quiz_next"));
      next.type = "button";
      next.addEventListener("click", function () {
        if (isLast) {
          showResult();
        } else {
          index++;
          renderQuestion();
        }
      });
      body.appendChild(next);
      result.replaceChildren(el("span", "visually-hidden", feedback.textContent));
    }

    function showResult() {
      body.replaceChildren();
      result.replaceChildren();

      var seal = el("div", "seal");
      seal.setAttribute("aria-hidden", "true");
      seal.appendChild(el("span", "seal-main", siteT("quiz_seal")));
      seal.appendChild(el("span", "seal-sub", correctCount + "/" + total));
      result.appendChild(seal);

      var score = el("p", "quiz-score", siteT("quiz_score", {n: total, c: correctCount}));
      score.tabIndex = -1;
      result.appendChild(score);

      var retry = el("button", "quiz-retry", siteT("quiz_retry"));
      retry.type = "button";
      retry.addEventListener("click", start);
      result.appendChild(retry);
      score.focus();
    }

    function start() {
      index = 0;
      correctCount = 0;
      renderQuestion();
    }

    startBtn.hidden = false;
    startBtn.addEventListener("click", function () {
      start();
      dialog.showModal();
      body.querySelector(".quiz-question").focus();
    });
    var reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)");

    // Play the fade-out, then actually close. The timer is a fallback in
    // case animationend never fires.
    function closeDialog() {
      if (reduceMotion.matches) { dialog.close(); return; }
      if (dialog.classList.contains("is-closing")) return;
      dialog.classList.add("is-closing");
      var done = false;
      function finish() {
        if (done) return;
        done = true;
        dialog.classList.remove("is-closing");
        dialog.close();
      }
      dialog.addEventListener("animationend", function onEnd(e) {
        if (e.target !== dialog) return;
        dialog.removeEventListener("animationend", onEnd);
        finish();
      });
      setTimeout(finish, 400);
    }

    closeBtn.addEventListener("click", closeDialog);
    // Only the ✕ button closes the quiz: block Esc (both the keydown and the
    // dialog's own cancel event) and ignore clicks on the backdrop.
    dialog.addEventListener("keydown", function (e) {
      if (e.key === "Escape") e.preventDefault();
    });
    dialog.addEventListener("cancel", function (e) { e.preventDefault(); });
    dialog.addEventListener("close", function () { startBtn.focus(); });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
