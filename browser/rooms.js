import { deck } from "./deck.js";
import { german, locale, say } from "./language.js";
import { setupHours, view } from "./night.js";
import { isCurrent, isFailed, isPlaying, onTrack, playTrack } from "./player.js";
import { effectGroups, filmFiles, filmNames, filmSubjects, fleet, landmarks, records, resortTour, scenes, sheets, sounds, swatches } from "./shelves.js";
import stock from "./shop/stock.js";
import { byId, choices, clock, create, icon, leave, loadSpeech, picture, reduced, url, visit, whenNear } from "./site.js";
import { openViewer } from "./viewer.js";

// The German edition counts the same prices in marks.
const money = (amount) => (german ? `${amount.toLocaleString(locale)} DM` : `£${amount.toLocaleString(locale)}`);
const nameOf = (building) => (german ? building.de : building.name);

// ---------------------------------------------------------------- the letters

export const paintings = stock.postcards.map(({ art, title, goal, de }) => ({
  title: say(title),
  note: goal && `${say("Challenge")}${german ? ` (${title})` : de ? ` (${de})` : ""}: ${say(goal)}`,
  address: { postcard: art },
  links: [[say("Original, lossless"), `art/${art}.webp`]],
  views: [{ src: `browser/shop/cards/${art}.webp`, thumb: `browser/shop/cards/${art}-s.webp`, width: 1448, height: 1086 }],
}));
paintings.at(-1).note = say("A bay below the hills");

export function openPostcard(art) {
  const index = stock.postcards.findIndex((card) => card.art === art);
  if (index < 0) return false;
  openViewer(paintings, index);
  return true;
}

export function setupLetters() {
  const stack = create("span", { className: "draw-stack", aria: { hidden: true } });
  const draw = create("button", { type: "button", className: "draw-card", aria: { haspopup: "dialog" } },
    stack, say("Draw a postcard"));
  let remaining = [];
  let last;
  function shuffle() {
    remaining = [...paintings];
    for (let i = remaining.length - 1; i > 0; i--) {
      const j = Math.floor(Math.random() * (i + 1));
      [remaining[i], remaining[j]] = [remaining[j], remaining[i]];
    }
    if (remaining.at(-1) === last) remaining.reverse();
  }
  function deal() {
    if (!remaining.length) shuffle();
    stack.replaceChildren(...remaining.slice(-3).map((card) => picture(card.views[0].thumb, 64, 48)));
  }
  deal();
  draw.addEventListener("click", () => {
    last = remaining.pop();
    openPostcard(last.address.postcard);
    deal();
  });
  document.querySelector(".front-actions").append(draw);

  const view = document.querySelector(".front-view");
  const tag = byId("front-tag");
  const rest = tag.textContent;
  let wanted;
  const show = async (art) => {
    wanted = art;
    const card = stock.postcards.find((postcard) => postcard.art === art);
    tag.textContent = say("{title}. Press to open the painting", { title: say(card.title) });
    const image = create("img", { src: url(`browser/shop/cards/${art}.webp`), alt: "" });
    try {
      await image.decode();
    } catch {
      return;
    }
    if (wanted !== art) return;
    view.replaceChildren(image);
    view.classList.add("on");
  };
  const hide = () => {
    wanted = undefined;
    tag.textContent = rest;
    view.classList.remove("on");
  };
  let timer;
  const letters = [...document.querySelectorAll(".letters-front a")];
  for (const letter of letters) {
    letter.addEventListener("pointerenter", (event) => {
      if (event.pointerType !== "mouse") return;
      clearTimeout(timer);
      timer = setTimeout(show, 90, letter.dataset.art);
    });
    letter.addEventListener("focus", () => letter.matches(":focus-visible") && show(letter.dataset.art));
    letter.addEventListener("blur", hide);
  }
  document.querySelector(".letters-front").addEventListener("pointerleave", () => {
    clearTimeout(timer);
    hide();
  });
}

// ---------------------------------------------------------------- landmarks

