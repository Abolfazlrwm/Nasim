"use strict";
(() => {
  function randomBelow(size, random = crypto) {
    if (!Number.isSafeInteger(size) || size < 1 || size > 0x100000000) throw new RangeError("invalid deck");
    const sample = new Uint32Array(1);
    const threshold = 0x100000000 - (0x100000000 % size);
    do { random.getRandomValues(sample); } while (sample[0] >= threshold);
    return sample[0] % size;
  }
  function draw(catalog, previous, pick = randomBelow) {
    const { cards, themes } = catalog.fal;
    const exclude = Number.isInteger(previous) && previous >= 0 && previous < cards.length;
    let id = pick(cards.length - Number(exclude));
    if (exclude && id >= previous) id++;
    const [poemId, verse, theme] = cards[id];
    const poem = catalog.poems.find((p) => p.id === poemId);
    return { id, poemId, verse, lines:poem.couplets[verse - 1], ...themes[theme] };
  }
  globalThis.NasimFal = { draw, randomBelow };
  if (typeof document === "undefined") return;
  const button = document.getElementById("drawFal");
  const result = document.getElementById("falResult");
  const prompt = document.getElementById("falPrompt");
  const openPoem = document.getElementById("openFalPoem");
  let current = null;
  openPoem.addEventListener("click", () => {
    if (current) document.dispatchEvent(new CustomEvent("nasim:read-verse", {
      detail: { poemId: current.poemId, verse: current.verse },
    }));
  });
  let last = null;
  let revealed = false;
  button.addEventListener("click", () => {
    if (revealed) {
      revealed = false;
      current = null;
      openPoem.hidden = true;
      delete result.dataset.card;
      result.replaceChildren();
      prompt.hidden = false;
      button.textContent = "نیت کردم؛ فال بگیر";
      return;
    }
    const card = draw(window.NasimCatalog, last);
    last = card.id;
    current = card;
    openPoem.hidden = false;
    const text = (tag, value) => Object.assign(document.createElement(tag), { textContent:value });
    const fa = (n) => n.toLocaleString("fa-IR");
    const verse = document.createElement("blockquote");
    verse.append(...card.lines.map((line) => text("p", line)));
    result.replaceChildren(text("h3", `غزل ${fa(card.poemId)} · بیت ${fa(card.verse)}`), verse,
      text("strong", `برداشت نسیم · ${card.title}`), text("p", card.reading));
    result.dataset.card = String(card.id);
    prompt.hidden = true;
    button.textContent = "نیت تازه";
    revealed = true;
  });
})();
