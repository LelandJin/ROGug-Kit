#!/usr/bin/env python3
"""Comprehensive stdlib unit & integration tests for ROGug Kit (rkit)."""

import contextlib
import http.server
import io
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parent.parent
RKIT_DIR = REPO_ROOT / "rkit"
RKIT_PY = RKIT_DIR / "rkit.py"
RKIT_CMD = RKIT_DIR / "rkit.cmd"
EXAMPLE_CONFIG = RKIT_DIR / "rkit.config.example.json"

if str(RKIT_DIR) not in sys.path:
    sys.path.insert(0, str(RKIT_DIR))

import rkit  # noqa: E402


def run_cli(argv, cfg_override=None, stdin_text=None):
    """Invoke rkit CLI in-process, capturing stdout/stderr and exit code."""
    out_buf = io.StringIO()
    err_buf = io.StringIO()
    args = rkit.parse_cli_args(argv)
    cfg = cfg_override if cfg_override is not None else rkit.load_config(args.config)
    with contextlib.redirect_stdout(out_buf), contextlib.redirect_stderr(err_buf):
        if stdin_text is not None:
            orig_stdin = sys.stdin
            sys.stdin = io.StringIO(stdin_text)
            try:
                rc = args.func(args, cfg)
            finally:
                sys.stdin = orig_stdin
        else:
            rc = args.func(args, cfg)
    return rc, out_buf.getvalue(), err_buf.getvalue()


class TestSanitizationAndDecoding(unittest.TestCase):
    def test_sanitize_text_strips_ansi_and_control_chars(self):
        raw = "\x1b[31mERR\x1b[0m\x00:\x07 hello\tworld\n中文\x1f!"
        self.assertEqual(rkit.sanitize_text(raw), "ERR: hello\tworld\n中文!")

    def test_decode_smart_utf8_and_bom(self):
        self.assertEqual(rkit.decode_smart(b""), "")
        self.assertEqual(rkit.decode_smart("hello 世界".encode("utf-8")), "hello 世界")
        self.assertEqual(rkit.decode_smart(b"\xef\xbb\xbfhello"), "hello")

    def test_decode_smart_utf16_with_and_without_bom(self):
        sample = "  NAME            STATE           VERSION\r\n* Ubuntu          Running         2\r\n"
        self.assertEqual(rkit.decode_smart(sample.encode("utf-16")), sample)
        self.assertEqual(rkit.decode_smart(sample.encode("utf-16-le")), sample)

    def test_decode_smart_gb18030_fallback(self):
        text = "测试日志输出 OK"
        raw = text.encode("gb18030")
        self.assertEqual(rkit.decode_smart(raw), text)

    def test_strip_jsonc_comments_preserves_urls(self):
        raw = """
        {
          // full line comment
          "url": "http://127.0.0.1:8080/health", /* block comment */
          "note": "contains // and /* not a comment */", // trailing comment
          "count": 42
        }
        """
        parsed = json.loads(rkit.strip_jsonc_comments(raw))
        self.assertEqual(parsed["url"], "http://127.0.0.1:8080/health")
        self.assertEqual(parsed["note"], "contains // and /* not a comment */")
        self.assertEqual(parsed["count"], 42)