export function setupLandmarks() {
  byId("postcards").append(
    ...landmarks.map(({ id, name, picture: file }) =>
      create(
        "li",
        {},
        create(
          "a",
          { className: "postcard", href: `?landmark=${id}` },
          picture(`browser/shop/landmarks/${file}-s.webp`, 595, 600, "", {
            sizes: "(max-width: 1100px) 34vw, 18vw",
            srcset: `${url(`browser/shop/landmarks/${file}-s.webp`)} 357w, ${url(`browser/shop/landmarks/${file}.webp`)} 595w`,
          }),
          create("span", { className: "postcard-name", textContent: name }),
        ),
      ),
    ),
  );

  const dialog = byId("landmark-detail");
  const viewport = byId("landmark-viewport");
  const zoom = byId("landmark-zoom");
  const picker = byId("landmark-picker");
  let index = 0;

  const buttons = landmarks.map(({ id, name }, number) => {
    const button = create("button", { type: "button", aria: { label: name } }, picture(`browser/previews/landmarks/${id}.png`, 96, 112));
    button.onclick = () => select(number);
    picker.append(create("li", {}, button));
    return button;
  });

  const triptychLink = create("a", { target: "_blank", rel: "noopener", textContent: say("All three in one sheet") });
  const permalink = create("a", { id: "landmark-permalink", textContent: say("Link to this landmark") });
  byId("landmark-links").append(triptychLink, permalink);

  function fit(full) {
    if (full) viewport.tabIndex = 0;
    else viewport.removeAttribute("tabindex");
    zoom.setAttribute("aria-pressed", String(full));
    zoom.textContent = say(full ? "Fit the frame" : "Actual pixels");
    viewport.classList.toggle("full", full);
    viewport.scrollTo((viewport.scrollWidth - viewport.clientWidth) / 2, (viewport.scrollHeight - viewport.clientHeight) / 2);
  }

  function select(next) {
    index = (next + landmarks.length) % landmarks.length;
    const { id, name, picture: file, triptych } = landmarks[index];
    byId("landmark-name").textContent = name;
    buttons.forEach((button, number) => {
      if (number === index) button.setAttribute("aria-current", "true");
      else button.removeAttribute("aria-current");
    });
    if (picker.scrollWidth > picker.clientWidth) buttons[index].scrollIntoView({ block: "nearest", inline: "nearest" });
    const path = `browser/shop/landmarks/${id}.webp`;
    const model = create("img", { width: 1536, height: 1792, alt: say("3D model of {name}", { name }), src: url(path) });
    model.style.backgroundImage = `url("${url(`browser/previews/landmarks/${id}@2x.png`)}")`;
    model.onload = () => model.style.removeProperty("background-image");
    model.onerror = () => viewport.replaceChildren(create("p", { className: "problem", textContent: say("The render did not load.") }));
    viewport.replaceChildren(model);
    fit(viewport.classList.contains("full"));
    const native = byId("landmark-native");
    const double = byId("landmark-hd");
    native.src = url(`browser/previews/landmarks/${id}.png`);
    double.src = url(`browser/previews/landmarks/${id}@2x.png`);
    native.alt = say("{name}, native sprite", { name });
    double.alt = say("{name}, 2× sprite", { name });
    const steps = [["v", say("Up for auction")], ["n", say("Under construction")], ["", say("Open|a landmark")]].map(([suffix, step]) => ({
      title: `${name}: ${german ? step : step.toLowerCase()}`,
      views: [{ src: `art/illustration-${file}${suffix}.webp`, thumb: `browser/shop/landmarks/${file}${suffix}.webp` }],
      label: step,
      links: [[say("The game picture"), `?asset=${file.toUpperCase()}${suffix.toUpperCase()}.BMP`]],
    }));
    byId("landmark-paintings").replaceChildren(
      ...steps.map((step, number) => {
        const button = create("button", { type: "button" }, picture(step.views[0].thumb, 200, 202), create("span", { textContent: step.label }));
        button.onclick = () => openViewer(steps, number, "#landmarks");
        return create("li", {}, button);
      }),
    );
    triptychLink.href = url(`art/${triptych}.webp`);
    permalink.href = `?landmark=${id}`;
    visit({ landmark: id });
  }

  function open(id) {
    const number = landmarks.findIndex((landmark) => String(landmark.id) === String(id));
    if (number < 0) return false;
    if (!dialog.open) dialog.showModal();
    select(number);
    return true;
  }

  byId("landmark-back").onclick = () => select(index - 1);
  byId("landmark-on").onclick = () => select(index + 1);
  zoom.onclick = () => fit(!viewport.classList.contains("full"));
  dialog.addEventListener("keydown", (event) => {
    const by = { ArrowLeft: -1, ArrowRight: 1 }[event.key];
    if (!by || event.altKey || event.ctrlKey || event.metaKey) return;
    if (viewport.classList.contains("full") && document.activeElement === viewport) return;
    event.preventDefault();
    select(index + by);
  });
  dialog.addEventListener("close", () => {
    fit(false);
    leave("#landmarks");
  });
  return open;
}

// ---------------------------------------------------------------- building catalogue

