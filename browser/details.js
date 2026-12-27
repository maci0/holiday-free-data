import { german, say } from "./language.js";
import { filmNames, filmSubjects, resortTour, titleOf } from "./shelves.js";
import { base, byId, create, leave, loadCatalog, remote, url, visit } from "./site.js";

const anchor = (id, textContent, props) => create("a", {id, textContent, ...props});
const inTab = {target: "_blank", rel: "noopener"};
byId("asset-links").append(
  anchor("download", say("Download native file"), {download: ""}),
  anchor("master", say("View full-resolution artwork"), {...inTab, hidden: true}),
  anchor("hd-artwork", say("Download 24-bit PNG"), {download: "", hidden: true}),
  anchor("hd2-artwork", say("Download 2× map PNG"), {download: "", hidden: true}),
  anchor("detail-source", say("View individual artwork"), {...inTab, hidden: true}),
  anchor("film-permalink", say("Link to this version"), {hidden: true}),
);
const dialog = byId("detail");
const media = byId("media");
export const labels = {
  bmp: say("Bitmap"), ico: say("Icon"), wav: say("Audio"), mid: say("MIDI"), avi: say("Video"),
  txt: say("Text"), dat: say("Data table"), map: say("Map"), his: say("Scenario"), score: say("Score table"),
};
let rows = [];
let shelf = [];
let current;
let returnHash = "";
let stopAnimation;

const filmBanks = {FILMHI: say("High (FILMHI)"), FILMLO: say("Low (FILMLO)")};
const filmBank = (row) => row.path.split("/")[0];
const filmName = (row) => base(row.path).replace(/\.avi$/i, "").toLowerCase();

const introArtworkNames = {
  ...resortTour,
  sunset: say("Sunset"),
  seabird: say("Seabird"),
  headland: say("Headland"),
  afterglow: say("Afterglow"),
  solar: say("Solar surface"),
  eclipse: say("Eclipse"),
  corona: say("Corona"),
  starlight: say("Starlight"),
  solar_title: say("Solar title"),
  horizon: say("On the horizon"),
  pilot: say("The pilot"),
  approach: say("Head-on approach"),
  lookout: say("Through the binoculars"),
  bank: say("Banking turn"),
  beach: say("Beach landing"),
  arrival_title: say("Arrival title"),
};

// The WebM stores millisecond timestamps. Choose the first frame at or after the cut.
const firstFrameTime = (time, framesPerSecond) =>
  Math.max(0, Math.round(1000 * Math.ceil(time * framesPerSecond - 1e-7) / framesPerSecond) / 1000);

function openingShots(row) {
  const shots = row.introShots;
  if (!shots?.length) return;
  return shots.map(([start, slug]) => {
    const name = slug.split("/").at(-1);
    const cinema = slug.startsWith("cinema/");
    return {
      start,
      title: introArtworkNames[name] || name.replaceAll(/[-_]/g, " "),
      still: `art/${slug}.webp`,
      thumbnail: cinema ? `browser/previews/${slug}.webp` : `art/${slug}.webp`,
      motion: cinema ? `art/${slug}.webm` : undefined,
      frameTime: firstFrameTime(start, row.frameRate),
    };
  });
}
function filmInsert(row, title) {
  if (!row.insert || !row.source) return;
  const [start, end] = row.insert;
  const path = `cinema/${filmName(row)}`;
  const reference = {title, still: row.source, label: say("Concept painting")};
  const render = {
    title, still: `art/${path}.webp`, thumbnail: `browser/previews/${path}.webp`,
    frameTime: firstFrameTime(start, row.frameRate),
  };
  const endFrameTime = firstFrameTime(end, row.frameRate);
  return {
    motion: `art/${path}.webm`,
    reference: row.source,
    frameTime: render.frameTime,
    frameDuration: 1 / row.frameRate,
    endFrameTime,
    shots: [{...reference, frameTime: 0}, render, {...reference, frameTime: endFrameTime}],
  };
}

const filmTime = (seconds) => {
  const milliseconds = Math.round(seconds * 1000);
  const minutes = Math.floor(milliseconds / 60000);
  const rest = (milliseconds % 60000 / 1000).toFixed(3);
  return `${minutes}:${rest.padStart(6, "0").replace(/\.?0+$/, "")}`;
};

