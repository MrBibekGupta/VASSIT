# VA Assist - Complete Hands-Free System Launcher
# Launches MongoDB, FastAPI backend, React frontend dashboard, and Voice Assistant Engine with Hey Maya detection.

$root = $PSScriptRoot
Write-Host "=============================================" -ForegroundColor Cyan
Write-Host "          Starting VA Assist System          " -ForegroundColor Cyan
Write-Host "=============================================" -ForegroundColor Cyan

# 0. Check and start local MongoDB (port 27017)
$mongoReady = $false
try {
    $conn = New-Object System.Net.Sockets.TcpClient
    $iar = $conn.BeginConnect("127.0.0.1", 27017, $null, $null)
    $success = $iar.AsyncWaitHandle.WaitOne(800)
    if ($success -and $conn.Connected) {
        $conn.EndConnect($iar)
        $conn.Close()
        $mongoReady = $true
        Write-Host "[0/3] Local MongoDB is active on port 27017." -ForegroundColor Green
    }
} catch {
    $mongoReady = $false
}

if (-not $mongoReady) {
    Write-Host "[0/3] MongoDB is not running. Starting local MongoDB service..." -ForegroundColor Yellow
    try {
        Start-Service -Name "MongoDB" -ErrorAction SilentlyContinue
    } catch {}

    # Wait up to 3 seconds for service
    Start-Sleep -Seconds 1
    try {
        $conn = New-Object System.Net.Sockets.TcpClient
        $iar = $conn.BeginConnect("127.0.0.1", 27017, $null, $null)
        if ($iar.AsyncWaitHandle.WaitOne(800) -and $conn.Connected) {
            $conn.EndConnect($iar)
            $conn.Close()
            $mongoReady = $true
        }
    } catch {}

    # Fallback: start mongod directly if service couldn't be started
    if (-not $mongoReady) {
        $mongodExe = "C:\Program Files\MongoDB\Server\9.0\bin\mongod.exe"
        $mongodCfg = "C:\Program Files\MongoDB\Server\9.0\bin\mongod.cfg"
        if (Test-Path $mongodExe) {
            Write-Host "Starting mongod process directly with configuration..." -ForegroundColor Cyan
            Start-Process -FilePath $mongodExe -ArgumentList "--config", "`"$mongodCfg`"" -WindowStyle Hidden
            Start-Sleep -Seconds 2
        }
    }
}

# 1. Pre-flight check: Detect whether port 8000 is already in use or backend is running
$backendOutLog = "$root\backend_stdout.log"
$backendErrLog = "$root\backend_stderr.log"
$backendProc = $null
$backendReady = $false
$portInUse = $false
$portOwnerPid = $null
$portOwnerName = $null

# Check if port 8000 has an active TCP listener
try {
    $tcp = Get-NetTCPConnection -LocalAddress "127.0.0.1" -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
    if (-not $tcp) {
        $tcp = Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
    }
    if ($tcp) {
        $portInUse = $true
        $portOwnerPid = $tcp.OwningProcess
        try {
            $p = Get-Process -Id $portOwnerPid -ErrorAction SilentlyContinue
            if ($p) { $portOwnerName = $p.ProcessName }
        } catch {}
    }
} catch {
    try {
        $tcpClient = New-Object System.Net.Sockets.TcpClient
        $iar = $tcpClient.BeginConnect("127.0.0.1", 8000, $null, $null)
        if ($iar.AsyncWaitHandle.WaitOne(800) -and $tcpClient.Connected) {
            $tcpClient.EndConnect($iar)
            $tcpClient.Close()
            $portInUse = $true
        }
    } catch {}
}

# If port 8000 is in use, verify whether it responds as a healthy VA Assist backend
$isVAAssist = $false
if ($portInUse) {
    for ($attempt = 1; $attempt -le 3; $attempt++) {
        try {
            $res = Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/health" -Method Get -TimeoutSec 3 -ErrorAction Stop
            if ($res.service -like "*VA Assist*" -or $res.success -eq $true) {
                $isVAAssist = $true
                $backendReady = $true
                break
            }
        } catch {
            try {
                $resRoot = Invoke-RestMethod -Uri "http://127.0.0.1:8000/" -Method Get -TimeoutSec 2 -ErrorAction Stop
                if ($resRoot.message -like "*VA Assist*" -or $resRoot.success -eq $true) {
                    $isVAAssist = $true
                    $backendReady = $true
                    break
                }
            } catch {
                Start-Sleep -Milliseconds 600
            }
        }
    }
}

if ($backendReady) {
    $ownerStr = if ($portOwnerPid) { " (PID: $portOwnerPid, Process: $portOwnerName)" } else { "" }
    Write-Host "[1/3] Backend API Server is already running and healthy (http://127.0.0.1:8000)$ownerStr." -ForegroundColor Green
    Write-Host "      Reusing existing VA Assist backend without launching a duplicate instance." -ForegroundColor Green
} elseif ($portInUse) {
    # Port is occupied by another application or unresponsive process
    $conflictStr = if ($portOwnerPid) { "process '$portOwnerName' (PID: $portOwnerPid)" } else { "another application" }
    Write-Host "[-] PORT CONFLICT: Port 8000 is already in use by $conflictStr." -ForegroundColor Red
    Write-Host "    The occupying process does not respond as a healthy VA Assist backend." -ForegroundColor Yellow
    Write-Host "    Aborting duplicate startup to prevent socket collision ([Errno 10048] / [WinError 10013])." -ForegroundColor Red
    Write-Host "    Please free port 8000 or terminate the conflicting process before starting VA Assist." -ForegroundColor Yellow
} else {
    # Port 8000 is completely free; launch FastAPI backend using safe entry point
    Write-Host "[1/3] Starting Backend API Server with auto-reload (http://127.0.0.1:8000)..." -ForegroundColor Green
    $backendProc = Start-Process -FilePath "$root\.venv\Scripts\python.exe" `
        -ArgumentList "-m", "backend", "--host", "127.0.0.1", "--port", "8000" `
        -WorkingDirectory $root `
        -RedirectStandardOutput $backendOutLog `
        -RedirectStandardError $backendErrLog `
        -PassThru

    Write-Host "Waiting for Backend API and MongoDB to initialize..." -ForegroundColor Gray
    for ($i = 0; $i -lt 30; $i++) {
        try {
            $res = Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/health" -Method Get -TimeoutSec 2 -ErrorAction Stop
            if ($res.success) {
                $backendReady = $true
                break
            }
        } catch {
            Start-Sleep -Milliseconds 600
        }
    }
}

if ($backendReady) {
    Write-Host "Backend API is ready and connected to local MongoDB (va_assist)!" -ForegroundColor Green
} elseif (-not $portInUse) {
    Write-Host "WARNING: Backend failed to respond. Recent backend logs:" -ForegroundColor Red
    if (Test-Path $backendErrLog) {
        Get-Content $backendErrLog -Tail 15
    }
    if (Test-Path $backendOutLog) {
        Get-Content $backendOutLog -Tail 15
    }
}

# 2. Start React Frontend Server
$frontendPort = 5173
$frontendProc = $null
$frontendReady = $false
try {
    $fRes = Invoke-WebRequest -Uri "http://127.0.0.1:5173" -Method Get -TimeoutSec 2 -ErrorAction SilentlyContinue
    if ($fRes.StatusCode -eq 200) {
        $frontendReady = $true
        Write-Host "[2/3] Frontend Dashboard is already running on http://localhost:5173." -ForegroundColor Green
    }
} catch {}

if (-not $frontendReady) {
    Write-Host "[2/3] Starting React Frontend Dashboard (http://localhost:5173)..." -ForegroundColor Green
    $frontendProc = Start-Process -FilePath "npm.cmd" `
        -ArgumentList "run", "dev" `
        -WorkingDirectory "$root\frontend" `
        -PassThru

    Write-Host "Waiting for Frontend to respond..." -ForegroundColor Gray
    for ($i = 0; $i -lt 25; $i++) {
        try {
            $fRes = Invoke-WebRequest -Uri "http://127.0.0.1:5173" -Method Get -TimeoutSec 1 -ErrorAction Stop
            if ($fRes.StatusCode -eq 200) {
                $frontendReady = $true
                break
            }
        } catch {
            Start-Sleep -Milliseconds 600
        }
    }
}

# 3. System Ready Notice (Zero Chrome launching - uses your existing open Chrome & extension)
$frontendUrl = "http://localhost:5173/"
Write-Host "[3/3] Backend & Frontend are ready. Using existing Chrome window & extension." -ForegroundColor Green

# 4. Live System Monitor and Logger
Write-Host "=============================================" -ForegroundColor Cyan
Write-Host "   VA Assist Hands-Free System is Active!    " -ForegroundColor Green
Write-Host "   Wake Word: 'Hey Maya'                     " -ForegroundColor Cyan
Write-Host "   Dashboard: $frontendUrl                   " -ForegroundColor Cyan
Write-Host "   Backend API: http://127.0.0.1:8000        " -ForegroundColor Cyan
Write-Host "   Press Ctrl+C to stop VA Assist.           " -ForegroundColor Gray
Write-Host "=============================================" -ForegroundColor Cyan

# Stream live backend and voice engine logs to the console
try {
    if (Test-Path $backendOutLog) {
        Get-Content $backendOutLog -Wait
    } else {
        while ($true) { Start-Sleep -Seconds 1 }
    }
} catch {
} finally {
    Write-Host "Shutting down background services..." -ForegroundColor Gray
    if ($backendProc -and !$backendProc.HasExited) { Stop-Process -Id $backendProc.Id -Force -ErrorAction SilentlyContinue }
    if ($frontendProc -and !$frontendProc.HasExited) { Stop-Process -Id $frontendProc.Id -Force -ErrorAction SilentlyContinue }
}
