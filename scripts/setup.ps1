#Requires -Version 5.1
<#
.SYNOPSIS
    One-command Windows developer onboarding for gg-selling-ez.
.DESCRIPTION
    Installs Git, Docker Desktop (for Redis + Mailpit), mise (+ uv, bun, node,
    infisical, lefthook, supabase, vale), backend Python virtualenv, frontend
    dependencies (when present), git hooks, and runs `infisical login` so
    `mise run dev` works with zero friction.
.EXAMPLE
    powershell -ExecutionPolicy Bypass -File .\scripts\setup.ps1
#>

$ErrorActionPreference = "Stop"

function Write-Step($msg) { Write-Host "`n==> $msg" -ForegroundColor Cyan }
function Write-Ok($msg)   { Write-Host "[OK] $msg" -ForegroundColor Green }
function Write-Warn($msg) { Write-Host "[!]  $msg" -ForegroundColor Yellow }
function Write-Err($msg)  { Write-Host "[X]  $msg" -ForegroundColor Red }

function Invoke-NativeCommand($Command) {
    # Windows PowerShell 5.1 raises a terminating NativeCommandError when a
    # native command writes to stderr while $ErrorActionPreference is Stop.
    # Relax the preference only for the duration of the command, then restore
    # it, and return the command's exit code.
    $previousEap = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    try {
        & $Command
    } finally {
        $ErrorActionPreference = $previousEap
    }
    return $LASTEXITCODE
}