function openFilms(initial, initialTime = 0) {
  const films = rows.filter(row => row.kind === "avi" && row.file);
  if (!films.length) return;
  const subject = byId("film-subject");
  const edition = byId("film-edition");
  const bank = byId("film-bank");
  const permalink = byId("film-permalink");
  const supported = new Set(films.map(filmName));
  subject.replaceChildren();
  for (const [category, names] of Object.entries(filmSubjects)) {
    const group = create("optgroup", {label: category});
    for (const [name, title] of Object.entries(names)) {
      if (supported.delete(name)) group.append(new Option(title, name));
    }
    if (group.children.length) subject.append(group);
  }
  for (const name of supported) subject.add(new Option(name, name));
  let address;
  subject.value = filmName(initial || films.find(row => filmName(row) === "titel") || films[0]);
  let preferredEdition = initial?.edition === "English" ? "English" : "German";
  let preferredBank = initial ? filmBank(initial) : "FILMHI";
  function update(startTime = 0) {
    const family = films.filter(row => filmName(row) === subject.value);
    const editions = [...new Set(family.map(row => row.edition))];
    edition.replaceChildren(...editions.map(value => new Option(value === "Shared" ? say("Both editions") : say(value), value)));
    edition.value = editions.includes(preferredEdition) ? preferredEdition : editions[0];
    edition.disabled = editions.length < 2;
    const variants = family.filter(row => row.edition === edition.value);
    const banks = [...new Set(variants.map(filmBank))];
    bank.replaceChildren(...banks.map(value => new Option(filmBanks[value] || value, value)));
    bank.value = banks.includes(preferredBank) ? preferredBank : banks[0];
    bank.disabled = banks.length < 2;
    const row = variants.find(row => filmBank(row) === bank.value);
    const params = new URLSearchParams({asset: base(row.path), edition: row.edition, bank: bank.value});
    address = params;
    function linkToTime(time) {
      const seconds = Number(time.toFixed(3));
      if (seconds > 0) params.set("t", seconds);
      else params.delete("t");
      permalink.href = `?${params}`;
      permalink.textContent = params.has("t") ? say("Link to {time}", { time: filmTime(time) }) : say("Link to this version");
    }
    linkToTime(startTime);
    details(row, startTime, linkToTime);
  }

  function selectFilm() {
    update();
    visit(address);
  }

  subject.onchange = selectFilm;
  edition.onchange = () => {
    preferredEdition = edition.value;
    selectFilm();
  };
  bank.onchange = () => {
    preferredBank = bank.value;
    const player = byId("film-playback");
    const playing = !player.paused;
    const comparing = byId("compare-motion")?.getAttribute("aria-pressed") === "true";
    update(player.currentTime);
    visit(address);
    const next = byId("film-playback");
    next.muted = player.muted;
    next.volume = player.volume;
    next.playbackRate = player.playbackRate;
    if (comparing) byId("compare-motion").click();
    if (playing) next.play().catch(() => {});
  };
  update(initialTime);
  visit(initial ? address : {films: ""});
}

// Native destination rectangles and patch origins from AUKTION and MONITOR.
const sceneAnimations = {
  "GRAFIK/AUKTBILD.BMP": {
    label: say("Auctioneer"),
    sheet: "GRAFIK/AUKTANIM.BMP",
    illustrationY: 42,
    illustrations: {
      OSTER: say("Moai statues"), STONE: "Stonehenge", EIFEL: say("Eiffel Tower"),
      FREI: say("Statue of Liberty"), SCHIEF: say("Leaning Tower"), SPHINX: say("Sphinx"),
      PYRAMI: say("Maya Pyramid"), BRANDEN: say("Brandenburg Gate"), BIGBEN: "Big Ben",
      SURFWM: say("Surfing championship"),
    },
    patches: [
      [240, 77, 20, 18, 0], [237, 53, 24, 8, 18], [234, 37, 32, 15, 26],
      [194, 124, 54, 34, [[0, 41], [54, 41], [108, 41], [0, 75], [54, 75], [108, 75], [0, 109]]],
      [282, 149, 52, 30, [[54, 109], [106, 109], [0, 143], [52, 143]]],
    ],
    phases(tick) {
      const step = tick % 40;
      return [step < 15 ? [0, 2, 4, 1, 5, 3, 6][step % 7] : 0,
        step === 7 ? 3 : step === 8 ? 2 : 0, step === 13 ? 2 : 0,
        step >= 18 && step < 25 ? step - 18 : 0, step >= 29 && step < 33 ? step - 29 : 0];
    },
  },
  "GRAFIK/TVBILD.BMP": {
    label: say("News presenter"),
    sheet: "GRAFIK/TVANIM.BMP",
    illustrationY: 72,
    illustrations: {
      SAPIRANH: say("Piranha report"), PIRANISZ: say("Piranha incident"),
      SAHAI: say("Shark scare"), SURFWM: say("Surfing championship"), HAI: say("Shark sighting"),
    },
    patches: [[242, 117, 40, 16, 0], [243, 91, 40, 20, 16]],
    phases(tick) {
      const step = tick % 26;
      return [step < 20 ? [0, 2, 1, 3, 2, 4, 1][step % 7] : 0,
        step === 9 ? 1 : step === 10 ? 3 : step === 11 ? 2 : 0];
    },
  },
};

function previewPanel(label, asset, inspect) {
  const panel = document.createElement("figure");
  const caption = create("figcaption", {textContent: label});
  const size = create("span", {className: "preview-size"});
  const error = create("p", {className: "preview-error", textContent: say("Preview unavailable."), hidden: true});
  const showSize = () => {
    const width = asset.naturalWidth || asset.videoWidth;
    const height = asset.naturalHeight || asset.videoHeight;
    if (width && height) {
      size.textContent = `${width} × ${height}`;
      if (inspect) {
        inspect.hidden = false;
        error.hidden = true;
      }
    }
  };
  asset.addEventListener("load", showSize);
  asset.addEventListener("loadedmetadata", showSize, {once: true});
  asset.addEventListener("error", () => {
    if (inspect && (!asset.complete || asset.naturalWidth)) return;
    error.hidden = false;
    if (inspect) inspect.hidden = true;
    else asset.replaceWith(error);
  });
  caption.append(size);
  const frame = create("div", {className: "preview-frame"});
  if (inspect) {
    inspect.append(asset);
    frame.append(inspect, error);
  } else {
    frame.append(asset);
  }
  panel.append(caption, frame);
  showSize();
  return panel;
}

