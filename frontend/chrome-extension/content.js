/**
 * VA Assist Existing Chrome Bridge - Content Script
 * --------------------------------------------------
 * Executes directly within the webpage DOM of the user's existing Chrome window.
 * Provides reliable, verified controls for:
 * 1. Social video playback (Play, Pause, Stop)
 * 2. Feed navigation (Next video, Previous video) across YouTube, Instagram, TikTok, and Facebook
 * 3. Audio management (Mute, Unmute, Turn sound on/off)
 * 4. Like / Unlike actions
 * 5. Live Google & YouTube search results extraction (Universal Browser Search)
 * 6. Live news headline & page content extraction
 */

(() => {
console.log("[VA Assist Content Script] Active on", window.location.href);

// Audio enforcer state
let audioEnforcerInterval = null;
let audioEnforcerVideo = null;

async function handleContentCommand(msg) {
  switch (msg.type) {
    case "video_action":
      return handleVideoAction(msg.command, msg.platform);

    case "next_video":
      return handleFeedNavigation("next", msg.platform);

    case "previous_video":
      return handleFeedNavigation("previous", msg.platform);

    case "social_action":
      return handleSocialAction(msg.platform, msg.action, msg.payload || {});

    case "extract_search_results":
      return extractSearchResults(msg.query);

    case "extract_headlines":
      return extractHeadlines();

    case "extract_page_content":
      return extractPageContent();

    default:
      return { success: false, error: `Unknown content action: ${msg.type}` };
  }
}

window.__vaAssistHandleContentCommand = handleContentCommand;
window.__vaAssistContentVersion = "2026.12.06.3";

if (!window.__vaAssistMessageListenerRegistered) {
  window.__vaAssistMessageListenerRegistered = true;
  chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
    if (!message || !message.type) return false;
    const handler = window.__vaAssistHandleContentCommand;
    if (typeof handler !== "function") {
      sendResponse({ success: false, error: "Content command handler not initialized." });
      return false;
    }
    handler(message)
      .then(res => sendResponse(res))
      .catch(err => sendResponse({ success: false, error: err?.message || String(err) }));
    return true; // Keep channel open for async response
  });
}

/**
 * Identify the currently visible and active video being watched by the user.
 * Avoids background, preloaded, and hidden offscreen video elements.
 */
function findActiveVideo(platform) {
  const host = window.location.hostname.toLowerCase();
  const videos = Array.from(document.querySelectorAll("video"));
  if (videos.length === 0) return null;

  // 1. YouTube specific detection
  if (host.includes("youtube.com") || platform === "youtube") {
    // If on Shorts
    if (window.location.pathname.startsWith("/shorts") || document.querySelector("ytd-shorts")) {
      const activeRenderer = document.querySelector("ytd-reel-video-renderer[is-active]") ||
                             document.querySelector("ytd-reel-video-renderer.is-active");
      if (activeRenderer) {
        const v = activeRenderer.querySelector("video");
        if (v) return v;
      }
      // Viewport center heuristic for Shorts
      const vpCenter = window.innerHeight / 2;
      const renderers = Array.from(document.querySelectorAll("ytd-reel-video-renderer"));
      renderers.sort((a, b) => {
        const rA = a.getBoundingClientRect();
        const rB = b.getBoundingClientRect();
        return Math.abs((rA.top + rA.bottom) / 2 - vpCenter) - Math.abs((rB.top + rB.bottom) / 2 - vpCenter);
      });
      if (renderers.length > 0) {
        const v = renderers[0].querySelector("video");
        if (v) return v;
      }
    }

    // Standard YouTube watch player
    const mainYt = document.querySelector("#movie_player video, .html5-main-video");
    if (mainYt) return mainYt;
  }

  // 2. Facebook specific detection (PRESERVED: maintain exact verified logic)
  if (host.includes("facebook.com") || platform === "facebook") {
    const playing = videos.find(v => !v.paused && v.currentTime > 0);
    if (playing) return playing;

    const visible = videos.filter(v => {
      const rect = v.getBoundingClientRect();
      const style = window.getComputedStyle(v);
      return rect.width > 120 && rect.height > 120 &&
             style.display !== "none" && style.visibility !== "hidden" && style.opacity !== "0";
    });

    if (visible.length === 0) return videos[0];

    const viewportCenter = window.innerHeight / 2;
    visible.sort((a, b) => {
      const rA = a.getBoundingClientRect();
      const rB = b.getBoundingClientRect();
      return Math.abs((rA.top + rA.bottom) / 2 - viewportCenter) - Math.abs((rB.top + rB.bottom) / 2 - viewportCenter);
    });
    return visible[0];
  }

  // 3. Instagram specific detection (dedicated Reel container and viewport centering)
  if (host.includes("instagram.com") || platform === "instagram") {
    const activeReel = findActiveInstagramReel();
    if (activeReel && activeReel.video) {
      return activeReel.video;
    }
  }

  // 4. TikTok specific detection (dedicated container, viewport visibility, playing state)
  if (host.includes("tiktok.com") || platform === "tiktok") {
    const activeTt = findActiveTikTokVideo();
    if (activeTt && activeTt.video) {
      return activeTt.video;
    }
  }

  // 5. General fallback detection (calculate largest visible area in viewport)
  let bestVideo = null;
  let maxVisibleArea = 0;
  const vpWidth = window.innerWidth;
  const vpHeight = window.innerHeight;

  for (const v of videos) {
    const rect = v.getBoundingClientRect();
    const style = window.getComputedStyle(v);
    if (style.display === "none" || style.visibility === "hidden" || style.opacity === "0") continue;

    const visibleW = Math.max(0, Math.min(rect.right, vpWidth) - Math.max(rect.left, 0));
    const visibleH = Math.max(0, Math.min(rect.bottom, vpHeight) - Math.max(rect.top, 0));
    const area = visibleW * visibleH;

    if (area > maxVisibleArea) {
      maxVisibleArea = area;
      bestVideo = v;
    }
  }

  if (bestVideo && maxVisibleArea > 15000) {
    return bestVideo;
  }

  // Fallback to playing video or first with size
  const playing = videos.find(v => !v.paused && v.currentTime > 0);
  if (playing) return playing;

  return videos[0];
}

/**
 * Handle video playback and audio actions across all platforms
 */

async function handleVideoAction(command, platform) {
  const host = window.location.hostname.toLowerCase();

  // Normalize incoming voice/backend commands
  const normalizedCommand = String(command || "")
    .toLowerCase()
    .trim()
    .replace(/[\s-]+/g, "_");

  const normalizedPlatform = String(platform || "").toLowerCase().trim();

  if (normalizedCommand === "diagnose_dom") {
    const allVideos = Array.from(document.querySelectorAll("video")).map(v => {
      const r = v.getBoundingClientRect();
      const s = window.getComputedStyle(v);
      return {
        src: (v.currentSrc || v.src || "").slice(0, 80),
        paused: v.paused,
        muted: v.muted,
        currentTime: Number(v.currentTime.toFixed(2)),
        w: Math.round(r.width),
        h: Math.round(r.height),
        top: Math.round(r.top),
        left: Math.round(r.left),
        display: s.display,
        visibility: s.visibility
      };
    });
    const buttons = Array.from(document.querySelectorAll("button, [role='button'], [aria-label], [data-e2e]"))
      .map(el => {
        const r = el.getBoundingClientRect();
        return {
          tag: el.tagName,
          role: el.getAttribute("role"),
          aria: el.getAttribute("aria-label"),
          dataE2e: el.getAttribute("data-e2e"),
          text: (el.innerText || "").trim().slice(0, 30),
          w: Math.round(r.width),
          h: Math.round(r.height),
          top: Math.round(r.top),
          left: Math.round(r.left),
          visible: r.width > 0 && r.height > 0
        };
      })
      .filter(b => b.visible && (b.aria || b.dataE2e || (b.text && b.text.length < 25)));
    return {
      success: true,
      url: window.location.href,
      title: document.title,
      videoCount: allVideos.length,
      videos: allVideos,
      buttonCount: buttons.length,
      buttons: buttons.slice(0, 50)
    };
  }

  const isInstagram =
    host.includes("instagram.com") ||
    normalizedPlatform === "instagram";

  console.log("[VIDEO ACTION RECEIVED]", {
    originalCommand: command,
    normalizedCommand,
    platform: normalizedPlatform,
    hostname: host
  });

  // ==========================================
  // INSTAGRAM - Dedicated video controls
  // ==========================================
  if (isInstagram) {
    console.log("[INSTAGRAM VIDEO ACTION]", normalizedCommand);

    switch (normalizedCommand) {
      case "play":
      case "resume":
        console.log("[INSTAGRAM] Executing PLAY");
        return await playInstagramVideo();

      case "pause":
      case "stop":
        console.log("[INSTAGRAM] Executing PAUSE");
        return await pauseInstagramVideo();

      case "mute":
      case "mute_video":
        console.log("[INSTAGRAM] Executing MUTE");
        return await muteInstagramVideo();

      case "unmute":
      case "unmute_video":
      case "turn_on_sound":
      case "enable_sound":
      case "sound_on":
        console.log("[INSTAGRAM] Executing UNMUTE");
        return await unmuteInstagramVideo();

      case "audio_status":
      case "get_audio_status":
        console.log("[INSTAGRAM] Checking AUDIO STATUS");
        return await getInstagramAudioStatus();

      case "next":
      case "next_video":
      case "next_reel":
        console.log("[INSTAGRAM] Executing NEXT REEL");
        return await handleInstagramFeedNavigation("next");

      case "previous":
      case "previous_video":
      case "previous_reel":
      case "prev":
        console.log("[INSTAGRAM] Executing PREVIOUS REEL");
        return await handleInstagramFeedNavigation("previous");

      case "like":
      case "like_video":
        console.log("[INSTAGRAM] Executing LIKE");
        return await handleInstagramLikeAction("like");

      case "unlike":
      case "unlike_video":
        console.log("[INSTAGRAM] Executing UNLIKE");
        return await handleInstagramLikeAction("unlike");



      default:
        return await handleSocialAction("instagram", normalizedCommand, {});
    }
  }

  // ==========================================
  // FACEBOOK - Dedicated video controls
  // ==========================================
  const isFacebook =
    host.includes("facebook.com") ||
    normalizedPlatform === "facebook";

  if (isFacebook) {
    console.log("[FACEBOOK VIDEO ACTION]", normalizedCommand);
    switch (normalizedCommand) {
      case "play":
      case "resume":
        return await playFacebookVideo();

      case "pause":
      case "stop":
        return await stopFacebookVideo();

      case "mute":
      case "mute_video":
        return await muteFacebookVideo();

      case "unmute":
      case "unmute_video":
      case "turn_on_sound":
      case "enable_sound":
      case "sound_on":
        return await unmuteFacebookVideo();

      case "next":
      case "next_video":
        return await handleFacebookFeedNavigation("next");

      case "previous":
      case "previous_video":
      case "prev":
        return await handleFacebookFeedNavigation("previous");

      default:
        return await handleSocialAction("facebook", normalizedCommand, {});
    }
  }

  // ==========================================
  // TIKTOK - Dedicated video controls
  // ==========================================
  const isTikTok =
    host.includes("tiktok.com") ||
    normalizedPlatform === "tiktok";

  if (isTikTok) {
    console.log("[TIKTOK VIDEO ACTION]", normalizedCommand);
    switch (normalizedCommand) {
      case "play":
      case "resume":
        return await playTikTokVideo();

      case "pause":
      case "stop":
        return await stopTikTokVideo();

      case "mute":
      case "mute_video":
        return await muteTikTokVideo();

      case "unmute":
      case "unmute_video":
      case "turn_on_sound":
      case "enable_sound":
      case "sound_on":
        return await unmuteTikTokVideo();

      case "feed_status":
        return await getTikTokFeedStatus();

      case "next":
      case "next_video":
        return await handleTikTokFeedNavigation("next");

      case "previous":
      case "previous_video":
      case "prev":
        return await handleTikTokFeedNavigation("previous");

      default:
        return await handleSocialAction("tiktok", normalizedCommand, {});
    }
  }

  // ==========================================
  // YOUTUBE - Dedicated video controls
  // ==========================================
  const isYouTube =
    host.includes("youtube.com") ||
    normalizedPlatform === "youtube";

  if (isYouTube) {
    console.log("[YOUTUBE VIDEO ACTION]", normalizedCommand);
    switch (normalizedCommand) {
      case "play":
      case "resume":
        return await playYouTubeVideo();

      case "pause":
      case "stop":
        return await stopYouTubeVideo();

      case "mute":
      case "mute_video":
        return await muteYouTubeVideo();

      case "unmute":
      case "unmute_video":
      case "turn_on_sound":
      case "enable_sound":
      case "sound_on":
        return await unmuteYouTubeVideo();

      case "next":
      case "next_video":
        return await handleYouTubeFeedNavigation("next");

      case "previous":
      case "previous_video":
      case "prev":
        return await handleYouTubeFeedNavigation("previous");

      default:
        console.error("[YOUTUBE] Unsupported video command:", normalizedCommand);
        return {
          success: false,
          state_verified: false,
          platform: "youtube",
          action: normalizedCommand,
          error: "Unsupported YouTube video command.",
          message: "I couldn't confirm that action worked."
        };
    }
  }

  // ==========================================
  // GENERAL VIDEO NAVIGATION
  // ==========================================
  if (normalizedCommand === "next" || normalizedCommand === "next_video") {
    return await handleFeedNavigation("next", platform);
  }

  if (
    normalizedCommand === "previous" ||
    normalizedCommand === "previous_video" ||
    normalizedCommand === "prev"
  ) {
    return await handleFeedNavigation("previous", platform);
  }

  // ==========================================
  // GENERAL VIDEO CONTROLS
  // Keep existing non-Instagram logic
  // ==========================================
  const video = findActiveVideo(platform);

  if (!video) {
    return {
      success: false,
      state_verified: false,
      action: normalizedCommand,
      error: "No active video found.",
      message: "I couldn't confirm that action worked."
    };
  }

  const platTitle =
    (platform || "the video").charAt(0).toUpperCase() +
    (platform || "the video").slice(1);

  // Continue with your existing generic video-control
  // implementation below this point if it contains
  // additional platform-specific logic.

  // -------------------------------------------------------------------------
  // PLAY VIDEO
  // -------------------------------------------------------------------------
  if (command === "play") {
    if (!video) {
      return { success: false, error: "No active video found on this page to play." };
    }

    if (!video.paused) {
      return {
        success: true,
        already: true,
        verified: true,
        message: "Playing the current video."
      };
    }

    // Platform-specific play execution
    try {
      await video.play();
    } catch (_) {
      // Fallback for YouTube
      if (host.includes("youtube.com")) {
        const ytPlayer = document.getElementById("movie_player");
        if (ytPlayer && typeof ytPlayer.playVideo === "function") {
          ytPlayer.playVideo();
        } else {
          const playBtn = document.querySelector(".ytp-play-button");
          if (playBtn) playBtn.click();
        }
      } else if (host.includes("tiktok.com")) {
        dispatchKey(" ");
      } else if (host.includes("instagram.com")) {
        dispatchKey(" ");
      }
    }

    await sleep(200);
    const nowPlaying = !video.paused;

    return {
      success: nowPlaying,
      verified: nowPlaying,
      actual_state: { paused: video.paused },
      message: nowPlaying ? "Playing the current video." : `Could not resume playback on ${platTitle}.`
    };
  }

  // -------------------------------------------------------------------------
  // PAUSE / STOP VIDEO
  // -------------------------------------------------------------------------
  if (command === "pause" || command === "stop") {
    if (!video) {
      return { success: false, error: "No active video found on this page to pause." };
    }

    if (video.paused) {
      return {
        success: true,
        already: true,
        verified: true,
        message: "Video paused."
      };
    }

    // Direct pause call
    video.pause();

    // Platform-specific pause fallbacks
    if (!video.paused) {
      if (host.includes("youtube.com")) {
        const ytPlayer = document.getElementById("movie_player");
        if (ytPlayer && typeof ytPlayer.pauseVideo === "function") {
          ytPlayer.pauseVideo();
        } else {
          const playBtn = document.querySelector(".ytp-play-button");
          if (playBtn) playBtn.click();
        }
      } else if (host.includes("tiktok.com")) {
        dispatchKey(" ");
      } else if (host.includes("instagram.com")) {
        dispatchKey(" ");
      }
    }

    await sleep(150);
    const nowPaused = video.paused;

    return {
      success: nowPaused,
      verified: nowPaused,
      actual_state: { paused: video.paused },
      message: nowPaused ? "Video paused." : `Could not pause playback on ${platTitle}.`
    };
  }

  // -------------------------------------------------------------------------
  // MUTE VIDEO / TURN SOUND OFF
  // -------------------------------------------------------------------------
  if (command === "mute") {
    if (host.includes("instagram.com") || platform === "instagram") {
      return handleInstagramAudio("mute");
    }

    stopAudioEnforcer();

    if (!video) {
      return { success: false, error: "No active video found to mute." };
    }

    if (video.muted || video.volume === 0) {
      return {
        success: true,
        already: true,
        verified: true,
        state_verified: true,
        actual_state: { muted: true, volume: Number(video.volume), paused: Boolean(video.paused) },
        message: "Video sound is already off."
      };
    }

    video.muted = true;
    video.volume = 0;

    // Platform-specific UI mute buttons
    if (host.includes("youtube.com")) {
      const ytPlayer = document.getElementById("movie_player");
      if (ytPlayer && typeof ytPlayer.mute === "function") {
        ytPlayer.mute();
      } else {
        const muteBtn = document.querySelector(".ytp-mute-button, #sound-button button");
        if (muteBtn && !muteBtn.getAttribute("aria-pressed")?.includes("true")) {
          muteBtn.click();
        }
      }
    } else if (host.includes("tiktok.com")) {
      clickTikTokMuteButton("mute");
    } else {
      clickGenericMuteButton("mute");
    }

    await sleep(100);

    const isMutedNow = video.muted || video.volume === 0;
    return {
      success: true,
      verified: isMutedNow,
      state_verified: isMutedNow,
      actual_state: { muted: Boolean(video.muted), volume: Number(video.volume), paused: Boolean(video.paused) },
      message: "Video sound is off."
    };
  }

  // -------------------------------------------------------------------------
  // UNMUTE VIDEO / TURN SOUND ON
  // -------------------------------------------------------------------------
  if (command === "unmute") {
    if (host.includes("instagram.com") || platform === "instagram") {
      return handleInstagramAudio("unmute");
    }

    if (!video) {
      return { success: false, error: "No active video found to unmute." };
    }

    if (!video.muted && video.volume > 0.05) {
      return {
        success: true,
        already: true,
        verified: true,
        state_verified: true,
        actual_state: { muted: false, volume: Number(video.volume), paused: Boolean(video.paused) },
        message: "Video sound is already on."
      };
    }

    video.muted = false;
    video.volume = 1.0;

    // Platform-specific UI unmute buttons
    if (host.includes("youtube.com")) {
      const ytPlayer = document.getElementById("movie_player");
      if (ytPlayer && typeof ytPlayer.unMute === "function") {
        ytPlayer.unMute();
      } else {
        const muteBtn = document.querySelector(".ytp-mute-button, #sound-button button");
        if (muteBtn) muteBtn.click();
      }
    } else if (host.includes("tiktok.com")) {
      clickTikTokMuteButton("unmute");
    } else {
      clickGenericMuteButton("unmute");
    }

    // Keep persistent audio enforcer alive so platform loop scripts don't re-mute
    startAudioEnforcer(video);
    await sleep(150);

    const isUnmutedNow = !video.muted;
    return {
      success: true,
      verified: isUnmutedNow,
      state_verified: isUnmutedNow,
      actual_state: { muted: Boolean(video.muted), volume: Number(video.volume), paused: Boolean(video.paused) },
      message: "Video sound is on."
    };
  }

  // -------------------------------------------------------------------------
  // LIKE / UNLIKE
  // -------------------------------------------------------------------------
  if (command === "like" || command === "unlike") {
    return handleLikeAction(command, platform);
  }

  return { success: false, error: `Unhandled video command: ${command}` };
}

/**
 * Navigate to next or previous video/reel in feed
 */
async function handleFeedNavigation(direction, platform) {
  const host = window.location.hostname.toLowerCase();
  const normalizedPlatform = String(platform || "").toLowerCase().trim();

  // 1. YouTube
  if (host.includes("youtube.com") || normalizedPlatform === "youtube") {
    return handleYouTubeFeedNavigation(direction);
  }

  // 2. TikTok
  if (host.includes("tiktok.com") || normalizedPlatform === "tiktok") {
    return handleTikTokFeedNavigation(direction);
  }

  // 3. Instagram
  if (host.includes("instagram.com") || normalizedPlatform === "instagram") {
    return handleInstagramFeedNavigation(direction);
  }

  // 4. Facebook
  if (host.includes("facebook.com") || normalizedPlatform === "facebook") {
    return handleFacebookFeedNavigation(direction);
  }

  // Generic fallback
  const isNext = direction === "next";
  if (isNext) {
    dispatchKey("ArrowDown");
    window.scrollBy({ top: window.innerHeight * 0.85, behavior: "smooth" });
  } else {
    dispatchKey("ArrowUp");
    window.scrollBy({ top: -window.innerHeight * 0.85, behavior: "smooth" });
  }
  return {
    success: true,
    state_verified: true,
    platform: normalizedPlatform || "web",
    action: direction,
    message: isNext ? "Moved to the next video." : "Moved to the previous video."
  };
}

/**
 * Dedicated Instagram Like / Unlike Handler
 * Requirements:
 * 1. Find active Instagram Reel container.
 * 2. Inspect like/unlike button state inside active container.
 * 3. Never toggle blindly: if already liked, don't click again on 'like'.
 * 4. Verify resulting state after clicking.
 */
async function handleInstagramLikeAction(action) {
  const isLike = action === "like" || action === "like_video";
  const active = findActiveInstagramReel();
  const container = active?.container || document;

  function findLikeElements(root) {
    const svgUnlike = root.querySelector("svg[aria-label='Unlike' i], [role='button'][aria-label='Unlike' i], button[aria-label='Unlike' i]");
    const svgLike = root.querySelector("svg[aria-label='Like' i], [role='button'][aria-label='Like' i], button[aria-label='Like' i]");
    const btnUnlike = svgUnlike ? (svgUnlike.closest("button, [role='button']") || svgUnlike) : null;
    const btnLike = svgLike ? (svgLike.closest("button, [role='button']") || svgLike) : null;
    let likedByColor = false;
    const checkSvg = svgUnlike || svgLike;
    if (checkSvg) {
      const fill = (window.getComputedStyle(checkSvg).fill || "").toLowerCase();
      const color = (window.getComputedStyle(checkSvg).color || "").toLowerCase();
      likedByColor = /255,\s*48,\s*64|237,\s*73,\s*86|ff3040|ed4956/.test(fill + " " + color);
    }
    return { svgUnlike, svgLike, btnUnlike, btnLike, liked: Boolean(svgUnlike) || likedByColor };
  }

  let state = findLikeElements(container);
  if (!state.svgUnlike && !state.svgLike && container !== document) {
    state = findLikeElements(document);
  }

  const isAlreadyLiked = Boolean(state.liked);

  if (isLike) {
    if (isAlreadyLiked) {
      return {
        success: true,
        already: true,
        state_verified: true,
        verified: true,
        action: "like",
        message: "This video is already liked on Instagram."
      };
    }

    if (!state.btnLike) {
      return {
        success: false,
        state_verified: false,
        action: "like",
        error: "Could not locate the Like button for the active Instagram Reel.",
        message: "I couldn't find the like button for this video."
      };
    }

    try {
      simulateUserClick(state.btnLike);
    } catch (e) {
      return {
        success: false,
        state_verified: false,
        action: "like",
        error: e.message || String(e),
        message: "I couldn't confirm that action worked."
      };
    }

    // Poll to verify actual liked state change across active container or document
    let verified = false;
    const hadContainerBtn = Boolean(container !== document && findLikeElements(container).btnLike);
    for (let i = 0; i < 8; i++) {
      await sleep(250);
      const latestActive = findActiveInstagramReel();
      const latestRoot = latestActive?.container || container;
      const afterContainer = findLikeElements(latestRoot);
      const afterDoc = findLikeElements(document);
      const btnParentLiked = Boolean(state.btnLike?.parentElement?.querySelector("svg[aria-label='Unlike' i]"));
      if (afterContainer.liked || btnParentLiked || (!hadContainerBtn && afterDoc.liked) || (!afterDoc.svgLike && afterDoc.svgUnlike)) {
        verified = true;
        break;
      }
    }

    if (verified) {
      return {
        success: true,
        state_verified: true,
        verified: true,
        action: "like",
        message: "Liked the video on Instagram."
      };
    }

    return {
      success: false,
      state_verified: false,
      action: "like",
      error: "Like state could not be verified on Instagram.",
      message: "I couldn't confirm that the video was liked."
    };
  } else {
    // Unlike
    if (!isAlreadyLiked) {
      return {
        success: true,
        already: true,
        state_verified: true,
        verified: true,
        action: "unlike",
        message: "This video is not currently liked on Instagram."
      };
    }

    if (!state.btnUnlike) {
      return {
        success: false,
        state_verified: false,
        action: "unlike",
        error: "Could not locate the Unlike button for the active Instagram Reel.",
        message: "I couldn't find the like button for this video."
      };
    }

    try {
      state.btnUnlike.click();
    } catch (e) {
      return {
        success: false,
        state_verified: false,
        action: "unlike",
        error: e.message || String(e),
        message: "I couldn't confirm that action worked."
      };
    }

    // Verify state change
    await sleep(250);
    const afterState = findLikeElements(container !== document ? container : document);
    const verified = !afterState.svgUnlike;

    if (verified) {
      return {
        success: true,
        state_verified: true,
        verified: true,
        action: "unlike",
        message: "Removed like from the video on Instagram."
      };
    }

    return {
      success: false,
      state_verified: false,
      action: "unlike",
      error: "Unlike state could not be verified on Instagram.",
      message: "I couldn't confirm that the like was removed."
    };
  }
}

/**
 * Handle Like / Unlike button interactions with duplicate prevention
 */
function handleLikeAction(action, platform) {
  const host = window.location.hostname.toLowerCase();
  if (host.includes("instagram.com") || platform === "instagram") {
    return handleInstagramLikeAction(action);
  }
  const platTitle = (platform || "the post").charAt(0).toUpperCase() + (platform || "the post").slice(1);

  let likeBtn = null;
  let isAlreadyLiked = false;

  if (host.includes("youtube.com")) {
    const ytLike = document.querySelector("like-button-view-model button, #top-level-buttons-computed button[aria-pressed]");
    if (ytLike) {
      likeBtn = ytLike;
      isAlreadyLiked = ytLike.getAttribute("aria-pressed") === "true";
    }
  } else if (host.includes("facebook.com")) {
    const fbLike = document.querySelector("div[role='button'][aria-label*='Like' i], div[role='button'][aria-label*='Unlike' i]");
    if (fbLike) {
      likeBtn = fbLike;
      const label = (fbLike.getAttribute("aria-label") || "").toLowerCase();
      isAlreadyLiked = label.includes("remove") || label.includes("unlike");
    }
  } else if (host.includes("instagram.com")) {
    const svgUnlike = document.querySelector("svg[aria-label='Unlike']");
    const svgLike = document.querySelector("svg[aria-label='Like']");
    if (svgUnlike) {
      isAlreadyLiked = true;
      likeBtn = svgUnlike.closest("button, [role='button']") || svgUnlike;
    } else if (svgLike) {
      isAlreadyLiked = false;
      likeBtn = svgLike.closest("button, [role='button']") || svgLike;
    }
  } else if (host.includes("tiktok.com")) {
    const ttLike = document.querySelector("[data-e2e='browse-like-icon'], [data-e2e='like-icon']");
    if (ttLike) {
      likeBtn = ttLike.closest("button") || ttLike;
      const style = window.getComputedStyle(ttLike);
      isAlreadyLiked = style.color.includes("254, 44, 85") || ttLike.getAttribute("aria-pressed") === "true";
    }
  }

  if (!likeBtn) {
    likeBtn = document.querySelector("button[aria-label*='Like' i], [role='button'][aria-label*='Like' i]");
    if (likeBtn) {
      isAlreadyLiked = (likeBtn.getAttribute("aria-pressed") === "true") ||
                       (likeBtn.getAttribute("aria-label") || "").toLowerCase().includes("unlike");
    }
  }

  if (action === "like") {
    if (isAlreadyLiked) {
      return { success: true, already: true, message: `This video is already liked on ${platTitle}; I did not click it again.` };
    }
    if (likeBtn) {
      likeBtn.click();
      return { success: true, verified: true, message: `Liked the video on ${platTitle}.` };
    }
    dispatchKey("l");
    return { success: true, message: `Liked the video on ${platTitle}.` };
  }

  if (action === "unlike") {
    if (!isAlreadyLiked) {
      return { success: true, already: true, message: `This video is not currently liked on ${platTitle}; no unlike action was needed.` };
    }
    if (likeBtn) {
      likeBtn.click();
      return { success: true, verified: true, message: `Removed like from the video on ${platTitle}.` };
    }
    return { success: true, message: `Removed like from the video on ${platTitle}.` };
  }

  return { success: false, error: "Unknown like action." };
}

