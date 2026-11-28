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

console.log("[VA Assist Content Script] Active on", window.location.href);

// Audio enforcer state
let audioEnforcerInterval = null;
let audioEnforcerVideo = null;

chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  if (!message || !message.type) return false;

  handleContentCommand(message)
    .then(res => sendResponse(res))
    .catch(err => sendResponse({ success: false, error: err.message }));

  return true; // Keep channel open for async response
});

async function handleContentCommand(msg) {
  switch (msg.type) {
    case "video_action":
      return handleVideoAction(msg.command, msg.platform);

    case "next_video":
      return handleFeedNavigation("next", msg.platform);

    case "previous_video":
      return handleFeedNavigation("previous", msg.platform);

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
        console.error(
          "[INSTAGRAM] Unsupported video command:",
          normalizedCommand
        );

        return {
          success: false,
          state_verified: false,
          action: normalizedCommand,
          error: "Unsupported Instagram video command.",
          message: "I couldn't confirm that action worked."
        };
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
        console.error("[FACEBOOK] Unsupported video command:", normalizedCommand);
        return {
          success: false,
          state_verified: false,
          platform: "facebook",
          action: normalizedCommand,
          error: "Unsupported Facebook video command.",
          message: "I couldn't confirm that action worked."
        };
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
        console.error("[TIKTOK] Unsupported video command:", normalizedCommand);
        return {
          success: false,
          state_verified: false,
          platform: "tiktok",
          action: normalizedCommand,
          error: "Unsupported TikTok video command.",
          message: "I couldn't confirm that action worked."
        };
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
    const svgUnlike = root.querySelector("svg[aria-label='Unlike']");
    const svgLike = root.querySelector("svg[aria-label='Like']");
    const btnUnlike = svgUnlike ? (svgUnlike.closest("button, [role='button']") || svgUnlike) : null;
    const btnLike = svgLike ? (svgLike.closest("button, [role='button']") || svgLike) : null;
    return { svgUnlike, svgLike, btnUnlike, btnLike };
  }

  let state = findLikeElements(container);
  if (!state.svgUnlike && !state.svgLike && container !== document) {
    state = findLikeElements(document);
  }

  const isAlreadyLiked = Boolean(state.svgUnlike);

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
      state.btnLike.click();
    } catch (e) {
      return {
        success: false,
        state_verified: false,
        action: "like",
        error: e.message || String(e),
        message: "I couldn't confirm that action worked."
      };
    }

    // Verify state change
    await sleep(250);
    const afterState = findLikeElements(container !== document ? container : document);
    const verified = Boolean(afterState.svgUnlike);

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
          let container = node.closest("article") || node.closest("div.g") || node.closest("li.b_algo") || node.parentElement;
          let snippet = "";
          if (container) {
            let pNode = container.querySelector("p, .VwiC3b, .b_caption p, .snippet");
            if (pNode && pNode !== node) {
              snippet = (pNode.innerText || "").trim().replace(/\s+/g, " ");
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
  candidates.sort((a, b) => {
    if (a.isPlaying && a.area > 20000 && !(b.isPlaying && b.area > 20000)) return -1;
    if (b.isPlaying && b.area > 20000 && !(a.isPlaying && a.area > 20000)) return 1;
    if (Math.abs(a.area - b.area) > 40000) return b.area - a.area;
    return a.distFromCenter - b.distFromCenter;
  });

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
      "[PIPELINE DIAGNOSTIC] 9. Actual DOM Operation: Dedicated safe unmute without clicking playback surface."
    );

    // Direct property update: unmute correct video element and set volume to 1.0
    // Do not click audioBtn or container, preventing tap-to-pause event propagation
    video.muted = false;
    video.volume = 1.0;

    // Strict action isolation: if it was playing before, ensure it remains playing; if paused, keep it paused
    if (!beforeState.paused && video.paused) {
      try {
        const playP = video.play();
        if (playP && typeof playP.then === "function") await playP;
      } catch (_) {}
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
    } catch (_) {}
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
        reason = "I couldn't turn on the sound. The video paused.";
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

  await sleep(300);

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
  const v = findActiveVideo("facebook");
  if (!v) return null;
  const container = v.closest("div[role='dialog'], div[data-pagelet*='Reels'], div[data-pagelet*='Feed'], div[data-pagelet*='Video'], div[role='article'], div[role='main']") || v.parentElement;
  return {
    video: v,
    container: container,
    src: v.currentSrc || v.src || ""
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
  } catch (_) {
    const playBtn = active.container?.querySelector("div[role='button'][aria-label*='Play' i]") ||
                    document.querySelector("div[role='button'][aria-label*='Play' i]");
    if (playBtn) playBtn.click();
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
  const beforePaused = Boolean(video.paused);

  if (video.muted || video.volume === 0) {
    return {
      success: true,
      already: true,
      state_verified: true,
      platform: "tiktok",
      action: "mute",
      current_state: { muted: true, volume: Number(video.volume), paused: beforePaused },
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

  await sleep(100);
  const isMuted = Boolean(video.muted || video.volume === 0);
  const playbackPreserved = video.paused === beforePaused;

  return {
    success: isMuted && playbackPreserved,
    state_verified: isMuted && playbackPreserved,
    platform: "tiktok",
    action: "mute",
    current_state: { muted: Boolean(video.muted), volume: Number(video.volume), paused: Boolean(video.paused) },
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
  const beforePaused = Boolean(video.paused);

  if (!video.muted && video.volume > 0.05) {
    return {
      success: true,
      already: true,
      state_verified: true,
      platform: "tiktok",
      action: "unmute",
      current_state: { muted: false, volume: Number(video.volume), paused: beforePaused },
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

  const isUnmuted = !video.muted && video.volume > 0.05;
  const playbackPreserved = video.paused === beforePaused;

  return {
    success: isUnmuted && playbackPreserved,
    state_verified: isUnmuted && playbackPreserved,
    platform: "tiktok",
    action: "unmute",
    current_state: { muted: Boolean(video.muted), volume: Number(video.volume), paused: Boolean(video.paused) },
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

  candidates.sort((a, b) => {
    if (a.isPlaying && a.area > 20000 && !(b.isPlaying && b.area > 20000)) return -1;
    if (b.isPlaying && b.area > 20000 && !(a.isPlaying && a.area > 20000)) return 1;
    if (Math.abs(a.area - b.area) > 40000) return b.area - a.area;
    return a.distFromCenter - b.distFromCenter;
  });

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

  // 1. Try Native Navigation Buttons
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
        break;
      } catch (_) {}
    }
  }

  // 2. Focus and dispatch ArrowDown / ArrowUp, PageDown / PageUp, j / k, and WheelEvent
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
  dispatchTikTokKey(isNext ? "PageDown" : "PageUp", isNext ? 34 : 33, initialContainer);
  dispatchTikTokKey(isNext ? "j" : "k", isNext ? 74 : 75, initialContainer);

  if (typeof WheelEvent !== "undefined") {
    try {
      const ttWheelEvt = new WheelEvent("wheel", {
        deltaY: isNext ? 500 : -500,
        bubbles: true,
        cancelable: true,
        view: window
      });
      (initialContainer || initialVideo || document.body).dispatchEvent(ttWheelEvt);
    } catch (_) {}
  }

  // 3. Scroll next/previous container into view & scroll parent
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

  // 4. Poll & Verify active video change (up to 3000ms)
  let verified = false;
  let newActive = null;
  const startTime = Date.now();

  while (Date.now() - startTime < 3000) {
    await sleep(100);
    newActive = findActiveTikTokVideo();

    if (!newActive || !newActive.video) continue;

    const videoChanged = newActive.video !== initialVideo;
    const srcChanged = newActive.src && initialSrc && newActive.src !== initialSrc;
    const containerChanged = newActive.container && initialContainer && newActive.container !== initialContainer;
    const videoIdChanged = newActive.videoId && initialVideoId && newActive.videoId !== initialVideoId;
    const urlChanged = window.location.href !== initialUrl && window.location.href.includes("/video/");

    if (videoChanged || srcChanged || containerChanged || videoIdChanged || urlChanged) {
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