class TestConfig(unittest.TestCase):
    def test_example_config_is_valid_and_generic(self):
        self.assertTrue(EXAMPLE_CONFIG.is_file())
        cfg = rkit.load_config(EXAMPLE_CONFIG)
        for key in ("disks", "wsl_distro", "proxy_url", "llm_endpoints", "codex_config_path", "bench_repo"):
            self.assertIn(key, cfg)
        self.assertEqual(cfg["proxy_url"], "")
        self.assertEqual(cfg["wsl_distro"], "")
        self.assertEqual(cfg["bench_repo"], "")

    def test_load_config_missing_file_returns_defaults(self):
        with tempfile.TemporaryDirectory() as td:
            cfg = rkit.load_config(Path(td) / "nonexistent.json")
            self.assertEqual(cfg, rkit.DEFAULT_CONFIG)
            # Ensure returned dict is a deep copy
            cfg["disks"].append("Z:\\")
            self.assertEqual(rkit.DEFAULT_CONFIG["disks"], [])

    def test_load_config_from_env_and_jsonc(self):
        with tempfile.TemporaryDirectory() as td:
            cfg_file = Path(td) / "custom.json"
            cfg_file.write_text(
                """
                {
                  // custom config
                  "disks": ["/"],
                  "wsl_distro": "Ubuntu-24.04",
                  "proxy_url": "http://127.0.0.1:7890",
                  "bench_repo": "/tmp/sample"
                }
                """,
                encoding="utf-8",
            )
            with mock.patch.dict(os.environ, {"RKIT_CONFIG": str(cfg_file)}):
                cfg = rkit.load_config()
            self.assertEqual(cfg["disks"], ["/"])
            self.assertEqual(cfg["wsl_distro"], "Ubuntu-24.04")
            self.assertEqual(cfg["proxy_url"], "http://127.0.0.1:7890")
            self.assertEqual(cfg["bench_repo"], "/tmp/sample")
            # Unspecified keys preserve defaults
            self.assertEqual(cfg["llm_endpoints"], rkit.DEFAULT_CONFIG["llm_endpoints"])

    def test_load_config_invalid_json_warns_and_falls_back(self):
        with tempfile.TemporaryDirectory() as td:
            bad = Path(td) / "bad.json"
            bad.write_text("{broken json", encoding="utf-8")
            err_buf = io.StringIO()
            with contextlib.redirect_stderr(err_buf):
                cfg = rkit.load_config(bad)
            self.assertIn("WARNING:", err_buf.getvalue())
            self.assertEqual(cfg, rkit.DEFAULT_CONFIG)


class TestProbeHelpers(unittest.TestCase):
    def test_parse_nvidia_smi_csv_int_float_and_na(self):
        line_int = "NVIDIA GeForce RTX 5090, 1024, 31583, 32607, 12, 41"
        parsed = rkit.parse_nvidia_smi_csv(line_int)
        self.assertEqual(
            parsed,
            {
                "name": "NVIDIA GeForce RTX 5090",
                "vram_used_mb": 1024,
                "vram_free_mb": 31583,
                "vram_total_mb": 32607,
                "util_pct": 12,
                "temp_c": 41,
            },
        )
        line_float = "NVIDIA RTX A6000, 1024.0, 47000.56, 49152.0, [N/A], 53.2"
        parsed_f = rkit.parse_nvidia_smi_csv(line_float)
        self.assertEqual(parsed_f["vram_used_mb"], 1024)
        self.assertEqual(parsed_f["vram_free_mb"], 47000.6)
        self.assertEqual(parsed_f["util_pct"], "[N/A]")
        self.assertEqual(parsed_f["temp_c"], 53.2)

        self.assertIsNone(rkit.parse_nvidia_smi_csv(""))
        self.assertIsNone(rkit.parse_nvidia_smi_csv("incomplete,1,2"))

    def test_normalize_llm_endpoint(self):
        self.assertEqual(
            rkit.normalize_llm_endpoint({"name": "ollama", "health_url": "http://127.0.0.1:11434/api/tags"}),
            ("ollama", "127.0.0.1", 11434, "http://127.0.0.1:11434/api/tags"),
        )
        self.assertEqual(
            rkit.normalize_llm_endpoint({"name": "local", "host": "127.0.0.1", "port": 9000}),
            ("local", "127.0.0.1", 9000, "http://127.0.0.1:9000/health"),
        )
        self.assertEqual(
            rkit.normalize_llm_endpoint(["vllm", 8000, "http://127.0.0.1:8000/health"]),
            ("vllm", "127.0.0.1", 8000, "http://127.0.0.1:8000/health"),
        )
        with self.assertRaises(ValueError):
            rkit.normalize_llm_endpoint("invalid")

    def test_proxy_normalization_and_local_host_detection(self):
        self.assertEqual(rkit.normalize_proxy_url("127.0.0.1:7890"), "http://127.0.0.1:7890")
        self.assertEqual(
            rkit.normalize_proxy_url("http=127.0.0.1:7890;https=127.0.0.1:7891"),
            "http://127.0.0.1:7891",
        )
        self.assertEqual(rkit.parse_proxy_host_port("http://127.0.0.1:7890"), ("127.0.0.1", 7890))
        self.assertEqual(rkit.parse_proxy_host_port(""), (None, None))

        self.assertTrue(rkit.is_local_host("http://127.0.0.1:8080/health"))
        self.assertTrue(rkit.is_local_host("http://localhost:11434/api/tags"))
        self.assertTrue(rkit.is_local_host("http://[::1]:8080/"))
        self.assertTrue(rkit.is_local_host("http://10.0.0.5:8080/"))
        self.assertTrue(rkit.is_local_host("http://172.16.0.10/"))
        self.assertFalse(rkit.is_local_host("https://api.github.com/zen"))
        self.assertFalse(rkit.is_local_host("https://example.com"))

    def test_find_missing_runtime_paths(self):
        toml_text = (
            'runtime_ok = "C:\\\\Tools\\\\OpenAI\\\\Codex\\\\runtimes\\\\ok.exe"\n'
            'runtime_missing = "C:\\\\Tools\\\\OpenAI\\\\Codex\\\\runtimes\\\\gone.exe"\n'
            'other = "C:\\\\Tools\\\\notes.txt"\n'
        )
        missing = rkit.find_missing_runtime_paths(
            toml_text,
            exists_fn=lambda p: p.endswith("ok.exe"),
        )
        self.assertEqual(missing, ["C:\\\\Tools\\\\OpenAI\\\\Codex\\\\runtimes\\\\gone.exe"])

    def test_probe_sys_json_runs_cleanly(self):
        rc, out, err = run_cli(["probe", "sys", "--json"])
        self.assertEqual(rc, 0, err)
        payload = json.loads(out)
        self.assertIn("disks", payload)
        self.assertIn("_elapsed_ms", payload)
        self.assertGreater(len(payload["disks"]), 0)

    def test_probe_git_non_repo(self):
        with tempfile.TemporaryDirectory() as td:
            rc, out, err = run_cli(["probe", "git", td, "--json"])
            self.assertEqual(rc, 0, err)
            payload = json.loads(out)
            self.assertFalse(payload["is_git"])