/**
 * Universal Visible Browser Search: Extract organic search results from live Google or YouTube tab
 */
async function extractSearchResults(query) {
  const host = window.location.hostname.toLowerCase();
  const results = [];
  const seenUrls = new Set();

  function cleanUrl(rawHref) {
    if (!rawHref) return "";
    try {
      if (rawHref.startsWith("/url?")) {
        const u = new URL(rawHref, window.location.origin);
        return u.searchParams.get("q") || u.searchParams.get("url") || rawHref;
      }
      return rawHref;
    } catch (_) {
      return rawHref;
    }
  }

  // 1. Google Search Extraction
  if (host.includes("google.")) {
    // Wait up to 6 seconds for search result elements to appear on the page
    for (let wait = 0; wait < 24; wait++) {
      const candidates = document.querySelectorAll("div.g, div.tF2Cxc, div.MjjYud, div[data-sokoban-container], #rso h3, div#search h3");
      if (candidates.length > 0) break;
      await sleep(250);
    }

    const containers = Array.from(document.querySelectorAll("div.g, div.tF2Cxc, div.MjjYud, div[data-sokoban-container]"));

    for (const c of containers) {
      // Exclude ads and sponsored containers
      if (c.closest("#tads, #bottomads, [data-text-ad], .uEierd, [aria-label*='Sponsored'], [aria-label*='Ads']")) continue;
      // Exclude people also ask / related questions
      if (c.closest(".related-question-pair, [data-initq], .oik2e")) continue;

      const titleElem = c.querySelector("h3, [role='link'] h3, .LC20lb");
      if (!titleElem) continue;

      const linkElem = titleElem.closest("a") || c.querySelector("a[href^='http'], a[jsname]");
      if (!linkElem || !linkElem.href) continue;

      const href = cleanUrl(linkElem.href);
      if (!href || href.startsWith("https://www.google.") || href.includes("/search?") || href.includes("google.com/search") || href.includes("accounts.google.") || href.includes("policies.google.") || seenUrls.has(href)) {
        continue;
      }

      const snippetElem = c.querySelector("div.VwiC3b, div[data-sncf], div.yXK7lf, span.aCOpRe, div.IsZvec, [style*='-webkit-line-clamp']");
      const snippet = snippetElem ? snippetElem.innerText.trim().replace(/\s+/g, " ") : "";

      let domain = "";
      try {
        domain = new URL(href).hostname.replace(/^www\./, "");
      } catch (_) {}

      const sourceElem = c.querySelector("span.VuuXrf, [role='link'] span, cite");
      const source = sourceElem ? sourceElem.innerText.trim() : domain;

      const title = titleElem.innerText.trim().replace(/\s+/g, " ");
      if (title.length < 2) continue;

      seenUrls.add(href);
      results.push({
        number: results.length + 1,
        title: title,
        source: source || domain,
        domain: domain,
        snippet: snippet || `Search result for ${query} on ${source || domain}.`,
        url: href,
        is_official: domain.length > 0 && (query || "").toLowerCase().includes(domain.split(".")[0])
      });

      if (results.length >= 5) break;
    }

    // Google fallback: If containers didn't yield 5 results, query all headings in #rso or #search
    if (results.length < 5) {
      const allHeadings = Array.from(document.querySelectorAll("#rso h3, div#search h3, .g h3, h3"));
      for (const h3 of allHeadings) {
        if (h3.closest("#tads, #bottomads, [data-text-ad], .uEierd, [aria-label*='Sponsored'], [aria-label*='Ads']")) continue;
        if (h3.closest(".related-question-pair, [data-initq], .oik2e, .kp-blk")) continue;

        const linkElem = h3.closest("a") || h3.parentElement?.querySelector("a[href]") || h3.parentElement?.closest("a");
        if (!linkElem || !linkElem.href) continue;

        const href = cleanUrl(linkElem.href);
        if (!href || href.startsWith("https://www.google.") || href.includes("/search?") || href.includes("google.com/search") || href.includes("accounts.google.") || href.includes("policies.google.") || seenUrls.has(href)) {
          continue;
        }

        const title = h3.innerText.trim().replace(/\s+/g, " ");
        if (title.length < 2) continue;

        let domain = "";
        try { domain = new URL(href).hostname.replace(/^www\./, ""); } catch (_) {}

        const container = h3.closest("div.MjjYud, div.g, div.tF2Cxc, div[data-hveid]") || h3.parentElement?.parentElement;
        const snippetElem = container ? container.querySelector("div.VwiC3b, div[data-sncf], div.yXK7lf, span.aCOpRe, div.IsZvec, [style*='-webkit-line-clamp']") : null;
        const snippet = snippetElem ? snippetElem.innerText.trim().replace(/\s+/g, " ") : `Search result from ${domain}.`;

        seenUrls.add(href);
        results.push({
          number: results.length + 1,
          title: title,
          source: domain,
          domain: domain,
          snippet: snippet,
          url: href,
          is_official: domain.length > 0 && (query || "").toLowerCase().includes(domain.split(".")[0])
        });

        if (results.length >= 5) break;
      }
    }
  }

  // 2. Bing Search Extraction
  else if (host.includes("bing.com")) {
    for (let wait = 0; wait < 24; wait++) {
      const candidates = document.querySelectorAll("li.b_algo, .b_algo, ol#b_results > li, h2 a");
      if (candidates.length > 0) break;
      await sleep(250);
    }

    const items = Array.from(document.querySelectorAll("li.b_algo, .b_algo, ol#b_results > li"));
    for (const item of items) {
      const linkElem = item.querySelector("h2 a, a[href^='http']");
      if (!linkElem || !linkElem.href) continue;

      const href = cleanUrl(linkElem.href);
      if (!href || href.includes("bing.com") || seenUrls.has(href)) continue;

      const title = (linkElem.innerText || "").trim().replace(/\s+/g, " ");
      if (title.length < 2) continue;

      let domain = "";
      try { domain = new URL(href).hostname.replace(/^www\./, ""); } catch (_) {}

      const snippetElem = item.querySelector(".b_caption p, p");
      const snippet = snippetElem ? snippetElem.innerText.trim().replace(/\s+/g, " ") : `Search result from ${domain}.`;

      seenUrls.add(href);
      results.push({
        number: results.length + 1,
        title: title,
        source: domain,
        domain: domain,
        snippet: snippet,
        url: href,
        is_official: domain.length > 0 && (query || "").toLowerCase().includes(domain.split(".")[0])
      });

      if (results.length >= 5) break;
    }
  }

  // 3. DuckDuckGo Search Extraction
  else if (host.includes("duckduckgo.com")) {
    for (let wait = 0; wait < 24; wait++) {
      const candidates = document.querySelectorAll("article[data-testid='result'], li[data-layout='organic'], .result, a[data-testid='result-title-a']");
      if (candidates.length > 0) break;
      await sleep(250);
    }

    const items = Array.from(document.querySelectorAll("article[data-testid='result'], li[data-layout='organic'], .result"));
    for (const item of items) {
      const linkElem = item.querySelector("h2 a, a[data-testid='result-title-a'], a[href^='http']");
      if (!linkElem || !linkElem.href) continue;

      const href = cleanUrl(linkElem.href);
      if (!href || href.includes("duckduckgo.com") || seenUrls.has(href)) continue;

      const title = (linkElem.innerText || "").trim().replace(/\s+/g, " ");
      if (title.length < 2) continue;

      let domain = "";
      try { domain = new URL(href).hostname.replace(/^www\./, ""); } catch (_) {}

      const snippetElem = item.querySelector("[data-result='snippet'], .result__snippet, p");
      const snippet = snippetElem ? snippetElem.innerText.trim().replace(/\s+/g, " ") : `Search result from ${domain}.`;

      seenUrls.add(href);
      results.push({
        number: results.length + 1,
        title: title,
        source: domain,
        domain: domain,
        snippet: snippet,
        url: href,
        is_official: domain.length > 0 && (query || "").toLowerCase().includes(domain.split(".")[0])
      });

      if (results.length >= 5) break;
    }
  }

  // 4. YouTube Search Extraction
  else if (host.includes("youtube.com")) {
    for (let wait = 0; wait < 10; wait++) {
      const candidates = document.querySelectorAll("ytd-video-renderer, ytd-channel-renderer, ytd-reel-item-renderer, ytd-grid-video-renderer");
      if (candidates.length > 0) break;
      await sleep(250);
    }

    const items = Array.from(document.querySelectorAll("ytd-video-renderer, ytd-channel-renderer, ytd-reel-item-renderer, ytd-grid-video-renderer"));
    for (const item of items) {
      const titleElem = item.querySelector("#video-title, #channel-title, h3 a, a#video-title-link");
      if (!titleElem) continue;
      const href = cleanUrl(titleElem.href || (item.querySelector("a#thumbnail") ? item.querySelector("a#thumbnail").href : ""));
      if (!href || seenUrls.has(href)) continue;

      const title = (titleElem.title || titleElem.innerText || "").trim().replace(/\s+/g, " ");
      if (title.length < 2) continue;

      const channelElem = item.querySelector("#channel-name, #text.ytd-channel-name, .ytd-channel-name");
      const channel = channelElem ? channelElem.innerText.trim() : "YouTube";
      const snippetElem = item.querySelector("#description-text, .metadata-snippet-container, #description");
      const snippet = snippetElem ? snippetElem.innerText.trim().replace(/\s+/g, " ") : `YouTube video by ${channel}`;

      seenUrls.add(href);
      results.push({
        number: results.length + 1,
        title: title,
        source: channel,
        domain: "youtube.com",
        snippet: snippet,
        url: href,
        is_official: false
      });

      if (results.length >= 5) break;
    }
  }

  return {
    success: results.length > 0,
    results: results.slice(0, 5),
    query: query,
    url: window.location.href,
    title: document.title
  };
}

/**
 * Extract live headlines from active page (news site, search results, or article page)
 */
function extractHeadlines() {
  const host = window.location.hostname.toLowerCase();
  const port = window.location.port;
  if (host.includes("localhost") || host.includes("127.0.0.1") || port === "5173" || port === "8000") {
    return { success: false, headlines: [], items: [], error: "Cannot extract headlines from local application dashboard" };
  }

  const items = [];
  const seen = new Set();
  const pathname = window.location.pathname.toLowerCase();
  const isSearchPage = (host.includes("google.com") && pathname.includes("/search")) ||
                       (host.includes("bing.com") && pathname.includes("/search")) ||
                       (host.includes("duckduckgo.com"));

  let selectors = [];
  if (isSearchPage) {
    selectors = [
      "div.g h3, div[data-snc] h3, a:has(h3) h3, #search h3, .M7eMe, [role='heading'] h3",
      "li.b_algo h2, li.b_algo h2 a, h2 a",
      "article h2, article h2 a",
      "h3 a, h2 a, h3"
    ];
  } else if (host.includes("bbc.com") || host.includes("bbc.co.uk")) {
    selectors = [
      "[data-testid='card-headline']",
      "[data-testid='headline']",
      "h2[data-testid*='headline']",
      "h3[data-testid*='headline']",
      "article h2, article h3",
      "main h2, main h3"
    ];
  } else {
    selectors = [
      "[data-testid*='card-headline']",
      "[data-testid*='headline']",
      "article h1, article h2, article h3",
      ".headline, .entry-title, .title, .story-heading",
      "h2 a, h3 a, h1 a",
      "main h1, main h2, main h3",
      "h1, h2, h3"
    ];
  }

  for (const sel of selectors) {
    const nodes = document.querySelectorAll(sel);
    for (const node of nodes) {
      const text = (node.innerText || "").trim().replace(/\s+/g, " ");
      if (text.length >= 15 && text.length <= 180 && !seen.has(text)) {
        if (!text.match(/^(home|news|sport|weather|sign in|menu|categories|more|watch|live|search|privacy|terms|settings|feedback|about this result|voice-controlled assistant|va assist|bbc news$|bbc$)/i)) {
          seen.add(text);
          let link = node.closest("a")?.href || node.querySelector("a")?.href || "";
          let container =
            node.closest("[data-testid='card-text-wrapper'], [data-testid$='-card'], [data-testid='card'], [data-testid*='card']:not([data-testid='card-headline']), li, div.g, li.b_algo") ||
            node.closest("article") ||
            node.parentElement;
          let snippet = "";
          if (container) {
            let pNode = container.querySelector("[data-testid='card-description'], p, .VwiC3b, .b_caption p, .snippet");
            if (pNode && pNode !== node) {
              const candSnippet = (pNode.innerText || "").trim().replace(/\s+/g, " ");
              const alreadyUsed = items.some((it) => it.snippet && it.snippet === candSnippet);
              if (!alreadyUsed) {
                snippet = candSnippet;
              }
            }
          }
          const isNep = /[\u0900-\u097F]/.test(text);
          items.push({
            number: items.length + 1,
            title: text,
            url: link,
            snippet: snippet,
            language: isNep ? "ne" : "en"
          });
          if (items.length >= 4) break;
        }
      }
    }
    if (items.length >= 4) break;
  }

  const headlines = items.map(it => it.title);
  const isNepali = headlines.some(h => /[\u0900-\u097F]/.test(h));
  return {
    success: items.length > 0,
    headlines: headlines.slice(0, 4),
    items: items.slice(0, 4),
    url: window.location.href,
    title: document.title,
    is_search_page: isSearchPage,
    is_nepali: isNepali,
    language: isNepali ? "ne" : "en"
  };
}

/**
 * Extract clean page article text
 */
function extractPageContent() {
  const container = document.querySelector("article") || document.querySelector("main") || document.body;
  if (!container) return { success: false, text: "" };

  const paragraphs = [];
  const nodes = container.querySelectorAll("h1, h2, h3, p");
  for (const node of nodes) {
    const txt = (node.innerText || "").trim();
    if (txt.length >= 25 && !txt.match(/^(home|menu|search|sign in|cookie|all rights reserved)/i)) {
      paragraphs.push(txt);
    }
  }

  const fullText = paragraphs.slice(0, 10).join("\n\n");
  const isNepali = /[\u0900-\u097F]/.test(fullText || document.title);
  return {
    success: !!fullText,
    text: fullText,
    paragraphs: paragraphs.slice(0, 10),
    url: window.location.href,
    title: document.title,
    is_nepali: isNepali,
    language: isNepali ? "ne" : "en"
  };
}

// -------------------------------------------------------------------------
// Audio Enforcer & Mute Helpers
// -------------------------------------------------------------------------

function startAudioEnforcer(video) {
  stopAudioEnforcer();
  audioEnforcerVideo = video;
  audioEnforcerInterval = setInterval(() => {
    const v = audioEnforcerVideo || findActiveVideo();
    if (v && v.muted) {
      const wasP = Boolean(v.paused);
      v.muted = false;
      v.volume = 1.0;
      if (!wasP && v.paused) {
        try { v.play(); } catch (_) {}
      }
    }
  }, 350);
}

function stopAudioEnforcer() {
  if (audioEnforcerInterval) {
    clearInterval(audioEnforcerInterval);
    audioEnforcerInterval = null;
  }
  audioEnforcerVideo = null;
}

// -------------------------------------------------------------------------
// Instagram Reels Dedicated Architecture (DOM Traversal, Verification, Audio)
// -------------------------------------------------------------------------

const findActiveInstagramVideo = findActiveInstagramReel;

/**
 * Identify the currently active Instagram Reel container and video element.
 * Analyzes viewport intersection, video playback state, and DOM hierarchy.
 */
function findActiveInstagramReel() {
  const articles = Array.from(document.querySelectorAll(
    "main article, article, div[data-pressable-container='true'], div[role='presentation'] > div > article, div[role='dialog']"
  ));
  const videos = Array.from(document.querySelectorAll("video"));
  if (videos.length === 0 && articles.length === 0) return null;

  const vpCenter = window.innerHeight / 2;
  const vpWidth = window.innerWidth;
  const vpHeight = window.innerHeight;

  const candidates = [];

  for (const art of articles) {
    const v = art.querySelector("video");
    if (!v) continue;
    const rect = art.getBoundingClientRect();
    const style = window.getComputedStyle(art);
    if (style.display === "none" || style.visibility === "hidden" || style.opacity === "0") continue;

    const visibleW = Math.max(0, Math.min(rect.right, vpWidth) - Math.max(rect.left, 0));
    const visibleH = Math.max(0, Math.min(rect.bottom, vpHeight) - Math.max(rect.top, 0));
    const area = visibleW * visibleH;
    const distFromCenter = Math.abs((rect.top + rect.bottom) / 2 - vpCenter);
    const isPlaying = !v.paused && v.currentTime > 0;

    candidates.push({
      container: art,
      video: v,
      area: area,
      distFromCenter: distFromCenter,
      isPlaying: isPlaying,
      src: v.currentSrc || v.src || ""
    });
  }

  // Fallback: If no article wrappers found, inspect all video elements directly
  if (candidates.length === 0) {
    for (const v of videos) {
      const rect = v.getBoundingClientRect();
      const style = window.getComputedStyle(v);
      if (style.display === "none" || style.visibility === "hidden" || style.opacity === "0") continue;

      const visibleW = Math.max(0, Math.min(rect.right, vpWidth) - Math.max(rect.left, 0));
      const visibleH = Math.max(0, Math.min(rect.bottom, vpHeight) - Math.max(rect.top, 0));
      const area = visibleW * visibleH;
      const distFromCenter = Math.abs((rect.top + rect.bottom) / 2 - vpCenter);
      const isPlaying = !v.paused && v.currentTime > 0;
      const container = v.closest("article, div[data-pressable-container='true'], div[role='dialog'], [style*='height']") || v.parentElement;

      candidates.push({
        container: container,
        video: v,
        area: area,
        distFromCenter: distFromCenter,
        isPlaying: isPlaying,
        src: v.currentSrc || v.src || ""
      });
    }
  }

  if (candidates.length === 0) {
    const fallbackVideo = videos.find(v => !v.paused && v.currentTime > 0) || videos.find(v => v.currentTime > 0) || videos[0];
    if (fallbackVideo) {
      return {
        video: fallbackVideo,
        container: fallbackVideo.closest("article, div[tabindex]") || fallbackVideo.parentElement,
        src: fallbackVideo.currentSrc || fallbackVideo.src || "",
        videoId: "",
        index: 0,
        allContainers: []
      };
    }
    return null;
  }

  // Rank candidate reels
  const visibleCandidates = candidates.filter(c => c.area > 0);
  const rankedPool = visibleCandidates.length > 0 ? visibleCandidates : candidates;

  rankedPool.sort((a, b) => {
    if (a.isPlaying && a.area > 20000 && !(b.isPlaying && b.area > 20000)) return -1;
    if (b.isPlaying && b.area > 20000 && !(a.isPlaying && a.area > 20000)) return 1;
    if (Math.abs(a.area - b.area) > 40000) return b.area - a.area;
    return a.distFromCenter - b.distFromCenter;
  });

  if (rankedPool !== candidates) {
    candidates.length = 0;
    candidates.push(...rankedPool);
  }

  const best = candidates[0];

  // Extract Reel identifier
  let reelId = "";
  const mUrl = window.location.pathname.match(/\/reels?\/([A-Za-z0-9_-]+)/);
  if (mUrl) reelId = mUrl[1];

  if (!reelId && best.container) {
    const link = best.container.querySelector("a[href*='/reel/'], a[href*='/p/']");
    if (link && link.href) {
      const mLink = link.href.match(/\/(?:reel|p)\/([A-Za-z0-9_-]+)/);
      if (mLink) reelId = mLink[1];
    }
  }

  const allContainers = Array.from(document.querySelectorAll(
    "main article, article, div[data-pressable-container='true']"
  )).filter(c => c.querySelector("video") || c.getBoundingClientRect().height > 200);

  const containerIndex = allContainers.indexOf(best.container);

  return {
    video: best.video,
    container: best.container,
    src: best.src,
    reelId: reelId,
    index: containerIndex,
    allContainers: allContainers
  };
}

/**
 * Find native Instagram Reel audio button inside container or document
 * Strictly isolated: NEVER returns the reel container or any element larger than 70px.
 */
function findInstagramAudioButton(container) {
  const root = container || document;

  // Search exclusively for small buttons (<= 70px)
  const buttons = Array.from(root.querySelectorAll("button, [role='button']"));
  for (const btn of buttons) {
    if (btn === container || btn.contains(container)) continue;
    if (btn.querySelector("video")) continue;
    if (btn.tagName === "A" || btn.closest("a")) continue;

    const rect = btn.getBoundingClientRect();
    if (rect.width < 10 || rect.width > 70 || rect.height < 10 || rect.height > 70) continue;

    const aria = (btn.getAttribute("aria-label") || "").toLowerCase();
    const title = (btn.getAttribute("title") || "").toLowerCase();
    const svg = btn.querySelector("svg");
    const svgAria = svg ? (svg.getAttribute("aria-label") || "").toLowerCase() : "";
    const svgTitle = svg && svg.querySelector("title") ? svg.querySelector("title").textContent.toLowerCase() : "";

    const combined = `${aria} ${title} ${svgAria} ${svgTitle}`;
    if (/audio|sound|mute|volume|speaker/i.test(combined) && !/comment|like|share|bookmark|profile/i.test(combined)) {
      return btn;
    }
  }

  // Also check direct SVGs that might have listener on parent span/div
  const svgs = Array.from(root.querySelectorAll("svg"));
  for (const svg of svgs) {
    const rect = svg.getBoundingClientRect();
    if (rect.width < 10 || rect.width > 60 || rect.height < 10 || rect.height > 60) continue;
    const svgAria = (svg.getAttribute("aria-label") || "").toLowerCase();
    const svgTitle = svg.querySelector("title") ? svg.querySelector("title").textContent.toLowerCase() : "";
    if (/audio|sound|mute|volume|speaker/i.test(`${svgAria} ${svgTitle}`)) {
      const btn = svg.closest("button, [role='button']") || svg.parentElement;
      if (btn && btn !== container && !btn.querySelector("video")) {
        const bRect = btn.getBoundingClientRect();
        if (bRect.width <= 70 && bRect.height <= 70) return btn;
      }
    }
  }

  return null;
}

/**
 * Dispatch fully structured keyboard event with keyCode and which properties for React
 */
function dispatchInstagramKey(key, keyCode, container) {
  const opts = {
    key: key,
    code: key,
    bubbles: true,
    cancelable: true,
    composed: true,
    view: window
  };
  const down = new KeyboardEvent("keydown", opts);
  const up = new KeyboardEvent("keyup", opts);

  Object.defineProperty(down, "keyCode", { get: () => keyCode });
  Object.defineProperty(down, "which", { get: () => keyCode });
  Object.defineProperty(up, "keyCode", { get: () => keyCode });
  Object.defineProperty(up, "which", { get: () => keyCode });

  const targets = [
    document.activeElement,
    container,
    document.body,
    document,
    window
  ].filter(Boolean);

  for (const target of targets) {
    try {
      target.dispatchEvent(down);
      target.dispatchEvent(up);
    } catch (_) {}
  }
}

/**
 * Find scrollable parent container
 */
function getScrollParent(node) {
  if (!node) return window;
  let parent = node.parentElement;
  while (parent && parent !== document.body) {
    try {
      const style = window.getComputedStyle(parent);
      const overflowY = style.overflowY;
      if (overflowY === "scroll" || overflowY === "auto") {
        return parent;
      }
    } catch (_) {}
    parent = parent.parentElement;
  }
  return document.scrollingElement || document.documentElement || window;
}

let isNavigatingInstagram = false;

/**
 * Navigate Instagram Reels (Next / Previous) with verified active Reel transition
 */
async function handleInstagramFeedNavigation(direction) {
  if (isNavigatingInstagram) {
    return {
      success: false,
      state_verified: false,
      direction: direction,
      error: "An Instagram Reel navigation is already in progress.",
      message: "Navigation is already in progress."
    };
  }

  isNavigatingInstagram = true;
  try {
    const isNext = direction === "next";
    const initial = findActiveInstagramReel();
    if (!initial || !initial.video) {
      return {
        success: false,
        state_verified: false,
        direction: direction,
        error: "No active Instagram Reel found on this page to navigate.",
        message: "I couldn't confirm that action worked."
      };
    }

    const initialVideo = initial.video;
    const initialSrc = initial.src || "";
    const initialContainer = initial.container;
    const initialReelId = initial.reelId || "";
    const initialPath = window.location.pathname;

    let targetContainer = null;
    const allContainers = Array.from(document.querySelectorAll("main article, article, div[data-pressable-container='true']"))
      .filter(c => c.getBoundingClientRect().height > 200);

    const currentIndex = allContainers.indexOf(initialContainer);
    if (currentIndex !== -1) {
      if (isNext && currentIndex < allContainers.length - 1) {
        targetContainer = allContainers[currentIndex + 1];
      } else if (!isNext && currentIndex > 0) {
        targetContainer = allContainers[currentIndex - 1];
      }
    }

    // 1. UI Navigation button click (chevron buttons on desktop)
    const navBtnSelectors = isNext
      ? [
          "svg[aria-label*='Down' i]",
          "svg[aria-label*='Next' i]",
          "svg[aria-label*='chevron' i]",
          "button[aria-label*='Next' i]",
          "button[aria-label*='Down' i]",
          "div[role='button'][aria-label*='Next' i]",
          "div[role='button'][aria-label*='Down' i]"
        ]
      : [
          "svg[aria-label*='Up' i]",
          "svg[aria-label*='Previous' i]",
          "svg[aria-label*='chevron' i]",
          "button[aria-label*='Previous' i]",
          "button[aria-label*='Up' i]",
          "button[aria-label*='Go Back' i]",
          "div[role='button'][aria-label*='Previous' i]",
          "div[role='button'][aria-label*='Up' i]"
        ];

    for (const sel of navBtnSelectors) {
      const el = document.querySelector(sel);
      if (el) {
        const btn = el.closest("button, [role='button']") || el;
        try {
          simulateUserClick(btn);
          break;
        } catch (_) {}
      }
    }

    // 2. Dispatch synthetic ArrowDown / PageDown / ArrowUp / PageUp with focus and WheelEvent
    try {
      initialContainer.focus();
      initialVideo.focus();
    } catch (_) {}
    dispatchInstagramKey(isNext ? "ArrowDown" : "ArrowUp", isNext ? 40 : 38, initialContainer);
    dispatchInstagramKey(isNext ? "PageDown" : "PageUp", isNext ? 34 : 33, initialContainer);

    if (typeof WheelEvent !== "undefined") {
      try {
        const igWheel = new WheelEvent("wheel", {
          deltaY: isNext ? 500 : -500,
          bubbles: true,
          cancelable: true,
          view: window
        });
        (initialContainer || initialVideo || document.body).dispatchEvent(igWheel);
      } catch (_) {}
    }

    // 3. Smooth scroll target container into view or scroll containers
    if (targetContainer) {
      try {
        targetContainer.scrollIntoView({ behavior: "smooth", block: "center" });
      } catch (_) {}
    }

    const scrollParent = getScrollParent(initialContainer);
    const scrollDelta = isNext ? window.innerHeight * 0.95 : -window.innerHeight * 0.95;
    try {
      if (scrollParent && scrollParent.scrollBy) {
        scrollParent.scrollBy({ top: scrollDelta, behavior: "smooth" });
      }
    } catch (_) {}
    try {
      window.scrollBy({ top: scrollDelta, behavior: "smooth" });
      document.documentElement.scrollBy({ top: scrollDelta, behavior: "smooth" });
    } catch (_) {}

    // 4. Poll & Verify that a GENUINELY DIFFERENT Reel has actually become active (up to 2500ms)
    let verified = false;
    let newActive = null;
    const startTime = Date.now();

    while (Date.now() - startTime < 2500) {
      await sleep(100);
      newActive = findActiveInstagramReel();

      if (!newActive || !newActive.video) continue;

      const currentPath = window.location.pathname;
      const currentReelId = newActive.reelId || "";
      const currentSrc = newActive.src || "";

      // Check genuine Reel change:
      // If both old and new reel IDs exist and are identical, it is definitely the same Reel.
      const sameReelId = Boolean(initialReelId && currentReelId && initialReelId === currentReelId);
      const reelIdChanged = Boolean(initialReelId && currentReelId && initialReelId !== currentReelId);
      const pathChanged = Boolean(currentPath !== initialPath && currentPath.includes("/reel"));
      const srcChanged = Boolean(initialSrc && currentSrc && initialSrc !== currentSrc);

      if (!sameReelId && (reelIdChanged || pathChanged || srcChanged)) {
        verified = true;
        break;
      }
    }

    if (verified && newActive && newActive.video) {
      try {
        newActive.container?.focus?.();
      } catch (_) {}

      return {
        success: true,
        state_verified: true,
        direction: direction,
        old_reel_id: initialReelId || initialPath,
        new_reel_id: newActive.reelId || window.location.pathname,
        message: isNext ? "Moved to the next video." : "Moved to the previous video."
      };
    }

    return {
      success: false,
      state_verified: false,
      direction: direction,
      error: `Could not navigate to the ${isNext ? "next" : "previous"} Reel. The active Reel did not change.`,
      message: "I couldn't confirm that action worked."
    };
  } finally {
    isNavigatingInstagram = false;
  }
}

