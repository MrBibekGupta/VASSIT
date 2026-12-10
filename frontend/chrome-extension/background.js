/**
 * VA Assist Existing Chrome Bridge - Background Service Worker
 * -------------------------------------------------------------
 * Direct WebSocket bridge between existing Chrome window and FastAPI backend.
 * Operates with persistent session restoration, watchdog heartbeat,
 * detailed connection logging, and automatic reconnection across service worker suspensions.
 */

const WS_URL_PRIMARY = "ws://127.0.0.1:8000/api/extension/ws";
const WS_URL_FALLBACK = "ws://127.0.0.1:8000/api/extension/ws/";

let socket = null;
let reconnectTimer = null;
let pingInterval = null;
let isConnected = false;
let isHandshakeVerified = false;
let reconnectAttempts = 0;
let lastPongTimestamp = Date.now();
let cachedSessionId = "";
let currentTargetUrl = WS_URL_PRIMARY;

// Ring buffer of connection logs
const MAX_LOGS = 50;
let memoryLogs = [];

// Human-readable WebSocket close codes
const WS_CLOSE_CODES = {
  1000: "Normal Closure",
  1001: "Going Away",
  1002: "Protocol Error",
  1003: "Unsupported Data",
  1005: "No Status Received",
  1006: "Abnormal Closure (Backend offline, connection refused, or socket dropped)",
  1007: "Invalid frame payload data",
  1008: "Policy Violation",
  1009: "Message Too Big",
  1010: "Mandatory Extension Missing",
  1011: "Internal Server Error",
  1015: "TLS Handshake Failure"
};

// Host patterns for social platforms
const PLATFORM_HOSTS = {
  facebook: ["facebook.com"],
  instagram: ["instagram.com"],
  youtube: ["youtube.com", "youtu.be"],
  tiktok: ["tiktok.com"],
  x: ["x.com", "twitter.com"],
  twitter: ["twitter.com", "x.com"],
  linkedin: ["linkedin.com"],
  reddit: ["reddit.com"]
};

/**
 * Log connection events to console, in-memory buffer, and chrome.storage.local
 */
async function logBridge(level, text, details = null) {
  const now = new Date();
  const timeStr = now.toTimeString().split(" ")[0] + "." + String(now.getMilliseconds()).padStart(3, "0");
  const entry = {
    time: timeStr,
    timestamp: Date.now(),
    level: level.toUpperCase(),
    text: text,
    details: details ? (typeof details === "string" ? details : JSON.stringify(details)) : null
  };

  memoryLogs.push(entry);
  if (memoryLogs.length > MAX_LOGS) {
    memoryLogs.shift();
  }

  // Console output
  const prefix = `[VA EXTENSION ${entry.time}][${entry.level}]`;
  if (level === "error") {
    console.error(prefix, text, details || "");
  } else if (level === "warn") {
    console.warn(prefix, text, details || "");
  } else {
    console.log(prefix, text, details || "");
  }

  // Persist logs for popup UI
  try {
    await chrome.storage.local.set({ extension_logs: memoryLogs });
  } catch (_) {}

  // Broadcast to active popup if open
  try {
    chrome.runtime.sendMessage({ type: "NEW_LOG", entry: entry }).catch(() => {});
  } catch (_) {}
}

/**
 * Retrieve or generate persistent session ID
 */
async function getSessionId() {
  if (cachedSessionId) return cachedSessionId;
  try {
    const data = await chrome.storage.local.get(["va_session_id"]);
    if (data && data.va_session_id) {
      cachedSessionId = data.va_session_id;
    } else {
      cachedSessionId = "va-session-" + Math.random().toString(36).substring(2, 9) + "-" + Date.now().toString(36);
      await chrome.storage.local.set({ va_session_id: cachedSessionId });
    }
  } catch (_) {
    cachedSessionId = "va-session-" + Math.random().toString(36).substring(2, 9) + "-" + Date.now().toString(36);
  }
  return cachedSessionId;
}

