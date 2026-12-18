# High-End Windows 11 + WSL2 Workstation Blueprint

This blueprint documents the hardware layout, storage separation, Windows 11 kernel/scheduler tuning, and WSL2 Linux optimizations behind **ROGug Kit (`rkit`)**. Every path and host detail is generalized so you can apply the same architecture to any high-core-count Windows 11 + WSL2 engineering workstation.

Companion reusable templates in this directory:

- [wslconfig.example](wslconfig.example) — `%USERPROFILE%\.wslconfig`
- [99-wsl-workstation.sysctl.conf](99-wsl-workstation.sysctl.conf) — `/etc/sysctl.d/99-wsl-workstation.conf`
- [ripgreprc.example](ripgreprc.example) — `%USERPROFILE%\.ripgreprc`
- [gitconfig.perf.example](gitconfig.perf.example) — High-throughput Git settings
- [windows-env.example.ps1](windows-env.example.ps1) — UTF-8, telemetry opt-out & Dev Drive cache offload

---

## 1. Reference Hardware Profile

| Component | Reference Specification | Tuning Relevance |
| :--- | :--- | :--- |
| **CPU** | AMD Ryzen 9 9950X3D2 (16C / 32T) | High thread parallelism for concurrent builds, `rg`/`fd` walks, and parallel agent swarms; benefits from EEVDF latency tuning and foreground quantum boost. |
| **Motherboard** | ASUS ROG CROSSHAIR X870E APEX | PCIe 5.0 NVMe lanes for primary OS drive + full-bandwidth PCIe 4.0/5.0 secondary NVMe + GPU slot. |
| **GPU** | NVIDIA GeForce RTX 5090 (32 GB VRAM) | Local quantized LLM inference alongside desktop/IDE workloads; monitored in 1 shot via `rkit probe llm`. |
| **Memory** | 48 GB DDR5-6000 (2 × 24 GB) | Allows allocating ~38 GB cap to WSL2 (`autoMemoryReclaim=gradual`) while keeping Windows responsive. |
| **Primary NVMe** | WD_BLACK SN8100 2 TB (PCIe 5.0 NVMe) | OS volume (`C:`, NTFS) kept lean for Windows, boot binaries, and `%USERPROFILE%`. |
| **Secondary NVMe** | Samsung SSD 990 PRO 4 TB (NVMe) | Partitioned into a bulk NTFS volume (`<DATA_DRIVE>`) and a dedicated **ReFS Dev Drive** (`<DEV_DRIVE>`). |

---

## 2. Storage Topology & ReFS Dev Drive Separation

Separating OS files, bulk media, and high-churn developer workloads eliminates I/O contention and keeps `C:` clean:

| Volume Role | Filesystem | Recommended Contents | Why It Matters |
| :--- | :--- | :--- | :--- |
| **OS Volume (`C:`)** | NTFS | Windows 11, core programs, `%USERPROFILE%` config files (`%USERPROFILE%\.wslconfig`, `%USERPROFILE%\.ripgreprc`, `%USERPROFILE%\.local\bin`) | Predictable OS updates, small system backups, fast boot. |
| **Dev Drive (`<DEV_DRIVE>`)** | **ReFS** (Windows Dev Drive) | Git repositories, toolchains (Node/Go/Rust/Python), package & build caches (`UV_CACHE_DIR`, `GOMODCACHE`, `GOCACHE`, `NPM_CONFIG_CACHE`, `CARGO_HOME`, `CCACHE_DIR`), WSL2 `ext4.vhdx` & `swap.vhdx`, local model caches (`HF_HOME`) | Enables **Microsoft Defender Performance Mode** (asynchronous antivirus scanning), ReFS block cloning (copy-on-write), and markedly faster `git status`, `npm`/`pnpm`/`cargo`/`go` builds, and directory scans. |
| **Bulk Data (`<DATA_DRIVE>`)** | NTFS | Media, archives, large datasets, game installs | Prevents multi-hundred-GB static files from competing with Dev Drive metadata or filling `C:`. |

> Apply the cache offload variables with [windows-env.example.ps1](windows-env.example.ps1) (supports `-DryRun` and backs up existing `HKCU` variables first).