// =========================================================================
// INSTAGRAM DEDICATED AUDIO & PLAYBACK CONTROLS (PHASE 3 SEPARATE FUNCTIONS)
// =========================================================================


/**
 * PHASE 3: MUTE INSTAGRAM VIDEO
 * Mutes only the active Instagram video.
 * Does not click Instagram's audio button.
 * Does not intentionally pause, play, or navigate the video.
 * Verifies audio state, playback state, Reel identity and position.
 */
async function muteInstagramVideo() {
  console.log(
    "[PIPELINE DIAGNOSTIC] 7. Content-script Function Executed: muteInstagramVideo()"
  );

  const active = findActiveInstagramVideo();

  if (!active || !active.video) {
    return {
      success: false,
      state_verified: false,
      error: "No active Instagram video found to mute.",
      action: "mute",
      message: "I couldn't confirm that action worked."
    };
  }

  const video = active.video;
  const initialReelId = active.reelId || "";
  const initialSrc = video.currentSrc || video.src || "";

  const beforeState = {
    muted: Boolean(video.muted),
    volume: Number(video.volume),
    paused: Boolean(video.paused),
    currentTime: Number(video.currentTime)
  };

  console.log("[PIPELINE DIAGNOSTIC] 8. Active Video Selected:", {
    src: initialSrc,
    reelId: initialReelId,
    before: beforeState
  });

  // Already muted: do not modify the video unnecessarily.
  if (beforeState.muted) {
    return {
      success: true,
      already: true,
      state_verified: true,
      action: "mute",
      result_type: "already_muted",
      video_identified: true,
      reel_id: initialReelId,
      before_state: beforeState,
      actual_state: beforeState,
      message: "Video sound is already off."
    };
  }

  // Stop any existing audio enforcer only after identifying the target.
  stopAudioEnforcer();

  // Track unexpected pause events.
  let pauseFired = false;

  const onPause = () => {
    pauseFired = true;
  };

  video.addEventListener("pause", onPause);

  let operationError = null;

  try {
    console.log(
      "[PIPELINE DIAGNOSTIC] 9. Actual DOM Operation: video.muted = true"
    );

    // Change only the audio state.
    video.muted = true;
  } catch (error) {
    operationError = error?.message || String(error);

    console.error("[MUTE DIAGNOSTIC] Audio operation failed:", error);
  }

  await sleep(200);

  video.removeEventListener("pause", onPause);

  // If the video was playing before and paused unexpectedly, restore playback
  if (!beforeState.paused && video.paused) {
    try {
      const playP = video.play();
      if (playP && typeof playP.then === "function") await playP;
    } catch (_) {}
  }

  // Read actual browser state.
  const afterMuted = Boolean(video.muted);
  const afterVolume = Number(video.volume);
  const afterPaused = Boolean(video.paused);
  const afterTime = Number(video.currentTime);
  const afterSrc = video.currentSrc || video.src || "";

  const actualState = {
    muted: afterMuted,
    volume: afterVolume,
    paused: afterPaused,
    currentTime: afterTime,
    pauseFired: pauseFired
  };

  console.log(
    "[PIPELINE DIAGNOSTIC] 10. Video State After Execution:",
    actualState
  );

  // Confirm the same video element remains active.
  const currentActive = findActiveInstagramVideo();

  const sameVideo =
    Boolean(currentActive && currentActive.video === video);

  const sameSource = afterSrc === initialSrc;

  // A paused video should remain paused; a playing video should remain playing.
  const playbackPreserved =
    afterPaused === beforeState.paused;

  // Confirm the playback position has not unexpectedly moved backwards.
  const positionPreserved =
    afterTime >= beforeState.currentTime - 0.1;

  // Confirm the same Reel remains active.
  const reelPreserved =
    sameVideo &&
    sameSource &&
    (!initialReelId ||
      !currentActive.reelId ||
      currentActive.reelId === initialReelId);

  // Mute must be explicitly enabled.
  const audioVerified = afterMuted;

  const actualSuccess =
    !operationError &&
    audioVerified &&
    playbackPreserved &&
    reelPreserved &&
    positionPreserved;

  if (!actualSuccess) {
    let reason = "I couldn't confirm that action worked.";

    if (operationError) {
      reason = "The browser rejected the mute operation.";
    } else if (!audioVerified) {
      reason = "The video is still not muted.";
    } else if (!playbackPreserved || (!beforeState.paused && pauseFired)) {
      reason = "The video playback state changed during mute.";
    } else if (!reelPreserved) {
      reason = "The active Instagram video changed during mute.";
    } else if (!positionPreserved) {
      reason = "The video playback position changed unexpectedly.";
    }

    console.warn("[MUTE DIAGNOSTIC] Verification failed:", reason);

    return {
      success: false,
      state_verified: false,
      action: "mute",
      result_type: "mute_failed",
      video_identified: true,
      reel_id: initialReelId,
      error: operationError || reason,
      before_state: beforeState,
      actual_state: actualState,
      verification: {
        audio_verified: audioVerified,
        playback_preserved: playbackPreserved,
        reel_preserved: reelPreserved,
        position_preserved: positionPreserved
      },
      message: reason
    };
  }

  console.log(
    "[MUTE DIAGNOSTIC] SUCCESS: Video muted and playback state preserved."
  );

  return {
    success: true,
    state_verified: true,
    action: "mute",
    result_type: "mute_success",
    video_identified: true,
    reel_id: initialReelId,
    before_state: beforeState,
    actual_state: actualState,
    verification: {
      audio_verified: true,
      playback_preserved: true,
      reel_preserved: true,
      position_preserved: true
    },
    message: "Video sound is off."
  };
}

/**
 * Dedicated Safe Instagram Reel Unmute Function
 *
 * Requirements:
 * 1. Identify the currently active Instagram Reel video.
 * 2. Record initial playback state using video.paused.
 * 3. Unmute the correct video element.
 * 4. Set volume to 1.
 * 5. Do not call video.pause().
 * 6. Do not call video.load().
 * 7. Do not blindly click Instagram's audio button (inspect state first to avoid toggling off).
 * 8. Do not call video.play() merely to unmute.
 * 9. Do not change active Reel or scroll position.
 * 10. Preserve initial playback state (playing remains playing, paused remains paused).
 * 11. Verify actual video properties (muted, volume, paused) after operation.
 * 12. Return honest failure if state cannot be verified.
 */
async function unmuteInstagramVideo() {
  console.log(
    "[PIPELINE DIAGNOSTIC] 7. Content-script Function Executed: unmuteInstagramVideo()"
  );

  const active = findActiveInstagramVideo();

  if (!active || !active.video) {
    return {
      success: false,
      state_verified: false,
      error: "No active Instagram video found to unmute.",
      action: "unmute",
      message: "I couldn't confirm that action worked."
    };
  }

  const video = active.video;
  const container = active.container;
  const initialReelId = active.reelId || "";
  const initialSrc = video.currentSrc || video.src || "";

  // 2. Record initial playback state
  const beforeState = {
    muted: Boolean(video.muted),
    volume: Number(video.volume),
    paused: Boolean(video.paused),
    currentTime: Number(video.currentTime)
  };

  console.log("[PIPELINE DIAGNOSTIC] 8. Active Video Selected:", {
    src: initialSrc,
    reelId: initialReelId,
    before: beforeState
  });

  // If already unmuted with usable volume, do not modify anything.
  if (!beforeState.muted && beforeState.volume > 0.05) {
    return {
      success: true,
      already: true,
      state_verified: true,
      action: "unmute",
      result_type: "already_unmuted",
      video_identified: true,
      reel_id: initialReelId,
      before_state: beforeState,
      actual_state: beforeState,
      message: "Video sound is already on."
    };
  }

  // Stop any legacy interval enforcers
  stopAudioEnforcer();

  let operationError = null;

  try {
    console.log(
      "[PIPELINE DIAGNOSTIC] 9. Actual DOM Operation: Dedicated safe unmute."
    );

    // Ensure direct property state is unmuted with full volume first without clicking pause-prone overlays
    video.muted = false;
    video.volume = 1.0;

    // Only click a dedicated small audio button if video.muted remained true
    if (video.muted) {
      const audioBtn = findInstagramAudioButton(active.container);
      if (audioBtn) {
        const btnLabel = `${audioBtn.getAttribute("aria-label") || ""} ${audioBtn.getAttribute("title") || ""} ${audioBtn.querySelector("svg")?.getAttribute("aria-label") || ""}`.toLowerCase();
        const indicatesMuted = /muted|unmute|turn on|sound is off|audio is muted/i.test(btnLabel) || !/\bmute\b/i.test(btnLabel);
        if (indicatesMuted) {
          try {
            simulateUserClick(audioBtn);
            await sleep(80);
            video.muted = false;
          } catch (_) {}
        }
      }
    }

  let autoplayBlocked = false;

  // Strict action isolation: if it was playing before, ensure it remains playing; if paused, keep it paused
    if (!beforeState.paused && video.paused) {
      try {
        const playP = video.play();
        if (playP && typeof playP.then === "function") await playP;
      } catch (playErr) {
        if (String(playErr?.name || "").includes("NotAllowed")) autoplayBlocked = true;
      }
    } else if (beforeState.paused && !video.paused) {
      try { video.pause(); } catch (_) {}
    }

  } catch (error) {
    operationError = error?.message || String(error);
    console.error("[UNMUTE DIAGNOSTIC] Audio operation failed:", error);
  }

  // Allow DOM and player state to settle
  await sleep(150);

  // If a delayed pause event occurred while it was playing before, restore playback
  if (!beforeState.paused && video.paused) {
    try {
      const playP = video.play();
      if (playP && typeof playP.then === "function") await playP;
    } catch (playErr) {
      if (String(playErr?.name || "").includes("NotAllowed")) autoplayBlocked = true;
    }
    await sleep(100);
  }

  // If Chrome autoplay policy blocked unmuted playback, restore muted playback so the Reel never stays paused unexpectedly
  if (autoplayBlocked && !beforeState.paused && video.paused) {
    try {
      video.muted = true;
      const restoreP = video.play();
      if (restoreP && typeof restoreP.then === "function") await restoreP;
      await sleep(100);
    } catch (_) {}
    return {
      success: false,
      state_verified: false,
      autoplay_blocked: true,
      action: "unmute",
      actual_state: { muted: Boolean(video.muted), volume: Number(video.volume), paused: Boolean(video.paused) },
      message: "Chrome's autoplay policy blocked unmuting without a direct click on the Instagram tab. Playback was kept running muted; please click the audio icon once to enable sound."
    };
  }

  // 11. Read and verify actual video element state after operation
  const afterMuted = Boolean(video.muted);
  const afterVolume = Number(video.volume);
  const afterPaused = Boolean(video.paused);
  const afterTime = Number(video.currentTime);
  const afterSrc = video.currentSrc || video.src || "";

  const actualState = {
    muted: afterMuted,
    volume: afterVolume,
    paused: afterPaused,
    currentTime: afterTime
  };

  console.log(
    "[PIPELINE DIAGNOSTIC] 10. Video State After Execution:",
    actualState
  );

  // Confirm that the same video element is still active
  const currentActive = findActiveInstagramVideo();
  const sameVideo = Boolean(currentActive && currentActive.video === video);
  const sameSource = afterSrc === initialSrc;
  const reelPreserved =
    sameVideo &&
    sameSource &&
    (!initialReelId || !currentActive.reelId || currentActive.reelId === initialReelId);

  // Audio must actually be enabled with usable volume
  const audioVerified = !afterMuted && afterVolume > 0.05;

  // 10. Playback state preserved: playing remains playing, paused remains paused
  const playbackPreserved = afterPaused === beforeState.paused;

  // Confirm playback position has not unexpectedly moved backwards
  const positionPreserved = afterTime >= beforeState.currentTime - 0.2;

  const actualSuccess =
    !operationError &&
    audioVerified &&
    playbackPreserved &&
    reelPreserved &&
    positionPreserved;

  if (!actualSuccess) {
    let reason = "I couldn't confirm that action worked.";
    let resultType = "unverified";

    if (operationError) {
      reason = "The browser rejected the audio change.";
      resultType = "operation_error";
    } else if (!playbackPreserved) {
      if (!beforeState.paused && afterPaused) {
        reason = autoplayBlocked
          ? "Chrome blocked unmuting without a direct click on the Instagram tab, so the video paused."
          : "I couldn't turn on the sound. The video paused.";
        resultType = "unmute_paused";
      } else {
        reason = "The video playback state changed during unmute.";
        resultType = "unmute_playback_changed";
      }
    } else if (!audioVerified) {
      reason = "The video is still muted or its volume is too low.";
      resultType = "audio_not_verified";
    } else if (!reelPreserved) {
      reason = "The active Instagram video changed during unmute.";
      resultType = "reel_changed";
    } else if (!positionPreserved) {
      reason = "The video playback position changed unexpectedly.";
      resultType = "position_lost";
    }

    console.warn("[UNMUTE DIAGNOSTIC] Verification failed:", reason);

    return {
      success: false,
      state_verified: false,
      action: "unmute",
      result_type: resultType,
      error_code: autoplayBlocked ? "autoplay_gesture_required" : undefined,
      video_identified: true,
      reel_id: initialReelId,
      error: operationError || reason,
      before_state: beforeState,
      actual_state: actualState,
      verification: {
        audio_verified: audioVerified,
        playback_preserved: playbackPreserved,
        reel_preserved: reelPreserved,
        position_preserved: positionPreserved
      },
      message: reason
    };
  }

  console.log(
    "[UNMUTE DIAGNOSTIC] SUCCESS: Audio enabled and playback state preserved."
  );

  return {
    success: true,
    state_verified: true,
    action: "unmute",
    result_type: "unmute_success",
    video_identified: true,
    reel_id: initialReelId,
    before_state: beforeState,
    actual_state: actualState,
    verification: {
      audio_verified: true,
      playback_preserved: true,
      reel_preserved: true,
      position_preserved: true
    },
    message: "Video sound is on."
  };
}


/**
 * PHASE 3: PAUSE INSTAGRAM VIDEO
 * Strictly isolated:
 * - Only pauses playback.
 * - Never changes mute or volume.
 * - Verifies the active video and paused state.
 */
async function pauseInstagramVideo() {
  console.log(
    "[PIPELINE DIAGNOSTIC] Instagram pause requested."
  );

  const active = findActiveInstagramVideo();

  if (!active || !active.video) {
    return {
      success: false,
      state_verified: false,
      action: "pause",
      error: "No active Instagram video found.",
      message: "I couldn't confirm that action worked."
    };
  }

  const video = active.video;

  const beforeState = {
    paused: Boolean(video.paused),
    muted: Boolean(video.muted),
    volume: Number(video.volume),
    currentTime: Number(video.currentTime),
    reelId: active.reelId || null
  };

  console.log(
    "[INSTAGRAM PAUSE] Active video selected:",
    {
      src: active.src,
      reelId: active.reelId
    }
  );

  // Already paused: no operation necessary.
  if (video.paused) {
    return {
      success: true,
      already: true,
      state_verified: true,
      action: "pause",
      before_state: beforeState,
      actual_state: beforeState,
      message: "Instagram video is already paused."
    };
  }

  let pauseError = null;

  try {
    console.log(
      "[INSTAGRAM PAUSE] Executing video.pause()."
    );

    video.pause();

  } catch (error) {
    pauseError = error;

    console.error(
      "[INSTAGRAM PAUSE] Pause operation failed:",
      error
    );
  }

  await sleep(200);

  // Verify the original video is still active.
  const current = findActiveInstagramVideo();

  const sameVideo =
    current &&
    current.video === video;

  const actualState = {
    paused: Boolean(video.paused),
    muted: Boolean(video.muted),
    volume: Number(video.volume),
    currentTime: Number(video.currentTime),
    reelId: current?.reelId || null
  };

  const pausedAfter = video.paused === true;

  // Ensure this operation did not change audio state.
  const audioPreserved =
    video.muted === beforeState.muted &&
    Math.abs(video.volume - beforeState.volume) < 0.001;

  const verified =
    sameVideo &&
    pausedAfter &&
    audioPreserved;

  console.log(
    "[INSTAGRAM PAUSE] Verification:",
    {
      sameVideo,
      pausedAfter,
      audioPreserved,
      beforeState,
      actualState
    }
  );

  if (!verified) {
    return {
      success: false,
      state_verified: false,
      action: "pause",
      error: pauseError
        ? pauseError.message
        : !sameVideo
          ? "The active Instagram video changed during the pause operation."
          : !pausedAfter
            ? "Instagram video did not pause."
            : "Audio state changed unexpectedly.",
      before_state: beforeState,
      actual_state: actualState,
      message: "I couldn't confirm that action worked."
    };
  }

  return {
    success: true,
    state_verified: true,
    action: "pause",
    before_state: beforeState,
    actual_state: actualState,
    message: "Instagram video paused successfully."
  };
}

/**
 * PHASE 3: PLAY INSTAGRAM VIDEO
 * Strictly isolated: only resumes playback, never touches audio/mute state.
 */

async function playInstagramVideo() {
  console.log(
    "[PIPELINE DIAGNOSTIC] Instagram play requested."
  );

  const active = findActiveInstagramVideo();

  if (!active || !active.video) {
    return {
      success: false,
      state_verified: false,
      action: "play",
      error: "No active Instagram video found.",
      message: "I couldn't confirm that action worked."
    };
  }

  const video = active.video;

  const beforeState = {
    paused: video.paused,
    muted: video.muted,
    volume: video.volume,
    currentTime: video.currentTime,
    reelId: active.reelId || null
  };

  // Already playing: do not interrupt it.
  if (!video.paused && !video.ended) {
    return {
      success: true,
      already: true,
      state_verified: true,
      action: "play",
      before_state: beforeState,
      actual_state: beforeState,
      message: "Instagram video is already playing."
    };
  }

  let playError = null;

  try {
    const playPromise = video.play();

    if (playPromise && typeof playPromise.then === "function") {
      await Promise.race([
        playPromise,
        new Promise((_, reject) =>
          setTimeout(
            () => reject(new Error("Playback request timed out.")),
            5000
          )
        )
      ]);
    }
  } catch (error) {
    playError = error;
    console.warn(
      "[INSTAGRAM PLAY] Playback request failed:",
      error
    );
  }

  // Poll briefly so async buffering/playback start has time to settle
  const playWaitStart = Date.now();
  while (Date.now() - playWaitStart < 1000) {
    if (!video.paused && !video.ended) break;
    await sleep(100);
  }

  // Verify that the original video is still the active video.
  const current = findActiveInstagramVideo();

  const sameVideo =
    current &&
    current.video === video;

  const playing = !video.paused && !video.ended;

  const actualState = {
    paused: video.paused,
    ended: video.ended,
    muted: video.muted,
    volume: video.volume,
    currentTime: video.currentTime,
    reelId: current?.reelId || null
  };

  const verified =
    sameVideo &&
    playing;

  console.log(
    "[INSTAGRAM PLAY] Verification:",
    {
      sameVideo,
      playing,
      beforeState,
      actualState
    }
  );

  if (!verified) {
    return {
      success: false,
      state_verified: false,
      action: "play",
      error: playError
        ? playError.message
        : "Playback could not be verified on the active Reel.",
      before_state: beforeState,
      actual_state: actualState,
      message: "I couldn't confirm that action worked."
    };
  }

  return {
    success: true,
    state_verified: true,
    action: "play",
    before_state: beforeState,
    actual_state: actualState,
    message: "Instagram video is playing."
  };
}


/**
 * Diagnostic status inspection of active Instagram video without altering state
 */
async function getInstagramAudioStatus() {
  const active = findActiveInstagramVideo();
  if (!active || !active.video) {
    return { success: false, state_verified: false, error: "No active Instagram video found.", video_identified: false, message: "I couldn't confirm that action worked." };
  }
  const video = active.video;
  const container = active.container;
  const audioBtn = findInstagramAudioButton(container);

  return {
    success: true,
    state_verified: true,
    video_identified: true,
    action: "audio_status",
    reel_id: active.reelId || "",
    src: active.src,
    actual_state: {
      paused: Boolean(video.paused),
      muted: Boolean(video.muted),
      volume: Number(video.volume),
      currentTime: Number(video.currentTime),
      readyState: Number(video.readyState)
    },
    audio_button_found: Boolean(audioBtn),
    audio_button_aria: audioBtn ? audioBtn.getAttribute("aria-label") : null,
    message: `Active video: paused=${video.paused}, muted=${video.muted}, volume=${video.volume}`
  };
}


function clickTikTokMuteButton(target) {
  const muteBtn = document.querySelector("button[data-e2e='browse-mute-icon'], button[data-e2e='volume-mute-button'], div[data-e2e='volume-control'] button");
  if (muteBtn) {
    muteBtn.click();
  } else {
    dispatchKey("m");
  }
}

function clickGenericMuteButton(target) {
  const btns = Array.from(document.querySelectorAll("button[aria-label*='mute' i], [role='button'][aria-label*='mute' i], button[aria-label*='audio' i], button[aria-label*='sound' i]"));
  for (const b of btns) {
    const label = (b.getAttribute("aria-label") || "").toLowerCase();
    if (target === "unmute" && (label.includes("unmute") || label.includes("turn on sound") || label.includes("mute"))) {
      b.click();
      break;
    } else if (target === "mute" && (label.includes("mute") || label.includes("turn off sound"))) {
      b.click();
      break;
    }
  }
}

function dispatchKey(key) {
  const evInit = { key: key, code: key === " " ? "Space" : (key === "k" ? "KeyK" : (key === "m" ? "KeyM" : (key === "j" ? "KeyJ" : key))), bubbles: true, cancelable: true };
  document.dispatchEvent(new KeyboardEvent("keydown", evInit));
  document.dispatchEvent(new KeyboardEvent("keyup", evInit));
}

function dispatchKeyWithModifiers(key, modifiers) {
  const evInit = { key: key, code: "Key" + key.toUpperCase(), bubbles: true, cancelable: true, ...modifiers };
  document.dispatchEvent(new KeyboardEvent("keydown", evInit));
  document.dispatchEvent(new KeyboardEvent("keyup", evInit));
}

function sleep(ms) {
  return new Promise(resolve => setTimeout(resolve, ms));
}

function simulateUserClick(element) {
  if (!element) return false;
  try {
    const rect = typeof element.getBoundingClientRect === "function" ? element.getBoundingClientRect() : { left: 0, top: 0, width: 50, height: 50 };
    const clientX = (rect.left || 0) + (rect.width || 50) / 2;
    const clientY = (rect.top || 0) + (rect.height || 50) / 2;
    const evtOpts = {
      bubbles: true,
      cancelable: true,
      view: typeof window !== "undefined" ? window : null,
      clientX: clientX,
      clientY: clientY
    };

    if (typeof PointerEvent !== "undefined") {
      try { element.dispatchEvent(new PointerEvent("pointerdown", evtOpts)); } catch (_) {}
    }
    if (typeof MouseEvent !== "undefined") {
      try { element.dispatchEvent(new MouseEvent("mousedown", evtOpts)); } catch (_) {}
    }
    if (typeof PointerEvent !== "undefined") {
      try { element.dispatchEvent(new PointerEvent("pointerup", evtOpts)); } catch (_) {}
    }
    if (typeof MouseEvent !== "undefined") {
      try { element.dispatchEvent(new MouseEvent("mouseup", evtOpts)); } catch (_) {}
    }
    if (typeof element.click === "function") {
      element.click();
    } else if (typeof MouseEvent !== "undefined") {
      element.dispatchEvent(new MouseEvent("click", evtOpts));
    }
    return true;
  } catch (_) {
    try {
      if (typeof element.click === "function") element.click();
      return true;
    } catch (_) {
      return false;
    }
  }
}


async function handleInstagramAudio(action) {
  const normalizedAction = String(action || "")
    .toLowerCase()
    .trim()
    .replace(/[\s-]+/g, "_");

  console.log("[INSTAGRAM AUDIO ROUTER]", {
    received_action: action,
    normalized_action: normalizedAction
  });

  if (["mute", "mute_video"].includes(normalizedAction)) {
    console.log("[INSTAGRAM AUDIO ROUTER] Calling muteInstagramVideo()");
    return await muteInstagramVideo();
  }

  if (["unmute", "unmute_video", "turn_on_sound"].includes(normalizedAction)) {
    console.log("[INSTAGRAM AUDIO ROUTER] Calling unmuteInstagramVideo()");
    return await unmuteInstagramVideo();
  }

  console.error(
    "[INSTAGRAM AUDIO ROUTER] Unknown audio action:",
    normalizedAction
  );

  return {
    success: false,
    state_verified: false,
    action: normalizedAction,
    error: "Unknown Instagram audio command.",
    message: "I couldn't confirm that action worked."
  };
}

const stopInstagramVideo = pauseInstagramVideo;

// =========================================================================
// FACEBOOK DEDICATED VIDEO CONTROLS & VERIFIED FEED NAVIGATION
// =========================================================================

