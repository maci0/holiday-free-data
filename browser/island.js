import { german, locale, say } from "./language.js";
import { landmarks } from "./shelves.js";
import stock from "./shop/stock.js";
import { byId, create, picture, reduced, url, whenNear } from "./site.js";

// An island to build on, on the game's own tiles. x runs down to the right and y down to the left, both in tiles.
// One tile is 128 × 64 pixels, the size the 2× sprites are cut for.
const size = stock.ground.length;
const above = 60; // room over the topmost tile for tall buildings
const view = { left: 230, top: -40, width: 1420, height: 910 }; // the part of the board that holds the island and its ships
const roadId = 1295; // "zz", so no building can share it
const road = { id: roadId, name: say("Road"), columns: 1, rows: 1 };
const money = (amount) => (german ? `${amount.toLocaleString(locale)} DM` : `£${amount.toLocaleString(locale)}`);

const kinds = new Map([[roadId, road]]);
for (const { id, name } of landmarks) kinds.set(id, { id, name, dept: "Landmarks", art: `browser/previews/landmarks/${id}` });
for (const { id, name, de, dept, price = 0, upkeep = 0, places = 0 } of stock.buildings) {
  kinds.set(id, { id, name: german ? de : name, dept, price, upkeep, places, art: `browser/shop/buildings/${id}` });
}
for (const [id, kind] of kinds) {
  if (kind === road) continue;
  [kind.left, kind.top, kind.columns, kind.rows] = stock.places[id];
  kind.sprite = kind.dept === "Landmarks" ? `${kind.art}@2x.png` : `${kind.art}@2x.webp`;
}

const spot = (x, y) => [(x - y + size) * 64, (x + y) * 32 + above];
const ground = (x, y) => stock.ground[y]?.[x];
const land = (x, y) => "gs".includes(ground(x, y) || "-");
const ways = [[0, 1], [1, 0], [0, -1], [-1, 0]]; // the order of the game's road table
const roadShapes = ["02", "13", "023", "013", "012", "123", "0123", "23", "03", "01", "12"];
const firstSeed = 11; // the island a first visit finds: a tower at the back, an airfield and a harbor
const pick = (list, chance) => list[Math.floor(chance() * list.length)];

// Rows of fleet.webp that each thing brings to the island.
const cars = [7, 8, 7, 11, 12];
const bringsCars = { 10: [17, 18], 26: [12, 11], 27: [9, 10] };
const ships = { 88: 1, 92: 0, 96: 1, 100: 0, 104: 2 };
const planes = { 40: 5, 42: 5, 44: 5, 46: 4, 48: 6, 50: 6 };
function lookOf(row) {
  if (row > 16) return { scale: 0.34, speed: 0.55, lane: 0.3 }; // cyclists
  if (row > 14) return { scale: 0.62, speed: 0.4 }; // windsurfers
  if (row > 6) return { scale: 0.5, speed: 1.1, lane: 0.17 }; // cars
  return { scale: row === 5 ? 0.62 : 0.95, speed: 0.5 }; // the small plane, ships and airliners
}
const sea = [[3.5, 0], [11, 0], [13.7, 2.6], [13.7, 11.6], [11.4, 13.7], [4.6, 13.7], [0.2, 10], [0.2, 3.6]];
const surf = [[0.7, 10.4], [0.2, 8.6], [0.4, 5], [1.4, 2.6], [0.4, 5], [0.2, 8.6]];

const pictures = new Map();
function load(path, done) {
  if (!pictures.has(path)) {
    const image = new Image();
    image.crossOrigin = "anonymous"; // some files come from raw GitHub, and the map has to stay readable to be saved
    image.onload = done;
    image.src = url(path);
    pictures.set(path, image);
  }
  const image = pictures.get(path);
  return image.complete && image.naturalWidth ? image : undefined;
}

// ---------------------------------------------------------------- the plan: what stands where

function readPlan(code) {
  if (!/^(?:[0-9a-z]{4}){0,196}$/.test(code)) return undefined;
  const plan = [];
  for (const [part] of code.matchAll(/.{4}/g)) {
    const kind = kinds.get(Number.parseInt(part.slice(0, 2), 36));
    const x = Number.parseInt(part[2], 36);
    const y = Number.parseInt(part[3], 36);
    if (kind && fits(plan, kind, x, y)) plan.push({ kind, x, y });
  }
  return plan;
}
const writePlan = (plan) => plan.map(({ kind, x, y }) => kind.id.toString(36).padStart(2, "0") + x.toString(36) + y.toString(36)).join("");

