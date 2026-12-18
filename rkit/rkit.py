#!/usr/bin/env python3
"""rkit — ROGug Kit High-Speed Core Agent CLI Accelerator (Python -I -S, stdlib-only).

Eliminates recurring tool-call bottlenecks & encoding/quoting failure modes across
Windows 11, WSL2, and POSIX developer workstations:
  - rkit grep|rg <rg-args...>        (zero-Python fast-path in rkit.exe / rkit.cmd)
  - rkit files|fd <fd-args...>       (zero-Python fast-path in rkit.exe / rkit.cmd)
  - rkit search <pattern> [path] [--files] [--glob G] [--max N] [--fixed]
  - rkit probe [all|sys|llm|net|codex|git] [path] [--wan] [--json]
  - rkit sql <db> [--schema | --tables | "<SQL>" | --stdin] [--limit N] [--json]
  - rkit log <file> [--tail N] [--head N] [--grep PAT] [-i] [--context N] [--json]
  - rkit data <file> [dot.path] [--keys]
  - rkit wsl [--list | --run "<cmd>" | --stdin] [-d DISTRO] [--timeout S]
  - rkit http <url> [--direct | --proxy] [--head] [--json] [--timeout S] [--max-bytes N]
  - rkit bench [repo_path] [--pattern PAT] [--glob G]
"""

import json
import os
import re
import sys
import time
from pathlib import Path

__version__ = "1.0.0"

# Ensure clean UTF-8 output regardless of parent console codepage
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ANSI_RE = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]")
CTRL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
JSONC_TOKEN_RE = re.compile(r'"(?:\\.|[^"\\])*"|//[^\r\n]*|/\*.*?\*/', re.S)

RG_FAST_DEFAULTS = (
    "--smart-case",
    "--no-heading",
    "--line-number",
    "--color=never",
    "--max-columns=400",
    "--max-columns-preview",
    "--mmap",
    "--glob",
    "!.git/*",
    "--glob",
    "!node_modules/*",
    "--glob",
    "!__pycache__/*",
    "--glob",
    "!*.min.js",
    "--glob",
    "!*.lock",
    "--glob",
    "!*.guard",
)

FD_FAST_DEFAULTS = (
    "--type",
    "f",
    "--color=never",
    "--exclude",
    ".git",
    "--exclude",
    "node_modules",
    "--exclude",
    "__pycache__",
)

_EXE_CACHE = {}


def _fresh_default_config() -> dict:
    return {
        "disks": [],
        "wsl_distro": "",
        "proxy_url": "",
        "llm_endpoints": [
            {
                "name": "llama-server",
                "host": "127.0.0.1",
                "port": 8080,
                "health_url": "http://127.0.0.1:8080/health",
            },
            {
                "name": "ollama",
                "host": "127.0.0.1",
                "port": 11434,
                "health_url": "http://127.0.0.1:11434/api/tags",
            },
        ],
        "pid_files": {},
        "codex_config_path": "",
        "bench_repo": "",
    }


DEFAULT_CONFIG = _fresh_default_config()


# ---------------------------------------------------------------------------
# Text sanitization, decoding, executable cache, and config helpers
# ---------------------------------------------------------------------------
def which_cached(name: str):
    if name not in _EXE_CACHE:
        import shutil

        _EXE_CACHE[name] = shutil.which(name)
    return _EXE_CACHE[name]


def sanitize_text(s: str) -> str:
    """Strip ANSI escape sequences and non-whitespace control characters."""
    s = ANSI_RE.sub("", s)
    s = CTRL_RE.sub("", s)
    return s


def decode_smart(raw: bytes) -> str:
    """Decode bytes safely across UTF-16 (with/without BOM), UTF-8, and GB18030."""
    if not raw:
        return ""
    if raw.startswith(b"\xff\xfe") or raw.startswith(b"\xfe\xff"):
        return raw.decode("utf-16", errors="replace")
    # Heuristic for BOM-less UTF-16LE (common in wsl.exe --list output)
    if len(raw) >= 4 and raw.count(b"\x00") > len(raw) * 0.25:
        try:
            return raw.decode("utf-16-le", errors="replace").lstrip("\ufeff")
        except Exception:
            pass
    if raw.startswith(b"\xef\xbb\xbf"):
        return raw.decode("utf-8-sig", errors="replace")
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("gb18030", errors="replace")


def strip_jsonc_comments(txt: str) -> str:
    """Strip // and /* */ comments while preserving quoted JSON strings."""
    return JSONC_TOKEN_RE.sub(
        lambda m: m.group(0) if m.group(0).startswith('"') else "",
        txt,
    )


def default_config_path() -> Path:
    """Resolve config file path from RKIT_CONFIG env var or ~/.config/rkit/config.json."""
    env_path = os.environ.get("RKIT_CONFIG", "").strip()
    if env_path:
        return Path(os.path.expandvars(os.path.expanduser(env_path)))
    return Path.home() / ".config" / "rkit" / "config.json"


def load_config(config_path=None) -> dict:
    """Load optional JSON/JSONC config merged onto clean generic defaults."""
    cfg = _fresh_default_config()
    path = Path(config_path) if config_path is not None else default_config_path()
    if not path.is_file():
        return cfg
    try:
        with open(path, "rb") as f:
            txt = decode_smart(f.read())
        try:
            user_cfg = json.loads(txt)
        except json.JSONDecodeError:
            user_cfg = json.loads(strip_jsonc_comments(txt))
        if isinstance(user_cfg, dict):
            for key, val in user_cfg.items():
                if key in cfg and val is not None:
                    cfg[key] = val
    except Exception as e:
        print(f"WARNING: failed to load config {path}: {e}", file=sys.stderr)
    return cfg


def expand_user_path(path_str: str) -> str:
    return os.path.expandvars(os.path.expanduser(path_str))


# ---------------------------------------------------------------------------
# Subprocess & network primitives
# ---------------------------------------------------------------------------
def run_raw(cmd, timeout=6, input_bytes=None, env=None):
    import subprocess

    t0 = time.perf_counter()
    try:
        r = subprocess.run(
            cmd,
            input=input_bytes,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=timeout,
            env=env,
        )
        dt = (time.perf_counter() - t0) * 1000
        return r.returncode, decode_smart(r.stdout), decode_smart(r.stderr), round(dt, 1)
    except FileNotFoundError:
        return 127, "", f"not found: {cmd[0]}", 0.0
    except subprocess.TimeoutExpired:
        return 124, "", f"timeout ({timeout}s)", round((time.perf_counter() - t0) * 1000, 1)
    except Exception as e:
        return 1, "", str(e), round((time.perf_counter() - t0) * 1000, 1)


