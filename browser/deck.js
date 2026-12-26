import { sounds } from "./shelves.js";

// Recordings by scripts/jukebox.py: every score once with each soundfont, all to the same sample.
// Each is a row of Ogg Opus files, one for every `step` seconds, that also hold `pad` seconds of their neighbours.
const shelf = "https://raw.githubusercontent.com/maci0/holiday-free-data/";
const rate = 48000;
const seam = 0.02; // seconds in which one part passes to the next
const lead = 0.06; // seconds between scheduling a sound and hearing it
const ahead = 20; // seconds scheduled in advance
const most = 12; // parts in one request
const kept = 400; // undecoded parts in memory, about 25 MB

let index;
function openIndex() {
  index ||= fetch("shop/jukebox.json").then((response) => {
    if (!response.ok) throw Error(response.status);
    return response.json();
  });
  index.catch(() => {
    index = undefined;
  });
  return index;
}

const parts = new Map();
// The first request after a change is short, so the sound comes soon. Later ones double up to `most` parts.
function fetchPart(book, sound, score, number) {
  const name = (at) => `${sound}/${score}/${at}`;
  const known = parts.get(name(number));
  if (known) return known;
  let run = 0;
  while (run < most && parts.has(name(number - 1 - run))) run += 1;
  const sizes = book.sizes[sound][score];
  const end = Math.min(number + Math.max(2, run), sizes.length);
  const offset = (at) => sizes.slice(0, at).reduce((sum, size) => sum + size, 0);
  const from = offset(number);
  const whole = fetch(`${shelf}${book.commit}/${sound}/${score}.ogg`, { headers: { Range: `bytes=${from}-${offset(end) - 1}` } }).then((response) => {
    if (response.status !== 206) throw Error(response.status);
    return response.arrayBuffer();
  });
  for (let at = number; at < end; at += 1) {
    const start = offset(at) - from;
    const part = whole.then((bytes) => bytes.slice(start, start + sizes[at]));
    part.catch(() => parts.delete(name(at)));
    parts.set(name(at), part);
  }
  for (const old of parts.keys()) {
    if (parts.size <= kept) break;
    parts.delete(old);
  }
  return parts.get(name(number));
}

// Plays the recordings behind the part of a media element's interface that the page's player uses.
class Deck extends EventTarget {
  paused = true;
  sound = sounds.find(({ id }) => id === "fluidr3");
  #book;
  #score = "";
  #context;
  #out;
  #voice; // what is heard: { sound, gain, sources, next, busy, again }
  #origin = 0; // the context's time at the score's first sample
  #rest = 0; // the position while no voice plays
  #turn = 0;
  #timer;
  #seeking;
  #muted = false;

