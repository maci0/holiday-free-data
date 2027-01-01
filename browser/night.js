// The building catalogue by day and after dark.
import { locale, say } from "./language.js";
import scenes from "./shop/night.js";
import { choices, create, icon, url } from "./site.js";

const now = new Date();
let dark = now.getHours() >= 19 || now.getHours() < 6;
let still = false;

// The game draws a frame every 100 ms. Lights that fill much of a picture run slower here, so they never flash three times a second.
const paces = { 20: 200, 39: 200, 72: 220, 73: 140, 74: 500 };

const file = (building, part, small) => url(`browser/shop/buildings/${building.id}${part}${small ? "-s" : ""}.webp`);

function moving(building, time, small) {
  const show = scenes[building.id][time];
  if (!show) return;
  const strip = create("img", { loading: "lazy", decoding: "async", alt: "", src: file(building, `-live${time === "night" ? "-night" : ""}`, small) });
  const frame = create("span", { className: "live" }, strip);
  ["left", "top", "width", "height"].forEach((side, index) => {
    frame.style[side] = `${show.box[index]}%`;
  });
  frame.style.setProperty("--frames", show.frames);
  frame.style.setProperty("--pace", `${paces[building.id] || 100}ms`);
  return frame;
}

// The night picture covers the day picture once it has loaded. The small pictures only move at night.
export function view(building, alt, small = false) {
  const day = create("img", { loading: "lazy", decoding: "async", alt, src: file(building, "", small) });
  const box = create("span", { className: "view" }, day, !small && moving(building, "day"));
  const [width, height] = scenes[building.id].size;
  box.style.setProperty("--ratio", width / height);
  let lit;
  box.light = () => {
    if (!dark || lit) return;
    const picture = create("img", { loading: "lazy", decoding: "async", alt: "" });
    lit = create("span", { className: "by-night" }, picture, moving(building, "night", small));
    // The lamps come on one building after another.
    if (small) lit.style.setProperty("--wait", `${Math.round(Math.random() * 900)}ms`);
    picture.onload = () => lit.classList.add("lit");
    picture.src = file(building, "-night", small);
    box.append(lit);
  };
  box.light();
  return box;
}

export function setupHours(room, controls) {
  const note = create("p", {
    className: "small",
    textContent: dark ? say("It is {time} where you are, so the lights are on.", { time: now.toLocaleTimeString(locale, { hour: "2-digit", minute: "2-digit" }) }) : "",
  });
  const show = () => {
    room.classList.toggle("dark", dark);
    for (const box of room.querySelectorAll(".view")) box.light();
  };
  const times = choices([["day", say("Day")], ["night", say("Night")]], dark ? "night" : "day", (time) => {
    dark = time === "night";
    note.textContent = "";
    show();
  }, say("Time of day"));
  ["sun", "moon"].forEach((name, index) => {
    times.children[index].prepend(icon(name));
  });
  const pause = create("button", { type: "button", className: "hold" });
  const hold = () => {
    room.classList.toggle("still", still);
    pause.replaceChildren(icon(still ? "play" : "pause"));
    pause.setAttribute("aria-label", say(still ? "Start the movement" : "Stop the movement"));
  };
  pause.onclick = () => {
    still = !still;
    hold();
  };
  hold();
  show();
  controls.append(create("div", {}, times, pause), note);
}