def tcp_open(host: str, port: int, timeout: float = 0.35) -> bool:
    import socket

    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def normalize_proxy_url(raw_proxy: str) -> str:
    """Normalize a proxy setting (e.g. '127.0.0.1:7890' or 'http://...') into a URL."""
    val = (raw_proxy or "").strip()
    if not val:
        return ""
    if "://" not in val:
        if "=" in val:
            parts = dict(
                item.split("=", 1) for item in val.split(";") if "=" in item
            )
            val = parts.get("https") or parts.get("http") or val.split(";", 1)[0].split("=", 1)[-1]
        if "://" not in val:
            val = f"http://{val}"
    return val


def parse_proxy_host_port(proxy_url: str):
    """Return (host, port) tuple from a proxy URL, or (None, None) if invalid."""
    import urllib.parse

    norm = normalize_proxy_url(proxy_url)
    if not norm:
        return None, None
    parsed = urllib.parse.urlparse(norm)
    if not parsed.hostname or not parsed.port:
        return None, None
    return parsed.hostname, parsed.port


def resolve_proxy_url(cfg: dict) -> str:
    """Resolve effective proxy URL from config or standard proxy environment variables."""
    cfg_proxy = normalize_proxy_url(cfg.get("proxy_url", ""))
    if cfg_proxy:
        return cfg_proxy
    for var in ("HTTPS_PROXY", "HTTP_PROXY", "https_proxy", "http_proxy"):
        env_val = normalize_proxy_url(os.environ.get(var, ""))
        if env_val:
            return env_val
    return ""


def is_local_host(url: str) -> bool:
    """Return True if URL targets localhost, loopback, link-local, or private LAN address."""
    import ipaddress
    import urllib.parse

    parsed = urllib.parse.urlparse(url)
    host = (parsed.hostname or "").strip().lower()
    if not host:
        return False
    if host == "localhost" or host.endswith(".localhost") or host.endswith(".local"):
        return True
    try:
        ip = ipaddress.ip_address(host)
        return ip.is_loopback or ip.is_private or ip.is_link_local
    except ValueError:
        return False


def http_probe(url: str, timeout: float = 1.5, proxy_url: str = ""):
    import urllib.error
    import urllib.request

    t0 = time.perf_counter()
    handlers = []
    norm_proxy = normalize_proxy_url(proxy_url)
    if norm_proxy:
        handlers.append(urllib.request.ProxyHandler({"http": norm_proxy, "https": norm_proxy}))
    else:
        handlers.append(urllib.request.ProxyHandler({}))
    opener = urllib.request.build_opener(*handlers)
    req = urllib.request.Request(url, headers={"User-Agent": f"rkit/{__version__}"})
    try:
        with opener.open(req, timeout=timeout) as resp:
            body = decode_smart(resp.read(4096)).strip()
            dt = round((time.perf_counter() - t0) * 1000, 1)
            return {"ok": True, "status": resp.status, "ms": dt, "body": sanitize_text(body)[:300]}
    except urllib.error.HTTPError as e:
        dt = round((time.perf_counter() - t0) * 1000, 1)
        return {"ok": False, "status": e.code, "ms": dt, "err": str(e.reason)}
    except Exception as e:
        dt = round((time.perf_counter() - t0) * 1000, 1)
        return {"ok": False, "status": 0, "ms": dt, "err": str(e)[:120]}


# ---------------------------------------------------------------------------
# Fast-path command builders: grep/rg & files/fd
# ---------------------------------------------------------------------------
def build_rg_fast_cmd(rg_exe: str, extra_args=None) -> list:
    return [rg_exe, *RG_FAST_DEFAULTS, *(list(extra_args) if extra_args else [])]


def build_fd_fast_cmd(fd_exe: str, extra_args=None) -> list:
    return [fd_exe, *FD_FAST_DEFAULTS, *(list(extra_args) if extra_args else [])]


def cmd_grep(args, _cfg: dict):
    import subprocess

    rg = which_cached("rg")
    if not rg:
        print("ERROR: rg not found on PATH", file=sys.stderr)
        return 2
    cmd = build_rg_fast_cmd(rg, args.rg_args)
    try:
        r = subprocess.run(cmd)
        return r.returncode
    except KeyboardInterrupt:
        return 130


def cmd_files(args, _cfg: dict):
    import subprocess

    fd = which_cached("fd")
    if not fd:
        print("ERROR: fd not found on PATH", file=sys.stderr)
        return 2
    cmd = build_fd_fast_cmd(fd, args.fd_args)
    try:
        r = subprocess.run(cmd)
        return r.returncode
    except KeyboardInterrupt:
        return 130


# ---------------------------------------------------------------------------
# Subcommand: probe (parallel 1-shot system / llm / net / codex / git triage)
# ---------------------------------------------------------------------------
def parse_nvidia_smi_csv(raw_text: str):
    """Parse nvidia-smi CSV output with float-safe numeric coercion."""
    if not raw_text or not raw_text.strip():
        return None
    first_line = raw_text.strip().splitlines()[0]
    parts = [p.strip() for p in first_line.split(",")]
    if len(parts) < 6:
        return None

    def num(s: str):
        try:
            v = float(s)
            return int(v) if v.is_integer() else round(v, 1)
        except ValueError:
            return s

    return {
        "name": parts[0],
        "vram_used_mb": num(parts[1]),
        "vram_free_mb": num(parts[2]),
        "vram_total_mb": num(parts[3]),
        "util_pct": num(parts[4]),
        "temp_c": num(parts[5]),
    }


def resolve_disk_targets(cfg: dict) -> list:
    """Resolve configured disk mount paths or auto-detect local drives."""
    configured = cfg.get("disks") or []
    if configured:
        targets = []
        for item in configured:
            s = str(item).strip()
            if not s:
                continue
            if os.name == "nt" and len(s) == 1 and s.isalpha():
                s = f"{s.upper()}:\\"
            elif os.name == "nt" and len(s) == 2 and s[1] == ":" and s[0].isalpha():
                s = f"{s[0].upper()}:\\"
            targets.append(s)
        return targets

    if os.name == "nt":
        if hasattr(os, "listdrives"):
            try:
                drives = list(os.listdrives())
                if drives:
                    return drives
            except OSError:
                pass
        return [f"{chr(c)}:\\" for c in range(ord("C"), ord("Z") + 1) if os.path.exists(f"{chr(c)}:\\")]
    return ["/"]


def probe_sys(cfg: dict):
    import platform
    import shutil

    disks = {}
    for target in resolve_disk_targets(cfg):
        if not os.path.exists(target):
            continue
        try:
            u = shutil.disk_usage(target)
        except OSError:
            continue
        if u.total <= 0:
            continue
        label = target[0].upper() if (os.name == "nt" and len(target) >= 2 and target[1] == ":") else target
        disks[label] = {
            "free_gb": round(u.free / (1024**3), 1),
            "used_gb": round(u.used / (1024**3), 1),
            "total_gb": round(u.total / (1024**3), 1),
            "used_pct": round(u.used / u.total * 100, 1),
        }

    wsl_lines = []
    if os.name == "nt" and which_cached("wsl.exe"):
        rc, out, _, _ = run_raw(["wsl.exe", "--list", "--verbose"], timeout=4)
        if rc == 0:
            wsl_lines = [sanitize_text(line).strip() for line in out.splitlines() if line.strip()]
    return {"platform": platform.system(), "disks": disks, "wsl": wsl_lines}


