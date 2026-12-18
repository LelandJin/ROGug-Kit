# Cross-Agent Tool-Call Telemetry & `rkit` A/B Benchmark Report

> **Dataset:** Complete read-only audit across **4 local AI coding agent ecosystems** on a reference Windows 11 + WSL2 workstation (AMD Ryzen 9 9950X3D2 16C/32T, RTX 5090 32 GB, 48 GB DDR5-6000, PCIe 5.0 NVMe + ReFS Dev Drive).
> **Totals:** **663 sessions** · **31,671 tool calls** · **57 unique activated skills** (out of 489 deduplicated skills installed).
> **Privacy note:** All personal paths, hostnames, private repository names, and credentials have been removed.

---

## 1. Executive Overview

| Agent Platform | Sanitized Telemetry Source | Sessions Scanned | Total Tool Calls | Activated Skills |
| :--- | :--- | ---: | ---: | ---: |
| **Antigravity** | `~/.gemini/antigravity/brain/*/transcript.jsonl` | 144 | 9,300 | 14 |
| **Codex** | `~/.codex/thread_history_1.sqlite` | 312 | 8,876 | 17 |
| **DSH (DeepSeek Harness)** | `<DEV_DRIVE>\.dsh\session-search.db` | 109 | 8,670 | 1 |
| **Hermes** | `<DEV_DRIVE>\dev\hermes\state.db` | 98 | 4,825 | 27 |
| **Total** | **4 local agent ecosystems** | **663** | **31,671** | **57 unique** |

### Why `rkit` Was Built From This Data

1. **49.9% of all agent tool calls (15,796 / 31,671) are shell/terminal commands.** Optimizing shell startup, output density, quoting safety, and native file/code search yields the single highest speedup across every agent platform.
2. **Code search and file discovery are heavily invoked but frequently crippled by slow PowerShell cmdlets.** `Get-ChildItem` (2,508 invocations) and `Select-String` (748 invocations) are orders of magnitude slower than native Rust `rg` and `fd`, and waste context tokens walking `.git/` and `node_modules/`.
3. **~21% of verified Antigravity tool failures come from Windows PowerShell 5.1 quoting, inline script syntax, BOM/UTF-16LE encoding, and legacy alias friction.** Replacing ad-hoc `python -c` / `node -e` / raw `wsl.exe` / `Invoke-RestMethod` one-liners with purpose-built `rkit` subcommands removes these failure modes at the source.

---

## 2. Highest-Frequency Tool Calls (Cross-Agent & Per-Agent)

### 2.1 Functional Tool Families (Unified Across All 4 Agents)

| Rank | Functional Category | Total Calls | Key Contributing Tools |
| ---: | :--- | ---: | :--- |
| 1 | **Shell / Terminal Execution** | **15,796** | Codex:`commandExecution` (6,329), DSH:`pwsh` (3,997), Antigravity:`run_command` (3,163), Hermes:`terminal` (2,086) |
| 2 | **File Read / View** | **3,630** | Antigravity:`read_file` (1,644), DSH:`read` (996), Hermes:`read_file` (826), DSH:`run_code->tools.read` (135) |
| 3 | **Swarm / Multi-Agent Coordination** | **2,188** | Antigravity:`read_board` (1,097), Antigravity:`swarm_wait` (580), Antigravity:`post_message` (269), Antigravity:`swarm` (193) |
| 4 | **File Edit / Write / Patch** | **2,042** | DSH:`write` (490), Antigravity:`edit_file` (377), DSH:`edit` (346), Codex:`fileChange` (267) |
| 5 | **Web Search & Fetch** | **1,469** | Codex:`webSearch` (889), Antigravity:`search_web` (422), Hermes:`web_search` (113), Hermes:`web_extract` (40) |
| 6 | **Code / File Search (`grep` / `rg` / `glob`)** | **1,441** | Hermes:`search_files` (656), DSH:`grep` (496), DSH:`glob` (210), DSH:`run_code->tools.grep` (71) |
| 7 | **MCP / Code REPL Execution** | **1,227** | Codex:`mcp:node_repl/js` (632), DSH:`run_code` (412), Hermes:`execute_code` (183) |
| 8 | **Browser / Computer Use** | **499** | Codex:`mcp:cua_repl/js` (370), Antigravity:`webview_browser` (111), Hermes:`browser_exec` (18) |
| 9 | **Skill Inspection & Management** | **403** | Hermes:`skill_view` (310), DSH:`skill` (63), Hermes:`skill_manage` (30) |

