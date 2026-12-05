// Turn a section card between its front (numbers) and back (details).
// The card turns to its edge, swaps the face, and turns back, so it always
// has the height of the face that is shown.
(function () {
  var reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  var HALF = 180; // ms, keep in step with .card transition in main.css

  function swap(card) {
    var flipped = !card.classList.contains("flipped");
    card.classList.toggle("flipped", flipped);
    card.setAttribute("aria-pressed", flipped ? "true" : "false");
    card.querySelector(".front").hidden = flipped;
    card.querySelector(".back").hidden = !flipped;
  }

  function turn(card) {
    if (card.classList.contains("turning")) return;
    if (reduce) { swap(card); return; }
    card.classList.add("turning", "to-edge");
    setTimeout(function () {
      swap(card);
      card.classList.remove("to-edge");
      card.classList.add("from-edge");
      void card.offsetWidth; // start the second half from the other edge
      card.classList.remove("from-edge");
      setTimeout(function () { card.classList.remove("turning"); }, HALF);
    }, HALF);
  }

  document.querySelectorAll(".card").forEach(function (card) {
    card.addEventListener("click", function (e) {
      // Links, the folded lists and selected text do not turn the card.
      if (e.target.closest("a, summary, details[open] > :not(summary), button")) return;
      if (String(window.getSelection()).length) return;
      turn(card);
    });
    card.addEventListener("keydown", function (e) {
      if (e.target !== card) return;
      if (e.key === "Enter" || e.key === " ") { e.preventDefault(); turn(card); }
    });
  });
})();
