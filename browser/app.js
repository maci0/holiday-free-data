const byId = (id) => document.getElementById(id);
const url = (path) => "../" + path.split("/").map(encodeURIComponent).join("/");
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

function previewPanel(label, asset) {
  const panel = document.createElement("figure");
  const caption = create("figcaption", {textContent: label});
  const size = create("span", {className: "preview-size"});
  const showSize = () => {
    const width = asset.naturalWidth || asset.videoWidth;
    const height = asset.naturalHeight || asset.videoHeight;
    if (width && height) size.textContent = `${width} × ${height}`;
  };
  asset.addEventListener("load", showSize, {once: true});
  asset.addEventListener("loadedmetadata", showSize, {once: true});
  asset.addEventListener("error", () => {
    asset.replaceWith(create("p", {className: "preview-error", textContent: "Preview unavailable."}));
  }, {once: true});
  caption.append(size);
  const frame = create("div", {className: "preview-frame"});
  frame.append(asset);
  panel.append(caption, frame);
  showSize();
  return panel;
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
  byId("file-title").textContent = row.path;
  byId("file-meta").textContent = `${row.edition} · ${labels[row.kind]} · ${row.status}`;
  byId("method").textContent = row.method || "Replacement pending.";
  const download = byId("download");
  const downloadable = row.file || row.design;
  download.hidden = !downloadable;
  if (downloadable) download.href = url(downloadable);
  download.textContent = row.file ? "Download native file" : "Download terrain design";
  const master = byId("master");
  master.hidden = !row.source;
  if (row.source) {
    master.href = url(row.source);
    master.textContent = ["mid", "wav"].includes(row.kind) ? "Open lossless audio" : "View full-resolution artwork";
  }
  const hd = byId("hd-artwork");
  hd.hidden = !row.truecolor;
  if (row.truecolor) hd.href = url(row.truecolor);
  const detailSource = byId("detail-source");
  detailSource.hidden = !row.detailSource;
  if (row.detailSource) detailSource.href = url(row.detailSource);
  detailSource.textContent = ({
    "art/medals.webp": "View medals and slider grip",
    "art/scroll-rail.webp": "View the 8K scroll rail",
    "art/coast.webp": "View the 8K beach and rock sheet",
    "art/grass.webp": "View the 8K grass render",
    "art/terrain-materials.webp": "View the water colour reference",
    "art/port-renders.webp": "View 8K piers and towers",
    "art/menu-symbols.webp": "View all menu icons",
    "art/utility-wildlife-animations.webp": "View 896 × 896 wildlife and utility renders",
    "art/island-activities.webp": "View 1240 × 640 sport and marine renders",
    "art/fleet-renders.webp": "View 640 × 640 transport renders",
  })[row.detailSource] || "View individual artwork";
  dialog.querySelectorAll(".render-sheet").forEach(link => link.remove());
  for (const [label, path] of Object.entries(row.renderSheets || {})) {
    detailSource.parentElement.append(create("a", {
      className: "render-sheet", href: url(path), target: "_blank", rel: "noopener", textContent: label,
    }));
  }
  media.replaceChildren();
  const compareArtwork = Boolean(row.source && row.file && ["bmp", "ico", "avi"].includes(row.kind));
  dialog.classList.toggle("compare-artwork", compareArtwork);
  dialog.showModal();
  if (row.design) {
    media.append(create("img", {src: url(row.preview), alt: `Terrain design for ${row.path}`}));
    return;
  }
  if (!row.file || row.kind === "score") return;
  const path = url(row.preview || row.file);
  if (["bmp", "ico", "avi"].includes(row.kind)) {
    const gamePreview = row.kind === "avi" ?
      create("video", {src: path, poster: url(row.poster), controls: true, preload: "metadata"}) :
      create("img", {src: row.comparisonPreview ? url(row.comparisonPreview) : path, alt: `Game-size preview of ${row.path}`});
    if (compareArtwork) {
      const artwork = create("img", {src: url(row.source), alt: `Full-resolution artwork for ${row.path}`});
      const comparison = create("div", {className: "artwork-comparison"});
      const gamePanel = previewPanel("Game-size preview", gamePreview);
      if (row.comparisonPreview) comparison.classList.add("animation-sheets");
      if (row.truecolor && !row.comparisonPreview) {
        const toggle = create("input", {type: "checkbox", checked: true});
        const label = document.createElement("label");
        label.append(toggle, " 24-bit color");
        gamePanel.querySelector("figcaption").append(label);
        gamePreview.src = url(row.truecolor);
        toggle.onchange = () => { gamePreview.src = toggle.checked ? url(row.truecolor) : path; };
      }
      comparison.append(previewPanel("Full-resolution artwork", artwork), gamePanel);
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
    card.addEventListener("click", () => details(row));
    const item = create("li");
    item.append(card);
    return item;
  }));
}

byId("filters").addEventListener("submit", (event) => event.preventDefault());
byId("filters").addEventListener("input", () => { page = 0; render(); });
byId("prev").addEventListener("click", () => { page--; render(); });
byId("next").addEventListener("click", () => { page++; render(); });
dialog.addEventListener("close", () => {
  if (dialog.open) return;
  for (const player of media.querySelectorAll("audio, video")) player.pause();
  media.replaceChildren();
});

try {
  const response = await fetch("../catalog.json");
  if (!response.ok) throw Error(response.status);
  rows = await response.json();
  for (const edition of ["German", "English", "Shared"]) byId("edition").add(new Option(edition, edition));
  for (const [kind,label] of Object.entries(labels)) byId("kind").add(new Option(label, kind));
  render();
  if (new URLSearchParams(location.search).has("font")) {
    const font = rows.find(row => row.path === "GRAFIK/FONT.BMP");
    if (font) await details(font);
  }
} catch {
  byId("summary").textContent = "Catalog unavailable. Serve the repository over HTTP to use the browser.";
}