/**
 * Update toolbar icon badge
 */
function updateBadge(connected) {
  try {
    if (connected) {
      chrome.action.setBadgeText({ text: "ON" });
      chrome.action.setBadgeBackgroundColor({ color: "#10B981" }); // Emerald Green
    } else {
      chrome.action.setBadgeText({ text: "OFF" });
      chrome.action.setBadgeBackgroundColor({ color: "#EF4444" }); // Red
    }
  } catch (_) {}
}

/**
 * Main WebSocket connection lifecycle
 */
async function connectWebSocket(forceUrl = null) {
  if (socket && (socket.readyState === WebSocket.OPEN || socket.readyState === WebSocket.CONNECTING)) {
    logBridge("info", "connectWebSocket skipped: already OPEN or CONNECTING", { readyState: socket.readyState });
    return;
  }

  // Clean up any stale socket
  if (socket) {
    try {
      socket.onopen = null;
      socket.onmessage = null;
      socket.onclose = null;
      socket.onerror = null;
      socket.close();
    } catch (_) {}
    socket = null;
  }

  const currentSession = await getSessionId();
  currentTargetUrl = forceUrl || (reconnectAttempts % 2 === 1 ? WS_URL_FALLBACK : WS_URL_PRIMARY);

  logBridge("info", `Attempting WebSocket connection to: ${currentTargetUrl}`, {
    sessionId: currentSession,
    attempt: reconnectAttempts + 1
  });

  try {
    socket = new WebSocket(currentTargetUrl);

    socket.onopen = () => {
      isConnected = true;
      reconnectAttempts = 0;
      lastPongTimestamp = Date.now();

      logBridge("success", `WebSocket connected to ${currentTargetUrl} (readyState=${socket.readyState}). Sending registration handshake...`, {
        sessionId: currentSession
      });

      // Send initial registration handshake
      const handshakeMsg = {
        type: "handshake",
        sessionId: currentSession,
        timestamp: Date.now(),
        info: {
          sessionId: currentSession,
          userAgent: navigator.userAgent,
          extensionVersion: "1.0.0",
          platform: "existing-chrome",
          connectedAt: Date.now()
        }
      };
      socket.send(JSON.stringify(handshakeMsg));
      logBridge("info", `Sent handshake registration: sessionId='${currentSession}'`, handshakeMsg);

      // Start ping loop (every 10 seconds)
      // Note: socket.send() in Chrome 116+ resets the 30-second service worker idle timer!
      clearInterval(pingInterval);
      pingInterval = setInterval(() => {
        if (socket && socket.readyState === WebSocket.OPEN) {
          socket.send(JSON.stringify({
            type: "ping",
            sessionId: currentSession,
            timestamp: Date.now()
          }));

          // Watchdog: If no message or pong for 22 seconds, force reconnect
          if (Date.now() - lastPongTimestamp > 22000) {
            logBridge("warn", "Heartbeat watchdog timeout (no response in 22s). Reconnecting...");
            try { socket.close(); } catch (_) {}
          }
        }
      }, 10000);
    };

    socket.onmessage = async (event) => {
      lastPongTimestamp = Date.now();

      try {
        const msg = JSON.parse(event.data);

        // Ping / Pong handlers
        if (msg.type === "ping") {
          logBridge("info", "Heartbeat ping received from backend. Sending pong.");
          if (socket && socket.readyState === WebSocket.OPEN) {
            socket.send(JSON.stringify({ type: "pong", sessionId: currentSession, timestamp: Date.now() }));
          }
          return;
        }

        if (msg.type === "pong") {
          logBridge("info", "Heartbeat pong received from backend.");
          return;
        }

        if (msg.type === "handshake_ack") {
          isHandshakeVerified = true;
          updateBadge(true);
          logBridge("success", `Handshake ACK received: Session '${currentSession}' verified & registered!`, msg);
          return;
        }

        // Action Command from backend
        if (msg.id && msg.action) {
          logBridge("info", `Executing backend command '${msg.action}' (id=${msg.id})...`, msg.params);
          const result = await handleBackendCommand(msg.action, msg.params || {}, msg.id);
          result.id = msg.id;
          result.sessionId = currentSession;

          if (socket && socket.readyState === WebSocket.OPEN) {
            socket.send(JSON.stringify(result));
            logBridge("success", `Command '${msg.action}' completed (success=${result.success})`, result);
          }
        }
      } catch (parseErr) {
        logBridge("error", `Error parsing received message: ${parseErr.message}`, event.data);
      }
    };

    socket.onclose = (event) => {
      const codeName = WS_CLOSE_CODES[event.code] || "Unknown Code";
      logBridge("warn", `WebSocket closed (code: ${event.code} [${codeName}], reason: '${event.reason || "none"}', wasClean: ${event.wasClean}).`);

      isConnected = false;
      isHandshakeVerified = false;
      clearInterval(pingInterval);
      updateBadge(false);
      scheduleReconnect();
    };

    socket.onerror = (err) => {
      logBridge("error", `WebSocket error event fired for ${currentTargetUrl}. Backend may be offline or port 8000 unreachable.`, {
        readyState: socket?.readyState
      });
      try { socket.close(); } catch (_) {}
    };

  } catch (err) {
    logBridge("error", `Failed to instantiate WebSocket to ${currentTargetUrl}: ${err.message}`);
    scheduleReconnect();
  }
}