export function setupBuildings(build) {
  // Rentals and utilities have three entries each and share a row.
  const order = [...new Set(stock.buildings.map(({ dept }) => dept))].filter((dept) => dept !== "Utilities");
  order.splice(order.indexOf("Rentals") + 1, 0, "Utilities");
  const buildings = [...stock.buildings].sort((a, b) => order.indexOf(a.dept) - order.indexOf(b.dept));
  const plate = byId("plate");
  const shelf = byId("shelf");
  const tiles = new Map();
  let department = "";
  let current;

  const visible = () => buildings.filter((building) => !department || building.dept === department);

  function fill() {
    shelf.replaceChildren();
    shelf.classList.toggle("one", Boolean(department));
    tiles.clear();
    for (const name of department ? [department] : order) {
      const list = create("ul");
      for (const building of buildings.filter((entry) => entry.dept === name)) {
        const button = create(
          "button",
          { type: "button" },
          create("span", { className: "view-room" }, view(building, "", true)),
          create("span", { textContent: nameOf(building) }),
        );
        button.onclick = () => select(building, true);
        tiles.set(building.id, button);
        list.append(create("li", {}, button));
      }
      shelf.append(create("section", { className: list.children.length < 4 ? "few" : "" }, create("h3", { textContent: say(name) }), list));
    }
    mark();
  }

  function mark() {
    for (const [id, tile] of tiles) {
      if (id === current?.id) tile.setAttribute("aria-current", "true");
      else tile.removeAttribute("aria-current");
    }
  }

  // The footprint, drawn in the game's own projection.
  function footprint([width, height]) {
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    const size = 9;
    svg.setAttribute("viewBox", `${-height * size - 1} -1 ${(width + height) * size + 2} ${((width + height) * size) / 2 + 2}`);
    svg.setAttribute("aria-hidden", "true");
    svg.classList.add("footprint");
    svg.style.width = `${(width + height) * size + 2}px`;
    for (let row = 0; row < height; row++) {
      for (let column = 0; column < width; column++) {
        const x = (column - row) * size;
        const y = ((column + row) * size) / 2;
        const tile = document.createElementNS(svg.namespaceURI, "path");
        tile.setAttribute("d", `M${x} ${y}l${size} ${size / 2}l${-size} ${size / 2}l${-size} ${-size / 2}z`);
        svg.append(tile);
      }
    }
    return svg;
  }

  let mode = "render";
  function drawing(building) {
    const box = create("div", { className: `drawing ${mode}` });
    if (mode === "render") {
      const model = view(building, say("{name}, 3D render", { name: nameOf(building) }));
      model.firstChild.onerror = () => box.replaceChildren(create("p", { className: "problem", textContent: say("The render did not load.") }));
      box.append(model);
      return box;
    }
    const native = create("img", { alt: say("{name}, native sprite", { name: nameOf(building) }), src: url(`browser/shop/buildings/${building.id}@1x.webp`) });
    const double = create("img", { alt: say("{name}, 2× sprite", { name: nameOf(building) }), src: url(`browser/shop/buildings/${building.id}@2x.webp`) });
    const pair = create("div", { className: "pair" }, double, native);
    const slider = create("input", { type: "range", min: 0, max: 100, value: 50, aria: { label: say("Slide between the native sprite and the 2× sprite") } });
    slider.oninput = () => pair.style.setProperty("--cut", `${slider.value}%`);
    native.onload = () => {
      const room = Math.min((plate.clientWidth - 48) / native.naturalWidth, 380 / native.naturalHeight);
      const scale = Math.max(1, Math.min(8, Math.floor(room)));
      pair.style.width = `${native.naturalWidth * scale}px`;
      pair.style.height = `${native.naturalHeight * scale}px`;
      pair.dataset.size = `${native.naturalWidth} × ${native.naturalHeight}`;
    };
    box.append(
      pair,
      create("div", { className: "wipe" }, create("span", { textContent: say("Native") }), slider, create("span", { textContent: "2×" })),
    );
    return box;
  }

  function select(building, chosen = false) {
    current = building;
    mark();
    const facts = [
      [say("Ground"), say(building.tiles[0] * building.tiles[1] === 1 ? "{size} tile" : "{size} tiles", { size: building.tiles.join(" × ") })],
      building.price && [say("Price"), money(building.price)],
      building.upkeep && [say("Upkeep"), say("{price} a month", { price: money(building.upkeep) })],
      building.places && [say("Capacity"), say("{count} places", { count: building.places.toLocaleString(locale) })],
    ].filter(Boolean);
    const list = visible();
    const place = list.indexOf(building);
    const step = (by, text, label) => {
      const button = create("button", { type: "button", textContent: text, aria: { label } });
      button.onclick = () => {
        select(list[(place + by + list.length) % list.length], true);
        plate.querySelector(`[aria-label="${label}"]`).focus({ preventScroll: true });
      };
      return button;
    };
    const holder = create("div", { className: "drawing-room" }, drawing(building));
    plate.replaceChildren(
      create(
        "div",
        { className: "plate-top" },
        choices([["render", say("3D render")], ["sprites", say("Native and 2×")]], mode, (value) => {
          mode = value;
          holder.replaceChildren(drawing(building));
        }, say("Picture")),
        create("div", { className: "plate-steps" }, step(-1, "←", say("Previous building")), step(1, "→", say("Next building"))),
      ),
      holder,
      create(
        "div",
        { className: "plate-text" },
        create("h3", { textContent: nameOf(building) }),
        create("p", { className: "other-name", lang: german ? "en" : "de", textContent: german ? building.name : building.de }),
        create("dl", {}, ...facts.map(([name, value]) => create("div", {}, create("dt", { textContent: name }), create("dd", { textContent: value }, ...(name === say("Ground") ? [footprint(building.tiles)] : []))))),
        building.news && create("p", { className: "small", textContent: say("Joins the menu when the news announces it.") }),
        building.dept === "Events" && create("p", { className: "small", textContent: say("Comes to the island with a sponsored event.") }),
        create("button", { type: "button", className: "button", textContent: say("Build it on your island"), onclick: () => build(building.id) }),
      ),
    );
    if (!chosen) return;
    history.replaceState(null, "", `?building=${building.id}`);
    const box = plate.getBoundingClientRect();
    if (box.top < 0 || box.top > innerHeight * 0.6) plate.scrollIntoView({ block: "start", behavior: reduced.matches ? "auto" : "smooth" });
  }

  byId("departments").append(
    choices([["", say("Everything")], ...order.map((name) => [name, say(name)])], "", (value) => {
      department = value;
      fill();
      if (department) select(visible()[0]);
    }, say("Department")),
  );
  shelf.addEventListener("keydown", (event) => {
    const by = { ArrowLeft: -1, ArrowRight: 1 }[event.key];
    const list = visible();
    const at = list.findIndex((building) => tiles.get(building.id) === event.target.closest("button"));
    if (!by || at < 0) return;
    event.preventDefault();
    const next = list[(at + by + list.length) % list.length];
    tiles.get(next.id).focus();
    select(next);
  });
  setupHours(byId("buildings"), byId("hours"));
  fill();
  select(buildings.find((building) => building.id === 55));

  return (id) => {
    const building = buildings.find((entry) => String(entry.id) === String(id));
    if (!building) return false;
    if (department) {
      department = "";
      byId("departments").querySelector(".choices").select("");
      fill();
    }
    select(building, true);
    byId("buildings").scrollIntoView({ block: "start" });
    return true;
  };
}

// ---------------------------------------------------------------- films

const filmStill = { titel: "pilot", sunflow: "sunset", "sunflow-en": "eclipse" };