### 2.2 Antigravity Top 20 Tool Calls (with Failure Rates)

| Rank | Tool | Calls | Share | Failures | Failure Rate |
| ---: | :--- | ---: | ---: | ---: | ---: |
| 1 | `run_command` | 3,163 | 34.0% | 334 | 10.6% |
| 2 | `read_file` | 1,644 | 17.7% | 30 | 1.8% |
| 3 | `read_board` | 1,097 | 11.8% | 0 | 0.0% |
| 4 | `swarm_wait` | 580 | 6.2% | 0 | 0.0% |
| 5 | `update_focus` | 511 | 5.5% | 0 | 0.0% |
| 6 | `search_web` | 422 | 4.5% | 6 | 1.4% |
| 7 | `edit_file` | 377 | 4.1% | 10 | 2.7% |
| 8 | `post_message` | 269 | 2.9% | 0 | 0.0% |
| 9 | `manage_task` | 225 | 2.4% | 8 | 3.6% |
| 10 | `write_file` | 224 | 2.4% | 3 | 1.3% |
| 11 | `update_steps` | 202 | 2.2% | 0 | 0.0% |
| 12 | `swarm` | 193 | 2.1% | 2 | 1.0% |
| 13 | `webview_browser` | 111 | 1.2% | 12 | 10.8% |
| 14 | `exit_plan_mode` | 84 | 0.9% | 1 | 1.2% |
| 15 | `schedule` | 45 | 0.5% | 0 | 0.0% |
| 16 | `view_file` | 29 | 0.3% | 0 | 0.0% |
| 17 | `send_message` | 25 | 0.3% | 0 | 0.0% |
| 18 | `enter_plan_mode` | 23 | 0.2% | 0 | 0.0% |
| 19 | `ask_question` | 18 | 0.2% | 0 | 0.0% |
| 20 | `list_plugin_accounts` | 12 | 0.1% | 0 | 0.0% |

### 2.3 Codex Top 15 Tool / Execution Items

| Rank | Tool / Item | Calls | Share | Failures |
| ---: | :--- | ---: | ---: | ---: |
| 1 | `commandExecution` | 6,329 | 71.3% | 778 |
| 2 | `webSearch` | 889 | 10.0% | 0 |
| 3 | `mcp:node_repl/js` | 632 | 7.1% | 100 |
| 4 | `mcp:cua_repl/js` | 370 | 4.2% | 66 |
| 5 | `fileChange` | 267 | 3.0% | 0 |
| 6 | `imageView` | 63 | 0.7% | 0 |
| 7 | `mcp:codex_app/update_running_summary` | 62 | 0.7% | 2 |
| 8 | `mcp:codex_apps/chatgpt_space.create_page` | 46 | 0.5% | 1 |
| 9 | `mcp:codex_apps/chatgpt_space.move_page` | 39 | 0.4% | 2 |
| 10 | `mcp:codex_apps/github.fetch_file` | 20 | 0.2% | 9 |
| 11 | `mcp:rea/analyze_function` | 19 | 0.2% | 2 |
| 12 | `mcp:codex_apps/chatgpt_space.list_pages` | 16 | 0.2% | 0 |
| 13 | `mcp:codex_app/wait_threads` | 14 | 0.2% | 0 |
| 14 | `mcp:codex_app/list_threads` | 11 | 0.1% | 0 |
| 15 | `mcp:codex_app/load_workspace_dependencies` | 9 | 0.1% | 0 |

### 2.4 Hermes Top 15 Tool Calls

| Rank | Tool | Calls | Share | Failures |
| ---: | :--- | ---: | ---: | ---: |
| 1 | `terminal` | 2,086 | 43.2% | 231 |
| 2 | `read_file` | 826 | 17.1% | 8 |
| 3 | `search_files` | 656 | 13.6% | 9 |
| 4 | `skill_view` | 310 | 6.4% | 0 |
| 5 | `tool_call` | 198 | 4.1% | 3 |
| 6 | `execute_code` | 183 | 3.8% | 15 |
| 7 | `web_search` | 113 | 2.3% | 0 |
| 8 | `patch` | 106 | 2.2% | 7 |
| 9 | `write_file` | 101 | 2.1% | 5 |
| 10 | `tool_describe` | 68 | 1.4% | 0 |
| 11 | `web_extract` | 40 | 0.8% | 0 |
| 12 | `tool_search` | 38 | 0.8% | 0 |
| 13 | `skill_manage` | 30 | 0.6% | 6 |
| 14 | `vision_analyze` | 20 | 0.4% | 5 |
| 15 | `browser_exec` | 18 | 0.4% | 0 |