def normalize_llm_endpoint(item) -> tuple:
    """Normalize an endpoint dict/list into (name, host, port, health_url)."""
    import urllib.parse

    if isinstance(item, dict):
        name = str(item.get("name") or "endpoint")
        url = str(item.get("health_url") or item.get("url") or "").strip()
        host = str(item.get("host") or "").strip()
        port = item.get("port")
        if url:
            parsed = urllib.parse.urlparse(url)
            host = host or parsed.hostname or "127.0.0.1"
            if port is None:
                port = parsed.port or (443 if parsed.scheme == "https" else 80)
        else:
            host = host or "127.0.0.1"
            port = int(port) if port is not None else 8080
            url = f"http://{host}:{port}/health"
        return name, host, int(port), url
    if isinstance(item, (list, tuple)) and len(item) >= 3:
        name = str(item[0])
        port = int(item[1])
        url = str(item[2])
        parsed = urllib.parse.urlparse(url)
        host = parsed.hostname or "127.0.0.1"
        return name, host, port, url
    raise ValueError(f"invalid llm endpoint entry: {item!r}")


def probe_llm(cfg: dict):
    import concurrent.futures

    out = {}
    if which_cached("nvidia-smi"):
        rc, g_out, g_err, _ = run_raw(
            [
                "nvidia-smi",
                "--id=0",
                "--query-gpu=name,memory.used,memory.free,memory.total,utilization.gpu,temperature.gpu",
                "--format=csv,noheader,nounits",
            ],
            timeout=3,
        )
        parsed_gpu = parse_nvidia_smi_csv(g_out) if rc == 0 else None
        if parsed_gpu:
            out["gpu"] = parsed_gpu
        else:
            out["gpu_err"] = (g_err or g_out).strip()[:120] or f"nvidia-smi rc={rc}"
    else:
        out["gpu_err"] = "nvidia-smi not found"

    endpoints = []
    for raw_ep in cfg.get("llm_endpoints") or []:
        try:
            endpoints.append(normalize_llm_endpoint(raw_ep))
        except (ValueError, TypeError):
            continue

    gws = {}

    def check_gw(item):
        name, host, port, url = item
        if not tcp_open(host, port, 0.25):
            return name, {"host": host, "port": port, "listening": False}
        res = http_probe(url, timeout=1.0, proxy_url="")
        return name, {
            "host": host,
            "port": port,
            "listening": True,
            "health_status": res["status"],
            "ms": res["ms"],
            "body": res.get("body", "")[:120],
        }

    if endpoints:
        with concurrent.futures.ThreadPoolExecutor(max_workers=min(8, len(endpoints))) as ex:
            for name, info in ex.map(check_gw, endpoints):
                gws[name] = info
    out["gateways"] = gws

    pid_files = cfg.get("pid_files") or {}
    if isinstance(pid_files, dict) and pid_files:
        pids = {}
        for name, raw_path in pid_files.items():
            p = Path(expand_user_path(str(raw_path)))
            if p.is_file():
                try:
                    pids[str(name)] = p.read_text(encoding="utf-8", errors="replace").strip()
                except OSError:
                    pass
        if pids:
            out["pids"] = pids
    return out


def probe_net(cfg: dict, check_wan: bool = False):
    info = {
        "env_http_proxy": os.environ.get("HTTP_PROXY") or os.environ.get("http_proxy") or "",
        "env_https_proxy": os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy") or "",
        "env_no_proxy": os.environ.get("NO_PROXY") or os.environ.get("no_proxy") or "",
    }
    win_proxy_server = ""
    if os.name == "nt":
        try:
            import winreg

            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Internet Settings",
            ) as k:
                enable = winreg.QueryValueEx(k, "ProxyEnable")[0]
                info["win_proxy_enable"] = enable
                try:
                    win_proxy_server = winreg.QueryValueEx(k, "ProxyServer")[0]
                    info["win_proxy_server"] = win_proxy_server
                except FileNotFoundError:
                    info["win_proxy_server"] = ""
        except Exception:
            pass

    if os.name == "nt" and which_cached("netsh"):
        rc, wh_out, _, _ = run_raw(["netsh", "winhttp", "show", "proxy"], timeout=3)
        if rc == 0:
            info["winhttp"] = " ".join(line.strip() for line in wh_out.splitlines() if line.strip())[:160]

    effective_proxy = resolve_proxy_url(cfg)
    if not effective_proxy and info.get("win_proxy_enable") and win_proxy_server:
        effective_proxy = normalize_proxy_url(win_proxy_server)

    info["proxy_url"] = effective_proxy
    p_host, p_port = parse_proxy_host_port(effective_proxy)
    if p_host and p_port:
        info["proxy_open"] = tcp_open(p_host, p_port, 0.25)
    else:
        info["proxy_open"] = False

    if check_wan:
        import concurrent.futures

        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as ex:
            f_dir = ex.submit(http_probe, "https://ip.sb", 3.5, "")
            if effective_proxy:
                f_prx = ex.submit(http_probe, "https://api.github.com/zen", 4.0, effective_proxy)
            else:
                f_prx = ex.submit(http_probe, "https://api.github.com/zen", 4.0, "")
            info["wan_direct_ip_sb"] = f_dir.result()
            info["github_zen"] = f_prx.result()
    return info


def find_missing_runtime_paths(config_text: str, exists_fn=os.path.exists) -> list:
    """Extract Windows absolute runtime paths from a Codex TOML config and return missing ones."""
    paths = sorted(set(re.findall(r"[A-Za-z]:\\[^\"'\r\n]+", config_text or "")))
    return [
        p
        for p in paths
        if ("runtimes" in p.lower() or "openai\\codex" in p.lower()) and not exists_fn(p)
    ]


