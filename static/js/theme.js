// The day/night and winter/summer buttons: switch and remember the choice.
// Without a remembered choice, follow changes of the browser's preference.
(function () {
  var btn = document.querySelector(".theme-toggle");
  function set(t) {
    document.documentElement.dataset.theme = t;
    if (btn) btn.setAttribute("aria-pressed", t === "night" ? "true" : "false");
  }
  function chosen() {
    try { return localStorage.getItem("theme"); } catch (e) { return null; }
  }
  if (btn) {
    btn.addEventListener("click", function () {
      var t = document.documentElement.dataset.theme === "night" ? "day" : "night";
      try { localStorage.setItem("theme", t); } catch (e) {}
      set(t);
    });
  }
  ["light", "dark"].forEach(function (scheme) {
    var mq = matchMedia("(prefers-color-scheme: " + scheme + ")");
    if (!mq.addEventListener) return;
    mq.addEventListener("change", function (e) {
      if (e.matches && !chosen()) set(scheme === "light" ? "day" : "night");
    });
  });
  set(document.documentElement.dataset.theme || "night");

  // The winter/summer button: the same, without a browser preference to follow.
  var sbtn = document.querySelector(".season-toggle");
  function season(s) {
    document.documentElement.dataset.season = s;
    if (sbtn) sbtn.setAttribute("aria-pressed", s === "summer" ? "true" : "false");
  }
  if (sbtn) {
    sbtn.addEventListener("click", function () {
      var s = document.documentElement.dataset.season === "summer" ? "winter" : "summer";
      try { localStorage.setItem("season", s); } catch (e) {}
      season(s);
    });
  }
  season(document.documentElement.dataset.season || "winter");
})();
