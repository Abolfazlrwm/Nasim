"use strict";
(() => {
  const slides = [...document.querySelectorAll(".slide")];
  const prev = document.querySelector("#prev");
  const next = document.querySelector("#next");
  const digits = new Intl.NumberFormat("fa-IR");
  let index = 0;
  function paint() {
    const requested = Number(location.hash.slice(1));
    index = Number.isInteger(requested) && requested >= 1 && requested <= slides.length ? requested - 1 : 0;
    slides.forEach((slide, i) => { slide.hidden = i !== index; });
    prev.disabled = index === 0;
    next.disabled = index === slides.length - 1;
    document.querySelector("#progress").textContent = `اسلاید ${digits.format(index + 1)} از ${digits.format(slides.length)}`;
  }
  function go(to) { location.hash = String(Math.min(slides.length, Math.max(1, to + 1))); }
  prev.addEventListener("click", () => go(index - 1));
  next.addEventListener("click", () => go(index + 1));
  document.addEventListener("keydown", (event) => {
    if (event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return;
    const keys = { ArrowLeft:index + 1, ArrowRight:index - 1, Home:0, End:slides.length - 1 };
    if (Object.hasOwn(keys, event.key)) { event.preventDefault(); go(keys[event.key]); }
  });
  window.addEventListener("hashchange", paint);
  paint();
})();
