/**
 * VA Assist Existing Chrome Bridge - Popup Controller
 * ----------------------------------------------------
 * Displays live bridge status, backend diagnostics, and real-time connection logs.
 */

document.addEventListener("DOMContentLoaded", async () => {
  const badge = document.getElementById("statusBadge");
  const statusText = document.getElementById("statusText");
  const reconnectBtn = document.getElementById("reconnectBtn");
  const copyBtn = document.getElementById("copyBtn");
  const logsContainer = document.getElementById("logsContainer");
  const logCount = document.getElementById("logCount");

  let latestLogs = [];
  let latestDiag = null;

  // Wake up service worker and ensure WebSocket is connected
  try {
    chrome.runtime.sendMessage({ type: "CHECK_OR_CONNECT" }).catch(() => {});
  } catch (_) {}

  // Render log entries to UI
  function renderLogs(logs) {
    latestLogs = logs || [];
    logCount.innerText = `${latestLogs.length} entries`;

    if (latestLogs.length === 0) {
      logsContainer.innerHTML = '<div class="log-line" style="color: #64748b;">No connection logs recorded yet.</div>';
      return;
    }

    logsContainer.innerHTML = "";
    latestLogs.forEach(entry => {
      const line = document.createElement("div");
      line.className = `log-line log-${entry.level}`;

      const timeSpan = document.createElement("span");
      timeSpan.className = "log-time";
      timeSpan.innerText = entry.time || "";

      line.appendChild(timeSpan);
      line.appendChild(document.createTextNode(entry.text || ""));

      if (entry.details) {
        const detailsSpan = document.createElement("div");
        detailsSpan.style.color = "#64748b";
        detailsSpan.style.paddingLeft = "10px";
        detailsSpan.style.fontSize = "9px";
        detailsSpan.innerText = typeof entry.details === "string" ? entry.details : JSON.stringify(entry.details);
        line.appendChild(detailsSpan);
      }

      logsContainer.appendChild(line);
    });

    // Auto-scroll to bottom of logs
    logsContainer.scrollTop = logsContainer.scrollHeight;
  }

  // Load existing logs from local storage
  async function loadLogsFromStorage() {
    try {
      const data = await chrome.storage.local.get(["extension_logs"]);
      if (data && data.extension_logs) {
        renderLogs(data.extension_logs);
      }
    } catch (_) {}
  }

  // Check backend status and diagnostic endpoint
  async function checkBackendStatus() {
    try {
      const resp = await fetch("http://127.0.0.1:8000/api/diagnostic");
      if (resp.ok) {
        const diag = await resp.json();
        latestDiag = diag;
        const ext = diag.extension_bridge || {};

        if (ext.connected && ext.registration === "verified") {
          badge.className = "badge connected";
          statusText.innerText =
            `● Connected & Ready\n` +
            `Target: ws://127.0.0.1:8000/api/extension/ws\n` +
            `Session: ${ext.session_id || 'active'}\n` +
            `Commands: ${ext.total_commands_executed || 0} executed\n` +
            `Heartbeat: ${ext.seconds_since_heartbeat ?? 0}s ago`;
        } else if (ext.connected) {
          badge.className = "badge connecting";
          statusText.innerText =
            `○ WebSocket open, verifying handshake...\n` +
            `Session: ${ext.session_id || 'pending'}`;
        } else {
          badge.className = "badge";
          statusText.innerText =
            `○ Backend Online (Bridge: Disconnected)\n` +
            `Reason: ${ext.status_text || 'Waiting for extension WebSocket'}`;
        }
      } else {
        badge.className = "badge";
        statusText.innerText = `○ Backend returned HTTP ${resp.status} on port 8000.`;
      }
    } catch (e) {
      badge.className = "badge";
      statusText.innerText =
        "○ Cannot reach backend on http://127.0.0.1:8000.\n" +
        "Ensure VA Assist backend is running via Start-VA-Assist.ps1.";
    }

    // Refresh logs after status check
    await loadLogsFromStorage();
  }

  // Reconnect button
  reconnectBtn.addEventListener("click", () => {
    statusText.innerText = "Reconnecting WebSocket bridge...";
    badge.className = "badge connecting";
    try {
      chrome.runtime.sendMessage({ type: "RECONNECT_NOW" }, () => {
        setTimeout(checkBackendStatus, 600);
      });
    } catch (_) {
      setTimeout(checkBackendStatus, 600);
    }
  });

  // Copy Logs button
  copyBtn.addEventListener("click", async () => {
    const report = {
      timestamp: new Date().toISOString(),
      backend_diagnostic: latestDiag,
      recent_logs: latestLogs
    };

    try {
      await navigator.clipboard.writeText(JSON.stringify(report, null, 2));
      const origText = copyBtn.innerText;
      copyBtn.innerText = "Copied!";
      setTimeout(() => { copyBtn.innerText = origText; }, 1500);
    } catch (_) {
      copyBtn.innerText = "Error copying";
    }
  });

  // Listen for real-time log broadcasts from background service worker
  chrome.runtime.onMessage.addListener((msg) => {
    if (msg.type === "NEW_LOG" && msg.entry) {
      latestLogs.push(msg.entry);
      if (latestLogs.length > 50) latestLogs.shift();
      renderLogs(latestLogs);
    }
  });

  // Initial load
  await loadLogsFromStorage();
  await checkBackendStatus();
});