### 2.5 DeepSeek Harness (DSH) Top 15 Tool Calls (incl. `run_code->tools.*`)

| Rank | Tool | Calls |
| ---: | :--- | ---: |
| 1 | `pwsh` | 3,997 |
| 2 | `read` | 996 |
| 3 | `grep` | 496 |
| 4 | `write` | 490 |
| 5 | `run_code` | 412 |
| 6 | `edit` | 346 |
| 7 | `run_code->tools.pwsh` | 220 |
| 8 | `glob` | 210 |
| 9 | `run_code->tools.read` | 135 |
| 10 | `job_output` | 134 |
| 11 | `run_code->tools.grep` | 71 |
| 12 | `skill` | 63 |
| 13 | `run_code->tools.edit` | 59 |
| 14 | `run_code->tools.write` | 57 |
| 15 | `web_search` | 54 |

---

## 3. Highest-Frequency CLI Executables (Cross-Agent)

| Rank | Executable | Total | Antigravity | Codex | Hermes | DSH |
| ---: | :--- | ---: | ---: | ---: | ---: | ---: |
| 1 | `python` | **1,849** | 537 | 471 | 841 | 0 |
| 2 | `head` | **1,255** | 0 | 35 | 1,205 | 15 |
| 3 | `hermes` | **738** | 0 | 2 | 736 | 0 |
| 4 | `ls` | **683** | 3 | 12 | 667 | 1 |
| 5 | `curl` | **680** | 116 | 165 | 372 | 27 |
| 6 | `rg` | **637** | 19 | 459 | 159 | 0 |
| 7 | `git` | **588** | 294 | 177 | 55 | 62 |
| 8 | `wsl` | **553** | 115 | 379 | 5 | 54 |
| 9 | `grep` | **551** | 0 | 28 | 514 | 9 |
| 10 | `node` | **332** | 194 | 110 | 27 | 1 |
| 11 | `powershell` | **321** | 90 | 21 | 207 | 3 |
| 12 | `nvidia-smi` | **228** | 12 | 105 | 106 | 5 |
| 13 | `find` | **207** | 0 | 20 | 186 | 1 |
| 14 | `awk` | **202** | 0 | 18 | 183 | 1 |
| 15 | `tail` | **198** | 2 | 13 | 174 | 9 |
| 16 | `ssh` | **164** | 40 | 86 | 38 | 0 |
| 17 | `gh` | **154** | 144 | 6 | 4 | 0 |
| 18 | `ps` | **128** | 0 | 1 | 127 | 0 |
| 19 | `cat` | **123** | 2 | 8 | 112 | 1 |
| 20 | `systemctl` | **121** | 0 | 20 | 101 | 0 |
| 21 | `go` | **120** | 84 | 30 | 0 | 6 |
| 22 | `docker` | **107** | 53 | 48 | 4 | 2 |
| 23 | `netsh` | **91** | 39 | 30 | 4 | 18 |
| 24 | `gcloud` | **78** | 65 | 0 | 13 | 0 |
| 25 | `gdrive` | **78** | 78 | 0 | 0 | 0 |
| 26 | `adb` | **78** | 0 | 0 | 78 | 0 |
| 27 | `reg` | **67** | 23 | 4 | 37 | 3 |
| 28 | `npx` | **64** | 62 | 0 | 2 | 0 |
| 29 | `sed` | **60** | 0 | 14 | 46 | 0 |
| 30 | `netstat` | **50** | 7 | 11 | 32 | 0 |
| 31 | `npm` | **50** | 32 | 8 | 8 | 2 |
| 32 | `cmd.exe` | **47** | 10 | 1 | 36 | 0 |
| 33 | `ss` | **47** | 0 | 2 | 45 | 0 |
| 34 | `powercfg` | **43** | 17 | 10 | 16 | 0 |
| 35 | `tasklist` | **41** | 1 | 2 | 38 | 0 |

---

## 4. Highest-Frequency CLI Subcommands & Invocation Patterns