def probe_codex(cfg: dict):
    import shutil

    which = shutil.which("codex")
    res = {
        "which_codex": which or "(not in PATH)",
    }
    if os.name == "nt":
        local_app = os.environ.get("LOCALAPPDATA", "")
        if local_app:
            standalone = Path(local_app) / "Programs" / "OpenAI" / "Codex" / "bin" / "codex.exe"
            res["standalone_codex_exe"] = standalone.exists()

    if which:
        if os.name == "nt" and which.lower().endswith((".cmd", ".bat")):
            cmd = ["cmd.exe", "/c", which, "--version"]
        else:
            cmd = [which, "--version"]
        rc, out, _, _ = run_raw(cmd, timeout=4)
        res["cli_version"] = out.strip() if rc == 0 else f"err(rc={rc})"
    else:
        res["cli_version"] = "(not installed)"

    cfg_override = str(cfg.get("codex_config_path") or "").strip()
    cfg_path = Path(expand_user_path(cfg_override)) if cfg_override else (Path.home() / ".codex" / "config.toml")
    res["config_path"] = str(cfg_path)
    res["config_exists"] = cfg_path.is_file()
    if cfg_path.is_file():
        txt = cfg_path.read_text(encoding="utf-8", errors="replace")
        missing = find_missing_runtime_paths(txt)
        res["config_missing_runtime_paths"] = missing[:10]
        res["config_runtime_ok"] = len(missing) == 0
    return res


def probe_git(repo_path: str):
    import concurrent.futures

    p = os.path.abspath(repo_path or ".")
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
        f_br = ex.submit(run_raw, ["git", "-C", p, "rev-parse", "--abbrev-ref", "HEAD"], 4)
        f_st = ex.submit(run_raw, ["git", "-C", p, "status", "--porcelain", "-b"], 4)
        f_lg = ex.submit(run_raw, ["git", "-C", p, "log", "-n", "5", "--oneline"], 4)
        f_rm = ex.submit(run_raw, ["git", "-C", p, "remote", "-v"], 4)
    rc_br, br, err_br, _ = f_br.result()
    if rc_br != 0:
        return {"path": p, "is_git": False, "err": err_br.strip()[:160]}
    _, st, _, _ = f_st.result()
    _, lg, _, _ = f_lg.result()
    _, rm, _, _ = f_rm.result()
    st_lines = st.splitlines()
    header = st_lines[0] if st_lines else ""
    dirty = st_lines[1:]
    return {
        "path": p,
        "is_git": True,
        "branch": br.strip(),
        "tracking": header,
        "dirty_count": len(dirty),
        "dirty_sample": dirty[:15],
        "recent_commits": lg.splitlines(),
        "remotes": sorted(set(rm.splitlines())),
    }


def cmd_probe(args, cfg: dict):
    t0 = time.perf_counter()
    target = args.target
    data = {}
    if target == "all":
        import concurrent.futures

        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
            f_sys = ex.submit(probe_sys, cfg)
            f_llm = ex.submit(probe_llm, cfg)
            f_net = ex.submit(probe_net, cfg, args.wan)
            f_cdx = ex.submit(probe_codex, cfg)
            data["sys"] = f_sys.result()
            data["llm"] = f_llm.result()
            data["net"] = f_net.result()
            data["codex"] = f_cdx.result()
    elif target == "sys":
        data = probe_sys(cfg)
    elif target == "llm":
        data = probe_llm(cfg)
    elif target == "net":
        data = probe_net(cfg, args.wan)
    elif target == "codex":
        data = probe_codex(cfg)
    elif target == "git":
        data = probe_git(args.path)
    data["_elapsed_ms"] = round((time.perf_counter() - t0) * 1000, 1)

    if args.json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
        return 0

    def render_section(k, v):
        if k == "sys":
            d_str = " | ".join(
                f"{d}:{i['free_gb']}GB free ({i['used_pct']}%)" for d, i in v["disks"].items()
            )
            print(f"[SYS] Disks: {d_str or '(none)'}")
            if v["wsl"]:
                print("      WSL  : " + " ; ".join(v["wsl"][1:5]))
        elif k == "llm":
            g = v.get("gpu")
            if g:
                print(
                    f"[LLM] GPU  : {g['name']} | VRAM {g['vram_free_mb']}MB free / "
                    f"{g['vram_total_mb']}MB | util={g['util_pct']}% | {g['temp_c']}C"
                )
            elif v.get("gpu_err"):
                print(f"[LLM] GPU  : ({v['gpu_err']})")
            gw_parts = []
            for name, gi in v.get("gateways", {}).items():
                st = f"UP({gi['health_status']},{gi['ms']}ms)" if gi["listening"] else "DOWN"
                gw_parts.append(f"{name}:{gi['port']}={st}")
            print(f"      GWs  : {' | '.join(gw_parts) if gw_parts else '(none configured)'}")
            for pname, pid in v.get("pids", {}).items():
                print(f"      PID  : {pname}={pid}")
        elif k == "net":
            if v.get("proxy_url"):
                p_st = "OPEN" if v.get("proxy_open") else "CLOSED"
                proxy_summary = f"{v['proxy_url']} ({p_st})"
            else:
                proxy_summary = "(none)"
            extras = []
            if "win_proxy_enable" in v:
                extras.append(f"WinProxy={v.get('win_proxy_enable')}:{v.get('win_proxy_server', '')}")
            if v.get("winhttp"):
                extras.append(f"WinHTTP={v['winhttp']}")
            tail = (" | " + " | ".join(extras)) if extras else ""
            print(f"[NET] Proxy={proxy_summary}{tail}")
            if "wan_direct_ip_sb" in v:
                print(f"      Direct ip.sb: {v['wan_direct_ip_sb']} | GitHub: {v['github_zen']}")
        elif k == "codex":
            print(
                f"[CDX] CLI={v['cli_version']} ({v['which_codex']}) | "
                f"ConfigExists={v.get('config_exists')} | RuntimePathsOK={v.get('config_runtime_ok')}"
            )
            if v.get("config_missing_runtime_paths"):
                print(f"      MISSING: {v['config_missing_runtime_paths']}")
        elif k == "git":
            if not v.get("is_git"):
                print(f"[GIT] Not a git repo: {v['path']} ({v.get('err', '')})")
                return
            print(f"[GIT] {v['path']} | {v['tracking']} | dirty={v['dirty_count']}")
            for c in v["recent_commits"]:
                print(f"      {c}")
            if v["dirty_sample"]:
                print("      Dirty: " + ", ".join(v["dirty_sample"][:8]))

    if target == "all":
        for sec in ("sys", "llm", "net", "codex"):
            render_section(sec, data[sec])
    else:
        render_section(target, data)
    print(f"[DONE] {data['_elapsed_ms']} ms")
    return 0


# ---------------------------------------------------------------------------
# Subcommand: sql (safe read-only URI SQLite query & schema dump)
# ---------------------------------------------------------------------------
def build_sqlite_ro_uri(db_path: str) -> str:
    """Build a cross-platform read-only immutable SQLite URI for any file path."""
    return Path(os.path.abspath(db_path)).as_uri() + "?mode=ro&immutable=1"