function Get-SmartAppControlState {
    # VerifiedAndReputablePolicyState: 0 = off, 1 = enforced, 2 = evaluation.
    # Return 0 when the value/key is missing so callers never throw.
    try {
        $state = (Get-ItemProperty -Path 'HKLM:\SYSTEM\CurrentControlSet\Control\CI\Policy' `
                    -Name VerifiedAndReputablePolicyState -ErrorAction Stop).VerifiedAndReputablePolicyState
    } catch {
        return 0
    }
    if ($state -isnot [int]) { return 0 }
    return $state
}

function Refresh-Path {
    $machinePath = [Environment]::GetEnvironmentVariable("Path", "Machine")
    $userPath    = [Environment]::GetEnvironmentVariable("Path", "User")
    $extraPaths  = @(
        "$env:LOCALAPPDATA\mise\shims",
        "$env:USERPROFILE\.local\share\mise\shims",
        "$env:LOCALAPPDATA\Programs\mise\bin",
        "$env:ProgramFiles\Docker\Docker\resources\bin"
    ) | Where-Object { Test-Path $_ }
    $combined = ($extraPaths + $userPath + $machinePath) -join ";"
    $env:Path = $combined
}

function Ensure-UserPathEntry($entry) {
    if (-not (Test-Path $entry)) { return }
    $currentUserPath = [Environment]::GetEnvironmentVariable("Path", "User")
    $parts = @()
    if ($currentUserPath) { $parts = $currentUserPath -split ";" }
    if ($parts -notcontains $entry) {
        $newPath = if ($currentUserPath) { "$entry;$currentUserPath" } else { $entry }
        [Environment]::SetEnvironmentVariable("Path", $newPath, "User")
        Write-Ok "Added $entry to User PATH"
    }
}

function Install-WingetPackage($id, $name) {
    Write-Warn "$name not found - installing via winget ($id)..."
    winget install --id $id -e --source winget --accept-package-agreements --accept-source-agreements
    $wingetExit = $LASTEXITCODE
    Refresh-Path
    # 0x8A15002B (-1978335189) means the package is already installed and no
    # upgrade is available. That is not a failure, so do not abort on it.
    if ($wingetExit -ne 0 -and $wingetExit -ne -1978335189) {
        throw "winget failed to install $name ($id). Exit code: $wingetExit"
    }
    Write-Ok "$name installed"
}

$RepoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $RepoRoot

# Pick up tools that are already installed but missing from this session's PATH.
Refresh-Path

Write-Host "gg-selling-ez - Windows One-Command Setup" -ForegroundColor White
Write-Host "Repo root: $RepoRoot"

# --- 0. Smart App Control preflight ------------------------------------------
# Smart App Control silently blocks unsigned executables. mise, uv, bun and
# supabase ship unsigned Windows binaries, so without this check the script
# dies later with "An Application Control policy has blocked this file".
if ((Get-SmartAppControlState) -eq 1) {
    Write-Host ""
    Write-Err "Windows Smart App Control is ON and blocks unsigned developer tools."
    Write-Warn "mise.exe, uv, bun, node (via mise) and supabase are unsigned, so this setup cannot work while it is enforced."
    Write-Host ""
    Write-Host "Fix this first:" -ForegroundColor Yellow
    Write-Host "  1. Open Windows Security -> App & browser control -> Smart App Control settings"
    Write-Host "  2. Set Smart App Control to Off"
    Write-Host "  3. Re-run this script (restart Windows if mise is still blocked afterwards)"
    Write-Host ""
    Write-Host "On Windows 11 24H2+/build 26200 with the April 2026 update or later,"
    Write-Host "Smart App Control can be turned back on later without reinstalling Windows."
    exit 1
}

# --- 1. winget ---------------------------------------------------------------
Write-Step "1/9 Checking winget"
if (-not (Get-Command winget -ErrorAction SilentlyContinue)) {
    Write-Err "winget is required. Install 'App Installer' from the Microsoft Store and re-run this script."
    exit 1
}
Write-Ok "winget $(winget --version)"

# --- 2. Git ------------------------------------------------------------------
Write-Step "2/9 Checking Git"
if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
    Install-WingetPackage "Git.Git" "Git"
}
Write-Ok "$(git --version)"

# --- 3. Docker Desktop (runs Redis + Mailpit on Windows) ---------------------
Write-Step "3/9 Checking Docker Desktop (required for local Redis & Mailpit on Windows)"
if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
    Install-WingetPackage "Docker.DockerDesktop" "Docker Desktop"
}
if (Get-Command docker -ErrorAction SilentlyContinue) {
    Write-Ok "$(docker --version)"
    docker info *> $null
    if ($LASTEXITCODE -ne 0) {
        $dockerExe = "$env:ProgramFiles\Docker\Docker\Docker Desktop.exe"
        if (Test-Path $dockerExe) {
            Write-Warn "Starting Docker Desktop..."
            Start-Process $dockerExe | Out-Null
            Write-Host "Waiting for Docker daemon" -NoNewline
            for ($i = 0; $i -lt 15; $i++) {
                Start-Sleep -Seconds 2
                docker info *> $null
                if ($LASTEXITCODE -eq 0) {
                    Write-Host ""
                    Write-Ok "Docker daemon is running"
                    break
                }
                Write-Host "." -NoNewline
            }
            if ($LASTEXITCODE -ne 0) {
                Write-Host ""
                Write-Warn "Docker Desktop is still starting (or needs WSL2/reboot on first install). Start Docker Desktop before running 'mise run dev'."
            }
        } else {
            Write-Warn "Docker daemon is not running. Start Docker Desktop before running 'mise run dev'."
        }
    } else {
        Write-Ok "Docker daemon is running"
    }
}

# --- 4. mise + PowerShell Integration ----------------------------------------
Write-Step "4/9 Checking mise"
if (-not (Get-Command mise -ErrorAction SilentlyContinue)) {
    Install-WingetPackage "jdx.mise" "mise"
}
Refresh-Path
Write-Ok "mise $(mise --version | Select-Object -First 1)"

# Add mise activation to PowerShell $PROFILE idempotently
$profileDir = Split-Path -Parent $PROFILE
if (-not (Test-Path $profileDir)) {
    New-Item -ItemType Directory -Path $profileDir -Force | Out-Null
}
if (-not (Test-Path $PROFILE)) {
    New-Item -ItemType File -Path $PROFILE -Force | Out-Null
}
$activateLine = 'mise activate pwsh | Out-String | Invoke-Expression'
$profileContent = Get-Content -Path $PROFILE -Raw -ErrorAction SilentlyContinue
if (-not $profileContent -or ($profileContent -notmatch [regex]::Escape("mise activate pwsh"))) {
    Add-Content -Path $PROFILE -Value "`n# mise runtime manager`n$activateLine"
    Write-Ok "Added mise activation to $PROFILE"
}

# --- 5. Install mise.toml toolchain ------------------------------------------
Write-Step "5/9 Installing mise toolchain (uv, bun, node, infisical, lefthook, supabase)"
mise trust "$RepoRoot\mise.toml"
mise install --yes
mise reshim
Ensure-UserPathEntry "$env:LOCALAPPDATA\mise\shims"
Ensure-UserPathEntry "$env:USERPROFILE\.local\share\mise\shims"
Refresh-Path
mise activate pwsh | Out-String | Invoke-Expression
Write-Ok "All mise.toml tools installed"

# --- 6. Backend Python environment -------------------------------------------
Write-Step "6/9 Syncing backend Python environment (uv sync)"
Push-Location "$RepoRoot\backend"
try {
    uv sync
    if ($LASTEXITCODE -ne 0) { throw "uv sync failed" }
} finally {
    Pop-Location
}
Write-Ok "Backend virtualenv ready at backend\.venv"

# --- 7. Frontend dependencies ------------------------------------------------
Write-Step "7/9 Checking frontend dependencies"
if (Test-Path "$RepoRoot\frontend\package.json") {
    Push-Location "$RepoRoot\frontend"
    try {
        bun install
        if ($LASTEXITCODE -ne 0) { throw "bun install failed" }
    } finally {
        Pop-Location
    }
    Write-Ok "Frontend dependencies installed"
} else {
    Write-Warn "No frontend\package.json yet (awaiting React/Next.js scaffold) - skipping bun install"
}

# --- 8. Git hooks (Lefthook) -------------------------------------------------
Write-Step "8/9 Installing git hooks (lefthook)"
mise run hooks:install
Write-Ok "Lefthook pre-commit & pre-push hooks installed"

# --- 9. Infisical authentication ---------------------------------------------
Write-Step "9/9 Checking Infisical authentication"
# Use 'login status' for the probe: unlike 'infisical run', it never triggers
# an interactive login flow, so it cannot block when output is redirected.
$infisicalExit = Invoke-NativeCommand { infisical login status *> $null }
if ($infisicalExit -eq 0) {
    Write-Ok "Infisical is already authenticated for this project"
} else {
    Write-Warn "Infisical login required (this unlocks shared dev secrets for Backend & Frontend)."
    Write-Host "A browser window will open. Finish the login, then return here." -ForegroundColor Yellow
    # Run login directly so its prompt and browser URL stay visible. Do not
    # pipe it to Out-Null or through a capturing helper.
    $loginEap = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    try {
        infisical login
    } finally {
        $ErrorActionPreference = $loginEap
    }
    $infisicalExit = Invoke-NativeCommand { infisical login status *> $null }
    if ($infisicalExit -eq 0) {
        Write-Ok "Infisical authenticated. Ask Terry to confirm your team access if secrets are empty."
    } else {
        Write-Warn "Infisical login did not complete. Run 'infisical login' manually, then ask Terry to verify your team access in Infisical."
    }
}

# --- Summary -----------------------------------------------------------------
# Informational only: never abort if a tool prints notices on stderr (for
# example the Supabase CLI update message).
$ErrorActionPreference = "Continue"
Write-Host "`n============================================================" -ForegroundColor Green
Write-Host "  Setup complete!" -ForegroundColor Green
Write-Host "============================================================" -ForegroundColor Green
Write-Host "Installed versions:"
Write-Host "  - mise:      $(mise --version 2>$null | Select-Object -Last 1)"
Write-Host "  - uv:        $(uv --version 2>$null)"
Write-Host "  - bun:       $(bun --version 2>$null)"
Write-Host "  - node:      $(node --version 2>$null)"
Write-Host "  - infisical: $(infisical --version 2>$null | Select-Object -First 1)"
Write-Host "  - lefthook:  $(lefthook version 2>$null)"
Write-Host "  - supabase:  $(supabase --version 2>$null)"
Write-Host "  - docker:    $(docker --version 2>$null)"
Write-Host "`nNext steps:"
Write-Host "  1. Open a NEW PowerShell window (so PATH & profile reload)"
Write-Host "  2. Make sure Docker Desktop is running (needed for Redis & Mailpit)"
Write-Host "  3. Start the full stack:        mise run dev" -ForegroundColor White
Write-Host "     - Backend API + Swagger:     http://localhost:8000/docs"
Write-Host "     - Local email sink (Mailpit):http://localhost:8025"
Write-Host "     - Frontend (once scaffolded):http://localhost:3000`n"