---

## 3. Windows 11 Scheduler, Power & Filesystem Tuning

### 3.1 Foreground Responsiveness (`Win32PrioritySeparation = 0x26`)

When running parallel compilers, Docker/WSL2 builds, or multi-agent swarms in the background, Windows' default `Win32PrioritySeparation = 0x02` can cause micro-stutters in interactive editors and terminals. Setting `0x26` configures **Short, Fixed quanta with Maximum Foreground Boost (2:1)** so active UI/terminal windows stay snappy without starving background throughput.

Run in an elevated PowerShell session (reboot required):

```powershell
# Inspect current value (Windows client default is 0x2)
reg query "HKLM\SYSTEM\CurrentControlSet\Control\PriorityControl" /v Win32PrioritySeparation

# Apply Short, Fixed, 2:1 Foreground Boost (0x26 = 38 decimal)
reg add "HKLM\SYSTEM\CurrentControlSet\Control\PriorityControl" /v Win32PrioritySeparation /t REG_DWORD /d 0x26 /f

# Rollback to Windows default if desired
# reg add "HKLM\SYSTEM\CurrentControlSet\Control\PriorityControl" /v Win32PrioritySeparation /t REG_DWORD /d 0x2 /f
```

### 3.2 EcoQoS / Power Throttling Exemption for WSL2 (`vmwp.exe` & `wsl.exe`)

Windows 11 automatically applies **EcoQoS (Efficiency Mode)** to minimized or unfocused processes. Because WSL2 runs inside the Hyper-V worker process (`vmwp.exe`) and is bridged via `wsl.exe`, EcoQoS can severely throttle Linux compilation, test suites, and agent tool calls whenever your terminal is in the background.

Exempt both binaries from Windows Power Throttling in an elevated PowerShell session:

```powershell
# Exempt Hyper-V VM Worker Process (hosts the WSL2 utility VM)
powercfg /powerthrottling disable /path "C:\Windows\System32\vmwp.exe"

# Exempt WSL CLI launcher (check actual path on your machine; System32 and Program Files\WSL may both exist)
powercfg /powerthrottling disable /path "C:\Windows\System32\wsl.exe"
if (Test-Path "C:\Program Files\WSL\wsl.exe") {
    powercfg /powerthrottling disable /path "C:\Program Files\WSL\wsl.exe"
}

# Verify active exemptions
powercfg /powerthrottling list
```

### 3.3 NTFS Metadata Overhead Reduction (8.3 Short Names & LastAccess)

AI coding agents and build tools traverse tens of thousands of files per session. Disabling legacy MS-DOS 8.3 short-name generation and NTFS `LastAccess` timestamp updates removes unnecessary directory-entry overhead and metadata write amplification:

```powershell
# Check current state
fsutil behavior query disable8dot3
fsutil behavior query disablelastaccess

# Disable 8.3 short-name generation globally (or pass a specific volume like E:)
fsutil behavior set disable8dot3 1

# Disable NTFS LastAccess timestamp updates (1 = User Managed, Disabled)
fsutil behavior set disablelastaccess 1
```

> **Note:** On ReFS Dev Drives, 8.3 short names are already absent by design; these `fsutil` settings primarily optimize NTFS system and data volumes. Reboot after changing global `fsutil behavior` values.

### 3.4 UTF-8 Hygiene & Telemetry Opt-Out

Windows PowerShell 5.1 defaults Python `open()` calls to the system ANSI codepage (e.g., CP1252 or CP936/GBK) and writes UTF-8 BOMs on redirected pipes. Setting the variables in [windows-env.example.ps1](windows-env.example.ps1) eliminates the largest class of cross-platform encoding failures:

- `PYTHONUTF8=1`, `PYTHONIOENCODING=utf-8`, `PYTHONUNBUFFERED=1`
- `POWERSHELL_TELEMETRY_OPTOUT=1`, `DOTNET_CLI_TELEMETRY_OPTOUT=1`
- `RIPGREP_CONFIG_PATH=%USERPROFILE%\.ripgreprc`

---

