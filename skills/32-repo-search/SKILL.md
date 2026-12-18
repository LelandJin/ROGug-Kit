---
name: repo-search
description: "Search Windows codebases locally. Use for multi-symbol lookups, locating definitions and references, tracing features, and cross-file refactors. 批量检索代码、查找函数或类的定义及引用、跨文件追踪调用时使用。"
---

# Repo Search

In a Windows shell use the shared local helper. Pass the actual project directory as root. Gather related names into one request per project. For a single known file, read it directly.

```powershell
$search = "$env:USERPROFILE\.agents\skills\repo-search\scripts\repo_search.py"
$project = (Get-Location).Path
& "$env:USERPROFILE\AppData\Local\Programs\Python\Python312\python.exe" -I -S $search defs --root $project ParseConfig LoadConfig
& "$env:USERPROFILE\AppData\Local\Programs\Python\Python312\python.exe" -I -S $search text --root $project 'ParseConfig(' 'LoadConfig('
```

- Use `defs` first for exact symbol names. Add `--prefix` for partial names. It indexes on demand and refreshes added, deleted and modified sources by size and timestamp. Use `index --root $project --rebuild` to force a full refresh after a timestamp-preserving replacement.
- Use `text` for current literal occurrences, config keys and unsupported languages. Use `--stdin` with one UTF-8 term per line for long lists. Separate options from terms beginning with a dash using `--`. Use ordinary rg for regex or ignored/generated files when explicitly needed.
- JSON lines give relative paths and 1-based lines. The final record reports coverage or index mode. Use `--offset 80 --limit 80` for another page, or `--limit 0` for all. Read relevant source lines before inferring behavior. Text hits can include comments and definitions. Ctags is a declaration index, not a resolved call graph.
- Both modes respect ripgrep's default ignore rules and skip node_modules, vendor, dist, target, build, __pycache__ and coverage. The symbol index covers common source extensions. A restricted session can refresh a shared read-only snapshot in memory. When the helper is unavailable use native search within the same project.
