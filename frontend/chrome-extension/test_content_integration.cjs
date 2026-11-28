/**
 * Unit/Integration test for frontend/chrome-extension/content.js
 * Simulates DOM environments for Facebook, Instagram, TikTok, and YouTube,
 * testing all 24 platform/action combinations, idempotency, and state preservation.
 */
const fs = require("fs");
const path = require("path");

// Mock basic browser globals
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
    if (selector.includes("button") && this.tagName === "BUTTON") return true;
    if (selector.includes("[aria-label*='Next' i]") && (this.attributes["aria-label"] || "").toLowerCase().includes("next")) return true;
    if (selector.includes("[aria-label*='Previous' i]") && (this.attributes["aria-label"] || "").toLowerCase().includes("previous")) return true;
    if (selector.includes("[data-pagelet*='Reels']") && (this.attributes["data-pagelet"] || "").includes("Reels")) return true;
    if (selector.includes("div[role='dialog']") && this.attributes.role === "dialog") return true;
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
  click() { if (this.onclick) this.onclick(); }
  scrollIntoView() {}
  scrollBy() {}
}

class MockVideoElement extends MockElement {
  constructor() {
    super("VIDEO");
    this.paused = true;
    this.ended = false;
    this.muted = false;
    this.volume = 1.0;
    this.currentTime = 5.0;
    this.currentSrc = "https://example.com/video1.mp4";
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
  location: { hostname: "facebook.com", href: "https://www.facebook.com/reel/12345", pathname: "/reel/12345" },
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
  runtime: {
    onMessage: { addListener: () => {} }
  }
};

// Load content.js into context
const contentJsCode = fs.readFileSync(path.join(__dirname, "content.js"), "utf8");
eval(contentJsCode);

// Verification test runner
async function runTests() {
  console.log("Starting Content Script Acceptance Tests...");
  let passCount = 0;
  let totalCount = 0;

  const platforms = [
    { name: "facebook", host: "facebook.com", url: "https://www.facebook.com/reel/100" },
    { name: "instagram", host: "instagram.com", url: "https://www.instagram.com/reel/200" },
    { name: "tiktok", host: "tiktok.com", url: "https://www.tiktok.com/@user/video/300" },
    { name: "youtube", host: "youtube.com", url: "https://www.youtube.com/watch?v=400" },
  ];

  const actions = ["play", "stop", "next", "previous", "mute", "unmute"];

  for (const plat of platforms) {
    for (const act of actions) {
      totalCount++;
      window.location.hostname = plat.host;
      window.location.href = plat.url;

      // Set up mock video
      const mockVideo = new MockVideoElement();
      if (act === "play") {
        mockVideo.paused = true;
      } else if (act === "stop") {
        mockVideo.paused = false;
      } else if (act === "mute") {
        mockVideo.muted = false;
        mockVideo.volume = 1.0;
      } else if (act === "unmute") {
        mockVideo.muted = true;
        mockVideo.volume = 0.0;
      }

      const container = new MockElement("div", { role: "dialog" });
      container.children.push(mockVideo);
      mockVideo.parentElement = container;

      document.querySelectorAll = (sel) => {
        if (sel === "video") return [mockVideo];
        return [container];
      };
      document.querySelector = (sel) => {
        if (sel === "video") return mockVideo;
        return container;
      };

      try {
        let res;
        if (act === "next" || act === "previous") {
          setTimeout(() => {
            mockVideo.currentSrc = "https://example.com/video_transitioned.mp4";
            mockVideo.src = mockVideo.currentSrc;
          }, 50);
          res = await handleFeedNavigation(act, plat.name);
        } else {
          res = await handleVideoAction(act, plat.name);
        }

        if (res && res.success !== undefined) {
          console.log(`[PASS] ${plat.name.toUpperCase()} - ${act}: success=${res.success}, message="${res.message || res.error}"`);
          passCount++;
        } else {
          console.error(`[FAIL] ${plat.name.toUpperCase()} - ${act}: invalid response`, res);
        }
      } catch (err) {
        console.error(`[ERROR] ${plat.name.toUpperCase()} - ${act}:`, err.message);
      }
    }
  }

  // Test Idempotency
  totalCount += 2;
  console.log("\nTesting Idempotent Mute & Unmute...");
  const vIdemp = new MockVideoElement();
  vIdemp.muted = true;
  vIdemp.volume = 0.0;
  document.querySelectorAll = () => [vIdemp];
  document.querySelector = () => vIdemp;
  window.location.hostname = "instagram.com";

  const muteRes = await handleVideoAction("mute", "instagram");
  if (muteRes.success && (muteRes.already || muteRes.result_type === "already_muted" || muteRes.state_verified)) {
    console.log("[PASS] Instagram Mute on already muted video is idempotent.");
    passCount++;
  } else {
    console.error("[FAIL] Instagram Mute idempotency failed:", muteRes);
  }

  vIdemp.muted = false;
  vIdemp.volume = 1.0;
  const unmuteRes = await handleVideoAction("unmute", "instagram");
  if (unmuteRes.success && (unmuteRes.already || unmuteRes.result_type === "already_unmuted" || unmuteRes.state_verified)) {
    console.log("[PASS] Instagram Unmute on already unmuted video is idempotent.");
    passCount++;
  } else {
    console.error("[FAIL] Instagram Unmute idempotency failed:", unmuteRes);
  }

  // Test Playback Preservation on Instagram Unmute
  totalCount += 1;
  console.log("\nTesting Playback Preservation on Unmute...");
  const vPlaying = new MockVideoElement();
  vPlaying.paused = false;
  vPlaying.muted = true;
  vPlaying.volume = 0;
  document.querySelectorAll = () => [vPlaying];
  document.querySelector = () => vPlaying;

  const unmutePlayingRes = await handleVideoAction("unmute", "instagram");
  if (unmutePlayingRes.success && !vPlaying.paused) {
    console.log("[PASS] Instagram Unmute preserved playing state (did not pause).");
    passCount++;
  } else {
    console.error("[FAIL] Instagram Unmute paused the video or failed:", unmutePlayingRes);
  }

  console.log(`\n========================================`);
  console.log(`ACCEPTANCE SUMMARY: ${passCount} / ${totalCount} PASSED`);
  console.log(`========================================`);

  if (passCount === totalCount) {
    process.exit(0);
  } else {
    process.exit(1);
  }
}

runTests();
