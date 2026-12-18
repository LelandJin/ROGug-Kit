/*
 * rkit_fast.c — Ultra-light native launcher for ROGug Kit (rkit).
 *
 * Eliminates cmd.exe + python.exe startup overhead (<2 ms dispatch) for
 * high-frequency code search & file enumeration commands:
 *   - rkit grep|rg  <args...>  -> direct OS exec of rg  with fast defaults
 *   - rkit files|fd <args...>  -> direct OS exec of fd  with fast defaults
 *   - rkit <other>  <args...>  -> direct OS exec of python -I -S rkit.py
 *
 * Build (Windows, MinGW/Clang/MSVC):
 *   gcc   -O2 -Wall -Wextra -s rkit_fast.c -lshell32 -o rkit.exe
 *   clang -O2 -Wall -Wextra    rkit_fast.c -lshell32 -o rkit.exe
 *   cl    /O2 /W4              rkit_fast.c shell32.lib /Fe:rkit.exe
 *
 * Build (Linux/macOS):
 *   cc    -O2 -Wall -Wextra    rkit_fast.c -o rkit
 *
 * Optional compile-time overrides:
 *   -DRKIT_DEFAULT_SCRIPT=\"/path/to/rkit.py\"
 *   -DRKIT_DEFAULT_PYTHON=\"/path/to/python\"
 */

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#ifdef _WIN32

#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <shellapi.h>

#ifdef _MSC_VER
#pragma comment(lib, "shell32.lib")
#endif

static const wchar_t *RG_DEFAULTS[] = {
    L"--smart-case",
    L"--no-heading",
    L"--line-number",
    L"--color=never",
    L"--max-columns=400",
    L"--max-columns-preview",
    L"--mmap",
    L"--glob", L"!.git/*",
    L"--glob", L"!node_modules/*",
    L"--glob", L"!__pycache__/*",
    L"--glob", L"!*.min.js",
    L"--glob", L"!*.lock",
    L"--glob", L"!*.guard",
};

static const wchar_t *FD_DEFAULTS[] = {
    L"--type", L"f",
    L"--color=never",
    L"--exclude", L".git",
    L"--exclude", L"node_modules",
    L"--exclude", L"__pycache__",
};

typedef struct {
    wchar_t *buf;
    size_t len;
    size_t cap;
} WBuf;

static int wbuf_reserve(WBuf *b, size_t extra) {
    if (b->len + extra + 1 <= b->cap) {
        return 1;
    }
    size_t ncap = b->cap ? b->cap * 2 : 512;
    while (ncap < b->len + extra + 1) {
        ncap *= 2;
    }
    wchar_t *nbuf = (wchar_t *)realloc(b->buf, ncap * sizeof(wchar_t));
    if (!nbuf) {
        return 0;
    }
    b->buf = nbuf;
    b->cap = ncap;
    return 1;
}

static int wbuf_push_char(WBuf *b, wchar_t ch) {
    if (!wbuf_reserve(b, 1)) {
        return 0;
    }
    b->buf[b->len++] = ch;
    b->buf[b->len] = L'\0';
    return 1;
}

static int wbuf_append_quoted(WBuf *b, const wchar_t *arg) {
    if (b->len > 0 && !wbuf_push_char(b, L' ')) {
        return 0;
    }
    int needs_quotes = (*arg == L'\0');
    for (const wchar_t *p = arg; *p; ++p) {
        if (*p == L' ' || *p == L'\t' || *p == L'"') {
            needs_quotes = 1;
            break;
        }
    }
    if (!needs_quotes) {
        size_t n = wcslen(arg);
        if (!wbuf_reserve(b, n)) {
            return 0;
        }
        memcpy(b->buf + b->len, arg, n * sizeof(wchar_t));
        b->len += n;
        b->buf[b->len] = L'\0';
        return 1;
    }
    if (!wbuf_push_char(b, L'"')) {
        return 0;
    }
    size_t backslashes = 0;
    for (const wchar_t *p = arg; *p; ++p) {
        if (*p == L'\\') {
            backslashes++;
        } else if (*p == L'"') {
            for (size_t i = 0; i < backslashes * 2 + 1; ++i) {
                if (!wbuf_push_char(b, L'\\')) {
                    return 0;
                }
            }
            if (!wbuf_push_char(b, L'"')) {
                return 0;
            }
            backslashes = 0;
        } else {
            for (size_t i = 0; i < backslashes; ++i) {
                if (!wbuf_push_char(b, L'\\')) {
                    return 0;
                }
            }
            backslashes = 0;
            if (!wbuf_push_char(b, *p)) {
                return 0;
            }
        }
    }
    for (size_t i = 0; i < backslashes * 2; ++i) {
        if (!wbuf_push_char(b, L'\\')) {
            return 0;
        }
    }
    return wbuf_push_char(b, L'"');
}

