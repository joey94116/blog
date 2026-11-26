// 理解度チェック: client-side quiz shown in a modal dialog. Three question kinds:
//   choice   — pick the one correct answer;
//   order    — tap shuffled cards into the right order (the saved order is the answer);
//   scenario — a classroom scene: pick a response and the student's speech bubble reacts.

// Confetti for a perfect score: a short burst of paper pieces on a canvas.
// A modal <dialog> is drawn above the whole page, so the canvas is opened as a
// popover, which goes on top of the dialog and covers the full screen.
// (Browsers without popovers get it inside the dialog instead.)
// Skipped when the reader prefers reduced motion.
function confetti(host) {
  if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  var canvas = document.createElement("canvas");
  canvas.className = "quiz-confetti";
  canvas.setAttribute("aria-hidden", "true");
  var popover = typeof canvas.showPopover === "function";
  if (popover) {
    canvas.setAttribute("popover", "manual");
    document.body.appendChild(canvas);
    canvas.showPopover();
  } else {
    host.appendChild(canvas);
  }
  var ctx = canvas.getContext("2d");
  var ratio = window.devicePixelRatio || 1;
  var w = window.innerWidth, h = window.innerHeight;
  canvas.width = w * ratio; canvas.height = h * ratio;
  ctx.scale(ratio, ratio);

  // Bright party colours, the same in every theme (they show on light and dark).
  var colors = ["#FF3B5C", "#FF9F1C", "#FFD60A", "#2EC4B6", "#3A86FF", "#8338EC", "#FF5DA2", "#06D6A0"];

  var pieces = [];
  for (var i = 0; i < 160; i++) {
    var fromLeft = i % 2 === 0;               // two bursts, from the lower corners
    pieces.push({
      x: fromLeft ? w * 0.1 : w * 0.9,
      y: h * 0.85,
      vx: (fromLeft ? 1 : -1) * (3 + Math.random() * 7),
      vy: -(9 + Math.random() * 9),
      size: 6 + Math.random() * 6,
      spin: Math.random() * Math.PI,
      vspin: (Math.random() - 0.5) * 0.4,
      color: colors[Math.floor(Math.random() * colors.length)],   // every colour on both sides
    });
  }
  var start = performance.now(), DURATION = 2600;
  function frame(now) {
    var t = now - start;
    ctx.clearRect(0, 0, w, h);
    ctx.globalAlpha = t > DURATION - 600 ? Math.max(0, (DURATION - t) / 600) : 1;   // fade at the end
    pieces.forEach(function (p) {
      p.vy += 0.32; p.vx *= 0.99;             // gravity and a little air
      p.x += p.vx; p.y += p.vy; p.spin += p.vspin;
      ctx.save();
      ctx.translate(p.x, p.y);
      ctx.rotate(p.spin);
      ctx.fillStyle = p.color;
      ctx.fillRect(-p.size / 2, -p.size / 4, p.size, p.size / 2 * (0.4 + Math.abs(Math.sin(p.spin))));
      ctx.restore();
    });
    if (t < DURATION) requestAnimationFrame(frame);
    else { if (popover) canvas.hidePopover(); canvas.remove(); }
  }
  requestAnimationFrame(frame);
}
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

    var reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
    var studentImg = root.getAttribute("data-student-img");
    var HINTS = { choice: "quiz_pick", order: "quiz_order", scenario: "quiz_scene" };

    function renderQuestion() {
      var q = questions[index];
      var kind = HINTS[q.kind] ? q.kind : "choice";
      missed = false;
      body.replaceChildren();
      result.replaceChildren();

      body.appendChild(el("p", "quiz-progress", siteT("quiz_progress", {i: index + 1, n: total})));
      var heading = el("h3", "quiz-question", q.text);
      heading.tabIndex = -1;
      // A scenario's question is the scene: it goes next to the student, in the scene panel.
      if (kind === "scenario") renderScene(heading);
      else body.appendChild(heading);
      // The same short instruction under every question of a kind (authors don't write one).
      body.appendChild(el("p", "quiz-hint", siteT(HINTS[kind])));

      if (kind === "order") { renderOrder(q); heading.focus(); return; }

      var list = el("ul", "quiz-choices");
      var buttons = q.choices.map(function (choice) {
        var li = el("li");
        var btn = el("button", "quiz-choice" + (kind === "scenario" ? " is-speech" : ""));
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
      var feedback = getFeedback();
      var said = q.kind === "scenario" ? react(choice) : "";

      if (!choice.correct) {
        missed = true;
        picked.disabled = true;
        picked.classList.add("is-wrong");
        picked.querySelector(".quiz-mark").textContent = "✕";
        feedback.className = "quiz-feedback is-wrong";
        feedback.textContent = siteT("quiz_wrong");
        result.replaceChildren(el("span", "visually-hidden", (said + " " + feedback.textContent).trim()));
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
      solved(feedback, q, said);
    }

    function getFeedback() {
      var feedback = body.querySelector(".quiz-feedback");
      if (!feedback) {
        feedback = el("p", "quiz-feedback");
        body.appendChild(feedback);
      }
      return feedback;
    }

    // The question is answered: score it, say 正解！ and offer the next button.
    function solved(feedback, q, said) {
      if (!missed) correctCount++;

      feedback.className = "quiz-feedback is-correct";
      // The same "正解！" either way; a miss still costs the point in the final score.
      feedback.textContent = siteT("quiz_correct");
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
      result.replaceChildren(el("span", "visually-hidden", ((said || "") + " " + feedback.textContent).trim()));
    }

    // ── Scenario: the student and a speech bubble above the response buttons. ──
    function renderScene(heading) {
      var scene = el("div", "quiz-scene");
      var who = el("div", "quiz-student");
      if (studentImg) {
        var img = el("img");
        img.src = studentImg;
        img.alt = "";
        img.width = 160; img.height = 153;
        who.appendChild(img);
      }
      var bubble = el("p", "quiz-bubble", "……");
      bubble.setAttribute("aria-hidden", "true");   // its text is also announced via the result region
      who.appendChild(bubble);
      scene.appendChild(heading);
      scene.appendChild(who);
      body.appendChild(scene);
    }

    function react(choice) {
      var bubble = body.querySelector(".quiz-bubble");
      if (!bubble) return;
      var line = choice.reaction || siteT(choice.correct ? "quiz_correct" : "quiz_wrong");
      bubble.textContent = line;
      bubble.className = "quiz-bubble " + (choice.correct ? "is-good" : "is-bad");
      void bubble.offsetWidth;                    // restart the pop animation
      bubble.classList.add("is-new");
      var who = body.querySelector(".quiz-student");
      if (who) who.className = "quiz-student " + (choice.correct ? "is-good" : "is-bad");
      // For screen readers (the bubble itself is aria-hidden).
      return choice.reaction ? siteT("quiz_student_says", {line: line}) : "";
    }

    // ── Put in order: numbered slots on top, shuffled cards below. ──
    function shuffled(items) {
      var a = items.slice();
      for (var tries = 0; tries < 10; tries++) {
        for (var i = a.length - 1; i > 0; i--) {
          var j = Math.floor(Math.random() * (i + 1));
          var t = a[i]; a[i] = a[j]; a[j] = t;
        }
        // Never start already solved.
        if (a.some(function (item, k) { return item.pos !== k; })) break;
      }
      return a;
    }

    function renderOrder(q) {
      var steps = q.choices.map(function (c, pos) { return { text: c.text, pos: pos }; });
      var placed = steps.map(function () { return null; });   // slot -> step
      var locked = steps.map(function () { return false; });  // slot was checked and is right

      var slots = el("ol", "quiz-slots");
      slots.setAttribute("aria-label", siteT("quiz_order_answer"));
      var pool = el("ul", "quiz-cards");
      pool.setAttribute("aria-label", siteT("quiz_order_cards"));
      body.appendChild(slots);
      body.appendChild(pool);

      var cardButtons = shuffled(steps).map(function (step) {
        var li = el("li");
        var btn = el("button", "quiz-card", step.text);
        btn.type = "button";
        btn.addEventListener("click", function () { place(step); });
        li.appendChild(btn);
        pool.appendChild(li);
        return { btn: btn, step: step };
      });

      function draw() {
        slots.replaceChildren();
        placed.forEach(function (step, i) {
          var li = el("li", "quiz-slot" + (step ? " is-filled" : "") + (locked[i] ? " is-correct" : ""));
          li.appendChild(el("span", "quiz-slot-num", String(i + 1)));
          if (step && !locked[i]) {
            // A placed card can be tapped again to put it back.
            var back = el("button", "quiz-slot-card", step.text);
            back.type = "button";
            back.setAttribute("aria-label", siteT("quiz_order_back", {text: step.text}));
            back.addEventListener("click", function () { placed[i] = null; draw(); });
            li.appendChild(back);
          } else {
            li.appendChild(el("span", "quiz-slot-card", step ? step.text : ""));
          }
          slots.appendChild(li);
        });
        cardButtons.forEach(function (c) {
          c.btn.parentNode.hidden = placed.indexOf(c.step) !== -1;
        });
      }

      function place(step) {
        var free = placed.indexOf(null);
        if (free === -1) return;
        placed[free] = step;
        draw();
        if (placed.indexOf(null) === -1) check();
        else {
          var next = pool.querySelector("li:not([hidden]) .quiz-card");
          if (next) next.focus();
        }
      }

      function check() {
        var feedback = getFeedback();
        var wrong = [];
        placed.forEach(function (step, i) {
          if (step.pos === i) locked[i] = true;
          else wrong.push(i);
        });
        if (!wrong.length) {
          draw();
          pool.remove();
          solved(feedback, q);
          return;
        }
        missed = true;
        feedback.className = "quiz-feedback is-wrong";
        feedback.textContent = siteT("quiz_order_wrong");
        result.replaceChildren(el("span", "visually-hidden", feedback.textContent));
        // Show which places are wrong for a moment, then send those cards back.
        draw();
        wrong.forEach(function (i) { slots.children[i].classList.add("is-wrong"); });
        setTimeout(function () {
          wrong.forEach(function (i) { placed[i] = null; });
          draw();
          var first = pool.querySelector("li:not([hidden]) .quiz-card");
          if (first) first.focus();
        }, reduceMotion.matches ? 1200 : 900);
      }

      draw();
    }

    function showResult() {
      body.replaceChildren();
      result.replaceChildren();
      if (total > 0 && correctCount === total) confetti(dialog);   // full marks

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
