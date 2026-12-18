@echo off
setlocal
set "SUB=%~1"
if /i "%SUB%"=="grep" goto :fast_rg
if /i "%SUB%"=="rg" goto :fast_rg
if /i "%SUB%"=="files" goto :fast_fd
if /i "%SUB%"=="fd" goto :fast_fd

set "RKIT_SCRIPT=%~dp0rkit.py"
if defined RKIT_PY set "RKIT_SCRIPT=%RKIT_PY%"
if defined RKIT_PYTHON (
  "%RKIT_PYTHON%" -I -S "%RKIT_SCRIPT%" %*
  exit /b %errorlevel%
)
python -I -S "%RKIT_SCRIPT%" %*
exit /b %errorlevel%

:fast_rg
shift
set "ARGS="
:rg_loop
set _A=%1
if not defined _A goto :rg_run
set ARGS=%ARGS% %1
shift
goto :rg_loop
:rg_run
rg --smart-case --no-heading --line-number --color=never --max-columns=400 --max-columns-preview --mmap --glob "!.git/*" --glob "!node_modules/*" --glob "!__pycache__/*" --glob "!*.min.js" --glob "!*.lock" --glob "!*.guard"%ARGS%
exit /b %errorlevel%

:fast_fd
shift
set "ARGS="
:fd_loop
set _A=%1
if not defined _A goto :fd_run
set ARGS=%ARGS% %1
shift
goto :fd_loop
:fd_run
fd --type f --color=never --exclude .git --exclude node_modules --exclude __pycache__%ARGS%
exit /b %errorlevel%