export function setupFilms() {
  const screen = byId("screen");
  const programme = byId("programme");
  const entries = [];
  for (const [part, names] of Object.entries(filmSubjects)) {
    const list = create("ol");
    for (const [name, title] of Object.entries(names)) {
      const versions = name === "sunflow" ? [["de", say("German")], ["en", say("English")]] : [[stock.films[`de/${name}`] ? "de" : "en", ""]];
      for (const [folder, edition] of versions) {
        const entry = { name, folder, edition, title: edition ? `${title}, ${edition}` : title, seconds: stock.films[`${folder}/${name}`] };
        const button = create(
          "button",
          { type: "button" },
          create("span", { textContent: entry.title }),
          create("span", { className: "leader", aria: { hidden: "true" } }),
          create("time", { textContent: clock(entry.seconds) }),
        );
        button.onclick = () => show(entry, true);
        entry.button = button;
        entries.push(entry);
        list.append(create("li", {}, button));
      }
    }
    programme.append(create("section", {}, create("h3", { textContent: part }), list));
  }

  const files = Object.fromEntries(Object.entries(filmFiles).map(([name, file]) => [name, file.replace(/\.avi$/i, "")]));
  let sharp = innerWidth >= 800 && !navigator.connection?.saveData;
  let stop = () => {};

  function show(entry, start) {
    stop();
    const { name, folder, title, seconds } = entry;
    for (const other of entries) {
      if (other === entry) other.button.setAttribute("aria-current", "true");
      else other.button.removeAttribute("aria-current");
    }
    const hasMaster = !["titel", "sunflow"].includes(name);
    const still = filmStill[folder === "en" && name === "sunflow" ? "sunflow-en" : name] || name;
    const useMaster = hasMaster && sharp;
    const game = url(`browser/previews/${folder}/FILMHI/${files[name]}.webm`);
    const video = create("video", {
      poster: url(`browser/shop/films/${still}.webp`), preload: "none", playsInline: true, width: 960, height: 720,
      src: useMaster ? url(`art/cinema/${name}.webm`) : game, muted: useMaster, aria: { label: title },
    });
    // The large picture is silent. Its sound comes from the game's version and follows it.
    const sound = useMaster ? create("audio", { src: game, preload: "none", data: { partner: "yes" } }) : video;
    const align = () => {
      if (sound !== video && Math.abs(sound.currentTime - video.currentTime) > 0.12) sound.currentTime = Math.min(video.currentTime, sound.duration || video.currentTime);
    };
    if (sound !== video) {
      video.addEventListener("playing", () => {
        align();
        sound.play().catch(() => {});
      });
      for (const event of ["pause", "waiting", "seeking"]) video.addEventListener(event, () => sound.pause());
      video.addEventListener("seeked", () => {
        align();
        if (!video.paused) sound.play().catch(() => {});
      });
      video.addEventListener("timeupdate", () => !video.paused && align());
    }

    const status = create("p", { className: "screen-status", role: "status" });
    const cover = create("button", { type: "button", className: "screen-play", aria: { label: say("Play {title}", { title }) } }, icon("play"));
    const toggle = create("button", { type: "button", aria: { label: say("Play") } }, icon("play"));
    const seek = create("input", { type: "range", min: 0, max: seconds, step: "any", value: 0, aria: { label: say("Position") } });
    const time = create("span", { className: "player-time", textContent: `0:00 / ${clock(seconds)}` });
    const mute = create("button", { type: "button", textContent: say("Mute"), aria: { pressed: "false" } });
    const large = create("button", { type: "button", textContent: say("Full screen") });
    const play = () => {
      status.textContent = say("Loading…");
      if (sound !== video) sound.load();
      video.play().catch((error) => {
        if (error.name !== "AbortError") status.textContent = say("This film did not load.");
      });
    };
    const flip = () => (video.paused ? play() : video.pause());
    cover.onclick = toggle.onclick = video.onclick = flip;
    const state = () => {
      cover.hidden = !video.paused || video.currentTime > 0;
      toggle.setAttribute("aria-label", say(video.paused ? "Play" : "Pause"));
      toggle.replaceChildren(icon(video.paused ? "play" : "pause"));
    };
    video.addEventListener("play", state);
    video.addEventListener("pause", state);
    video.addEventListener("playing", () => {
      status.textContent = "";
    });
    video.addEventListener("waiting", () => {
      status.textContent = say("Loading…");
    });
    video.addEventListener("error", () => {
      if (video.isConnected && video.getAttribute("src")) status.textContent = say("This film did not load.");
    });
    video.addEventListener("timeupdate", () => {
      const length = Number.isFinite(video.duration) ? video.duration : seconds;
      seek.max = length;
      seek.value = video.currentTime;
      time.textContent = `${clock(video.currentTime)} / ${clock(length)}`;
      seek.setAttribute("aria-valuetext", time.textContent);
    });
    seek.oninput = () => {
      if (video.readyState) video.currentTime = Number(seek.value);
    };
    mute.onclick = () => {
      sound.muted = !sound.muted;
      mute.setAttribute("aria-pressed", String(sound.muted));
    };
    const frame = create("div", { className: "screen-frame" }, video, cover, status);
    large.onclick = () => (document.fullscreenElement ? document.exitFullscreen() : frame.requestFullscreen?.());
    frame.ondblclick = large.onclick;

    const more = create("a", {
      href: `?${new URLSearchParams({ asset: filmFiles[name], edition: folder === "en" ? "English" : name in { titel: 1, sunflow: 1 } ? "German" : "Shared", bank: "FILMHI" })}`,
      textContent: hasMaster ? say("Compare with the game version") : say("Shot list and stills"),
    });
    screen.replaceChildren(
      frame,
      ...(sound === video ? [] : [sound]),
      create("div", { className: "screen-keys" }, toggle, seek, time, mute, large),
      create(
        "div",
        { className: "screen-text" },
        create("h3", { textContent: title }),
        hasMaster &&
          choices([[true, say("Large picture")], [false, say("As in the game")]], sharp, (value) => {
            const at = video.currentTime;
            const playing = !video.paused;
            sharp = value;
            show(entry, playing);
            const next = screen.querySelector("video");
            if (at) next.addEventListener("loadedmetadata", () => { next.currentTime = at; }, { once: true });
          }, say("Picture size")),
        create("p", { className: "small", textContent: hasMaster ? (useMaster ? `1152 × 864, ${stock.megabytes[name]} MB` : say("The game’s own size")) : say("The game’s own size") }),
        create("p", { className: "links" }, more, hasMaster && create("a", { href: url(`art/cinema/${name}.webp`), target: "_blank", rel: "noopener", textContent: say("Still at 2304 × 1728") })),
      ),
    );
    stop = () => {
      for (const media of new Set([video, sound])) {
        media.pause();
        media.removeAttribute("src");
        media.load();
      }
    };
    if (start) {
      play();
      const box = screen.getBoundingClientRect();
      if (box.top < 0 || box.bottom > innerHeight + 200) screen.scrollIntoView({ block: "start", behavior: reduced.matches ? "auto" : "smooth" });
    }
  }
  return () => show(entries.find((entry) => entry.name === "abprwund"));
}

