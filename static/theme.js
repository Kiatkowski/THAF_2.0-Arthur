// Modo claro/escuro: aplica o tema salvo antes da página aparecer (evita piscar)
// e liga os botões marcados com data-theme-toggle.
(function () {
  var KEY = "thaf-theme";
  var root = document.documentElement;
  var meta = document.querySelector('meta[name="theme-color"]');

  function saved() {
    try { return localStorage.getItem(KEY); } catch (e) { return null; }
  }

  function preferred() {
    var value = saved();
    if (value === "dark" || value === "light") return value;
    return window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
  }

  function apply(theme) {
    root.setAttribute("data-theme", theme);
    if (meta) meta.setAttribute("content", theme === "dark" ? "#0b1220" : "#0f2a6b");
    var buttons = document.querySelectorAll("[data-theme-toggle]");
    for (var i = 0; i < buttons.length; i++) {
      var dark = theme === "dark";
      buttons[i].setAttribute("aria-pressed", dark ? "true" : "false");
      buttons[i].setAttribute("aria-label", dark ? "Ativar modo claro" : "Ativar modo escuro");
      buttons[i].setAttribute("title", dark ? "Modo claro" : "Modo escuro");
    }
  }

  apply(preferred());

  document.addEventListener("DOMContentLoaded", function () { apply(preferred()); });
  document.addEventListener("click", function (event) {
    var button = event.target.closest && event.target.closest("[data-theme-toggle]");
    if (!button) return;
    var next = root.getAttribute("data-theme") === "dark" ? "light" : "dark";
    try { localStorage.setItem(KEY, next); } catch (e) {}
    apply(next);
  });
  if (window.matchMedia) {
    var query = window.matchMedia("(prefers-color-scheme: dark)");
    var follow = function () { if (!saved()) apply(preferred()); };
    if (query.addEventListener) query.addEventListener("change", follow);
  }
})();