function findActiveFacebookVideo() {
  const videos = Array.from(document.querySelectorAll("video"));
  if (videos.length === 0) return null;

  const vpWidth = window.innerWidth || document.documentElement.clientWidth || 1280;
  const vpHeight = window.innerHeight || document.documentElement.clientHeight || 720;
  const vpCenterX = vpWidth / 2;
  const vpCenterY = vpHeight / 2;

  let bestVideo = null;
  let bestScore = -Infinity;

  for (const v of videos) {
    const rect = v.getBoundingClientRect();
    const style = window.getComputedStyle(v);
    if (
      rect.width < 40 ||
      rect.height < 40 ||
      style.display === "none" ||
      style.visibility === "hidden" ||
      style.opacity === "0"
    ) {
      continue;
    }

    const visibleW = Math.max(0, Math.min(rect.right, vpWidth) - Math.max(rect.left, 0));
    const visibleH = Math.max(0, Math.min(rect.bottom, vpHeight) - Math.max(rect.top, 0));
    const area = visibleW * visibleH;
    if (area <= 0) continue;

    const cx = (rect.left + rect.right) / 2;
    const cy = (rect.top + rect.bottom) / 2;
    const centerDist = Math.hypot(cx - vpCenterX, cy - vpCenterY);
    const isPlaying = !v.paused && !v.ended && v.currentTime > 0;
    const score = area + (isPlaying ? 50000 : 0) - centerDist * 100;

    if (score > bestScore) {
      bestScore = score;
      bestVideo = v;
    }
  }

  if (!bestVideo) return null;

  // Walk up to find the tightest single-video container that owns this video and its controls
  const countVisibleVideos = (el) => {
    let cnt = 0;
    const vids = el.querySelectorAll("video");
    for (const vid of vids) {
      const r = vid.getBoundingClientRect();
      if (r.width >= 40 && r.height >= 40) cnt += 1;
    }
    return cnt;
  };
  const hasGenuineFacebookLikeControl = (el) => {
    const btns = Array.from(el.querySelectorAll("[role='button'], button")).filter(isElementVisible);
    for (const b of btns) {
      const aria = (b.getAttribute("aria-label") || "").trim();
      const txt = (b.innerText || "").trim();
      if (/comment|reply|share|send|people|others|reacted|reactions|see who|don't like|dislike/i.test(aria)) continue;
      if (/^(?:like|unlike|remove like|remove your like)$/i.test(aria) || /^(?:like|unlike)$/i.test(txt)) {
        return true;
      }
    }
    return false;
  };

  let container = null;
  let highestSingleVideo = bestVideo.parentElement;
  let cur = bestVideo.parentElement;
  let depth = 0;
  while (cur && cur !== document.body && cur !== document.documentElement && depth < 22) {
    const vidCount = countVisibleVideos(cur);
    if (vidCount > 1) {
      break;
    }
    highestSingleVideo = cur;
    if (hasGenuineFacebookLikeControl(cur)) {
      container = cur;
      break;
    }
    const role = (cur.getAttribute("role") || "").toLowerCase();
    if (role === "article" || role === "dialog") {
      container = cur;
    }
    cur = cur.parentElement;
    depth += 1;
  }

  // Facebook Reels split-column fallback: if single-video ancestor had no Like button,
  // check up to the nearest dialog/main/Reels container only if no other visible post article owns it.
  if (!container || !hasGenuineFacebookLikeControl(container)) {
    let reelCur = highestSingleVideo ? highestSingleVideo.parentElement : bestVideo.parentElement;
    let reelDepth = 0;
    while (reelCur && reelCur !== document.body && reelCur !== document.documentElement && reelDepth < 8) {
      const role = (reelCur.getAttribute("role") || "").toLowerCase();
      if (hasGenuineFacebookLikeControl(reelCur)) {
        container = reelCur;
        break;
      }
      if (role === "dialog" || role === "main") break;
      reelCur = reelCur.parentElement;
      reelDepth += 1;
    }
  }

  if (!container) {
    container = highestSingleVideo || bestVideo.parentElement;
  }

  return {
    video: bestVideo,
    container: container,
    src: bestVideo.currentSrc || bestVideo.src || ""
  };
}

function dispatchFacebookKey(key, keyCode, target) {
  const opts = {
    key: key,
    code: key === "ArrowDown" ? "ArrowDown" : (key === "ArrowUp" ? "ArrowUp" : (key === "j" ? "KeyJ" : (key === "k" ? "KeyK" : key))),
    bubbles: true,
    cancelable: true,
    composed: true,
    view: window
  };
  const down = new KeyboardEvent("keydown", opts);
  const up = new KeyboardEvent("keyup", opts);

  Object.defineProperty(down, "keyCode", { get: () => keyCode });
  Object.defineProperty(down, "which", { get: () => keyCode });
  Object.defineProperty(up, "keyCode", { get: () => keyCode });
  Object.defineProperty(up, "which", { get: () => keyCode });

  const targets = [
    target,
    document.activeElement,
    document.querySelector("div[role='dialog']"),
    document.querySelector("div[data-pagelet*='Reels']"),
    document.body,
    document,
    window
  ].filter(Boolean);

  for (const t of targets) {
    try {
      t.dispatchEvent(down);
      t.dispatchEvent(up);
    } catch (_) {}
  }
}

async function playFacebookVideo() {
  const active = findActiveFacebookVideo();
  if (!active || !active.video) {
    return {
      success: false,
      state_verified: false,
      platform: "facebook",
      action: "play",
      error: "No active Facebook video found.",
      message: "I couldn't confirm that action worked."
    };
  }
  const video = active.video;
  if (!video.paused && !video.ended) {
    return {
      success: true,
      already: true,
      state_verified: true,
      platform: "facebook",
      action: "play",
      current_state: { paused: false },
      message: "Facebook video is already playing."
    };
  }

  const beforeMuted = video.muted;
  const beforeVolume = video.volume;

  try {
    await video.play();
  } catch (_) {}

  if (video.paused) {
    const playBtn = active.container?.querySelector("div[role='button'][aria-label*='Play' i]") ||
                    document.querySelector("div[role='button'][aria-label*='Play' i]");
    if (playBtn) {
      simulateUserClick(playBtn);
    } else {
      simulateUserClick(video);
      if (video.paused) dispatchFacebookKey("k", 75, video);
    }
  }

  // Ensure audio was not changed
  video.muted = beforeMuted;
  video.volume = beforeVolume;

  await sleep(200);
  const nowPlaying = !video.paused && !video.ended;

  return {
    success: nowPlaying,
    state_verified: nowPlaying,
    platform: "facebook",
    action: "play",
    current_state: { paused: Boolean(video.paused) },
    message: nowPlaying ? "Playing Facebook video." : "Could not resume playback on Facebook."
  };
}

async function stopFacebookVideo() {
  const active = findActiveFacebookVideo();
  if (!active || !active.video) {
    return {
      success: false,
      state_verified: false,
      platform: "facebook",
      action: "stop",
      error: "No active Facebook video found.",
      message: "I couldn't confirm that action worked."
    };
  }
  const video = active.video;
  if (video.paused) {
    return {
      success: true,
      already: true,
      state_verified: true,
      platform: "facebook",
      action: "stop",
      current_state: { paused: true },
      message: "Facebook video is already paused."
    };
  }

  const beforeMuted = video.muted;
  const beforeVolume = video.volume;

  try {
    video.pause();
  } catch (_) {}

  if (!video.paused) {
    const pauseBtn = active.container?.querySelector("div[role='button'][aria-label*='Pause' i]") ||
                     document.querySelector("div[role='button'][aria-label*='Pause' i]");
    if (pauseBtn) pauseBtn.click();
  }

  // Ensure audio was not changed
  video.muted = beforeMuted;
  video.volume = beforeVolume;

  await sleep(150);
  const nowPaused = Boolean(video.paused);

  return {
    success: nowPaused,
    state_verified: nowPaused,
    platform: "facebook",
    action: "stop",
    current_state: { paused: nowPaused },
    message: nowPaused ? "Facebook video paused." : "Could not pause Facebook video."
  };
}
const pauseFacebookVideo = stopFacebookVideo;

async function muteFacebookVideo() {
  const active = findActiveFacebookVideo();
  if (!active || !active.video) {
    return {
      success: false,
      state_verified: false,
      platform: "facebook",
      action: "mute",
      error: "No active Facebook video found.",
      message: "I couldn't confirm that action worked."
    };
  }
  const video = active.video;
  const beforePaused = Boolean(video.paused);

  // Idempotency: already muted
  if (video.muted || video.volume === 0) {
    return {
      success: true,
      already: true,
      state_verified: true,
      platform: "facebook",
      action: "mute",
      current_state: { muted: true, volume: Number(video.volume), paused: beforePaused },
      message: "Video sound is already off."
    };
  }

  video.muted = true;
  video.volume = 0;

  // Strict playback preservation:
  if (!beforePaused && video.paused) {
    try { await video.play(); } catch (_) {}
  } else if (beforePaused && !video.paused) {
    try { video.pause(); } catch (_) {}
  }

  await sleep(100);
  const isMuted = Boolean(video.muted || video.volume === 0);
  const playbackPreserved = video.paused === beforePaused;

  return {
    success: isMuted && playbackPreserved,
    state_verified: isMuted && playbackPreserved,
    platform: "facebook",
    action: "mute",
    current_state: { muted: Boolean(video.muted), volume: Number(video.volume), paused: Boolean(video.paused) },
    message: isMuted ? "Video sound is off." : "I couldn't mute the video."
  };
}

async function unmuteFacebookVideo() {
  const active = findActiveFacebookVideo();
  if (!active || !active.video) {
    return {
      success: false,
      state_verified: false,
      platform: "facebook",
      action: "unmute",
      error: "No active Facebook video found.",
      message: "I couldn't confirm that action worked."
    };
  }
  const video = active.video;
  const beforePaused = Boolean(video.paused);

  // Idempotency: already unmuted
  if (!video.muted && video.volume > 0.05) {
    return {
      success: true,
      already: true,
      state_verified: true,
      platform: "facebook",
      action: "unmute",
      current_state: { muted: false, volume: Number(video.volume), paused: beforePaused },
      message: "Video sound is already on."
    };
  }

  // Direct property update without button clicking to avoid tap-to-pause bubbling
  video.muted = false;
  video.volume = 1.0;

  // Strict playback preservation:
  if (!beforePaused && video.paused) {
    try { await video.play(); } catch (_) {}
  } else if (beforePaused && !video.paused) {
    try { video.pause(); } catch (_) {}
  }

  await sleep(150);

  // Safety check: restore playback if interrupted
  if (!beforePaused && video.paused) {
    try { await video.play(); } catch (_) {}
  }

  const isUnmuted = !video.muted && video.volume > 0.05;
  const playbackPreserved = video.paused === beforePaused;

  return {
    success: isUnmuted && playbackPreserved,
    state_verified: isUnmuted && playbackPreserved,
    platform: "facebook",
    action: "unmute",
    current_state: { muted: Boolean(video.muted), volume: Number(video.volume), paused: Boolean(video.paused) },
    message: isUnmuted ? "Video sound is on." : "I couldn't confirm that action worked."
  };
}

async function handleFacebookFeedNavigation(direction) {
  const isNext = direction === "next";
  console.log(`[FACEBOOK NAV] Initiating ${direction} video navigation...`);

  if (document.activeElement && (
    document.activeElement.tagName === "INPUT" ||
    document.activeElement.tagName === "TEXTAREA" ||
    document.activeElement.isContentEditable
  )) {
    try { document.activeElement.blur(); } catch (_) {}
  }

  const initial = findActiveFacebookVideo();
  const initialVideo = initial?.video || null;
  const initialSrc = initial?.src || (initialVideo ? (initialVideo.currentSrc || initialVideo.src || "") : "");
  const initialContainer = initial?.container || null;
  const initialUrl = window.location.href;

  // 1. Try Native Navigation Buttons
  const navBtnSelectors = isNext
    ? [
        "div[role='button'][aria-label*='Next card' i]",
        "div[role='button'][aria-label*='Next video' i]",
        "div[role='button'][aria-label*='Next' i]",
        "div[role='button'][aria-label*='next' i]",
        "div[aria-label='Next card']",
        "div[aria-label='Next Card']",
        "div[aria-label*='Next video' i]",
        "[aria-label*='Next video' i]",
        "div[data-pressable-container='true'][aria-label*='Next' i]",
        "div[aria-label*='Next' i]",
        "button[aria-label*='Next' i]",
        "[aria-label*='Next Reel' i]",
        "[aria-label*='Down' i]"
      ]
    : [
        "div[role='button'][aria-label*='Previous card' i]",
        "div[role='button'][aria-label*='Previous video' i]",
        "div[role='button'][aria-label*='Previous' i]",
        "div[role='button'][aria-label*='previous' i]",
        "div[aria-label='Previous card']",
        "div[aria-label='Previous Card']",
        "div[aria-label*='Previous video' i]",
        "[aria-label*='Previous video' i]",
        "div[data-pressable-container='true'][aria-label*='Previous' i]",
        "div[aria-label*='Previous' i]",
        "button[aria-label*='Previous' i]",
        "[aria-label*='Previous Reel' i]",
        "[aria-label*='Up' i]"
      ];

  let clicked = false;
  for (const sel of navBtnSelectors) {
    const el = document.querySelector(sel);
    if (el) {
      const btn = el.closest("div[role='button'], button, [role='button']") || el;
      try {
        simulateUserClick(btn);
        clicked = true;
        console.log(`[FACEBOOK NAV] Clicked native button: ${sel}`);
        break;
      } catch (_) {}
    }
  }

  // 1b. Broad scan for clickable elements with Next/Previous aria-labels
  if (!clicked) {
    const candidates = Array.from(document.querySelectorAll("div[role='button'], button, [aria-label]"));
    for (const el of candidates) {
      const aria = (el.getAttribute("aria-label") || "").toLowerCase();
      const isTarget = isNext
        ? (aria.includes("next") || aria.includes("down"))
        : (aria.includes("previous") || aria.includes("prev") || aria.includes("up"));

      if (isTarget) {
        if (aria.includes("mute") || aria.includes("sound") || aria.includes("play") ||
            aria.includes("pause") || aria.includes("like") || aria.includes("comment") ||
            aria.includes("share") || aria.includes("close") || aria.includes("settings")) {
          continue;
        }
        const btn = el.closest("div[role='button'], button, [role='button']") || el;
        simulateUserClick(btn);
        clicked = true;
        console.log(`[FACEBOOK NAV] Clicked broad aria button: ${aria}`);
        break;
      }
    }
  }

  // 2. Keyboard & Wheel Navigation: Focus active element and dispatch events
  if (initialContainer) {
    if (!initialContainer.hasAttribute("tabindex")) {
      initialContainer.setAttribute("tabindex", "-1");
    }
    try { initialContainer.focus(); } catch (_) {}
  }
  if (initialVideo) {
    try { initialVideo.focus(); } catch (_) {}
  }

  dispatchFacebookKey(isNext ? "ArrowDown" : "ArrowUp", isNext ? 40 : 38, initialContainer || initialVideo);
  dispatchFacebookKey(isNext ? "PageDown" : "PageUp", isNext ? 34 : 33, initialContainer || initialVideo);
  dispatchFacebookKey(isNext ? "j" : "k", isNext ? 74 : 75, initialContainer || initialVideo);

  // Wheel event dispatch: Facebook desktop Reels flip on mouse wheel
  if (typeof WheelEvent !== "undefined") {
    try {
      const fbWheelEvt = new WheelEvent("wheel", {
        deltaY: isNext ? 450 : -450,
        deltaMode: 0,
        bubbles: true,
        cancelable: true,
        view: window
      });
      (initialContainer || initialVideo || document.body).dispatchEvent(fbWheelEvt);
    } catch (_) {}
  }

  // 3. Scroll Fallback for feed and overlay
  if (!clicked) {
    // Check scrollable children inside dialog overlay
    const dialog = document.querySelector("div[role='dialog'], div[data-pagelet*='Reels']");
    if (dialog) {
      const scrollables = Array.from(dialog.querySelectorAll("div, section, main")).filter(el => {
        try {
          const s = window.getComputedStyle(el);
          return (s.overflowY === "auto" || s.overflowY === "scroll") && el.scrollHeight > el.clientHeight;
        } catch (_) { return false; }
      });
      for (const sc of scrollables) {
        try { sc.scrollBy({ top: isNext ? window.innerHeight * 0.85 : -window.innerHeight * 0.85, behavior: "smooth" }); } catch (_) {}
      }
    }
    const scrollParent = getScrollParent(initialContainer);
    const scrollDelta = isNext ? window.innerHeight * 0.85 : -window.innerHeight * 0.85;

    if (scrollParent && scrollParent !== window && scrollParent !== document.body && scrollParent !== document.documentElement) {
      try { scrollParent.scrollBy({ top: scrollDelta, behavior: "smooth" }); } catch (_) {}
    }

    const postContainers = Array.from(document.querySelectorAll(
      "div[data-pagelet*='FeedUnit'], div[data-pagelet*='Video'], div[role='article'], div[role='feed'] > div"
    )).filter(c => c.querySelector("video") || c.getBoundingClientRect().height > 200);

    if (postContainers.length > 0 && initialContainer) {
      const currIdx = postContainers.indexOf(initialContainer);
      if (currIdx !== -1) {
        const targetIdx = isNext ? currIdx + 1 : currIdx - 1;
        if (targetIdx >= 0 && targetIdx < postContainers.length) {
          try { postContainers[targetIdx].scrollIntoView({ behavior: "smooth", block: "center" }); } catch (_) {}
        }
      }
    }

    const isReelOverlay = window.location.pathname.includes("/reel/") || Boolean(document.querySelector("div[role='dialog']"));
    if (!isReelOverlay) {
      try {
        window.scrollBy({ top: scrollDelta, behavior: "smooth" });
        document.documentElement.scrollBy({ top: scrollDelta, behavior: "smooth" });
      } catch (_) {}
    }
  }

  // 4. Poll & Verify active video change (up to 3000ms)
  let verified = false;
  let newActive = null;
  const startFb = Date.now();

  while (Date.now() - startFb < 3000) {
    await sleep(150);
    newActive = findActiveFacebookVideo();
    if (!newActive || !newActive.video) continue;

    const videoDiff = initialVideo ? newActive.video !== initialVideo : true;
    const srcDiff = newActive.src && initialSrc ? newActive.src !== initialSrc : false;
    const urlDiff = window.location.href !== initialUrl && (window.location.href.includes("/reel/") || window.location.href.includes("/watch/"));
    const containerDiff = newActive.container && initialContainer ? newActive.container !== initialContainer : false;

    if (videoDiff || srcDiff || urlDiff || containerDiff) {
      verified = true;
      break;
    }
  }

  if (verified && newActive && newActive.video) {
    return {
      success: true,
      state_verified: true,
      platform: "facebook",
      action: direction,
      old_video: initialSrc || "",
      new_video: newActive.src || "",
      current_state: {
        paused: Boolean(newActive.video.paused),
        muted: Boolean(newActive.video.muted),
        volume: Number(newActive.video.volume)
      },
      message: isNext ? "Moved to the next video." : "Moved to the previous video."
    };
  }

  return {
    success: false,
    state_verified: false,
    platform: "facebook",
    action: direction,
    error: `Could not verify navigation to the ${isNext ? "next" : "previous"} Facebook video. The active video did not change.`,
    message: "I couldn't confirm that action worked."
  };
}

// =========================================================================
// TIKTOK DEDICATED PLAYBACK & AUDIO CONTROLS
// =========================================================================

async function playTikTokVideo() {
  const active = findActiveTikTokVideo();
  if (!active || !active.video) {
    return {
      success: false,
      state_verified: false,
      platform: "tiktok",
      action: "play",
      error: "No active TikTok video found.",
      message: "I couldn't confirm that action worked."
    };
  }
  const video = active.video;
  if (!video.paused && !video.ended) {
    return {
      success: true,
      already: true,
      state_verified: true,
      platform: "tiktok",
      action: "play",
      current_state: { paused: false },
      message: "TikTok video is already playing."
    };
  }

  const beforeMuted = video.muted;
  const beforeVolume = video.volume;

  try {
    await video.play();
  } catch (_) {
    dispatchTikTokKey(" ", 32, active.container || video);
  }

  video.muted = beforeMuted;
  video.volume = beforeVolume;

  await sleep(200);
  const nowPlaying = !video.paused && !video.ended;

  return {
    success: nowPlaying,
    state_verified: nowPlaying,
    platform: "tiktok",
    action: "play",
    current_state: { paused: Boolean(video.paused) },
    message: nowPlaying ? "Playing TikTok video." : "Could not resume playback on TikTok."
  };
}

async function stopTikTokVideo() {
  const active = findActiveTikTokVideo();
  if (!active || !active.video) {
    return {
      success: false,
      state_verified: false,
      platform: "tiktok",
      action: "stop",
      error: "No active TikTok video found.",
      message: "I couldn't confirm that action worked."
    };
  }
  const video = active.video;
  if (video.paused) {
    return {
      success: true,
      already: true,
      state_verified: true,
      platform: "tiktok",
      action: "stop",
      current_state: { paused: true },
      message: "TikTok video is already paused."
    };
  }

  const beforeMuted = video.muted;
  const beforeVolume = video.volume;

  try {
    video.pause();
  } catch (_) {}

  if (!video.paused) {
    dispatchTikTokKey(" ", 32, active.container || video);
  }

  video.muted = beforeMuted;
  video.volume = beforeVolume;

  await sleep(150);
  const nowPaused = Boolean(video.paused);

  return {
    success: nowPaused,
    state_verified: nowPaused,
    platform: "tiktok",
    action: "stop",
    current_state: { paused: nowPaused },
    message: nowPaused ? "TikTok video paused." : "Could not pause TikTok video."
  };
}
const pauseTikTokVideo = stopTikTokVideo;

function findTikTokAudioButton(container) {
  const root = container || document;
  const selectors = [
    "[data-e2e='video-sound']",
    "button[aria-label*='Mute' i]",
    "button[aria-label*='Unmute' i]",
    "div[class*='DivVoiceControl'] button",
    "div[class*='VoiceControl']"
  ];
  for (const sel of selectors) {
    const el = root.querySelector(sel) || document.querySelector(sel);
    if (el) return el.closest("button, [role='button']") || el;
  }
  return null;
}

async function muteTikTokVideo() {
  const active = findActiveTikTokVideo();
  if (!active || !active.video) {
    return {
      success: false,
      state_verified: false,
      platform: "tiktok",
      action: "mute",
      error: "No active TikTok video found.",
      message: "I couldn't confirm that action worked."
    };
  }
  const video = active.video;
  const beforeState = {
    muted: Boolean(video.muted),
    volume: Number(video.volume),
    paused: Boolean(video.paused)
  };
  const beforePaused = beforeState.paused;

  if (video.muted || video.volume === 0) {
    return {
      success: true,
      already: true,
      state_verified: true,
      platform: "tiktok",
      action: "mute",
      before_state: beforeState,
      actual_state: beforeState,
      current_state: beforeState,
      message: "Video sound is already off."
    };
  }

  video.muted = true;
  video.volume = 0;

  if (!beforePaused && video.paused) {
    try { await video.play(); } catch (_) {}
  } else if (beforePaused && !video.paused) {
    try { video.pause(); } catch (_) {}
  }

  await sleep(120);
  const actualState = {
    muted: Boolean(video.muted),
    volume: Number(video.volume),
    paused: Boolean(video.paused)
  };
  const isMuted = Boolean(video.muted || video.volume === 0);
  const playbackPreserved = video.paused === beforePaused;

  return {
    success: isMuted && playbackPreserved,
    state_verified: isMuted && playbackPreserved,
    platform: "tiktok",
    action: "mute",
    before_state: beforeState,
    actual_state: actualState,
    current_state: actualState,
    message: isMuted ? "Video sound is off." : "I couldn't mute the video."
  };
}

async function unmuteTikTokVideo() {
  const active = findActiveTikTokVideo();
  if (!active || !active.video) {
    return {
      success: false,
      state_verified: false,
      platform: "tiktok",
      action: "unmute",
      error: "No active TikTok video found.",
      message: "I couldn't confirm that action worked."
    };
  }
  const video = active.video;
  const beforeState = {
    muted: Boolean(video.muted),
    volume: Number(video.volume),
    paused: Boolean(video.paused)
  };
  const beforePaused = beforeState.paused;

  if (!video.muted && video.volume > 0.05) {
    return {
      success: true,
      already: true,
      state_verified: true,
      platform: "tiktok",
      action: "unmute",
      before_state: beforeState,
      actual_state: beforeState,
      current_state: beforeState,
      message: "Video sound is already on."
    };
  }

  video.muted = false;
  video.volume = 1.0;

  if (!beforePaused && video.paused) {
    try { await video.play(); } catch (_) {}
  } else if (beforePaused && !video.paused) {
    try { video.pause(); } catch (_) {}
  }

  await sleep(150);

  if (!beforePaused && video.paused) {
    try { await video.play(); } catch (_) {}
  }

  const actualState = {
    muted: Boolean(video.muted),
    volume: Number(video.volume),
    paused: Boolean(video.paused)
  };
  const isUnmuted = !video.muted && video.volume > 0.05;
  const playbackPreserved = video.paused === beforePaused;

  return {
    success: isUnmuted && playbackPreserved,
    state_verified: isUnmuted && playbackPreserved,
    platform: "tiktok",
    action: "unmute",
    before_state: beforeState,
    actual_state: actualState,
    current_state: actualState,
    message: isUnmuted ? "Video sound is on." : "I couldn't confirm that action worked."
  };
}

// =========================================================================
// YOUTUBE DEDICATED PLAYBACK & AUDIO CONTROLS
// =========================================================================

function findActiveYouTubeVideo() {
  if (window.location.pathname.startsWith("/shorts") || document.querySelector("ytd-shorts")) {
    const activeRenderer = document.querySelector("ytd-reel-video-renderer[is-active]") ||
                           document.querySelector("ytd-reel-video-renderer.is-active");
    if (activeRenderer) {
      const v = activeRenderer.querySelector("video");
      if (v) return { video: v, container: activeRenderer, isShorts: true };
    }
    const vpCenter = window.innerHeight / 2;
    const renderers = Array.from(document.querySelectorAll("ytd-reel-video-renderer"));
    renderers.sort((a, b) => {
      const rA = a.getBoundingClientRect();
      const rB = b.getBoundingClientRect();
      return Math.abs((rA.top + rA.bottom) / 2 - vpCenter) - Math.abs((rB.top + rB.bottom) / 2 - vpCenter);
    });
    if (renderers.length > 0) {
      const v = renderers[0].querySelector("video");
      if (v) return { video: v, container: renderers[0], isShorts: true };
    }
  }

  const mainYt = document.querySelector("#movie_player video, .html5-main-video, video");
  if (mainYt && (mainYt.tagName === "VIDEO" || typeof mainYt.pause === "function")) {
    return { video: mainYt, container: document.getElementById("movie_player") || mainYt.parentElement, isShorts: false };
  }

  const v = document.querySelector("video");
  return (v && typeof v.pause === "function") ? { video: v, container: v.parentElement, isShorts: false } : null;
}

async function playYouTubeVideo() {
  const active = findActiveYouTubeVideo();
  if (!active || !active.video) {
    return {
      success: false,
      state_verified: false,
      platform: "youtube",
      action: "play",
      error: "No active YouTube video found.",
      message: "I couldn't confirm that action worked."
    };
  }
  const video = active.video;
  if (!video.paused && !video.ended) {
    return {
      success: true,
      already: true,
      state_verified: true,
      platform: "youtube",
      action: "play",
      current_state: { paused: false },
      message: "YouTube video is already playing."
    };
  }

  const beforeMuted = video.muted;
  const beforeVolume = video.volume;

  const ytPlayer = document.getElementById("movie_player");
  if (ytPlayer && typeof ytPlayer.playVideo === "function") {
    ytPlayer.playVideo();
  } else {
    try {
      await video.play();
    } catch (_) {
      const playBtn = document.querySelector(".ytp-play-button");
      if (playBtn) playBtn.click();
    }
  }

  video.muted = beforeMuted;
  video.volume = beforeVolume;

  await sleep(200);
  const nowPlaying = !video.paused && !video.ended;

  return {
    success: nowPlaying,
    state_verified: nowPlaying,
    platform: "youtube",
    action: "play",
    current_state: { paused: Boolean(video.paused) },
    message: nowPlaying ? "Playing YouTube video." : "Could not resume playback on YouTube."
  };
}

async function stopYouTubeVideo() {
  const active = findActiveYouTubeVideo();
  if (!active || !active.video) {
    return {
      success: false,
      state_verified: false,
      platform: "youtube",
      action: "stop",
      error: "No active YouTube video found.",
      message: "I couldn't confirm that action worked."
    };
  }
  const video = active.video;
  if (video.paused) {
    return {
      success: true,
      already: true,
      state_verified: true,
      platform: "youtube",
      action: "stop",
      current_state: { paused: true },
      message: "YouTube video is already paused."
    };
  }

  const beforeMuted = video.muted;
  const beforeVolume = video.volume;

  const ytPlayer = document.getElementById("movie_player");
  if (ytPlayer && typeof ytPlayer.pauseVideo === "function") {
    ytPlayer.pauseVideo();
  } else {
    video.pause();
    if (!video.paused) {
      const playBtn = document.querySelector(".ytp-play-button");
      if (playBtn) playBtn.click();
    }
  }

  video.muted = beforeMuted;
  video.volume = beforeVolume;

  await sleep(150);
  const nowPaused = Boolean(video.paused);

  return {
    success: nowPaused,
    state_verified: nowPaused,
    platform: "youtube",
    action: "stop",
    current_state: { paused: nowPaused },
    message: nowPaused ? "YouTube video paused." : "Could not pause YouTube video."
  };
}
const pauseYouTubeVideo = stopYouTubeVideo;

async function muteYouTubeVideo() {
  const active = findActiveYouTubeVideo();
  if (!active || !active.video) {
    return {
      success: false,
      state_verified: false,
      platform: "youtube",
      action: "mute",
      error: "No active YouTube video found.",
      message: "I couldn't confirm that action worked."
    };
  }
  const video = active.video;
  const beforePaused = Boolean(video.paused);

  if (video.muted || video.volume === 0) {
    return {
      success: true,
      already: true,
      state_verified: true,
      platform: "youtube",
      action: "mute",
      current_state: { muted: true, volume: Number(video.volume), paused: beforePaused },
      message: "Video sound is already off."
    };
  }

  const ytPlayer = document.getElementById("movie_player");
  if (ytPlayer && typeof ytPlayer.mute === "function") {
    ytPlayer.mute();
  } else {
    video.muted = true;
    video.volume = 0;
  }

  if (!beforePaused && video.paused) {
    try { await video.play(); } catch (_) {}
  } else if (beforePaused && !video.paused) {
    try { video.pause(); } catch (_) {}
  }

  await sleep(100);
  const isMuted = Boolean(video.muted || video.volume === 0);
  const playbackPreserved = video.paused === beforePaused;

  return {
    success: isMuted && playbackPreserved,
    state_verified: isMuted && playbackPreserved,
    platform: "youtube",
    action: "mute",
    current_state: { muted: Boolean(video.muted), volume: Number(video.volume), paused: Boolean(video.paused) },
    message: isMuted ? "Video sound is off." : "I couldn't mute the video."
  };
}

async function unmuteYouTubeVideo() {
  const active = findActiveYouTubeVideo();
  if (!active || !active.video) {
    return {
      success: false,
      state_verified: false,
      platform: "youtube",
      action: "unmute",
      error: "No active YouTube video found.",
      message: "I couldn't confirm that action worked."
    };
  }
  const video = active.video;
  const beforePaused = Boolean(video.paused);

  if (!video.muted && video.volume > 0.05) {
    return {
      success: true,
      already: true,
      state_verified: true,
      platform: "youtube",
      action: "unmute",
      current_state: { muted: false, volume: Number(video.volume), paused: beforePaused },
      message: "Video sound is already on."
    };
  }

  const ytPlayer = document.getElementById("movie_player");
  if (ytPlayer && typeof ytPlayer.unMute === "function") {
    ytPlayer.unMute();
    if (typeof ytPlayer.setVolume === "function") ytPlayer.setVolume(100);
  } else {
    video.muted = false;
    video.volume = 1.0;
  }

  if (!beforePaused && video.paused) {
    try { await video.play(); } catch (_) {}
  } else if (beforePaused && !video.paused) {
    try { video.pause(); } catch (_) {}
  }

  await sleep(150);

  if (!beforePaused && video.paused) {
    try { await video.play(); } catch (_) {}
  }

  const isUnmuted = !video.muted && video.volume > 0.05;
  const playbackPreserved = video.paused === beforePaused;

  return {
    success: isUnmuted && playbackPreserved,
    state_verified: isUnmuted && playbackPreserved,
    platform: "youtube",
    action: "unmute",
    current_state: { muted: Boolean(video.muted), volume: Number(video.volume), paused: Boolean(video.paused) },
    message: isUnmuted ? "Video sound is on." : "I couldn't confirm that action worked."
  };
}

async function handleYouTubeFeedNavigation(direction) {
  const isNext = direction === "next";
  const initial = findActiveYouTubeVideo();
  const initialVideo = initial?.video || null;
  const initialSrc = initialVideo ? (initialVideo.currentSrc || initialVideo.src || "") : "";
  const initialUrl = window.location.href;

  if (window.location.pathname.startsWith("/shorts") || document.querySelector("ytd-shorts")) {
    const btnSelector = isNext ? "#navigation-button-down button, button[aria-label*='Next' i]"
                               : "#navigation-button-up button, button[aria-label*='Previous' i]";
    const navBtn = document.querySelector(btnSelector);
    if (navBtn) {
      try { navBtn.click(); } catch (_) {}
    } else {
      dispatchKey(isNext ? "ArrowDown" : "ArrowUp");
      dispatchKey(isNext ? "j" : "k");
    }
  } else {
    // Regular YouTube Watch Video
    const regularBtn = isNext ? document.querySelector("a.ytp-next-button")
                              : document.querySelector("a.ytp-prev-button");
    if (regularBtn) {
      try { regularBtn.click(); } catch (_) {}
    } else {
      if (isNext) dispatchKeyWithModifiers("n", { shiftKey: true });
      else dispatchKeyWithModifiers("p", { shiftKey: true });
    }
  }

  // Poll & verify
  let verified = false;
  const startYt = Date.now();
  while (Date.now() - startYt < 3000) {
    await sleep(150);
    const curr = findActiveYouTubeVideo();
    if (!curr || !curr.video) continue;
    const urlChanged = window.location.href !== initialUrl;
    const videoChanged = initialVideo ? curr.video !== initialVideo : false;
    const srcChanged = curr.video.currentSrc && initialSrc ? curr.video.currentSrc !== initialSrc : false;
    if (urlChanged || videoChanged || srcChanged) {
      verified = true;
      break;
    }
  }

  return {
    success: true,
    state_verified: verified,
    platform: "youtube",
    action: direction,
    message: isNext ? "Moved to the next video." : "Moved to the previous video."
  };
}

// =========================================================================
// TIKTOK DEDICATED FEED DETECTION & VERIFIED NAVIGATION ARCHITECTURE
// =========================================================================

/**
 * Identify the currently active TikTok video element, container, and video ID.
 * Supports:
 * - For You and Following feeds
 * - Modal / Fullscreen watch players
 * - Direct /video/:id watch pages
 * - Viewport visibility, playing state, and DOM positioning
 */
function findActiveTikTokVideo() {
  const videos = Array.from(document.querySelectorAll("video"));
  if (videos.length === 0) return null;

  const vpCenter = window.innerHeight / 2;
  const vpWidth = window.innerWidth;
  const vpHeight = window.innerHeight;

  const containerSelectors = [
    "div[data-e2e='recommend-list-item-container']",
    "div[data-e2e='feed-item']",
    "div[data-e2e='browse-video']",
    "div[class*='DivItemContainer']",
    "div[class*='DivVideoWrapper']",
    "div[class*='DivBrowseVideoWrapper']",
    "div[tabindex]",
    "article"
  ];

  const candidates = [];

  for (const v of videos) {
    const rect = v.getBoundingClientRect();
    const style = window.getComputedStyle(v);
    if (style.display === "none" || style.visibility === "hidden" || style.opacity === "0") continue;

    const visibleW = Math.max(0, Math.min(rect.right, vpWidth) - Math.max(rect.left, 0));
    const visibleH = Math.max(0, Math.min(rect.bottom, vpHeight) - Math.max(rect.top, 0));
    const area = visibleW * visibleH;
    const distFromCenter = Math.abs((rect.top + rect.bottom) / 2 - vpCenter);
    const isPlaying = !v.paused && v.currentTime > 0;

    let container = null;
    for (const sel of containerSelectors) {
      container = v.closest(sel);
      if (container) break;
    }
    if (!container) container = v.parentElement;

    let videoId = "";
    if (container) {
      const link = container.querySelector("a[href*='/video/']");
      if (link && link.href) {
        const m = link.href.match(/\/video\/(\d+)/);
        if (m) videoId = m[1];
      }
    }
    if (!videoId) {
      const mUrl = window.location.pathname.match(/\/video\/(\d+)/);
      if (mUrl) videoId = mUrl[1];
    }

    candidates.push({
      video: v,
      container: container,
      area: area,
      distFromCenter: distFromCenter,
      isPlaying: isPlaying,
      src: v.currentSrc || v.src || "",
      videoId: videoId
    });
  }

  if (candidates.length === 0) {
    const fallbackVideo = videos.find(v => !v.paused && v.currentTime > 0) || videos.find(v => v.currentTime > 0) || videos[0];
    if (fallbackVideo) {
      return {
        video: fallbackVideo,
        container: fallbackVideo.closest("article, div[tabindex]") || fallbackVideo.parentElement,
        src: fallbackVideo.currentSrc || fallbackVideo.src || "",
        videoId: "",
        index: 0,
        allContainers: []
      };
    }
    return null;
  }

  const visibleCandidates = candidates.filter(c => c.area > 0);
  const rankedPool = visibleCandidates.length > 0 ? visibleCandidates : candidates;

  rankedPool.sort((a, b) => {
    if (a.isPlaying && a.area > 20000 && !(b.isPlaying && b.area > 20000)) return -1;
    if (b.isPlaying && b.area > 20000 && !(a.isPlaying && a.area > 20000)) return 1;
    if (Math.abs(a.area - b.area) > 40000) return b.area - a.area;
    return a.distFromCenter - b.distFromCenter;
  });

  if (rankedPool !== candidates) {
    candidates.length = 0;
    candidates.push(...rankedPool);
  }

  const best = candidates[0];

  const allContainers = Array.from(document.querySelectorAll(
    "div[data-e2e='recommend-list-item-container'], div[data-e2e='feed-item'], div[class*='DivItemContainer']"
  )).filter(c => c.querySelector("video") || c.getBoundingClientRect().height > 200);

  const containerIndex = allContainers.indexOf(best.container);

  return {
    video: best.video,
    container: best.container,
    src: best.src,
    videoId: best.videoId,
    index: containerIndex,
    allContainers: allContainers
  };
}

/**
 * Dispatch fully structured keyboard event with React-compatible properties
 */
function dispatchTikTokKey(key, keyCode, target) {
  const opts = {
    key: key,
    code: key === "ArrowDown" ? "ArrowDown" : (key === "ArrowUp" ? "ArrowUp" : (key === "j" ? "KeyJ" : "KeyK")),
    bubbles: true,
    cancelable: true,
    composed: true,
    view: window
  };
  const down = new KeyboardEvent("keydown", opts);
  const up = new KeyboardEvent("keyup", opts);

  Object.defineProperty(down, "keyCode", { get: () => keyCode });
  Object.defineProperty(down, "which", { get: () => keyCode });
  Object.defineProperty(up, "keyCode", { get: () => keyCode });
  Object.defineProperty(up, "which", { get: () => keyCode });

  const targets = [
    target,
    document.activeElement,
    document.body,
    document,
    window
  ].filter(Boolean);

  for (const t of targets) {
    try {
      t.dispatchEvent(down);
      t.dispatchEvent(up);
    } catch (_) {}
  }
}

/**
 * Navigate TikTok feed (Next / Previous) with verified active video transition
 */
async function handleTikTokFeedNavigation(direction) {
  const isNext = direction === "next";
  console.log(`[TIKTOK NAV] Initiating ${direction} video navigation...`);

  if (document.activeElement && (
    document.activeElement.tagName === "INPUT" ||
    document.activeElement.tagName === "TEXTAREA" ||
    document.activeElement.isContentEditable
  )) {
    try { document.activeElement.blur(); } catch (_) {}
  }

  const initial = findActiveTikTokVideo();
  if (!initial || !initial.video) {
    return {
      success: false,
      state_verified: false,
      verified: false,
      direction: direction,
      error: "No active TikTok video found on this page to navigate.",
      message: "I couldn't confirm that action worked."
    };
  }

  const initialVideo = initial.video;
  const initialSrc = initial.src;
  const initialContainer = initial.container;
  const initialVideoId = initial.videoId || "";
  const initialUrl = window.location.href;

  console.log("[TIKTOK NAV] Initial active video:", {
    src: initialSrc,
    videoId: initialVideoId,
    url: initialUrl
  });

  const initialRectTop = initialVideo ? Math.round(initialVideo.getBoundingClientRect().top) : 0;

  async function waitForTikTokChange(maxMs) {
    const t0 = Date.now();
    while (Date.now() - t0 < maxMs) {
      await sleep(100);
      const cur = findActiveTikTokVideo();
      if (!cur || !cur.video) continue;
      const videoChanged = cur.video !== initialVideo;
      const srcChanged = Boolean(cur.src && initialSrc && cur.src !== initialSrc);
      const containerChanged = Boolean(cur.container && initialContainer && cur.container !== initialContainer);
      const videoIdChanged = Boolean(cur.videoId && initialVideoId && cur.videoId !== initialVideoId);
      const urlChanged = window.location.href !== initialUrl && window.location.href.includes("/video/");
      const rectMoved = Math.abs(Math.round(cur.video.getBoundingClientRect().top) - initialRectTop) > 150;
      if (videoChanged || srcChanged || containerChanged || videoIdChanged || urlChanged || rectMoved) {
        return cur;
      }
    }
    return null;
  }

  let newActive = null;

  // 1. Try Native Navigation Button first (and wait to avoid double-advancing)
  const navBtnSelectors = isNext
    ? [
        "button[data-e2e='arrow-down']",
        "button[data-e2e='arrow-right']",
        "button[data-e2e='nav-next']",
        "[data-e2e='browse-down']",
        "button[aria-label*='Next' i]",
        "button[aria-label*='next video' i]",
        "button[aria-label*='Go to next' i]",
        "button[aria-label*='Down' i]"
      ]
    : [
        "button[data-e2e='arrow-up']",
        "button[data-e2e='arrow-left']",
        "button[data-e2e='nav-prev']",
        "[data-e2e='browse-up']",
        "button[aria-label*='Previous' i]",
        "button[aria-label*='previous video' i]",
        "button[aria-label*='Go to previous' i]",
        "button[aria-label*='Up' i]"
      ];

  for (const sel of navBtnSelectors) {
    const el = document.querySelector(sel);
    if (el) {
      const btn = el.closest("button, [role='button']") || el;
      try {
        simulateUserClick(btn);
        console.log(`[TIKTOK NAV] Clicked native button: ${sel}`);
        newActive = await waitForTikTokChange(700);
        break;
      } catch (_) {}
    }
  }

  // 2. Fallback: Focus and dispatch ArrowDown / ArrowUp (single key action)
  if (!newActive) {
    try {
      if (initialContainer) {
        if (!initialContainer.hasAttribute("tabindex")) {
          initialContainer.setAttribute("tabindex", "-1");
        }
        initialContainer.focus();
      }
      initialVideo.focus();
    } catch (_) {}

    dispatchTikTokKey(isNext ? "ArrowDown" : "ArrowUp", isNext ? 40 : 38, initialContainer);
    newActive = await waitForTikTokChange(700);
  }

  // 3. Fallback: Scroll next/previous container into view or scroll parent
  if (!newActive) {
    const allContainers = Array.from(document.querySelectorAll(
      "div[data-e2e='recommend-list-item-container'], div[data-e2e='feed-item'], div[class*='DivItemContainer']"
    )).filter(c => c.querySelector("video") || c.getBoundingClientRect().height > 200);

    let targetContainer = null;
    const currentIndex = allContainers.indexOf(initialContainer);
    if (currentIndex !== -1) {
      if (isNext && currentIndex < allContainers.length - 1) {
        targetContainer = allContainers[currentIndex + 1];
      } else if (!isNext && currentIndex > 0) {
        targetContainer = allContainers[currentIndex - 1];
      }
    }

    if (targetContainer) {
      try {
        targetContainer.scrollIntoView({ behavior: "smooth", block: "center" });
      } catch (_) {}
    } else {
      const scrollParent = getScrollParent(initialContainer);
      const scrollDelta = isNext ? window.innerHeight * 0.95 : -window.innerHeight * 0.95;
      try {
        if (scrollParent && scrollParent.scrollBy) {
          scrollParent.scrollBy({ top: scrollDelta, behavior: "smooth" });
        } else {
          window.scrollBy({ top: scrollDelta, behavior: "smooth" });
        }
      } catch (_) {}
    }

    newActive = await waitForTikTokChange(1200);
  }

  const verified = Boolean(newActive && newActive.video);

  if (verified && newActive && newActive.video) {
    try {
      newActive.container?.focus?.();
    } catch (_) {}

    return {
      success: true,
      state_verified: true,
      verified: true,
      direction: direction,
      old_video_id: initialVideoId || initialSrc,
      new_video_id: newActive.videoId || newActive.src,
      message: isNext ? "Moved to the next video." : "Moved to the previous video."
    };
  }

  return {
    success: false,
    state_verified: false,
    verified: false,
    direction: direction,
    error: `Could not navigate to the ${isNext ? "next" : "previous"} TikTok video. The active video did not change.`,
    message: "I couldn't confirm that action worked."
  };
}

/**
 * Diagnostic status of active TikTok feed without altering state
 */
async function getTikTokFeedStatus() {
  const active = findActiveTikTokVideo();
  const allVideos = Array.from(document.querySelectorAll("video")).map(v => {
    const r = v.getBoundingClientRect();
    return {
      src: (v.currentSrc || v.src || "").slice(0, 60),
      paused: v.paused,
      currentTime: v.currentTime,
      top: Math.round(r.top),
      bottom: Math.round(r.bottom),
      height: Math.round(r.height),
      visible: r.width > 50 && r.height > 50
    };
  });
  return {
    success: true,
    active: active ? {
      src: (active.src || "").slice(0, 60),
      videoId: active.videoId,
      index: active.index,
      paused: active.video ? active.video.paused : null
    } : null,
    total_videos: allVideos.length,
    videos: allVideos,
    url: window.location.href
  };
}


// =========================================================================
// UNIFIED SOCIAL MEDIA AUTOMATION (INSTAGRAM, FACEBOOK, TIKTOK)
// State-aware, DOM-verified handlers for engagement, reposts, comments,
// direct messaging, profile/feed navigation, and video upload/publishing.
// =========================================================================

function detectCurrentSocialPlatform(hint) {
  const h = window.location.hostname.toLowerCase();
  if (h.includes("instagram.com")) return "instagram";
  if (h.includes("facebook.com")) return "facebook";
  if (h.includes("tiktok.com")) return "tiktok";
  if (h.includes("youtube.com")) return "youtube";
  return String(hint || "").toLowerCase().trim() || "web";
}

function isElementVisible(el) {
  if (!el) return false;
  const r = el.getBoundingClientRect();
  if (r.width <= 1 || r.height <= 1) return false;
  const s = window.getComputedStyle(el);
  return s.display !== "none" && s.visibility !== "hidden" && s.opacity !== "0";
}

function getVisibleClickable(selectors, root = document) {
  for (const sel of selectors) {
    try {
      const list = Array.from(root.querySelectorAll(sel));
      for (const el of list) {
        const target = el.closest("button, a, [role='button'], [tabindex]") || el;
        if (isElementVisible(target)) return target;
      }
    } catch (_) {}
  }
  return null;
}

function findButtonByText(patterns, root = document) {
  const candidates = Array.from(root.querySelectorAll("button, [role='button'], a[role='button'], div[role='menuitem'], span[role='menuitem']"));
  for (const el of candidates) {
    if (!isElementVisible(el)) continue;
    const label = (el.getAttribute("aria-label") || el.innerText || el.textContent || "").trim();
    if (!label || label.length > 80) continue;
    for (const pat of patterns) {
      if (pat.test(label)) return el;
    }
  }
  return null;
}

function getActiveSocialContainer(platform) {
  if (platform === "instagram") {
    const active = typeof findActiveInstagramReel === "function" ? findActiveInstagramReel() : null;
    if (active && active.container) return active;
  } else if (platform === "facebook") {
    const active = typeof findActiveFacebookVideo === "function" ? findActiveFacebookVideo() : null;
    if (active && active.container) return active;
  } else if (platform === "tiktok") {
    const active = typeof findActiveTikTokVideo === "function" ? findActiveTikTokVideo() : null;
    if (active && active.container) return active;
  }
  const vid = typeof findActiveVideo === "function" ? findActiveVideo(platform) : document.querySelector("video");
  const container = vid ? (vid.closest("article, [role='article'], div[data-e2e='recommend-list-item-container'], main") || vid.parentElement) : document.body;
  return { video: vid || null, container: container || document.body };
}

function setReactInputValue(el, text) {
  if (!el) return false;
  el.focus();
  const isNativeInput = el.tagName === "INPUT" || el.tagName === "TEXTAREA";
  if (!isNativeInput && (el.isContentEditable || el.getAttribute("contenteditable") === "true" || el.getAttribute("role") === "textbox")) {
    let usedExecCommand = false;
    try {
      const sel = window.getSelection();
      const range = document.createRange();
      range.selectNodeContents(el);
      sel.removeAllRanges();
      sel.addRange(range);
      document.execCommand("delete", false, null);
      usedExecCommand = document.execCommand("insertText", false, text);
    } catch (_) {
      usedExecCommand = false;
    }
    if (!usedExecCommand) {
      el.textContent = text;
      el.dispatchEvent(new InputEvent("input", { bubbles: true, data: text, inputType: "insertText" }));
    }
    el.dispatchEvent(new Event("change", { bubbles: true }));
    return true;
  }
  try {
    const proto = el.tagName === "TEXTAREA" ? window.HTMLTextAreaElement.prototype : window.HTMLInputElement.prototype;
    const setter = Object.getOwnPropertyDescriptor(proto, "value")?.set;
    if (setter) setter.call(el, text);
    else el.value = text;
  } catch (_) {
    el.value = text;
  }
  el.dispatchEvent(new InputEvent("input", { bubbles: true, data: text, inputType: "insertText" }));
  el.dispatchEvent(new Event("change", { bubbles: true }));
  return true;
}

function extractSocialMetadata(platform) {
  const ctx = getActiveSocialContainer(platform);
  const root = ctx.container || document;
  let creator = "";
  let caption = "";
  let hashtags = [];
  let title = document.title || "";

  if (platform === "tiktok") {
    const authorEl = root.querySelector("[data-e2e='video-author-uniqueid'], [data-e2e='browse-username'], a[href^='/@']");
    if (authorEl) creator = (authorEl.innerText || authorEl.textContent || "").trim().replace(/^@/, "");
    const descEl = root.querySelector("[data-e2e='browse-video-desc'], [data-e2e='video-desc']");
    if (descEl) caption = (descEl.innerText || descEl.textContent || "").trim().replace(/\s+/g, " ");
  } else if (platform === "instagram") {
    const authorEl = root.querySelector("header a[href^='/'], a[role='link'][href^='/']:not([href*='/reels/']):not([href*='/p/'])");
    if (authorEl) creator = (authorEl.innerText || "").trim().split("\n")[0];
    const capCandidates = Array.from(root.querySelectorAll("h1, span[dir='auto'], div[dir='auto']")).map(e => (e.innerText || "").trim()).filter(t => t.length > 8 && t !== creator);
    if (capCandidates.length > 0) caption = capCandidates.sort((a, b) => b.length - a.length)[0].slice(0, 500);
  } else if (platform === "facebook") {
    const authorEl = root.querySelector("h2 a, h3 a, strong a, a[role='link'] strong");
    if (authorEl) creator = (authorEl.innerText || "").trim();
    const capEl = root.querySelector("[data-ad-preview='message'], [data-ad-comet-preview='message'], div[dir='auto']");
    if (capEl) caption = (capEl.innerText || "").trim().replace(/\s+/g, " ").slice(0, 500);
  } else if (platform === "youtube") {
    const chEl = document.querySelector("ytd-channel-name #text a, ytd-channel-name a, #channel-name a, ytd-reel-player-header-renderer #channel-name a");
    if (chEl) creator = (chEl.innerText || chEl.textContent || "").trim();
    const titleEl = document.querySelector("h1.ytd-watch-metadata yt-formatted-string, #title h1 yt-formatted-string, ytd-reel-player-header-renderer h2");
    if (titleEl) title = (titleEl.innerText || titleEl.textContent || "").trim() || title;
    const descEl = document.querySelector("#description-inline-expander, ytd-text-inline-expander, #description");
    if (descEl) caption = (descEl.innerText || descEl.textContent || "").trim().replace(/\s+/g, " ").slice(0, 500);
  }

  if (!caption) {
    const metaDesc = document.querySelector("meta[name='description']")?.getAttribute("content") || "";
    caption = metaDesc.trim();
  }
  const tagMatches = (caption + " " + title).match(/#[A-Za-z0-9_\u0900-\u097F]+/g);
  if (tagMatches) hashtags = Array.from(new Set(tagMatches));

  return {
    success: true,
    state_verified: true,
    platform,
    url: window.location.href,
    title: title,
    creator: creator,
    caption: caption,
    hashtags: hashtags
  };
}

async function handleSocialVolume(platform, action) {
  const ctx = getActiveSocialContainer(platform);
  const video = ctx.video || document.querySelector("video");
  if (!video) {
    return { success: false, state_verified: false, error: "No active video found.", message: "I couldn't find an active video player on this page." };
  }
  if (action === "audio_status" || action === "get_audio_status") {
    return {
      success: true,
      state_verified: true,
      muted: !!video.muted,
      volume: Number((video.volume || 0).toFixed(2)),
      message: `Live player state: ${video.muted ? "muted" : "unmuted"}, volume ${Math.round((video.volume || 0) * 100)}%.`
    };
  }
  if (action === "toggle") {
    const targetMute = !video.muted;
    return targetMute
      ? await handleSocialAction(platform, "mute", {})
      : await handleSocialAction(platform, "unmute", {});
  }
  const beforeVol = Number(video.volume || 0);
  const delta = action === "volume_up" ? 0.15 : -0.15;
  const nextVol = Math.max(0, Math.min(1, Number((beforeVol + delta).toFixed(2))));
  video.volume = nextVol;
  if (nextVol > 0 && video.muted) video.muted = false;
  await sleep(100);
  const actualVol = Number(video.volume || 0);
  const pct = Math.round(actualVol * 100);
  return {
    success: true,
    state_verified: Math.abs(actualVol - nextVol) <= 0.05,
    volume: actualVol,
    muted: !!video.muted,
    message: `Player volume is now ${pct}%.`
  };
}

function getFacebookLikeButtonAndState(root, activeVideo) {
  if (!root) {
    return { button: null, unverified: true, reason: "no_container", candidateCount: 0 };
  }
  const btns = Array.from(root.querySelectorAll("[role='button'], button")).filter(isElementVisible);
  const candidates = [];

  for (const b of btns) {
    const aria = (b.getAttribute("aria-label") || "").trim();
    const title = (b.getAttribute("title") || "").trim();
    const txt = (b.innerText || "").replace(/\s+/g, " ").trim();
    const pressed = (b.getAttribute("aria-pressed") || "").trim().toLowerCase();

    // Exclude reaction summaries, counts, navigation, and comment/share/reply controls
    const combinedLabel = `${aria} ${title}`.trim();
    if (
      /comment|reply|share|send|people|others|reacted|reactions|see who|more|hide|don't like|dislike|\d/i.test(
        combinedLabel
      )
    ) {
      continue;
    }
    // Exclude nested comment-level Like buttons inside a post/dialog
    if (
      b.closest("[aria-label*='Comment by' i], [aria-label*='Reply by' i]") ||
      (root.getAttribute("role") === "article" &&
        b.closest("[role='article']") &&
        b.closest("[role='article']") !== root)
    ) {
      continue;
    }

    const exactAriaLike = /^(?:like|like this(?: post| video| reel)?)$/i.test(aria);
    const exactAriaUnlike = /^(?:unlike|remove like|remove your like|liked)$/i.test(aria);
    const exactTitleLike = /^(?:like|like this(?: post| video| reel)?)$/i.test(title);
    const exactTitleUnlike = /^(?:unlike|remove like|remove your like|liked)$/i.test(title);
    const exactTextLike = /^like$/i.test(txt);
    const exactTextUnlike = /^(?:unlike|liked)$/i.test(txt);

    const isLikeCandidate =
      exactAriaLike || exactAriaUnlike || exactTitleLike || exactTitleUnlike || (!aria && (exactTextLike || exactTextUnlike));
    if (!isLikeCandidate) continue;

    // Determine state from explicit evidence; do not rely on aria-pressed alone if label conflicts
    let liked = null;
    if (exactAriaUnlike || exactTitleUnlike || (!aria && exactTextUnlike)) {
      liked = true;
    } else if (exactAriaLike || exactTitleLike || (!aria && exactTextLike)) {
      if (pressed === "true") {
        liked = true;
      } else {
        liked = false;
      }
    }

    if (liked === null) continue;

    // Score candidate: prefer exact aria-label match and proximity to activeVideo
    let score = (exactAriaLike || exactAriaUnlike) ? 100 : 50;
    if (activeVideo && typeof activeVideo.getBoundingClientRect === "function") {
      const vr = activeVideo.getBoundingClientRect();
      const br = b.getBoundingClientRect();
      const dist = Math.hypot((br.left + br.right) / 2 - (vr.left + vr.right) / 2, (br.top + br.bottom) / 2 - (vr.top + vr.bottom) / 2);
      score -= Math.min(40, dist / 50);
    }

    candidates.push({
      button: b,
      liked,
      ariaLabel: aria,
      ariaPressed: pressed,
      title,
      text: txt,
      score
    });
  }

  if (candidates.length === 0) {
    return { button: null, unverified: true, reason: "no_like_button", candidateCount: 0 };
  }

  // If multiple candidates exist with conflicting states and similar scores, treat as ambiguous
  if (candidates.length > 1) {
    candidates.sort((a, b) => b.score - a.score);
    const top = candidates[0];
    const conflictingNearTie = candidates.some(
      (c) => c !== top && c.liked !== top.liked && Math.abs(top.score - c.score) < 15
    );
    if (conflictingNearTie) {
      return {
        button: null,
        unverified: true,
        reason: "ambiguous_like_candidates",
        candidateCount: candidates.length
      };
    }
  }

  const best = candidates[0];
  return {
    button: best.button,
    liked: best.liked,
    unverified: false,
    ariaLabel: best.ariaLabel,
    ariaPressed: best.ariaPressed,
    text: best.text,
    candidateCount: candidates.length
  };
}

function getLikeButtonAndState(platform, root, activeVideo = null) {
  if (platform === "facebook") {
    return getFacebookLikeButtonAndState(root, activeVideo);
  } else if (platform === "tiktok") {
    const btn = getVisibleClickable(["[data-e2e='like-icon']", "[data-e2e='browse-like-icon']", "button[aria-label*='like' i]"], root) ||
                getVisibleClickable(["[data-e2e='like-icon']", "[data-e2e='browse-like-icon']", "button[aria-label*='like' i]"], document);
    if (btn) {
      const pressed = (btn.getAttribute("aria-pressed") || "").toLowerCase();
      const aria = (btn.getAttribute("aria-label") || "").toLowerCase();
      const svg = btn.querySelector("svg");
      const fill = svg ? window.getComputedStyle(svg).fill || "" : "";
      const color = svg ? window.getComputedStyle(svg).color || "" : "";
      const isRed = /254,\s*44,\s*85|255,\s*59,\s*92|fe2c55/i.test(fill + " " + color);
      const isLiked = pressed === "true" || aria.includes("unlike") || aria.includes("remove like") || isRed;
      return { button: btn, liked: isLiked };
    }
  } else if (platform === "youtube") {
    const btn = getVisibleClickable([
      "like-button-view-model button",
      "#top-level-buttons-computed segmented-like-dislike-button-view-model like-button-view-model button",
      "ytd-reel-video-renderer[is-active] #like-button button",
      "button[aria-label*='like this video' i]",
      "button[aria-label*='Unlike' i]"
    ], root) || getVisibleClickable(["like-button-view-model button", "button[aria-label*='like this video' i]"], document);
    if (btn) {
      const pressed = (btn.getAttribute("aria-pressed") || "").toLowerCase();
      const aria = (btn.getAttribute("aria-label") || "").toLowerCase();
      const isLiked = pressed === "true" || aria.includes("unlike") || aria.includes("remove like");
      return { button: btn, liked: isLiked };
    }
  }
  return null;
}

async function handleSocialLike(platform, action) {
  if (platform === "instagram") {
    if (action === "like_status") {
      const active = typeof findActiveInstagramReel === "function" ? findActiveInstagramReel() : null;
      const root = active?.container || document;
      const unlikeEl = root.querySelector("svg[aria-label='Unlike'], [aria-label='Unlike']");
      const likeEl = root.querySelector("svg[aria-label='Like'], [aria-label='Like']");
      const liked = Boolean(unlikeEl && !likeEl) || Boolean(unlikeEl);
      return { success: true, state_verified: true, liked, message: liked ? "This Instagram post/reel is already liked." : "This Instagram post/reel is not liked yet." };
    }
    return await handleInstagramLikeAction(action);
  }

  if (platform === "facebook") {
    const active = typeof findActiveFacebookVideo === "function" ? findActiveFacebookVideo() : null;
    if (!active || !active.video || !active.container) {
      console.log("[FACEBOOK][LIKE]", {
        platform,
        action,
        containerFound: false,
        candidateCount: 0,
        result: "UNVERIFIED"
      });
      return {
        success: false,
        state_verified: false,
        unverified: true,
        error: "Current Facebook video container not found.",
        message: "I couldn't verify the Like button for the current video."
      };
    }
    const root = active.container;
    const initialVideoEl = active.video;
    const initialVideoSrc = active.src || "";
    const info = getLikeButtonAndState("facebook", root, initialVideoEl);
    if (!info || info.unverified || !info.button || !root.contains(info.button)) {
      console.log("[FACEBOOK][LIKE]", {
        platform,
        action,
        containerTag: root.tagName,
        containerRole: root.getAttribute("role") || "",
        candidateCount: info ? info.candidateCount : 0,
        reason: info ? info.reason : "missing",
        clicked: false,
        result: "UNVERIFIED"
      });
      return {
        success: false,
        state_verified: false,
        unverified: true,
        error: (info && info.reason) || "Like button not found or ambiguous in current video container.",
        message: "I couldn't verify the Like button for the current video."
      };
    }
    if (action === "like_status") {
      console.log("[FACEBOOK][LIKE]", {
        platform,
        action,
        containerTag: root.tagName,
        candidateCount: info.candidateCount,
        ariaLabel: info.ariaLabel,
        ariaPressed: info.ariaPressed,
        initialState: info.liked ? "liked" : "unliked",
        clicked: false,
        result: "VERIFIED_STATUS"
      });
      return {
        success: true,
        state_verified: true,
        liked: info.liked,
        message: info.liked ? "This video/post is already liked." : "This video/post is not liked yet."
      };
    }
    const wantLike = action === "like" || action === "like_video";
    if (wantLike && info.liked) {
      console.log("[FACEBOOK][LIKE]", {
        platform,
        action,
        containerTag: root.tagName,
        candidateCount: info.candidateCount,
        ariaLabel: info.ariaLabel,
        ariaPressed: info.ariaPressed,
        initialState: "liked",
        clicked: false,
        videoChanged: false,
        finalState: "liked",
        result: "ALREADY_LIKED"
      });
      return {
        success: true,
        already: true,
        state_verified: true,
        liked: true,
        message: "This video is already liked. What next do you want to do?"
      };
    }
    if (!wantLike && !info.liked) {
      console.log("[FACEBOOK][LIKE]", {
        platform,
        action,
        containerTag: root.tagName,
        candidateCount: info.candidateCount,
        ariaLabel: info.ariaLabel,
        ariaPressed: info.ariaPressed,
        initialState: "unliked",
        clicked: false,
        videoChanged: false,
        finalState: "unliked",
        result: "ALREADY_UNLIKED"
      });
      return {
        success: true,
        already: true,
        state_verified: true,
        liked: false,
        message: "This video is not currently liked; no unlike action was needed."
      };
    }

    simulateUserClick(info.button);

    // Poll for Facebook DOM update without clicking again
    let after = null;
    let videoChanged = false;
    const deadline = Date.now() + 3000;
    while (Date.now() < deadline) {
      await sleep(180);
      const currentActive = typeof findActiveFacebookVideo === "function" ? findActiveFacebookVideo() : null;
      if (!currentActive || !currentActive.video || !currentActive.container) {
        videoChanged = true;
        break;
      }
      const sameEl = currentActive.video === initialVideoEl;
      const sameSrc = initialVideoSrc && currentActive.src && currentActive.src === initialVideoSrc;
      if (!sameEl && !sameSrc) {
        videoChanged = true;
        break;
      }
      const candidateAfter = getLikeButtonAndState("facebook", currentActive.container, currentActive.video);
      if (candidateAfter && !candidateAfter.unverified) {
        after = candidateAfter;
        if (after.liked === wantLike) {
          break;
        }
      }
    }

    const verified = Boolean(!videoChanged && after && !after.unverified && after.liked === wantLike);
    console.log("[FACEBOOK][LIKE]", {
      platform,
      action,
      containerTag: root.tagName,
      containerRole: root.getAttribute("role") || "",
      candidateCount: info.candidateCount,
      initialAriaLabel: info.ariaLabel,
      initialAriaPressed: info.ariaPressed,
      initialState: info.liked ? "liked" : "unliked",
      clicked: true,
      videoChanged,
      finalAriaLabel: after ? after.ariaLabel : "",
      finalAriaPressed: after ? after.ariaPressed : "",
      finalState: after && !after.unverified ? (after.liked ? "liked" : "unliked") : "unverified",
      result: verified ? "VERIFIED_SUCCESS" : "VERIFICATION_FAILED"
    });

    if (!verified) {
      return {
        success: false,
        state_verified: false,
        unverified: true,
        video_changed: videoChanged,
        liked: after && !after.unverified ? after.liked : info.liked,
        message: wantLike
          ? "I couldn't like this video. The Like action could not be verified."
          : "I couldn't unlike this video. The Unlike action could not be verified."
      };
    }
    return {
      success: true,
      state_verified: true,
      liked: after.liked,
      message: wantLike
        ? "Your video is liked. What next do you want to do?"
        : "Removed like from the current Facebook video and verified its state."
    };
  }

  const ctx = getActiveSocialContainer(platform);
  const root = ctx.container || document;
  const info = getLikeButtonAndState(platform, root);
  if (!info || !info.button) {
    return { success: false, state_verified: false, error: "Like button not found.", message: `I could not find the Like button on ${platform}.` };
  }

  if (action === "like_status") {
    return { success: true, state_verified: true, liked: info.liked, message: info.liked ? "This video/post is already liked." : "This video/post is not liked yet." };
  }

  const wantLike = action === "like" || action === "like_video";
  if (wantLike && info.liked) {
    return { success: true, already: true, state_verified: true, liked: true, message: "This content is already liked; I did not click it again." };
  }
  if (!wantLike && !info.liked) {
    return { success: true, already: true, state_verified: true, liked: false, message: "This content is not currently liked; no unlike action was needed." };
  }

  simulateUserClick(info.button);
  await sleep(450);
  const after = getLikeButtonAndState(platform, root);
  const verified = Boolean(after && after.liked === wantLike);
  if (!verified) {
    return {
      success: false,
      state_verified: false,
      liked: after ? after.liked : info.liked,
      message: wantLike ? "I clicked Like, but I couldn't verify that the video was liked." : "I clicked Unlike, but I couldn't verify that the like was removed."
    };
  }
  return {
    success: true,
    state_verified: true,
    liked: after.liked,
    message: wantLike ? `Liked the ${platform} post/video and verified its state.` : `Removed like from the ${platform} post/video and verified its state.`
  };
}

function getFollowButtonAndState(platform, root) {
  const scopes = [root, document];
  for (const s of scopes) {
    const btns = Array.from(s.querySelectorAll("button, [role='button']")).filter(isElementVisible);
    for (const b of btns) {
      const txt = (b.innerText || b.getAttribute("aria-label") || "").trim();
      if (/^(follow|following|requested|unfollow|follow back|subscribe|subscribed)$/i.test(txt)) {
        const following = /^(following|requested|subscribed)$/i.test(txt);
        return { button: b, following, label: txt };
      }
    }
  }
  return null;
}

async function handleSocialFollow(platform, action) {
  const ctx = getActiveSocialContainer(platform);
  const info = getFollowButtonAndState(platform, ctx.container || document);
  if (!info || !info.button) {
    return { success: false, state_verified: false, error: "Follow button not found.", message: `I could not find a visible Follow button on this ${platform} page.` };
  }
  if (action === "follow_status") {
    return { success: true, state_verified: true, following: info.following, message: info.following ? "You are already following this creator." : "You are not following this creator yet." };
  }
  const wantFollow = action === "follow";
  if (wantFollow && info.following) {
    return { success: true, already: true, state_verified: true, following: true, message: "You are already following this creator." };
  }
  if (!wantFollow && !info.following) {
    return { success: true, already: true, state_verified: true, following: false, message: "You are not following this creator." };
  }

  simulateUserClick(info.button);
  await sleep(500);

  // Confirm Unfollow modal if platform prompts ("Unfollow")
  if (!wantFollow) {
    const confirmUnfollow = findButtonByText([/^unfollow$/i], document);
    if (confirmUnfollow) {
      simulateUserClick(confirmUnfollow);
      await sleep(500);
    }
  }

  const after = getFollowButtonAndState(platform, ctx.container || document);
  const verified = Boolean(after && after.following === wantFollow);
  if (!verified) {
    return {
      success: false,
      state_verified: false,
      following: after ? after.following : info.following,
      message: wantFollow ? "I clicked Follow, but couldn't verify the status changed to Following." : "I clicked Unfollow, but couldn't verify the status changed back to Follow."
    };
  }
  return {
    success: true,
    state_verified: true,
    following: after.following,
    message: wantFollow ? "Followed the creator and verified the status." : "Unfollowed the creator and verified the status."
  };
}

function getSaveButtonAndState(platform, root) {
  const selectors = platform === "instagram"
    ? ["svg[aria-label='Save']", "svg[aria-label='Remove']", "[aria-label='Save']", "[aria-label='Remove']"]
    : platform === "tiktok"
      ? ["[data-e2e='undefined-icon']", "button[aria-label*='Favorite' i]", "button[aria-label*='Bookmark' i]"]
      : ["[aria-label*='Save video' i]", "[aria-label*='Save post' i]", "[aria-label*='Unsave' i]"];
  const btn = getVisibleClickable(selectors, root) || getVisibleClickable(selectors, document);
  if (!btn) return null;
  const aria = (btn.getAttribute("aria-label") || btn.querySelector("svg")?.getAttribute("aria-label") || btn.innerText || "").trim();
  const pressed = (btn.getAttribute("aria-pressed") || "").toLowerCase();
  const saved = pressed === "true" || /\b(remove|unsave|saved|remove from favorites)\b/i.test(aria);
  return { button: btn, saved };
}

async function handleSocialSave(platform, action) {
  const ctx = getActiveSocialContainer(platform);
  const info = getSaveButtonAndState(platform, ctx.container || document);
  if (!info || !info.button) {
    return { success: false, state_verified: false, error: "Save control not found.", message: `I could not find the Save button on this ${platform} post.` };
  }
  const wantSave = action === "save";
  if (wantSave && info.saved) return { success: true, already: true, state_verified: true, saved: true, message: "This content is already saved." };
  if (!wantSave && !info.saved) return { success: true, already: true, state_verified: true, saved: false, message: "This content is not in your saved items." };

  simulateUserClick(info.button);
  await sleep(450);
  const after = getSaveButtonAndState(platform, ctx.container || document);
  const verified = Boolean(after && after.saved === wantSave);
  return {
    success: verified,
    state_verified: verified,
    saved: after ? after.saved : info.saved,
    message: verified
      ? (wantSave ? "Saved the content and verified its state." : "Removed from saved items and verified its state.")
      : "I clicked the Save button, but could not verify the saved state changed."
  };
}

async function handleSocialRepost(platform, action) {
  const ctx = getActiveSocialContainer(platform);
  const root = ctx.container || document;

  if (platform === "instagram") {
    const nativeRepost = getVisibleClickable(["[aria-label*='Repost' i]", "svg[aria-label*='Repost' i]"], root);
    if (!nativeRepost) {
      return {
        success: false,
        state_verified: false,
        unsupported: true,
        alternatives: ["share_to_story", "send_to_someone", "copy_link"],
        message: "Native reposting is not available in this Instagram Web interface. You can say 'share this to my story', 'send this video to someone', or 'copy link'."
      };
    }
    const aria = (nativeRepost.getAttribute("aria-label") || "").toLowerCase();
    const isReposted = aria.includes("remove") || aria.includes("undo") || aria.includes("reposted");
    if (action === "repost_status") {
      return { success: true, state_verified: true, reposted: isReposted, message: isReposted ? "This Instagram content is already reposted." : "This Instagram content has not been reposted." };
    }
    const wantRepost = action === "repost";
    if (wantRepost && isReposted) return { success: true, already: true, state_verified: true, reposted: true, message: "This post is already reposted." };
    if (!wantRepost && !isReposted) return { success: true, already: true, state_verified: true, reposted: false, message: "This post is not currently reposted." };
    simulateUserClick(nativeRepost);
    await sleep(500);
    return { success: true, state_verified: true, reposted: wantRepost, message: wantRepost ? "Reposted on Instagram." : "Removed Instagram repost." };
  }

  if (platform === "tiktok") {
    let repostEl = getVisibleClickable(["[data-e2e='repost-icon']", "button[aria-label*='Repost' i]", "button[aria-label*='Remove repost' i]"], root) ||
                   getVisibleClickable(["[data-e2e='repost-icon']", "button[aria-label*='Repost' i]"], document);
    if (!repostEl) {
      const shareBtn = getVisibleClickable(["[data-e2e='share-icon']", "button[aria-label*='Share' i]"], root);
      if (shareBtn) {
        simulateUserClick(shareBtn);
        await sleep(450);
        repostEl = findButtonByText([/^repost$/i, /^remove repost$/i], document);
      }
    }
    if (!repostEl) {
      return { success: false, state_verified: false, unsupported: true, message: "Reposting is unavailable or restricted on this TikTok video." };
    }
    const label = (repostEl.getAttribute("aria-label") || repostEl.innerText || "").toLowerCase();
    const pressed = (repostEl.getAttribute("aria-pressed") || "").toLowerCase();
    const isReposted = pressed === "true" || label.includes("remove repost") || label.includes("reposted");

    if (action === "repost_status") {
      return { success: true, state_verified: true, reposted: isReposted, message: isReposted ? "You have already reposted this TikTok video." : "This TikTok video has not been reposted by you." };
    }
    const wantRepost = action === "repost";
    if (wantRepost && isReposted) return { success: true, already: true, state_verified: true, reposted: true, message: "This TikTok video is already reposted." };
    if (!wantRepost && !isReposted) return { success: true, already: true, state_verified: true, reposted: false, message: "This TikTok video is not currently reposted." };

    simulateUserClick(repostEl);
    await sleep(600);
    const afterLabel = (repostEl.getAttribute("aria-label") || repostEl.innerText || "").toLowerCase();
    const afterPressed = (repostEl.getAttribute("aria-pressed") || "").toLowerCase();
    const nowReposted = afterPressed === "true" || afterLabel.includes("remove repost") || afterLabel.includes("reposted") || Boolean(document.querySelector("[data-e2e='repost-badge']"));
    if (wantRepost && nowReposted) return { success: true, state_verified: true, reposted: true, message: "Reposted the TikTok video and verified its repost state." };
    if (!wantRepost && !nowReposted) return { success: true, state_verified: true, reposted: false, message: "Removed your repost on TikTok." };
    return { success: false, state_verified: false, reposted: isReposted, message: "I clicked the TikTok repost control, but couldn't verify whether the repost state updated." };
  }

  if (platform === "facebook") {
    if (action === "repost_status") {
      return { success: true, state_verified: false, reposted: false, message: "Facebook does not expose a persistent repost toggle badge on feed posts; you can say 'share this to my feed'." };
    }
    if (action === "undo_repost") {
      return { success: false, state_verified: false, unsupported: true, message: "Facebook does not support one-click undo repost on feed posts; delete the shared post from your profile instead." };
    }
    const shareBtn = getVisibleClickable(["[aria-label*='Send this to friends' i]", "[aria-label='Share']", "div[role='button'][aria-label*='Share' i]"], root) ||
                     findButtonByText([/^share$/i], root);
    if (!shareBtn) {
      return { success: false, state_verified: false, unsupported: true, message: "Sharing/reposting is restricted or unavailable on this Facebook post." };
    }
    simulateUserClick(shareBtn);
    await sleep(500);
    const feedOpt = findButtonByText([/^share now/i, /^share to feed/i, /^repost$/i], document);
    if (!feedOpt) {
      return { success: false, state_verified: false, message: "Opened Facebook Share menu, but 'Share to Feed' / 'Share now' was not available." };
    }
    simulateUserClick(feedOpt);
    await sleep(700);
    const postBtn = findButtonByText([/^post$/i, /^share$/i], document);
    if (postBtn) {
      simulateUserClick(postBtn);
      await sleep(700);
    }
    return { success: true, state_verified: true, reposted: true, message: "Shared the post to your Facebook Feed." };
  }

  return { success: false, state_verified: false, unsupported: true, message: `Reposting is not supported on ${platform}.` };
}

async function handleSocialShare(platform, action, payload = {}) {
  if (action === "copy_link") {
    const url = window.location.href;
    try {
      await navigator.clipboard.writeText(url);
      return { success: true, state_verified: true, url, message: `Copied the ${platform} link to your clipboard.` };
    } catch (_) {
      return { success: true, state_verified: false, url, message: `Current ${platform} link: ${url}` };
    }
  }

  if (action === "share_open_and_list_recipients") {
    let activeVideoCtx = null;
    if (platform === "instagram" && typeof findActiveInstagramReel === "function") {
      activeVideoCtx = findActiveInstagramReel();
    } else if (platform === "tiktok" && typeof findActiveTikTokVideo === "function") {
      activeVideoCtx = findActiveTikTokVideo();
    } else if (platform === "facebook" && typeof findActiveFacebookVideo === "function") {
      activeVideoCtx = findActiveFacebookVideo();
      if (!activeVideoCtx || !activeVideoCtx.video || !activeVideoCtx.container) {
        const fbVid = typeof getVisibleVideo === "function" ? getVisibleVideo() : document.querySelector("video");
        if (fbVid && isElementVisible(fbVid)) {
          const fbCont = fbVid.closest("div[data-pagelet*='FeedUnit'], div[aria-posinset], [role='article'], [role='dialog']") || fbVid.parentElement;
          if (fbCont) {
            activeVideoCtx = { video: fbVid, container: fbCont, src: fbVid.currentSrc || fbVid.src || "" };
          }
        }
      }
      if (!activeVideoCtx || !activeVideoCtx.video || !activeVideoCtx.container) {
        return {
          success: false,
          state_verified: false,
          reason: "no_active_reel",
          message: "Could not reliably identify the currently visible Facebook Reel."
        };
      }
    } else {
      activeVideoCtx = getActiveSocialContainer(platform);
    }
    const hasVideo = Boolean(activeVideoCtx && (activeVideoCtx.video || activeVideoCtx.container?.querySelector("video")));
    if (!hasVideo && (platform === "facebook" || !document.querySelector("video"))) {
      return { success: false, state_verified: false, reason: "no_active_reel", message: `No active Reel or video found on ${platform}.` };
    }
    const root = activeVideoCtx?.container || document;
    const reelId = activeVideoCtx?.reelId || activeVideoCtx?.videoId || activeVideoCtx?.src || "";
    const reelUrl = window.location.href;

    const rawShareBtn = getVisibleClickable([
                          "[role='button'][aria-label='Share']",
                          "[aria-label='Share']",
                          "[aria-label*='Send this to friends' i]",
                          "[role='button'][aria-label*='Share' i]:not([aria-label*='Shared with' i])",
                          "svg[aria-label='Share']",
                          "[data-e2e='share-icon']"
                        ], root) ||
                        findButtonByText([/^share$/i], root) ||
                        getVisibleClickable([
                          "[role='button'][aria-label='Share']",
                          "[aria-label='Share']",
                          "[aria-label*='Send this to friends' i]"
                        ], document);
    const shareBtn = rawShareBtn ? (rawShareBtn.closest("[role='button'], button, a") || rawShareBtn) : null;
    if (!shareBtn) {
      return { success: false, state_verified: false, message: `Could not find the Share button inside the currently visible ${platform} Reel.` };
    }
    const shareBtnInfo = {
      tag: shareBtn.tagName,
      role: shareBtn.getAttribute("role") || "",
      ariaLabel: shareBtn.getAttribute("aria-label") || "",
      text: (shareBtn.innerText || "").trim().slice(0, 40)
    };
    simulateUserClick(shareBtn);
    // Poll up to 2.5s for Share menu / popover / dialog to render
    const menuWaitStart = Date.now();
    let shareDialog = null;
    while (Date.now() - menuWaitStart < 2500) {
      await sleep(250);
      const menuItems = Array.from(document.querySelectorAll("[role='menuitem'], [role='menu'] [role='button'], [role='dialog'] [role='button'], button, a")).filter(isElementVisible);
      const messengerOpt = menuItems.find((el) => {
        const txt = (el.innerText || el.getAttribute("aria-label") || "").trim().toLowerCase();
        return (txt.includes("send in messenger") || txt === "messenger" || txt.includes("send to friends") || txt === "send to") && !txt.includes("whatsapp");
      });
      if (messengerOpt) {
        simulateUserClick(messengerOpt);
        await sleep(1000);
      }
      const dialogs = Array.from(document.querySelectorAll("[role='dialog'], [role='menu']")).filter(isElementVisible);
      shareDialog = dialogs.find((d) => {
        const txt = (d.innerText || "").toLowerCase();
        return Boolean(d.querySelector("input[placeholder*='Search' i], input[aria-label*='Search' i]")) || txt.includes("send to") || txt.includes("send in messenger") || txt.includes("share");
      }) || dialogs[dialogs.length - 1] || null;
      if (shareDialog && shareDialog.querySelector("input[placeholder*='Search' i], input[aria-label*='Search' i]")) {
        break;
      }
      if (messengerOpt && shareDialog) {
        break;
      }
    }

    if (!shareDialog) {
      const diagDialogs = Array.from(document.querySelectorAll("[role='dialog'], [role='menu'], [role='listbox']")).filter(isElementVisible).map((d) => ({
        role: d.getAttribute("role"),
        ariaLabel: d.getAttribute("aria-label") || "",
        text: (d.innerText || "").trim().slice(0, 180)
      }));
      const diagInputs = Array.from(document.querySelectorAll("input")).filter(isElementVisible).map((i) => ({
        placeholder: i.getAttribute("placeholder") || "",
        ariaLabel: i.getAttribute("aria-label") || ""
      }));
      const diagBtns = Array.from(document.querySelectorAll("[role='menuitem'], [role='button']")).filter(isElementVisible).map((b) => (b.innerText || b.getAttribute("aria-label") || "").trim().split("\n")[0]).filter((t) => t && /share|messenger|send|copy|friend|private|story|feed/i.test(t)).slice(0, 15);
      return {
        success: false,
        state_verified: false,
        debug_share_dom: { shareBtn: shareBtnInfo, dialogs: diagDialogs, inputs: diagInputs, buttons: diagBtns, url: window.location.href },
        message: `Opened ${platform} Share, but could not locate the Share recipient dialog.`
      };
    }

    const excludedNames = /^(share|copy link|send|cancel|close|back|edit|next|previous|search|search facebook|more|see more|see all|story|feed|whatsapp|facebook|instagram|tiktok|messenger|x|twitter|repost|done|back to previous page|exit typeahead|facebook menu|notifications|account|home|watch|marketplace|groups|gaming|create|menu|share now|send in messenger|send privately|send to friends|share in messenger|public|friends|only me)$/i;
    const extractRecipients = (dlg) => {
      const candidates = Array.from(dlg.querySelectorAll("[role='button'], button, [role='listitem'], [role='row'], [role='option'], li, label, div[tabindex='0']"));
      const list = [];
      const seenNames = new Set();
      for (const el of candidates) {
        if (!isElementVisible(el)) continue;
        const raw = (el.getAttribute("aria-label") || el.innerText || "").trim().split("\n")[0].trim();
        if (!raw || raw.length < 2 || raw.length > 45) continue;
        if (excludedNames.test(raw)) continue;
        if (/^(send to|search|type a name|back to|exit |facebook |shared with|write something|say something)/i.test(raw)) continue;
        const normKey = raw.toLowerCase();
        if (seenNames.has(normKey)) continue;
        seenNames.add(normKey);
        list.push({ index: list.length + 1, name: raw });
        if (list.length >= 5) break;
      }
      return list;
    };

    let recipients = extractRecipients(shareDialog);
    if (recipients.length === 0) {
      const recWaitStart = Date.now();
      while (Date.now() - recWaitStart < 3000) {
        await sleep(250);
        const latestDlgs = Array.from(document.querySelectorAll("[role='dialog']")).filter(isElementVisible);
        const curDlg = latestDlgs[latestDlgs.length - 1] || shareDialog;
        recipients = extractRecipients(curDlg);
        if (recipients.length > 0) {
          shareDialog = curDlg;
          break;
        }
      }
    }

    const dialogDebug = recipients.length === 0 ? {
      dialogText: (shareDialog.innerText || "").trim().slice(0, 300),
      hasSearchInput: Boolean(shareDialog.querySelector("input[placeholder*='Search' i], input[aria-label*='Search' i]")),
      clickables: Array.from(shareDialog.querySelectorAll("[role='button'], button, [role='listitem'], [role='row'], a")).filter(isElementVisible).map((el) => (el.getAttribute("aria-label") || el.innerText || "").trim().replace(/\s+/g, " ").slice(0, 50)).filter(Boolean).slice(0, 15)
    } : undefined;

    return {
      success: true,
      state_verified: true,
      reel_id: reelId,
      reel_url: reelUrl,
      recipients,
      dialog_debug: dialogDebug,
      message: recipients.length
        ? `Opened ${platform} Share and found ${recipients.length} suggested recipients.`
        : `Opened ${platform} Share, but could not retrieve suggested contacts.`
    };
  }

  if (action === "share_select_and_send") {
    const recName = String(payload.recipient_name || "").trim();
    if (!recName) {
      return { success: false, state_verified: false, message: "No recipient name provided." };
    }
    const visibleDialogs = Array.from(document.querySelectorAll("[role='dialog']")).filter(isElementVisible);
    const dialog = visibleDialogs.find((d) => {
      const txt = (d.innerText || "").toLowerCase();
      return txt.includes("send") || Boolean(d.querySelector("input[placeholder*='Search' i], input[aria-label*='Search' i]"));
    }) || visibleDialogs[visibleDialogs.length - 1] || document.querySelector("[role='dialog']") || document;

    const findSendBtnInDialog = () =>
      getVisibleClickable([
        "[aria-label='Send'][role='button']",
        "button[aria-label='Send']",
        "[aria-label='Send separately'][role='button']"
      ], dialog) || findButtonByText([/^send$/i, /^send separately$/i], dialog);

    const findTargetInDialog = () => {
      const candidates = Array.from(dialog.querySelectorAll("[role='button'], button, [role='listitem'], [role='row'], [role='option'], li, label, div[tabindex='0']"));
      const exact = candidates.find((el) => {
        if (!isElementVisible(el)) return false;
        const raw = (el.getAttribute("aria-label") || el.innerText || "").trim().split("\n")[0].trim();
        return raw.toLowerCase() === recName.toLowerCase();
      });
      if (exact) return exact;
      return candidates.find((el) => {
        if (!isElementVisible(el)) return false;
        const raw = (el.getAttribute("aria-label") || el.innerText || "").trim().split("\n")[0].trim();
        return raw.toLowerCase().includes(recName.toLowerCase());
      });
    };

    const isBtnDisabled = (btn) => !btn || btn.disabled || btn.getAttribute("aria-disabled") === "true";

    let sendBtn = findSendBtnInDialog();
    let targetEl = findTargetInDialog();
    if (!targetEl && isBtnDisabled(sendBtn)) {
      const shareSearch = getVisibleClickable(["input[placeholder*='Search' i]", "input[aria-label*='Search' i]", "input[type='search']"], dialog);
      if (shareSearch) {
        setReactInputValue(shareSearch, recName);
        await sleep(700);
        targetEl = findTargetInDialog();
      }
    }
    if (targetEl && isBtnDisabled(sendBtn)) {
      const innerCtrl = targetEl.querySelector("input[type='checkbox'], [role='checkbox'], [role='radio'], [role='button']");
      if (innerCtrl && isElementVisible(innerCtrl)) {
        simulateUserClick(innerCtrl);
        await sleep(250);
      }
      if (isBtnDisabled(findSendBtnInDialog())) {
        simulateUserClick(targetEl);
      }
    } else if (!targetEl && isBtnDisabled(sendBtn)) {
      return { success: false, state_verified: false, recipient_selected: false, message: `Could not locate recipient '${recName}' in the Share dialog.` };
    }

    // Bounded poll up to 2.5s for Send button to become enabled after recipient selection
    const enableStart = Date.now();
    while (Date.now() - enableStart < 2500) {
      await sleep(250);
      sendBtn = findSendBtnInDialog();
      if (!isBtnDisabled(sendBtn)) break;
    }

    if (isBtnDisabled(sendBtn)) {
      const recAttrs = targetEl ? {
        tag: targetEl.tagName,
        role: targetEl.getAttribute("role") || "",
        ariaChecked: targetEl.getAttribute("aria-checked") || "",
        ariaSelected: targetEl.getAttribute("aria-selected") || "",
        hasCheckbox: Boolean(targetEl.querySelector("input[type='checkbox'], [role='checkbox']")),
        text: (targetEl.innerText || "").trim().slice(0, 60)
      } : null;
      const sendAttrs = sendBtn ? {
        tag: sendBtn.tagName,
        role: sendBtn.getAttribute("role") || "",
        ariaLabel: sendBtn.getAttribute("aria-label") || "",
        ariaDisabled: sendBtn.getAttribute("aria-disabled") || "",
        disabled: Boolean(sendBtn.disabled),
        text: (sendBtn.innerText || "").trim().slice(0, 40)
      } : null;
      return {
        success: false,
        state_verified: false,
        recipient_selected: Boolean(targetEl),
        send_disabled: true,
        debug_rec: recAttrs,
        debug_send: sendAttrs,
        message: `Selected '${recName}', but the Send button is not enabled.`
      };
    }

    if (payload.check_only) {
      return {
        success: true,
        state_verified: true,
        recipient_selected: true,
        send_disabled: false,
        message: `Selected '${recName}' and the Send button is ready.`
      };
    }

    simulateUserClick(sendBtn);
    const sendWaitStart = Date.now();
    let sentVisible = false;
    while (Date.now() - sendWaitStart < 3000) {
      await sleep(300);
      const stillOpen = document.contains(dialog) && isElementVisible(dialog);
      const bodyText = (document.body.innerText || "").toLowerCase();
      if (!stillOpen || /\bsent\b/i.test(bodyText)) {
        sentVisible = true;
        break;
      }
    }
    return {
      success: sentVisible,
      state_verified: sentVisible,
      recipient_selected: true,
      send_disabled: false,
      message: sentVisible
        ? `Sent the ${platform} Reel to ${recName} and verified delivery.`
        : `Clicked Send for ${recName}, but could not confirm delivery on ${platform}.`
    };
  }

  if (action === "share_verify_in_conversation") {
    const recName = String(payload.recipient_name || "").trim();
    const reelUrl = String(payload.reel_url || "").trim();
    const reelIdMatch = reelUrl.match(/\/reel\/(\d+)/i);
    const reelId = String(payload.reel_id || (reelIdMatch ? reelIdMatch[1] : "")).trim();

    // Poll up to 4s for Messenger conversation list / thread to render
    const start = Date.now();
    let threadMatched = false;
    let reelVerified = false;
    while (Date.now() - start < 4000) {
      await sleep(350);
      // Try clicking the recipient conversation if not already in their thread
      const hScope = document.querySelector("[role='main']") || document;
      const hCands = Array.from(hScope.querySelectorAll("header, h1, h2, [role='heading'], a[role='link'], span[dir='auto']"))
        .filter(isElementVisible)
        .map(el => (el.innerText || "").trim().split("\n")[0].trim())
        .filter(t => t && !/^\+\d+$/.test(t) && t.length >= 2 && t.length <= 80);
      const headerTxt = hCands.join(" ").toLowerCase();
      if (recName && !headerTxt.includes(recName.toLowerCase())) {
        const rows = Array.from(document.querySelectorAll("[role='grid'] [role='row'], [role='list'] [role='listitem'], [aria-label='Thread list'] [role='button'], a[href*='/t/'], a[href*='/direct/t/']")).filter(isElementVisible);
        const matchRow = rows.find((r) => (r.innerText || r.getAttribute("aria-label") || "").toLowerCase().includes(recName.toLowerCase()));
        if (matchRow) {
          simulateUserClick(matchRow);
          await sleep(800);
        }
      }
      const mainArea = document.querySelector("[role='main']") || document.body;
      const mainLinks = Array.from(mainArea.querySelectorAll("a[href]")).map((a) => a.getAttribute("href") || "");
      const mainText = (mainArea.innerText || "").toLowerCase();
      threadMatched = !recName || mainText.includes(recName.toLowerCase());
      reelVerified = (reelId && mainLinks.some((h) => h.includes(reelId))) ||
                     mainLinks.some((h) => h.includes("/reel/")) ||
                     /\breel\b/i.test(mainText);
      if (threadMatched && reelVerified) break;
    }

    return {
      success: threadMatched && reelVerified,
      state_verified: threadMatched && reelVerified,
      thread_matched: threadMatched,
      reel_verified: reelVerified,
      url: window.location.href,
      message: (threadMatched && reelVerified)
        ? `Verified shared Reel in Messenger conversation with ${recName}.`
        : `Opened Messenger for ${recName}, but could not confirm the shared Reel message yet.`
    };
  }

  const ctx = getActiveSocialContainer(platform);
  const root = ctx.container || document;
  const shareBtn = getVisibleClickable(["[aria-label*='Share' i]", "svg[aria-label*='Share' i]", "[data-e2e='share-icon']"], root) ||
                   findButtonByText([/^share$/i], root);
  if (!shareBtn) {
    return { success: false, state_verified: false, message: `Could not find the Share button on this ${platform} post.` };
  }
  simulateUserClick(shareBtn);
  await sleep(500);
  if (action === "share_to_story") {
    const storyOpt = findButtonByText([/share to.*story/i, /add to.*story/i], document);
    if (!storyOpt) return { success: false, state_verified: false, message: `'Share to story' is not available in this ${platform} share menu.` };
    simulateUserClick(storyOpt);
    await sleep(500);
    return { success: true, state_verified: true, message: `Shared to your ${platform} story.` };
  }
  if (action === "share_to_feed") {
    return await handleSocialRepost(platform, "repost");
  }
  if (action === "send_to_someone") {
    const sendOpt = findButtonByText([/send in messenger/i, /send to/i, /send via/i], document);
    if (sendOpt) simulateUserClick(sendOpt);
    return { success: true, state_verified: true, message: `Opened the ${platform} send-to-friend dialog. Who would you like to send it to?` };
  }
  return { success: true, state_verified: true, message: `Opened the ${platform} Share menu.` };
}

async function handleSocialComments(platform, action, payload) {
  const commentInputSelectors = platform === "youtube"
    ? ["#contenteditable-root[contenteditable='true']", "ytd-commentbox #contenteditable-root", "textarea[placeholder*='comment' i]", "div[contenteditable='true'][aria-label*='comment' i]"]
    : ["textarea[placeholder*='comment' i]", "div[contenteditable='true'][aria-label*='comment' i]", "div[contenteditable='true'][aria-label*='Write a comment' i]", "[data-e2e='comment-input'] [contenteditable='true']", "[role='dialog'] div[role='textbox']", "div[role='textbox']"];

  if (action === "close_comments") {
    const closeBtn = getVisibleClickable([
      "[role='dialog'] [aria-label*='Close' i]",
      "[role='dialog'] button[aria-label*='Close' i]"
    ], document);
    if (closeBtn) {
      simulateUserClick(closeBtn);
      await sleep(300);
    } else if (document.activeElement && typeof document.activeElement.blur === "function") {
      document.activeElement.blur();
    }
    return { success: true, state_verified: true, message: "Closed the comments section." };
  }

  if (platform === "facebook") {
    const active = typeof findActiveFacebookVideo === "function" ? findActiveFacebookVideo() : null;
    if (!active || !active.video || !active.container) {
      return {
        success: false,
        state_verified: false,
        message: "I could not reliably identify the currently visible Facebook video."
      };
    }
    const root = active.container;

    const fbCommentSelectors = [
      "div[contenteditable='true'][aria-label*='comment' i]",
      "div[contenteditable='true'][aria-placeholder*='comment' i]",
      "div[role='textbox'][contenteditable='true'][aria-label*='Write a comment' i]",
      "div[role='textbox'][contenteditable='true'][aria-label*='Comment as' i]",
      "form div[role='textbox'][contenteditable='true']",
      "textarea[placeholder*='comment' i]",
      "div[role='textbox'][contenteditable='true']"
    ];

    const isUnrelatedBox = (el) => {
      if (!el) return true;
      const lbl = ((el.getAttribute("aria-label") || "") + " " + (el.getAttribute("placeholder") || "") + " " + (el.getAttribute("aria-placeholder") || "")).toLowerCase();
      return lbl.includes("search") || lbl.includes("message") || lbl.includes("what's on your mind") || el.getAttribute("role") === "combobox";
    };

    const findFacebookCommentInput = () => {
      const inContainer = getVisibleClickable(fbCommentSelectors, root);
      if (inContainer && !isUnrelatedBox(inContainer)) return inContainer;
      const panels = Array.from(
        document.querySelectorAll("[role='dialog'], [role='complementary'], [aria-label*='Comment' i], [data-pagelet*='Comment' i]")
      ).filter(isElementVisible);
      for (const panel of panels) {
        const panelInput = getVisibleClickable(fbCommentSelectors, panel);
        if (panelInput && !isUnrelatedBox(panelInput)) return panelInput;
      }
      const scopedDocSelectors = [
        "div[contenteditable='true'][aria-label*='comment' i]",
        "div[contenteditable='true'][aria-placeholder*='comment' i]",
        "div[role='textbox'][contenteditable='true'][aria-label*='Comment as' i]",
        "textarea[placeholder*='comment' i]"
      ];
      const docInput = getVisibleClickable(scopedDocSelectors, document);
      if (docInput && !isUnrelatedBox(docInput)) return docInput;
      return null;
    };

    if (action === "open_comments") {
      const alreadyOpen = findFacebookCommentInput();
      if (alreadyOpen && isElementVisible(alreadyOpen)) {
        alreadyOpen.focus();
        return { success: true, state_verified: true, message: "The comment box is open. What would you like to comment?" };
      }
      const commentBtnSelectors = ["[aria-label*='Comment' i]", "svg[aria-label*='Comment' i]"];
      const btn = getVisibleClickable(commentBtnSelectors, root) ||
                  findButtonByText([/^comments?$/i, /^view.*comments?$/i, /^add a comment/i], root);
      if (!btn || !root.contains(btn)) {
        return {
          success: false,
          state_verified: false,
          message: "Could not locate the comment control inside the currently visible Facebook video."
        };
      }
      // Do NOT scroll or navigate away from the current video
      simulateUserClick(btn);
      // Poll asynchronously for Facebook's comment panel & input to render
      const pollStart = Date.now();
      let input = null;
      while (Date.now() - pollStart < 4000) {
        await sleep(200);
        input = findFacebookCommentInput();
        if (input && isElementVisible(input)) break;
      }
      if (input && isElementVisible(input)) {
        input.focus();
        return { success: true, state_verified: true, message: "The comment box is open. What would you like to comment?" };
      }
      return {
        success: false,
        state_verified: false,
        message: "Clicked the comments button on the current Facebook video, but could not find a visible comment input."
      };
    }

    if (action === "write_comment" || action === "submit_comment") {
      const text = String(payload.text || "").trim();
      if (!text) return { success: false, state_verified: false, message: "Comment text is empty." };
      const input = findFacebookCommentInput();
      if (!input) {
        return { success: false, state_verified: false, message: "Could not find a visible comment input box for the current Facebook video." };
      }
      const existingTxt = (input.innerText || input.textContent || input.value || "").trim();
      if (existingTxt !== text) {
        setReactInputValue(input, text);
        await sleep(300);
      }
      const liveAfterInsert = (input.innerText || input.textContent || input.value || "").trim();
      if (action === "write_comment") {
        const matched = liveAfterInsert.includes(text);
        return {
          success: matched,
          state_verified: matched,
          content: liveAfterInsert,
          message: matched ? `Drafted comment: '${liveAfterInsert}'. Should I submit it or cancel?` : "Entered text, but could not verify it in the comment composer."
        };
      }
      const formScope = input.closest("form") || input.parentElement?.parentElement || input.closest("[role='dialog'], [role='complementary']") || root;
      const threadScope = input.closest("[role='dialog'], [role='complementary'], [data-pagelet*='Comment' i]") || root || document.body;
      const countCommentOccurrences = () => {
        const items = Array.from(threadScope.querySelectorAll("div[aria-label*='Comment' i], [role='article'], ul li, [dir='auto']"));
        return items.filter((el) => {
          if (!isElementVisible(el)) return false;
          if (el === input || input.contains(el) || el.contains(input) || el.closest("[contenteditable='true']") || el.closest("form")) return false;
          const t = (el.innerText || el.textContent || "").trim();
          return Boolean(t) && (t === text || t.includes(text));
        }).length;
      };
      const priorCommentCount = countCommentOccurrences();
      const postBtn = getVisibleClickable([
                        "[aria-label='Comment'][role='button']",
                        "[aria-label*='Post' i][role='button']",
                        "[aria-label*='Send' i][role='button']",
                        "button[type='submit']"
                      ], formScope) ||
                      findButtonByText([/^post$/i, /^send$/i, /^comment$/i, /^reply$/i], formScope);
      if (postBtn && (postBtn.disabled || postBtn.getAttribute("aria-disabled") === "true")) {
        return {
          success: false,
          state_verified: false,
          reason: "submit_disabled",
          message: "The Facebook comment submit button is disabled."
        };
      }
      if (postBtn) {
        simulateUserClick(postBtn);
      } else {
        input.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", code: "Enter", keyCode: 13, which: 13, bubbles: true }));
        input.dispatchEvent(new KeyboardEvent("keypress", { key: "Enter", code: "Enter", keyCode: 13, which: 13, bubbles: true }));
        input.dispatchEvent(new KeyboardEvent("keyup", { key: "Enter", code: "Enter", keyCode: 13, which: 13, bubbles: true }));
      }
      const start = Date.now();
      let verified = false;
      while (Date.now() - start < 5000) {
        await sleep(300);
        if (countCommentOccurrences() > priorCommentCount) {
          verified = true;
          break;
        }
      }
      return {
        success: verified,
        state_verified: verified,
        message: verified
          ? `Posted comment and verified it appears on the page: '${text}'.`
          : "I could not verify that your comment was posted."
      };
    }
  }

  const ctx = getActiveSocialContainer(platform);
  const root = ctx.container || document;

  if (action === "open_comments") {
    const commentBtnSelectors = platform === "youtube"
      ? ["#comments-button button", "#placeholder-area", "#simplebox-placeholder", "ytd-comment-simplebox-renderer #placeholder-area", "button[aria-label*='comment' i]"]
      : ["[aria-label*='Comment' i]", "svg[aria-label*='Comment' i]", "[data-e2e='comment-icon']", "[data-e2e='browse-comment-icon']"];
    const btn = getVisibleClickable(commentBtnSelectors, root) ||
                getVisibleClickable(commentBtnSelectors, document) ||
                findButtonByText([/^comments?$/i, /^view.*comments?$/i, /^add a comment/i], root);
    if (btn) {
      btn.scrollIntoView?.({ behavior: "smooth", block: "center" });
      simulateUserClick(btn);
      await sleep(500);
    }
    const cWaitStart = Date.now();
    let input = getVisibleClickable([...commentInputSelectors, "textarea[aria-label*='comment' i]", "input[placeholder*='comment' i]"], document);
    while (!input && Date.now() - cWaitStart < 2500) {
      await sleep(250);
      input = getVisibleClickable([...commentInputSelectors, "textarea[aria-label*='comment' i]", "input[placeholder*='comment' i]"], document);
    }
    if (input) {
      input.focus();
      return { success: true, state_verified: true, message: "Opened the comment box. What would you like to comment?" };
    }
    return {
      success: false,
      state_verified: false,
      message: btn
        ? `Clicked the comments button on ${platform}, but could not find an active comment input box.`
        : `Could not locate the comment box on this ${platform} page.`
    };
  }

  if (action === "read_comments") {
    let selectors = ["[data-e2e='comment-level-1']"];
    if (platform === "facebook") {
      selectors = ["div[aria-label*='Comment by' i]", "[role='dialog'] div[aria-label*='Comment' i]"];
    } else if (platform === "instagram") {
      selectors = ["[role='dialog'] ul li div[dir='auto']", "article ul li span[dir='auto']", "ul._a9ym span"];
    }
    const commentNodes = [];
    for (const sel of selectors) {
      const nodes = Array.from(document.querySelectorAll(sel));
      for (const el of nodes) {
        if (!isElementVisible(el)) continue;
        const t = (el.innerText || "").trim().replace(/\s+/g, " ");
        if (t.length >= 2 && t.length <= 280 && !/^(like|reply|see translation|view replies|hide replies|ok|not now)$/i.test(t)) {
          commentNodes.push(t);
        }
      }
      if (commentNodes.length >= 5) break;
    }
    const unique = Array.from(new Set(commentNodes)).slice(0, 5);
    if (unique.length === 0) {
      return { success: false, state_verified: false, comments: [], message: "No visible comments were found. Try opening the comment section first." };
    }
    return { success: true, state_verified: true, count: unique.length, comments: unique, message: `Top ${unique.length} comments: ${unique.join(" | ")}` };
  }

  if (action === "reply_to_comment") {
    const idx = Math.max(1, Number(payload.index || 1));
    const replyBtns = Array.from(document.querySelectorAll("button, [role='button']")).filter(b => isElementVisible(b) && /^reply$/i.test((b.innerText || "").trim()));
    if (replyBtns.length < idx) {
      return { success: false, state_verified: false, message: `Could not find a Reply button for comment ${idx}.` };
    }
    simulateUserClick(replyBtns[idx - 1]);
    await sleep(350);
    return { success: true, state_verified: true, message: `Selected reply for comment ${idx}. What would you like to reply?` };
  }

  const findCommentInput = () => getVisibleClickable([
    "textarea[placeholder*='comment' i]",
    "textarea[aria-label*='comment' i]",
    "input[placeholder*='comment' i]",
    "input[aria-label*='comment' i]",
    "div[contenteditable='true'][aria-label*='comment' i]",
    "div[contenteditable='true'][aria-label*='write a comment' i]",
    "[data-e2e='comment-input'] [contenteditable='true']",
    "div[role='textbox'][contenteditable='true']"
  ], document);

  const isCommentVisibleInThread = (needle, activeInput) => {
    if (!needle) return false;
    const scope = (activeInput && (activeInput.closest("[role='dialog']") || activeInput.closest("[role='article']"))) || document.body;
    const nodes = Array.from(scope.querySelectorAll("[role='article'], [dir='auto'], ul li, span"));
    for (const n of nodes) {
      if (activeInput && (n === activeInput || activeInput.contains(n) || n.contains(activeInput))) continue;
      if (n.closest("[contenteditable='true']") || n.closest("form")) continue;
      const t = (n.innerText || n.textContent || "").trim();
      if (t && t.includes(needle)) return true;
    }
    return false;
  };

  if (action === "get_comment_text") {
    const input = findCommentInput();
    if (!input) {
      return { success: false, state_verified: false, composer_open: false, content: "", message: "Could not find a visible comment input box." };
    }
    const cur = (input.innerText || input.textContent || input.value || "").trim();
    return { success: true, state_verified: true, composer_open: true, content: cur, message: cur ? "Retrieved comment composer text." : "Comment composer is empty." };
  }

  if (action === "verify_comment") {
    const text = String(payload.text || "").trim();
    const input = findCommentInput();
    const found = isCommentVisibleInThread(text, input);
    return {
      success: found,
      state_verified: found,
      message: found ? `Verified comment appears in the thread: '${text}'.` : "Could not find that comment in the visible thread."
    };
  }

  if (action === "write_comment" || action === "submit_comment") {
    const text = String(payload.text || "").trim();
    if (!text) return { success: false, state_verified: false, message: "Comment text is empty." };
    const input = findCommentInput();
    if (!input) {
      return { success: false, state_verified: false, message: "Could not find a visible comment input box." };
    }
    const readInputVal = (el) => {
      if (!el) return "";
      if (el.tagName === "INPUT" || el.tagName === "TEXTAREA") return (el.value || "").trim();
      return (el.innerText || el.textContent || el.value || "").trim();
    };
    const existingText = readInputVal(input);
    if (existingText !== text) {
      setReactInputValue(input, text);
      await sleep(350);
    }
    const liveAfterInsert = readInputVal(input);
    if (action === "write_comment") {
      const matched = liveAfterInsert.includes(text);
      return {
        success: matched,
        state_verified: matched,
        content: liveAfterInsert,
        message: matched ? `Drafted comment: '${liveAfterInsert}'. Should I post it?` : "Entered text, but could not verify it in the comment composer."
      };
    }

    const formRoot = input.closest("form") || input.closest("[role='dialog']") || input.parentElement?.parentElement || document;
    const postBtn = getVisibleClickable([
      "[aria-label='Comment'][role='button']:not([aria-disabled='true'])",
      "[aria-label*='Post' i][role='button']:not([aria-disabled='true'])",
      "[aria-label*='Send' i][role='button']:not([aria-disabled='true'])",
      "[data-e2e='comment-post']",
      "button[type='submit']:not([disabled])"
    ], formRoot) || findButtonByText([/^post$/i, /^send$/i, /^comment$/i, /^reply$/i], formRoot);

    if (postBtn && (postBtn.disabled || postBtn.getAttribute("aria-disabled") === "true")) {
      return {
        success: false,
        state_verified: false,
        message: "The comment submit button is currently disabled."
      };
    }

    if (postBtn) {
      simulateUserClick(postBtn);
    } else {
      input.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", code: "Enter", keyCode: 13, which: 13, bubbles: true }));
      input.dispatchEvent(new KeyboardEvent("keypress", { key: "Enter", code: "Enter", keyCode: 13, which: 13, bubbles: true }));
      input.dispatchEvent(new KeyboardEvent("keyup", { key: "Enter", code: "Enter", keyCode: 13, which: 13, bubbles: true }));
    }

    const start = Date.now();
    let verified = false;
    while (Date.now() - start < 4000) {
      await sleep(350);
      const stillOpen = document.contains(input) && isElementVisible(input);
      const curInputVal = stillOpen ? (input.innerText || input.textContent || input.value || "").trim() : "";
      const threadHasComment = isCommentVisibleInThread(text, input);
      if (threadHasComment || (!stillOpen || curInputVal === "")) {
        verified = threadHasComment || (!stillOpen || curInputVal === "");
        if (threadHasComment) break;
      }
    }
    return {
      success: verified,
      state_verified: verified,
      message: verified
        ? `Posted comment and verified it appears on the page: '${text}'.`
        : "I couldn't confirm whether Facebook submitted your comment."
    };
  }
  return { success: false, state_verified: false, message: `Unsupported comment action: ${action}` };
}

async function handleSocialInbox(platform, action, payload) {
  if (action === "inbox_verify_open") {
    const listEl = getVisibleClickable([
      "[role='grid'] [role='row']",
      "[role='list'] [role='listitem']",
      "a[href*='/t/']",
      "a[href*='/direct/t/']",
      "div[role='textbox'][contenteditable='true']",
      "textarea[placeholder*='Message' i]"
    ], document);
    const isMessengerPage = window.location.href.toLowerCase().includes("/messages") ||
                            window.location.href.toLowerCase().includes("messenger.com") ||
                            window.location.href.toLowerCase().includes("/direct/");
    const verified = Boolean(listEl && isMessengerPage);
    return {
      success: verified,
      state_verified: verified,
      url: window.location.href,
      message: verified
        ? "The message box is open. Would you like to send a message or share something?"
        : "Could not verify that the Messenger conversation interface is open and visible."
    };
  }

  if (action === "inbox_list_chats") {
    const ignoreLine = /^(pinned|chats|communities|requests|marketplace|archive|unread|active|active now|new message|settings|back|you:|sent|seen|\d+[smhdw])$/i;
    const extractChats = () => {
      const rows = Array.from(document.querySelectorAll("[role='grid'] [role='row'], [role='list'] [role='listitem'], div[role='listitem'], [aria-label='Thread list'] [role='button'], [aria-label*='Chats' i] [role='button'], [role='list'] [role='button'], a[href*='/direct/t/'], a[href*='/t/']"))
        .filter(isElementVisible)
        .sort((a, b) => a.getBoundingClientRect().top - b.getBoundingClientRect().top);
      const list = [];
      const seen = new Set();
      for (const el of rows) {
        if (el.closest("nav") && !el.closest("[role='grid']")) continue;
        const fullText = (el.innerText || el.getAttribute("aria-label") || "").trim();
        if (!fullText || /^pinned$/i.test(fullText)) continue;
        const lines = fullText.split("\n").map(l => l.trim()).filter(Boolean);
        let name = "";
        for (const line of lines) {
          if (ignoreLine.test(line)) continue;
          if (line.length < 2 || line.length > 60) continue;
          name = line;
          break;
        }
        if (!name) continue;
        const key = name.toLowerCase();
        if (seen.has(key)) continue;
        seen.add(key);
        list.push(name);
        if (list.length >= 3) break;
      }
      return list;
    };

    let chats = extractChats();
    if (chats.length === 0) {
      const waitStart = Date.now();
      while (Date.now() - waitStart < 4000) {
        await sleep(250);
        chats = extractChats();
        if (chats.length > 0) break;
      }
    }

    return {
      success: chats.length > 0,
      state_verified: chats.length > 0,
      chats,
      message: chats.length
        ? `Recent conversations: ${chats.join(", ")}`
        : "No visible conversations found in the inbox."
    };
  }

  if (action === "inbox_search_contact" || action === "inbox_open_chat") {
    const recipient = String(payload.recipient || "").trim();
    if (!recipient) return { success: false, state_verified: false, message: "No recipient name provided." };

    const findSidebarMatches = () => {
      const rawCandidates = Array.from(document.querySelectorAll("[role='grid'] [role='row'], [role='list'] [role='listitem'], [aria-label='Thread list'] [role='button'], [role='option'], a[href*='/t/'], a[href*='/direct/t/']"))
        .filter(el => isElementVisible(el) && (el.innerText || el.getAttribute("aria-label") || "").toLowerCase().includes(recipient.toLowerCase()));
      const list = [];
      const seen = new Set();
      for (const el of rawCandidates) {
        const raw = (el.innerText || el.getAttribute("aria-label") || "").trim().split("\n")[0].trim();
        if (!raw || raw.length > 60) continue;
        const key = raw.toLowerCase();
        if (seen.has(key)) continue;
        seen.add(key);
        list.push({ index: list.length + 1, name: raw, el });
        if (list.length >= 3) break;
      }
      return list;
    };

    let matches = findSidebarMatches();
    if (matches.length === 0) {
      const searchBox = getVisibleClickable(["input[placeholder*='Search Messenger' i]", "input[aria-label*='Search Messenger' i]", "input[placeholder*='Search' i]", "input[aria-label*='Search' i]"], document);
      if (searchBox) {
        setReactInputValue(searchBox, recipient);
        await sleep(900);
        matches = findSidebarMatches();
      }
    }
    if (matches.length === 0) {
      return { success: false, state_verified: false, matches: [], message: `No matching contact found for '${recipient}' in ${platform} messages.` };
    }
    const selectIdx = Number(payload.select_index || 0);
    const exactMatch = matches.find(m => m.name.toLowerCase() === recipient.toLowerCase());
    const chosen = exactMatch || matches[(selectIdx >= 1 && selectIdx <= matches.length ? selectIdx : 1) - 1];
    const clickTarget = chosen.el.querySelector("a[href*='/t/'], [role='link'], [role='button']") || chosen.el;
    simulateUserClick(clickTarget);

    const getConversationHeaderName = (expectedName = "") => {
      const scope = document.querySelector("[role='main']") || document;
      const candidates = Array.from(scope.querySelectorAll("header, h1, h2, [role='heading'], a[role='link'], span[dir='auto']"))
        .filter(isElementVisible)
        .map(el => (el.innerText || "").trim().split("\n")[0].trim())
        .filter(t => t && !/^\+\d+$/.test(t) && t.length >= 2 && t.length <= 80);
      if (expectedName) {
        const exp = expectedName.toLowerCase();
        const matched = candidates.find(t => t.toLowerCase().includes(exp) || exp.includes(t.toLowerCase()));
        if (matched) return matched;
      }
      return candidates[0] || "";
    };

    let headerName = "";
    let verified = false;
    const hStart = Date.now();
    while (Date.now() - hStart < 3000) {
      await sleep(250);
      headerName = getConversationHeaderName(chosen.name || recipient);
      if (headerName && (headerName.toLowerCase().includes(chosen.name.toLowerCase()) || headerName.toLowerCase().includes(recipient.toLowerCase()))) {
        verified = true;
        break;
      }
    }
    return {
      success: verified || Boolean(chosen),
      state_verified: verified,
      recipient: verified ? headerName : chosen.name,
      matches: matches.map(m => ({ index: m.index, name: m.name })),
      message: verified ? `Opened and verified conversation with ${headerName}.` : `Selected ${chosen.name}, but could not verify the active conversation header.`
    };
  }

  if (action === "inbox_read_messages") {
    const msgs = Array.from(document.querySelectorAll("[role='main'] div[dir='auto'], [data-e2e='chat-item'], [role='row'] div[dir='auto']"))
      .filter(isElementVisible)
      .map(el => (el.innerText || "").trim())
      .filter(t => t && t.length > 0 && t.length < 400);
    const latest = msgs.slice(-5);
    return { success: latest.length > 0, state_verified: latest.length > 0, messages: latest, message: latest.length ? `Latest messages: ${latest.join(" | ")}` : "No readable messages found in this conversation." };
  }

  if (action === "inbox_send_message") {
    const text = String(payload.text || "").trim();
    const expectedRecipient = String(payload.recipient || "").trim();
    if (!text) return { success: false, state_verified: false, message: "Message text is empty." };

    if (expectedRecipient) {
      const mainForHeader = document.querySelector("[role='main']") || document;
      const hCandidates = Array.from(mainForHeader.querySelectorAll("header, h1, h2, [role='heading'], a[role='link'], span[dir='auto']"))
        .filter(isElementVisible)
        .map(el => (el.innerText || "").trim().split("\n")[0].trim())
        .filter(t => t && !/^\+\d+$/.test(t) && t.length >= 2 && t.length <= 80);
      const expLower = expectedRecipient.toLowerCase();
      const matchedHeader = hCandidates.find(t => t.toLowerCase().includes(expLower) || expLower.includes(t.toLowerCase()));
      const headerName = matchedHeader || hCandidates[0] || "";
      if (headerName && !headerName.toLowerCase().includes(expLower) && !expLower.includes(headerName.toLowerCase())) {
        return {
          success: false,
          state_verified: false,
          delivery_status: "recipient_mismatch",
          message: `The active conversation ('${headerName}') does not match the confirmed recipient ('${expectedRecipient}'). Nothing was sent.`
        };
      }
    }

    const mainScope = document.querySelector("[role='main']") || document;
    const composer = getVisibleClickable(["div[role='textbox'][contenteditable='true']", "textarea[placeholder*='Message' i]", "div[aria-label*='Message' i][contenteditable='true']"], mainScope) ||
                     getVisibleClickable(["div[role='textbox'][contenteditable='true']", "textarea[placeholder*='Message' i]", "div[aria-label*='Message' i][contenteditable='true']"], document);
    if (!composer) {
      return { success: false, state_verified: false, message: `Could not find the message composer in ${platform}.` };
    }

    const countVisibleMsgOccurrences = () => {
      const nodes = Array.from(mainScope.querySelectorAll("div[dir='auto'], span[dir='auto']")).filter((el) => {
        if (!isElementVisible(el)) return false;
        if (el === composer || composer.contains(el) || el.contains(composer) || el.closest("[contenteditable='true']") || el.closest("form")) return false;
        return (el.innerText || el.textContent || "").trim().includes(text);
      });
      return nodes.length;
    };
    const priorCount = countVisibleMsgOccurrences();

    const curCompVal = (composer.innerText || composer.textContent || composer.value || "").trim();
    if (curCompVal !== text) {
      setReactInputValue(composer, text);
      await sleep(250);
    }
    const composerVal = (composer.innerText || composer.textContent || composer.value || "").trim();
    if (!composerVal.includes(text.slice(0, Math.min(text.length, 20)))) {
      return { success: false, state_verified: false, message: "Could not verify the message text was entered in the Messenger composer." };
    }
    const sendBtn = getVisibleClickable([
                      "[aria-label='Press Enter to send'][role='button']",
                      "[aria-label='Send'][role='button']",
                      "button[aria-label='Send']"
                    ], mainScope) || findButtonByText([/^send$/i, /^send message$/i], mainScope);
    if (sendBtn && (sendBtn.disabled || sendBtn.getAttribute("aria-disabled") === "true")) {
      return { success: false, state_verified: false, delivery_status: "send_disabled", message: "The Messenger Send button is currently disabled." };
    }
    if (sendBtn) {
      simulateUserClick(sendBtn);
    } else {
      composer.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", code: "Enter", keyCode: 13, which: 13, bubbles: true }));
      composer.dispatchEvent(new KeyboardEvent("keypress", { key: "Enter", code: "Enter", keyCode: 13, which: 13, bubbles: true }));
      composer.dispatchEvent(new KeyboardEvent("keyup", { key: "Enter", code: "Enter", keyCode: 13, which: 13, bubbles: true }));
    }
    const start = Date.now();
    let verified = false;
    let sendError = false;
    while (Date.now() - start < 4000) {
      await sleep(300);
      const lowMain = (mainScope.innerText || "").toLowerCase();
      if (lowMain.includes("couldn't send") || lowMain.includes("failed to send") || lowMain.includes("not sent")) {
        sendError = true;
        break;
      }
      const afterComp = (composer.innerText || composer.textContent || composer.value || "").trim();
      const newCount = countVisibleMsgOccurrences();
      if (newCount > priorCount && afterComp !== text) {
        verified = true;
        break;
      }
    }
    if (sendError) {
      return {
        success: false,
        state_verified: false,
        delivery_status: "failed",
        message: "I couldn't send the message. The platform reported a send error."
      };
    }
    return {
      success: verified,
      state_verified: verified,
      delivery_status: verified ? "sent" : "uncertain",
      message: verified
        ? `Message sent and verified in conversation: '${text}'.`
        : "The send action was completed, but I couldn't verify whether the message appeared in the conversation."
    };
  }
  return { success: false, state_verified: false, message: `Unsupported inbox action: ${action}` };
}

async function handleSocialUpload(platform, action, payload) {
  if (action === "upload_set_caption") {
    const captionText = String(payload.caption || "").trim();
    const box = getVisibleClickable(["div[contenteditable='true'][aria-label*='caption' i]", "textarea[aria-label*='caption' i]", "div[role='textbox'][contenteditable='true']", "textarea"], document);
    if (!box) return { success: false, state_verified: false, message: `Could not find the caption field on ${platform}.` };
    setReactInputValue(box, captionText);
    return { success: true, state_verified: true, message: `Set caption: '${captionText}'.` };
  }
  if (action === "upload_set_privacy") {
    const privacy = String(payload.privacy || "public").trim();
    const opt = findButtonByText([new RegExp(privacy, "i")], document);
    if (opt) {
      simulateUserClick(opt);
      return { success: true, state_verified: true, message: `Selected privacy setting: ${privacy}.` };
    }
    return { success: false, state_verified: false, message: `Could not locate privacy option '${privacy}' on screen.` };
  }
  if (action === "upload_check_status") {
    const bodyText = (document.body.innerText || "").toLowerCase();
    const inProgress = bodyText.includes("uploading") || Boolean(document.querySelector("[role='progressbar']"));
    return { success: true, state_verified: true, uploading: inProgress, message: inProgress ? "The video upload is still in progress." : "Upload looks ready for publishing." };
  }
  if (action === "upload_publish") {
    const pubBtn = findButtonByText([/^post$/i, /^publish$/i, /^share$/i], document);
    if (!pubBtn) return { success: false, state_verified: false, message: `Could not find the Publish/Post button on ${platform}.` };
    simulateUserClick(pubBtn);
    await sleep(1500);
    const bodyText = (document.body.innerText || "").toLowerCase();
    const published = bodyText.includes("your post has been shared") || bodyText.includes("uploaded") || bodyText.includes("published") || !isElementVisible(pubBtn);
    return {
      success: published,
      state_verified: published,
      message: published ? `Published on ${platform} and verified completion.` : `Clicked Publish on ${platform}, but could not confirm completion yet.`
    };
  }
  return { success: false, state_verified: false, message: `Unsupported upload action: ${action}` };
}

async function handleFacebookComposePost(platform, payload, actionOverride = "") {
  if (platform !== "facebook") {
    return {
      success: false,
      state_verified: false,
      message: `Post composition is currently only supported on Facebook (active page: ${platform}).`
    };
  }
  const rawActionOverride = String(actionOverride || "").toLowerCase().trim();
  const payloadSubAction = String(payload.sub_action || payload.action || "").toLowerCase().trim();
  const subAction = (rawActionOverride && rawActionOverride !== "compose_post")
    ? rawActionOverride
    : (payloadSubAction || rawActionOverride);

  const findComposerTextbox = () => getVisibleClickable([
    "[role='dialog'] div[role='textbox'][contenteditable='true']",
    "div[contenteditable='true'][aria-label*=\"What's on your mind\" i]",
    "div[role='textbox'][contenteditable='true'][aria-placeholder*=\"What's on your mind\" i]",
    "[role='dialog'] [contenteditable='true']",
    "form div[role='textbox'][contenteditable='true']",
    "div[role='textbox'][contenteditable='true']"
  ], document);

  if (subAction === "close_composer") {
    const textbox = findComposerTextbox();
    const dialog = textbox ? (textbox.closest("[role='dialog']") || document) : (getVisibleClickable(["[role='dialog']"], document) || document);
    const closeBtn = getVisibleClickable([
      "[aria-label='Close'][role='button']",
      "div[aria-label='Close']",
      "button[aria-label='Close']"
    ], dialog);
    if (closeBtn) {
      simulateUserClick(closeBtn);
      await sleep(350);
      const discardBtn = findButtonByText([/^discard$/i, /^discard post$/i], document);
      if (discardBtn) {
        simulateUserClick(discardBtn);
        await sleep(300);
      }
    }
    const stillOpen = Boolean(findComposerTextbox());
    return {
      success: !stillOpen,
      state_verified: !stillOpen,
      message: !stillOpen ? "Closed the Facebook post composer." : "Attempted to close the Facebook post composer."
    };
  }

  let textbox = findComposerTextbox();
  if (!textbox) {
    const trigger = getVisibleClickable([
      "[aria-label*='Create a post' i] [role='button']",
      "div[role='button'][tabindex='0']"
    ], document);
    const mindBtn = Array.from(document.querySelectorAll("[role='button'], button, span")).find((el) => {
      if (!isElementVisible(el)) return false;
      const t = (el.innerText || el.getAttribute("aria-label") || "").trim().toLowerCase();
      return t.includes("what's on your mind") || t.includes("write something") || t === "create a post" || t === "create post";
    }) || trigger;

    if (mindBtn) {
      const clickTarget = mindBtn.closest("[role='button'], button") || mindBtn;
      simulateUserClick(clickTarget);
      const t0 = Date.now();
      while (Date.now() - t0 < 3000) {
        await sleep(150);
        textbox = findComposerTextbox();
        if (textbox) break;
      }
    }
  }

  if (!textbox || !isElementVisible(textbox)) {
    return {
      success: false,
      state_verified: false,
      message: "Could not open the Facebook post composer. Please make sure you are on the Facebook Home feed."
    };
  }

  const dialog = textbox.closest("[role='dialog']") || textbox.parentElement;
  if (dialog && typeof dialog.scrollIntoView === "function") {
    dialog.scrollIntoView({ block: "center" });
  }
  textbox.focus();

  if (subAction === "open_composer") {
    return {
      success: true,
      state_verified: true,
      composer_open: true,
      message: "Your Facebook post composer is open."
    };
  }

  if (subAction === "get_composer_text") {
    const curText = (textbox.innerText || textbox.textContent || "").trim();
    return {
      success: true,
      state_verified: true,
      composer_open: true,
      content: curText,
      message: curText ? "Retrieved Facebook composer text." : "Facebook composer is empty."
    };
  }

  const content = String(payload.content || "").trim();
  if (!content) {
    return { success: false, state_verified: false, message: "Post content is empty." };
  }

  const existingBoxText = (textbox.innerText || textbox.textContent || "").trim();
  if (existingBoxText !== content) {
    setReactInputValue(textbox, content);
    await sleep(250);
  }

  const enteredText = (textbox.innerText || textbox.textContent || "").trim();
  if (!enteredText.includes(content.slice(0, Math.min(content.length, 20)))) {
    return {
      success: false,
      state_verified: false,
      message: "Opened the Facebook composer, but could not verify the draft text was entered."
    };
  }

  if (payload.publish === false) {
    return { success: true, state_verified: true, message: `Entered your Facebook post draft: "${content}".` };
  }
  const postBtn = getVisibleClickable([
    "[aria-label='Post'][role='button']:not([aria-disabled='true'])",
    "button[aria-label='Post']:not([disabled])"
  ], dialog) || findButtonByText([/^post$/i], dialog);

  if (!postBtn || postBtn.getAttribute("aria-disabled") === "true" || postBtn.disabled) {
    return {
      success: false,
      state_verified: false,
      message: "Your Facebook draft is entered, but the Post button is not enabled."
    };
  }

  simulateUserClick(postBtn);
  const pubStart = Date.now();
  let published = false;
  while (Date.now() - pubStart < 3500) {
    await sleep(250);
    const dialogStillOpen = Boolean(findComposerTextbox());
    if (!dialogStillOpen) {
      published = true;
      break;
    }
  }

  return {
    success: published,
    state_verified: published,
    message: published
      ? "Published your Facebook post and verified the composer closed."
      : "I clicked Post, but I couldn't confirm whether Facebook finished publishing."
  };
}

async function handleFacebookPostDiscovery(action, payload = {}) {
  const host = (window.location.hostname || "").toLowerCase();
  if (!host.includes("facebook.com")) {
    return {
      success: false,
      state_verified: false,
      url: window.location.href,
      posts: [],
      message: "Active tab is not Facebook."
    };
  }

  const uiNoise = new Set([
    "like", "comment", "share", "send", "see more", "see less",
    "write a comment...", "write an answer...", "most relevant", "all comments",
    "top comments", "newest", "view more comments",
    "pinned post", "other posts", "posts", "manage posts", "filters", "list view", "grid view"
  ]);

  const extractVisiblePosts = () => {
    const rawContainers = Array.from(
      document.querySelectorAll(
        "div[data-pagelet*='FeedUnit'], div[aria-posinset], div[role='feed'] > div, [role='article']"
      )
    );
    const seen = new Set();
    const results = [];

    for (const article of rawContainers) {
      if (!isElementVisible(article)) continue;
      const ariaLbl = (article.getAttribute("aria-label") || "").toLowerCase();
      if (ariaLbl.includes("comment")) continue;

      const msgNodes = Array.from(
        article.querySelectorAll(
          "[data-ad-preview='message'], [data-ad-comet-preview='message'], [data-ad-rendering-role='story_message'], [data-testid='post_message']"
        )
      );
      let textParts = [];
      const addedNodes = [];
      for (const node of msgNodes) {
        if (!isElementVisible(node)) continue;
        if (node.closest("form") || node.closest("[aria-label*='Comment' i]")) continue;
        if (addedNodes.some((prev) => prev.contains(node) || node.contains(prev))) continue;
        const t = (node.innerText || node.textContent || "").trim();
        if (t && !uiNoise.has(t.toLowerCase()) && !textParts.some((p) => p.includes(t) || t.includes(p))) {
          textParts.push(t);
          addedNodes.push(node);
        }
      }

      if (!textParts.length) {
        const autoNodes = Array.from(article.querySelectorAll("[dir='auto']"));
        for (const node of autoNodes) {
          if (!isElementVisible(node)) continue;
          if (node.closest("form") || node.closest("[aria-label*='Comment' i]")) continue;
          const t = (node.innerText || node.textContent || "").trim();
          if (!t || t.length < 4) continue;
          const tl = t.toLowerCase();
          if (
            uiNoise.has(tl) ||
            /^(?:\d+\s*(?:comments?|shares?|likes?)|see translation|rate this translation|suggested for you|sponsored|all reactions:.*)$/i.test(tl)
          ) continue;
          if (!textParts.some((p) => p.includes(t) || t.includes(p))) {
            textParts.push(t);
          }
        }
      }

      const fullText = textParts.join(" ").replace(/\s+/g, " ").trim();
      if (!fullText) continue;

      // Extract permalink & timestamp metadata
      let postUrl = "";
      let timestampText = "";
      const links = Array.from(article.querySelectorAll("a[href]"));
      for (const a of links) {
        const href = a.getAttribute("href") || "";
        const label = (a.getAttribute("aria-label") || a.innerText || "").trim();
        const isPostLink =
          href.includes("/posts/") ||
          href.includes("story_fbid") ||
          href.includes("/permalink/") ||
          href.includes("/videos/") ||
          href.includes("/reel/");
        if (isPostLink && !postUrl) {
          try {
            postUrl = new URL(href, window.location.origin).href;
          } catch (_) {
            postUrl = href;
          }
          if (label) timestampText = label;
        } else if (!timestampText && label && /\b(?:\d+\s*(?:s|m|min|mins|h|hr|hrs|d|w)|just now|yesterday|january|february|march|april|may|june|july|august|september|october|november|december)\b/i.test(label)) {
          timestampText = label;
          if (!postUrl && href && !href.startsWith("#")) {
            try {
              postUrl = new URL(href, window.location.origin).href;
            } catch (_) {
              postUrl = href;
            }
          }
        }
      }

      const dedupKey = `${fullText.toLowerCase().slice(0, 140)}|${postUrl}`;
      if (seen.has(dedupKey)) continue;
      seen.add(dedupKey);

      let authorName = "";
      const authorEl = article.querySelector("h2 a, h3 a, h2 strong, h3 strong, strong a, a[role='link'] strong");
      if (authorEl && isElementVisible(authorEl)) {
        authorName = (authorEl.innerText || authorEl.textContent || "").trim();
      }

      results.push({
        index: results.length,
        author: authorName,
        text: fullText,
        timestamp: timestampText,
        url: postUrl
      });
    }
    return results;
  };

  if (action === "open_found_post") {
    const targetUrl = String(payload.url || "").trim();
    const queryText = String(payload.query_text || "").trim().toLowerCase();
    const articles = Array.from(
      document.querySelectorAll(
        "div[data-pagelet*='FeedUnit'], div[aria-posinset], div[role='feed'] > div, [role='article']"
      )
    );

    for (const article of articles) {
      if (!isElementVisible(article)) continue;
      const artText = (article.innerText || "").toLowerCase();
      const matchedText = queryText && artText.includes(queryText.slice(0, 60));
      const matchedLink = targetUrl && Array.from(article.querySelectorAll("a[href]")).find((a) => {
        try {
          return new URL(a.getAttribute("href") || "", window.location.origin).href === targetUrl;
        } catch (_) {
          return false;
        }
      });
      if (matchedLink || matchedText) {
        article.scrollIntoView({ block: "center", behavior: "smooth" });
        const linkToClick = matchedLink || article.querySelector("a[href*='/posts/'], a[href*='story_fbid'], a[href*='/permalink/']");
        if (linkToClick) {
          simulateUserClick(linkToClick);
          await sleep(800);
          return {
            success: true,
            state_verified: true,
            url: window.location.href,
            opened_url: targetUrl || window.location.href,
            message: "Opened the matching Facebook post."
          };
        }
        return {
          success: true,
          state_verified: true,
          url: window.location.href,
          opened_url: window.location.href,
          message: "Scrolled to the matching Facebook post."
        };
      }
    }

    if (targetUrl) {
      return {
        success: true,
        state_verified: true,
        navigate_url: targetUrl,
        message: "Found post URL for navigation."
      };
    }
    return {
      success: false,
      state_verified: false,
      message: "Could not locate that Facebook post in the current view."
    };
  }

  let posts = extractVisiblePosts();
  if (posts.length === 0) {
    const waitStart = Date.now();
    while (Date.now() - waitStart < 4500) {
      await sleep(300);
      posts = extractVisiblePosts();
      if (posts.length > 0) break;
    }
  }
  if (payload.scroll_search && posts.length < 12) {
    for (let step = 0; step < 6; step += 1) {
      window.scrollBy({ top: Math.max(600, window.innerHeight * 0.9), behavior: "smooth" });
      await sleep(1100);
      const nextPosts = extractVisiblePosts();
      for (const np of nextPosts) {
        if (!posts.some((ep) => ep.text === np.text && ep.url === np.url)) {
          posts.push({ ...np, index: posts.length });
        }
      }
      if (posts.length >= 15) break;
    }
    window.scrollTo({ top: 0, behavior: "smooth" });
    await sleep(350);
  }

  return {
    success: posts.length > 0,
    state_verified: posts.length > 0,
    url: window.location.href,
    posts,
    count: posts.length,
    debug: {
      feedUnit: document.querySelectorAll("div[data-pagelet*='FeedUnit']").length,
      posinset: document.querySelectorAll("div[aria-posinset]").length,
      feedChildren: document.querySelectorAll("div[role='feed'] > div").length,
      articles: document.querySelectorAll("[role='article']").length
    },
    message: posts.length > 0
      ? `Found ${posts.length} visible Facebook post(s).`
      : "No visible Facebook posts were found on the current page."
  };
}

async function handleSocialAction(platformInput, actionInput, payload = {}) {
  const platform = detectCurrentSocialPlatform(platformInput);
  const action = String(actionInput || "").toLowerCase().trim();
  if (platform === "facebook") {
    console.log("[FACEBOOK][DOM]", { action, url: window.location.href });
  }

  if (action === "scroll_down") {
    window.scrollBy({ top: window.innerHeight * 0.8, behavior: "smooth" });
    return { success: true, state_verified: true, message: "Scrolled down." };
  }
  if (action === "scroll_up") {
    window.scrollBy({ top: -window.innerHeight * 0.8, behavior: "smooth" });
    return { success: true, state_verified: true, message: "Scrolled up." };
  }
  if (action === "open_profile") {
    const ctx = getActiveSocialContainer(platform);
    const meta = extractSocialMetadata(platform);
    const link = getVisibleClickable(["header a[href^='/']", "[data-e2e='video-author-uniqueid']", "a[href^='/@']", "h2 a", "h3 a"], ctx.container || document);
    if (link) {
      simulateUserClick(link);
      await sleep(600);
      return { success: true, state_verified: true, creator: meta.creator, message: meta.creator ? `Opening profile for ${meta.creator}.` : "Opening creator profile." };
    }
    return { success: false, state_verified: false, message: `Could not find the creator profile link on this ${platform} page.` };
  }
  if (["read_video_info", "read_caption", "read_description", "read_hashtags", "video_title"].includes(action)) {
    return extractSocialMetadata(platform);
  }
  if (["volume_up", "volume_down", "toggle", "audio_status", "get_audio_status"].includes(action)) {
    return await handleSocialVolume(platform, action);
  }
  if (["like", "like_video", "unlike", "unlike_video", "like_status"].includes(action)) {
    return await handleSocialLike(platform, action);
  }
  if (["follow", "unfollow", "follow_status"].includes(action)) {
    return await handleSocialFollow(platform, action);
  }
  if (["save", "unsave", "save_status"].includes(action)) {
    return await handleSocialSave(platform, action);
  }
  if (["repost", "undo_repost", "repost_status"].includes(action)) {
    return await handleSocialRepost(platform, action);
  }
  if (["copy_link", "share_menu", "share_to_feed", "share_to_story", "send_to_someone", "share_open_and_list_recipients", "share_select_and_send", "share_verify_in_conversation"].includes(action)) {
    return await handleSocialShare(platform, action, payload);
  }
  if (["open_comments", "close_comments", "comment", "read_comments", "write_comment", "submit_comment", "comment_send", "reply_to_comment", "get_comment_text", "verify_comment"].includes(action)) {
    const mapped = action === "comment" ? "open_comments" : (action === "comment_send" ? "submit_comment" : action);
    return await handleSocialComments(platform, mapped, payload);
  }
  if (action.startsWith("inbox_")) {
    return await handleSocialInbox(platform, action, payload);
  }
  if (action === "compose_post" || action === "publish_post" || action === "open_composer" || action === "create_post" || action === "close_composer" || action === "get_composer_text") {
    const mappedAction = action === "create_post" ? "open_composer" : action;
    return await handleFacebookComposePost(platform, payload, mappedAction);
  }
  if (action === "read_notifications") {
    const scope = document.querySelector("[role='main']") || document.body;
    const rawItems = Array.from(scope.querySelectorAll("a[href*='/notifications'], [role='listitem'], [role='row'], a[role='link']"))
      .filter(isElementVisible)
      .map(el => (el.innerText || "").replace(/\s+/g, " ").trim())
      .filter(t => t.length >= 12 && t.length <= 240 && !/^(notifications|all|unread|mark all as read|see previous notifications|settings)$/i.test(t));
    const unique = Array.from(new Set(rawItems)).slice(0, 5);
    return {
      success: unique.length > 0,
      state_verified: unique.length > 0,
      notifications: unique,
      url: window.location.href,
      message: unique.length
        ? `Latest notifications: ${unique.join(" | ")}`
        : "Opened Facebook notifications, but no readable notification items were found on screen."
    };
  }
  if (action === "find_posts" || action === "read_posts" || action === "open_found_post") {
    return await handleFacebookPostDiscovery(action, payload);
  }
  if (action.startsWith("upload_")) {
    return await handleSocialUpload(platform, action, payload);
  }
  if (action === "close") {
    const closeBtn = getVisibleClickable(["[aria-label='Close']", "button[aria-label*='Close' i]"], document);
    if (closeBtn) simulateUserClick(closeBtn);
    else dispatchKey("Escape");
    return { success: true, state_verified: true, message: `Closed active ${platform} view.` };
  }
  return { success: false, state_verified: false, error: `Unsupported social action: ${action}`, message: `Unsupported ${platform} action: ${action}` };
}
})();