const covers = ({ kind, x, y }, column, row) => column >= x && column < x + kind.columns && row >= y && row < y + kind.rows;
const at = (plan, x, y) => plan.find((thing) => covers(thing, x, y));

// A harbor stands on the right-hand shore with its last column in the water. Everything else stands on land.
function fits(plan, kind, x, y) {
  for (let row = y; row < y + kind.rows; row++) {
    for (let column = x; column < x + kind.columns; column++) {
      const wet = kind.dept === "Harbors" && column === x + kind.columns - 1;
      if (!ground(column, row) || land(column, row) === wet || at(plan, column, row)) return false;
    }
  }
  return true;
}

// Of two things that do not share a tile, the one further up the board is drawn first.
const behind = (a, b) => (a.x + a.columns <= b.x || a.y + a.rows <= b.y) && !(b.x + b.columns <= a.x || b.y + b.rows <= a.y);
function inOrder(things) {
  const sorted = [];
  const seen = new Set();
  const visit = (thing) => {
    if (seen.has(thing)) return;
    seen.add(thing);
    for (const other of things) if (other !== thing && behind(other, thing)) visit(other);
    sorted.push(thing);
  };
  for (const thing of things) visit(thing);
  return sorted;
}

// A resort from chance: a ring road with a harbor at its end, then one of each kind of place, then palms.
function invent(chance) {
  const plan = [];
  const whole = (from, to) => from + Math.floor(chance() * (to - from + 1));
  const put = (id, x, y) => fits(plan, kinds.get(id), x, y) && plan.push({ kind: kinds.get(id), x, y });
  const [left, top, right, bottom] = [whole(3, 4), whole(3, 4), whole(8, 9), whole(8, 10)];
  const across = whole(top + 2, bottom - 2);
  for (let x = left; x <= right; x++) for (const y of [top, across, bottom]) put(roadId, x, y);
  for (let y = top; y <= bottom; y++) for (const x of [left, right]) put(roadId, x, y);
  for (let x = right + 1; x <= 10; x++) put(roadId, x, across);
  const byRoad = ({ columns, rows }, x, y) => {
    for (let i = 0; i < columns; i++) if ([y - 1, y + rows].some((row) => at(plan, x + i, row)?.kind === road)) return true;
    for (let i = 0; i < rows; i++) if ([x - 1, x + columns].some((column) => at(plan, column, y + i)?.kind === road)) return true;
    return false;
  };
  const settle = (id, soil = "gs") => {
    const kind = kinds.get(id);
    const free = [];
    for (let y = 0; y < size; y++) {
      for (let x = 0; x < size; x++) if (soil.includes(ground(x, y)) && fits(plan, kind, x, y)) free.push([x, y, byRoad(kind, x, y)]);
    }
    const near = free.filter(([, , close]) => close);
    const place = pick(near.length ? near : free, chance);
    if (place) plan.push({ kind, x: place[0], y: place[1] });
  };
  const harbor = pick([92, 100, 104], chance);
  if (!put(harbor, 11, across)) put(92, 11, across);
  settle(pick([60, 108, 35, 126, 125, 30, 37], chance));
  settle(pick([38, 39, 55, 67], chance));
  if (chance() < 0.6) settle(pick([40, 44], chance));
  for (const group of [[53, 54], [64, 77, 78], [72, 73, 74, 75], [61, 62, 25], [17, 18], [7, 58], [6, 9], [5, 20, 71], [57, 22], [10], [23], [109], [34]]) settle(pick(group, chance), group[0] === 109 || group[0] === 34 ? "s" : "g");
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      if (land(x, y) && !at(plan, x, y) && chance() < 0.5) put(pick(ground(x, y) === "s" ? [12, 12, 24, 0, 3] : [12, 76, 12, 1, 2, 87], chance), x, y);
    }
  }
  return plan;
}

// The same chances for the same number, so the first island everyone sees is the same one.
function dice(seed) {
  let state = seed;
  return () => {
    state = (state + 0x6d2b79f5) | 0;
    let mixed = Math.imul(state ^ (state >>> 15), 1 | state);
    mixed = (mixed + Math.imul(mixed ^ (mixed >>> 7), 61 | mixed)) ^ mixed;
    return ((mixed ^ (mixed >>> 14)) >>> 0) / 4294967296;
  };
}