class TestDataSubcommand(unittest.TestCase):
    def test_json_jsonc_toml_and_dotpath(self):
        with tempfile.TemporaryDirectory() as td:
            jpath = Path(td) / "sample.json"
            jpath.write_text(
                '{\n  // comment\n  "app": {"name": "rkit", "ports": [8080, 11434]},\n  "url": "http://127.0.0.1:8080"\n}\n',
                encoding="utf-8",
            )
            rc, out, _ = run_cli(["data", str(jpath), "app.ports.1"])
            self.assertEqual(rc, 0)
            self.assertEqual(json.loads(out), 11434)

            rc, out, _ = run_cli(["data", str(jpath), "--keys"])
            self.assertEqual(rc, 0)
            self.assertIn("app\tdict\t2", out)
            self.assertIn("url\tstr\t", out)

            tpath = Path(td) / "sample.toml"
            tpath.write_text('[server]\nhost = "127.0.0.1"\nport = 8080\n', encoding="utf-8")
            rc, out, _ = run_cli(["data", str(tpath), "server.host"])
            self.assertEqual(rc, 0)
            self.assertEqual(json.loads(out), "127.0.0.1")

            rc, _, err = run_cli(["data", str(jpath), "app.missing"])
            self.assertEqual(rc, 1)
            self.assertIn("key not found", err)

            rc, _, err = run_cli(["data", str(Path(td) / "nope.json")])
            self.assertEqual(rc, 2)
            self.assertIn("file not found", err)


class TestSqlSubcommand(unittest.TestCase):
    def test_readonly_sql_queries_and_write_protection(self):
        with tempfile.TemporaryDirectory() as td:
            sub = Path(td) / "dir with space"
            sub.mkdir()
            db_path = sub / "state.db"
            conn = sqlite3.connect(db_path)
            conn.execute('CREATE TABLE "user items" (id INTEGER PRIMARY KEY, label TEXT)')
            conn.executemany(
                'INSERT INTO "user items" (label) VALUES (?)',
                [("alpha",), ("beta 中文",), ("gamma",)],
            )
            conn.commit()
            conn.close()

            rc, out, err = run_cli(["sql", str(db_path), "--tables", "--json"])
            self.assertEqual(rc, 0, err)
            tables = json.loads(out)
            self.assertEqual(tables[0]["table"], "user items")
            self.assertEqual(tables[0]["rows"], 3)

            rc, out, err = run_cli(["sql", str(db_path), "--schema"])
            self.assertEqual(rc, 0, err)
            self.assertIn("user items (3 rows):", out)

            rc, out, err = run_cli(
                ["sql", str(db_path), "--stdin", "--limit", "2", "--json"],
                stdin_text='SELECT id, label FROM "user items" ORDER BY id',
            )
            self.assertEqual(rc, 0, err)
            rows = json.loads(out)
            self.assertEqual(len(rows), 2)
            self.assertEqual(rows[1]["label"], "beta 中文")

            # Verify read-only URI blocks mutations
            rc, _, err = run_cli(["sql", str(db_path), 'DELETE FROM "user items"'])
            self.assertEqual(rc, 1)
            self.assertIn("ERROR:", err)

            # Confirm data untouched
            rc, out, _ = run_cli(["sql", str(db_path), 'SELECT COUNT(*) AS c FROM "user items"', "--json"])
            self.assertEqual(rc, 0)
            self.assertEqual(json.loads(out)[0]["c"], 3)

    def test_sql_missing_db(self):
        with tempfile.TemporaryDirectory() as td:
            rc, _, err = run_cli(["sql", str(Path(td) / "missing.db"), "--tables"])
            self.assertEqual(rc, 2)
            self.assertIn("database not found", err)