export function setupTour() {
  const dialog = byId("tour-detail");
  const video = byId("tour-video");
  const still = create("a", { target: "_blank", rel: "noopener", textContent: say("Open HD still") });
  byId("tour-links").append(still);
  let current;
  function open(shot) {
    if (!Object.hasOwn(resortTour, shot)) return false;
    current = shot;
    const title = resortTour[shot];
    byId("tour-shot-title").textContent = title;
    video.setAttribute("aria-label", title);
    video.poster = url(`browser/shop/films/${shot}.webp`);
    video.src = url(`art/cinema/${shot}.webm`);
    still.href = url(`art/cinema/${shot}.webp`);
    if (!dialog.open) dialog.showModal();
    visit({ tour: shot });
    return true;
  }
  byId("tour-gallery").append(
    ...Object.entries(resortTour).map(([shot, title]) => {
      const card = create("a", { href: `?tour=${shot}` }, picture(`browser/previews/cinema/${shot}.webp`, 320, 240), create("span", { textContent: title }));
      return create("li", {}, card);
    }),
  );
  const shots = Object.keys(resortTour);
  const step = (by) => open(shots[(shots.indexOf(current) + by + shots.length) % shots.length]);
  byId("tour-back").onclick = () => step(-1);
  byId("tour-on").onclick = () => step(1);
  dialog.addEventListener("keydown", (event) => {
    const by = { ArrowLeft: -1, ArrowRight: 1 }[event.key];
    if (!by || event.target === video) return;
    event.preventDefault();
    step(by);
  });
  dialog.addEventListener("close", () => {
    video.pause();
    video.removeAttribute("src");
    video.load();
    leave("#resort-tour");
  });
  return open;
}

// ---------------------------------------------------------------- records

export const recordTracks = records.map(({ file, title }) => {
  const score = file.toLowerCase().replace("'", "");
  return {
    key: `music/${file}`,
    title,
    get note() {
      return `${deck.sound.name}, ${deck.sound.year}`;
    },
    src: score,
    deck: true,
    art: `browser/shop/sleeves/${score}.webp`,
    follow: true,
  };
});

export function setupMusic() {
  const rail = byId("sleeves");
  const items = records.map((record, number) => {
    const track = recordTracks[number];
    const button = create(
      "button",
      { type: "button", className: "sleeve", aria: { label: say("Play {title}", { title: record.title }) } },
      create("span", { className: "disc", aria: { hidden: "true" } }),
      picture(track.art, 640, 640, say("Sleeve of {title}", { title: record.title })),
    );
    button.onclick = () => playTrack(track, recordTracks);
    const text = create("div", { className: "record" }, create("h3", { textContent: record.title }), create("p", { textContent: record.style }), create("p", { className: "small", textContent: record.note }));
    const more = create("a", { href: `?asset=${encodeURIComponent(`${record.file}.MID`)}`, textContent: say("MIDI file and lossless recording") });
    const label = create("span", { textContent: say("Play, {time}", { time: clock(record.seconds) }) });
    const play = create("button", { type: "button", className: "button" }, icon("play"), label);
    play.onclick = button.onclick;
    text.append(play, more);
    const item = create("li", {}, button, text);
    item.style.setProperty("--sleeve", `url("${track.art.replace("browser/", "")}")`);
    rail.append(item);
    return { item, track, play, label, record, button };
  });
  onTrack(() => {
    for (const { item, track, play, label, record, button } of items) {
      const playing = isPlaying(track.key);
      item.classList.toggle("out", isCurrent(track.key));
      item.classList.toggle("turning", playing);
      play.replaceChildren(icon(playing ? "pause" : "play"), label);
      label.textContent = playing ? say("Pause") : say("Play, {time}", { time: clock(record.seconds) });
      button.setAttribute("aria-label", say(playing ? "Pause {title}" : "Play {title}", { title: record.title }));
    }
  });
  const move = (by) => {
    const width = rail.firstElementChild.getBoundingClientRect().width;
    rail.scrollBy({ left: by * width * Math.max(1, Math.floor(rail.clientWidth / width) - 1), behavior: reduced.matches ? "auto" : "smooth" });
  };
  byId("sleeves-back").onclick = () => move(-1);
  byId("sleeves-on").onclick = () => move(1);
  const ends = () => {
    byId("sleeves-back").disabled = rail.scrollLeft < 4;
    byId("sleeves-on").disabled = rail.scrollLeft > rail.scrollWidth - rail.clientWidth - 4;
  };
  rail.addEventListener("scroll", ends, { passive: true });
  new ResizeObserver(ends).observe(rail);
}

