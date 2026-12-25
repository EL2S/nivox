const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const { test } = require('node:test');

const siteSource = fs.readFileSync(path.join(__dirname, '../static/js/site.js'), 'utf8');
const showcaseStart = siteSource.indexOf('  const showcase = document.querySelector');
const showcaseEnd = siteSource.indexOf('\n  const likeForms =', showcaseStart);
assert.ok(showcaseStart >= 0 && showcaseEnd > showcaseStart, 'showcase controller block should exist');
const showcaseSource = siteSource.slice(showcaseStart, showcaseEnd);

class FakeElement {
  constructor({ dataset = {}, children = {} } = {}) {
    this.dataset = dataset;
    this.children = children;
    this.listeners = {};
    this.attributes = {};
    this.style = {
      values: {},
      setProperty(name, value) { this.values[name] = value; },
      getPropertyValue(name) { return this.values[name] || ''; },
    };
    this.classes = new Set();
    this.classList = {
      add: (...names) => names.forEach((name) => this.classes.add(name)),
      remove: (...names) => names.forEach((name) => this.classes.delete(name)),
      toggle: (name, enabled) => enabled ? this.classes.add(name) : this.classes.delete(name),
      contains: (name) => this.classes.has(name),
    };
    this.replaceChildren = (...children) => { this.replacedChildren = children; };
    this.textContent = '';
    this.hidden = false;
    this.inert = false;
  }
  querySelector(name) { return this.children[name] || null; }
  querySelectorAll(name) { return this.children[name] || []; }
  addEventListener(name, handler) { (this.listeners[name] ||= []).push(handler); }
  setAttribute(name, value) { this.attributes[name] = String(value); }
  removeAttribute(name) { delete this.attributes[name]; }
  getAttribute(name) { return this.attributes[name] ?? null; }
  hasAttribute(name) { return this.attributes[name] !== undefined; }
  click() { (this.listeners.click || []).forEach((handler) => handler({ currentTarget: this })); }
  dispatch(name, event = {}) { (this.listeners[name] || []).forEach((handler) => handler(event)); }
  focus() { this.focused = true; }
}

