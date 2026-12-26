import { labels, openRow } from "./details.js";
import { isPlaying, onTrack, playTrack } from "./player.js";
import { effectGroups, filmFiles, filmNames, landmarks, lines, records, sheets, titleOf } from "./shelves.js";
import stock from "./shop/stock.js";
import { base, byId, create, icon, loadCatalog, loadSpeech, picture, url } from "./site.js";
import { effectTracks, paintings, photos, recordTracks } from "./rooms.js";
import { address } from "./viewer.js";

const pageSize = 40;
const plain = (text) => text.normalize("NFD").replace(/\p{M}/gu, "").replaceAll("’", "'").toLowerCase();

let index;
function loadIndex() {
  index ||= Promise.all([loadCatalog(), loadSpeech("English"), loadSpeech("German")]).then(([rows, ...speech]) => {
    for (const [number, edition] of ["English", "German"].entries()) {
      for (const takes of speech[number].values()) for (const { path, text } of Object.values(takes)) lines.set(`${edition}/${path}`, text);
    }
    return rows.map((row) => ({ row, title: titleOf(row) || base(row.path), text: plain([titleOf(row), row.path, row.method, labels[row.kind]].join(" ")) }));
  });
  index.catch(() => {
    index = undefined;
  });
  return index;
}

const rowTrack = (row, title) => ({
  key: `file/${row.edition}/${row.path}`, title, note: `${row.path}, ${row.edition === "Shared" ? "both editions" : row.edition}`, src: url(row.kind === "mid" ? row.preview : row.file),
});

// ---------------------------------------------------------------- the ledger

export async function setupFiles() {
  const summary = byId("summary");
  const more = byId("more");
  const list = byId("grid");
  summary.textContent = "Loading the list…";
  let entries;
  try {
    entries = await loadIndex();
  } catch {
    summary.textContent = "The list did not load. Reload the page to try again.";
    return;
  }
  const kinds = ["avi", "bmp", "mid", "wav", "ico", "map", "his", "txt", "dat", "score"];
  entries = [...entries].sort((a, b) => kinds.indexOf(a.row.kind) - kinds.indexOf(b.row.kind));
  for (const edition of ["German", "English"]) byId("edition").add(new Option(edition, edition));
  for (const kind of kinds) byId("kind").add(new Option(labels[kind], kind));
  let shown = pageSize;
  let buttons = new Map();

  function draw(focusAt) {
    const words = plain(byId("search").value).split(/\s+/).filter(Boolean);
    const edition = byId("edition").value;
    const kind = byId("kind").value;
    const matches = entries.filter(({ row, text }) =>
      words.every((word) => text.includes(word)) && (!edition || row.edition === edition || row.edition === "Shared") && (!kind || row.kind === kind));
    const rows = matches.map(({ row }) => row);
    summary.textContent = matches.length ? `${matches.length.toLocaleString("en-GB")} ${matches.length === 1 ? "file" : "files"}` : "Nothing matches. Try a shorter word or another filter.";
    buttons = new Map();
    list.replaceChildren(
      ...matches.slice(0, shown).map(({ row, title }) => {
        const image = row.poster || (["bmp", "map", "his"].includes(row.kind) && row.preview) || (row.kind === "ico" && row.preview);
        const open = create(
          "button",
          { type: "button", className: "entry" },
          create("span", { className: "entry-picture" }, image ? picture(image, 72, 54) : create("span", { textContent: base(row.path).split(".").at(-1).toUpperCase() })),
          create("span", { className: "entry-name" }, create("strong", { textContent: title }), create("small", { textContent: row.method })),
          create("span", { className: "entry-path", textContent: row.path }),
          create("span", { className: "entry-edition", textContent: row.edition === "Shared" ? "Both editions" : row.edition }),
        );
        open.onclick = () => openRow(row, rows, "#files");
        const item = create("li", {}, open);
        if (["wav", "mid"].includes(row.kind)) {
          const track = rowTrack(row, title);
          const play = create("button", { type: "button", className: "entry-play", aria: { label: `Play ${title}` } }, icon("play"));
          play.onclick = () => playTrack(track);
          buttons.set(track.key, play);
          item.append(play);
        }
        return item;
      }),
    );
    more.hidden = matches.length <= shown;
    more.textContent = `Show ${Math.min(pageSize, matches.length - shown)} more`;
    mark();
    if (focusAt !== undefined) list.children[focusAt]?.querySelector("button").focus({ preventScroll: true });
  }
  function mark() {
    for (const [key, button] of buttons) button.replaceChildren(icon(isPlaying(key) ? "pause" : "play"));
  }
  onTrack(mark);
  byId("filters").addEventListener("input", () => {
    shown = pageSize;
    draw();
  });
  more.onclick = () => {
    const from = shown;
    shown += pageSize;
    draw(from);
  };
  draw();
}

export function findFiles(text) {
  byId("search").value = text;
  byId("search").dispatchEvent(new Event("input", { bubbles: true }));
  byId("files").scrollIntoView();
  byId("search").focus({ preventScroll: true });
}

// ---------------------------------------------------------------- search over the whole set

