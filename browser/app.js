import { openAsset } from "./details.js";
import { findFiles, setupFiles, setupFind } from "./files.js";
import { setupIsland } from "./island.js";
import { say } from "./language.js";
import { openPostcard, openShot, setupBuildings, setupCounter, setupEffects, setupFilms, setupJukebox, setupLandmarks, setupLetters, setupMusic, setupNews, setupPhotos, setupTour } from "./rooms.js";
import { arrive, byId, closeDialogs, depart, plainClick, reduced, whenNear } from "./site.js";

setupLetters();
const openLandmark = setupLandmarks();
const island = setupIsland();
const openBuilding = setupBuildings(island.build);
const showFilm = setupFilms();
const openTour = setupTour();
setupMusic();
setupJukebox();
setupEffects();
setupCounter();
setupPhotos();
whenNear(byId("films"), showFilm, "600px");
const news = setupNews();
whenNear(byId("news"), news.draw);
whenNear(byId("scenery"), () => byId("scenery").classList.add("near"));
const files = whenNear(byId("files"), setupFiles);

// Open what an address names. Every ?name= link on the page and in the READMEs comes through here.
async function route(search, hash) {
  const params = new URLSearchParams(search);
  if (params.has("landmark")) return openLandmark(params.get("landmark"));
  if (params.has("tour")) return openTour(params.get("tour"));
  if (params.has("postcard")) return openPostcard(params.get("postcard"));
  if (params.has("story")) return news.open(params.get("story"));
  if (params.has("shot")) return openShot(params.get("shot"));
  if (params.has("building")) return openBuilding(params.get("building"));
  if (params.has("island")) return island.open(params.get("island"));
  if (["asset", "films", "font"].some((name) => params.has(name))) return openAsset(params, hash);
  return true;
}

async function go(search, hash) {
  await closeDialogs(true);
  let found = false;
  try {
    found = await route(search, hash);
  } catch {
    byId("summary").textContent = say("The list did not load. Reload the page to try again.");
    return;
  }
  if (found) {
    if (["building", "island"].some((name) => new URLSearchParams(search).has(name))) depart();
    return;
  }
  depart();
  history.replaceState(null, "", `${location.pathname}#files`);
  await files();
  findFiles([...new URLSearchParams(search).values()][0]);
}

const names = ["landmark", "tour", "postcard", "story", "shot", "asset", "films", "font"];
const isDeep = () => names.some((name) => new URLSearchParams(location.search).has(name));

async function copy(link) {
  const text = link.textContent;
  try {
    await navigator.clipboard.writeText(link.href);
    link.textContent = say("Link copied");
  } catch {
    link.textContent = say("Copy it from the address bar");
  }
  setTimeout(() => {
    link.textContent = text;
  }, 1600);
}

document.addEventListener("click", (event) => {
  const link = event.target.closest("a[href^='?']");
  if (!link || !plainClick(event)) return;
  event.preventDefault();
  if (link.id.endsWith("-permalink")) copy(link);
  else go(link.getAttribute("href"));
});
for (const dialog of document.querySelectorAll("dialog")) {
  dialog.addEventListener("click", (event) => {
    if (event.target.closest("[data-close]")) dialog.close();
    if (event.target !== dialog) return;
    const { left, right, top, bottom } = dialog.getBoundingClientRect();
    if (event.clientX < left || event.clientX > right || event.clientY < top || event.clientY > bottom) dialog.close();
  });
}
addEventListener("popstate", (event) => {
  if (isDeep()) {
    arrive(event.state);
    go(location.search);
  } else {
    depart();
    closeDialogs(false);
  }
});

// Mark the room in view.
const rooms = new Map([...document.querySelectorAll(".rooms a")].map((link) => [link.hash.slice(1), link]));
const roomBar = document.querySelector(".rooms");
const centre = (link) => {
  roomBar.scrollLeft += link.getBoundingClientRect().left + link.offsetWidth / 2 - innerWidth / 2;
};
const watch = new IntersectionObserver(
  (entries) => {
    for (const { target, isIntersecting } of entries) {
      const link = rooms.get(target.id);
      if (isIntersecting) {
        link.setAttribute("aria-current", "true");
        centre(link);
      } else link.removeAttribute("aria-current");
    }
  },
  { rootMargin: "-30% 0px -69% 0px" },
);
for (const id of rooms.keys()) watch.observe(byId(id));

// On narrow screens the list of rooms scrolls. An arrow stands wherever there is more of it.
const roomSteps = [[byId("rooms-back"), -1], [byId("rooms-on"), 1]];
function markEdges() {
  const rest = roomBar.scrollWidth - roomBar.clientWidth;
  roomSteps[0][0].hidden = roomBar.scrollLeft < 4;
  roomSteps[1][0].hidden = roomBar.scrollLeft > rest - 4;
}
for (const [button, way] of roomSteps) {
  button.onclick = () => roomBar.scrollBy({ left: way * roomBar.clientWidth * 0.6, behavior: reduced.matches ? "auto" : "smooth" });
}
roomBar.addEventListener("scroll", markEdges, { passive: true });
roomBar.addEventListener("focusin", ({ target }) => target.matches(":focus-visible") && centre(target));
new ResizeObserver(markEdges).observe(roomBar);
document.fonts.ready.then(markEdges);

// A player's own buttons do not report keyboard focus to the page, so the page remembers which was used last.
addEventListener("keydown", ({ key }) => key === "Tab" && document.documentElement.classList.add("keys"), true);
addEventListener("pointerdown", () => document.documentElement.classList.remove("keys"), true);

setupFind(go);
if (isDeep()) arrive();
if (location.search) go(location.search, location.hash);
