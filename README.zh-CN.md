# ROGug Kit (`rkit`)

[![License: MITNC-1.0](https://img.shields.io/badge/License-MITNC--1.0-red.svg)](https://github.com/the-shop/mitnc/blob/main/LICENSE)

[English](README.md) | 简体中文

**ROGug Kit (`rkit`)** 是一套面向高端 **Windows 11 + WSL2** 工程工作站的轻量级、零外部依赖 CLI 加速工具集、系统调优蓝图以及 **50 份脱敏高频 AI Agent 技能（`SKILL.md`）合集**——基于 **663 次真实跨 Agent 会话 / 31,671 次工具调用** 的遥测数据反向设计。

它直击 Windows 11 + WSL2 上 AI 编程 Agent 最核心的性能与可靠性痛点：PowerShell 递归搜索过慢、多轮串行环境排查耗时、PowerShell 5.1 内联引号剥离（`python -c` / `node -e`）、UTF-16LE NUL / UTF-8 BOM / GBK 编码乱码以及 SQLite 实时数据库锁冲突。

---

## 核心特性与实测 A/B 加速对比

在参考高端工作站（AMD Ryzen 9 9950X3D2 16C/32T、NVIDIA RTX 5090 32 GB、48 GB DDR5-6000、PCIe 5.0 NVMe + ReFS Dev Drive）上对大型多语言 Go/Vue 代码库进行 5 次中位数实测的结果：

| 场景 | 传统基线（PowerShell 5.1） | ROGug Kit (`rkit`) 加速路径 | 实测收益 |
| :--- | :--- | :--- | :--- |
| **代码库全文检索（`*.go`）** | `Get-ChildItem \| Select-String`（3,972 ms） | **`rkit.exe grep`**（原生 C，40–45 ms）· **`rkit.cmd grep`**（零 Python，46–52 ms）· `rkit search`（88 ms） | **88x–98x**（原生 C）· **76x–87x**（零 Python）· **45.2x**（`rkit search`） |
| **代码库文件枚举** | `Get-ChildItem -Recurse -File`（1,599 ms） | **`rkit.exe files`**（原生 C，32–35 ms）· **`rkit.cmd files`**（零 Python，42–44 ms）· `rkit search --files`（88 ms） | **45x–50x**（原生 C）· **36x–38x**（零 Python）· **18.3x**（`rkit search --files`） |
| **主机 + GPU + LLM + 网络综合排查** | 4+ 条串行 PowerShell 命令（4+ 轮 LLM 交互） | **`rkit probe all`**（单次并发快照） | **~560 ms 完成**，仅需 **1 次工具调用**（减少 4x 对话轮次） |
| **实时 SQLite 只读查询** | `powershell` + 内联 `python -c` | **`rkit sql <db>`**（`mode=ro&immutable=1`） | **0 锁表**、**0 PowerShell 引号报错** |
| **WSL2 命令与发行版桥接** | 原生 `wsl.exe`（UTF-16LE NUL / UTF-8 BOM） | **`rkit wsl`**（`--list` / `--run` / `--stdin`） | **0 NUL 脏字节**、**0 BOM / CRLF 失败** |
| **UTF-8 HTTP / JSON 探测** | `Invoke-RestMethod`（PS 5.1 默认 ISO-8859-1 乱码） | **`rkit http`**（`--direct` / `--proxy` / `--json`） | 显式 UTF-8 解码，中文输出零乱码 |

> **内置零 Python 与原生 C `rg`/`fd` 双快通道：** `rkit.cmd` 会将 `rkit grep`（`rkit rg`）和 `rkit files`（`rkit fd`）不经 Python 直接分派至原生 Rust `rg`/`fd`（并自动启用 `--mmap`、`--max-columns=400` 及 `.git`/`node_modules`/`__pycache__`/`*.min.js`/`*.lock`/`*.guard` 降噪排除）。安装时加上 `-Native` 更可编译仅 25.5 KB 的原生 C 启动器（[`rkit/native/rkit_fast.c`](rkit/native/rkit_fast.c)），连 `cmd.exe` 开销一并消除，让所有 AI Agent 通过统一的 `rkit` 入口即享 **88x–98x** 检索与 **45x–50x** 文件枚举速度。

完整的跨 Agent 遥测数据、工具分布、高频命令、失败根因统计及 A/B 评测详情见：[docs/TOOL_AND_CLI_TELEMETRY.md](docs/TOOL_AND_CLI_TELEMETRY.md)。

---

## 快速开始

### 环境要求

- **Python 3.11+**（推荐 Python 3.12；纯标准库实现，通过 `python -I -S` 延迟导入运行，无需任何 `pip` 依赖）
- **强烈推荐安装原生 Rust 工具以启用 88x–98x 检索、45x–50x 文件枚举与 YAML 解析：** `rg`（ripgrep）、`fd`、`yq`
  ```powershell
  # Windows 下可使用 Scoop 一键安装
  scoop install ripgrep fd yq
  ```
- **可选（启用 `-Native` 25.5 KB 原生 C 启动器）：** `PATH` 中具备 `gcc` / MinGW-w64（或 Clang/MSVC）

### 一键安装（Windows 11）

```powershell
git clone https://github.com/LelandJin/ROGug-Kit.git
cd ROGug-Kit

# 标准安装：零 Python 快通道 rkit.cmd + 初始配置
.\install.ps1 -AddToPath -InstallRipgrepConfig

# 完整原生快通道安装：额外编译 25.5 KB 原生 C 启动器 rkit.exe
.\install.ps1 -Native -AddToPath -InstallRipgrepConfig
```

安装脚本会自动将 `rkit.cmd`（以及启用 `-Native` 时由 [`rkit/native/build-native.ps1`](rkit/native/build-native.ps1) 编译的 `rkit.exe`）部署至 `%USERPROFILE%\.local\bin`，在未存在配置时基于 [rkit/rkit.config.example.json](rkit/rkit.config.example.json) 生成 `%USERPROFILE%\.config\rkit\config.json`，并在指定 `-InstallRipgrepConfig` 时安装 `%USERPROFILE%\.ripgreprc`。

### 常用示例

```powershell
# 单次并发获取磁盘、WSL2、GPU 显存/温度、本地 LLM 网关、代理与 Codex 状态
rkit probe all

# 内置原生 rg / fd 极速全文检索与文件枚举
rkit grep "def cmd_probe" .
rkit files "SKILL" skills

# 带行数上限与零匹配安全退出（exit 0）的检索封装
rkit search "preempt=full" configs --max 40

# 实时 SQLite 只读表结构/SQL 查询（绝不锁死正在运行的 Agent 数据库）
rkit sql path\to\state.db --tables

# 自动解码 UTF-16LE / UTF-8 / GB18030 并清除 NUL 与 ANSI 转义码的日志读取
rkit log path\to\app.log --tail 50

# 在本机一键复现前后对比 A/B 基准测试
rkit bench .
```

> **Linux / macOS / WSL2：** 可直接运行 `python3 -I -S rkit/rkit.py --help`，或使用 `gcc -O2 -Wall -Wextra -Werror rkit/native/rkit_fast.c -o ~/.local/bin/rkit` 编译跨平台原生 C 启动器。

---

## 子命令一览

| 子命令 | 别名 | 功能说明 | 常用参数 |
| :--- | :--- | :--- | :--- |
| **`rkit grep`** | `rkit rg` | 基于原生 `rg` 快通道的高速代码全文搜索（内置降噪默认值） | `[pattern] [path]`，支持透传原生 `rg` 参数 |
| **`rkit files`** | `rkit fd` | 基于原生 `fd` 快通道的高速文件枚举（跳过 `.git` / `node_modules`） | `[pattern] [path]`，支持透传原生 `fd` 参数 |
| **`rkit search`** | — | 带输出截断上限与零匹配安全退出（exit 0）的 `rg` / `fd` 封装 | `--files`, `--glob G`, `--fixed`, `--max N` |
| **`rkit probe`** | — | 单次并发采集主机 / GPU / LLM / 代理 / Codex / Git 快照 | `all \| sys \| llm \| net \| codex \| git [path]`, `--wan`, `--json` |
| **`rkit sql`** | — | 只读 URI 模式（`mode=ro&immutable=1`）SQLite 查询与表结构查看 | `--tables`, `--schema`, `--stdin`, `--limit N`, `--json` |
| **`rkit log`** | — | 兼容二进制 / NUL / UTF-16LE / GB18030 且自动清理 ANSI 的日志读取 | `--tail N`, `--head N`, `--grep PAT`, `-i`, `-C N`, `--json` |
| **`rkit data`** | — | UTF-8 JSON / JSONC / TOML / YAML 读取与点路径（`a.b.c`）提取 | `[dot.path]`, `--keys` |
| **`rkit wsl`** | — | 消除 UTF-16LE NUL 的 `wsl --list` 与无 BOM 纯 LF Bash 桥接 | `--list`, `--run "<cmd>"`, `--stdin`, `-d DISTRO`, `--timeout S` |
| **`rkit http`** | — | 显式 UTF-8 HTTP 探测（本地回环自动直连，外网按需走代理） | `--direct`, `--proxy`, `--head`, `--json`, `--timeout S` |
| **`rkit bench`** | — | 本机可控 A/B 延迟与输出密度基准测试 | `[repo_path]`, `--pattern PAT`, `--glob G` |

配置文件按 `--config <path>` > 环境变量 `RKIT_CONFIG` > `~/.config/rkit/config.json` 顺序可选加载，模板见 [rkit/rkit.config.example.json](rkit/rkit.config.example.json)。

---

## 高端工作站调优蓝图与可复用配置模板

[`configs/`](configs/workstation-profile.md) 目录提供完整脱敏、开箱即用的配置模板与可逆调优命令：

| 文件 | 目标位置 | 核心内容 |
| :--- | :--- | :--- |
| [configs/workstation-profile.md](configs/workstation-profile.md) | 架构与调优指南 | Ryzen 9 9950X3D2 + RTX 5090 + PCIe 5.0 NVMe + ReFS Dev Drive 存储隔离；`Win32PrioritySeparation=0x26`；`vmwp.exe` 与 `wsl.exe` EcoQoS 电源节流豁免；NTFS 8.3 / `LastAccess` 优化；WSL2 `preempt=full` 与 EEVDF `base_slice_ns=2ms` systemd 服务 |
| [configs/wslconfig.example](configs/wslconfig.example) | `%USERPROFILE%\.wslconfig` | `networkingMode=mirrored`、`autoProxy=true`、`dnsTunneling=false`、`kernelCommandLine=preempt=full`、`autoMemoryReclaim=gradual`、`sparseVhd=true` 与 Dev Drive swap 分离 |
| [configs/99-wsl-workstation.sysctl.conf](configs/99-wsl-workstation.sysctl.conf) | `/etc/sysctl.d/99-wsl-workstation.conf` | `vm.swappiness=10`、`vm.vfs_cache_pressure=50`、`fs.inotify.max_user_watches=1048576`、`fs.inotify.max_user_instances=8192` 与 4 MB 套接字缓冲 |
| [configs/ripgreprc.example](configs/ripgreprc.example) | `%USERPROFILE%\.ripgreprc` | `--smart-case`、`--max-columns=400`，自动忽略 `.git`、`node_modules`、`__pycache__`、`*.min.js`、`*.lock`、`*.guard` |
| [configs/gitconfig.perf.example](configs/gitconfig.perf.example) | `%USERPROFILE%\.gitconfig` | `feature.manyFiles`、`core.preloadIndex`、`core.untrackedCache`、`core.longpaths`、`index.version=4`、`fetch.writeCommitGraph`、`fetch.parallel=8` |
| [configs/windows-env.example.ps1](configs/windows-env.example.ps1) | Windows 用户环境变量 | `PYTHONUTF8=1`、`PYTHONIOENCODING=utf-8`、`PYTHONUNBUFFERED=1`、遥测关闭、`RIPGREP_CONFIG_PATH` 与 `<DEV_DRIVE>` 缓存卸载（支持 `-DryRun` 与自动 JSON 备份） |

---

## Top 50 脱敏 AI Agent 技能集

从 4 大本地 Agent 生态（Antigravity、Codex、Hermes、DeepSeek Harness）489 个去重技能中，按 663 次真实会话激活频次实证排序，精选前 **50 份高频 `SKILL.md`** 并完成全量公开脱敏（零个人隐私、零真实 IP、零凭据、零私有仓库路径）：

- 完整技能索引与脱敏说明：**[skills/README.md](skills/README.md)**
- 跨 Agent 工具调用与故障遥测报告：**[docs/TOOL_AND_CLI_TELEMETRY.md](docs/TOOL_AND_CLI_TELEMETRY.md)**

---

## 仓库目录结构

```text
ROGug-Kit/
├── rkit/                  # 纯标准库 rkit.py 核心引擎、零 Python rkit.cmd、native/ C 启动器与配置模板
├── configs/               # 工作站硬件/内核调优蓝图及 Windows / WSL2 / Git / rg 脱敏模板
├── docs/                  # 跨 Agent 遥测统计（663 会话 / 31,671 调用）与 A/B 基准报告
├── skills/                # 实证排序 Top 50 脱敏 SKILL.md 技能集与清单
├── tests/                 # 标准库 unittest 测试集（29 项测试；CI 运行于 ubuntu-latest）
├── install.ps1            # Windows 安装脚本（支持 -Native / -InstallRipgrepConfig / -AddToPath）
├── README.md              # 英文文档
├── README.zh-CN.md        # 简体中文文档
└── LICENSE                # MITNC-1.0 协议
```

---

## 运行单元测试

```powershell
python -m unittest discover -s tests -v
```

---

## 许可证

本项目基于 [MIT + NO CLAUDE License (MITNC-1.0)](LICENSE)（`LicenseRef-MITNC-1.0`）发布。