function introChapters(player, shots) {
  const nav = create("nav", {className: "film-chapters"});
  nav.setAttribute("aria-label", say("Opening shots"));
  const list = create("ol", {className: "film-chapter-list"});
  const buttons = shots.map(({start, title, thumbnail, frameTime}) => {
    const chapter = create("button", {className: "film-chapter", type: "button"});
    chapter.setAttribute("aria-controls", "film-playback film-artwork");
    const name = create("span", {className: "film-chapter-name", textContent: title});
    const time = create("span", {className: "film-chapter-time", textContent: filmTime(start)});
    const thumb = create("img", {alt: "", loading: "lazy", decoding: "async", src: url(thumbnail)});
    chapter.append(thumb, name, time);
    chapter.onclick = () => { player.currentTime = frameTime; };
    const item = create("li");
    item.append(chapter);
    list.append(item);
    return chapter;
  });
  list.addEventListener("keydown", (event) => {
    const current = buttons.indexOf(event.target);
    if (current === -1) return;
    const next = {ArrowLeft: current - 1, ArrowRight: current + 1, Home: 0, End: buttons.length - 1}[event.key];
    if (next === undefined) return;
    event.preventDefault();
    buttons[Math.max(0, Math.min(next, buttons.length - 1))].focus();
  });
  nav.append(create("h3", {textContent: say("Opening shots")}), list);
  return {
    nav,
    mark(index, previous) {
      buttons[previous]?.removeAttribute("aria-current");
      buttons[index].setAttribute("aria-current", "step");
    },
    reveal(index) {
      const rail = list.getBoundingClientRect();
      const chapter = buttons[index].getBoundingClientRect();
      if (chapter.left < rail.left) list.scrollLeft += chapter.left - rail.left;
      else if (chapter.right > rail.right) list.scrollLeft += chapter.right - rail.right;
    },
    unload() {
      for (const image of list.querySelectorAll("img")) {
        if (!image.complete) image.removeAttribute("src");
      }
    },
  };
}

