# ROGug Kit (`rkit`)

[![License: MITNC-1.0](https://img.shields.io/badge/License-MITNC--1.0-red.svg)](https://github.com/the-shop/mitnc/blob/main/LICENSE)

English | [简体中文](README.zh-CN.md)

**ROGug Kit (`rkit`)** is a lightweight, zero-dependency CLI acceleration toolkit, Windows 11 + WSL2 workstation tuning blueprint, and curated collection of **50 sanitized AI coding agent skills** — engineered from real cross-agent telemetry (**663 sessions / 31,671 tool calls**).

It eliminates the top latency and reliability bottlenecks on high-end Windows 11 + WSL2 developer workstations: slow PowerShell recursive search, multi-turn serial system diagnostics, PowerShell 5.1 inline quoting failures, UTF-16LE / BOM / GBK encoding bugs, and live SQLite file locks.

---

## Highlights & Verified A/B Benchmarks

Measured on a Windows 11 + WSL2 workstation (AMD Ryzen 9 9950X3D2 16C/32T, RTX 5090 32 GB, 48 GB DDR5-6000, PCIe 5.0 NVMe + ReFS Dev Drive; 5-run medians on a large multi-language Go/Vue repository):

| Workload | Legacy Baseline (PowerShell 5.1) | ROGug Kit (`rkit`) Accelerated Path | Verified Gain |
| :--- | :--- | :--- | :--- |
| **Full-text code search (`*.go`)** | `Get-ChildItem \| Select-String` (3,972 ms) | **`rkit.exe grep`** (native C, 40–45 ms) · **`rkit.cmd grep`** (zero-Python, 46–52 ms) · `rkit search` (88 ms) | **88x–98x** (native C) · **76x–87x** (zero-Python) · **45.2x** (`rkit search`) |
| **Codebase file listing** | `Get-ChildItem -Recurse -File` (1,599 ms) | **`rkit.exe files`** (native C, 32–35 ms) · **`rkit.cmd files`** (zero-Python, 42–44 ms) · `rkit search --files` (88 ms) | **45x–50x** (native C) · **36x–38x** (zero-Python) · **18.3x** (`rkit search --files`) |
| **Workstation + GPU + LLM + Net triage** | 4+ serial PowerShell commands (4+ LLM turns) | **`rkit probe all`** (1-shot concurrent snapshot) | **~560 ms total** in **1 tool call** (4x fewer agent turns) |
| **Live SQLite inspection** | `powershell` + inline `python -c` | **`rkit sql <db>`** (`mode=ro&immutable=1`) | **0 DB locks**, **0 PS quoting errors** |
| **WSL2 command & distro bridge** | Raw `wsl.exe` (UTF-16LE NULs / UTF-8 BOMs) | **`rkit wsl`** (`--list` / `--run` / `--stdin`) | **0 NUL bytes**, **0 BOM / CRLF failures** |
| **UTF-8 HTTP / JSON probing** | `Invoke-RestMethod` (PS 5.1 ISO-8859-1 mojibake) | **`rkit http`** (`--direct` / `--proxy` / `--json`) | Explicit UTF-8, clean CJK handling |

> **Built-in Zero-Python & Native C `rg`/`fd` Fast-Path:** `rkit.cmd` short-circuits `rkit grep` (`rkit rg`) and `rkit files` (`rkit fd`) directly to native Rust `rg`/`fd` without launching Python (injecting `--mmap`, `--max-columns=400`, and `.git`/`node_modules`/`__pycache__`/`*.min.js`/`*.lock`/`*.guard` excludes). Passing `-Native` to `install.ps1` compiles the optional 25.5 KB C launcher ([`rkit/native/rkit_fast.c`](rkit/native/rkit_fast.c)) to bypass `cmd.exe` as well — delivering **88x–98x** code search and **45x–50x** file enumeration behind one unified `rkit` command.

See the full empirical audit (tool families, CLI frequencies, PowerShell cmdlets, failure root-cause breakdown, and A/B benchmarks) in [docs/TOOL_AND_CLI_TELEMETRY.md](docs/TOOL_AND_CLI_TELEMETRY.md).

---

## Quickstart

### Prerequisites

- **Python 3.11+** (Python 3.12 recommended; strictly **stdlib-only**, runs via `python -I -S` with lazy stdlib imports and zero `pip` packages)
- **Recommended for 88x–98x search, 45x–50x file listing & YAML support:** `rg` (ripgrep), `fd`, and `yq` on `PATH`
  ```powershell
  # Example with Scoop on Windows
  scoop install ripgrep fd yq
  ```
- **Optional (for `-Native` 25.5 KB C launcher):** `gcc` / MinGW-w64 (or Clang/MSVC) on `PATH`

### Install (Windows 11)

```powershell
git clone https://github.com/LelandJin/ROGug-Kit.git
cd ROGug-Kit

# Standard install: zero-Python rkit.cmd shim + starter config
.\install.ps1 -AddToPath -InstallRipgrepConfig

# Full native fast-path install: also compiles 25.5 KB rkit.exe C launcher
.\install.ps1 -Native -AddToPath -InstallRipgrepConfig
```

The installer places `rkit.cmd` (and optionally native `rkit.exe` via [`rkit/native/build-native.ps1`](rkit/native/build-native.ps1)) in `%USERPROFILE%\.local\bin`, copies a starter config to `%USERPROFILE%\.config\rkit\config.json` (if missing) from [rkit/rkit.config.example.json](rkit/rkit.config.example.json), and with `-InstallRipgrepConfig` installs `%USERPROFILE%\.ripgreprc`.

### First Commands

```powershell
# 1-shot parallel snapshot (disks, WSL2, GPU VRAM/thermals, local LLM gateways, proxy, Codex)
rkit probe all

# Native fast-path full-text search & file enumeration
rkit grep "def cmd_probe" .
rkit files "SKILL" skills

# Bounded search with explicit cap & zero-match exit-0 safety
rkit search "preempt=full" configs --max 40

# Safe read-only SQLite schema/query inspection (never locks live agent DBs)
rkit sql path\to\state.db --tables

# Binary/NUL/UTF-16LE/GBK-safe log reader
rkit log path\to\app.log --tail 50

# Reproduce local before/after A/B benchmarks
rkit bench .
```

> **Linux / macOS / WSL2:** Run `python3 -I -S rkit/rkit.py --help` directly, or compile the cross-platform native launcher with `gcc -O2 -Wall -Wextra -Werror rkit/native/rkit_fast.c -o ~/.local/bin/rkit`.

---

## Subcommands Overview

| Subcommand | Aliases | Purpose | Key Options |
| :--- | :--- | :--- | :--- |
| **`rkit grep`** | `rkit rg` | Native-speed full-text code search via `rg` with agent-safe defaults | `[pattern] [path]`, native `rg` flags pass-through |
| **`rkit files`** | `rkit fd` | Native-speed file discovery via `fd` skipping `.git` / `node_modules` | `[pattern] [path]`, native `fd` flags pass-through |
| **`rkit search`** | — | Output-capped `rg` / `fd` wrapper with clean zero-match handling | `--files`, `--glob G`, `--fixed`, `--max N` |
| **`rkit probe`** | — | 1-shot concurrent host / GPU / LLM / proxy / Codex / Git triage | `all \| sys \| llm \| net \| codex \| git [path]`, `--wan`, `--json` |
| **`rkit sql`** | — | Read-only SQLite URI query & schema inspector (`mode=ro&immutable=1`) | `--tables`, `--schema`, `--stdin`, `--limit N`, `--json` |
| **`rkit log`** | — | Auto-decoding (UTF-16LE / UTF-8 / GB18030) NUL & ANSI-safe log viewer | `--tail N`, `--head N`, `--grep PAT`, `-i`, `-C N`, `--json` |
| **`rkit data`** | — | UTF-8 JSON / JSONC / TOML / YAML reader with dot-path extraction | `[dot.path]`, `--keys` |
| **`rkit wsl`** | — | UTF-16LE-clean `wsl --list` & LF-only no-BOM bash execution bridge | `--list`, `--run "<cmd>"`, `--stdin`, `-d DISTRO`, `--timeout S` |
| **`rkit http`** | — | Explicit UTF-8 HTTP probe with automatic local bypass or explicit proxy | `--direct`, `--proxy`, `--head`, `--json`, `--timeout S` |
| **`rkit bench`** | — | Controlled before/after A/B latency & output-density benchmark | `[repo_path]`, `--pattern PAT`, `--glob G` |

Configuration is loaded optionally from `--config <path>`, the `RKIT_CONFIG` environment variable, or `~/.config/rkit/config.json`. See [rkit/rkit.config.example.json](rkit/rkit.config.example.json).

---

## Workstation Blueprint & Reusable Config Templates

All tuning templates under [`configs/`](configs/workstation-profile.md) are sanitized, copy-ready, and documented with verification and rollback commands:

| File | Target | Highlights |
| :--- | :--- | :--- |
| [configs/workstation-profile.md](configs/workstation-profile.md) | Architecture & Tuning Guide | Ryzen 9 9950X3D2 + RTX 5090 + PCIe 5.0 NVMe + ReFS Dev Drive layout; `Win32PrioritySeparation=0x26`; EcoQoS exemption for `vmwp.exe` & `wsl.exe`; NTFS 8.3 & `LastAccess`; WSL2 `preempt=full` & EEVDF `base_slice_ns=2ms` systemd unit |
| [configs/wslconfig.example](configs/wslconfig.example) | `%USERPROFILE%\.wslconfig` | `networkingMode=mirrored`, `autoProxy=true`, `dnsTunneling=false`, `kernelCommandLine=preempt=full`, `autoMemoryReclaim=gradual`, `sparseVhd=true`, Dev Drive swap offload |
| [configs/99-wsl-workstation.sysctl.conf](configs/99-wsl-workstation.sysctl.conf) | `/etc/sysctl.d/99-wsl-workstation.conf` | `vm.swappiness=10`, `vm.vfs_cache_pressure=50`, `fs.inotify.max_user_watches=1048576`, `fs.inotify.max_user_instances=8192`, 4 MB socket buffers |
| [configs/ripgreprc.example](configs/ripgreprc.example) | `%USERPROFILE%\.ripgreprc` | `--smart-case`, `--max-columns=400`, auto-skip `.git`, `node_modules`, `__pycache__`, `*.min.js`, `*.lock`, `*.guard` |
| [configs/gitconfig.perf.example](configs/gitconfig.perf.example) | `%USERPROFILE%\.gitconfig` | `feature.manyFiles`, `core.preloadIndex`, `core.untrackedCache`, `core.longpaths`, `index.version=4`, `fetch.writeCommitGraph`, `fetch.parallel=8` |
| [configs/windows-env.example.ps1](configs/windows-env.example.ps1) | Windows `HKCU` Environment | `PYTHONUTF8=1`, `PYTHONIOENCODING=utf-8`, `PYTHONUNBUFFERED=1`, telemetry opt-out, `RIPGREP_CONFIG_PATH`, `<DEV_DRIVE>` cache offload (with `-DryRun` & JSON backup) |

---

## Top 50 Sanitized Agent Skills

We audited 489 deduplicated skills across 663 real sessions (Antigravity, Codex, Hermes, DeepSeek Harness) and packaged the **Top 50 highest-frequency `SKILL.md` playbooks** with full public-release sanitization (zero personal names, IPs, credentials, or private repo paths):

- Browse the full index & provenance table: **[skills/README.md](skills/README.md)**
- Cross-agent tool-call & failure telemetry report: **[docs/TOOL_AND_CLI_TELEMETRY.md](docs/TOOL_AND_CLI_TELEMETRY.md)**

---

## Repository Structure

```text
ROGug-Kit/
├── rkit/                  # Stdlib-only rkit.py engine, zero-Python rkit.cmd, native/ C launcher, config template
├── configs/               # Workstation blueprint & sanitized Windows / WSL2 / Git / rg templates
├── docs/                  # Cross-agent telemetry (663 sessions / 31,671 calls) & A/B benchmark report
├── skills/                # Top 50 empirically ranked, sanitized SKILL.md playbooks + manifest
├── tests/                 # Stdlib unittest suite (29 tests; runs in CI on ubuntu-latest)
├── install.ps1            # Windows installer (-Native, -InstallRipgrepConfig, -AddToPath)
├── README.md              # English documentation
├── README.zh-CN.md        # Simplified Chinese documentation
└── LICENSE                # MITNC-1.0 License
```

---

## Running Tests

```powershell
python -m unittest discover -s tests -v
```

---

## License

Released under the [MIT + NO CLAUDE License (MITNC-1.0)](LICENSE) (`LicenseRef-MITNC-1.0`).
