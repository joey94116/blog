// Question page: show only the choice columns the selected question type uses.
// "Put in order" has no correct answer (the order is the answer); only
// scenarios have the student's reaction. The CSS rules are in question_kind.css.
(function () {
  "use strict";
  var NOTES = {
    choice: "Mark the one correct answer.",
    order: "Enter the steps from first to last. Readers get them shuffled.",
    scenario: "Mark the best response as correct, and write how the student reacts to each choice.",
  };

  function init() {
    var radios = document.querySelectorAll('input[name="kind"]');
    var form = document.querySelector("#content-main form");
    if (!radios.length || !form) return;
    var group = document.querySelector(".inline-group");
    var note = document.createElement("p");
    note.className = "help question-kind-note";
    if (group) group.insertBefore(note, group.querySelector("fieldset, .tabular") || group.firstChild);

    function update() {
      var checked = document.querySelector('input[name="kind"]:checked');
      var kind = checked ? checked.value : "choice";
      form.dataset.questionKind = kind;
      note.textContent = NOTES[kind] || "";
    }
    radios.forEach(function (r) { r.addEventListener("change", update); });
    update();
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