function scheduleReconnect() {
  clearTimeout(reconnectTimer);
  reconnectAttempts++;

  // Exponential backoff with jitter: 1s, 2s, 4s, up to 8s max
  const baseDelay = Math.min(1000 * Math.pow(2, reconnectAttempts - 1), 8000);
  const jitter = Math.floor(Math.random() * 500);
  const delay = Math.max(1000, baseDelay + jitter);

  logBridge("info", `Scheduling automatic reconnect in ${delay}ms (attempt #${reconnectAttempts})...`);
  reconnectTimer = setTimeout(() => {
    connectWebSocket();
  }, delay);
}

/**
 * Handle incoming commands from backend
 */
async function handleBackendCommand(action, params, requestId = "") {
  switch (action) {
    case "open_or_switch_tab":
      return await openOrSwitchTab(params.url, params.site);

    case "get_active_tab_url":
      return await getActiveTabUrl();

    case "video_action":
      console.log(`[PIPELINE DIAGNOSTIC] 6. Extension Command Received: video_action -> platform=${params.platform}, command=${params.command}`);
      return await routeToContentScript(params.platform, {
        type: "video_action",
        command: params.command,
        platform: params.platform
      });

    case "next_video":
      return await routeToContentScript(params.platform, {
        type: "next_video",
        platform: params.platform
      });

    case "previous_video":
      return await routeToContentScript(params.platform, {
        type: "previous_video",
        platform: params.platform
      });

    case "social_action":
      return await routeToContentScript(params.platform, {
        type: "social_action",
        platform: params.platform,
        action: params.action,
        payload: params.payload || {},
        requestId
      });

    case "navigate_history":
      return await navigateTabHistory(params.platform, params.direction || "back");

    case "extract_search_results":
      return await routeToContentScript(params.engine || "google", {
        type: "extract_search_results",
        query: params.query,
        engine: params.engine || "google"
      });

    case "extract_headlines":
      return await routeToContentScript(null, {
        type: "extract_headlines"
      });

    case "extract_page_content":
      return await routeToContentScript(null, {
        type: "extract_page_content"
      });

    case "close_tab":
      return await closeCurrentTab();

    case "reload_extension":
      setTimeout(() => {
        try { chrome.runtime.reload(); } catch (_) {}
      }, 100);
      return { success: true, message: "Extension reloading from disk." };

    default:
      return { success: false, error: `Unknown action: ${action}` };
  }
}

