const byId = (id) => document.getElementById(id);
const remoteAssets = {};
const url = (path) => remoteAssets[path] || "../" + path.split("/").map(encodeURIComponent).join("/");
const create = (tag, props) => Object.assign(document.createElement(tag), props);
const pageSize = 36;
const dialog = byId("detail");
const media = byId("media");
const labels = {
  bmp: "Bitmap", ico: "Icon", wav: "Audio", mid: "MIDI", avi: "Video",
  txt: "Text", dat: "Data table", map: "Map", his: "Scenario", score: "Score table",
};
let rows = [];
let page = 0;
let stopAnimation;
let filmReturnUrl;

const filmSubjects = {
  Openings: {
    titel: "The pilot arrives",
    sunflow: "Studio opening",
  },
  News: {
    haitauch: "A dive off the beach",
    miss: "The contestant",
    oel: "Soap on the avenue",
    piranhas: "Piranhas",
    pleite: "The puzzled beachgoer",
    ratten: "Rats at the hotel",
    saufbier: "Beer break at the building site",
    spreng: "The suitcase in the hall",
    stink: "The green fumes",
    surfwm: "The approaching windsurfer",
    tennis: "The fall on the court",
    tuschel: "A quiet tip",
  },
  Endings: {
    abende: "A pilot’s farewell",
    abgeld: "A dive into gold",
    abking: "The island crown",
    ableute: "A flyover at the beach",
    abluxus: "Through town in a convertible",
    aboeko: "Under the palms",
    abpleite: "The money daydream",
    abrente: "Retirement on the porch",
    absurfer: "Windsurfers on the horizon",
    abbbonly: "The house call",
    abcamper: "The island campsite",
    abchalle: "The beachside meeting",
    abfries: "The farmer and the cow",
    abhurry: "Island News forecast",
    abprwund: "Visitors at the stone heads",
  },
};
const filmNames = Object.assign({}, ...Object.values(filmSubjects));
const filmBanks = {FILMHI: "High (FILMHI)", FILMLO: "Low (FILMLO)"};
const filmName = (row) => row.path.split("/").at(-1).replace(/\.avi$/i, "").toLowerCase();
const filmBank = (row) => row.path.split("/")[0];

const resortTour = {
  estuary: "Coastal estuary",
  sailing: "Sailing the bay",
  reef: "Reef garden",
  lagoon: "Lagoon landing",
  terrace: "Reef terrace",
  ferry: "Closing ferry",
  coastal_title: "Coastal title",
  aerial: "Morning aerial",
  port: "Grand port",
  grass_strip: "Grass airfield",
  flyby: "Airstrip flyby",
  crossing: "Bay crossing",
  airstrip_title: "Airstrip title",
};

