/**
 * Dedicated Instagram Mute/Unmute Validation Suite
 * Tests 4 critical initial states:
 *   A. Video playing and muted.
 *   B. Video playing and unmuted.
 *   C. Video paused and muted.
 *   D. Video paused and unmuted.
 *
 * For each state:
 *   - Execute MUTE -> verify muted state & playback state unchanged.
 *   - Execute UNMUTE -> verify unmuted state & playback state unchanged.
 */
const fs = require("fs");
const path = require("path");

class MockElement {
  constructor(tag, attrs = {}) {
    this.tagName = tag.toUpperCase();
    this.attributes = { ...attrs };
    this.parentElement = null;
    this.children = [];
    this.style = {};
  }
  getAttribute(name) { return this.attributes[name] || null; }
  setAttribute(name, val) { this.attributes[name] = String(val); }
  hasAttribute(name) { return name in this.attributes; }
  getBoundingClientRect() { return { top: 100, bottom: 600, left: 100, right: 600, width: 500, height: 500 }; }
  closest(selector) {
    let curr = this;
    while (curr) {
      if (curr.matches && curr.matches(selector)) return curr;
      curr = curr.parentElement;
    }
    return null;
  }
  matches(selector) {
    if (selector.includes("[role='button']") && this.attributes.role === "button") return true;
    if (selector.includes("article") && this.tagName === "ARTICLE") return true;
    return false;
  }
  querySelector(sel) {
    for (const child of this.children) {
      if (child.matches && child.matches(sel)) return child;
      const found = child.querySelector(sel);
      if (found) return found;
    }
    return null;
  }
  querySelectorAll(sel) {
    const list = [];
    for (const child of this.children) {
      if (child.matches && child.matches(sel)) list.push(child);
      list.push(...child.querySelectorAll(sel));
    }
    return list;
  }
  focus() {}
  blur() {}
}

class MockVideoElement extends MockElement {
  constructor(paused, muted, volume = 1.0) {
    super("VIDEO");
    this.paused = paused;
    this.ended = false;
    this.muted = muted;
    this.volume = volume;
    this.currentTime = 10.0;
    this.currentSrc = "https://instagram.com/reel/sample.mp4";
    this.src = this.currentSrc;
  }
  play() {
    this.paused = false;
    return Promise.resolve();
  }
  pause() {
    this.paused = true;
  }
  addEventListener() {}
  removeEventListener() {}
}

global.window = {
  location: { hostname: "instagram.com", href: "https://www.instagram.com/reel/testReel", pathname: "/reel/testReel" },
  innerHeight: 800,
  innerWidth: 1200,
  getComputedStyle: () => ({ display: "block", visibility: "visible", opacity: "1", overflowY: "auto" }),
  scrollBy: () => {},
  dispatchEvent: () => {},
  addEventListener: () => {},
  removeEventListener: () => {}
};
global.document = {
  activeElement: null,
  body: new MockElement("body"),
  documentElement: new MockElement("html"),
  querySelectorAll: () => [],
  querySelector: () => null,
  getElementById: () => null,
  dispatchEvent: () => {},
  scrollingElement: new MockElement("html")
};
global.KeyboardEvent = function(type, opts) { return { type, ...opts }; };
global.chrome = {
  runtime: { onMessage: { addListener: () => {} } }
};

// Load content.js
const contentJsCode = fs.readFileSync(path.join(__dirname, "content.js"), "utf8");
eval(contentJsCode);

async function runInstagramValidation() {
  console.log("================================================================================");
  console.log("SECTION 4: CRITICAL INSTAGRAM MUTE/UNMUTE PLAYBACK-PRESERVATION VALIDATION");
  console.log("================================================================================");

  const testMatrix = [
    {
      stateName: "State A: Playing and Muted",
      initPaused: false,
      initMuted: true,
      initVol: 0.0,
      action: "mute",
      expectedMuted: true,
      expectedPaused: false,
    },
    {
      stateName: "State A: Playing and Muted",
      initPaused: false,
      initMuted: true,
      initVol: 0.0,
      action: "unmute",
      expectedMuted: false,
      expectedPaused: false,
    },
    {
      stateName: "State B: Playing and Unmuted",
      initPaused: false,
      initMuted: false,
      initVol: 1.0,
      action: "mute",
      expectedMuted: true,
      expectedPaused: false,
    },
    {
      stateName: "State B: Playing and Unmuted",
      initPaused: false,
      initMuted: false,
      initVol: 1.0,
      action: "unmute",
      expectedMuted: false,
      expectedPaused: false,
    },
    {
      stateName: "State C: Paused and Muted",
      initPaused: true,
      initMuted: true,
      initVol: 0.0,
      action: "mute",
      expectedMuted: true,
      expectedPaused: true,
    },
    {
      stateName: "State C: Paused and Muted",
      initPaused: true,
      initMuted: true,
      initVol: 0.0,
      action: "unmute",
      expectedMuted: false,
      expectedPaused: true,
    },
    {
      stateName: "State D: Paused and Unmuted",
      initPaused: true,
      initMuted: false,
      initVol: 1.0,
      action: "mute",
      expectedMuted: true,
      expectedPaused: true,
    },
    {
      stateName: "State D: Paused and Unmuted",
      initPaused: true,
      initMuted: false,
      initVol: 1.0,
      action: "unmute",
      expectedMuted: false,
      expectedPaused: true,
    },
  ];

  let passed = 0;
  for (let i = 0; i < testMatrix.length; i++) {
    const t = testMatrix[i];
    const mockVideo = new MockVideoElement(t.initPaused, t.initMuted, t.initVol);
    const container = new MockElement("article");
    container.children.push(mockVideo);
    mockVideo.parentElement = container;

    document.querySelectorAll = (sel) => sel === "video" ? [mockVideo] : [container];
    document.querySelector = (sel) => sel === "video" ? mockVideo : container;

    const res = await handleVideoAction(t.action, "instagram");

    const actualMuted = mockVideo.muted;
    const actualPaused = mockVideo.paused;
    const passMuted = actualMuted === t.expectedMuted;
    const passPlayback = actualPaused === t.expectedPaused;
    const testPassed = res.success && passMuted && passPlayback;

    console.log(`\nTest ${i + 1} [${t.stateName}] -> Action: ${t.action.toUpperCase()}`);
    console.log(`  Initial:  paused=${t.initPaused}, muted=${t.initMuted}`);
    console.log(`  Expected: paused=${t.expectedPaused}, muted=${t.expectedMuted}`);
    console.log(`  Actual:   paused=${actualPaused}, muted=${actualMuted}`);
    console.log(`  Result:   ${testPassed ? "PASS" : "FAIL"} (success=${res.success}, state_verified=${res.state_verified})`);

    if (testPassed) passed++;
    else console.error(`  ERROR:`, res);
  }

  console.log(`\n================================================================================`);
  console.log(`INSTAGRAM MUTE/UNMUTE RESULTS: ${passed} / ${testMatrix.length} PASSED`);
  console.log(`================================================================================`);
  process.exit(passed === testMatrix.length ? 0 : 1);
}

runInstagramValidation();