/**
 * Find open tab matching site/domain, or create a new tab in the existing Chrome window
 */
async function openOrSwitchTab(targetUrl, site) {
  try {
    const tabs = await chrome.tabs.query({});
    const siteClean = (site || "").toLowerCase().trim();
    let candidateHosts = PLATFORM_HOSTS[siteClean] || (siteClean ? [siteClean] : []);
    if (candidateHosts.length === 0 && targetUrl && targetUrl.startsWith("http")) {
      try {
        const parsedHost = new URL(targetUrl).hostname.replace(/^www\./, "").toLowerCase();
        if (parsedHost) candidateHosts = [parsedHost];
      } catch (_) {}
    }

    let matchedTab = null;

    if (candidateHosts.length > 0) {
      for (const tab of tabs) {
        if (!tab.url) continue;
        const tabUrlLower = tab.url.toLowerCase();
        if (candidateHosts.some(h => tabUrlLower.includes(h))) {
          matchedTab = tab;
          break;
        }
      }
    }

    if (matchedTab) {
      // Switch to existing tab
      await chrome.tabs.update(matchedTab.id, { active: true });
      if (matchedTab.windowId) {
        await chrome.windows.update(matchedTab.windowId, { focused: true });
      }

      // If specific URL requested (e.g. search or watch) and differs from current URL
      if (targetUrl && targetUrl !== "about:blank") {
        if (!matchedTab.url.includes(targetUrl)) {
          await chrome.tabs.update(matchedTab.id, { url: targetUrl });
        } else if (targetUrl.includes("/search?") || targetUrl.includes("q=")) {
          // If repeating a search on the same URL, reload tab to obtain fresh DOM elements
          await chrome.tabs.reload(matchedTab.id);
        }
      }

      return {
        success: true,
        reused: true,
        tabId: matchedTab.id,
        url: targetUrl || matchedTab.url,
        message: `${siteClean.charAt(0).toUpperCase() + siteClean.slice(1)} tab activated.`
      };
    }

    // No existing matching tab found; create a new tab inside current window
    const newTab = await chrome.tabs.create({ url: targetUrl || "about:blank", active: true });
    return {
      success: true,
      reused: false,
      tabId: newTab.id,
      url: targetUrl,
      message: `${siteClean.charAt(0).toUpperCase() + siteClean.slice(1)} opened in a new tab.`
    };

  } catch (err) {
    return { success: false, error: err.message };
  }
}

/**
 * Check if a URL is a local or internal Chrome URL
 */
function isLocalOrInternalUrl(url) {
  if (!url) return true;
  const u = url.toLowerCase();
  return (
    u.includes("localhost") ||
    u.includes("127.0.0.1") ||
    u.startsWith("chrome://") ||
    u.startsWith("chrome-extension://") ||
    u.startsWith("about:") ||
    u.startsWith("edge://") ||
    u.startsWith("brave://")
  );
}

/**
 * Get the currently active tab URL (prioritizes external web pages over local dashboard)
 */
async function getActiveTabUrl() {
  try {
    const tabs = await chrome.tabs.query({ active: true, lastFocusedWindow: true });
    if (tabs.length > 0 && !isLocalOrInternalUrl(tabs[0].url)) {
      return { success: true, url: tabs[0].url, title: tabs[0].title, tabId: tabs[0].id };
    }
    const allActive = await chrome.tabs.query({ active: true });
    for (const tab of allActive) {
      if (!isLocalOrInternalUrl(tab.url)) {
        return { success: true, url: tab.url, title: tab.title, tabId: tab.id };
      }
    }
    const allTabs = await chrome.tabs.query({});
    for (const tab of allTabs) {
      if (!isLocalOrInternalUrl(tab.url)) {
        return { success: true, url: tab.url, title: tab.title, tabId: tab.id };
      }
    }
    if (tabs.length > 0) {
      return { success: true, url: tabs[0].url, title: tabs[0].title, tabId: tabs[0].id, isLocal: true };
    }
    return { success: false, error: "No active tab found" };
  } catch (err) {
    return { success: false, error: err.message };
  }
}

