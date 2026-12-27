# Lets GitHub store the panel's backups in your private repository, twice a day. Run it once on your computer:
#   powershell -ExecutionPolicy Bypass -File tools\panel_backup_setup.ps1
# It makes a key pair. You paste one half in each of two GitHub pages (it is copied for you), then the key is deleted here.
param([string]$Bot = "Hypernimtz/Idle-Hunter-Bot", [string]$Backup = "Hypernimtz/Idle-Hunter-Backup")
$ErrorActionPreference = "Stop"

$dir = Join-Path $env:TEMP ("idle-key-" + [guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory $dir | Out-Null
try {
    $key = Join-Path $dir "key"
    cmd /c "ssh-keygen -q -t ed25519 -N """" -C panel-backup -f ""$key"""
    if (-not (Test-Path "$key.pub")) { throw "ssh-keygen did not make a key." }

    Set-Clipboard -Value (Get-Content "$key.pub" -Raw).Trim()
    Start-Process "https://github.com/$Backup/settings/keys/new"
    Write-Host ""
    Write-Host "STEP 1 of 2. A GitHub page opened. The first half of the key is copied." -ForegroundColor Green
    Write-Host "  Title: panel backup"
    Write-Host "  Key:   press Ctrl+V"
    Write-Host "  Tick   'Allow write access', then press 'Add key'."
    Read-Host "Press Enter here when that is done"

    Set-Clipboard -Value ((Get-Content $key -Raw).Replace("`r", "").Trim() + "`n")
    Start-Process "https://github.com/$Bot/settings/secrets/actions/new"
    Write-Host ""
    Write-Host "STEP 2 of 2. Another page opened. The second half is copied. It is secret: paste it only there." -ForegroundColor Green
    Write-Host "  Name:   BACKUP_KEY"
    Write-Host "  Secret: press Ctrl+V, then press 'Add secret'."
    Read-Host "Press Enter here when that is done"

    Start-Process "https://github.com/$Bot/actions/workflows/panel-backup.yml"
    Write-Host ""
    Write-Host "Done. To test it now: press 'Run workflow' on the page that opened. Green = it works." -ForegroundColor Green
}
finally {
    Set-Clipboard -Value " "
    Remove-Item -Recurse -Force $dir
}