function synchronizedArtwork(player, shots, {chapters, insert}) {
  const panel = create("figure", {id: "film-artwork"});
  const caption = create("figcaption");
  const label = create("span", {textContent: say("Full-resolution artwork")});
  const size = create("span", {className: "preview-size"});
  caption.append(label, size);
  const frame = create("div", {className: "preview-frame"});
  const inspect = create("a", {className: "artwork-inspect", target: "_blank", rel: "noopener", hidden: true});
  const status = create("p", {className: "preview-error", hidden: true});
  frame.append(inspect, status);
  const actions = create("div", {className: insert ? "film-artwork-actions film-insert-actions" : "film-artwork-actions"});
  const hdClip = create("a", {
    className: "film-motion", textContent: say("Play HD shot"), target: "_blank", rel: "noopener", hidden: !insert,
  });
  let selected = -1;
  let fullFilm = Boolean(insert && insert.frameTime === 0);
  const renderLabel = () => fullFilm ? say("HD film still") : say("HD insert still");
  if (insert) {
    const jump = create("button", {type: "button", className: "preview-playback", textContent: say("Jump to insert")});
    jump.onclick = () => { player.currentTime = insert.frameTime; };
    jump.setAttribute("aria-controls", "film-playback film-artwork");
    hdClip.href = url(insert.motion);
    function updateFilmControls() {
      fullFilm = insert.frameTime === 0 && (!Number.isFinite(player.duration) ||
        insert.endFrameTime >= player.duration - insert.frameDuration);
      jump.hidden = fullFilm;
      hdClip.textContent = fullFilm ? say("Play HD film") : say("Play HD insert");
      hdClip.setAttribute("aria-label", say("{name} (opens in a new tab)", { name: hdClip.textContent }));
      if (selected === 1) label.textContent = `${renderLabel()} · ${shots[1].title}`;
    }
    updateFilmControls();
    player.addEventListener("loadedmetadata", updateFilmControls, {once: true});
    actions.append(jump);
  }
  actions.append(hdClip);
  panel.append(caption, frame);
  if (chapters) panel.append(actions);

  const master = byId("master");
  master.hidden = !insert;
  if (insert) {
    master.href = url(insert.reference);
    master.textContent = say("View concept painting");
  }
  const images = new Map();
  let active = true;
  let frameRequest;

  function load({still, title}) {
    if (!images.has(still)) {
      const image = create("img", {alt: title, src: url(still)});
      images.set(still, {image, ready: image.decode().then(() => image, () => undefined)});
    }
    return images.get(still).ready;
  }

  async function showShot(time, reveal = false) {
    const index = fullFilm ? 1 : shots.findLastIndex(({frameTime}) => frameTime <= time);
    if (index < 0) return;
    if (reveal) chapters?.reveal(index);
    if (index === selected) return;
    chapters?.mark(index, selected);
    selected = index;
    const shot = shots[index];
    const {title, still, thumbnail, motion} = shot;
    const previewLabel = shot.label || (insert ? renderLabel() : motion ? say("HD still") : say("Full-resolution artwork"));
    label.textContent = `${previewLabel} · ${title}`;
    size.textContent = "";
    inspect.href = url(still);
    if (chapters) master.href = inspect.href;
    inspect.setAttribute("aria-label", say("Open {title} ({label}) in a new tab", { title, label: german ? previewLabel : previewLabel.toLowerCase() }));
    if (chapters) {
      hdClip.hidden = !motion;
      if (motion) {
        hdClip.href = url(motion);
        hdClip.setAttribute("aria-label", say("Play HD shot: {title} (opens in a new tab)", { title }));
      }
    }
    const lowResolution = Boolean(thumbnail && thumbnail !== still);
    inspect.hidden = !lowResolution;
    status.hidden = lowResolution;
    status.textContent = say("Loading artwork…");
    if (lowResolution) inspect.replaceChildren(create("img", {alt: title, src: url(thumbnail)}));
    const image = await load(shot);
    if (!active || index !== selected) return;
    inspect.hidden = !image;
    if (chapters) master.hidden = !image;
    status.hidden = Boolean(image);
    status.textContent = say("Preview unavailable.");
    if (image) {
      size.textContent = `${image.naturalWidth} × ${image.naturalHeight}`;
      inspect.replaceChildren(image);
    }
    if (shots[index + 1]) load(shots[index + 1]);
  }

  const currentFrameTime = () => {
    if (insert && player.ended) return Math.min(player.currentTime, player.duration - insert.frameDuration);
    return player.currentTime;
  };
  const update = () => showShot(currentFrameTime(), true);
  const updateTime = () => showShot(currentFrameTime());
  const seekEvents = ["seeking", "seeked"];
  player.addEventListener("pause", updateTime);
  for (const event of seekEvents) player.addEventListener(event, update);
  if (player.requestVideoFrameCallback) {
    const updateFrame = (_, frame) => {
      if (!player.paused && !player.seeking) showShot(frame.mediaTime);
      frameRequest = player.requestVideoFrameCallback(updateFrame);
    };
    frameRequest = player.requestVideoFrameCallback(updateFrame);
  } else {
    player.addEventListener("timeupdate", updateTime);
  }
  update();
  stopAnimation = () => {
    active = false;
    for (const event of seekEvents) player.removeEventListener(event, update);
    player.removeEventListener("timeupdate", updateTime);
    player.removeEventListener("pause", updateTime);
    if (frameRequest !== undefined) player.cancelVideoFrameCallback(frameRequest);
    for (const {image} of images.values()) {
      if (!image.complete) image.removeAttribute("src");
    }
    images.clear();
    chapters?.unload();
  };
  return {panel, actions};
}

// The game preview owns the soundtrack and clock. Fetch the silent master on demand.
function compareMotion(player, insert, comparison, still, actions) {
  const toggle = create("button", {
    id: "compare-motion", type: "button", className: "preview-playback", textContent: say("Compare motion"),
  });
  toggle.setAttribute("aria-pressed", "false");
  actions.prepend(toggle);
  // The player's one-at-a-time rule leaves this silent copy alone.
  const hd = create("video", {muted: true, playsInline: true, data: {partner: "yes"}});
  const panel = previewPanel(say("HD motion master"), hd);
  panel.hidden = true;
  comparison.append(panel);

  function sync() {
    if (panel.hidden || !hd.readyState) return;
    const time = Math.min(player.currentTime, insert.endFrameTime) - insert.frameTime;
    const pause = player.paused || player.seeking || player.readyState < 3 || time < 0 || time >= hd.duration;
    const drift = time - hd.currentTime;
    if (pause) hd.pause();
    // Repeated small seeks force the decoder back to the previous keyframe.
    if (pause || Math.abs(drift) > .35) {
      hd.currentTime = Math.max(0, time);
      hd.playbackRate = player.playbackRate;
    } else {
      const correction = Math.abs(drift) < insert.frameDuration / 2 ? 0 : drift;
      hd.playbackRate = Math.min(16, Math.max(.0625, player.playbackRate + correction));
    }
    if (!pause && hd.paused) hd.play().catch(() => {});
  }

  toggle.onclick = () => {
    panel.hidden = !panel.hidden;
    still.hidden = !panel.hidden;
    toggle.setAttribute("aria-pressed", String(!panel.hidden));
    if (panel.hidden) hd.pause();
    else if (!hd.src) hd.src = url(insert.motion);
    else sync();
  };
  hd.addEventListener("loadedmetadata", sync);
  for (const event of ["playing", "pause", "waiting", "seeking", "seeked", "timeupdate", "ratechange"]) {
    player.addEventListener(event, sync);
  }
}

