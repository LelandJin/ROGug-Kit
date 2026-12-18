<#
.SYNOPSIS
    Applies UTF-8, telemetry opt-out, ripgrep defaults, and Dev Drive cache offload
    environment variables to the current Windows user profile (HKCU:\Environment).

.DESCRIPTION
    Designed for Windows PowerShell 5.1+ on developer workstations with a dedicated
    ReFS Dev Drive (<DEV_DRIVE>). Automatically backs up existing user environment
    variables to JSON before applying any changes.

.PARAMETER DevDrive
    Drive letter root of your Dev Drive (e.g. "E:" or "F:"). Must be supplied
    explicitly unless -SkipCacheOffload is set.

.PARAMETER DryRun
    Preview planned HKCU environment variable changes without modifying the registry.

.PARAMETER SkipCacheOffload
    Only apply UTF-8, telemetry opt-out, and RIPGREP_CONFIG_PATH settings; skip
    redirecting package/compiler caches onto <DEV_DRIVE>.

.EXAMPLE
    .\windows-env.example.ps1 -DevDrive "E:" -DryRun

.EXAMPLE
    .\windows-env.example.ps1 -DevDrive "E:"
#>
[CmdletBinding()]
param(
    [string]$DevDrive = "<DEV_DRIVE>",
    [switch]$DryRun,
    [switch]$SkipCacheOffload
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

# Core UTF-8, unbuffered I/O, telemetry opt-out, and global ripgrep defaults
$vars = [ordered]@{
    "PYTHONUTF8"                  = "1"
    "PYTHONIOENCODING"            = "utf-8"
    "PYTHONUNBUFFERED"            = "1"
    "POWERSHELL_TELEMETRY_OPTOUT" = "1"
    "DOTNET_CLI_TELEMETRY_OPTOUT" = "1"
    "RIPGREP_CONFIG_PATH"         = (Join-Path $env:USERPROFILE ".ripgreprc")
}

if (-not $SkipCacheOffload) {
    if ($DevDrive -eq "<DEV_DRIVE>" -or $DevDrive -notmatch '^[A-Za-z]:$') {
        throw "Pass a valid Dev Drive root via -DevDrive (for example: -DevDrive 'E:'), or use -SkipCacheOffload."
    }
    $drv = $DevDrive.TrimEnd('\')

    # Offload high-churn package, compiler, and model caches from OS drive (C:) to ReFS Dev Drive
    $cacheVars = [ordered]@{
        "UV_CACHE_DIR"          = "$drv\dev\cache\uv"
        "UV_TOOL_DIR"           = "$drv\dev\uv\tools"
        "UV_PYTHON_INSTALL_DIR" = "$drv\dev\uv\python"
        "PIP_CACHE_DIR"         = "$drv\dev\cache\pip"
        "NPM_CONFIG_CACHE"      = "$drv\dev\cache\npm"
        "PNPM_HOME"             = "$drv\dev\cache\pnpm"
        "GOPATH"                = "$drv\dev\go"
        "GOMODCACHE"            = "$drv\dev\cache\go-mod"
        "GOCACHE"               = "$drv\dev\cache\go-build"
        "CARGO_HOME"            = "$drv\dev\tools\rust\cargo"
        "RUSTUP_HOME"           = "$drv\dev\tools\rust\rustup"
        "HF_HOME"               = "$drv\dev\cache\huggingface"
        "CCACHE_DIR"            = "$drv\dev\cache\ccache"
        "CCACHE_MAXSIZE"        = "8G"
    }
    foreach ($k in $cacheVars.Keys) {
        $vars[$k] = $cacheVars[$k]
    }
}

if ($DryRun) {
    Write-Output "[DRY-RUN] Would set the following HKCU user environment variables:"
    foreach ($k in $vars.Keys) {
        $cur = [Environment]::GetEnvironmentVariable($k, "User")
        Write-Output ("  {0} = {1}  (current: {2})" -f $k, $vars[$k], $(if ($null -eq $cur) { "<unset>" } else { $cur }))
    }
    exit 0
}

# Create a timestamped backup of current User environment variables before mutating
$backupDir = Join-Path $env:USERPROFILE ".config\rkit\backups"
if (-not (Test-Path $backupDir)) {
    New-Item -ItemType Directory -Path $backupDir -Force | Out-Null
}
$ts = Get-Date -Format "yyyyMMdd_HHmmss"
$backupFile = Join-Path $backupDir ("hkcu_env_{0}.json" -f $ts)
$existing = [ordered]@{}
[Environment]::GetEnvironmentVariables("User").GetEnumerator() |
    Sort-Object Name |
    ForEach-Object { $existing[$_.Name] = $_.Value }
$existing | ConvertTo-Json -Depth 3 | Set-Content -Path $backupFile -Encoding UTF8
Write-Output ("Backed up existing HKCU environment to: {0}" -f $backupFile)

foreach ($k in $vars.Keys) {
    [Environment]::SetEnvironmentVariable($k, $vars[$k], "User")
    Write-Output ("Set {0} = {1}" -f $k, $vars[$k])
}

Write-Output ""
Write-Output "Done. Open a new terminal session (or restart running IDE/agent processes) to pick up the updated environment."
