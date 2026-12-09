(function () {
  var el = document.getElementById("intro-screen");
  if (!el) return;
  var reduce = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  var seen = false;
  try { seen = sessionStorage.getItem("thaf-intro") === "1"; sessionStorage.setItem("thaf-intro", "1"); } catch (e) {}
  function done() {
    if (!el || !el.parentNode) return;
    el.classList.add("is-leaving");
    setTimeout(function () { if (el.parentNode) el.parentNode.removeChild(el); }, 400);
  }
  if (seen || reduce) { el.parentNode.removeChild(el); return; }
  el.addEventListener("click", done);
  document.addEventListener("keydown", done, { once: true });
  setTimeout(done, 2700);
})();
