import words from "./german.js";

// The switch in the top bar sets the language, and before its first use the browser does. A script in the page's head decides.
const root = document.documentElement;
export const german = root.lang === "de";
export const locale = german ? "de-DE" : "en-GB";

const sources = new Map();
// The page is written in English and german.js holds the German for each text. A note after "|" tells equal words apart.
// Names in braces stand for the values.
export function say(text, values = {}) {
  const english = text.split("|")[0];
  const spoken = (german && words[text]) || english;
  if (spoken !== english) sources.set(spoken, english);
  return spoken.replace(/\{(\w+)\}/g, (_, name) => values[name]);
}
// The English of a translated text, so the search finds both.
export const inEnglish = (text) => sources.get(text) || "";

if (german) {
  document.title = say(document.title);
  const texts = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  while (texts.nextNode()) {
    const { data, parentElement } = texts.currentNode;
    const text = data.trim();
    if (text && !parentElement.closest("[translate=no]")) texts.currentNode.data = data.replace(text, () => say(parentElement.dataset.say || text));
  }
  for (const name of ["alt", "aria-label", "placeholder"]) {
    for (const element of document.querySelectorAll(`[${name}]:not([translate=no])`)) element.setAttribute(name, say(element.getAttribute(name)));
  }
}
root.classList.add("ready");

for (const button of document.querySelectorAll(".tongue button")) {
  button.setAttribute("aria-pressed", String(button.lang === root.lang));
  button.onclick = () => {
    if (button.lang === root.lang) return;
    try {
      localStorage.setItem("holiday-language", button.lang);
    } catch {} // The address carries the choice too.
    const room = document.querySelector(".rooms [aria-current]");
    const { top, bottom } = document.getElementById("island").getBoundingClientRect();
    const place = top < innerHeight / 2 && bottom > innerHeight / 2 ? "#island" : room?.hash || "";
    const island = new URLSearchParams(location.search).get("island");
    location.replace(`?language=${button.lang}${island === null ? "" : `&island=${encodeURIComponent(island)}`}${place}`);
  };
}