function filmPreview(row, title, shots, startTime, linkToTime) {
  const player = create("video", {
    id: "film-playback", src: url(row.preview || row.file), controls: true, playsInline: true, preload: "metadata",
  });
  if (row.poster && !shots) player.poster = url(row.poster);
  if (startTime) player.currentTime = startTime;
  player.setAttribute("aria-label", `${title}, ${filmBank(row)}`);
  const filmPanel = previewPanel(say("Game film"), player);
  player.addEventListener("loadedmetadata", () => {
    if (!Number.isFinite(player.duration)) return;
    const time = Math.round(player.duration * 10) / 10;
    const size = filmPanel.querySelector(".preview-size");
    size.textContent += ` · ${row.frameRate} fps · ${filmTime(time)}`;
  }, {once: true});
  const updateLink = () => {
    if (player.isConnected) linkToTime(player.currentTime);
  };
  player.addEventListener("seeked", updateLink);
  player.addEventListener("pause", updateLink);
  const comparison = create("div", {className: "artwork-comparison film-comparison"});
  comparison.append(filmPanel);
  if (shots) {
    const chapters = introChapters(player, shots);
    const opening = create("div");
    comparison.append(synchronizedArtwork(player, shots, {chapters}).panel);
    opening.append(chapters.nav, comparison);
    return opening;
  }
  const insert = filmInsert(row, title);
  if (insert) {
    const {panel, actions} = synchronizedArtwork(player, insert.shots, {insert});
    comparison.append(panel);
    compareMotion(player, insert, comparison, panel, actions);
    const short = create("div");
    short.append(actions, comparison);
    return short;
  }
  if (row.source) {
    const inspect = create("a", {
      className: "artwork-inspect", href: url(row.source), target: "_blank", rel: "noopener",
    });
    inspect.setAttribute("aria-label", say("Open full-resolution artwork for {title} in a new tab", { title }));
    const artwork = create("img", {src: inspect.href, alt: say("Illustration for {title}", { title })});
    comparison.append(previewPanel(say("Full-resolution artwork"), artwork, inspect));
  }
  return comparison;
}

function clearMedia() {
  for (const player of media.querySelectorAll("audio, video")) {
    player.pause();
    player.removeAttribute("src");
    player.load();
  }
  media.replaceChildren();
}

function artworkSwitcher(artwork, master, sources) {
  const inspect = create("a", {className: "artwork-inspect", target: "_blank", rel: "noopener"});
  const panel = previewPanel(say("Full-resolution artwork"), artwork, inspect);
  const select = document.createElement("select");
  for (const [path, label] of sources) select.add(create("option", {value: path, textContent: label}));
  const caption = panel.querySelector("figcaption");
  const frame = panel.querySelector(".preview-frame");
  frame.id = "artwork-sheet";
  select.setAttribute("aria-controls", frame.id);
  const label = create("label", {className: "artwork-select", textContent: say("Artwork sheet")});
  label.append(select);
  caption.append(label);
  select.onchange = () => {
    const title = sources.get(select.value);
    master.href = inspect.href = url(select.value);
    artwork.alt = title;
    inspect.setAttribute("aria-label", say("Open {title} at full resolution in a new tab", { title }));
    inspect.hidden = true;
    frame.querySelector(".preview-error").hidden = true;
    caption.querySelector(".preview-size").textContent = "";
    frame.scrollTo(0, 0);
    artwork.src = master.href;
  };
  select.onchange();
  return panel;
}

function scenePreview(row, panel, still, colorToggle) {
  const scene = sceneAnimations[row.path];
  if (!scene) return;
  const findAsset = (path) => rows.find(asset => asset.path === path && asset.edition === row.edition) ||
    rows.find(asset => asset.path === path && asset.edition === "Shared");
  const sprite = findAsset(scene.sheet);
  if (!sprite?.file) return;

  const play = create("button", {type: "button", className: "preview-playback", textContent: say("Play animation")});
  const canvas = create("canvas", {id: "scene-preview", className: "scene-preview", hidden: true});
  canvas.setAttribute("role", "img");
  play.setAttribute("aria-controls", canvas.id);
  const illustrations = new Map();
  const select = document.createElement("select");
  select.add(create("option", {value: "", textContent: say("None")}));
  for (const [name, label] of Object.entries(scene.illustrations)) {
    const asset = findAsset(`GRAFIK/${name}.BMP`);
    if (!asset?.file) continue;
    illustrations.set(name, asset);
    select.add(create("option", {value: name, textContent: label}));
  }
  select.setAttribute("aria-controls", canvas.id);
  const label = create("label", {className: "preview-illustration", textContent: say("Illustration")});
  label.append(select);
  const status = create("span", {className: "preview-error"});
  status.setAttribute("role", "status");
  panel.querySelector("figcaption").append(play, label, status);
  panel.querySelector(".preview-frame").append(canvas);

  let timer, playing = false, generation = 0, tick = 0;
  function pause() {
    playing = false;
    clearInterval(timer);
    play.textContent = say("Play animation");
  }

  async function renderFrame() {
    const request = ++generation;
    clearInterval(timer);
    status.textContent = "";
    const illustration = illustrations.get(select.value);
    if (!playing && !illustration) {
      canvas.hidden = true;
      still.hidden = false;
      return;
    }
    const load = (asset) => create("img", {
      src: url((colorToggle?.checked && asset.truecolor) || asset.preview || asset.file),
    });
    const sheet = playing ? load(sprite) : undefined;
    const photo = illustration ? load(illustration) : undefined;
    try {
      await Promise.all([still.decode(), sheet?.decode(), photo?.decode()]);
      if (request !== generation) return;
      canvas.width = still.naturalWidth;
      canvas.height = still.naturalHeight;
      canvas.setAttribute("aria-label", illustration
        ? say("{scene} with {illustration} at game size", { scene: scene.label, illustration: select.selectedOptions[0].textContent })
        : say("{scene} at game size", { scene: scene.label }));
      const ctx = canvas.getContext("2d");
      function draw() {
        ctx.drawImage(still, 0, 0);
        if (photo) ctx.drawImage(photo, 0, 0, 125, 125, 54, scene.illustrationY, 125, 125);
        if (!sheet) return;
        scene.phases(tick++).forEach((phase, i) => {
          const [x, y, w, h, origin] = scene.patches[i];
          const [sx, sy] = Array.isArray(origin) ? origin[phase] : [phase * w, origin];
          const width = Math.min(w, sheet.naturalWidth - sx);
          ctx.drawImage(sheet, sx, sy, width, h, x, y, width, h);
        });
      }
      draw();
      canvas.hidden = false;
      still.hidden = true;
      if (playing) timer = setInterval(draw, 100);
    } catch {
      if (request !== generation) return;
      pause();
      canvas.hidden = true;
      still.hidden = false;
      status.textContent = illustration ? say("Illustrated preview unavailable.") : say("Animation unavailable.");
    }
  }

  play.onclick = () => {
    if (playing) {
      pause();
      return;
    }
    playing = true;
    play.textContent = say("Pause animation");
    renderFrame();
  };
  select.onchange = renderFrame;
  if (colorToggle) {
    const updateStill = colorToggle.onchange;
    colorToggle.onchange = () => {
      updateStill();
      canvas.hidden = true;
      still.hidden = false;
      renderFrame();
    };
  }
  return () => {
    generation++;
    pause();
  };
}