export function setupJukebox() {
  const box = byId("jukebox");
  let shown = recordTracks[0];
  let missing;
  const label = byId("jukebox-label");
  const title = byId("jukebox-now");
  const status = byId("jukebox-status");
  const word = create("span");
  const toggle = byId("jukebox-play");
  const press = (track) => {
    missing = undefined;
    playTrack(track, recordTracks);
  };
  toggle.onclick = () => press(shown);

  const strips = recordTracks.map((track, number) => {
    const button = create("button", { type: "button" }, create("span", { textContent: track.title }), create("time", { textContent: clock(records[number].seconds) }));
    button.onclick = () => press(track);
    byId("jukebox-records").append(create("li", {}, button));
    return [track, button];
  });

  const keys = sounds.map((sound) => {
    const button = create("button", { type: "button" }, create("time", { textContent: sound.year }), create("span", { textContent: sound.name }));
    button.onclick = async () => {
      missing = undefined;
      try {
        await deck.choose(sound);
      } catch (error) {
        missing = error.message;
        draw();
      }
      if (!isPlaying(shown.key)) playTrack(shown, recordTracks);
    };
    byId("jukebox-sounds").append(create("li", {}, button));
    return [sound, button];
  });

  const draw = () => {
    shown = recordTracks.find(({ key }) => isCurrent(key)) || shown;
    const playing = isPlaying(shown.key);
    const { sound } = deck;
    box.classList.toggle("turning", playing);
    if (label.dataset.of !== shown.key) {
      label.dataset.of = shown.key;
      label.src = url(shown.art);
    }
    title.textContent = shown.title;
    word.textContent = say(playing ? "Pause" : "Play");
    toggle.replaceChildren(icon(playing ? "pause" : "play"), word);
    if (isFailed(shown.key)) status.textContent = say("This record did not load.");
    else if (missing) status.textContent = say("{missing} did not load, so {name} plays on.", { missing, name: sound.name });
    else status.textContent = playing && deck.waiting ? say("{name} is loading", { name: sound.name }) : `${sound.name}, ${sound.year}`;
    for (const [track, button] of strips) {
      button.setAttribute("aria-pressed", String(isPlaying(track.key)));
      button.classList.toggle("on", track === shown);
    }
    for (const [other, button] of keys) {
      button.setAttribute("aria-pressed", String(other === sound));
      button.classList.toggle("coming", other === sound && playing && deck.waiting);
    }
    byId("jukebox-about").textContent = say(sound.about);
  };
  onTrack(draw);
  draw();
  whenNear(box, () => deck.prepare().catch(() => {}));
}

// ---------------------------------------------------------------- sound effects

export const effectTracks = Object.values(effectGroups).flatMap((group) =>
  Object.entries(group).map(([file, title]) => ({ key: `effect/${file}`, file, title, note: say("Sound effect"), src: url(`pack/SOUND/${file}.WAV`) })),
);

export function setupEffects() {
  const shapes = Object.fromEntries(stock.effects.map((effect) => [effect.file, effect]));
  const buttons = new Map();
  byId("effects").append(
    ...Object.entries(effectGroups).map(([group, names]) =>
      create(
        "section",
        {},
        create("h3", { textContent: group }),
        create(
          "ul",
          {},
          ...Object.keys(names).map((file) => {
            const track = effectTracks.find((entry) => entry.file === file);
            const { peaks, seconds } = shapes[file];
            const wave = document.createElementNS("http://www.w3.org/2000/svg", "svg");
            wave.setAttribute("viewBox", "0 0 132 40");
            wave.setAttribute("preserveAspectRatio", "none");
            wave.setAttribute("aria-hidden", "true");
            const line = peaks.map((peak, at) => `M${at * 3 + 1.5} ${20 - Math.max(0.8, peak * 2.1)}V${20 + Math.max(0.8, peak * 2.1)}`).join("");
            for (const layer of ["wave", "wave heard"]) {
              const path = document.createElementNS(wave.namespaceURI, "path");
              path.setAttribute("class", layer);
              path.setAttribute("d", line);
              wave.append(path);
            }
            const button = create("button", { type: "button" }, wave, create("span", { textContent: track.title }), create("time", { textContent: `${seconds.toLocaleString(locale, { minimumFractionDigits: 1, maximumFractionDigits: 1 })} s` }));
            track.progress = (part) => button.style.setProperty("--heard", String(part));
            button.onclick = () => playTrack(track);
            buttons.set(track.key, button);
            return create("li", {}, button);
          }),
        ),
      ),
    ),
  );
  onTrack((track, playing) => {
    for (const [key, button] of buttons) {
      const on = playing && track?.key === key;
      button.classList.toggle("playing", on);
      if (!on) button.style.removeProperty("--heard");
    }
  });
}

// ---------------------------------------------------------------- news

const desks = {
  all: [say("All stories"), () => true],
  auctions: [say("Auctions"), ({ art, photo }) => /illustration-(oster|stone|eifel|frei|schief|sphinx|pyrami|branden|bigben)/.test(art) || photo === "kamera2"],
  buildings: [say("New buildings"), ({ speech }) => speech.startsWith("NEUGEB")],
  events: [say("Sport and events"), ({ art }) => /surf|tennis|pageant/.test(art)],
};
desks.incidents = [say("Island life"), (item) => !["auctions", "buildings", "events"].some((desk) => desks[desk][1](item))];