class TestLogSubcommand(unittest.TestCase):
    def test_log_sanitizes_nul_ansi_utf16_and_greps_with_context(self):
        with tempfile.TemporaryDirectory() as td:
            log_path = Path(td) / "dirty.log"
            raw = (
                b"line1 ok\n"
                b"line2 \x1b[31mWARN\x1b[0m\x00\x07 detail\n"
                b"line3 target match\n"
                b"line4 after\n"
                b"line5 end\n"
            )
            log_path.write_bytes(raw)

            rc, out, err = run_cli(["log", str(log_path), "--grep", "warn", "-i", "-C", "1"])
            self.assertEqual(rc, 0, err)
            self.assertIn("1: line1 ok", out)
            self.assertIn("2: line2 WARN detail", out)
            self.assertIn("3: line3 target match", out)
            self.assertNotIn("\x00", out)
            self.assertNotIn("\x1b", out)

            rc, out, _ = run_cli(["log", str(log_path), "--tail", "2", "--json"])
            self.assertEqual(rc, 0)
            payload = json.loads(out)
            self.assertEqual(payload["total_lines"], 5)
            self.assertEqual([x["line"] for x in payload["lines"]], [4, 5])

            utf16_log = Path(td) / "utf16.log"
            utf16_log.write_bytes("alpha\r\nbeta\r\n".encode("utf-16-le"))
            rc, out, _ = run_cli(["log", str(utf16_log), "--head", "1"])
            self.assertEqual(rc, 0)
            self.assertIn("1: alpha", out)


class TestWslHelpers(unittest.TestCase):
    def test_normalize_wsl_script_strips_bom_and_crlf(self):
        raw_bytes = rkit.normalize_wsl_script("\ufeffecho a\r\necho b\r\n")
        self.assertFalse(raw_bytes.startswith(b"\xef\xbb\xbf"))
        self.assertNotIn(b"\r", raw_bytes)
        self.assertEqual(raw_bytes, b"echo a\necho b\n")

    def test_build_wsl_cmd_optional_distro(self):
        self.assertEqual(rkit.build_wsl_cmd(""), ["wsl.exe", "--", "bash", "-l", "-s"])
        self.assertEqual(rkit.build_wsl_cmd("Ubuntu"), ["wsl.exe", "-d", "Ubuntu", "--", "bash", "-l", "-s"])


class _StubHandler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/json":
            body = json.dumps({"ok": True, "msg": "你好 rkit"}).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif self.path == "/text":
            body = b"hello world"
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        else:
            self.send_response(404)
            self.end_headers()

    def do_HEAD(self):
        self.send_response(200)
        self.end_headers()

    def log_message(self, format, *args):
        return