async function fontPreview(comparison, artwork, game) {
  const metrics = async (table) => {
    const response = await fetch(url(`pack/DATA/FONTDAT${table}.DAT`));
    if (!response.ok) throw Error(response.status);
    const values = (await response.text()).trim().split(/\s+/).map(Number);
    if (values.length !== 256 || !values.every(Number.isInteger)) throw Error("Invalid font table");
    return values;
  };
  const [columns, advances] = await Promise.all([metrics(1), metrics(2), artwork.decode(), game.decode()]);
  const label = create("label", {textContent: say("Try the game font"), className: "font-sample"});
  const input = create("input", {value: "Größe  1,245 £", maxLength: 80});
  label.append(input);
  comparison.before(label);
  const painters = [artwork, game].map((image) => {
    const scale = image.naturalHeight / game.naturalHeight;
    const canvas = create("canvas", {height: 14 * scale});
    const line = create("div", {className: "font-line"});
    line.append(canvas);
    image.before(line);
    return (codes) => {
      const width = codes.reduce((sum, code) => sum + advances[code], 0);
      canvas.width = (width + 4) * scale;
      canvas.style.width = `${(width + 4) * (scale === 1 ? 1 : 2)}px`;
      const ctx = canvas.getContext("2d");
      ctx.fillStyle = "white";
      ctx.fillRect(0, 0, canvas.width, canvas.height);
      ctx.globalCompositeOperation = "multiply";
      let x = 2 * scale;
      for (const code of codes) {
        const w = 12 * scale, h = canvas.height;
        ctx.drawImage(image, columns[code] * w, 0, w, h, x, 0, w, h);
        x += advances[code] * scale;
      }
    };
  });
  const hint = create("span", {role: "status"});
  label.append(hint);
  input.oninput = () => {
    const codes = Array.from(input.value.normalize(), c => c.codePointAt(0));
    const missing = codes.some(code => !columns[code] && code !== 32 && code !== 95);
    const mapped = codes.map(code => code < 256 ? code : 32);
    for (const paint of painters) paint(mapped);
    hint.textContent = missing ? say("Unsupported characters appear as spaces.") : "";
  };
  input.oninput();
}