| Rank | Command Pattern | Count | Notes |
| ---: | :--- | ---: | :--- |
| 1 | `python -c` | 695 | Inline Python one-liners (major source of PS 5.1 quote stripping — prefer here-string or `rkit`) |
| 2 | `hermes config` | 481 | Agent provider/profile/gateway configuration checks |
| 3 | `python - (here-string stdin)` | 444 | Safe Windows PS 5.1 `@'...'@ \| python -` idiom |
| 4 | `wsl bash` | 273 | Running Linux bash commands inside WSL2 (`Ubuntu`) |
| 5 | `node -e` | 232 | Inline Node.js scripts (prone to PS 5.1 quote stripping) |
| 6 | `node <script.js>` | 148 | Executing staged `.js`/`.mjs` scripts (CDP PDF export, verification harnesses) |
| 7 | `git status` | 98 | Repository cleanliness checks |
| 8 | `wsl -e` | 88 | Direct exec in WSL2 (bypasses shell — no `~` or `*` expansion) |
| 9 | `git log` | 74 | Commit history inspection |
| 10 | `python <script.py>` | 72 | Running standalone Python analysis/audit scripts |
| 11 | `gh api` | 64 | GitHub REST/GraphQL API calls via `gh` CLI |
| 12 | `git diff` | 59 | Patch & working-tree inspection |
| 13 | `gdrive readonly` | 55 | Google Drive read-only queries |
| 14 | `reg query` | 52 | Windows registry inspection |
| 15 | `hermes auth` | 50 | OAuth/API auth management |
| 16 | `hermes fallback` | 40 | Model fallback configuration |
| 17 | `netsh interface` | 36 | Network interface diagnostics |
| 18 | `go test` | 32 | Go test suite execution across backend repositories |
| 19 | `git add` | 31 | Staging working-tree changes |
| 20 | `gh release` | 29 | GitHub Release management |
| 21 | `gh run` | 29 | GitHub Actions workflow monitoring |
| 22 | `systemctl is-active` | 29 | WSL2/Linux systemd unit state checks |
| 23 | `hermes chat` | 29 | Local/remote agent chat verification |
| 24 | `git show` | 28 | Commit/object inspection |
| 25 | `node --check` | 26 | JavaScript syntax validation |
| 26 | `netsh winhttp` | 26 | Windows WinHTTP proxy inspection |
| 27 | `git push` | 26 | Remote branch synchronization |
| 28 | `git rev-parse` | 25 | Repo root / HEAD resolution |
| 29 | `git config` | 24 | Local/global Git configuration queries |
| 30 | `docker exec` | 23 | Container diagnostics |
| 31 | `go build` | 23 | Go binary compilation |
| 32 | `wsl --list` | 22 | WSL2 distro listing (emits UTF-16LE NUL bytes in raw shells) |
| 33 | `git grep` | 22 | Tracked-tree code search |
| 34 | `docker compose` | 21 | Multi-container lifecycle management |
| 35 | `systemctl status` | 21 | Service log & health inspection |

---

## 5. Highest-Frequency Windows PowerShell Cmdlets

| Rank | PowerShell Cmdlet | Invocations | `rkit` Replacement / Optimization |
| ---: | :--- | ---: | :--- |
| 1 | `Select-Object` | 5,159 | Structured `--json` / dense column output from `rkit` |
| 2 | `Get-ChildItem` | 2,508 | **`rkit files` / `rkit fd`** (native `fd` fast-path) |
| 3 | `Get-Content` | 2,499 | **`rkit log`** (encoding/NUL/ANSI-safe) & **`rkit data`** |
| 4 | `Write-Output` | 2,399 | — |
| 5 | `Format-Table` | 1,683 | Eliminated by compact, token-efficient `rkit` formatters |
| 6 | `Where-Object` | 1,442 | Native filtering in `rkit grep` / `rkit files` / `rkit sql` |
| 7 | `Write-Host` | 1,266 | — |
| 8 | `Join-Path` | 854 | — |
| 9 | `Select-String` | 748 | **`rkit grep` / `rkit rg` / `rkit search`** (native `rg` fast-path) |
| 10 | `Get-Date` | 741 | — |
| 11 | `Format-List` | 725 | Replaced by `rkit probe` / `rkit data` |
| 12 | `Test-Path` | 701 | — |
| 13 | `Out-String` | 672 | — |
| 14 | `Get-Process` | 638 | Covered by `rkit probe` |
| 15 | `Get-ItemProperty` | 446 | Registry proxy state covered by `rkit probe net` |
| 16 | `Get-Item` | 425 | — |
| 17 | `Get-CimInstance` | 409 | Disk & host telemetry covered by `rkit probe sys` |
| 18 | `Sort-Object` | 370 | — |
| 19 | `Get-Command` | 268 | — |
| 20 | `Out-Null` | 251 | — |
| 21 | `Start-Sleep` | 233 | — |
| 22 | `New-Object` | 209 | — |
| 23 | `Set-Content` | 168 | — |
| 24 | `Invoke-RestMethod` | 161 | **`rkit http`** (explicit UTF-8, avoids PS 5.1 CJK mojibake) |
| 25 | `Start-Process` | 161 | — |
| 26 | `Get-FileHash` | 150 | — |
| 27 | `Invoke-WebRequest` | 141 | **`rkit http`** (`--direct` / `--proxy` / `--head`) |
| 28 | `Remove-Item` | 140 | — |
| 29 | `Measure-Object` | 140 | — |
| 30 | `Copy-Item` | 136 | — |