class TestHttpSubcommand(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _StubHandler)
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def test_http_get_json_head_and_errors(self):
        base = f"http://127.0.0.1:{self.port}"
        rc, out, err = run_cli(["http", f"{base}/json", "--json", "--direct"])
        self.assertEqual(rc, 0, err)
        payload = json.loads(out)
        self.assertEqual(payload["status"], 200)
        self.assertEqual(payload["data"]["msg"], "你好 rkit")

        rc, out, _ = run_cli(["http", f"{base}/text", "--head"])
        self.assertEqual(rc, 0)
        self.assertIn("HTTP 200", out)

        rc, _, err = run_cli(["http", f"{base}/missing"])
        self.assertEqual(rc, 1)
        self.assertIn("HTTP 404", err)

        rc, _, err = run_cli(["http", "ftp://example.com"])
        self.assertEqual(rc, 2)
        self.assertIn("unsupported URL scheme", err)

        clean_cfg = dict(rkit.DEFAULT_CONFIG, proxy_url="")
        with mock.patch.dict(os.environ, {}, clear=True):
            rc, _, err = run_cli(["http", f"{base}/text", "--proxy"], cfg_override=clean_cfg)
        self.assertEqual(rc, 2)
        self.assertIn("no proxy_url configured", err)


class TestFastPathAndSearch(unittest.TestCase):
    def test_fast_cmd_builders_include_required_defaults(self):
        rg_cmd = rkit.build_rg_fast_cmd("rg", ["needle", "src", "--glob", "*.py"])
        self.assertEqual(rg_cmd[0], "rg")
        for flag in ("--smart-case", "--no-heading", "--line-number", "--color=never", "--max-columns=400", "--mmap"):
            self.assertIn(flag, rg_cmd)
        self.assertIn("!*.lock", rg_cmd)
        self.assertIn("!*.guard", rg_cmd)
        self.assertEqual(rg_cmd[-4:], ["needle", "src", "--glob", "*.py"])

        fd_cmd = rkit.build_fd_fast_cmd("fd", [".", "src"])
        self.assertEqual(fd_cmd[0], "fd")
        self.assertIn("--type", fd_cmd)
        self.assertIn("--color=never", fd_cmd)
        self.assertIn("node_modules", fd_cmd)
        self.assertEqual(fd_cmd[-2:], [".", "src"])

    def test_parser_accepts_grep_rg_files_fd_remainder_flags(self):
        for alias in ("grep", "rg"):
            ns = rkit.parse_cli_args([alias, "-i", "needle", ".", "-C", "2", "--glob", "*.py"])
            self.assertEqual(ns.rg_args, ["-i", "needle", ".", "-C", "2", "--glob", "*.py"])
        for alias in ("files", "fd"):
            ns = rkit.parse_cli_args([alias, "-e", "py", "."])
            self.assertEqual(ns.fd_args, ["-e", "py", "."])
        ns_cfg = rkit.parse_cli_args(["--config", "custom.json", "grep", "-F", "foo"])
        self.assertEqual(ns_cfg.config, "custom.json")
        self.assertEqual(ns_cfg.rg_args, ["-F", "foo"])

    def test_cmd_grep_and_files_mocked_dispatch(self):
        fake_proc = mock.Mock(returncode=0)
        with mock.patch.object(rkit, "which_cached", return_value="/usr/bin/rg"), mock.patch.object(
            subprocess, "run", return_value=fake_proc
        ) as m_run:
            rc, _, _ = run_cli(["grep", "needle", "src"])
            self.assertEqual(rc, 0)
            called_cmd = m_run.call_args[0][0]
            self.assertEqual(called_cmd[0], "/usr/bin/rg")
            self.assertIn("--mmap", called_cmd)
            self.assertEqual(called_cmd[-2:], ["needle", "src"])

        with mock.patch.object(rkit, "which_cached", return_value="/usr/bin/fd"), mock.patch.object(
            subprocess, "run", return_value=fake_proc
        ) as m_run:
            rc, _, _ = run_cli(["files", ".", "src"])
            self.assertEqual(rc, 0)
            called_cmd = m_run.call_args[0][0]
            self.assertEqual(called_cmd[0], "/usr/bin/fd")
            self.assertEqual(called_cmd[-2:], [".", "src"])

        with mock.patch.object(rkit, "which_cached", return_value=None):
            rc, _, err = run_cli(["grep", "needle"])
            self.assertEqual(rc, 2)
            self.assertIn("rg not found", err)

    @unittest.skipUnless(shutil.which("rg"), "rg not installed")
    def test_live_rg_fast_path_and_search(self):
        with tempfile.TemporaryDirectory() as td:
            sample = Path(td) / "demo.py"
            sample.write_text("def alpha_target():\n    return 42\n", encoding="utf-8")

            r = subprocess.run(
                [sys.executable, "-I", "-S", str(RKIT_PY), "grep", "alpha_target", td],
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("alpha_target", r.stdout)

            # rkit search provides 0-match safety (rc == 0)
            r0 = subprocess.run(
                [sys.executable, "-I", "-S", str(RKIT_PY), "search", "definitely_absent_token_xyz", td],
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            self.assertEqual(r0.returncode, 0, r0.stderr)
            self.assertIn("matches=0", r0.stdout)

            if os.name == "nt":
                rcmd = subprocess.run(
                    ["cmd.exe", "/c", str(RKIT_CMD), "rg", "alpha_target", td],
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                )
                self.assertEqual(rcmd.returncode, 0, rcmd.stderr)
                self.assertIn("alpha_target", rcmd.stdout)

    @unittest.skipUnless(shutil.which("fd"), "fd not installed")
    def test_live_fd_fast_path(self):
        with tempfile.TemporaryDirectory() as td:
            (Path(td) / "nested").mkdir()
            (Path(td) / "nested" / "hello.txt").write_text("ok", encoding="utf-8")

            r = subprocess.run(
                [sys.executable, "-I", "-S", str(RKIT_PY), "files", "hello", td],
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("hello.txt", r.stdout)

            if os.name == "nt":
                rcmd = subprocess.run(
                    ["cmd.exe", "/c", str(RKIT_CMD), "fd", "hello", td],
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                )
                self.assertEqual(rcmd.returncode, 0, rcmd.stderr)
                self.assertIn("hello.txt", rcmd.stdout)


class TestNativeLauncher(unittest.TestCase):
    @unittest.skipUnless(shutil.which("gcc") or shutil.which("clang"), "no C compiler on PATH")
    def test_compile_and_run_native_fast_launcher(self):
        src = RKIT_DIR / "native" / "rkit_fast.c"
        self.assertTrue(src.is_file())
        cc = shutil.which("gcc") or shutil.which("clang")
        with tempfile.TemporaryDirectory() as td:
            out_bin = Path(td) / ("rkit.exe" if os.name == "nt" else "rkit")
            cmd = [cc, "-O2", "-Wall", "-Wextra", "-Werror", str(src), "-o", str(out_bin)]
            if os.name == "nt":
                cmd.insert(-2, "-lshell32")
            comp = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(comp.returncode, 0, comp.stderr)
            self.assertTrue(out_bin.is_file())

            env = os.environ.copy()
            env["RKIT_PY"] = str(RKIT_PY)
            env["RKIT_PYTHON"] = sys.executable

            # Fallback to Python -I -S for non-grep/files commands
            rv = subprocess.run(
                [str(out_bin), "--version"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                env=env,
            )
            self.assertEqual(rv.returncode, 0, rv.stderr)
            self.assertIn(rkit.__version__, rv.stdout)

            # Native zero-Python fast-path for grep/rg and files/fd
            sample_dir = Path(td) / "workspace"
            sample_dir.mkdir()
            (sample_dir / "demo.py").write_text("def FastNativeHit():\n    return 1\n", encoding="utf-8")

            if shutil.which("rg"):
                rg_res = subprocess.run(
                    [str(out_bin), "grep", "-i", "fastnativehit", str(sample_dir)],
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    env=env,
                )
                self.assertEqual(rg_res.returncode, 0, rg_res.stderr)
                self.assertIn("FastNativeHit", rg_res.stdout)

            if shutil.which("fd"):
                fd_res = subprocess.run(
                    [str(out_bin), "files", "-e", "py", ".", str(sample_dir)],
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    env=env,
                )
                self.assertEqual(fd_res.returncode, 0, fd_res.stderr)
                self.assertIn("demo.py", fd_res.stdout)


class TestCliIsolatedMode(unittest.TestCase):
    def test_python_isolated_startup(self):
        r = subprocess.run(
            [sys.executable, "-I", "-S", str(RKIT_PY), "--help"],
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        self.assertEqual(r.returncode, 0, r.stderr)
        for sub in ("grep", "files", "probe", "search", "sql", "log", "data", "wsl", "http", "bench"):
            self.assertIn(sub, r.stdout)

        rv = subprocess.run(
            [sys.executable, "-I", "-S", str(RKIT_PY), "--version"],
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        self.assertEqual(rv.returncode, 0, rv.stderr)
        self.assertIn(rkit.__version__, rv.stdout)


if __name__ == "__main__":
    unittest.main()