export function setupNews() {
  const grid = byId("stories");
  const more = byId("more-stories");
  const first = 9;
  let language = german ? "German" : "English";
  let voice = 1;
  let desk = "all";
  let whole = false;
  let buttons = new Map();
  const press = stock.press.map((item) => ({ ...item, text: german ? item.de : item.text }));
  const pictures = (stories) =>
    stories.map(({ text, photo, art, slot }) => ({
      title: text, note: say("News painting"), address: { story: slot }, links: [[say("The game picture"), `?asset=${photo.toUpperCase()}.BMP`]],
      views: [{ src: art, thumb: `browser/shop/news/${photo}.webp` }],
    }));

  function print({ text, photo, film }, lead) {
    const headline = create("button", { type: "button", className: "headline" }, icon("play"), create("span", { textContent: text }));
    const open = create("button", { type: "button", className: "story-picture", aria: { label: say("Open the painting: {text}", { text }) } }, picture(`browser/shop/news/${photo}.webp`, 480, 480));
    const story = lead ? create("article", {}, headline, open) : create("article", {}, open, headline);
    if (film) {
      const link = create("a", { href: `?asset=${filmFiles[film]}`, textContent: say("Film: {title}", { title: filmNames[film] }) });
      link.lang = document.documentElement.lang;
      story.append(link);
    }
    return { story, headline, open };
  }
  async function draw() {
    let texts;
    try {
      texts = await loadSpeech(language);
    } catch {
      grid.replaceChildren(create("p", { className: "problem", textContent: say("The headlines did not load. Reload the page to try again.") }));
      return;
    }
    const stories = press.filter(desks[desk][1]).flatMap((item) => {
      const takes = texts.get(item.speech.toLowerCase());
      const take = takes?.[voice] || Object.values(takes || {})[0];
      return take ? [{ ...item, ...take }] : [];
    });
    const tracks = stories.map((story) => ({
      key: `news/${story.path}/${story.slot}`, title: story.text, note: say("Presenter {number}, {language}", { number: voice, language: say(language) }),
      src: url(`${language === "English" ? "english-overlay" : "pack"}/${story.path}`), art: `browser/shop/news/${story.photo}.webp`, follow: true,
    }));
    buttons = new Map();
    const shown = whole || desk !== "all" ? stories : stories.slice(0, first);
    grid.lang = language === "English" ? "en" : "de";
    grid.replaceChildren(
      ...shown.map((item, number) => {
        const { story, headline, open } = print(item, number === 0);
        headline.onclick = () => playTrack(tracks[number], tracks);
        buttons.set(tracks[number].key, headline);
        open.onclick = () => openViewer(pictures(shown), number, "#news");
        return story;
      }),
    );
    more.hidden = shown.length === stories.length;
    more.textContent = say("Show all {count} stories", { count: stories.length });
    mark();
  }
  function mark() {
    for (const [key, button] of buttons) {
      const playing = isPlaying(key);
      button.classList.toggle("playing", isCurrent(key));
      button.querySelector(".icon").replaceWith(icon(playing ? "pause" : "play"));
    }
  }
  onTrack(mark);
  more.onclick = () => {
    whole = true;
    draw().then(() => grid.children[first]?.querySelector("button").focus({ preventScroll: true }));
  };
  byId("news-controls").append(
    choices([["English", "English"], ["German", "Deutsch"]], language, (value) => { language = value; draw(); }, say("Language")),
    choices([[1, say("Presenter 1")], [2, "2"], [3, "3"]], voice, (value) => { voice = value; draw(); }, say("Presenter")),
    choices(Object.entries(desks).map(([key, [name]]) => [key, name]), desk, (value) => { desk = value; draw(); }, say("Stories")),
  );
  // The front page stands at once, so the rooms below keep their place. The recordings come when it is near.
  grid.replaceChildren(
    ...press.slice(0, first).map((item, number) => {
      const { story } = print(item, number === 0);
      story.inert = true;
      return story;
    }),
  );
  more.textContent = say("Show all {count} stories", { count: press.length });
  const open = (slot) => {
    const index = press.findIndex((story) => String(story.slot) === slot);
    if (index >= 0) openViewer(pictures(press), index, "#news");
    return index >= 0;
  };
  return { draw, open };
}

// ---------------------------------------------------------------- scenery and interface

