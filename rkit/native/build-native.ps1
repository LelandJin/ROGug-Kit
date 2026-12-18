<#
.SYNOPSIS
    Compile the ultra-light native rkit launcher (rkit.exe) from rkit_fast.c.
.DESCRIPTION
    Builds rkit_fast.c with gcc (MinGW-w64), clang, or MSVC cl for <2 ms
    zero-Python dispatch on `rkit grep`/`rkit rg` and `rkit files`/`rkit fd`.
#>
[CmdletBinding()]
param(
    [string]$OutputPath = "",
    [ValidateSet("auto", "gcc", "clang", "cl")]
    [string]$Compiler = "auto",
    [string]$DefaultPython = "",
    [string]$DefaultScript = ""
)

$ErrorActionPreference = "Stop"
$NativeDir = $PSScriptRoot
$SourceFile = Join-Path $NativeDir "rkit_fast.c"

if (-not (Test-Path $SourceFile)) {
    throw "Source file not found: $SourceFile"
}

if (-not $OutputPath) {
    $OutputPath = Join-Path $NativeDir "rkit.exe"
}
$OutDir = Split-Path -Parent $OutputPath
if ($OutDir -and -not (Test-Path $OutDir)) {
    New-Item -ItemType Directory -Path $OutDir -Force | Out-Null
}

function Convert-CStringDefine {
    param([string]$Value)
    # Use forward slashes (valid Win32 API paths) and escape quotes for PS 5.1 argv passing
    $norm = $Value.Replace('\', '/').Replace('"', '\"')
    return '\"' + $norm + '\"'
}

$selected = $Compiler
if ($selected -eq "auto") {
    foreach ($cand in @("gcc", "clang", "cl")) {
        if (Get-Command $cand -ErrorAction SilentlyContinue) {
            $selected = $cand
            break
        }
    }
}

if ($selected -eq "auto") {
    throw "No C compiler found on PATH (tried gcc, clang, cl). rkit.cmd still provides zero-Python dispatch."
}

$defines = @()
if ($DefaultScript) {
    $defines += ("-DRKIT_DEFAULT_SCRIPT=" + (Convert-CStringDefine $DefaultScript))
}
if ($DefaultPython) {
    $defines += ("-DRKIT_DEFAULT_PYTHON=" + (Convert-CStringDefine $DefaultPython))
}

$sw = [System.Diagnostics.Stopwatch]::StartNew()
if ($selected -eq "gcc") {
    $argsList = @("-O2", "-Wall", "-Wextra", "-s") + $defines + @($SourceFile, "-lshell32", "-o", $OutputPath)
    & gcc @argsList
} elseif ($selected -eq "clang") {
    $argsList = @("-O2", "-Wall", "-Wextra") + $defines + @($SourceFile, "-lshell32", "-o", $OutputPath)
    & clang @argsList
} elseif ($selected -eq "cl") {
    $clDefines = @()
    if ($DefaultScript) {
        $clDefines += ("/DRKIT_DEFAULT_SCRIPT=" + (Convert-CStringDefine $DefaultScript))
    }
    if ($DefaultPython) {
        $clDefines += ("/DRKIT_DEFAULT_PYTHON=" + (Convert-CStringDefine $DefaultPython))
    }
    $argsList = @("/nologo", "/O2", "/W4") + $clDefines + @($SourceFile, "shell32.lib", "/Fe:$OutputPath")
    & cl @argsList
}

if ($LASTEXITCODE -ne 0 -or -not (Test-Path $OutputPath)) {
    throw "Compilation failed using $selected (exit code $LASTEXITCODE)."
}
$sw.Stop()

$sizeKb = [math]::Round((Get-Item $OutputPath).Length / 1KB, 1)
Write-Host "Built $OutputPath ($sizeKb KB) with $selected in $($sw.ElapsedMilliseconds) ms."