export function setupFind(go) {
  const input = byId("find");
  const panel = byId("find-results");
  const rooms = [...document.querySelectorAll(".rooms a")].map((link) => ({ title: link.textContent, kind: "Room", run: () => { location.hash = link.hash; } }));
  const things = [
    ...rooms,
    ...landmarks.map(({ id, name, picture: file }) => ({ title: name, kind: "Landmark", image: `browser/shop/landmarks/${file}.webp`, run: () => go(`?landmark=${id}`) })),
    ...stock.buildings.map(({ id, name, de, dept }) => ({ title: name, more: `${de} ${dept}`, kind: "Building", image: `browser/shop/buildings/${id}-s.webp`, run: () => go(`?building=${id}`) })),
    ...Object.entries(filmNames).map(([name, title]) => ({ title, more: filmFiles[name], kind: "Film", run: () => go(`?asset=${filmFiles[name]}&bank=FILMHI`) })),
    ...records.map(({ title, style, file }, number) => ({ title, more: `${style} ${file}`, kind: "Music", image: recordTracks[number].art, run: () => playTrack(recordTracks[number], recordTracks) })),
    ...Object.entries(effectGroups).flatMap(([group, names]) => Object.entries(names).map(([file, title]) => ({ title, more: `${file} ${group}`, kind: "Sound", run: () => playTrack(effectTracks.find((track) => track.file === file)) }))),
    ...paintings.map(({ title, note, address: to, views }) => ({ title, more: note, kind: "Postcard", image: views[0].thumb, run: () => go(`?postcard=${to.postcard}`) })),
    ...photos.map(({ title, alt, address: to, views }) => ({ title, more: alt, kind: "Screenshot", image: views[0].thumb, run: () => go(`?shot=${to.shot}`) })),
    ...Object.values(sheets).flat().map(([title, file]) => ({ title, kind: "Sheet", run: () => window.open(address(`art/${file}.webp`), "_blank", "noopener") })),
  ].map((thing) => ({ ...thing, name: plain(thing.title), text: plain(`${thing.title} ${thing.more || ""} ${thing.kind}`) }));

  let options = [];
  let active = -1;
  let news = [];

  function mark(next) {
    options[active]?.element.removeAttribute("aria-selected");
    active = next;
    const option = options[active];
    if (option) {
      option.element.setAttribute("aria-selected", "true");
      option.element.scrollIntoView({ block: "nearest" });
      input.setAttribute("aria-activedescendant", option.element.id);
    } else input.removeAttribute("aria-activedescendant");
  }
  function close() {
    panel.hidden = true;
    input.setAttribute("aria-expanded", "false");
    mark(-1);
  }
  function choose(option) {
    close();
    input.blur();
    option.run();
  }

  const rank = ({ name, text }, query, words) => {
    if (name === query) return 0;
    if (name.startsWith(query)) return 1;
    if (words.every((word) => name.split(/[\s-]+/).some((part) => part.startsWith(word)))) return 2;
    if (name.includes(query)) return 3;
    return words.every((word) => text.split(/[^\p{L}\p{N}]+/u).some((part) => part.startsWith(word))) ? 4 : words.every((word) => text.includes(word)) ? 5 : 9;
  };

  function draw() {
    const query = plain(input.value.trim());
    if (!query) {
      close();
      return;
    }
    const words = query.split(/\s+/);
    const counts = {};
    const found = [...things, ...news]
      .map((thing) => [rank(thing, query, words), thing])
      .filter(([score]) => score < 9)
      .sort(([a], [b]) => a - b)
      .filter(([, { kind }]) => {
        counts[kind] = (counts[kind] || 0) + 1;
        return counts[kind] <= 4;
      })
      .slice(0, 9)
      .map(([, thing]) => thing);
    found.push({ title: `Look for “${input.value.trim()}” in all files`, kind: "", last: true, run: () => findFiles(input.value.trim()) });
    options = found.map((thing, number) => {
      const element = create(
        "div",
        { id: `find-${number}`, role: "option", className: thing.last ? "find-all" : "" },
        thing.last ? null : create("span", { className: "find-picture" }, thing.image && picture(thing.image, 48, 40, "", { loading: "eager" })),
        create("span", { className: "find-title", textContent: thing.title }),
        create("span", { className: "find-kind", textContent: thing.kind }),
      );
      element.onpointerdown = (event) => event.preventDefault();
      element.onclick = () => choose(thing);
      return { ...thing, element };
    });
    panel.replaceChildren(...options.map(({ element }) => element));
    panel.hidden = false;
    input.setAttribute("aria-expanded", "true");
    active = -1;
    mark(0);
  }

  input.addEventListener("input", draw);
  input.addEventListener("focus", () => {
    if (input.value) draw();
    if (news.length) return;
    loadSpeech("English").then((texts) => {
      news = stock.press.flatMap((item) => {
        const take = texts.get(item.speech.toLowerCase())?.[1];
        if (!take) return [];
        const track = { key: `news/${take.path}/${item.slot}`, title: take.text, note: "Presenter 1, English", src: url(`english-overlay/${take.path}`), art: `browser/shop/news/${item.photo}.webp` };
        return [{ title: take.text, name: plain(take.text), text: plain(`${take.text} news`), kind: "News", image: track.art, run: () => playTrack(track) }];
      });
      if (!panel.hidden) draw();
    }, () => {});
  });
  input.addEventListener("blur", close);
  input.addEventListener("keydown", (event) => {
    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      if (panel.hidden) return;
      event.preventDefault();
      mark((active + (event.key === "ArrowDown" ? 1 : -1) + options.length) % options.length);
    } else if (event.key === "Escape") {
      if (!panel.hidden) event.preventDefault();
      close();
    }
  });
  byId("find-form").addEventListener("submit", (event) => {
    event.preventDefault();
    if (!panel.hidden && options[active]) choose(options[active]);
  });
  document.addEventListener("keydown", (event) => {
    if (event.key !== "/" || event.ctrlKey || event.metaKey || event.altKey) return;
    if (event.target.closest("input, select, textarea, dialog")) return;
    event.preventDefault();
    input.focus();
    input.select();
  });
}
