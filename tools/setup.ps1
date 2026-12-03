# One-time setup for local reel transcription.
# Right-click this file and choose "Run with PowerShell", or in a terminal:
#   powershell -ExecutionPolicy Bypass -File setup.ps1

Write-Host "Checking Python..." -ForegroundColor Cyan
$py = Get-Command python -ErrorAction SilentlyContinue
if (-not $py) {
    Write-Host "Python not found. Installing..." -ForegroundColor Yellow
    winget install --id Python.Python.3.12 -e --accept-source-agreements --accept-package-agreements
    Write-Host "Python installed. Close this window, open a new one, and run setup.ps1 again." -ForegroundColor Green
    exit
}
Write-Host "Python found: $(python --version)" -ForegroundColor Green

Write-Host "`nChecking ffmpeg..." -ForegroundColor Cyan
$ff = Get-Command ffmpeg -ErrorAction SilentlyContinue
if (-not $ff) {
    Write-Host "ffmpeg not found. Installing..." -ForegroundColor Yellow
    winget install --id Gyan.FFmpeg -e --accept-source-agreements --accept-package-agreements
    Write-Host "ffmpeg installed. You may need a new terminal window for it to be on PATH." -ForegroundColor Yellow
} else {
    Write-Host "ffmpeg found." -ForegroundColor Green
}

Write-Host "`nInstalling yt-dlp and faster-whisper..." -ForegroundColor Cyan
python -m pip install --upgrade pip
python -m pip install --upgrade yt-dlp faster-whisper

Write-Host "`nSetup done." -ForegroundColor Green
Write-Host "Next: close Chrome completely, then run:" -ForegroundColor Cyan
Write-Host "    python transcribe.py" -ForegroundColor White
Write-Host ""
Write-Host "Chrome must be closed. Windows locks the cookie file while it's open." -ForegroundColor Yellow
