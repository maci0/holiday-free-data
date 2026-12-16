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
    titel: "Morning on the Bay",
    sunflow: "Sun Over the Reef",
  },
  News: {
    haitauch: "Shark sighting",
    miss: "Seaside pageant",
    oel: "Oil spill",
    piranhas: "Piranhas",
    pleite: "Resort closure",
    ratten: "Rats at the resort",
    saufbier: "Work stoppage",
    spreng: "Security cordon",
    stink: "Hotel disturbance",
    surfwm: "Windsurfing finals",
    tennis: "Tennis final",
    tuschel: "Hotel investigation",
  },
  Endings: {
    abende: "The last ferry",
    abgeld: "Trade at the pier",
    abking: "The island crown",
    ableute: "The guest book",
    abluxus: "Reef view",
    aboeko: "The protected lagoon",
    abpleite: "Resort bankruptcy",
    abrente: "Harbor retirement",
    absurfer: "West Wind",
    abbbonly: "Breakfast at the pier",
    abcamper: "Tents in the dunes",
    abchalle: "The far shore",
    abfries: "Light on the headland",
    abhurry: "Before the tide turns",
    abprwund: "Word travels",
  },
};
const filmNames = Object.assign({}, ...Object.values(filmSubjects));
const filmBanks = {FILMHI: "High (FILMHI)", FILMLO: "Low (FILMLO)"};
const filmName = (row) => row.path.split("/").at(-1).replace(/\.avi$/i, "").toLowerCase();
const filmBank = (row) => row.path.split("/")[0];

// Artwork changes in SUNFLOW_SHOTS and TITEL_SHOTS in scripts/film_intro_action.py.
const introShots = {
  sunflow: [[0, "resort-bay"], [9, "reef-view"], [13.25, "closing-ferry"], [17.5, "resort-bay"]],
  titel: [
    [0, "resort-bay"], [5.75, "news-grand-port"], [11, "news-hangar-airfield"],
    [16.5, "airstrip"], [24, "resort-bay"], [28.5, "reef-view"], [33, "airstrip"],
  ],
};
const introArtworkNames = {
  "resort-bay": "Resort bay",
  "reef-view": "Reef terrace",
  "closing-ferry": "Closing ferry",
  "news-grand-port": "Grand port",
  "news-hangar-airfield": "Grass airfield",
  airstrip: "Island airstrip",
};

function openFilms(initial, updateUrl = false) {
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
    for (const key of ["asset", "edition", "bank", "films"]) returnUrl.searchParams.delete(key);
  }
  filmReturnUrl = returnUrl.href;

  function update() {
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
    permalink.href = `?${params}`;
    details(row);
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
    selectFilm();
  };
  update();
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

function introArtwork(player, shots) {
  const panel = create("figure");
  const caption = create("figcaption");
  const label = create("span", {textContent: "Full-resolution artwork"});
  const size = create("span", {className: "preview-size"});
  caption.append(label, size);
  const frame = create("div", {className: "preview-frame"});
  const inspect = create("a", {className: "artwork-inspect", target: "_blank", rel: "noopener", hidden: true});
  const error = create("p", {className: "preview-error", textContent: "Preview unavailable.", hidden: true});
  frame.append(inspect, error);
  panel.append(caption, frame);

  const master = byId("master");
  master.hidden = true;
  const images = new Map();
  let active = true;
  let selected = -1;
  let frameRequest;

  function load(name) {
    if (!images.has(name)) {
      const image = create("img", {alt: introArtworkNames[name], src: url(`art/${name}.webp`)});
      images.set(name, {image, ready: image.decode().then(() => image, () => undefined)});
    }
    return images.get(name).ready;
  }

  async function showShot(time) {
    const index = shots.findLastIndex(([start]) => start <= time);
    if (index < 0 || index === selected) return;
    selected = index;
    const name = shots[index][1];
    const image = await load(name);
    if (!active || index !== selected) return;
    const title = introArtworkNames[name];
    label.textContent = `Full-resolution artwork · ${title}`;
    size.textContent = image ? `${image.naturalWidth} × ${image.naturalHeight}` : "";
    master.hidden = inspect.hidden = !image;
    error.hidden = Boolean(image);
    if (image) {
      inspect.replaceChildren(image);
      inspect.setAttribute("aria-label", `Open ${title} at full resolution in a new tab`);
      master.href = inspect.href = image.src;
    }
    if (shots[index + 1]) load(shots[index + 1][1]);
  }

  const update = () => showShot(player.currentTime);
  const seekEvents = ["seeking", "seeked"];
  for (const event of seekEvents) player.addEventListener(event, update);
  if (player.requestVideoFrameCallback) {
    const updateFrame = (_, frame) => {
      if (!player.seeking) showShot(frame.mediaTime);
      frameRequest = player.requestVideoFrameCallback(updateFrame);
    };
    frameRequest = player.requestVideoFrameCallback(updateFrame);
  } else {
    player.addEventListener("timeupdate", update);
  }
  update();
  stopAnimation = () => {
    active = false;
    for (const event of seekEvents) player.removeEventListener(event, update);
    player.removeEventListener("timeupdate", update);
    if (frameRequest !== undefined) player.cancelVideoFrameCallback(frameRequest);
    for (const {image} of images.values()) {
      if (!image.complete) image.removeAttribute("src");
    }
    images.clear();
  };
  return panel;
}

function filmPreview(row, title) {
  const shots = introShots[filmName(row)];
  const player = create("video", {
    src: url(row.preview || row.file), controls: true, playsInline: true, preload: "metadata",
  });
  if (row.poster && !shots) player.poster = url(row.poster);
  player.setAttribute("aria-label", `${title}, ${filmBank(row)}`);
  const filmPanel = previewPanel("Game film", player);
  player.addEventListener("loadedmetadata", () => {
    if (!Number.isFinite(player.duration)) return;
    const time = Math.round(player.duration);
    const size = filmPanel.querySelector(".preview-size");
    size.textContent += ` · ${Math.floor(time / 60)}:${String(time % 60).padStart(2, "0")}`;
  }, {once: true});
  const comparison = create("div", {className: "artwork-comparison film-comparison"});
  comparison.append(filmPanel);
  if (shots) {
    comparison.append(introArtwork(player, shots));
  } else if (row.source) {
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

async function details(row) {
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
  const renderSheets = Object.entries(row.renderSheets || {});
  for (const [label, path] of renderSheets) {
    detailSource.parentElement.append(create("a", {
      className: "render-sheet", href: url(path), target: "_blank", rel: "noopener", textContent: label,
    }));
  }
  clearMedia();
  const compareArtwork = Boolean(row.source && row.file && ["bmp", "ico", "avi"].includes(row.kind));
  dialog.classList.toggle("compare-artwork", compareArtwork);
  if (!dialog.open) dialog.showModal();
  if (film) {
    media.append(filmPreview(row, title));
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
  if (selected?.kind === "avi") openFilms(selected);
  else if (params.has("films")) openFilms();
  else if (selected) await details(selected);
} catch {
  byId("summary").textContent = "Catalog unavailable. Serve the repository over HTTP to use the browser.";
}