static int file_exists_w(const wchar_t *path) {
    DWORD attr = GetFileAttributesW(path);
    return (attr != INVALID_FILE_ATTRIBUTES) && !(attr & FILE_ATTRIBUTE_DIRECTORY);
}

static int resolve_exe_w(const wchar_t *name, wchar_t *out, DWORD out_len) {
    if (file_exists_w(name)) {
        wcsncpy(out, name, out_len - 1);
        out[out_len - 1] = L'\0';
        return 1;
    }
    DWORD n = SearchPathW(NULL, name, L".exe", out_len, out, NULL);
    return (n > 0 && n < out_len);
}

#if defined(RKIT_DEFAULT_SCRIPT) || defined(RKIT_DEFAULT_PYTHON)
static int utf8_to_wide(const char *s, wchar_t *out, int out_len) {
    int n = MultiByteToWideChar(CP_UTF8, 0, s, -1, out, out_len);
    return n > 0;
}
#endif

static int resolve_script_w(wchar_t *out, size_t out_len) {
    DWORD env_n = GetEnvironmentVariableW(L"RKIT_PY", out, (DWORD)out_len);
    if (env_n > 0 && env_n < out_len && file_exists_w(out)) {
        return 1;
    }
    wchar_t exe_dir[MAX_PATH * 2];
    DWORD len = GetModuleFileNameW(NULL, exe_dir, (DWORD)(sizeof(exe_dir) / sizeof(exe_dir[0])));
    if (len > 0 && len < sizeof(exe_dir) / sizeof(exe_dir[0])) {
        wchar_t *slash = wcsrchr(exe_dir, L'\\');
        if (slash) {
            *slash = L'\0';
        }
        const wchar_t *rel_candidates[] = {
            L"rkit.py",
            L"..\\rkit.py",
            L"..\\share\\rkit\\rkit.py",
        };
        for (size_t i = 0; i < sizeof(rel_candidates) / sizeof(rel_candidates[0]); ++i) {
            _snwprintf(out, out_len, L"%ls\\%ls", exe_dir, rel_candidates[i]);
            out[out_len - 1] = L'\0';
            if (file_exists_w(out)) {
                return 1;
            }
        }
    }
#ifdef RKIT_DEFAULT_SCRIPT
    if (utf8_to_wide(RKIT_DEFAULT_SCRIPT, out, (int)out_len) && file_exists_w(out)) {
        return 1;
    }
#endif
    return 0;
}

static int resolve_python_w(wchar_t *out, DWORD out_len) {
    wchar_t env_py[MAX_PATH * 2];
    DWORD env_n = GetEnvironmentVariableW(L"RKIT_PYTHON", env_py, (DWORD)(sizeof(env_py) / sizeof(env_py[0])));
    if (env_n > 0 && env_n < sizeof(env_py) / sizeof(env_py[0])) {
        if (resolve_exe_w(env_py, out, out_len)) {
            return 1;
        }
    }
#ifdef RKIT_DEFAULT_PYTHON
    if (utf8_to_wide(RKIT_DEFAULT_PYTHON, env_py, (int)(sizeof(env_py) / sizeof(env_py[0])))) {
        if (resolve_exe_w(env_py, out, out_len)) {
            return 1;
        }
    }
#endif
    return resolve_exe_w(L"python.exe", out, out_len);
}

static BOOL WINAPI ignore_ctrl_c(DWORD ctrl_type) {
    return (ctrl_type == CTRL_C_EVENT || ctrl_type == CTRL_BREAK_EVENT) ? TRUE : FALSE;
}

static int spawn_and_wait_w(const wchar_t *exe_path, const wchar_t *const *argv, size_t argc) {
    WBuf cmdline = {0};
    for (size_t i = 0; i < argc; ++i) {
        if (!wbuf_append_quoted(&cmdline, argv[i])) {
            free(cmdline.buf);
            fprintf(stderr, "rkit: out of memory building command line\n");
            return 1;
        }
    }
    STARTUPINFOW si;
    PROCESS_INFORMATION pi;
    ZeroMemory(&si, sizeof(si));
    ZeroMemory(&pi, sizeof(pi));
    si.cb = sizeof(si);

    SetConsoleCtrlHandler(ignore_ctrl_c, TRUE);
    BOOL ok = CreateProcessW(
        exe_path,
        cmdline.buf,
        NULL,
        NULL,
        TRUE,
        0,
        NULL,
        NULL,
        &si,
        &pi
    );
    free(cmdline.buf);
    if (!ok) {
        DWORD err = GetLastError();
        fwprintf(stderr, L"rkit: failed to spawn '%ls' (win32 error %lu)\n", exe_path, (unsigned long)err);
        return (err == ERROR_FILE_NOT_FOUND || err == ERROR_PATH_NOT_FOUND) ? 127 : 1;
    }
    WaitForSingleObject(pi.hProcess, INFINITE);
    DWORD exit_code = 1;
    GetExitCodeProcess(pi.hProcess, &exit_code);
    CloseHandle(pi.hProcess);
    CloseHandle(pi.hThread);
    return (int)exit_code;
}