  get src() {
    return this.#score;
  }
  set src(score) {
    this.#silence();
    this.#score = score;
    this.#rest = 0;
    this.#emit("emptied");
    this.prepare().catch(() => {});
  }
  get duration() {
    return this.#book?.scores[this.#score]?.seconds ?? Number.NaN;
  }
  get currentTime() {
    const voice = this.#voice;
    if (!voice) return this.#rest;
    return Math.max(0, Math.min(this.#context.currentTime - this.#origin, voice.next * this.#book.step, this.duration));
  }
  set currentTime(seconds) {
    this.#silence();
    this.#rest = Math.min(seconds, this.duration || 0);
    this.#emit("seeked");
    clearTimeout(this.#seeking);
    // Dragging the slider sets many positions, and only the last one is worth a download.
    if (!this.paused) this.#seeking = setTimeout(() => this.#begin().catch(() => this.#fail()), 150);
  }
  get muted() {
    return this.#muted;
  }
  set muted(muted) {
    this.#muted = muted;
    if (!this.paused) this.#out?.gain.setTargetAtTime(muted ? 0 : 1, this.#context.currentTime, 0.01);
  }
  // True until the chosen sound is heard, and while it waits for its next part.
  get waiting() {
    const voice = this.#voice;
    if (this.paused) return false;
    return voice?.sound !== this.sound || this.#context.currentTime - this.#origin > voice.next * this.#book.step;
  }

  async prepare() {
    this.#book ||= await openIndex();
    this.#emit("loadedmetadata");
  }

  async play() {
    this.paused = false;
    this.#emit("play");
    if (!this.#context) this.#connect();
    this.#context.resume();
    this.muted = this.#muted;
    clearInterval(this.#timer);
    this.#timer = setInterval(() => this.#tick(), 250);
    if (this.#voice) return;
    try {
      await this.#begin();
    } catch (error) {
      this.pause();
      throw error;
    }
  }

  pause() {
    if (this.paused) return;
    this.paused = true;
    clearInterval(this.#timer);
    clearTimeout(this.#seeking);
    this.#out?.gain.setTargetAtTime(0, this.#context.currentTime, 0.01);
    setTimeout(() => this.paused && this.#context?.suspend(), 80);
    this.#emit("pause");
  }

  // Change the sound. A score that plays goes on without a break: the old sound is heard until the new one is ready.
  async choose(sound) {
    this.sound = sound;
    if (this.paused) {
      const position = this.currentTime;
      this.#silence();
      this.#rest = position;
    } else if (this.#voice?.sound !== sound) {
      this.#emit("sound");
      await this.#begin().catch(() => {
        if (!this.#voice) return this.#fail();
        this.sound = this.#voice.sound;
        this.#emit("sound");
        throw Error(sound.name);
      });
    } else this.#turn += 1;
    this.#emit("sound");
  }

  #emit(name) {
    this.dispatchEvent(new Event(name));
  }

  #fail() {
    this.pause();
    this.#emit("error");
  }

  #connect() {
    if (navigator.audioSession) navigator.audioSession.type = "playback";
    this.#context = new AudioContext({ sampleRate: rate });
    this.#out = new GainNode(this.#context, { gain: 0 });
    this.#out.connect(this.#context.destination);
  }

  // Decoded, and faded at both ends so that neighbours add up to the whole.
  async #decode(sound, number) {
    const bytes = await fetchPart(this.#book, sound.id, this.#score, number);
    const buffer = await this.#context.decodeAudioData(bytes.slice(0));
    const { step, pad } = this.#book;
    const length = Math.round(seam * rate);
    const start = Math.round((pad - seam / 2) * rate);
    const end = start + step * rate;
    for (let channel = 0; channel < buffer.numberOfChannels; channel += 1) {
      const data = buffer.getChannelData(channel);
      for (let at = 0; at < length; at += 1) {
        data[start + at] *= at / length;
        data[end + at] *= 1 - at / length;
      }
    }
    return buffer;
  }

  // Start the chosen sound where the score is. A later call overtakes an earlier one, whose failure then does not matter.
  async #begin() {
    this.#turn += 1;
    const turn = this.#turn;
    try {
      await this.#start(turn);
    } catch (error) {
      if (turn === this.#turn) throw error;
    }
  }

  async #start(turn) {
    const { sound } = this;
    await this.prepare();
    const { step, pad, sizes } = this.#book;
    const last = sizes[sound.id][this.#score].length - 1;
    const position = () => (this.#voice ? this.currentTime + lead : this.#rest);
    let number;
    let buffer;
    do {
      number = Math.min(Math.floor(position() / step), last);
      buffer = await this.#decode(sound, number);
      // Near the end of a part, the next one has to be here as well.
      if (number < last && (number + 1) * step - position() < 2) await fetchPart(this.#book, sound.id, this.#score, number + 1);
      if (turn !== this.#turn) return;
    } while (number < last && position() >= (number + 1) * step - seam);

    const old = this.#voice;
    const when = this.#context.currentTime + lead;
    const from = position();
    // A voice that ran dry stands still, so the clock starts again where it stopped.
    if (!old || Math.abs(when - this.#origin - from) > 0.001) this.#origin = Math.round((when - from) * rate) / rate;
    const gain = new GainNode(this.#context, { gain: 0 });
    gain.connect(this.#out);
    gain.gain.setTargetAtTime(1, when, old ? 0.045 : 0.005);
    const voice = { sound, gain, sources: new Set(), next: number + 1, busy: false, again: 0 };
    this.#place(voice, buffer, when, pad + from - number * step);
    if (old) this.#retire(old, when, 0.08);
    this.#voice = voice;
    this.#emit("playing");
    this.#fill();
  }

  #place(voice, buffer, when, offset) {
    const { step, pad } = this.#book;
    const source = new AudioBufferSourceNode(this.#context, { buffer });
    source.connect(voice.gain);
    voice.sources.add(source);
    source.onended = () => voice.sources.delete(source);
    source.start(when, offset, pad + step + seam / 2 - offset);
  }

  async #fill() {
    const voice = this.#voice;
    const { step, pad, sizes } = this.#book;
    if (!voice || voice.busy || performance.now() < voice.again) return;
    voice.busy = true;
    try {
      while (voice.next < sizes[voice.sound.id][this.#score].length && voice.next * step < this.currentTime + ahead) {
        const buffer = await this.#decode(voice.sound, voice.next);
        if (voice !== this.#voice) return;
        const now = this.#context.currentTime;
        const start = this.#origin + voice.next * step - seam / 2;
        if (start < now) this.#origin += Math.round((now + lead - start) * rate) / rate;
        this.#place(voice, buffer, Math.max(start, this.#origin + voice.next * step - seam / 2), pad - seam / 2);
        voice.next += 1;
      }
    } catch {
      voice.again = performance.now() + 3000;
    } finally {
      voice.busy = false;
    }
  }

  #retire(voice, when, fade) {
    voice.gain.gain.setTargetAtTime(0, when, fade);
    for (const source of voice.sources) source.stop(when + 10 * fade);
  }

  #silence() {
    this.#turn += 1;
    const voice = this.#voice;
    this.#voice = undefined;
    if (!voice) return;
    if (this.paused) voice.gain.disconnect();
    this.#retire(voice, this.#context.currentTime, 0.01);
  }

  #tick() {
    if (this.#voice && this.currentTime >= this.duration) {
      this.pause();
      this.#silence();
      this.#rest = 0;
      this.#emit("ended");
      return;
    }
    if (this.#voice) this.#fill();
    this.#emit("timeupdate");
  }
}

export const deck = new Deck();
