<#
.SYNOPSIS
    Install ROGug Kit (rkit) CLI shim, config template, and optional tools on Windows.
.DESCRIPTION
    - Installs zero-Python fast-path `rkit.cmd` into %USERPROFILE%\.local\bin
    - Optionally compiles and installs native `rkit.exe` (<2 ms dispatch) with -Native
    - Copies `rkit\rkit.config.example.json` to %USERPROFILE%\.config\rkit\config.json if missing
    - Optionally installs `configs\ripgreprc.example` to %USERPROFILE%\.ripgreprc with -InstallRipgrepConfig
    - Optionally appends %USERPROFILE%\.local\bin to User PATH with -AddToPath
#>
[CmdletBinding()]
param(
    [string]$BinDir = "",
    [string]$ConfigDir = "",
    [string]$PythonPath = "",
    [switch]$Native,
    [switch]$InstallRipgrepConfig,
    [switch]$AddToPath,
    [switch]$ForceConfig
)

$ErrorActionPreference = "Stop"

$RepoRoot = $PSScriptRoot
$RkitPy = Join-Path $RepoRoot "rkit\rkit.py"
$ExampleConfig = Join-Path $RepoRoot "rkit\rkit.config.example.json"
$RipgrepExample = Join-Path $RepoRoot "configs\ripgreprc.example"
$NativeBuilder = Join-Path $RepoRoot "rkit\native\build-native.ps1"

if (-not (Test-Path $RkitPy)) {
    throw "Cannot find rkit.py at $RkitPy"
}

if (-not $BinDir) {
    $BinDir = Join-Path $env:USERPROFILE ".local\bin"
}
if (-not $ConfigDir) {
    $ConfigDir = Join-Path $env:USERPROFILE ".config\rkit"
}

# Resolve Python 3.12+ executable
if (-not $PythonPath) {
    $pyCmd = Get-Command python.exe -ErrorAction SilentlyContinue
    if ($pyCmd) {
        $PythonPath = $pyCmd.Source
    } else {
        $pyLauncher = Get-Command py.exe -ErrorAction SilentlyContinue
        if ($pyLauncher) {
            $resolved = (& py.exe -3 -c "import sys; print(sys.executable)" 2>$null | Select-Object -First 1)
            if ($resolved -and (Test-Path $resolved.Trim())) {
                $PythonPath = $resolved.Trim()
            }
        }
    }
}

if (-not $PythonPath -or -not (Test-Path $PythonPath)) {
    throw "Python 3.12+ not found on PATH. Install Python 3.12+ or pass -PythonPath."
}