## 4. WSL2 Kernel, EEVDF Scheduler & Memory Tuning

### 4.1 `.wslconfig` (`%USERPROFILE%\.wslconfig`)

See [wslconfig.example](wslconfig.example) for the drop-in template. Key settings and rationale:

- `networkingMode=mirrored` + `autoProxy=true`: Shares host loopback and proxy routing directly without legacy Hyper-V NAT headaches.
- `dnsTunneling=false`: Prevents intermittent DNS hangs observed with some local split-tunnel proxy setups (set `true` if your environment requires corporate VPN DNS forwarding).
- `kernelCommandLine=preempt=full`: Enables full Linux kernel preemption so interactive shell commands and agent RPCs are never blocked behind long kernel-mode loops.
- `autoMemoryReclaim=gradual`: Smoothly returns unused Linux page cache back to Windows instead of holding 30+ GB indefinitely or causing sudden drop-cache latency spikes.
- `sparseVhd=true`: Keeps `ext4.vhdx` compact automatically as build artifacts and Docker layers are deleted.
- `swapFile=<DEV_DRIVE>:\\WSL\\swap.vhdx`: Keeps WSL2 swap I/O off the OS drive.

### 4.2 EEVDF Scheduler Tuning (`base_slice_ns = 2ms`)

Modern WSL2 kernels (Linux 6.6+ / 6.18+) use the **EEVDF (Earliest Eligible Virtual Deadline First)** CPU scheduler. Lowering `base_slice_ns` from its default (~3–4 ms depending on kernel config) to **2 ms (`2000000` ns)** improves wake-up latency for short, bursty CLI and compiler tasks across 32 logical threads without hurting sustained throughput.

Create `/etc/systemd/system/wsl-eevdf-tune.service` inside your systemd-enabled WSL2 distro:

```ini
[Unit]
Description=Tune EEVDF scheduler base slice to 2ms
After=multi-user.target

[Service]
Type=oneshot
ExecStart=/bin/sh -c 'if [ -f /sys/kernel/debug/sched/base_slice_ns ]; then echo 2000000 > /sys/kernel/debug/sched/base_slice_ns; fi'
RemainAfterExit=yes

[Install]
WantedBy=multi-user.target
```

Enable and verify:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now wsl-eevdf-tune.service
sudo cat /sys/kernel/debug/sched/base_slice_ns
# Expected: 2000000
```

### 4.3 WSL2 Sysctl (`99-wsl-workstation.sysctl.conf`)

Install [99-wsl-workstation.sysctl.conf](99-wsl-workstation.sysctl.conf) to `/etc/sysctl.d/99-wsl-workstation.conf` and reload with `sudo sysctl --system`:

- `vm.swappiness=10`: Strongly prefers RAM over paging to `swap.vhdx`.
- `vm.vfs_cache_pressure=50`: Retains directory/inode caches longer for repeat `git`, `rg`, and `fd` walks.
- `fs.inotify.max_user_watches=1048576` & `fs.inotify.max_user_instances=8192`: Prevents `ENOSPC` watcher crashes in large monorepos and multi-agent workspaces.
- `net.core.rmem_max` / `wmem_max = 4194304`: Headroom for local RPC and model-serving streams.

---

## 5. Developer CLI & `PATH` Hygiene

1. **Global ripgrep & Git defaults**: Install [ripgreprc.example](ripgreprc.example) to `%USERPROFILE%\.ripgreprc` and merge [gitconfig.perf.example](gitconfig.perf.example) into `%USERPROFILE%\.gitconfig`.
2. **`PATH` ordering**: Place `%USERPROFILE%\.local\bin` (where `rkit` and native Windows shims live) and native Rust CLI tools (`rg`, `fd`, `jq`, `yq`, `bat`, `delta`) **ahead** of slower shims or third-party directories that may bundle conflicting binaries (for instance, ensure native Windows `uv`/`uvx` in `%USERPROFILE%\.local\bin` precede any bundled Linux ELF shims).
3. **One-command verification**: Run `rkit probe all` to confirm disk headroom, WSL2 state, GPU VRAM/thermals, local LLM endpoints, and network proxy health in ~500 ms.