async function details(row, startTime, linkToTime) {
  stopAnimation?.();
  stopAnimation = undefined;
  const film = row.kind === "avi";
  const title = titleOf(row) || base(row.path);
  current = row;
  byId("file-back").hidden = byId("file-on").hidden = shelf.length < 2;
  byId("file-title").textContent = title;
  byId("file-meta").textContent = [row.path, labels[row.kind], row.edition === "Shared" ? say("Both editions") : say(row.edition)].join(" · ");
  byId("film-controls").hidden = byId("film-permalink").hidden = !film;
  dialog.classList.toggle("film-detail", film);
  byId("method").textContent = row.method || say("Replacement pending.");
  byId("method").lang = row.method ? "en" : document.documentElement.lang;
  const download = byId("download");
  const downloadable = row.file || row.design;
  download.hidden = !downloadable;
  if (downloadable) download.href = url(downloadable);
  const remoteDownload = remote(downloadable);
  download.onclick = remoteDownload ? async (event) => {
    event.preventDefault();
    try {
      const response = await fetch(remoteDownload);
      if (!response.ok) throw Error(response.status);
      const src = URL.createObjectURL(await response.blob());
      create("a", {href: src, download: base(downloadable)}).click();
      setTimeout(() => URL.revokeObjectURL(src), 1000);
    } catch {
      location.href = remoteDownload;
    }
  } : null;
  download.textContent = film ? say("Download native AVI") : row.file ? say("Download native file") : say("Download terrain design");
  const master = byId("master");
  master.hidden = !row.source;
  if (row.source) {
    master.href = url(row.source);
    master.textContent = ["mid", "wav"].includes(row.kind) ? say("Open lossless audio") : say("View full-resolution artwork");
  }
  const hd = byId("hd-artwork");
  hd.hidden = !row.truecolor;
  if (row.truecolor) hd.href = url(row.truecolor);
  const hd2 = byId("hd2-artwork");
  hd2.hidden = !row.truecolor2;
  if (row.truecolor2) hd2.href = url(row.truecolor2);
  const detailSource = byId("detail-source");
  detailSource.hidden = !row.detailSource;
  if (row.detailSource) detailSource.href = url(row.detailSource);
  detailSource.textContent = ({
    "art/medals.webp": say("View medals and slider grip"),
    "art/scroll-rail.webp": say("View the 8K scroll rail"),
    "art/coast.webp": say("View the 8K beach and rock sheet"),
    "art/grass.webp": say("View the 8K grass render"),
    "art/terrain-materials.webp": say("View the water colour reference"),
    "art/palm-renders.webp": say("View palm renders"),
    "art/dune-campsite.webp": say("View the dune campsite"),
    "art/airport-terminals.webp": say("View airport terminals"),
    "art/landscape-features.webp": say("View landscape features"),
    "art/port-renders.webp": say("View 8K piers and towers"),
    "art/menu-symbols.webp": say("View all menu icons"),
    "art/utility-wildlife-animations.webp": say("View 896 × 896 wildlife and utility renders"),
    "art/island-activities.webp": say("View 1240 × 640 sport and marine renders"),
    "art/fleet-renders.webp": say("View 640 × 640 transport renders"),
    "art/auctioneer.webp": say("View auctioneer portrait (1024 × 1536)"),
    "art/news-presenter.webp": say("View news presenter portrait (1254 × 1254)"),
    "art/moai.webp": say("View the landmark triptych"),
    "art/stone-circle.webp": say("View the landmark triptych"),
    "art/lattice-tower.webp": say("View the landmark triptych"),
    "art/liberty-statue.webp": say("View the landmark triptych"),
    "art/leaning-tower.webp": say("View the landmark triptych"),
    "art/sphinx.webp": say("View the landmark triptych"),
    "art/pyramid.webp": say("View the landmark triptych"),
    "art/brandenburg-gate.webp": say("View the landmark triptych"),
    "art/clock-tower.webp": say("View the landmark triptych"),
  })[row.detailSource] || say("View individual artwork");
  for (const link of dialog.querySelectorAll(".render-sheet")) link.remove();
  const renderSheets = Object.entries(row.renderSheets || {}).filter(([, path]) => path !== "art/landmark-renders.webp");
  if (row.path === "GRAFIK/GFXHAUS9.BMP") {
    detailSource.parentElement.append(create("a", {
      className: "render-sheet", href: "?landmark=35", textContent: say("Browse individual landmarks"),
    }));
  }
  for (const [label, path] of renderSheets) {
    detailSource.parentElement.append(create("a", {
      className: "render-sheet", href: url(path), target: "_blank", rel: "noopener", textContent: say(label),
    }));
  }
  clearMedia();
  const shots = film ? openingShots(row) : undefined;
  const hasArtwork = row.source || shots;
  const compareArtwork = Boolean(hasArtwork && row.file && ["bmp", "ico", "avi"].includes(row.kind));
  dialog.classList.toggle("compare-artwork", compareArtwork);
  if (!dialog.open) dialog.showModal();
  if (film) {
    media.append(filmPreview(row, title, shots, startTime, linkToTime));
    return;
  }
  if (row.design) {
    media.append(create("img", {src: url(row.preview), alt: say("Terrain design for {path}", { path: row.path })}));
    return;
  }
  if (!row.file || row.kind === "score") return;
  const path = url(row.preview || row.file);
  if (["bmp", "ico"].includes(row.kind)) {
    const gameSource = row.comparisonPreview ? url(row.comparisonPreview) : path;
    const gamePreview = create("img", {src: gameSource, alt: say("Game-size preview of {path}", { path: row.path })});
    if (compareArtwork) {
      const artwork = create("img", {alt: say("Full-resolution artwork for {path}", { path: row.path })});
      let artworkPanel;
      if (renderSheets.length) {
        const sources = new Map([[row.source, say("Default artwork")], ...renderSheets.map(([label, path]) => [path, say(label)])]);
        if (row.detailSource && !sources.has(row.detailSource)) {
          const name = detailSource.textContent.replace(/^View (the )?| ansehen$/g, "");
          sources.set(row.detailSource, name[0].toUpperCase() + name.slice(1));
        }
        artworkPanel = artworkSwitcher(artwork, master, sources);
      } else {
        artwork.src = url(row.source);
        artworkPanel = previewPanel(say("Full-resolution artwork"), artwork);
      }
      const comparison = create("div", {className: "artwork-comparison"});
      const gamePanel = previewPanel(say("Game-size preview"), gamePreview);
      let toggle;
      if (row.comparisonPreview) comparison.classList.add("animation-sheets");
      if (row.comparisonTruecolor) {
        const frame = gamePanel.querySelector(".preview-frame");
        frame.classList.add("assembled-sprites");
        frame.setAttribute("role", "region");
        frame.setAttribute("aria-label", say("Game-size sprite gallery"));
        frame.tabIndex = 0;
      }
      const truecolor = row.comparisonTruecolor || (!row.comparisonPreview && row.truecolor);
      if (truecolor) {
        toggle = create("input", {type: "checkbox", checked: true});
        const label = document.createElement("label");
        label.append(toggle, ` ${say("24-bit color")}`);
        gamePanel.querySelector("figcaption").append(label);
        gamePreview.src = url(truecolor);
        toggle.onchange = () => { gamePreview.src = toggle.checked ? url(truecolor) : gameSource; };
      }
      stopAnimation = scenePreview(row, gamePanel, gamePreview, toggle);
      comparison.append(artworkPanel, gamePanel);
      media.append(comparison);
      if (row.path === "GRAFIK/FONT.BMP") {
        try {
          await fontPreview(comparison, artwork, gamePreview);
        } catch {
          comparison.before(create("p", {textContent: say("Font sample unavailable.")}));
        }
      }
    } else {
      media.append(gamePreview);
    }
  } else if (["mid", "wav"].includes(row.kind)) {
    const comparison = create("div", {className: "artwork-comparison audio-comparison"});
    const clips = [[say("Lossless master"), url(row.source)], [row.kind === "mid" ? say("Score preview") : say("Game audio"), path]];
    for (const [label, src] of clips) {
      const player = create("audio", {src, controls: true, preload: "metadata"});
      player.setAttribute("aria-label", label);
      comparison.append(previewPanel(label, player));
    }
    media.append(comparison);
  } else {
    const text = create("pre", {textContent: say("Loading preview…")});
    media.append(text);
    try {
      const response = await fetch(path);
      if (!response.ok) throw Error(response.status);
      text.textContent = new TextDecoder("windows-1252").decode(await response.arrayBuffer());
    } catch {
      text.textContent = say("Preview unavailable.");
    }
  }
}

