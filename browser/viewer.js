import { say } from "./language.js";
import { byId, choices, create, leave, url, visit } from "./site.js";

// The picture viewer: postcards, paintings, screenshots and sheets.
// An item is {title, note, links: [[text, address]], views: [{label, src, width, height, thumb, pixels}], address: {…}}.
const dialog = byId("viewer");
const stage = byId("viewer-stage");
const zoom = byId("viewer-zoom");
let items = [];
let index = 0;
let request = 0;
let hash = "";

export const address = (target) => (/^(\?|#|https?:)/.test(target) ? target : url(target));

export function openViewer(list, start, returnHash = "") {
  items = list;
  hash = returnHash;
  if (!dialog.open) dialog.showModal();
  zoom.setAttribute("aria-pressed", "false");
  show(start);
}

function show(next, view = 0) {
  index = (next + items.length) % items.length;
  const item = items[index];
  byId("viewer-title").textContent = item.title;
  byId("viewer-note").textContent = item.note || "";
  byId("viewer-count").textContent = items.length > 1 ? say("{at} of {all}", { at: index + 1, all: items.length }) : "";
  byId("viewer-back").hidden = byId("viewer-on").hidden = items.length < 2;
  byId("viewer-views").replaceChildren(
    ...(item.views.length > 1
      ? [choices(item.views.map(({ label }, number) => [number, label]), view, (number) => display(number), say("Versions"))]
      : []),
  );
  if (item.address) visit(item.address);
  display(view);
}

async function display(view) {
  const item = items[index];
  const { src, thumb, width, height, label, pixels } = item.views[view];
  const mine = ++request;
  const links = [...(item.links || []), [say("Open the file"), src]];
  byId("viewer-links").replaceChildren(
    ...links.map(([text, target]) =>
      create("a", { href: address(target), textContent: text, ...(target.startsWith("?") ? {} : { target: "_blank", rel: "noopener" }) }),
    ),
  );
  const facts = [item.note, label, width && `${width} × ${height}`].filter(Boolean);
  byId("viewer-note").textContent = facts.join(" · ");
  const size = { width, height, alt: item.alt || item.title };
  const status = create("p", { className: "viewer-status", textContent: say("Loading the full picture…"), role: "status" });
  const early = thumb && create("img", { ...size, src: url(thumb), className: "early" });
  stage.replaceChildren(...(early ? [early] : []), status);
  frame(width, height, pixels);
  const image = create("img", { ...size, src: address(src) });
  image.classList.toggle("pixels", Boolean(pixels));
  try {
    await image.decode();
    if (mine !== request) return;
    if (!width) frame(image.naturalWidth, image.naturalHeight, pixels);
    stage.replaceChildren(image);
    place();
  } catch {
    if (mine === request) status.textContent = say("This picture did not load. Try “Open the file” below.");
  }
}

// Screenshots grow by whole steps only, so every game pixel stays square and equal.
let natural;
function frame(width = 1448, height = 1086, pixels = false) {
  natural = { width, height, pixels };
  place();
}
function place() {
  if (!natural) return;
  const full = zoom.getAttribute("aria-pressed") === "true";
  const fit = Math.min(stage.clientWidth / natural.width, stage.clientHeight / natural.height);
  const fitted = natural.pixels && fit >= 1 ? Math.floor(fit) : natural.pixels ? fit : Math.min(fit, 1.6);
  const scale = !full ? fitted : natural.pixels && fitted === 1 ? 2 : 1;
  stage.style.setProperty("--w", `${Math.round(natural.width * scale)}px`);
  stage.style.setProperty("--h", `${Math.round(natural.height * scale)}px`);
  stage.classList.toggle("full", full);
  if (full) stage.tabIndex = 0;
  else stage.removeAttribute("tabindex");
  zoom.hidden = fitted === 1 && !natural.pixels;
  zoom.textContent = full ? say("Fit the window") : fitted === 1 ? say("Double size") : say("Actual pixels");
  if (full) stage.scrollTo((stage.scrollWidth - stage.clientWidth) / 2, (stage.scrollHeight - stage.clientHeight) / 2);
}
zoom.onclick = () => {
  zoom.setAttribute("aria-pressed", String(zoom.getAttribute("aria-pressed") !== "true"));
  place();
};
stage.addEventListener("dblclick", () => zoom.click());
new ResizeObserver(() => dialog.open && place()).observe(stage);

let grab;
stage.addEventListener("pointerdown", (event) => {
  if (event.pointerType !== "mouse" || !stage.classList.contains("full")) return;
  grab = { x: event.clientX + stage.scrollLeft, y: event.clientY + stage.scrollTop };
  stage.setPointerCapture(event.pointerId);
  event.preventDefault();
});
stage.addEventListener("pointermove", (event) => grab && stage.scrollTo(grab.x - event.clientX, grab.y - event.clientY));
stage.addEventListener("pointerup", () => {
  grab = undefined;
});

const step = (by) => items.length > 1 && show(index + by);
byId("viewer-back").onclick = () => step(-1);
byId("viewer-on").onclick = () => step(1);
dialog.addEventListener("keydown", (event) => {
  if (event.altKey || event.ctrlKey || event.metaKey) return;
  const views = items[index].views;
  if (event.key === "ArrowLeft") step(-1);
  else if (event.key === "ArrowRight") step(1);
  else if (event.key === "z") zoom.click();
  else if (views.length > 1 && views[Number(event.key) - 1]) {
    byId("viewer-views").querySelector(".choices").select(Number(event.key) - 1);
    display(Number(event.key) - 1);
  } else return;
  event.preventDefault();
});
dialog.addEventListener("close", () => {
  request++;
  stage.replaceChildren();
  if (items[index].address) leave(hash);
});