// ---------------------------------------------------------------- traffic

// Everything that moves follows a list of points and asks for more when it runs out.
function traveller(row, points, more, extra = {}) {
  const [x, y] = points.shift();
  return { row, x, y, points, more, turn: 4, ...lookOf(row), ...extra };
}

function advance(mover, seconds) {
  if (mover.runway) {
    const [start, end] = mover.runway;
    mover.speed = 0.3 + Math.min(2.2, (mover.x - start) * 0.7);
    mover.lift = Math.min(260, Math.max(0, mover.x - end) ** 1.5 * 26);
  }
  let left = mover.speed * seconds;
  for (let hops = 0; left > 0 && hops < 8; hops++) {
    if (!mover.points.length) mover.points.push(...mover.more(mover));
    if (!mover.points.length) return;
    const [x, y] = mover.points[0];
    const far = Math.hypot(x - mover.x, y - mover.y);
    // The fleet's sheet starts with the view from behind to the upper left and turns clockwise.
    if (far > 0.001) mover.turn = (4 + Math.round(Math.atan2(y - mover.y, x - mover.x) / (Math.PI / 4)) + 8) % 8;
    if (far <= left) {
      [mover.x, mover.y] = mover.points.shift();
      left -= far;
    } else {
      mover.x += ((x - mover.x) * left) / far;
      mover.y += ((y - mover.y) * left) / far;
      return;
    }
  }
}

const isRoad = (plan, x, y) => at(plan, x, y)?.kind === road;
const onRoad = ({ x, y, cell }, plan) => isRoad(plan, Math.floor(x), Math.floor(y)) && isRoad(plan, cell.x, cell.y);

// Cars keep to the right. They turn where the lanes meet and go back at a dead end.
function driver(plan, row, { x, y }, chance) {
  const first = ways.findIndex(([dx, dy]) => isRoad(plan, x + dx, y + dy));
  if (first < 0) return undefined;
  const { lane } = lookOf(row);
  const aside = ([dx, dy]) => [-dy * lane, dx * lane];
  const more = (car) => {
    const { cell } = car;
    const from = ways[car.way];
    const back = (car.way + 2) % 4;
    const exits = [0, 1, 2, 3].filter((way) => isRoad(car.plan, cell.x + ways[way][0], cell.y + ways[way][1]));
    if (!exits.length) return [];
    const onward = exits.filter((way) => way !== back);
    car.way = onward.length ? pick(onward, chance) : back;
    const to = ways[car.way];
    const [ax, ay] = aside(from);
    const [bx, by] = aside(to);
    const [mx, my] = [cell.x + 0.5, cell.y + 0.5];
    const points = [];
    if (!onward.length) points.push([mx + ax, my + ay], [mx + bx, my + by]);
    else if (from !== to) points.push([mx + ax + bx, my + ay + by]);
    points.push([mx + to[0] / 2 + bx, my + to[1] / 2 + by]);
    car.cell = { x: cell.x + to[0], y: cell.y + to[1] };
    return points;
  };
  const [dx, dy] = ways[first];
  const [sx, sy] = aside(ways[first]);
  const line = [[x + 0.5 + sx, y + 0.5 + sy], [x + 0.5 + dx / 2 + sx, y + 0.5 + dy / 2 + sy]];
  return traveller(row, line, more, { way: first, cell: { x: x + dx, y: y + dy } });
}

const rounds = (loop, start) => [...loop.slice(start), ...loop.slice(0, start)];