/**
 * Close the currently active tab in existing Chrome
 */
async function closeCurrentTab() {
  try {
    const activeTabs = await chrome.tabs.query({ active: true, lastFocusedWindow: true });
    let targetTab = activeTabs[0] || (await chrome.tabs.query({ active: true }))[0];
    if (targetTab && targetTab.id) {
      await chrome.tabs.remove(targetTab.id);
      logBridge("success", `Closed active tab (tabId=${targetTab.id}, title='${targetTab.title || ""}')`);
      return { success: true, message: "Closed current browser tab." };
    }
    return { success: false, error: "No active browser tab found to close." };
  } catch (err) {
    logBridge("error", `Failed to close active tab: ${err.message}`);
    return { success: false, error: err.message };
  }
}

/**
 * Route message to content script of matching tab or active tab
 */
async function routeToContentScript(platform, message) {
  try {
    let targetTab = null;

    // 1. Check currently active tab first (especially for search and live page actions)
    const activeTabs = await chrome.tabs.query({ active: true, lastFocusedWindow: true });
    const currentActive = activeTabs[0] || (await chrome.tabs.query({ active: true }))[0];

    if (currentActive && currentActive.url) {
      const activeUrlLower = currentActive.url.toLowerCase();
      if (platform) {
        const siteClean = platform.toLowerCase().trim();
        const hosts = PLATFORM_HOSTS[siteClean] || [siteClean];
        if (hosts.some(h => activeUrlLower.includes(h))) {
          targetTab = currentActive;
        }
      } else {
        if (!isLocalOrInternalUrl(currentActive.url)) {
          targetTab = currentActive;
        }
      }
    }

    // 2. Fallback to querying all tabs if active tab did not match
    if (!targetTab && !platform) {
      const allTabs = await chrome.tabs.query({});
      for (const tab of allTabs) {
        if (!isLocalOrInternalUrl(tab.url)) {
          targetTab = tab;
          break;
        }
      }
    }

    if (!targetTab && platform) {
      const siteClean = platform.toLowerCase().trim();
      const hosts = PLATFORM_HOSTS[siteClean] || [siteClean];
      const tabs = await chrome.tabs.query({});

      // For search extraction, prioritize tabs that actually contain search results (/search? or q=)
      if (message && message.type === "extract_search_results") {
        for (const tab of tabs) {
          if (tab.url && (tab.url.includes("/search?") || tab.url.includes("search?q=") || tab.url.includes("results?search_query="))) {
            targetTab = tab;
            break;
          }
        }
      }

      if (!targetTab) {
        for (const tab of tabs) {
          if (tab.url && hosts.some(h => tab.url.toLowerCase().includes(h))) {
            targetTab = tab;
            break;
          }
        }
      }
    }

    // 3. Fallback to active tab
    if (!targetTab) {
      targetTab = currentActive;
    }

    if (!targetTab || !targetTab.id) {
      return { success: false, error: "No suitable Chrome tab found for this action." };
    }

    // Check if URL is special (chrome://, about:blank, etc.)
    if (targetTab.url && (targetTab.url.startsWith("chrome://") || targetTab.url.startsWith("edge://") || targetTab.url.startsWith("about:"))) {
      return { success: false, error: `Cannot run actions on internal page: ${targetTab.url}` };
    }

    // Focus tab
    await chrome.tabs.update(targetTab.id, { active: true });

    // If tab is currently loading, wait up to 4s for complete
    for (let w = 0; w < 16; w++) {
      try {
        const fresh = await chrome.tabs.get(targetTab.id);
        if (!fresh || fresh.status === "complete") break;
      } catch (_) { break; }
      await new Promise(r => setTimeout(r, 250));
    }

    // Send message to content script with retry/injection fallback
    const reqId = message.requestId || "";
    const isFbComposer = message.type === "social_action" && message.platform === "facebook" && (message.action === "open_composer" || message.action === "compose_post" || message.action === "close_composer");
    if (isFbComposer) {
      console.log("[FACEBOOK][COMPOSER] Request received", { requestId: reqId, platform: message.platform, action: message.action, tabId: targetTab.id });
    }
    try {
      const response = await chrome.tabs.sendMessage(targetTab.id, message);
      if (isFbComposer) {
        console.log("[FACEBOOK][COMPOSER] Content script response", { requestId: reqId, response });
      }
      // If an older content.js is still alive in an open tab and returned Unsupported action,
      // re-inject the latest content.js and retry once.
      if (
        response &&
        response.success === false &&
        typeof response.error === "string" &&
        response.error.startsWith("Unsupported social action:")
      ) {
        if (isFbComposer) {
          console.log("[FACEBOOK][COMPOSER] Unsupported action detected", { requestId: reqId, error: response.error });
          console.log("[FACEBOOK][COMPOSER] Reinjection started", { requestId: reqId, tabId: targetTab.id });
        }
        logBridge("warn", `Stale content script detected on tab ${targetTab.id} for ${message.action}; re-injecting content.js`);
        try {
          await chrome.scripting.executeScript({
            target: { tabId: targetTab.id },
            files: ["content.js"]
          });
        } catch (reinjErr) {
          if (isFbComposer) {
            console.log("[FACEBOOK][COMPOSER] Reinjection failed", { requestId: reqId, error: reinjErr.message });
          }
          return { success: false, state_verified: false, error: `Content script reinjection failed: ${reinjErr.message}`, message: `Could not update the Facebook tab script: ${reinjErr.message}` };
        }
        if (isFbComposer) {
          console.log("[FACEBOOK][COMPOSER] Reinjection completed", { requestId: reqId, tabId: targetTab.id });
          console.log("[FACEBOOK][COMPOSER] Retry started", { requestId: reqId, tabId: targetTab.id, action: message.action });
        }
        await new Promise(r => setTimeout(r, 300));
        const freshResp = await chrome.tabs.sendMessage(targetTab.id, message);
        if (isFbComposer) {
          console.log("[FACEBOOK][COMPOSER] Retry response", { requestId: reqId, response: freshResp });
          console.log("[FACEBOOK][COMPOSER] Final verification", { requestId: reqId, success: Boolean(freshResp?.success), verified: Boolean(freshResp?.state_verified) });
        }
        return freshResp || { success: false, state_verified: false, error: "Empty response after retry." };
      }
      if (isFbComposer) {
        console.log("[FACEBOOK][COMPOSER] Final verification", { requestId: reqId, success: Boolean(response?.success), verified: Boolean(response?.state_verified) });
      }
      return response || { success: true };
    } catch (sendErr) {
      // Content script may not be loaded on page yet
      logBridge("info", `Injecting content script into tab ${targetTab.id}`);
      try {
        await chrome.scripting.executeScript({
          target: { tabId: targetTab.id },
          files: ["content.js"]
        });
        await new Promise(r => setTimeout(r, 300));
        const retryResponse = await chrome.tabs.sendMessage(targetTab.id, message);
        return retryResponse || { success: true };
      } catch (injectErr) {
        return { success: false, error: `Content injection failed: ${injectErr.message}` };
      }
    }

  } catch (err) {
    return { success: false, error: err.message };
  }
}

