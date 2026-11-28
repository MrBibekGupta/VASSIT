$ErrorActionPreference = "Stop"

# VA Assist: install a separate pretrained English male Piper voice.
# The existing Nepanglish model is not modified.

$Backend = $PSScriptRoot
$Python = Join-Path $Backend ".venv\Scripts\python.exe"
$ModelDir = Join-Path $Backend "models\english_tts"
$Voice = "en_US-joe-medium"
$ModelFile = Join-Path $ModelDir "$Voice.onnx"
$ConfigFile = "$ModelFile.json"
$BaseUrl = "https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/joe/medium"

Write-Host ""
Write-Host "=== VA Assist: English Piper TTS setup ===" -ForegroundColor Cyan
Write-Host "Backend: $Backend"
Write-Host "Python:  $Python"
Write-Host "Model folder: $ModelDir"
Write-Host ""

if (-not (Test-Path $Python)) {
    throw "VA Assist Python environment was not found at: $Python"
}

New-Item -ItemType Directory -Path $ModelDir -Force | Out-Null

Write-Host "[1/4] Installing Piper TTS in the VA Assist virtual environment..." -ForegroundColor Yellow
& $Python -m pip install piper-tts
if ($LASTEXITCODE -ne 0) { throw "pip install piper-tts failed with exit code $LASTEXITCODE" }

function Download-ModelFile([string]$Url, [string]$Destination, [long]$MinimumBytes) {
    if ((Test-Path $Destination) -and (Get-Item $Destination).Length -ge $MinimumBytes) {
        Write-Host "Already downloaded: $Destination" -ForegroundColor Green
        return
    }
    Remove-Item $Destination -Force -ErrorAction SilentlyContinue
    Write-Host "Downloading: $([System.IO.Path]::GetFileName($Destination))" -ForegroundColor Yellow
    Invoke-WebRequest -Uri $Url -OutFile $Destination -UseBasicParsing
    if (-not (Test-Path $Destination)) { throw "Download did not create file: $Destination" }
    if ((Get-Item $Destination).Length -lt $MinimumBytes) {
        Remove-Item $Destination -Force -ErrorAction SilentlyContinue
        throw "Downloaded file is unexpectedly small: $Destination"
    }
}

Write-Host "[2/4] Downloading the English male ONNX voice (about 64 MB)..." -ForegroundColor Yellow
Download-ModelFile "$BaseUrl/$Voice.onnx" $ModelFile 1000000

Write-Host "[3/4] Downloading the matching ONNX configuration..." -ForegroundColor Yellow
Download-ModelFile "$BaseUrl/$Voice.onnx.json" $ConfigFile 1000

Write-Host "[4/4] Checking model files..." -ForegroundColor Yellow
Get-ChildItem $ModelDir | Select-Object Name, Length | Format-Table -AutoSize

Write-Host ""
Write-Host "English model download completed." -ForegroundColor Green
Write-Host "English model: $ModelFile"
Write-Host "Config file:   $ConfigFile"
Write-Host ""
Write-Host "Important: this script only installs Piper and downloads the English model. VA Assist must separately route English text to Piper and Nepali text to Nepanglish." -ForegroundColor Cyan