export function setupCounter() {
  const vehicles = create("ul", { className: "vehicles" });
  fleet.forEach((name, row) => {
    if (row === 14) return; // the helicopter's second rotor frame
    const sticker = create("button", { type: "button", className: "vehicle", aria: { label: say("{name}. Press to turn", { name }) } });
    let turn = [3, 4, 2, 0][row % 4];
    const draw = () => {
      sticker.style.backgroundPosition = `${-turn * 160}px ${-row * 160}px`;
    };
    const by = (amount) => {
      turn = (turn + amount + 8) % 8;
      draw();
    };
    let from;
    let moved = false;
    sticker.addEventListener("pointerdown", (event) => {
      from = event.clientX;
      moved = false;
      sticker.setPointerCapture(event.pointerId);
    });
    sticker.addEventListener("pointermove", (event) => {
      if (from === undefined || Math.abs(event.clientX - from) < 18) return;
      by(event.clientX > from ? -1 : 1);
      from = event.clientX;
      moved = true;
    });
    for (const end of ["pointerup", "pointercancel"]) sticker.addEventListener(end, () => { from = undefined; });
    sticker.onclick = () => moved || by(1);
    sticker.addEventListener("keydown", (event) => {
      if (event.key === "ArrowLeft") by(1);
      else if (event.key === "ArrowRight") by(-1);
      else return;
      event.preventDefault();
    });
    draw();
    vehicles.append(create("li", {}, sticker, create("span", { textContent: name })));
  });

  const strip = (file, count, width, height, label) => {
    const row = create("ul", { className: `cutouts ${file}`, aria: { label } });
    for (let index = 0; index < count; index++) {
      const piece = create("li");
      piece.style.cssText = `width:${width}px;height:${height}px;background-position:${-index * width}px 0`;
      row.append(piece);
    }
    return row;
  };

  const cloth = create(
    "ul",
    { className: "swatches" },
    ...swatches.map(([file, name, source, size]) =>
      create("li", {}, create("a", { href: url(source), target: "_blank", rel: "noopener" }, picture(`browser/shop/swatches/${file}.webp`, 256, 256), create("strong", { textContent: name }), create("span", { textContent: size }))),
    ),
  );

  const machines = create(
    "ul",
    { className: "machines" },
    ...[
      ["?font", say("Type in the game’s font"), say("Your own words in the bitmap letters, at both sizes")],
      ["?asset=AUKTBILD.BMP", say("Run the auction"), say("The auctioneer bangs the gavel over ten lots")],
      ["?asset=TVBILD.BMP", say("Run the TV studio"), say("The presenter reads over five pictures")],
      ["?asset=GFXGROUN.BMP", say("Terrain tiles"), say("141 ground frames, 34 roads and 40 rivers")],
      ["?asset=GFXPALM2.BMP", say("Plants"), say("Palms, a cactus and a sprouting coconut as sprites")],
      ["?asset=BUTTOFF.BMP", say("Toolbar"), say("23 keys, up and pressed")],
    ].map(([target, name, text]) => create("li", {}, create("a", { href: target }, create("strong", { textContent: name }), create("span", { textContent: text })))),
  );

  const list = create("div", { className: "sheets" });
  for (const [group, entries] of Object.entries(sheets)) {
    list.append(
      create("section", {}, create("h4", { textContent: group }), create("ul", {}, ...entries.map(([name, file]) => create("li", {}, create("a", { href: url(`art/${file}.webp`), target: "_blank", rel: "noopener", textContent: name }))))),
    );
  }
  const icons = create("a", { className: "icons", href: url("art/menu-symbols.webp"), target: "_blank", rel: "noopener" }, picture("browser/shop/icons.webp", 1152, 1008, say("All 52 menu and application icons, from island construction to finance")));

  byId("counter").append(
    create("div", { className: "tray" }, create("h3", { textContent: say("Vehicles") }), vehicles),
    create("div", { className: "tray" }, create("h3", { textContent: say("Palms and beach") }), strip("palms", 10, 220, 260, say("Ten palms")), strip("beach", 10, 260, 170, say("Ten beach scenes"))),
    create("div", { className: "tray half" }, create("h3", { textContent: say("Icons") }), icons, create("p", { className: "links" }, create("a", { href: url("art/menu-icons.svg"), download: "", textContent: say("SVG sketches") }), create("a", { href: url("art/menu-renders.webp"), target: "_blank", rel: "noopener", textContent: say("Full renders") }))),
    create("div", { className: "tray half" }, create("h3", { textContent: say("Try it") }), machines, strip("medals", 4, 260, 340, say("Three medals and the compass"))),
    create("div", { className: "tray" }, create("h3", { textContent: say("Swatches at actual pixels") }), cloth),
    create("details", { className: "tray" }, create("summary", { textContent: say("Every full-size sheet") }), list),
  );
}

// ---------------------------------------------------------------- screenshots

export const photos = scenes.map((scene) => ({
  ...scene,
  address: { shot: scene.views[0].file.replace(/\.[^.]+$/, "") },
  links: scene.links,
  views: scene.views.map(({ file, label, language, width, height }) => ({
    label: `${label}, ${say(language)}`, src: `screenshots/${file}`, thumb: `browser/shop/shots/${file.replace(/\.[^.]+$/, "")}.webp`, width, height, pixels: true, language,
  })),
}));

export function setupPhotos() {
  const wall = byId("photos");
  let group = "";
  let language = "";
  function draw() {
    const first = language || (german && "German");
    const list = photos
      .filter((photo) => !group || photo.group === group)
      .flatMap((photo) => {
        const views = [...photo.views].sort((a, b) => (b.language === first) - (a.language === first));
        return language && views[0].language !== language ? [] : [{ ...photo, views }];
      });
    wall.replaceChildren(
      ...list.map((photo, number) => {
        const { thumb, width, height } = photo.views[0];
        const button = create(
          "button",
          { type: "button" },
          picture(thumb, 640, Math.round((640 * height) / width), photo.alt),
          create("span", {}, create("strong", { textContent: photo.title }), create("small", { textContent: photo.views.length > 1 ? say("{count} versions", { count: photo.views.length }) : photo.views[0].label })),
        );
        button.onclick = () => openViewer(list, number, "#screenshots");
        const item = create("li", { className: photo.big ? "big" : "" }, button);
        // Prints hang on a wall of 8 px rows, each as tall as its picture, frame and caption.
        item.style.setProperty("--rows", Math.ceil(((photo.big ? 640 : 320) * height / width + (photo.big ? 98 : 84)) / 8));
        return item;
      }),
    );
  }
  byId("photo-controls").append(
    choices([["", say("All")], ["island", say("The island")], ["windows", say("Windows and menus")], ["results", say("Challenge results")]], "", (value) => { group = value; draw(); }, say("Subject")),
    choices([["", say("Both languages")], ["English", say("English")], ["German", say("German")]], "", (value) => { language = value; draw(); }, say("Language")),
  );
  draw();
}

export function openShot(name) {
  const index = photos.findIndex((photo) => photo.views.some((view) => view.src.includes(`/${name}.`)));
  if (index < 0) return false;
  openViewer(photos, index, "#screenshots");
  return true;
}