---

## 6. Antigravity Tool-Call Failure Root-Cause Breakdown (412 True Failures)

Audited across 144 Antigravity transcripts (excluding benign async `RUNNING` handles and read-content false positives):

| Rank | Root-Cause Category | Total Failures | In Archived+Child | How `rkit` & Guardrails Mitigate It |
| ---: | :--- | ---: | ---: | :--- |
| 1 | `run_command` other (`exit=1`) | 141 | 16 | Structured exit semantics & `rkit probe` 1-shot diagnostics |
| 2 | PS 5.1: syntax / quoting `ParserError` | 45 | 7 | Replaces inline quoting with dedicated `rkit` CLI flags & `--stdin` |
| 3 | Python-in-PS: inline quoting / `SyntaxError` | 30 | 2 | Replaces `python -c` for SQLite/JSON/TOML/log tasks with `rkit sql`/`data`/`log` |
| 4 | `read_file`: guessed / non-existent path | 16 | 1 | Fast pre-check via `rkit files` (`fd`) before reading uncertain paths |
| 5 | Search / probe no-match (`exit 1`) | 15 | 1 | Clean zero-match summary in `rkit search` / bounded output caps |
| 6 | WSL command non-zero exit | 13 | 4 | `rkit wsl` strips UTF-8 BOM, converts CRLF→LF, decodes UTF-16LE cleanly |
| 7 | Network / Proxy / TLS connection failure | 13 | 0 | `rkit probe net --wan` & `rkit http --direct \| --proxy` |
| 8 | Windows Permission / UAC / File Lock | 13 | 5 | `rkit sql` uses `mode=ro&immutable=1`; `.ripgreprc` skips `*.lock` / `*.guard` |
| 9 | Path / File not found | 12 | 2 | Fast path enumeration via `rkit files` |
| 10 | Unknown / unclassified | 10 | 2 | — |
| 11 | `webview_browser`: `OP_TIMEOUT` | 10 | 0 | Short-timeout URL navigation/reload discipline |
| 12 | Missing Python / Node package | 9 | 1 | `rkit` runs strictly on Python 3.12 stdlib (`python -I -S`, zero third-party deps) |
| 13 | `edit_file`: Target mismatch | 9 | 0 | Read exact target block immediately prior to editing |
| 14 | Git error | 8 | 0 | `rkit probe git` fast branch/dirty/remote snapshot |
| 15 | `manage_task`: kill already-DONE task | 8 | 2 | Verify task state before terminating |
| 16 | Sandbox / policy blocked | 7 | 2 | Respect sandbox boundaries; skip protected directories |
| 17 | PS 5.1: bash heredoc / `<` redirection | 6 | 0 | `rkit wsl --stdin` accepts PS here-strings natively |
| 18 | PS 5.1: cmdlet parameter / alias conflict | 5 | 1 | Eliminated by native `rkit` / `rg` / `fd` commands |
| 19 | `winget` non-zero exit | 4 | 1 | — |
| 20 | GitHub CLI (`gh`) error | 4 | 3 | Explicit proxy verification via `rkit probe net` |

---

## 7. Controlled A/B Speedup Verification (`rg`/`fd` Native Fast-Path & Parallel `probe`)

To verify real-world gains on a large multi-language Go/Vue repository on a ReFS Dev Drive, we ran controlled A/B benchmarks (5-run median for `rkit` / native Rust tools vs 3-run median for legacy Windows PowerShell 5.1 baselines):

### 7.1 Full-Text Code Search (`*.go` Pattern Search)