// What the plan brings to the island. Whatever was under way before and still can be stays where it is.
function traffic(plan, before) {
  const chance = dice(plan.length + 7);
  const movers = [];
  const send = (trip, set) => {
    const name = `${trip} ${movers.filter((mover) => mover.trip === trip).length}`;
    const mover = before.find((old) => old.name === name && (!old.cell || onRoad(old, plan))) || set();
    if (mover) movers.push(Object.assign(mover, { trip, name, plan }));
  };
  const streets = plan.filter(({ kind }) => kind === road);
  const rows = cars.slice(0, Math.min(cars.length, Math.ceil(streets.length / 6)));
  let boats = 0;
  let boards = 0;
  for (const { kind, x, y } of plan) {
    if (bringsCars[kind.id] && rows.length < 9) rows.push(...bringsCars[kind.id]);
    if (kind.id in ships && boats < 3) {
      const start = (boats++ * 3 + 1) % sea.length;
      send(`ship ${ships[kind.id]}`, () => traveller(ships[kind.id], rounds(sea, start), () => rounds(sea, start)));
    }
    if ((kind.id === 109 || kind.id === 117) && boards < 4) {
      const start = boards++ % surf.length;
      send("surf", () => traveller(15 + (start % 2), rounds(surf, start), () => rounds(surf, start)));
    }
    if (kind.id === 23) {
      const loop = [[1.5, -1], [2.4, 0.4], [1.5, 2], [-0.5, 2.4], [-1.6, 1], [-0.6, -1]].map(([dx, dy]) => [x + dx, y + dy]);
      send(`pad ${x} ${y}`, () => traveller(13, [...loop], () => [...loop], { speed: 0.9, scale: 0.75, lift: 120 }));
    }
  }
  if (streets.length > 1) {
    for (const [index, row] of rows.entries()) send(`car ${row}`, () => driver(plan, row, streets[Math.floor(((index + 0.5) * streets.length) / rows.length)], chance));
  }
  // A plane takes off from the newest airfield, leaves the picture and some seconds later stands on the runway again.
  const field = plan.findLast(({ kind }) => kind.id in planes);
  if (field) {
    const { kind, x, y } = field;
    const line = y + (kind.rows > 2 ? 0.9 : 0.5);
    const again = (plane) => {
      plane.x = x + 0.5;
      return [[44, line]];
    };
    send(`plane ${kind.id} ${x} ${y}`, () => traveller(planes[kind.id], [[x + 0.5, line], [44, line]], again, { runway: [x + 0.5, x + kind.columns - 0.8], lift: 0 }));
  }
  return movers;
}

// ---------------------------------------------------------------- the room

