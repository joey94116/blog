// 理解度チェック: client-side single-choice quiz. Nothing is stored.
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
    var body = root.querySelector("[data-quiz-body]");
    var result = root.querySelector("[data-quiz-result]");
    var total = questions.length;
    var index = 0;
    var correctCount = 0;

    function renderQuestion() {
      var q = questions[index];
      body.replaceChildren();
      result.replaceChildren();

      body.appendChild(el("p", "quiz-progress", "第" + (index + 1) + "問 / 全" + total + "問"));
      var heading = el("h3", "quiz-question", q.text);
      heading.tabIndex = -1;
      body.appendChild(heading);

      var list = el("ul", "quiz-choices");
      var buttons = q.choices.map(function (choice) {
        var li = el("li");
        var btn = el("button", "quiz-choice");
        btn.type = "button";
        btn.appendChild(el("span", "quiz-mark"));
        btn.appendChild(el("span", null, choice.text));
        btn.addEventListener("click", function () { answer(btn, choice, buttons, q); });
        li.appendChild(btn);
        list.appendChild(li);
        return { btn: btn, choice: choice };
      });
      body.appendChild(list);
      heading.focus();
    }

    function answer(picked, choice, buttons, q) {
      buttons.forEach(function (b) {
        b.btn.disabled = true;
        var mark = b.btn.querySelector(".quiz-mark");
        if (b.choice.correct) {
          b.btn.classList.add("is-correct");
          mark.textContent = "✓";
        } else if (b.btn === picked) {
          b.btn.classList.add("is-wrong");
          mark.textContent = "✗";
        } else {
          b.btn.classList.add("is-dim");
        }
      });
      if (choice.correct) correctCount++;

      var feedback = el("p", "quiz-feedback", choice.correct ? "正解" : "不正解");
      body.appendChild(feedback);
      if (q.explanation) body.appendChild(el("p", "quiz-explanation", q.explanation));

      var isLast = index === total - 1;
      var next = el("button", "quiz-next", isLast ? "結果を見る" : "次の問題");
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
      // Announce the outcome for screen readers.
      result.replaceChildren(el("span", "visually-hidden", feedback.textContent));
    }

    function showResult() {
      body.replaceChildren();
      result.replaceChildren();

      var seal = el("div", "seal");
      seal.setAttribute("aria-hidden", "true");
      seal.appendChild(el("span", "seal-main", "読了"));
      seal.appendChild(el("span", "seal-sub", correctCount + "/" + total));
      result.appendChild(seal);

      var score = el("p", "quiz-score", total + "問中" + correctCount + "問正解");
      score.tabIndex = -1;
      result.appendChild(score);

      var retry = el("button", "quiz-retry", "もう一度");
      retry.type = "button";
      retry.addEventListener("click", start);
      result.appendChild(retry);
      score.focus();
    }

    function start() {
      index = 0;
      correctCount = 0;
      startBtn.hidden = true;
      renderQuestion();
    }

    startBtn.hidden = false;
    startBtn.addEventListener("click", start);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