int main(void) {
    int argc = 0;
    LPWSTR *argv = CommandLineToArgvW(GetCommandLineW(), &argc);
    if (!argv || argc <= 0) {
        fprintf(stderr, "rkit: failed to parse command line\n");
        return 1;
    }

    int rc = 1;
    wchar_t exe_path[MAX_PATH * 2];

    if (argc >= 2 && (_wcsicmp(argv[1], L"grep") == 0 || _wcsicmp(argv[1], L"rg") == 0)) {
        if (!resolve_exe_w(L"rg.exe", exe_path, (DWORD)(sizeof(exe_path) / sizeof(exe_path[0])))) {
            fprintf(stderr, "ERROR: rg not found on PATH\n");
            LocalFree(argv);
            return 2;
        }
        size_t n_def = sizeof(RG_DEFAULTS) / sizeof(RG_DEFAULTS[0]);
        size_t total = 1 + n_def + (size_t)(argc - 2);
        const wchar_t **child = (const wchar_t **)malloc(total * sizeof(wchar_t *));
        if (!child) {
            LocalFree(argv);
            return 1;
        }
        size_t idx = 0;
        child[idx++] = exe_path;
        for (size_t i = 0; i < n_def; ++i) {
            child[idx++] = RG_DEFAULTS[i];
        }
        for (int i = 2; i < argc; ++i) {
            child[idx++] = argv[i];
        }
        rc = spawn_and_wait_w(exe_path, child, idx);
        free(child);
        LocalFree(argv);
        return rc;
    }

    if (argc >= 2 && (_wcsicmp(argv[1], L"files") == 0 || _wcsicmp(argv[1], L"fd") == 0)) {
        if (!resolve_exe_w(L"fd.exe", exe_path, (DWORD)(sizeof(exe_path) / sizeof(exe_path[0])))) {
            fprintf(stderr, "ERROR: fd not found on PATH\n");
            LocalFree(argv);
            return 2;
        }
        size_t n_def = sizeof(FD_DEFAULTS) / sizeof(FD_DEFAULTS[0]);
        size_t total = 1 + n_def + (size_t)(argc - 2);
        const wchar_t **child = (const wchar_t **)malloc(total * sizeof(wchar_t *));
        if (!child) {
            LocalFree(argv);
            return 1;
        }
        size_t idx = 0;
        child[idx++] = exe_path;
        for (size_t i = 0; i < n_def; ++i) {
            child[idx++] = FD_DEFAULTS[i];
        }
        for (int i = 2; i < argc; ++i) {
            child[idx++] = argv[i];
        }
        rc = spawn_and_wait_w(exe_path, child, idx);
        free(child);
        LocalFree(argv);
        return rc;
    }

    wchar_t script_path[MAX_PATH * 2];
    if (!resolve_script_w(script_path, sizeof(script_path) / sizeof(script_path[0]))) {
        fprintf(stderr, "ERROR: rkit.py not found (set RKIT_PY or place rkit.py next to rkit.exe)\n");
        LocalFree(argv);
        return 2;
    }
    if (!resolve_python_w(exe_path, (DWORD)(sizeof(exe_path) / sizeof(exe_path[0])))) {
        fprintf(stderr, "ERROR: python.exe not found on PATH (set RKIT_PYTHON)\n");
        LocalFree(argv);
        return 2;
    }

    size_t total = 4 + (size_t)(argc - 1);
    const wchar_t **child = (const wchar_t **)malloc(total * sizeof(wchar_t *));
    if (!child) {
        LocalFree(argv);
        return 1;
    }
    size_t idx = 0;
    child[idx++] = exe_path;
    child[idx++] = L"-I";
    child[idx++] = L"-S";
    child[idx++] = script_path;
    for (int i = 1; i < argc; ++i) {
        child[idx++] = argv[i];
    }
    rc = spawn_and_wait_w(exe_path, child, idx);
    free(child);
    LocalFree(argv);
    return rc;
}

#else /* POSIX (Linux / macOS) */

#include <errno.h>
#include <limits.h>
#include <strings.h>
#include <unistd.h>

static const char *RG_DEFAULTS[] = {
    "--smart-case",
    "--no-heading",
    "--line-number",
    "--color=never",
    "--max-columns=400",
    "--max-columns-preview",
    "--mmap",
    "--glob", "!.git/*",
    "--glob", "!node_modules/*",
    "--glob", "!__pycache__/*",
    "--glob", "!*.min.js",
    "--glob", "!*.lock",
    "--glob", "!*.guard",
};