$pyVer = (& $PythonPath -I -S -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')" 2>$null | Select-Object -First 1)
if (-not $pyVer) {
    throw "Failed to execute Python at $PythonPath"
}
$verParts = $pyVer.Trim().Split(".")
if ([int]$verParts[0] -lt 3 -or ([int]$verParts[0] -eq 3 -and [int]$verParts[1] -lt 11)) {
    Write-Warning "Detected Python $pyVer. Python 3.12+ is recommended (tomllib requires 3.11+)."
}

New-Item -ItemType Directory -Path $BinDir -Force | Out-Null
New-Item -ItemType Directory -Path $ConfigDir -Force | Out-Null

# 1. Install zero-Python fast-path rkit.cmd shim
$InstalledCmd = Join-Path $BinDir "rkit.cmd"
$cmdLines = @(
    "@echo off",
    "setlocal",
    'set "SUB=%~1"',
    'if /i "%SUB%"=="grep" goto :fast_rg',
    'if /i "%SUB%"=="rg" goto :fast_rg',
    'if /i "%SUB%"=="files" goto :fast_fd',
    'if /i "%SUB%"=="fd" goto :fast_fd',
    ('"' + $PythonPath + '" -I -S "' + $RkitPy + '" %*'),
    "exit /b %errorlevel%",
    "",
    ":fast_rg",
    "shift",
    'set "ARGS="',
    ":rg_loop",
    "set _A=%1",
    "if not defined _A goto :rg_run",
    "set ARGS=%ARGS% %1",
    "shift",
    "goto :rg_loop",
    ":rg_run",
    'rg --smart-case --no-heading --line-number --color=never --max-columns=400 --max-columns-preview --mmap --glob "!.git/*" --glob "!node_modules/*" --glob "!__pycache__/*" --glob "!*.min.js" --glob "!*.lock" --glob "!*.guard"%ARGS%',
    "exit /b %errorlevel%",
    "",
    ":fast_fd",
    "shift",
    'set "ARGS="',
    ":fd_loop",
    "set _A=%1",
    "if not defined _A goto :fd_run",
    "set ARGS=%ARGS% %1",
    "shift",
    "goto :fd_loop",
    ":fd_run",
    "fd --type f --color=never --exclude .git --exclude node_modules --exclude __pycache__%ARGS%",
    "exit /b %errorlevel%"
)
$cmdContent = ($cmdLines -join "`n") + "`n"
[System.IO.File]::WriteAllText($InstalledCmd, $cmdContent, [System.Text.UTF8Encoding]::new($false))
Write-Host "[OK] Installed shim: $InstalledCmd (Python $pyVer)"

# 2. Optional native rkit.exe (<2 ms dispatch)
if ($Native) {
    if (Test-Path $NativeBuilder) {
        $InstalledExe = Join-Path $BinDir "rkit.exe"
        try {
            & $NativeBuilder -OutputPath $InstalledExe -DefaultPython $PythonPath -DefaultScript $RkitPy
            Write-Host "[OK] Installed native launcher: $InstalledExe"
        } catch {
            Write-Warning "Native build skipped: $($_.Exception.Message)"
        }
    } else {
        Write-Warning "Native builder not found: $NativeBuilder"
    }
}

# 3. Copy example config if missing (or -ForceConfig)
$TargetConfig = Join-Path $ConfigDir "config.json"
if (Test-Path $ExampleConfig) {
    if ($ForceConfig -or -not (Test-Path $TargetConfig)) {
        Copy-Item -Path $ExampleConfig -Destination $TargetConfig -Force
        Write-Host "[OK] Created config: $TargetConfig"
    } else {
        Write-Host "[SKIP] Existing config preserved: $TargetConfig"
    }
}

# 4. Optionally install .ripgreprc
if ($InstallRipgrepConfig) {
    $TargetRg = Join-Path $env:USERPROFILE ".ripgreprc"
    if (Test-Path $RipgrepExample) {
        if (-not (Test-Path $TargetRg)) {
            Copy-Item -Path $RipgrepExample -Destination $TargetRg
            Write-Host "[OK] Installed ripgrep config: $TargetRg"
        } else {
            Write-Host "[SKIP] Existing .ripgreprc preserved: $TargetRg"
        }
        Write-Host "Tip: Set RIPGREP_CONFIG_PATH=$TargetRg in User Environment Variables."
    } else {
        Write-Warning "Ripgrep example not found at $RipgrepExample"
    }
}

# 5. Check or update User PATH
$userPath = [Environment]::GetEnvironmentVariable("Path", "User")
$pathEntries = @()
if ($userPath) {
    $pathEntries = $userPath.Split(";") | Where-Object { $_.Trim() -ne "" }
}
$alreadyInPath = $false
foreach ($entry in $pathEntries) {
    if ($entry.TrimEnd("\").Equals($BinDir.TrimEnd("\"), [System.StringComparison]::OrdinalIgnoreCase)) {
        $alreadyInPath = $true
        break
    }
}

if (-not $alreadyInPath) {
    if ($AddToPath) {
        $newPath = ($pathEntries + $BinDir) -join ";"
        [Environment]::SetEnvironmentVariable("Path", $newPath, "User")
        Write-Host "[OK] Added $BinDir to User PATH. Restart your terminal to apply."
    } else {
        Write-Host "[INFO] $BinDir is not on User PATH. Re-run with -AddToPath or add it manually."
    }
} else {
    Write-Host "[OK] $BinDir is already on User PATH."
}

# Smoke check
& $InstalledCmd --version
