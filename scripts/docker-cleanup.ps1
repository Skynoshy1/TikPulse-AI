<#
TikPulse AI - safe Docker disk cleanup for Windows (Docker Desktop / WSL2)

Modes:
  Check       (default) Report only. Deletes nothing.
  SafeClean   Remove dangling images and trim build cache to a budget.
              Never touches volumes, containers, or tagged images.
  DeepCompact SafeClean + fstrim + stop Docker/WSL + DiskPart compact,
              so freed space is actually returned to the Windows drive.
              Run PowerShell as Administrator. Docker Desktop will close.

Examples:
  .\docker-cleanup.ps1
  .\docker-cleanup.ps1 -Mode SafeClean
  .\docker-cleanup.ps1 -Mode DeepCompact
#>
[CmdletBinding()]
param(
    [ValidateSet('Check','SafeClean','DeepCompact')]
    [string]$Mode = 'Check',
    [int]$CacheBudgetGB = 2,
    [string]$VhdxPath = (Join-Path $env:LOCALAPPDATA 'Docker\wsl\disk\docker_data.vhdx'),
    [switch]$Force
)

$ErrorActionPreference = 'Continue'
$LogFile = Join-Path $env:USERPROFILE 'docker-cleanup-log.txt'

function Write-Log([string]$Text) {
    $line = "[{0}] {1}" -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $Text
    Write-Host $line
    Add-Content -LiteralPath $LogFile -Value $line -Encoding UTF8
}
function Get-FreeGB {
    $drive = (Get-Item -LiteralPath $VhdxPath -ErrorAction SilentlyContinue).PSDrive
    if (-not $drive) { $drive = Get-PSDrive -Name C }
    return [math]::Round($drive.Free / 1GB, 2)
}
function Get-VhdxGB {
    $f = Get-Item -LiteralPath $VhdxPath -ErrorAction SilentlyContinue
    if ($f) { return [math]::Round($f.Length / 1GB, 2) }
    return $null
}
function Test-DockerUp {
    & docker info *> $null
    return ($LASTEXITCODE -eq 0)
}
function Show-Report([string]$Label) {
    Write-Log "--- $Label ---"
    Write-Log ("Windows free space : {0} GB" -f (Get-FreeGB))
    $v = Get-VhdxGB
    if ($null -ne $v) { Write-Log ("docker_data.vhdx   : {0} GB  ({1})" -f $v, $VhdxPath) }
    else { Write-Log "docker_data.vhdx   : NOT FOUND at $VhdxPath (check Docker Desktop > Settings > Resources > Advanced > Disk image location)" }
    if (Test-DockerUp) {
        Write-Host "`ndocker system df:"
        & docker system df
        Write-Host ""
    } else {
        Write-Log "Docker engine is not responding (Docker Desktop closed or still starting)."
    }
}
function Confirm-Step([string]$Question) {
    if ($Force) { return $true }
    $answer = Read-Host "$Question [y/N]"
    return ($answer -match '^(y|yes)$')
}
function Invoke-SafeClean {
    if (-not (Test-DockerUp)) { throw "Docker is not running. Open Docker Desktop first, wait until it is ready, then run again." }
    Write-Log "Removing dangling images only (tagged images, containers and volumes are NOT touched)..."
    & docker image prune -f
    Write-Log "Trimming build cache to about $CacheBudgetGB GB (recent cache is kept, so the next build stays fast)..."
    & docker buildx prune -f --max-used-space "${CacheBudgetGB}gb"
    if ($LASTEXITCODE -ne 0) {
        Write-Log "buildx prune with a budget failed on this Docker version; falling back to removing cache unused for 7+ days."
        & docker builder prune -f --filter "until=168h"
    }
    Write-Log "Note: this frees space INSIDE Docker. Windows free space only grows after DeepCompact."
}

if ($VhdxPath -notmatch '(docker_data|ext4)\.vhdx$') {
    throw "Refusing to continue: VhdxPath must point to docker_data.vhdx or ext4.vhdx. Got: $VhdxPath"
}

Show-Report "Before ($Mode)"

if ($Mode -eq 'Check') {
    Write-Log "Check mode: nothing was deleted."
    Write-Log "If Build Cache RECLAIMABLE is large, run:  .\docker-cleanup.ps1 -Mode SafeClean"
    Write-Log "If docker_data.vhdx is much larger than what Docker reports using, run DeepCompact (as Administrator)."
    return
}

if ($Mode -eq 'SafeClean') {
    if (-not (Confirm-Step "Run safe cleanup now?")) { Write-Log "Cancelled by user."; return }
    Invoke-SafeClean
    Show-Report "After SafeClean"
    return
}

# ---- DeepCompact ----
$isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()
    ).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $isAdmin) { throw "DeepCompact needs Administrator. Right-click PowerShell > Run as administrator, then run again." }
if (-not (Test-Path -LiteralPath $VhdxPath)) { throw "VHDX not found: $VhdxPath" }
Write-Host ""
Write-Host "DeepCompact will: safe-clean, mark freed blocks (fstrim), CLOSE Docker Desktop and WSL,"
Write-Host "then compact the virtual disk so Windows gets the space back. Save your work first."
if (-not $Force) {
    $typed = Read-Host "Type COMPACT to continue"
    if ($typed -ne 'COMPACT') { Write-Log "Cancelled by user."; return }
}

Invoke-SafeClean

Write-Log "Marking freed blocks inside Docker's VM (fstrim)..."
& docker run --rm --privileged --pid=host alpine:3 nsenter -t 1 -m -- fstrim -v /var/lib/docker
if ($LASTEXITCODE -ne 0) { Write-Log "WARNING: fstrim did not succeed; compaction may return little space." }

Write-Log "Stopping Docker Desktop..."
& docker desktop stop 2>$null
if ($LASTEXITCODE -ne 0) {
    Write-Host "Could not stop Docker Desktop automatically. Please quit it from the system tray."
    Read-Host "Press Enter once Docker Desktop is fully closed"
}
Write-Log "Shutting down WSL..."
& wsl --shutdown
Start-Sleep -Seconds 5

# Prove nothing still holds the file before DiskPart touches it.
try {
    $stream = [IO.File]::Open($VhdxPath, 'Open', 'ReadWrite', 'None')
    $stream.Close()
} catch {
    throw "The VHDX file is still in use. Close Docker Desktop, run 'wsl --shutdown', then try again. Nothing was changed."
}

$diskpartScript = Join-Path $env:TEMP 'tikpulse-compact-vdisk.txt'
@"
select vdisk file="$VhdxPath"
attach vdisk readonly
compact vdisk
detach vdisk
exit
"@ | Set-Content -LiteralPath $diskpartScript -Encoding ASCII

try {
    Write-Log "Compacting $VhdxPath (this can take a few minutes)..."
    & diskpart /s $diskpartScript
    if ($LASTEXITCODE -ne 0) { throw "DiskPart exited with code $LASTEXITCODE" }
} finally {
    # Always try to detach, even if compact failed midway.
    @"
select vdisk file="$VhdxPath"
detach vdisk
exit
"@ | Set-Content -LiteralPath $diskpartScript -Encoding ASCII
    & diskpart /s $diskpartScript *> $null
    Remove-Item -LiteralPath $diskpartScript -Force -ErrorAction SilentlyContinue
}

Show-Report "After DeepCompact"
Write-Log "Done. Reopen Docker Desktop when you are ready; your containers, images and model volume were not deleted."