static const char *FD_DEFAULTS[] = {
    "--type", "f",
    "--color=never",
    "--exclude", ".git",
    "--exclude", "node_modules",
    "--exclude", "__pycache__",
};

static int resolve_script_posix(const char *argv0, char *out, size_t out_len) {
    const char *env_py = getenv("RKIT_PY");
    if (env_py && *env_py && access(env_py, R_OK) == 0) {
        snprintf(out, out_len, "%s", env_py);
        return 1;
    }
    char resolved[PATH_MAX];
    const char *base = realpath(argv0, resolved) ? resolved : argv0;
    char dir[PATH_MAX];
    snprintf(dir, sizeof(dir), "%s", base);
    char *slash = strrchr(dir, '/');
    if (slash) {
        *slash = '\0';
    } else {
        snprintf(dir, sizeof(dir), ".");
    }
    const char *rels[] = {"rkit.py", "../rkit.py", "../share/rkit/rkit.py"};
    for (size_t i = 0; i < sizeof(rels) / sizeof(rels[0]); ++i) {
        int n = snprintf(out, out_len, "%s/%s", dir, rels[i]);
        if (n > 0 && (size_t)n < out_len && access(out, R_OK) == 0) {
            return 1;
        }
    }
#ifdef RKIT_DEFAULT_SCRIPT
    if (access(RKIT_DEFAULT_SCRIPT, R_OK) == 0) {
        snprintf(out, out_len, "%s", RKIT_DEFAULT_SCRIPT);
        return 1;
    }
#endif
    return 0;
}

int main(int argc, char **argv) {
    if (argc >= 2 && (strcasecmp(argv[1], "grep") == 0 || strcasecmp(argv[1], "rg") == 0)) {
        size_t n_def = sizeof(RG_DEFAULTS) / sizeof(RG_DEFAULTS[0]);
        char **child = (char **)malloc((1 + n_def + (size_t)(argc - 2) + 1) * sizeof(char *));
        if (!child) {
            return 1;
        }
        size_t idx = 0;
        child[idx++] = (char *)"rg";
        for (size_t i = 0; i < n_def; ++i) {
            child[idx++] = (char *)RG_DEFAULTS[i];
        }
        for (int i = 2; i < argc; ++i) {
            child[idx++] = argv[i];
        }
        child[idx] = NULL;
        execvp("rg", child);
        fprintf(stderr, "ERROR: failed to exec rg: %s\n", strerror(errno));
        free(child);
        return (errno == ENOENT) ? 2 : 1;
    }

    if (argc >= 2 && (strcasecmp(argv[1], "files") == 0 || strcasecmp(argv[1], "fd") == 0)) {
        size_t n_def = sizeof(FD_DEFAULTS) / sizeof(FD_DEFAULTS[0]);
        char **child = (char **)malloc((1 + n_def + (size_t)(argc - 2) + 1) * sizeof(char *));
        if (!child) {
            return 1;
        }
        size_t idx = 0;
        child[idx++] = (char *)"fd";
        for (size_t i = 0; i < n_def; ++i) {
            child[idx++] = (char *)FD_DEFAULTS[i];
        }
        for (int i = 2; i < argc; ++i) {
            child[idx++] = argv[i];
        }
        child[idx] = NULL;
        execvp("fd", child);
        fprintf(stderr, "ERROR: failed to exec fd: %s\n", strerror(errno));
        free(child);
        return (errno == ENOENT) ? 2 : 1;
    }

    char script_path[PATH_MAX];
    if (!resolve_script_posix(argv[0], script_path, sizeof(script_path))) {
        fprintf(stderr, "ERROR: rkit.py not found (set RKIT_PY)\n");
        return 2;
    }
    const char *py = getenv("RKIT_PYTHON");
    if (!py || !*py) {
#ifdef RKIT_DEFAULT_PYTHON
        py = RKIT_DEFAULT_PYTHON;
#else
        py = "python3";
#endif
    }

    char **child = (char **)malloc((4 + (size_t)(argc - 1) + 1) * sizeof(char *));
    if (!child) {
        return 1;
    }
    size_t idx = 0;
    child[idx++] = (char *)py;
    child[idx++] = (char *)"-I";
    child[idx++] = (char *)"-S";
    child[idx++] = script_path;
    for (int i = 1; i < argc; ++i) {
        child[idx++] = argv[i];
    }
    child[idx] = NULL;
    execvp(py, child);
    fprintf(stderr, "ERROR: failed to exec %s: %s\n", py, strerror(errno));
    free(child);
    return (errno == ENOENT) ? 2 : 1;
}

#endif
