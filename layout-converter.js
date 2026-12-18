// Перевод текста между раскладками QWERTY и ЙЦУКЕН. Работает в браузере, ничего не отправляет.
(() => {
  const LAT = "`qwertyuiop[]asdfghjkl;'zxcvbnm,./";
  const LAT_UP = '~QWERTYUIOP{}ASDFGHJKL:"ZXCVBNM<>?';
  const CYR = {
    ru: ["ёйцукенгшщзхъфывапролджэячсмитьбю.", "ЁЙЦУКЕНГШЩЗХЪФЫВАПРОЛДЖЭЯЧСМИТЬБЮ,"],
    uk: ["'йцукенгшщзхїфівапролджєячсмитьбю.", "₴ЙЦУКЕНГШЩЗХЇФІВАПРОЛДЖЄЯЧСМИТЬБЮ,"],
  };
  function maps(layout) {
    const toCyr = {}, toLat = {};
    [[LAT, CYR[layout][0]], [LAT_UP, CYR[layout][1]]].forEach(([a, b]) => {
      [...a].forEach((ch, i) => { const c = [...b][i]; toCyr[ch] = c; toLat[c] ??= ch; });
    });
    return { toCyr, toLat };
  }
  function convert(text, layout) {
    const cyr = (text.match(/[\u0400-\u04FF]/g) || []).length;
    const lat = (text.match(/[A-Za-z]/g) || []).length;
    const m = maps(layout)[cyr > lat ? "toLat" : "toCyr"];
    return [...text].map(ch => m[ch] ?? ch).join("");
  }
  const box = document.getElementById("converter");
  if (!box) return;
  const input = box.querySelector("textarea"), out = box.querySelector("output");
  const layout = box.querySelector("select"), copy = box.querySelector("button");
  const label = copy.textContent;
  const run = () => { out.textContent = convert(input.value, layout.value); };
  input.addEventListener("input", run);
  layout.addEventListener("change", run);
  copy.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(out.textContent);
      copy.textContent = copy.dataset.done;
      setTimeout(() => { copy.textContent = label; }, 1500);
    } catch {
      getSelection().selectAllChildren(out);
    }
  });
  run();
})();