export function setupIsland() {
  const room = byId("island");
  const stage = byId("island-stage");
  const canvas = byId("island-map");
  const pen = canvas.getContext("2d");
  const status = byId("island-status");
  const strip = byId("island-strip");
  const link = byId("island-permalink");
  const probe = create("canvas", { width: 1, height: 1 }).getContext("2d", { willReadFrequently: true });
  const buttons = new Map();
  const past = [];
  let plan = [];
  let movers = [];
  let hand; // a kind, or "clear"
  let lifted = false; // the hand holds something that stood on the map
  let cursor; // the tile under the pointer or the arrow keys
  let hovered;
  let scale = 1;
  let shift = [0, 0];
  let quiet = false;
  let started = false;
  let onScreen = false;
  let frame = 0;
  let last = 0;
  let busyUntil = 0;
  let painting = ""; // "first" until a stroke of road has laid a tile, then "on"

  const tell = (text) => {
    if (status.textContent !== text) status.textContent = text;
  };
  const play = (file) => {
    if (quiet) return;
    const sound = new Audio(url(`pack/SOUND/${file}.WAV`));
    sound.volume = 0.5;
    sound.play().catch(() => {}); // a browser may keep the page silent
  };
  const spotFor = (kind, [x, y]) => [Math.round(x - kind.columns / 2), Math.round(y - kind.rows / 2)];

  // -------------------------------------------------------------- drawing

  function sprite(brush, thing, alpha = 1, rise = 0) {
    const image = load(thing.kind.sprite, wake);
    if (!image) return;
    const [x, y] = spot(thing.x, thing.y);
    brush.globalAlpha = alpha;
    brush.drawImage(image, x + thing.kind.left, y + thing.kind.top - rise);
    brush.globalAlpha = 1;
  }
  function pave(brush, { x, y }) {
    const image = load("browser/shop/island/roads.webp", wake);
    if (!image) return;
    const joined = ways.map(([dx, dy], index) => (at(plan, x + dx, y + dy)?.kind === road ? index : "")).join("");
    const only = { 0: "02", 1: "13", 2: "02", 3: "13", "": "13" }[joined];
    const [left, top] = spot(x, y);
    brush.drawImage(image, roadShapes.indexOf(only || joined) * 128, ground(x, y) === "s" ? 64 : 0, 128, 64, left - 64, top, 128, 64);
  }
  function vehicle(brush, mover, now) {
    const image = load("browser/shop/fleet.webp", wake);
    if (!image) return;
    const [x, y] = spot(mover.x, mover.y);
    const wide = 160 * mover.scale;
    if (mover.lift) {
      brush.fillStyle = "rgb(5 32 43 / 0.22)";
      brush.beginPath();
      brush.ellipse(x, y, wide * 0.24, wide * 0.1, 0, 0, 7);
      brush.fill();
    }
    const row = mover.row === 13 && Math.floor(now / 70) % 2 ? 14 : mover.row;
    brush.drawImage(image, mover.turn * 160, row * 160, 160, 160, x - wide / 2, y - wide * 0.56 - (mover.lift || 0), wide, wide);
  }
  function outline(brush, { kind, x, y }, color) {
    const corners = [[x, y], [x + kind.columns, y], [x + kind.columns, y + kind.rows], [x, y + kind.rows]].map(([column, row]) => spot(column, row));
    brush.beginPath();
    for (const corner of corners) brush.lineTo(...corner);
    brush.closePath();
    brush.globalAlpha = 0.45;
    brush.fillStyle = color;
    brush.fill();
    brush.globalAlpha = 1;
    brush.lineWidth = 3;
    brush.strokeStyle = "#05202b";
    brush.stroke();
  }

  function paint(brush, now, plain) {
    const image = load("browser/shop/island/ground.webp", wake);
    if (image) brush.drawImage(image, 0, above);
    for (const thing of plan) if (thing.kind === road) pave(brush, thing);
    let ghost;
    if (!plain && cursor) {
      if (hand && hand !== "clear") {
        const [x, y] = spotFor(hand, cursor);
        const free = fits(plan, hand, x, y);
        outline(brush, { kind: hand, x, y }, free ? "#ffbf3c" : "#ff6b4a");
        if (hand !== road) ghost = { kind: hand, x, y, ghost: free ? 0.85 : 0.4 };
      } else if (hovered) outline(brush, hovered, hand === "clear" ? "#ff6b4a" : "#ffbf3c");
      else outline(brush, { kind: road, x: Math.floor(cursor[0]), y: Math.floor(cursor[1]) }, "#ffffff");
    }
    const things = plan.filter(({ kind }) => kind !== road).map((thing) => ({ thing, x: thing.x, y: thing.y, columns: thing.kind.columns, rows: thing.kind.rows }));
    for (const mover of movers) if (!mover.lift) things.push({ mover, x: mover.x - 0.12, y: mover.y - 0.12, columns: 0.24, rows: 0.24 });
    for (const { thing, mover } of inOrder(things)) {
      if (mover) vehicle(brush, mover, now);
      else {
        const age = reduced.matches ? 1 : Math.min(1, (now - (thing.born ?? -1e9)) / 220);
        sprite(brush, thing, 1, (1 - age) ** 2 * 46);
      }
    }
    if (ghost) sprite(brush, ghost, ghost.ghost);
    for (const mover of movers) if (mover.lift) vehicle(brush, mover, now);
  }

  function draw(now) {
    frame = 0;
    const seconds = Math.min(0.1, (now - last) / 1000);
    last = now;
    if (!reduced.matches) for (const mover of movers) advance(mover, seconds);
    const dots = canvas.width / canvas.clientWidth;
    pen.setTransform(1, 0, 0, 1, 0, 0);
    pen.clearRect(0, 0, canvas.width, canvas.height);
    pen.setTransform(scale * dots, 0, 0, scale * dots, shift[0] * dots, shift[1] * dots);
    pen.imageSmoothingQuality = "high";
    paint(pen, now);
    if (onScreen && !document.hidden && ((movers.length && !reduced.matches) || now < busyUntil)) frame = requestAnimationFrame(draw);
  }
  function wake() {
    if (started && !frame) frame = requestAnimationFrame(draw);
  }
  function fit() {
    const { clientWidth: width, clientHeight: height } = canvas;
    if (!width) return;
    const dots = Math.min(2, devicePixelRatio || 1);
    canvas.width = Math.round(width * dots);
    canvas.height = Math.round(height * dots);
    scale = Math.min(width / view.width, height / view.height);
    shift = [(width - view.width * scale) / 2 - view.left * scale, (height - view.height * scale) / 2 - view.top * scale];
    wake();
  }

  // -------------------------------------------------------------- building

  // Only what the visitor builds is kept: neither the first island nor one from a link, nor a building in the hand.
  function settled(sound, keep = true) {
    movers = traffic(plan, movers);
    const code = writePlan(plan);
    if (keep) {
      try {
        localStorage.setItem("holiday-island", code);
      } catch {} // Storage can be off. The link still keeps the island.
      if (new URLSearchParams(location.search).has("island")) history.replaceState(null, "", `${location.pathname}#island`);
    }
    link.href = `?island=${code}`;
    const sum = (name) => plan.reduce((total, { kind }) => total + (kind[name] || 0), 0);
    byId("island-value").textContent = money(sum("price"));
    byId("island-upkeep").textContent = say("{price} a month", { price: money(sum("upkeep")) });
    byId("island-places").textContent = say("{count} places", { count: sum("places").toLocaleString(locale) });
    byId("island-undo").disabled = !past.length;
    busyUntil = performance.now() + 260;
    if (sound) play(sound);
    wake();
  }
  function change(next, sound, keep) {
    past.push(writePlan(plan));
    if (past.length > 200) past.shift();
    plan = next;
    settled(sound, keep);
  }
  function hold(kind, fromMap = false) {
    hand = kind;
    lifted = fromMap;
    for (const [key, button] of buttons) button.setAttribute("aria-pressed", String(key === hand && !lifted));
    canvas.classList.toggle("holding", Boolean(hand));
    if (hand === "clear") tell(say("Pick what should go."));
    else if (hand?.dept === "Harbors") tell(say("{name}: a harbor needs the shore on the right.", { name: hand.name }));
    else tell(hand ? say("{name}: now pick a place.", { name: hand.name }) : say("Pick a building below, or press one on the map to move it."));
    wake();
  }
  function drop() {
    if (lifted) {
      plan = readPlan(past.pop());
      settled(undefined, false);
    }
    hold(undefined);
  }

  // The topmost thing drawn at a point of the board. A tower can be pressed anywhere, not only at its foot.
  function under(px, py, [x, y]) {
    const things = plan.filter(({ kind }) => kind !== road).map((thing) => ({ thing, x: thing.x, y: thing.y, columns: thing.kind.columns, rows: thing.kind.rows }));
    for (const { thing } of inOrder(things).reverse()) {
      const image = load(thing.kind.sprite, wake);
      const [left, top] = spot(thing.x, thing.y);
      const dx = px - left - thing.kind.left;
      const dy = py - top - thing.kind.top;
      if (!image || dx < 0 || dy < 0 || dx >= image.naturalWidth || dy >= image.naturalHeight) continue;
      probe.clearRect(0, 0, 1, 1);
      probe.drawImage(image, -Math.floor(dx), -Math.floor(dy));
      if (probe.getImageData(0, 0, 1, 1).data[3] > 40) return thing;
    }
    return at(plan, Math.floor(x), Math.floor(y));
  }
  // Roads stay where they are. Only the tool that clears away takes them.
  function point(thing) {
    hovered = hand === "clear" || (!hand && thing?.kind !== road) ? thing : undefined;
  }
  function aim(event) {
    const box = canvas.getBoundingClientRect();
    const px = (event.clientX - box.left - shift[0]) / scale;
    const py = (event.clientY - box.top - shift[1]) / scale;
    const a = px / 64 - size;
    const b = (py - above) / 32;
    cursor = [(a + b) / 2, (b - a) / 2];
    point(under(px, py, cursor));
    canvas.classList.toggle("over", Boolean(hovered));
    wake();
  }

  function act() {
    if (!cursor) return;
    if (hand === "clear") {
      if (!hovered) return;
      const gone = hovered;
      hovered = undefined;
      change(plan.filter((thing) => thing !== gone), "ABRIS18B");
      tell(say("{name} is gone.", { name: gone.kind.name }));
      return;
    }
    if (!hand) {
      if (!hovered) return;
      const { kind } = hovered;
      change(plan.filter((thing) => thing !== hovered), "BUTTHI8B", false);
      hovered = undefined;
      hold(kind, true);
      return;
    }
    const [x, y] = spotFor(hand, cursor);
    if (!fits(plan, hand, x, y)) {
      play("BUTTLO8B");
      tell(hand.dept === "Harbors" ? say("{name}: a harbor needs the shore on the right.", { name: hand.name }) : say("{name} does not fit here.", { name: hand.name }));
      return;
    }
    const next = [...plan, { kind: hand, x, y, born: performance.now() }];
    const sound = hand === road ? "STRASB8B" : "KLONGA8B";
    if (lifted || painting === "on") {
      plan = next;
      settled(sound);
    } else {
      change(next, sound);
      if (painting) painting = "on";
    }
    const { name } = hand;
    if (lifted) hold(undefined);
    tell(say("{name} is built.", { name }));
  }

  // A mouse draws a road by dragging, and one undo takes the whole stroke back. A finger scrolls the map instead.
  canvas.addEventListener("pointerdown", (event) => {
    painting = hand === road && event.pointerType !== "touch" && event.button === 0 ? "first" : "";
    if (!painting) return;
    aim(event);
    act();
  });
  canvas.addEventListener("pointermove", (event) => {
    if (event.pointerType === "touch") return;
    const [x, y] = cursor || [];
    aim(event);
    if (!painting || x === undefined) return;
    const end = cursor;
    const steps = Math.ceil(Math.hypot(end[0] - x, end[1] - y) * 4);
    for (let step = 1; step <= steps; step++) {
      cursor = [x + ((end[0] - x) * step) / steps, y + ((end[1] - y) * step) / steps];
      if (fits(plan, road, ...spotFor(road, cursor))) act();
    }
  });
  addEventListener("pointerup", () => {
    if (painting) setTimeout(() => { painting = ""; }); // after the click that ends the stroke
  });
  canvas.addEventListener("pointerleave", () => {
    cursor = hovered = undefined;
    wake();
  });
  canvas.addEventListener("click", (event) => {
    if (painting) return;
    aim(event);
    act();
    if (event.pointerType === "touch") cursor = hovered = undefined;
  });
  canvas.addEventListener("keydown", (event) => {
    const step = { ArrowRight: [1, 0], ArrowLeft: [-1, 0], ArrowDown: [0, 1], ArrowUp: [0, -1] }[event.key];
    if ((event.ctrlKey || event.metaKey) && event.key === "z") {
      undo();
      event.preventDefault();
    }
    if (event.ctrlKey || event.metaKey || event.altKey) return;
    if (step) {
      const [x, y] = cursor || [size / 2, size / 2];
      cursor = [x + step[0], y + step[1]].map((value) => Math.max(0.5, Math.min(size - 0.5, Math.floor(value) + 0.5)));
      const thing = at(plan, ...cursor.map(Math.floor));
      point(thing);
      if (hand && hand !== "clear") tell(fits(plan, hand, ...spotFor(hand, cursor)) ? say("{name} fits here.", { name: hand.name }) : say("{name} does not fit here.", { name: hand.name }));
      else tell(thing?.kind.name || (land(...cursor.map(Math.floor)) ? say("Free land") : say("Water")));
      wake();
    } else if (event.key === "Enter" || event.key === " ") act();
    else if (event.key === "Escape" && hand) drop();
    else return;
    event.preventDefault();
  });

  // -------------------------------------------------------------- tray

  const tool = (key, id) => {
    const button = byId(id);
    button.setAttribute("aria-pressed", "false");
    button.onclick = () => (hand === key ? drop() : take(key));
    buttons.set(key, button);
  };
  const take = (key) => {
    if (lifted) drop();
    hold(key);
  };
  tool(road, "island-road");
  tool("clear", "island-clear");
  function undo() {
    if (lifted) drop();
    else if (past.length) {
      plan = readPlan(past.pop());
      settled("CLICLA8B");
    }
  }
  byId("island-undo").onclick = undo;
  const refill = (next) => {
    if (lifted) drop();
    hold(undefined);
    change(next, "KLONGA8B");
  };
  byId("island-fill").onclick = () => refill(invent(Math.random));
  byId("island-empty").onclick = () => refill([]);
  byId("island-mute").onclick = ({ currentTarget }) => {
    quiet = !quiet;
    currentTarget.setAttribute("aria-pressed", String(quiet));
  };

  const jump = byId("island-jump");
  for (const dept of new Set([...kinds.values()].map((kind) => kind.dept).filter(Boolean))) {
    const list = create("ul");
    for (const kind of kinds.values()) {
      if (kind.dept !== dept) continue;
      const image = dept === "Landmarks" ? picture(`${kind.art}.png`, 96, 112) : picture(`${kind.art}-s.webp`, 112, 88);
      const button = create("button", { type: "button", aria: { pressed: "false" } }, image, create("span", { textContent: kind.name }));
      button.onclick = () => (hand === kind && !lifted ? drop() : take(kind));
      buttons.set(kind, button);
      list.append(create("li", {}, button));
    }
    strip.append(create("section", {}, create("h4", { textContent: say(dept) }), list));
    jump.add(new Option(say(dept), String(jump.length)));
  }
  jump.onchange = () => {
    const section = strip.children[Number(jump.value)];
    strip.scrollTo({ left: section.offsetLeft - strip.offsetLeft, behavior: reduced.matches ? "auto" : "smooth" });
  };
  const steps = [[byId("island-back"), -1], [byId("island-on"), 1]];
  const mark = () => {
    steps[0][0].disabled = strip.scrollLeft < 4;
    steps[1][0].disabled = strip.scrollLeft > strip.scrollWidth - strip.clientWidth - 4;
    const first = [...strip.children].findLastIndex((section) => section.offsetLeft - strip.offsetLeft <= strip.scrollLeft + 60);
    jump.value = String(Math.max(0, first));
  };
  for (const [button, way] of steps) button.onclick = () => strip.scrollBy({ left: way * strip.clientWidth * 0.8, behavior: reduced.matches ? "auto" : "smooth" });
  strip.addEventListener("scroll", mark, { passive: true });
  new ResizeObserver(mark).observe(strip);

  // The map on a postcard, without the hand.
  byId("island-save").onclick = async () => {
    const card = create("canvas", { width: 1800, height: 1240 });
    const brush = card.getContext("2d");
    await Promise.all([...plan.map(({ kind }) => kind.sprite).filter(Boolean), "browser/shop/island/ground.webp"].map((path) => pictures.get(path)?.decode().catch(() => {})));
    brush.fillStyle = "#fff";
    brush.fillRect(0, 0, 1800, 1240);
    brush.fillStyle = "#12b5b0";
    brush.fillRect(36, 36, 1728, 1052);
    brush.save();
    brush.beginPath();
    brush.rect(36, 36, 1728, 1052);
    brush.clip();
    brush.setTransform(1.15, 0, 0, 1.15, 900 - (view.left + view.width / 2) * 1.15, 70);
    paint(brush, performance.now(), true);
    brush.restore();
    brush.fillStyle = "#05202b";
    brush.font = `800 92px "Barlow Condensed", sans-serif`;
    brush.fillText("Holiday Island", 44, 1194);
    brush.font = `600 44px "Barlow Condensed", sans-serif`;
    brush.textAlign = "right";
    brush.fillText(`${byId("island-value").textContent}, ${byId("island-places").textContent}`, 1756, 1190);
    card.toBlob((blob) => {
      if (!blob) return;
      const file = create("a", { href: URL.createObjectURL(blob), download: "holiday-island.png" });
      file.click();
      setTimeout(() => URL.revokeObjectURL(file.href), 10_000);
      tell(say("Your island is saved as holiday-island.png."));
    }, "image/png");
  };

  // -------------------------------------------------------------- opening

  let saved;
  try {
    saved = localStorage.getItem("holiday-island");
  } catch {} // Storage can be off.
  plan = readPlan(saved ?? "") || [];
  if (saved === null || saved === undefined) plan = invent(dice(firstSeed));
  hold(undefined);
  settled(undefined, false);

  function start() {
    if (started) return;
    started = true;
    room.classList.add("near");
    new ResizeObserver(fit).observe(canvas);
    new IntersectionObserver(([entry]) => {
      onScreen = entry.isIntersecting;
      last = performance.now();
      if (onScreen) wake();
    }).observe(canvas);
    document.addEventListener("visibilitychange", () => {
      last = performance.now();
      wake();
    });
    stage.scrollLeft = (stage.scrollWidth - stage.clientWidth) / 2;
  }
  whenNear(room, start);

  const show = () => {
    start();
    room.scrollIntoView({ block: "start" });
  };
  return {
    // Take a building from the catalogue to the map.
    build(id) {
      const kind = kinds.get(id);
      take(kind);
      const button = buttons.get(kind);
      strip.scrollLeft = button.offsetLeft - strip.offsetLeft - strip.clientWidth / 2 + button.offsetWidth / 2;
      show();
      canvas.focus({ preventScroll: true });
    },
    // Someone's island from a link. Undo brings the visitor's own back.
    open(code) {
      const next = readPlan(code);
      if (!next) return false;
      if (code !== writePlan(plan)) change(next, undefined, false);
      show();
      return true;
    },
  };
}