function createShowcase({ count = 5, videoIndexes = [], reducedMotion = false } = {}) {
  let now = 0;
  let nextTimerId = 1;
  let nextFrameId = 1;
  const timers = new Map();
  const frameIds = new Set();
  const events = [];
  const slides = Array.from({ length: count }, (_, index) => {
    const image = new FakeElement();
    image.complete = true;
    image.naturalWidth = 1024;
    image.decode = () => Promise.resolve();
    image.hasAttribute = () => true;
    const video = videoIndexes.includes(index) ? new FakeElement({ dataset: { poster: `/poster-${index}.webp` } }) : null;
    if (video) {
      video.readyState = 0;
      video.duration = 120;
      video.currentTime = 0;
      video.playCalls = 0;
      video.pauseCalls = 0;
      video.play = () => { video.playCalls += 1; return Promise.resolve(); };
      video.pause = () => { video.pauseCalls += 1; };
    }
    const slide = new FakeElement({
      dataset: { showcaseBackground: '', projectSlug: `project-${index}` },
      children: { '[data-showcase-video]': video, '[data-showcase-image], [data-showcase-poster]': image },
    });
    slide.mediaImage = image;
    slide.mediaVideo = video;
    return slide;
  });
  const segments = slides.map(() => new FakeElement({ children: { span: new FakeElement() } }));
  const currentLabel = new FakeElement();
  const totalLabel = new FakeElement();
  const videoProgress = new FakeElement();
  const videoProgressFill = new FakeElement();
  const playIcon = new FakeElement();
  const pauseIcon = new FakeElement();
  const toggle = new FakeElement({ children: { '[data-showcase-play-icon]': playIcon, '[data-showcase-pause-icon]': pauseIcon } });
  const previous = new FakeElement();
  const next = new FakeElement();
  const screen = new FakeElement({ children: {
    '[data-showcase-current]': currentLabel,
    '[data-showcase-total]': totalLabel,
    '[data-showcase-segment]': segments,
    '[data-video-progress]': videoProgress,
    '[data-video-progress-fill]': videoProgressFill,
    '[data-showcase-toggle]': toggle,
    '[data-showcase-previous]': previous,
    '[data-showcase-next]': next,
  } });
  screen.dispatchEvent = (event) => events.push(event);
  const gallery = new FakeElement({ children: { '[data-showcase-slide]': slides } });
  gallery.closest = () => screen;
  const document = {
    hidden: false,
    querySelector(selector) { return selector === '[data-project-gallery]' ? gallery : null; },
    querySelectorAll() { return []; },
    addEventListener(name, handler) { this.visibilityHandler = handler; },
  };
  const fakeMath = {};
  Object.getOwnPropertyNames(Math).forEach((name) => { fakeMath[name] = Math[name]; });
  let randomSeed = 0;
  fakeMath.random = () => ((randomSeed += 0.371) % 1);
  const window = {
    setTimeout(callback, delay) {
      const id = nextTimerId++;
      timers.set(id, { callback, due: now + delay });
      return id;
    },
    clearTimeout(id) { timers.delete(id); },
    setInterval() { return 0; },
    clearInterval() {},
    requestAnimationFrame() { const id = nextFrameId++; frameIds.add(id); return id; },
    cancelAnimationFrame(id) { frameIds.delete(id); },
  };
  const context = {
    window,
    document,
    Math: fakeMath,
    performance: { now: () => now },
    URL,
    Image: class { set src(value) { this.source = value; } },
    CustomEvent: class { constructor(type, init) { this.type = type; this.detail = init.detail; } },
    console,
  };
  vm.runInNewContext(`const reduceMotion = ${reducedMotion};\n${showcaseSource}`, context);
  const flush = async () => { await Promise.resolve(); await Promise.resolve(); await new Promise((resolve) => setImmediate(resolve)); };
  const elapse = async (milliseconds) => {
    now += milliseconds;
    let dueTimer;
    while ((dueTimer = [...timers.entries()].find(([, item]) => item.due <= now))) {
      const [id, item] = dueTimer;
      timers.delete(id);
      item.callback();
      await flush();
    }
  };
  const activeIndex = () => slides.findIndex((slide) => slide.classList.contains('is-active'));
  const enterTransition = () => [...slides[activeIndex()].classes].find((name) => name.startsWith('enter-')) || null;
  return { slides, segments, currentLabel, toggle, previous, next, document, timers, events, flush, elapse, activeIndex, enterTransition };
}

test('random order visits every slide once per cycle and does not repeat the boundary slide', async () => {
  const rig = createShowcase();
  await rig.flush();
  const firstCycle = [rig.activeIndex()];
  const transitions = [];
  for (let index = 1; index < rig.slides.length; index += 1) {
    rig.next.click();
    await rig.flush();
    firstCycle.push(rig.activeIndex());
    transitions.push(rig.enterTransition()?.match(/^enter-(.+)-(?:forward|backward)$/)?.[1]);
  }
  assert.equal(new Set(firstCycle).size, rig.slides.length);
  for (let index = 1; index < transitions.length; index += 1) {
    assert.notEqual(transitions[index], transitions[index - 1]);
  }
  rig.next.click();
  await rig.flush();
  assert.notEqual(rig.activeIndex(), firstCycle.at(-1));
});

test('a manually selected slide resumes at the next position in the current shuffled order', async () => {
  const rig = createShowcase();
  await rig.flush();
  const order = [rig.activeIndex()];
  for (let index = 1; index < rig.slides.length; index += 1) {
    rig.next.click();
    await rig.flush();
    order.push(rig.activeIndex());
  }
  rig.segments[order[1]].click();
  await rig.flush();
  assert.equal(rig.activeIndex(), order[1]);
  rig.next.click();
  await rig.flush();
  assert.equal(rig.activeIndex(), order[2]);
});

test('poster duration is seven seconds and pause preserves the remaining time', async () => {
  const rig = createShowcase();
  await rig.flush();
  const start = rig.activeIndex();
  await rig.elapse(3000);
  rig.toggle.click();
  await rig.elapse(12000);
  assert.equal(rig.activeIndex(), start);
  rig.toggle.click();
  await rig.flush();
  await rig.elapse(3999);
  assert.equal(rig.activeIndex(), start);
  await rig.elapse(1);
  assert.notEqual(rig.activeIndex(), start);
});

