/**
 * Dedicated Facebook Reel Navigation Validation Suite
 * Tests:
 *   1. Next moves to a genuinely different Reel.
 *   2. Previous restores the previous Reel.
 *   3. Multiple next operations work in sequence.
 *   4. Multiple previous operations work in sequence.
 *   5. Navigation does not accidentally scroll the background page.
 *   6. Navigation does not click unrelated controls.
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
    if (selector.includes("[aria-label*='Next card' i]") && (this.attributes["aria-label"] || "").toLowerCase().includes("next card")) return true;
    if (selector.includes("[aria-label*='Previous card' i]") && (this.attributes["aria-label"] || "").toLowerCase().includes("previous card")) return true;
    if (selector.includes("div[role='dialog']") && this.attributes.role === "dialog") return true;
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
  constructor(src) {
    super("VIDEO");
    this.paused = false;
    this.ended = false;
    this.muted = false;
    this.volume = 1.0;
    this.currentTime = 5.0;
    this.currentSrc = src;
    this.src = src;
  }
  play() { this.paused = false; return Promise.resolve(); }
  pause() { this.paused = true; }
  addEventListener() {}
  removeEventListener() {}
}

let windowScrollCallCount = 0;
let documentScrollCallCount = 0;

global.window = {
  location: { hostname: "facebook.com", href: "https://www.facebook.com/reel/10001", pathname: "/reel/10001" },
  innerHeight: 800,
  innerWidth: 1200,
  getComputedStyle: () => ({ display: "block", visibility: "visible", opacity: "1", overflowY: "auto" }),
  scrollBy: () => { windowScrollCallCount++; },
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
global.document.documentElement.scrollBy = () => { documentScrollCallCount++; };
global.KeyboardEvent = function(type, opts) { return { type, ...opts }; };
global.chrome = {
  runtime: { onMessage: { addListener: () => {} } }
};

// Load content.js
const contentJsCode = fs.readFileSync(path.join(__dirname, "content.js"), "utf8");
eval(contentJsCode);

async function runFacebookNavigationValidation() {
  console.log("================================================================================");
  console.log("SECTION 5: FACEBOOK REELS NAVIGATION DEEP VALIDATION");
  console.log("================================================================================");

  let reelSequence = [
    "https://facebook.com/reel/video_reel_001.mp4",
    "https://facebook.com/reel/video_reel_002.mp4",
    "https://facebook.com/reel/video_reel_003.mp4"
  ];
  let currentReelIndex = 0;

  const currentVideo = new MockVideoElement(reelSequence[currentReelIndex]);
  const dialogContainer = new MockElement("div", { role: "dialog" });
  dialogContainer.children.push(currentVideo);
  currentVideo.parentElement = dialogContainer;

  const nextBtn = new MockElement("div", { role: "button", "aria-label": "Next card" });
  const prevBtn = new MockElement("div", { role: "button", "aria-label": "Previous card" });
  const unrelatedBtn = new MockElement("div", { role: "button", "aria-label": "Share to Story" });

  let nextClicked = 0;
  let prevClicked = 0;
  let unrelatedClicked = 0;

  nextBtn.onclick = () => {
    nextClicked++;
    if (currentReelIndex < reelSequence.length - 1) {
      currentReelIndex++;
      currentVideo.currentSrc = reelSequence[currentReelIndex];
      currentVideo.src = reelSequence[currentReelIndex];
      window.location.href = `https://www.facebook.com/reel/1000${currentReelIndex + 1}`;
    }
  };

  prevBtn.onclick = () => {
    prevClicked++;
    if (currentReelIndex > 0) {
      currentReelIndex--;
      currentVideo.currentSrc = reelSequence[currentReelIndex];
      currentVideo.src = reelSequence[currentReelIndex];
      window.location.href = `https://www.facebook.com/reel/1000${currentReelIndex + 1}`;
    }
  };

  unrelatedBtn.onclick = () => { unrelatedClicked++; };

  dialogContainer.children.push(nextBtn, prevBtn, unrelatedBtn);

  document.querySelectorAll = (sel) => {
    if (sel === "video") return [currentVideo];
    if (sel.includes("Next card")) return [nextBtn];
    if (sel.includes("Previous card")) return [prevBtn];
    return [dialogContainer];
  };

  document.querySelector = (sel) => {
    if (sel === "video") return currentVideo;
    if (sel.includes("dialog")) return dialogContainer;
    if (sel.includes("Next card") || sel.includes("Next")) return nextBtn;
    if (sel.includes("Previous card") || sel.includes("Previous")) return prevBtn;
    return null;
  };

  let passed = 0;
  let total = 0;

  // Test 1: Next Operation 1 (Reel 1 -> Reel 2)
  total++;
  windowScrollCallCount = 0;
  console.log("\n[Test 1] Executing Next Video (Reel 1 -> Reel 2)...");
  const nav1 = await handleFeedNavigation("next", "facebook");
  const test1Passed = nav1.success && currentReelIndex === 1 && currentVideo.currentSrc === reelSequence[1];
  console.log(`  Target:   ${reelSequence[1]}`);
  console.log(`  Actual:   ${currentVideo.currentSrc}`);
  console.log(`  Result:   ${test1Passed ? "PASS" : "FAIL"} (success=${nav1.success}, state_verified=${nav1.state_verified})`);
  if (test1Passed) passed++;

  // Test 2: Next Operation 2 (Reel 2 -> Reel 3)
  total++;
  console.log("\n[Test 2] Executing Multiple Next (Reel 2 -> Reel 3)...");
  const nav2 = await handleFeedNavigation("next", "facebook");
  const test2Passed = nav2.success && currentReelIndex === 2 && currentVideo.currentSrc === reelSequence[2];
  console.log(`  Target:   ${reelSequence[2]}`);
  console.log(`  Actual:   ${currentVideo.currentSrc}`);
  console.log(`  Result:   ${test2Passed ? "PASS" : "FAIL"} (success=${nav2.success}, state_verified=${nav2.state_verified})`);
  if (test2Passed) passed++;

  // Test 3: Previous Operation 1 (Reel 3 -> Reel 2)
  total++;
  console.log("\n[Test 3] Executing Previous Video (Reel 3 -> Reel 2)...");
  const nav3 = await handleFeedNavigation("previous", "facebook");
  const test3Passed = nav3.success && currentReelIndex === 1 && currentVideo.currentSrc === reelSequence[1];
  console.log(`  Target:   ${reelSequence[1]}`);
  console.log(`  Actual:   ${currentVideo.currentSrc}`);
  console.log(`  Result:   ${test3Passed ? "PASS" : "FAIL"} (success=${nav3.success}, state_verified=${nav3.state_verified})`);
  if (test3Passed) passed++;

  // Test 4: Previous Operation 2 (Reel 2 -> Reel 1)
  total++;
  console.log("\n[Test 4] Executing Multiple Previous (Reel 2 -> Reel 1)...");
  const nav4 = await handleFeedNavigation("previous", "facebook");
  const test4Passed = nav4.success && currentReelIndex === 0 && currentVideo.currentSrc === reelSequence[0];
  console.log(`  Target:   ${reelSequence[0]}`);
  console.log(`  Actual:   ${currentVideo.currentSrc}`);
  console.log(`  Result:   ${test4Passed ? "PASS" : "FAIL"} (success=${nav4.success}, state_verified=${nav4.state_verified})`);
  if (test4Passed) passed++;

  // Test 5: Background Page Scroll Isolation
  total++;
  console.log("\n[Test 5] Verifying Background Page Scroll Isolation in Reel Modal...");
  const isolationPassed = windowScrollCallCount === 0 && documentScrollCallCount === 0;
  console.log(`  window.scrollBy calls:         ${windowScrollCallCount} (Expected: 0)`);
  console.log(`  documentElement.scrollBy calls: ${documentScrollCallCount} (Expected: 0)`);
  console.log(`  Result:                        ${isolationPassed ? "PASS" : "FAIL"}`);
  if (isolationPassed) passed++;

  // Test 6: Unrelated Control Isolation
  total++;
  console.log("\n[Test 6] Verifying Unrelated Controls Were NOT Clicked...");
  const unrelatedPassed = unrelatedClicked === 0 && nextClicked === 2 && prevClicked === 2;
  console.log(`  Next button clicks:      ${nextClicked} (Expected: 2)`);
  console.log(`  Prev button clicks:      ${prevClicked} (Expected: 2)`);
  console.log(`  Unrelated button clicks: ${unrelatedClicked} (Expected: 0)`);
  console.log(`  Result:                  ${unrelatedPassed ? "PASS" : "FAIL"}`);
  if (unrelatedPassed) passed++;

  console.log(`\n================================================================================`);
  console.log(`FACEBOOK REELS NAVIGATION RESULTS: ${passed} / ${total} PASSED`);
  console.log(`================================================================================`);
  process.exit(passed === total ? 0 : 1);
}

runFacebookNavigationValidation();
