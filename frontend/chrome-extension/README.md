# VA Assist Existing Chrome Bridge Extension

This Chrome Extension enables VA Assist to control your **exact existing Chrome window, open tabs, and logged-in accounts** (Facebook, Instagram, YouTube, TikTok) without launching a new Chrome instance, creating another profile, or closing your existing tabs.

---

## 1-Minute Setup in Your Existing Chrome

1. Open your existing Google Chrome browser.
2. In the Chrome address bar, open:
   ```
   chrome://extensions/
   ```
3. In the top-right corner, make sure **Developer mode** is switched **ON**.
4. If you have already loaded the extension:
   - Click the **Reload** (circular arrow) icon on the **VA Assist Existing Chrome Bridge** card.
   - If there was any red "Errors" button from before, click **Clear all**.
5. If loading for the first time:
   - Click **Load unpacked** in the top-left corner.
   - Select the extension folder:
     ```
     D:\code test 1\VA Assist\frontend\chrome-extension
     ```
6. The extension is now active. Its icon will appear in your Chrome toolbar.

---

## Live Connection & Diagnostic Inspection

1. Click the **VA Assist Chrome Bridge** icon in your Chrome toolbar.
2. The popup shows:
   - **Connection Status**: Green `Connected & Ready` when backend is active.
   - **Target WebSocket URL**: `ws://127.0.0.1:8000/api/extension/ws`
   - **Active Session ID**
   - **Live Connection Logs**: Real-time log entries showing connection attempts, `onopen`, handshakes, ACKs, heartbeats, and commands.
   - **"Reconnect Now"**: Instantly triggers a fresh WebSocket handshake.
   - **"Copy Logs"**: Copies full diagnostics and logs to your clipboard for instant debugging.

---

## Supported Voice Automation

Once connected, VA Assist voice commands control your existing Chrome:
- **"Open Facebook"** -> Focuses your existing Facebook tab with your logged-in account, or opens Facebook in a new tab if not open.
- **"Open Instagram"** / **"Open YouTube"** / **"Open TikTok"**
- **"Play the video"** / **"Pause the video"**
- **"Mute the video"** / **"Unmute the video"**
- **"Next video"** / **"Previous video"** (smooth scroll for Reels, Shorts, and TikTok)
- **"Like the video"** / **"Unlike the video"**
- **"Read the headlines"** / **"Read this page"**