| Execution Path | Median Latency | Min Latency | Speedup vs PS 5.1 | Notes |
| :--- | ---: | ---: | ---: | :--- |
| Legacy PS `Get-ChildItem -Recurse \| Select-String` | 3,972.2 ms | — | 1.0x | Walks `.git` / `node_modules`; wide `Format-Table` output |
| `rkit search` (Python output-capped wrapper) | 87.8 ms | 81.3 ms | **45.2x** | Explicit `--max` line cap & exit-0 zero-match safety |
| **`rkit.cmd grep` / `rkit rg` (zero-Python fast-path)** | **45.6–51.9 ms** | 42.2 ms | **76x–87x** | Bypasses Python completely; injects `--mmap`, `--max-columns=400`, noise excludes |
| **`rkit.exe grep` / `rkit rg` (native C launcher)** | **40.4–45.0 ms** | 35.5 ms | **88x–98x** | 25.5 KB native C launcher (`rkit/native/rkit_fast.c`); bypasses both `cmd.exe` and `python.exe` |
| Raw `rg --mmap` (reference ceiling) | 33.6–37.6 ms | — | 105.7x | Direct Rust binary baseline |

### 7.2 Codebase File Enumeration (All Files)

| Execution Path | Median Latency | Min Latency | Speedup vs PS 5.1 | Notes |
| :--- | ---: | ---: | ---: | :--- |
| Legacy PS `Get-ChildItem -Recurse -File` | 1,599.1 ms | — | 1.0x | .NET recursive traversal |
| `rkit search --files` (Python output-capped wrapper) | 87.5 ms | 80.1 ms | **18.3x** | Explicit `--max` line cap |
| **`rkit.cmd files` / `rkit fd` (zero-Python fast-path)** | **42.4–44.4 ms** | 39.3 ms | **36x–38x** | Direct `fd --type f` dispatch excluding `.git`/`node_modules`/`__pycache__` |
| **`rkit.exe files` / `rkit fd` (native C launcher)** | **32.1–35.4 ms** | 29.7 ms | **45x–50x** | Zero-interpreter native C dispatch |
| Raw `fd` (reference ceiling) | 22.8–24.3 ms | — | 66x–70x | Direct Rust binary baseline |

### 7.3 Workstation Triage, SQLite, WSL2 & Engine Cold-Start

| Workload | Legacy Baseline (PowerShell 5.1) | `rkit` Accelerated Path | Verified Outcome |
| :--- | :--- | :--- | :--- |
| **Multi-domain workstation triage** (Disks + WSL + GPU VRAM + LLM Gateways + Proxy + Codex) | 4+ serial PowerShell commands (4+ separate agent turns) | **`rkit probe all`** (1-shot concurrent thread pool) | **~560 ms total** in **1 tool call** (4x fewer LLM turns + dense single-screen summary) |
| **Live SQLite inspection** | `powershell` + inline `python -c` (lock & quoting hazards) | **`rkit sql <db> --tables`** (`mode=ro&immutable=1`) | **0 DB locks**, **0 PS quoting failures**, deterministic JSON/TSV output |
| **WSL2 command bridge** | `wsl.exe --list` (UTF-16LE NULs) / UTF-8 BOM stdin pipe | **`rkit wsl --list` / `--run` / `--stdin`** | **0 NUL bytes**, **0 `\ufeff` BOM failures**, clean LF line endings |
| **Stdlib engine startup** (`python -I -S rkit.py`) | Heavy framework CLI / multi-module import | Lazy stdlib imports + isolated mode (`-I -S`) | `--version` **40.0 ms** (min 36.8 ms) · `--help` **53.2 ms** (min 45.4 ms) |

> **Why built-in native `rkit grep` / `rkit files` dispatch matters:**
> Invoking `rg` or `fd` through a traditional `cmd.exe` → `python.exe` wrapper adds ~45–55 ms of process-spawn overhead on top of a ~25–35 ms Rust search. ROGug Kit ships **two zero-Python fast-paths**: `rkit.cmd` (zero-Python batch dispatch: **76x–87x** on search, **36x–38x** on file listing) and an optional 25.5 KB native C launcher `rkit/native/rkit_fast.c` compiled via `.\install.ps1 -Native` (**88x–98x** on search, **45x–50x** on file listing — within milliseconds of raw `rg`/`fd` while preserving automatic noise excludes and column caps).
>
> Run `rkit bench [repo_path]` on your own machine anytime to reproduce controlled A/B measurements locally.

---

## 8. Top 50 Activated Agent Skills

All 50 highest-frequency `SKILL.md` playbooks empirically ranked across the 663 audited sessions have been thoroughly sanitized and bundled in [`skills/`](../skills/README.md).

See [skills/README.md](../skills/README.md) for the complete Top 50 index table, cross-agent hit counts, and redaction provenance.