test('a hidden tab suspends the poster clock and resumes with its remainder', async () => {
  const rig = createShowcase();
  await rig.flush();
  const start = rig.activeIndex();
  await rig.elapse(2000);
  rig.document.hidden = true;
  rig.document.visibilityHandler();
  await rig.elapse(15000);
  assert.equal(rig.activeIndex(), start);
  rig.document.hidden = false;
  rig.document.visibilityHandler();
  await rig.flush();
  await rig.elapse(4999);
  assert.equal(rig.activeIndex(), start);
  await rig.elapse(1);
  assert.notEqual(rig.activeIndex(), start);
});

test('previous and next remain usable while autoplay is paused', async () => {
  const rig = createShowcase();
  await rig.flush();
  const start = rig.activeIndex();
  rig.toggle.click();
  rig.next.click();
  assert.notEqual(rig.activeIndex(), start);
  const afterNext = rig.activeIndex();
  rig.previous.click();
  assert.equal(rig.activeIndex(), start);
  assert.equal(rig.toggle.getAttribute('aria-pressed'), 'true');
  assert.notEqual(afterNext, start);
});

test('videos do not receive a poster timer and advance only on ended', async () => {
  const rig = createShowcase({ count: 3, videoIndexes: [0, 1, 2] });
  await rig.flush();
  const videoIndex = rig.activeIndex();
  assert.equal(rig.slides[videoIndex].mediaVideo.playCalls, 1);
  assert.equal(rig.timers.size, 0);
  await rig.elapse(30000);
  assert.equal(rig.activeIndex(), videoIndex);
  rig.toggle.click();
  assert.equal(rig.slides[videoIndex].mediaVideo.pauseCalls, 1);
  rig.toggle.click();
  assert.equal(rig.slides[videoIndex].mediaVideo.playCalls, 2);
  rig.slides[videoIndex].mediaVideo.onended();
  await rig.flush();
  assert.notEqual(rig.activeIndex(), videoIndex);
});

test('switching before a video play promise settles pauses the stale slide', async () => {
  const rig = createShowcase({ count: 3, videoIndexes: [0, 1, 2] });
  const firstIndex = rig.activeIndex();
  rig.next.click();
  const secondIndex = rig.activeIndex();
  await rig.flush();
  assert.notEqual(firstIndex, secondIndex);
  assert.ok(rig.slides[firstIndex].mediaVideo.pauseCalls > 0);
  assert.equal(rig.slides[secondIndex].mediaVideo.playCalls, 1);
});

test('reduced motion keeps the automatic presentation active with a minimal transition', async () => {
  const rig = createShowcase({ count: 2, reducedMotion: true });
  await rig.flush();
  assert.equal(rig.toggle.getAttribute('aria-pressed'), 'false');
  rig.next.click();
  await rig.flush();
  assert.match(rig.enterTransition(), /^enter-cinematic-/);
});

test('external project video embeds only after the visitor presses play', () => {
  const trigger = new FakeElement();
  const frame = new FakeElement();
  const player = new FakeElement({
    dataset: { videoEmbed: 'https://www.youtube-nocookie.com/embed/12345678901', videoTitle: 'Vidéo NIVOX' },
    children: { '[data-project-embed-play]': trigger },
  });
  const document = {
    querySelector() { return null; },
    querySelectorAll(selector) { return selector === '[data-project-embed-player]' ? [player] : []; },
    createElement(name) { assert.equal(name, 'iframe'); return frame; },
  };
  const window = { location: { href: 'https://nivoxsarl.pythonanywhere.com/' }, matchMedia: () => ({ matches: false }), addEventListener() {}, requestAnimationFrame() { return 1; } };
  vm.runInNewContext(siteSource, { document, window, URL, console });
  assert.equal(player.dataset.started, undefined);
  assert.equal(typeof trigger.listeners.click?.[0], 'function');
  trigger.click();
  assert.equal(player.dataset.started, 'true');
  assert.match(frame.src, /autoplay=1/);
  assert.match(frame.src, /controls=1/);
  assert.equal(frame.title, 'Vidéo NIVOX');
  assert.equal(frame.allowFullscreen, true);
  assert.equal(player.replacedChildren[0], frame);
});