const introArtworkNames = {
  ...resortTour,
  sunset: "Sunset",
  seabird: "Seabird",
  headland: "Headland",
  afterglow: "Afterglow",
  solar: "Solar surface",
  eclipse: "Eclipse",
  corona: "Corona",
  starlight: "Starlight",
  solar_title: "Solar title",
  horizon: "On the horizon",
  pilot: "The pilot",
  approach: "Head-on approach",
  lookout: "Through the binoculars",
  bank: "Banking turn",
  beach: "Beach landing",
  arrival_title: "Arrival title",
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
  const reference = {title, still: row.source, label: "Concept painting"};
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

function openFilms(initial, updateUrl = false, initialTime = 0) {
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
  subject.value = filmName(initial || films.find(row => filmName(row) === "titel") || films[0]);
  let preferredEdition = initial?.edition === "English" ? "English" : "German";
  let preferredBank = initial ? filmBank(initial) : "FILMHI";
  const returnUrl = new URL(location.href);
  if (!updateUrl) {
    for (const key of ["asset", "edition", "bank", "films", "t"]) returnUrl.searchParams.delete(key);
  }
  filmReturnUrl = returnUrl.href;

  function update(startTime = 0) {
    const family = films.filter(row => filmName(row) === subject.value);
    const editions = [...new Set(family.map(row => row.edition))];
    edition.replaceChildren(...editions.map(value => new Option(value === "Shared" ? "Both editions" : value, value)));
    edition.value = editions.includes(preferredEdition) ? preferredEdition : editions[0];
    edition.disabled = editions.length < 2;
    const variants = family.filter(row => row.edition === edition.value);
    const banks = [...new Set(variants.map(filmBank))];
    bank.replaceChildren(...banks.map(value => new Option(filmBanks[value] || value, value)));
    bank.value = banks.includes(preferredBank) ? preferredBank : banks[0];
    bank.disabled = banks.length < 2;
    const row = variants.find(row => filmBank(row) === bank.value);
    const params = new URLSearchParams({asset: row.path.split("/").at(-1), edition: row.edition, bank: bank.value});
    function linkToTime(time) {
      const seconds = Number(time.toFixed(3));
      if (seconds > 0) params.set("t", seconds);
      else params.delete("t");
      permalink.href = `?${params}`;
      permalink.textContent = params.has("t") ? `Link to ${filmTime(time)}` : "Link to this version";
    }
    linkToTime(startTime);
    details(row, startTime, linkToTime);
  }

  function selectFilm() {
    update();
    history.replaceState(null, "", permalink.href);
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
    history.replaceState(null, "", permalink.href);
    const next = byId("film-playback");
    next.muted = player.muted;
    next.volume = player.volume;
    next.playbackRate = player.playbackRate;
    if (comparing) byId("compare-motion").click();
    if (playing) next.play().catch(() => {});
  };
  update(initialTime);
  if (updateUrl) history.replaceState(null, "", initial ? permalink.href : "?films");
}

// Native destination rectangles and patch origins from AUKTION and MONITOR.
const sceneAnimations = {
  "GRAFIK/AUKTBILD.BMP": {
    label: "Auctioneer",
    sheet: "GRAFIK/AUKTANIM.BMP",
    illustrationY: 42,
    illustrations: {
      OSTER: "Moai statues", STONE: "Stonehenge", EIFEL: "Eiffel Tower",
      FREI: "Statue of Liberty", SCHIEF: "Leaning Tower", SPHINX: "Sphinx",
      PYRAMI: "Maya Pyramid", BRANDEN: "Brandenburg Gate", BIGBEN: "Big Ben",
      SURFWM: "Surfing championship",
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
    label: "News presenter",
    sheet: "GRAFIK/TVANIM.BMP",
    illustrationY: 72,
    illustrations: {
      SAPIRANH: "Piranha report", PIRANISZ: "Piranha incident",
      SAHAI: "Shark scare", SURFWM: "Surfing championship", HAI: "Shark sighting",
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
  const error = create("p", {className: "preview-error", textContent: "Preview unavailable.", hidden: true});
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
  nav.setAttribute("aria-label", "Opening shots");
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
  nav.append(create("h3", {textContent: "Opening shots"}), list);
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
  const label = create("span", {textContent: "Full-resolution artwork"});
  const size = create("span", {className: "preview-size"});
  caption.append(label, size);
  const frame = create("div", {className: "preview-frame"});
  const inspect = create("a", {className: "artwork-inspect", target: "_blank", rel: "noopener", hidden: true});
  const status = create("p", {className: "preview-error", hidden: true});
  frame.append(inspect, status);
  const actions = create("div", {className: insert ? "film-artwork-actions film-insert-actions" : "film-artwork-actions"});
  const hdClip = create("a", {
    className: "film-motion", textContent: "Play HD shot", target: "_blank", rel: "noopener", hidden: !insert,
  });
  let selected = -1;
  let fullFilm = Boolean(insert && insert.frameTime === 0);
  const renderLabel = () => fullFilm ? "HD film still" : "HD insert still";
  if (insert) {
    const jump = create("button", {type: "button", className: "preview-playback", textContent: "Jump to insert"});
    jump.onclick = () => { player.currentTime = insert.frameTime; };
    jump.setAttribute("aria-controls", "film-playback film-artwork");
    hdClip.href = url(insert.motion);
    function updateFilmControls() {
      fullFilm = insert.frameTime === 0 && (!Number.isFinite(player.duration) ||
        insert.endFrameTime >= player.duration - insert.frameDuration);
      jump.hidden = fullFilm;
      hdClip.textContent = fullFilm ? "Play HD film" : "Play HD insert";
      hdClip.setAttribute("aria-label", `${hdClip.textContent} (opens in a new tab)`);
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
    master.textContent = "View concept painting";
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
    const previewLabel = shot.label || (insert ? renderLabel() : motion ? "HD still" : "Full-resolution artwork");
    label.textContent = `${previewLabel} · ${title}`;
    size.textContent = "";
    inspect.href = url(still);
    if (chapters) master.href = inspect.href;
    inspect.setAttribute("aria-label", `Open ${title} (${previewLabel.toLowerCase()}) in a new tab`);
    if (chapters) {
      hdClip.hidden = !motion;
      if (motion) {
        hdClip.href = url(motion);
        hdClip.setAttribute("aria-label", `Play HD shot: ${title} (opens in a new tab)`);
      }
    }
    const lowResolution = Boolean(thumbnail && thumbnail !== still);
    inspect.hidden = !lowResolution;
    status.hidden = lowResolution;
    status.textContent = "Loading artwork…";
    if (lowResolution) inspect.replaceChildren(create("img", {alt: title, src: url(thumbnail)}));
    const image = await load(shot);
    if (!active || index !== selected) return;
    inspect.hidden = !image;
    if (chapters) master.hidden = !image;
    status.hidden = Boolean(image);
    status.textContent = "Preview unavailable.";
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
    id: "compare-motion", type: "button", className: "preview-playback", textContent: "Compare motion",
  });
  toggle.setAttribute("aria-pressed", "false");
  actions.prepend(toggle);
  const hd = create("video", {muted: true, playsInline: true});
  const panel = previewPanel("HD motion master", hd);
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
  const filmPanel = previewPanel("Game film", player);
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
    inspect.setAttribute("aria-label", `Open full-resolution artwork for ${title} in a new tab`);
    const artwork = create("img", {src: inspect.href, alt: `Illustration for ${title}`});
    comparison.append(previewPanel("Full-resolution artwork", artwork, inspect));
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
  const panel = previewPanel("Full-resolution artwork", artwork, inspect);
  const select = document.createElement("select");
  for (const [path, label] of sources) select.add(create("option", {value: path, textContent: label}));
  const caption = panel.querySelector("figcaption");
  const frame = panel.querySelector(".preview-frame");
  frame.id = "artwork-sheet";
  select.setAttribute("aria-controls", frame.id);
  const label = create("label", {className: "artwork-select", textContent: "Artwork sheet"});
  label.append(select);
  caption.append(label);
  select.onchange = () => {
    const title = sources.get(select.value);
    master.href = inspect.href = url(select.value);
    artwork.alt = title;
    inspect.setAttribute("aria-label", `Open ${title} at full resolution in a new tab`);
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

  const play = create("button", {type: "button", className: "preview-playback", textContent: "Play animation"});
  const canvas = create("canvas", {id: "scene-preview", className: "scene-preview", hidden: true});
  canvas.setAttribute("role", "img");
  play.setAttribute("aria-controls", canvas.id);
  const illustrations = new Map();
  const select = document.createElement("select");
  select.add(create("option", {value: "", textContent: "None"}));
  for (const [name, label] of Object.entries(scene.illustrations)) {
    const asset = findAsset(`GRAFIK/${name}.BMP`);
    if (!asset?.file) continue;
    illustrations.set(name, asset);
    select.add(create("option", {value: name, textContent: label}));
  }
  select.setAttribute("aria-controls", canvas.id);
  const label = create("label", {className: "preview-illustration", textContent: "Illustration"});
  label.append(select);
  const status = create("span", {className: "preview-error"});
  status.setAttribute("role", "status");
  panel.querySelector("figcaption").append(play, label, status);
  panel.querySelector(".preview-frame").append(canvas);

  let timer, playing = false, generation = 0, tick = 0;
  function pause() {
    playing = false;
    clearInterval(timer);
    play.textContent = "Play animation";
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
      const description = illustration ? ` with ${select.selectedOptions[0].textContent}` : "";
      canvas.setAttribute("aria-label", `${scene.label}${description} at game size`);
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
      status.textContent = illustration ? "Illustrated preview unavailable." : "Animation unavailable.";
    }
  }

  play.onclick = () => {
    if (playing) {
      pause();
      return;
    }
    playing = true;
    play.textContent = "Pause animation";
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
  const label = create("label", {textContent: "Try the game font", className: "font-sample"});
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
      canvas.style.width = (width + 4) * (scale === 1 ? 1 : 2) + "px";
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
    hint.textContent = missing ? "Unsupported characters appear as spaces." : "";
  };
  input.oninput();
}

async function details(row, startTime, linkToTime) {
  stopAnimation?.();
  stopAnimation = undefined;
  const film = row.kind === "avi";
  const title = film ? filmNames[filmName(row)] || row.path.split("/").at(-1) : row.path;
  byId("file-title").textContent = title;
  byId("file-meta").textContent = film ?
    `${row.edition === "Shared" ? "Both editions" : row.edition} · ${row.path}` :
    `${row.edition} · ${labels[row.kind]} · ${row.status}`;
  byId("film-controls").hidden = byId("film-permalink").hidden = !film;
  dialog.classList.toggle("film-detail", film);
  byId("method").textContent = row.method || "Replacement pending.";
  const download = byId("download");
  const downloadable = row.file || row.design;
  download.hidden = !downloadable;
  if (downloadable) download.href = url(downloadable);
  const remoteDownload = remoteAssets[downloadable];
  download.onclick = remoteDownload ? async (event) => {
    event.preventDefault();
    try {
      const response = await fetch(remoteDownload);
      if (!response.ok) throw Error(response.status);
      const src = URL.createObjectURL(await response.blob());
      create("a", {href: src, download: downloadable.split("/").at(-1)}).click();
      setTimeout(() => URL.revokeObjectURL(src), 1000);
    } catch {
      location.href = remoteDownload;
    }
  } : null;
  download.textContent = film ? "Download native AVI" : row.file ? "Download native file" : "Download terrain design";
  const master = byId("master");
  master.hidden = !row.source;
  if (row.source) {
    master.href = url(row.source);
    master.textContent = ["mid", "wav"].includes(row.kind) ? "Open lossless audio" : "View full-resolution artwork";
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
    "art/medals.webp": "View medals and slider grip",
    "art/scroll-rail.webp": "View the 8K scroll rail",
    "art/coast.webp": "View the 8K beach and rock sheet",
    "art/grass.webp": "View the 8K grass render",
    "art/terrain-materials.webp": "View the water colour reference",
    "art/palm-renders.webp": "View palm renders",
    "art/dune-campsite.webp": "View the dune campsite",
    "art/airport-terminals.webp": "View airport terminals",
    "art/landscape-features.webp": "View landscape features",
    "art/port-renders.webp": "View 8K piers and towers",
    "art/menu-symbols.webp": "View all menu icons",
    "art/utility-wildlife-animations.webp": "View 896 × 896 wildlife and utility renders",
    "art/island-activities.webp": "View 1240 × 640 sport and marine renders",
    "art/fleet-renders.webp": "View 640 × 640 transport renders",
    "art/auctioneer.webp": "View auctioneer portrait (1024 × 1536)",
    "art/news-presenter.webp": "View news presenter portrait (1254 × 1254)",
    "art/moai.webp": "View the landmark triptych",
    "art/stone-circle.webp": "View the landmark triptych",
    "art/lattice-tower.webp": "View the landmark triptych",
    "art/liberty-statue.webp": "View the landmark triptych",
    "art/leaning-tower.webp": "View the landmark triptych",
    "art/sphinx.webp": "View the landmark triptych",
    "art/pyramid.webp": "View the landmark triptych",
    "art/brandenburg-gate.webp": "View the landmark triptych",
    "art/clock-tower.webp": "View the landmark triptych",
  })[row.detailSource] || "View individual artwork";
  dialog.querySelectorAll(".render-sheet").forEach(link => link.remove());
  const renderSheets = Object.entries(row.renderSheets || {}).filter(([, path]) => path !== "art/landmark-renders.webp");
  if (row.path === "GRAFIK/GFXHAUS9.BMP") {
    detailSource.parentElement.append(create("a", {
      className: "render-sheet", href: "?landmark=35", textContent: "Browse individual landmarks",
    }));
  }
  for (const [label, path] of renderSheets) {
    detailSource.parentElement.append(create("a", {
      className: "render-sheet", href: url(path), target: "_blank", rel: "noopener", textContent: label,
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
    media.append(create("img", {src: url(row.preview), alt: `Terrain design for ${row.path}`}));
    return;
  }
  if (!row.file || row.kind === "score") return;
  const path = url(row.preview || row.file);
  if (["bmp", "ico"].includes(row.kind)) {
    const gameSource = row.comparisonPreview ? url(row.comparisonPreview) : path;
    const gamePreview = create("img", {src: gameSource, alt: `Game-size preview of ${row.path}`});
    if (compareArtwork) {
      const artwork = create("img", {alt: `Full-resolution artwork for ${row.path}`});
      let artworkPanel;
      if (renderSheets.length) {
        const sources = new Map([[row.source, "Default artwork"], ...renderSheets.map(([label, path]) => [path, label])]);
        if (row.detailSource && !sources.has(row.detailSource)) {
          const name = detailSource.textContent.replace(/^View (the )?/, "");
          sources.set(row.detailSource, name[0].toUpperCase() + name.slice(1));
        }
        artworkPanel = artworkSwitcher(artwork, master, sources);
      } else {
        artwork.src = url(row.source);
        artworkPanel = previewPanel("Full-resolution artwork", artwork);
      }
      const comparison = create("div", {className: "artwork-comparison"});
      const gamePanel = previewPanel("Game-size preview", gamePreview);
      let toggle;
      if (row.comparisonPreview) comparison.classList.add("animation-sheets");
      if (row.comparisonTruecolor) {
        const frame = gamePanel.querySelector(".preview-frame");
        frame.classList.add("assembled-sprites");
        frame.setAttribute("role", "region");
        frame.setAttribute("aria-label", "Game-size sprite gallery");
        frame.tabIndex = 0;
      }
      const truecolor = row.comparisonTruecolor || (!row.comparisonPreview && row.truecolor);
      if (truecolor) {
        toggle = create("input", {type: "checkbox", checked: true});
        const label = document.createElement("label");
        label.append(toggle, " 24-bit color");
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
          comparison.before(create("p", {textContent: "Font sample unavailable."}));
        }
      }
    } else {
      media.append(gamePreview);
    }
  } else if (["mid", "wav"].includes(row.kind)) {
    const comparison = create("div", {className: "artwork-comparison audio-comparison"});
    const clips = [["Lossless master", url(row.source)], [row.kind === "mid" ? "Score preview" : "Game audio", path]];
    for (const [label, src] of clips) {
      const player = create("audio", {src, controls: true, preload: "metadata"});
      player.setAttribute("aria-label", label);
      player.onplay = () => {
        for (const other of comparison.querySelectorAll("audio")) if (other !== player) other.pause();
      };
      comparison.append(previewPanel(label, player));
    }
    media.append(comparison);
  } else {
    const text = create("pre", {textContent: "Loading preview…"});
    media.append(text);
    try {
      const response = await fetch(path);
      if (!response.ok) throw Error(response.status);
      text.textContent = new TextDecoder("windows-1252").decode(await response.arrayBuffer());
    } catch {
      text.textContent = "Preview unavailable.";
    }
  }
}

function render() {
  const query = byId("search").value.trim().toLowerCase();
  const edition = byId("edition").value;
  const kind = byId("kind").value;
  const status = byId("status").value;
  const matches = rows.filter((row) =>
    row.path.toLowerCase().includes(query) &&
    (!edition || row.edition === edition || row.edition === "Shared") &&
    (!kind || row.kind === kind) && (!status || row.status === status));
  const pageCount = Math.max(1, Math.ceil(matches.length / pageSize));
  byId("summary").textContent = matches.length ?
    `${matches.length} assets · ${matches.filter((row) => row.status === "draft").length} drafts` :
    "No matches. Change your search or filters.";
  byId("pages").hidden = pageCount < 2;
  byId("prev").disabled = page === 0;
  byId("next").disabled = page >= pageCount - 1;
  byId("page").textContent = `${page + 1} / ${pageCount}`;
  byId("grid").replaceChildren(...matches.slice(page * pageSize, (page + 1) * pageSize).map((row) => {
    const card = create("button", {type: "button", className: "card"});
    const figure = create("span", {className: "figure"});
    const image = row.poster || (row.design && row.preview) || (row.kind === "bmp" && row.preview) || (row.kind === "ico" && row.file);
    figure.append(image ? create("img", {src: url(image), loading: "lazy", alt: ""}) :
      create("span", {className: "format", textContent: labels[row.kind]}));
    const info = create("span", {className: "info"});
    info.append(create("strong", {textContent: row.path.split("/").at(-1)}),
      create("small", {textContent: `${row.path.includes("/") ? row.path.split("/")[0] + " · " : ""}${row.edition}`}),
      create("span", {className: `status ${row.status}`, textContent: row.status === "draft" ? "Draft" : "Missing"}));
    card.append(figure, info);
    card.addEventListener("click", () => row.kind === "avi" && row.file ? openFilms(row, true) : details(row));
    const item = create("li");
    item.append(card);
    return item;
  }));
}


const landmarks = [
  [29, "Moai statues", "moai"],
  [30, "Stonehenge", "stone-circle"],
  [60, "Eiffel Tower", "lattice-tower"],
  [35, "Statue of Liberty", "liberty-statue"],
  [37, "Leaning Tower of Pisa", "leaning-tower"],
  [108, "Great Sphinx", "sphinx"],
  [125, "Maya Pyramid", "pyramid"],
  [126, "Brandenburg Gate", "brandenburg-gate"],
  [110, "Big Ben", "clock-tower"],
];

function setupLandmarks() {
  const viewer = byId("landmark-detail");
  const picker = byId("landmark-picker");
  const model = byId("landmark-model");
  const crop = byId("landmark-crop");
  const viewport = byId("landmark-viewport");
  const native = byId("landmark-native");
  const hd = byId("landmark-hd");
  const zoom = byId("landmark-zoom");
  let returnUrl;

  function centerViewport() {
    viewport.scrollTo((viewport.scrollWidth - viewport.clientWidth) / 2,
      (viewport.scrollHeight - viewport.clientHeight) / 2);
  }

  function select(index) {
    const [id, title, triptych] = landmarks[index];
    byId("landmark-name").textContent = title;
    const previous = picker.querySelector("[aria-current]");
    previous?.removeAttribute("aria-current");
    buttons[index].setAttribute("aria-current", "true");
    const pickerBox = picker.getBoundingClientRect();
    const cardBox = buttons[index].getBoundingClientRect();
    if (cardBox.left < pickerBox.left) picker.scrollLeft += cardBox.left - pickerBox.left;
    else if (cardBox.right > pickerBox.right) picker.scrollLeft += cardBox.right - pickerBox.right;
    crop.style.setProperty("--cell-column", index % 3);
    crop.style.setProperty("--cell-row", Math.floor(index / 3));
    model.alt = title;
    native.alt = `Native sprite for ${title}`;
    hd.alt = `HD sprite for ${title}`;
    native.src = url(`browser/previews/landmarks/${id}.png`);
    hd.src = url(`browser/previews/landmarks/${id}@2x.png`);
    byId("landmark-triptych").href = url(`art/${triptych}.webp`);
    byId("landmark-permalink").href = `?landmark=${id}`;
    centerViewport();
  }

  const buttons = landmarks.map(([id, title], index) => {
    const button = create("button", {className: "landmark-card", type: "button"});
    button.setAttribute("aria-controls", "landmark-comparison");
    button.onclick = () => {
      select(index);
      history.replaceState(null, "", `?landmark=${id}`);
    };
    const thumb = create("img", {
      alt: "", width: 192, height: 224, decoding: "async",
    });
    button.append(thumb, create("span", {textContent: title}));
    const item = create("li");
    item.append(button);
    picker.append(item);
    return button;
  });

  function open(id, updateUrl) {
    const index = landmarks.findIndex(([kind]) => id === String(kind));
    if (index === -1) return false;
    if (!viewer.open) {
      const home = new URL(location.href);
      home.searchParams.delete("landmark");
      returnUrl = home.href;
      viewer.showModal();
      model.src = url("art/landmark-renders.webp");
      for (const [index, [kind]] of landmarks.entries()) {
        buttons[index].querySelector("img").src = url(`browser/previews/landmarks/${kind}.png`);
      }
    }
    select(index);
    if (updateUrl) history.replaceState(null, "", `?landmark=${id}`);
    return true;
  }

  picker.addEventListener("keydown", event => {
    const index = buttons.indexOf(event.target);
    if (index === -1) return;
    const next = {ArrowLeft: index - 1, ArrowRight: index + 1, Home: 0, End: buttons.length - 1}[event.key];
    if (next === undefined) return;
    event.preventDefault();
    buttons[Math.max(0, Math.min(next, buttons.length - 1))].focus();
  });
  zoom.onclick = () => {
    const zoomed = viewport.classList.toggle("zoom-landmark");
    zoom.textContent = zoomed ? "Fit model" : "Actual pixels";
    zoom.setAttribute("aria-pressed", String(zoomed));
    centerViewport();
  };
  viewer.addEventListener("close", () => {
    if (viewer.open) return;
    if (viewport.classList.contains("zoom-landmark")) zoom.click();
    history.replaceState(null, "", returnUrl);
  });
  document.addEventListener("click", event => {
    const link = event.target.closest("a[href^='?landmark=']");
    if (!link || link.id === "landmark-permalink" || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    const id = new URL(link.href).searchParams.get("landmark");
    if (open(id, true)) event.preventDefault();
  });
  return open(new URLSearchParams(location.search).get("landmark"), false);
}

function setupResortTour() {
  const gallery = byId("tour-gallery");
  const viewer = byId("tour-detail");
  const video = byId("tour-video");
  const directShot = new URLSearchParams(location.search).get("tour");
  let returnUrl;

  function openShot(shot, updateUrl) {
    if (!Object.hasOwn(resortTour, shot)) return;
    const title = resortTour[shot];
    const home = new URL(location.href);
    home.searchParams.delete("tour");
    home.hash = "resort-tour";
    returnUrl = home.href;
    byId("tour-shot-title").textContent = title;
    video.setAttribute("aria-label", title);
    video.poster = url(`browser/previews/cinema/${shot}.webp`);
    video.src = url(`art/cinema/${shot}.webm`);
    byId("tour-still").href = url(`art/cinema/${shot}.webp`);
    viewer.showModal();
    if (updateUrl) history.replaceState(null, "", `?tour=${shot}#resort-tour`);
  }

  for (const [shot, title] of Object.entries(resortTour)) {
    const card = create("a", {className: "tour-card", href: `?tour=${shot}#resort-tour`});
    card.setAttribute("aria-haspopup", "dialog");
    const image = create("img", {
      src: url(`browser/previews/cinema/${shot}.webp`), alt: "", loading: "lazy", decoding: "async",
      width: 320, height: 240,
    });
    card.append(image, create("span", {className: "tour-card-title", textContent: title}));
    card.onclick = event => {
      if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      openShot(shot, true);
    };
    const item = create("li");
    item.append(card);
    gallery.append(item);
  }

  viewer.addEventListener("close", () => {
    if (viewer.open) return;
    video.pause();
    video.removeAttribute("src");
    video.load();
    history.replaceState(null, "", returnUrl);
  });
  openShot(directShot, false);
  return viewer.open;
}

const landmarkIsOpen = setupLandmarks();
const tourIsOpen = setupResortTour();

byId("filters").addEventListener("submit", (event) => event.preventDefault());
byId("filters").addEventListener("input", () => { page = 0; render(); });
byId("prev").addEventListener("click", () => { page--; render(); });
byId("next").addEventListener("click", () => { page++; render(); });
byId("films-link").addEventListener("click", (event) => {
  if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey || !rows.length) return;
  event.preventDefault();
  openFilms(undefined, true);
});
dialog.addEventListener("close", () => {
  if (dialog.open) return;
  stopAnimation?.();
  stopAnimation = undefined;
  clearMedia();
  if (filmReturnUrl) {
    history.replaceState(null, "", filmReturnUrl);
    filmReturnUrl = undefined;
  }
});

try {
  const response = await fetch("../catalog.json");
  if (!response.ok) throw Error(response.status);
  rows = await response.json();
  for (const edition of ["German", "English", "Shared"]) byId("edition").add(new Option(edition, edition));
  for (const [kind,label] of Object.entries(labels)) byId("kind").add(new Option(label, kind));
  render();
  const params = new URLSearchParams(location.search);
  const asset = params.get("asset");
  const edition = params.get("edition");
  const bank = params.get("bank");
  const selected = asset !== null ? rows.find(row => row.path.split("/").at(-1) === asset &&
    (!edition || row.edition === edition) && (!bank || filmBank(row) === bank)) :
    params.has("font") ? rows.find(row => row.path === "GRAFIK/FONT.BMP") : undefined;
  const time = Number(params.get("t"));
  const startTime = time > 0 && Number.isSafeInteger(Math.round(time * 1000)) ? time : 0;
  if (!tourIsOpen && !landmarkIsOpen) {
    if (selected?.kind === "avi") openFilms(selected, false, startTime);
    else if (params.has("films")) openFilms();
    else if (selected) await details(selected);
  }
} catch {
  byId("summary").textContent = "Catalog unavailable. Serve the repository over HTTP to use the browser.";
}
