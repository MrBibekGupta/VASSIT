# VA Assist - Real-Time Diagnostic Tool
# Checks the health of FastAPI backend, Voice Engine, MongoDB, and Existing Chrome Extension

Write-Host "=============================================" -ForegroundColor Cyan
Write-Host "        VA Assist System Diagnostic         " -ForegroundColor Cyan
Write-Host "=============================================" -ForegroundColor Cyan

$diagUrl = "http://127.0.0.1:8000/api/diagnostic"
$diag = $null

try {
    $diag = Invoke-RestMethod -Uri $diagUrl -Method Get -TimeoutSec 3 -ErrorAction Stop
} catch {
    Write-Host "[-] Backend API is NOT running at http://127.0.0.1:8000." -ForegroundColor Red
    Write-Host "    Start VA Assist by running: .\Start-VA-Assist.ps1" -ForegroundColor Yellow
    exit 1
}

$b = $diag.backend
Write-Host "[+] Backend API: ONLINE (Uptime: $($b.uptime_seconds)s)" -ForegroundColor Green
Write-Host "    WebSocket Route  : $($b.websocket_route) (Registered: $($b.websocket_registered))" -ForegroundColor Gray

# Database status
if ($diag.database.connected) {
    Write-Host "[+] MongoDB Database: CONNECTED" -ForegroundColor Green
} else {
    Write-Host "[-] MongoDB Database: DISCONNECTED (Check mongod service)" -ForegroundColor Yellow
}

# Voice Engine status
$v = $diag.voice_engine
if ($v.running) {
    Write-Host "[+] Voice Engine: ACTIVE (State: $($v.state), Paused: $($v.paused))" -ForegroundColor Green
    if ($v.last_command) {
        Write-Host "    Last Command : $($v.last_command)" -ForegroundColor Gray
        Write-Host "    Last Response: $($v.last_response)" -ForegroundColor Gray
    }
} else {
    Write-Host "[-] Voice Engine: STOPPED" -ForegroundColor Red
}

# Existing Chrome Audit
$c = $diag.existing_chrome
if ($c.running) {
    Write-Host "[+] Existing Chrome: DETECTED ($($c.process_count) Chrome processes, Primary PID: $($c.pids[0]))" -ForegroundColor Green
} else {
    Write-Host "[-] Existing Chrome: NOT DETECTED (Please open your existing Chrome browser)" -ForegroundColor Yellow
}

# Chrome Extension Bridge Status
$ext = $diag.extension_bridge
if ($ext.connected) {
    Write-Host "[+] Chrome Extension Bridge: CONNECTED & READY" -ForegroundColor Green
    Write-Host "    Session ID       : $($ext.session_id)" -ForegroundColor Gray
    Write-Host "    Registration     : $($ext.registration)" -ForegroundColor Gray
    Write-Host "    Last Heartbeat   : $($ext.seconds_since_heartbeat)s ago" -ForegroundColor Gray
    Write-Host "    Duration Active  : $($ext.connection_duration_seconds)s" -ForegroundColor Gray
    Write-Host "    Commands Executed: $($ext.total_commands_executed)" -ForegroundColor Gray
    if ($ext.active_browser_tab) {
        Write-Host "    Active Tab URL   : $($ext.active_browser_tab)" -ForegroundColor Gray
    }
} else {
    Write-Host "[-] Chrome Extension Bridge: DISCONNECTED" -ForegroundColor Red
    Write-Host "    Diagnosis        : $($ext.diagnosis)" -ForegroundColor Yellow
    Write-Host "    Registration     : $($ext.registration)" -ForegroundColor Gray
    if ($ext.last_disconnect_reason) {
        Write-Host "    Last Disconnect  : $($ext.last_disconnect_reason)" -ForegroundColor Gray
    }

    if ($ext.diagnosis -eq "extension_not_installed") {
        Write-Host ""
        Write-Host "    HOW TO CONNECT YOUR EXISTING CHROME (30 Seconds):" -ForegroundColor Cyan
        Write-Host "    1. In your existing Chrome, open: chrome://extensions" -ForegroundColor Yellow
        Write-Host "    2. Turn ON 'Developer mode' (top right corner toggle)." -ForegroundColor Yellow
        Write-Host "    3. Click 'Load unpacked' (top left corner)." -ForegroundColor Yellow
        Write-Host "    4. Select the folder:" -ForegroundColor Yellow
        Write-Host "       $((Get-Item .).FullName)\frontend\chrome-extension" -ForegroundColor Cyan
        Write-Host "    5. The extension connects automatically and turns green (ON)!" -ForegroundColor Green
    } elseif ($ext.diagnosis -eq "heartbeat_expired") {
        Write-Host "    Extension service worker is inactive. Click the extension icon in Chrome or reopen Chrome tab." -ForegroundColor Yellow
    }
}

Write-Host "=============================================" -ForegroundColor Cyan
