// Replaced by scripts/build_pages.py for the files that Pages takes from raw GitHub.
const remoteAssets = {};

export const byId = (id) => document.getElementById(id);
export const url = (path) =>
  remoteAssets[path] || `../${path.split("/").map(encodeURIComponent).join("/")}`;
export const remote = (path) => remoteAssets[path];
export const reduced = matchMedia("(prefers-reduced-motion: reduce)");
export const plainClick = (event) =>
  !(event.metaKey || event.ctrlKey || event.shiftKey || event.altKey || event.button);

export function create(tag, props = {}, ...children) {
  const { data, aria, ...rest } = props;
  const element = Object.assign(document.createElement(tag), rest);
  for (const [name, value] of Object.entries(data || {})) element.dataset[name] = value;
  for (const [name, value] of Object.entries(aria || {})) element.setAttribute(`aria-${name}`, value);
  element.append(...children.filter((child) => child !== undefined && child !== null && child !== false));
  return element;
}

export const picture = (path, width, height, alt = "", props = {}) =>
  create("img", { loading: "lazy", decoding: "async", width, height, alt, ...props, src: url(path) });

export function clock(seconds) {
  const whole = Math.round(seconds);
  return `${Math.floor(whole / 60)}:${String(whole % 60).padStart(2, "0")}`;
}

// Each dialog owns one history entry: Back closes it, and closing it goes back.
let deep = false;
let pushed = false;
let held = false;
export function visit(params) {
  const address = `?${new URLSearchParams(params)}`.replace(/=(?=&|$)/g, "");
  if (deep) history.replaceState({ deep: true, pushed }, "", address);
  else {
    history.pushState({ deep: true, pushed: true }, "", address);
    deep = pushed = true;
  }
}
export function leave(hash = "") {
  if (!deep || held) return;
  deep = false;
  if (pushed) history.back();
  else history.replaceState(null, "", location.pathname + hash);
}
// A page opened at a dialog's address has nothing of this site to go back to.
export function arrive(state) {
  deep = true;
  pushed = Boolean(state?.pushed);
}
export function depart() {
  deep = false;
}
export function closeDialogs(keepEntry) {
  const open = [...document.querySelectorAll("dialog[open]")];
  return Promise.all(
    open.map((dialog) => {
      const closed = new Promise((done) => dialog.addEventListener("close", done, { once: true }));
      held = keepEntry;
      dialog.close();
      return closed;
    }),
  ).finally(() => {
    held = false;
  });
}

export const base = (path) => path.split("/").at(-1);
export const stem = (path) => base(path).replace(/\.[^.]+$/, "").toLowerCase();

let catalog;
export function loadCatalog() {
  catalog ||= fetch("../catalog.json").then((response) => {
    if (!response.ok) throw Error(response.status);
    return response.json();
  });
  catalog.catch(() => {
    catalog = undefined;
  });
  return catalog;
}

const speech = {};
export function loadSpeech(language) {
  speech[language] ||= fetch(`../speech/${language}.json`)
    .then((response) => {
      if (!response.ok) throw Error(response.status);
      return response.json();
    })
    .then((lines) => {
      const texts = new Map();
      for (const { path, voice, text } of lines) {
        const key = stem(path);
        if (!texts.has(key)) texts.set(key, {});
        texts.get(key)[voice] = { path, text };
      }
      return texts;
    });
  speech[language].catch(() => {
    delete speech[language];
  });
  return speech[language];
}

// A row of buttons of which one is pressed.
export function choices(options, selected, choose, label) {
  const group = create("div", { className: "choices", role: "group", aria: { label } });
  const buttons = options.map(([value, text]) => {
    const button = create("button", { type: "button", textContent: text, aria: { pressed: value === selected } });
    button.onclick = () => {
      group.select(value);
      choose(value);
    };
    group.append(button);
    return [value, button];
  });
  group.select = (value) => {
    for (const [other, button] of buttons) button.setAttribute("aria-pressed", String(other === value));
  };
  return group;
}

// Build a room shortly before it scrolls into view, or at once when something asks for it.
export function whenNear(element, build, margin = "900px") {
  let done;
  const run = () => {
    observer.disconnect();
    done ||= Promise.resolve(build());
    return done;
  };
  const observer = new IntersectionObserver(
    (entries) => entries.some((entry) => entry.isIntersecting) && run(),
    { rootMargin: `${margin} 0px` },
  );
  observer.observe(element);
  return run;
}

const icons = {
  play: "M5 3v18l16-9z",
  pause: "M5 3h5v18H5zM14 3h5v18h-5z",
  back: "M4 3h4v18H4zM21 3v18L9 12z",
  on: "M16 3h4v18h-4zM3 3v18l12-9z",
  sun: "M12 7a5 5 0 1 0 0 10a5 5 0 1 0 0-10zM11 1h2v4h-2zM11 19h2v4h-2zM1 11h4v2H1zM19 11h4v2h-4zM3.5 4.9l1.4-1.4l2.9 2.9l-1.4 1.4zM16.2 17.6l1.4-1.4l2.9 2.9l-1.4 1.4zM3.5 19.1l2.9-2.9l1.4 1.4l-2.9 2.9zM16.2 6.4l2.9-2.9l1.4 1.4l-2.9 2.9z",
  moon: "M20.5 14.6A9 9 0 0 1 9.4 3.5a9 9 0 1 0 11.1 11.1z",
};
export function icon(name) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("aria-hidden", "true");
  svg.classList.add("icon");
  const path = document.createElementNS(svg.namespaceURI, "path");
  path.setAttribute("d", icons[name]);
  svg.append(path);
  return svg;
}