// -------------------------------------------------------------------------
// Service Worker Lifecycle & Wake-up Handlers
// -------------------------------------------------------------------------

logBridge("info", "Background service worker loaded. Initializing WebSocket bridge...");

// Connect immediately on initial worker load
connectWebSocket();

// Periodic alarm (every 1 minute) to ensure worker stays responsive
try {
  chrome.alarms.create("va_keepalive", { periodInMinutes: 1.0 });
  chrome.alarms.onAlarm.addListener((alarm) => {
    if (alarm.name === "va_keepalive") {
      if (!isConnected || !socket || socket.readyState !== WebSocket.OPEN) {
        logBridge("info", "Keepalive alarm triggered. Reconnecting WebSocket...");
        connectWebSocket();
      }
    }
  });
} catch (_) {}

// Reconnect whenever user acts in Chrome (switches tabs, opens tabs, focuses window)
chrome.tabs.onActivated.addListener(() => {
  if (!isConnected || !socket || socket.readyState !== WebSocket.OPEN) {
    connectWebSocket();
  }
});

chrome.tabs.onUpdated.addListener((tabId, changeInfo) => {
  if (changeInfo.status === "complete" && (!isConnected || !socket || socket.readyState !== WebSocket.OPEN)) {
    connectWebSocket();
  }
});

