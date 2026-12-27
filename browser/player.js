import { deck } from "./deck.js";
import { say } from "./language.js";
import { byId, clock, create, icon, picture } from "./site.js";

// One player for the whole page. A film, a clip or a dialog that starts pauses it, and it pauses them.
// Most sounds are files for one audio element. The scores play on the deck of the jukebox.
const element = new Audio();
element.preload = "metadata";
let audio = element;
const listeners = new Set();
let current;
let queue = [];
let failed = false;

export const isCurrent = (key) => current?.key === key;
export const isFailed = (key) => isCurrent(key) && failed;
export const isPlaying = (key) => isCurrent(key) && !audio.paused;
export function onTrack(update) {
  listeners.add(update);
}

export function playTrack(track, list = [track]) {
  if (isCurrent(track.key)) {
    if (audio.paused) start();
    else audio.pause();
    return;
  }
  queue = list;
  load(track);
}

export function stopTrack() {
  audio.pause();
}

function load(track) {
  const next = track.deck ? deck : element;
  if (next !== audio) audio.pause();
  next.muted = audio.muted;
  audio = next;
  current = track;
  failed = false;
  audio.src = track.src;
  draw();
  start();
}

function start() {
  audio.play().catch((error) => {
    if (error.name === "AbortError") return;
    failed = true;
    draw();
  });
}

const step = (by) => queue[queue.findIndex((track) => track.key === current?.key) + by];

const bar = byId("player");
const art = create("div", { className: "player-art" });
const title = create("strong");
const note = create("span");
const back = create("button", { type: "button", aria: { label: say("Previous") } }, icon("back"));
const toggle = create("button", { type: "button", className: "player-toggle" });
const on = create("button", { type: "button", aria: { label: say("Next") } }, icon("on"));
const seek = create("input", { type: "range", min: 0, max: 1, step: "any", value: 0, aria: { label: say("Position") } });
const time = create("span", { className: "player-time" });
const mute = create("button", { type: "button", aria: { pressed: "false" }, textContent: say("Mute") });
const close = create("button", { type: "button", textContent: say("Close"), aria: { label: say("Close the player") } });
bar.append(
  art,
  create("div", { className: "player-name" }, title, note),
  create("div", { className: "player-keys" }, back, toggle, on),
  seek,
  time,
  mute,
  close,
);

back.onclick = () => {
  if (audio.currentTime > 3 || !step(-1)) audio.currentTime = 0;
  else load(step(-1));
};
on.onclick = () => step(1) && load(step(1));
toggle.onclick = () => (audio.paused ? start() : audio.pause());
seek.oninput = () => {
  audio.currentTime = Number(seek.value);
};
mute.onclick = () => {
  audio.muted = !audio.muted;
  mute.setAttribute("aria-pressed", String(audio.muted));
};
close.onclick = () => {
  audio.pause();
  element.removeAttribute("src");
  current = undefined;
  draw();
};

function draw() {
  bar.hidden = !current;
  document.body.classList.toggle("has-player", Boolean(current));
  if (current) {
    const playing = !audio.paused;
    title.textContent = current.title;
    note.textContent = failed ? say("This sound did not load.") : current.note || "";
    note.classList.toggle("problem", failed);
    toggle.setAttribute("aria-label", playing ? say("Pause") : say("Play"));
    toggle.replaceChildren(icon(playing ? "pause" : "play"));
    back.hidden = on.hidden = queue.length < 2;
    on.disabled = !step(1);
    art.replaceChildren(...(current.art ? [picture(current.art, 56, 56, "", { loading: "eager" })] : []));
  }
  for (const update of listeners) update(current, !audio.paused);
}

function progress() {
  const length = Number.isFinite(audio.duration) ? audio.duration : 0;
  seek.max = length || 1;
  seek.value = audio.currentTime;
  seek.setAttribute("aria-valuetext", say("{at} of {all}", { at: clock(audio.currentTime), all: clock(length) }));
  time.textContent = length ? `${clock(audio.currentTime)} / ${clock(length)}` : say("Loading…");
  if (current?.progress) current.progress(length ? audio.currentTime / length : 0);
}
for (const source of [element, deck]) {
  for (const event of ["play", "pause", "loadedmetadata", "sound", "playing"]) source.addEventListener(event, draw);
  for (const event of ["timeupdate", "loadedmetadata", "emptied", "seeked"]) source.addEventListener(event, progress);
  source.addEventListener("error", () => {
    if (!current || source !== audio) return;
    failed = true;
    draw();
  });
  source.addEventListener("ended", () => {
    if (current?.follow && step(1)) load(step(1));
    else draw();
  });
  source.addEventListener("play", () => {
    for (const other of document.querySelectorAll("audio, video")) other.pause();
  });
}

// Media events do not bubble, so listen on the way down. Silent partners of another player are marked.
document.addEventListener(
  "play",
  (event) => {
    if (event.target.dataset.partner) return;
    audio.pause();
    for (const other of document.querySelectorAll("audio, video")) {
      if (other !== event.target && !other.dataset.partner) other.pause();
    }
  },
  true,
);