def cmd_sql(args, _cfg: dict):
    import sqlite3

    db = os.path.abspath(args.db)
    if not os.path.exists(db):
        print(f"ERROR: database not found: {db}", file=sys.stderr)
        return 2
    uri = build_sqlite_ro_uri(db)
    try:
        conn = sqlite3.connect(uri, uri=True)
    except sqlite3.Error as e:
        print(f"ERROR: cannot open database: {e}", file=sys.stderr)
        return 1
    cur = conn.cursor()
    try:
        if args.schema or args.tables:
            rows = cur.execute(
                "SELECT name, sql FROM sqlite_master WHERE type='table' ORDER BY name"
            ).fetchall()
            out = []
            for name, sql in rows:
                safe_name = name.replace('"', '""')
                try:
                    cnt = cur.execute(f'SELECT COUNT(*) FROM "{safe_name}"').fetchone()[0]
                except Exception:
                    cnt = -1
                if args.json:
                    out.append({"table": name, "rows": cnt, "sql": sql if args.schema else None})
                else:
                    if args.schema:
                        sql_one = " ".join((sql or "").split())[:220]
                        print(f"{name} ({cnt} rows): {sql_one}")
                    else:
                        print(f"{name}\t{cnt}")
            if args.json:
                print(json.dumps(out, ensure_ascii=False, indent=2))
            return 0

        query = sys.stdin.read() if args.stdin else args.query
        if not query or not query.strip():
            print("ERROR: provide SQL query, --stdin, --tables, or --schema", file=sys.stderr)
            return 2
        cur.execute(query)
        cols = [d[0] for d in (cur.description or [])]
        rows = cur.fetchmany(args.limit) if args.limit > 0 else cur.fetchall()
        if args.json:
            print(
                json.dumps(
                    [dict(zip(cols, r)) for r in rows],
                    ensure_ascii=False,
                    indent=2,
                    default=str,
                )
            )
        else:
            if cols:
                print("\t".join(cols))
            for r in rows:
                print("\t".join(sanitize_text(str(x))[:300].replace("\n", " ") for x in r))
        return 0
    except sqlite3.Error as e:
        print(f"ERROR: SQL execution failed: {e}", file=sys.stderr)
        return 1
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Subcommand: log (binary/NUL/UTF-16LE/GBK-safe log reader)
# ---------------------------------------------------------------------------
def cmd_log(args, _cfg: dict):
    p = os.path.abspath(args.file)
    if not os.path.exists(p):
        print(f"ERROR: file not found: {p}", file=sys.stderr)
        return 2
    with open(p, "rb") as f:
        raw = f.read()
    text = sanitize_text(decode_smart(raw))
    lines = text.splitlines()
    total = len(lines)
    if args.grep:
        flags = re.IGNORECASE if args.ignore_case else 0
        try:
            pat = re.compile(args.grep, flags)
        except re.error as e:
            print(f"ERROR: invalid regex: {e}", file=sys.stderr)
            return 2
        hit_idx = [i for i, line in enumerate(lines) if pat.search(line)]
        selected = []
        seen = set()
        for idx in hit_idx:
            for j in range(max(0, idx - args.context), min(total, idx + args.context + 1)):
                if j not in seen:
                    seen.add(j)
                    selected.append((j + 1, lines[j]))
        if args.tail:
            selected = selected[-args.tail :]
        elif args.head:
            selected = selected[: args.head]
        if args.json:
            print(
                json.dumps(
                    {
                        "file": p,
                        "total_lines": total,
                        "matches": len(hit_idx),
                        "lines": [{"line": ln, "text": txt} for ln, txt in selected],
                    },
                    ensure_ascii=False,
                    indent=2,
                )
            )
            return 0
        print(f"# {p} | total_lines={total} | matches={len(hit_idx)} | shown={len(selected)}")
        for ln, txt in selected:
            print(f"{ln}: {txt}")
        return 0

    if args.tail:
        start = max(0, total - args.tail)
        sub = [(i, txt) for i, txt in enumerate(lines[start:], start + 1)]
        label = f"tail={len(sub)}"
    elif args.head:
        sub = [(i, txt) for i, txt in enumerate(lines[: args.head], 1)]
        label = f"head={len(sub)}"
    else:
        cap = 200
        sub = [(i, txt) for i, txt in enumerate(lines[:cap], 1)]
        label = f"shown={len(sub)}"

    if args.json:
        print(
            json.dumps(
                {
                    "file": p,
                    "total_lines": total,
                    "lines": [{"line": ln, "text": txt} for ln, txt in sub],
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0

    print(f"# {p} | total_lines={total} | {label}")
    for ln, txt in sub:
        print(f"{ln}: {txt}")
    return 0


# ---------------------------------------------------------------------------
# Subcommand: data (JSON / JSONC / TOML / YAML reader with dot-path extraction)
# ---------------------------------------------------------------------------
def load_structured(path: str):
    ext = os.path.splitext(path)[1].lower()
    with open(path, "rb") as f:
        raw = f.read()
    txt = decode_smart(raw)
    if ext == ".toml":
        try:
            import tomllib
        except ImportError:
            raise RuntimeError("tomllib unavailable (requires Python 3.11+)")
        return tomllib.loads(txt)
    if ext in (".yaml", ".yml"):
        yq = which_cached("yq")
        if yq:
            rc, out, err, _ = run_raw([yq, "-o=json", ".", path], timeout=5)
            if rc == 0:
                return json.loads(out)
            raise RuntimeError(err.strip() or f"yq failed (rc={rc})")
        raise RuntimeError("yq not found on PATH for YAML parsing")
    # Default JSON / JSONC
    try:
        return json.loads(txt)
    except json.JSONDecodeError:
        return json.loads(strip_jsonc_comments(txt))


def cmd_data(args, _cfg: dict):
    p = os.path.abspath(args.file)
    if not os.path.exists(p):
        print(f"ERROR: file not found: {p}", file=sys.stderr)
        return 2
    try:
        obj = load_structured(p)
    except Exception as e:
        print(f"ERROR: failed to parse {p}: {e}", file=sys.stderr)
        return 1
    if args.keypath:
        for part in args.keypath.split("."):
            if isinstance(obj, list) and part.isdigit():
                idx = int(part)
                if 0 <= idx < len(obj):
                    obj = obj[idx]
                else:
                    print(f"ERROR: index out of range: {part}", file=sys.stderr)
                    return 1
            elif isinstance(obj, dict) and part in obj:
                obj = obj[part]
            else:
                print(f"ERROR: key not found: {part}", file=sys.stderr)
                return 1
    if args.keys and isinstance(obj, dict):
        for k, v in obj.items():
            t = type(v).__name__
            sz = len(v) if isinstance(v, (dict, list, str)) else ""
            print(f"{k}\t{t}\t{sz}")
        return 0
    print(json.dumps(obj, ensure_ascii=False, indent=2))
    return 0


# ---------------------------------------------------------------------------
# Subcommand: wsl (UTF-16LE clean list + LF no-BOM bash bridge)
# ---------------------------------------------------------------------------
def normalize_wsl_script(script: str) -> bytes:
    """Convert a shell snippet to LF-only, BOM-free UTF-8 bytes."""
    clean = script.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    if not clean.endswith("\n"):
        clean += "\n"
    return clean.encode("utf-8")


def build_wsl_cmd(distro: str = "") -> list:
    cmd = ["wsl.exe"]
    if distro and distro.strip():
        cmd += ["-d", distro.strip()]
    cmd += ["--", "bash", "-l", "-s"]
    return cmd


def cmd_wsl(args, cfg: dict):
    if args.list or (not args.run and not args.stdin):
        rc, out, err, _ = run_raw(["wsl.exe", "--list", "--verbose"], timeout=6)
        for line in out.splitlines():
            clean = sanitize_text(line).strip()
            if clean:
                print(clean)
        if rc != 0 and err.strip():
            print(err.strip(), file=sys.stderr)
        return rc
    script = sys.stdin.read() if args.stdin else args.run
    distro = args.distro if args.distro is not None else cfg.get("wsl_distro", "")
    rc, out, err, _ = run_raw(
        build_wsl_cmd(distro),
        timeout=args.timeout,
        input_bytes=normalize_wsl_script(script),
    )
    if out:
        sys.stdout.write(sanitize_text(out))
    if err:
        sys.stderr.write(sanitize_text(err))
    return rc


# ---------------------------------------------------------------------------
# Subcommand: http (UTF-8 safe direct or proxied HTTP probe)
# ---------------------------------------------------------------------------
def cmd_http(args, cfg: dict):
    import urllib.error
    import urllib.parse
    import urllib.request

    t0 = time.perf_counter()
    parsed_url = urllib.parse.urlparse(args.url)
    if parsed_url.scheme not in ("http", "https"):
        print(f"ERROR: unsupported URL scheme: {args.url}", file=sys.stderr)
        return 2

    effective_proxy = resolve_proxy_url(cfg)
    handlers = []
    if args.proxy:
        if not effective_proxy:
            print(
                "ERROR: --proxy requested but no proxy_url configured "
                "(set proxy_url in config or HTTP_PROXY/HTTPS_PROXY)",
                file=sys.stderr,
            )
            return 2
        handlers.append(
            urllib.request.ProxyHandler({"http": effective_proxy, "https": effective_proxy})
        )
    elif args.direct:
        handlers.append(urllib.request.ProxyHandler({}))
    else:
        if is_local_host(args.url) or not effective_proxy:
            handlers.append(urllib.request.ProxyHandler({}))
        else:
            handlers.append(
                urllib.request.ProxyHandler({"http": effective_proxy, "https": effective_proxy})
            )

    opener = urllib.request.build_opener(*handlers)
    method = "HEAD" if args.head else "GET"
    req = urllib.request.Request(
        args.url, method=method, headers={"User-Agent": f"rkit/{__version__}"}
    )
    try:
        with opener.open(req, timeout=args.timeout) as resp:
            raw = resp.read(args.max_bytes) if not args.head else b""
            dt = round((time.perf_counter() - t0) * 1000, 1)
            body = sanitize_text(decode_smart(raw))
            if args.json:
                try:
                    parsed = json.loads(body) if body else None
                except Exception:
                    parsed = body
                print(
                    json.dumps(
                        {"status": resp.status, "ms": dt, "url": resp.geturl(), "data": parsed},
                        ensure_ascii=False,
                        indent=2,
                    )
                )
            else:
                print(f"HTTP {resp.status} ({dt} ms) {resp.geturl()}")
                if body:
                    print(body)
            return 0
    except urllib.error.HTTPError as e:
        dt = round((time.perf_counter() - t0) * 1000, 1)
        print(f"HTTP {e.code} ({dt} ms) {e.reason}", file=sys.stderr)
        return 1
    except Exception as e:
        dt = round((time.perf_counter() - t0) * 1000, 1)
        print(f"ERROR ({dt} ms): {e}", file=sys.stderr)
        return 1


# ---------------------------------------------------------------------------
# Subcommand: search (rg / fd smart wrapper with output cap & 0-match safety)
# ---------------------------------------------------------------------------
def cmd_search(args, _cfg: dict):
    root = args.path or "."
    if args.files:
        fd = which_cached("fd")
        if not fd:
            print("ERROR: fd not found on PATH", file=sys.stderr)
            return 2
        extra = []
        if args.glob:
            extra += ["--glob", args.glob]
        extra += [args.pattern, root]
        cmd = build_fd_fast_cmd(fd, extra)
        rc, out, err, dt = run_raw(cmd, timeout=15)
        lines = [sanitize_text(line) for line in out.splitlines() if line.strip()]
        shown = lines[: args.max]
        print(f"# fd matches={len(lines)} shown={len(shown)} ({dt} ms)")
        for line in shown:
            print(line)
        if rc not in (0, 1) and err.strip():
            print(err.strip(), file=sys.stderr)
            return rc
        return 0

    rg = which_cached("rg")
    if not rg:
        print("ERROR: rg not found on PATH", file=sys.stderr)
        return 2
    extra = []
    if args.fixed:
        extra.append("-F")
    if args.glob:
        extra += ["--glob", args.glob]
    extra += [args.pattern, root]
    cmd = build_rg_fast_cmd(rg, extra)
    rc, out, err, dt = run_raw(cmd, timeout=15)
    lines = [sanitize_text(line) for line in out.splitlines() if line.strip()]
    shown = lines[: args.max]
    print(f"# rg matches={len(lines)} shown={len(shown)} ({dt} ms)")
    for line in shown:
        print(line)
    if rc not in (0, 1) and err.strip():
        print(err.strip(), file=sys.stderr)
        return rc
    return 0


# ---------------------------------------------------------------------------
# Subcommand: bench (objective before/after A/B verification)
# ---------------------------------------------------------------------------
def resolve_fast_launcher() -> tuple:
    """Find the fastest available rkit launcher (native binary > rkit.cmd > python)."""
    import shutil

    here = Path(__file__).resolve().parent
    candidates = []
    if os.name == "nt":
        candidates.extend(
            [
                ("rkit.exe(native)", [str(here / "rkit.exe")]),
                ("rkit.exe(native)", [str(here / "native" / "rkit.exe")]),
            ]
        )
        which_exe = shutil.which("rkit.exe")
        if which_exe:
            candidates.append(("rkit.exe(PATH)", [which_exe]))
        candidates.append(("rkit.cmd", [str(here / "rkit.cmd")]))
    else:
        candidates.extend(
            [
                ("rkit(native)", [str(here / "rkit")]),
                ("rkit(native)", [str(here / "native" / "rkit")]),
            ]
        )
    for label, cmd in candidates:
        if os.path.isfile(cmd[0]):
            return label, cmd
    return "rkit.py", [sys.executable, "-I", "-S", os.path.abspath(__file__)]


def cmd_bench(args, cfg: dict):
    import sqlite3
    import tempfile

    repo = args.repo or cfg.get("bench_repo") or os.getcwd()
    repo = os.path.abspath(expand_user_path(repo))
    if not os.path.exists(repo):
        repo = os.getcwd()

    pattern = args.pattern or "return"
    self_py = [sys.executable, "-I", "-S", os.path.abspath(__file__)]
    fast_label, fast_cmd = resolve_fast_launcher()
    print(f"=== rkit A/B Core-Call Benchmark (target={repo}, pattern={pattern!r}, fast={fast_label}) ===")

    # 1. Full-text code search: legacy PS/grep vs zero-Python `rkit grep` & Python `rkit search`
    grep_cmd = fast_cmd + ["grep", pattern, repo]
    if args.glob:
        grep_cmd += ["--glob", args.glob]
    r_grep = run_raw(grep_cmd, timeout=15)
    dt_grep = r_grep[3]
    bytes_grep = len(r_grep[1].encode("utf-8"))

    search_cmd = self_py + ["search", pattern, repo, "--max", "20"]
    if args.glob:
        search_cmd += ["--glob", args.glob]
    r_search = run_raw(search_cmd, timeout=15)
    dt_search = r_search[3]
    bytes_search = len(r_search[1].encode("utf-8"))

    if os.name == "nt" and which_cached("powershell.exe"):
        safe_repo = repo.replace("'", "''")
        safe_pat = pattern.replace("'", "''")
        safe_glob = args.glob.replace("'", "''") if args.glob else ""
        include_clause = f" -Include '{safe_glob}'" if safe_glob else ""
        ps_search = (
            f"Get-ChildItem '{safe_repo}' -Recurse -File{include_clause} "
            f"| Select-String -Pattern '{safe_pat}' -SimpleMatch "
            f"| Select-Object -First 20 "
            f"| Format-Table Path,LineNumber,Line -AutoSize | Out-String -Width 160"
        )
        r_base_search = run_raw(["powershell.exe", "-NoProfile", "-Command", ps_search], timeout=30)
        base_label = "PS"
    else:
        r_base_search = run_raw(["grep", "-rnF", pattern, repo], timeout=30)
        base_label = "grep"
    dt_base_search = r_base_search[3]
    bytes_base_search = len(r_base_search[1].encode("utf-8"))

    # 2. Code file enumeration: legacy PS/find vs zero-Python `rkit files` & Python `rkit search --files`
    r_files = run_raw(fast_cmd + ["files", ".", repo], timeout=15)
    dt_files = r_files[3]
    r_fd_wrap = run_raw(self_py + ["search", ".", repo, "--files", "--max", "20"], timeout=15)
    dt_fd_wrap = r_fd_wrap[3]
    if os.name == "nt" and which_cached("powershell.exe"):
        safe_repo = repo.replace("'", "''")
        r_base_files = run_raw(
            ["powershell.exe", "-NoProfile", "-Command", f"(Get-ChildItem '{safe_repo}' -Recurse -File).Count"],
            timeout=30,
        )
    else:
        r_base_files = run_raw(["find", repo, "-type", "f"], timeout=30)
    dt_base_files = r_base_files[3]

    # 3. Multi-domain triage comparison
    r_probe = run_raw(self_py + ["probe", "all"], timeout=15)
    dt_probe = r_probe[3]
    bytes_probe = len(r_probe[1].encode("utf-8"))

    dt_legacy_triage = 0.0
    bytes_legacy_triage = 0
    if os.name == "nt" and which_cached("powershell.exe"):
        legacy_cmds = [
            ["powershell.exe", "-NoProfile", "-Command", "Get-PSDrive -PSProvider FileSystem | Format-Table -AutoSize"],
            ["powershell.exe", "-NoProfile", "-Command", "wsl.exe --list --verbose"],
            [
                "powershell.exe",
                "-NoProfile",
                "-Command",
                "nvidia-smi --id=0 --query-gpu=memory.free,utilization.gpu --format=csv,noheader",
            ],
            [
                "powershell.exe",
                "-NoProfile",
                "-Command",
                "Get-ItemProperty 'HKCU:\\Software\\Microsoft\\Windows\\CurrentVersion\\Internet Settings' "
                "| Select-Object ProxyEnable,ProxyServer; netsh winhttp show proxy",
            ],
        ]
        for c in legacy_cmds:
            _, o, _, dt = run_raw(c, timeout=15)
            dt_legacy_triage += dt
            bytes_legacy_triage += len(o.encode("utf-8"))

    # 4. SQLite read-only schema check on ephemeral database
    with tempfile.TemporaryDirectory(prefix="rkit-bench-") as tmpdir:
        tmp_db = os.path.join(tmpdir, "sample.db")
        conn = sqlite3.connect(tmp_db)
        conn.execute("CREATE TABLE items (id INTEGER PRIMARY KEY, name TEXT)")
        conn.executemany("INSERT INTO items (name) VALUES (?)", [(f"item-{i}",) for i in range(50)])
        conn.commit()
        conn.close()
        r_sql = run_raw(self_py + ["sql", tmp_db, "--tables"], timeout=10)
        dt_sql_rkit = r_sql[3]

    # 5. WSL clean bridge (Windows only, when wsl.exe exists)
    r_wsl = None
    if os.name == "nt" and which_cached("wsl.exe"):
        r_wsl = run_raw(self_py + ["wsl", "--run", "echo ok_$(uname -r)"], timeout=10)

    print(
        f"1a. Codebase grep (fast)  : {base_label}={dt_base_search:7.1f}ms ({bytes_base_search:5d}B) "
        f"vs rkit grep={dt_grep:6.1f}ms ({bytes_grep:5d}B) "
        f"=> {dt_base_search / max(dt_grep, 0.1):5.1f}x faster"
    )
    print(
        f"1b. Codebase search (cap) : {base_label}={dt_base_search:7.1f}ms ({bytes_base_search:5d}B) "
        f"vs rkit search={dt_search:6.1f}ms ({bytes_search:4d}B) "
        f"=> {dt_base_search / max(dt_search, 0.1):5.1f}x faster"
    )
    print(
        f"2a. File enum (fast)      : {base_label}={dt_base_files:7.1f}ms          "
        f"vs rkit files={dt_files:6.1f}ms          "
        f"=> {dt_base_files / max(dt_files, 0.1):5.1f}x faster"
    )
    print(
        f"2b. File enum (capped)    : {base_label}={dt_base_files:7.1f}ms          "
        f"vs rkit search -f={dt_fd_wrap:6.1f}ms      "
        f"=> {dt_base_files / max(dt_fd_wrap, 0.1):5.1f}x faster"
    )
    if dt_legacy_triage > 0:
        print(
            f"3.  Host+LLM+Net triage   : 4x PS={dt_legacy_triage:6.1f}ms ({bytes_legacy_triage:4d}B, 4 turns) "
            f"vs 1x rkit probe={dt_probe:6.1f}ms ({bytes_probe:4d}B, 1 turn) "
            f"=> {dt_legacy_triage / max(dt_probe, 0.1):4.1f}x faster exec + 4x fewer LLM turns"
        )
    else:
        print(f"3.  Host+LLM+Net triage   : 1x rkit probe={dt_probe:6.1f}ms ({bytes_probe:4d}B)")
    print(f"4.  Ephemeral SQLite RO   : rkit sql --tables = {dt_sql_rkit:5.1f}ms (0 locks, 0 quoting errors)")
    if r_wsl is not None:
        print(f"5.  WSL LF/no-BOM bridge  : rkit wsl --run    = {r_wsl[3]:5.1f}ms rc={r_wsl[0]} out={r_wsl[1].strip()}")
    return 0


# ---------------------------------------------------------------------------
# CLI argument parser & entrypoint
# ---------------------------------------------------------------------------
def build_parser():
    import argparse

    p = argparse.ArgumentParser(
        prog="rkit",
        description="ROGug Kit — High-Speed Core Agent CLI Accelerator",
    )
    p.add_argument("--version", action="version", version=f"rkit {__version__}")
    p.add_argument("--config", default=None, help="Path to rkit JSON config file (overrides RKIT_CONFIG)")
    sub = p.add_subparsers(dest="cmd", required=True)

    sg = sub.add_parser(
        "grep",
        aliases=["rg"],
        help="Native-speed ripgrep full-text code search (zero-Python via rkit.exe/rkit.cmd)",
        add_help=False,
    )
    sg.add_argument("rg_args", nargs=argparse.REMAINDER)
    sg.set_defaults(func=cmd_grep)

    sfi = sub.add_parser(
        "files",
        aliases=["fd"],
        help="Native-speed fd code file enumeration (zero-Python via rkit.exe/rkit.cmd)",
        add_help=False,
    )
    sfi.add_argument("fd_args", nargs=argparse.REMAINDER)
    sfi.set_defaults(func=cmd_files)

    sp = sub.add_parser("probe", help="1-shot parallel system/LLM/net/codex/git snapshot")
    sp.add_argument("target", nargs="?", default="all", choices=["all", "sys", "llm", "net", "codex", "git"])
    sp.add_argument("path", nargs="?", default=".")
    sp.add_argument("--wan", action="store_true", help="Also run direct WAN + GitHub checks")
    sp.add_argument("--json", action="store_true")
    sp.set_defaults(func=cmd_probe)

    ss = sub.add_parser("sql", help="Safe read-only SQLite query/schema tool")
    ss.add_argument("db")
    ss.add_argument("query", nargs="?", default="")
    ss.add_argument("--schema", action="store_true")
    ss.add_argument("--tables", action="store_true")
    ss.add_argument("--stdin", action="store_true")
    ss.add_argument("--limit", type=int, default=100)
    ss.add_argument("--json", action="store_true")
    ss.set_defaults(func=cmd_sql)

    sl = sub.add_parser("log", help="Binary/NUL/UTF-16LE/GBK-safe log reader")
    sl.add_argument("file")
    sl.add_argument("--tail", type=int, default=0)
    sl.add_argument("--head", type=int, default=0)
    sl.add_argument("--grep", default="")
    sl.add_argument("-i", "--ignore-case", action="store_true")
    sl.add_argument("-C", "--context", type=int, default=0)
    sl.add_argument("--json", action="store_true")
    sl.set_defaults(func=cmd_log)

    sd = sub.add_parser("data", help="UTF-8 JSON/JSONC/TOML/YAML reader")
    sd.add_argument("file")
    sd.add_argument("keypath", nargs="?", default="")
    sd.add_argument("--keys", action="store_true")
    sd.set_defaults(func=cmd_data)

    sw = sub.add_parser("wsl", help="UTF-16LE clean list & LF/no-BOM bash bridge")
    sw.add_argument("--list", action="store_true")
    sw.add_argument("--run", default="")
    sw.add_argument("--stdin", action="store_true")
    sw.add_argument("-d", "--distro", default=None, help="WSL distro name (default: config or system default)")
    sw.add_argument("--timeout", type=int, default=30)
    sw.set_defaults(func=cmd_wsl)

    sh = sub.add_parser("http", help="UTF-8 safe direct or proxied HTTP probe")
    sh.add_argument("url")
    sh.add_argument("--direct", action="store_true")
    sh.add_argument("--proxy", action="store_true")
    sh.add_argument("--head", action="store_true")
    sh.add_argument("--json", action="store_true")
    sh.add_argument("--timeout", type=float, default=6.0)
    sh.add_argument("--max-bytes", type=int, default=65536)
    sh.set_defaults(func=cmd_http)

    sf = sub.add_parser("search", help="High-speed rg/fd wrapper with output caps & 0-match safety")
    sf.add_argument("pattern")
    sf.add_argument("path", nargs="?", default=".")
    sf.add_argument("--files", action="store_true")
    sf.add_argument("--glob", default="")
    sf.add_argument("--fixed", action="store_true")
    sf.add_argument("--max", type=int, default=80)
    sf.set_defaults(func=cmd_search)

    sb = sub.add_parser("bench", help="Run controlled before/after A/B benchmarks")
    sb.add_argument("repo", nargs="?", default="")
    sb.add_argument("--pattern", default="return", help="Search token used in A/B text benchmark")
    sb.add_argument("--glob", default="", help="Optional file glob for text search benchmark")
    sb.set_defaults(func=cmd_bench)

    return p


def parse_cli_args(argv=None):
    """Parse CLI args, intercepting grep/rg and files/fd so leading flags pass through verbatim."""
    raw = list(sys.argv[1:] if argv is None else argv)
    if raw == ["--version"]:
        print(f"rkit {__version__}")
        raise SystemExit(0)

    idx = 0
    config_path = None
    while idx < len(raw):
        tok = raw[idx]
        if tok == "--config" and idx + 1 < len(raw):
            config_path = raw[idx + 1]
            idx += 2
        elif tok.startswith("--config="):
            config_path = tok.split("=", 1)[1]
            idx += 1
        else:
            break

    if idx < len(raw):
        sub = raw[idx].lower()
        if sub in ("grep", "rg"):
            from types import SimpleNamespace

            return SimpleNamespace(
                cmd=sub,
                config=config_path,
                rg_args=raw[idx + 1 :],
                func=cmd_grep,
            )
        if sub in ("files", "fd"):
            from types import SimpleNamespace

            return SimpleNamespace(
                cmd=sub,
                config=config_path,
                fd_args=raw[idx + 1 :],
                func=cmd_files,
            )

    parser = build_parser()
    return parser.parse_args(raw)


def main(argv=None):
    args = parse_cli_args(argv)
    cfg = load_config(args.config)
    return args.func(args, cfg)


if __name__ == "__main__":
    sys.exit(main())