chrome.windows.onFocusChanged.addListener((windowId) => {
  if (windowId !== chrome.windows.WINDOW_ID_NONE && (!isConnected || !socket || socket.readyState !== WebSocket.OPEN)) {
    connectWebSocket();
  }
});

// Messages from popup
chrome.runtime.onMessage.addListener((request, sender, sendResponse) => {
  if (request.type === "RECONNECT_NOW") {
    logBridge("info", "Manual reconnect requested from popup.");
    clearTimeout(reconnectTimer);
    connectWebSocket();
    sendResponse({ success: true, message: "Reconnecting..." });
    return true;
  }

  if (request.type === "CHECK_OR_CONNECT") {
    if (!isConnected || !socket || socket.readyState !== WebSocket.OPEN) {
      logBridge("info", "Popup opened: reconnecting WebSocket...");
      connectWebSocket();
    }
    sendResponse({ connected: isConnected && isHandshakeVerified });
    return true;
  }

  if (request.type === "GET_STATUS") {
    sendResponse({
      connected: isConnected && isHandshakeVerified,
      sessionId: cachedSessionId,
      targetUrl: currentTargetUrl,
      logs: memoryLogs
    });
    return true;
  }

  if (request.type === "CLEAR_LOGS") {
    memoryLogs = [];
    chrome.storage.local.set({ extension_logs: [] });
    sendResponse({ success: true });
    return true;
  }
});

/**
 * Navigate browser tab history back or forward
 */
async function navigateTabHistory(platform, direction) {
  try {
    let targetTab = null;
    const allTabs = await chrome.tabs.query({});
    const activeTabs = await chrome.tabs.query({ active: true, lastFocusedWindow: true });
    const currentActive = activeTabs[0] || (await chrome.tabs.query({ active: true }))[0];

    if (platform) {
      const siteClean = platform.toLowerCase().trim();
      const hosts = PLATFORM_HOSTS[siteClean] || [siteClean];
      if (currentActive && currentActive.url && hosts.some(h => currentActive.url.toLowerCase().includes(h))) {
        targetTab = currentActive;
      } else {
        targetTab = allTabs.find(t => t.url && hosts.some(h => t.url.toLowerCase().includes(h))) || currentActive;
      }
    } else {
      targetTab = currentActive;
    }

    if (!targetTab || !targetTab.id || isLocalOrInternalUrl(targetTab.url)) {
      return { success: false, error: "No external platform tab found to navigate." };
    }

    await chrome.tabs.update(targetTab.id, { active: true });
    if (direction === "forward") {
      await chrome.tabs.goForward(targetTab.id);
      return { success: true, state_verified: true, message: "Navigated forward." };
    } else {
      await chrome.tabs.goBack(targetTab.id);
      return { success: true, state_verified: true, message: "Navigated back." };
    }
  } catch (err) {
    return { success: false, state_verified: false, error: err.message, message: `Could not navigate ${direction}: ${err.message}` };
  }
}