// The address of an entry. Edition and folder are named only where the file name alone is not enough.
function addressOf(row) {
  const name = base(row.path);
  const others = rows.filter((other) => base(other.path) === name);
  const params = {asset: name};
  if (others[0] !== row) {
    params.edition = row.edition;
    if (others.find((other) => other.edition === row.edition) !== row) params.bank = filmBank(row);
  }
  return params;
}

export function openRow(row, list, hash, startTime) {
  shelf = list;
  returnHash = hash;
  if (row.kind === "avi") {
    openFilms(row, startTime);
    return;
  }
  visit(addressOf(row));
  return details(row);
}

// Open what an address names: ?asset= with edition, bank and t, ?films or ?font. False when nothing fits.
export async function openAsset(params, hash = "") {
  rows = await loadCatalog();
  const films = Object.keys(filmNames).map((name) => rows.find((row) => row.kind === "avi" && filmName(row) === name));
  const others = rows.filter((row) => row.kind !== "avi");
  const [asset, edition, bank] = ["asset", "edition", "bank"].map((name) => params.get(name));
  if (asset === null && params.has("films")) {
    shelf = films;
    returnHash = hash;
    openFilms();
    return true;
  }
  const row = asset === null ? params.has("font") && rows.find(({path}) => path === "GRAFIK/FONT.BMP") :
    [edition, "Shared"].map((wanted) => rows.find((entry) => base(entry.path) === asset &&
      (!edition || entry.edition === wanted) && (!bank || filmBank(entry) === bank))).find(Boolean);
  if (!row) return false;
  const time = Number(params.get("t"));
  await openRow(row, row.kind === "avi" ? films : others, hash, time > 0 && Number.isSafeInteger(Math.round(time * 1000)) ? time : 0);
  return true;
}

function step(by) {
  if (shelf.length < 2) return;
  let at = shelf.indexOf(current);
  if (at < 0) at = shelf.findIndex((row) => row.kind === "avi" && filmName(row) === filmName(current));
  openRow(shelf[(at + by + shelf.length) % shelf.length], shelf, returnHash);
}
byId("file-back").onclick = () => step(-1);
byId("file-on").onclick = () => step(1);
dialog.addEventListener("keydown", (event) => {
  const by = {ArrowLeft: -1, ArrowRight: 1}[event.key];
  if (!by || event.defaultPrevented || event.altKey || event.ctrlKey || event.metaKey) return;
  if (event.target.closest("input, select, audio, video, .preview-frame[tabindex]")) return;
  event.preventDefault();
  step(by);
});
dialog.addEventListener("close", () => {
  if (dialog.open) return;
  stopAnimation?.();
  stopAnimation = undefined;
  clearMedia();
  leave(returnHash);
});
