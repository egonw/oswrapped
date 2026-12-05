// The day/night button: switch the theme and remember the choice.
(function () {
  var btn = document.querySelector(".theme-toggle");
  if (!btn) return;
  function show() {
    btn.setAttribute("aria-pressed", document.documentElement.dataset.theme === "night" ? "true" : "false");
  }
  btn.addEventListener("click", function () {
    var t = document.documentElement.dataset.theme === "night" ? "day" : "night";
    document.documentElement.dataset.theme = t;
    try { localStorage.setItem("theme", t); } catch (e) {}
    show();
  });
  show();
})();
