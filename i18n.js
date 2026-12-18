// Переключение языка страницы.
// Английские страницы: язык браузера или сохранённый выбор, перевод из словаря T.
// Страницы /uk/ и /es/ собирает tools/build.py, их язык задан адресом.
function altPath(lang) {
  const link = document.querySelector('link[rel="alternate"][hreflang="' + lang + '"]');
  return link ? new URL(link.href).pathname : null;
}
function saveLang(lang) {
  try { localStorage.setItem("lang", lang); } catch {}
}
function setupI18n(T) {
  const sel = document.getElementById("lang");
  const en = {};
  document.querySelectorAll("[data-i18n]").forEach(e => en[e.dataset.i18n] ??= e.textContent);
  document.querySelectorAll("[data-i18n-html]").forEach(e => en[e.dataset.i18nHtml] ??= e.innerHTML);
  function apply(lang) {
    const t = T[lang] || {};
    document.documentElement.lang = lang;
    document.querySelectorAll("[data-i18n]").forEach(e => e.textContent = t[e.dataset.i18n] ?? en[e.dataset.i18n]);
    document.querySelectorAll("[data-i18n-html]").forEach(e => e.innerHTML = t[e.dataset.i18nHtml] ?? en[e.dataset.i18nHtml]);
    if (sel) sel.value = lang;
  }
  let saved = null;
  try { saved = localStorage.getItem("lang"); } catch {}
  const known = l => l === "en" || Boolean(T[l]);
  const browser = (navigator.language || "en").slice(0, 2);
  apply(known(saved) ? saved : (known(browser) ? browser : "en"));
  if (sel) sel.addEventListener("change", () => {
    const lang = sel.value, path = altPath(lang);
    saveLang(lang);
    if (lang !== "en" && path) location.href = path;
    else apply(lang);
  });
}
function setupFixedLang() {
  const sel = document.getElementById("lang");
  if (!sel) return;
  const own = document.documentElement.lang;
  sel.value = own;
  window.addEventListener("pageshow", () => { sel.value = own; });
  sel.addEventListener("change", () => {
    saveLang(sel.value);
    const path = altPath(sel.value);
    if (path) location.href = path;
  });
}
