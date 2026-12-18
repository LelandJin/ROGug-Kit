# Top 50 Agent Skills Collection (Sanitized)

Sanitized public-release archive of the **50 highest-frequency `SKILL.md`** files across four AI agent ecosystems (**Antigravity**, **Codex**, **Hermes**, and **DeepSeek Harness**), selected empirically from **663 sessions** and **31,671 tool calls** (out of **489** deduplicated skills).

- **Machine-readable index:** [manifest.json](manifest.json) (activation counts, session reach, source ecosystem, sanitized byte sizes, and SHA-256 digests)

## Redaction & Provenance Policy

All 50 `SKILL.md` files and [manifest.json](manifest.json) were audited through both an automated redaction pipeline and manual review for public GitHub release:

- **Personal identifiers & accounts:** Personal names, handles, workstation usernames, and real email addresses were replaced with generic placeholders (`<USER_NAME>`, `<GCP_ACCOUNT_EMAIL>`, `community`).
- **Network & infrastructure:** Private domains, personal workstation hostnames, non-loopback IPv4/IPv6 addresses, and hardware/session IDs were scrubbed (`<WORKSTATION>`, `<LAN_IP>`, `<VPS_IP>`, `<TAILSCALE_IP>`, `<PRIVATE_DOMAIN>`). Generic loopback examples (`127.0.0.1` / `localhost`) are retained for local gateway instructions.
- **Cloud & repository identifiers:** Personal GCP project IDs, OAuth client IDs, and private repository names were replaced with `<GCP_PROJECT_ID>`, `<SECONDARY_GCP_PROJECT_ID>`, `<XAI_OAUTH_CLIENT_ID>`, and `<PRIVATE_REPO>`.
- **Local filesystem paths:** User-specific Windows and WSL paths were normalized to portable placeholders (`%USERPROFILE%`, `$env:USERPROFILE`, `$HOME`, `<DEV_DRIVE>`, `<DATA_DRIVE>`, `<PROXY_DIR>`, `<APPS_DIR>`, `<WSL_DISTRO>`).
- **Upstream attribution:** Built-in and community skills retain their upstream `author`, `license`, and `homepage` metadata where applicable. All files use UTF-8 (no BOM) and pure LF line endings with intact YAML frontmatter.

## Top 50 `SKILL.md` Index

| # | Skill | Hits | Sessions | Agents | Source | Description |
| ---: | :--- | ---: | ---: | :--- | :--- | :--- |
| 1 | [hermes-agent](01-hermes-agent/SKILL.md) | 147 | 38 | `Hermes:147` | `hermes-user` | Use, configure, theme, extend, and orchestrate Hermes Agent. |
| 2 | [computer-use](02-computer-use/SKILL.md) | 69 | 47 | `Hermes:3, Codex:66` | `hermes-user` | Drive the desktop background-first; escalate on signal. |
| 3 | [hermes-model-routing](03-hermes-model-routing/SKILL.md) | 69 | 28 | `Hermes:58, DSH:11` | `hermes-user` | Use when fixing Hermes routes or the local llama server. |
| 4 | [openai-docs](04-openai-docs/SKILL.md) | 21 | 16 | `Codex:21` | `codex-user` | API first-timers, Codex/Work Q&A. If the user already has an OpenAI API integration, skip this skill for AP... |
| 5 | [dsh-model-providers](05-dsh-model-providers/SKILL.md) | 14 | 9 | `Hermes:14` | `hermes-user` | Use when adding or debugging a DSH model provider. |
| 6 | [swarm](06-swarm/SKILL.md) | 12 | 12 | `Antigravity:12` | `gemini-builtin` | (Preview & Quota Heavy) Run a swarm: several agents working in parallel on one task, each in its own conver... |
| 7 | [swarm_monitor](07-swarm_monitor/SKILL.md) | 12 | 12 | `Antigravity:12` | `gemini-builtin` | ONLY for the native-swarm worker whose brief says it is the monitor. On a timer, it checks whether the whol... |
| 8 | [swarm_pane](08-swarm_pane/SKILL.md) | 12 | 12 | `Antigravity:12` | `gemini-builtin` | ONLY for the coordinator of an active /swarm session. What the coordinator writes so the Swarm UI's Overvie... |
| 9 | [modern-web-guidance](09-modern-web-guidance/SKILL.md) | 12 | 10 | `Antigravity:12` | `agents-user` | Search tool for modern web development best practices. MANDATORY: Execute FIRST for all HTML/CSS and client... |
| 10 | [hermes-provider-auth](10-hermes-provider-auth/SKILL.md) | 12 | 3 | `Hermes:12` | `hermes-user` | Use when logging into Hermes model-provider credentials. |
| 11 | [reverse-engineer-anything](11-reverse-engineer-anything/SKILL.md) | 9 | 6 | `Codex:9` | `agents-user` | Reverse engineer native, managed, Electron/JavaScript, packaged, firmware, and browser targets with REA. Us... |
| 12 | [test-driven-development](12-test-driven-development/SKILL.md) | 8 | 6 | `Hermes:8` | `hermes-user` | TDD: enforce RED-GREEN-REFACTOR, tests before code. |
| 13 | [systematic-debugging](13-systematic-debugging/SKILL.md) | 8 | 5 | `Hermes:8` | `hermes-user` | 4-phase root cause debugging: understand bugs before fixing. |
| 14 | [google-workspace](14-google-workspace/SKILL.md) | 8 | 4 | `Hermes:8` | `hermes-user` | Gmail, Calendar, Drive, Docs, Sheets via gws CLI or Python. |
| 15 | [local-llm-ops](15-local-llm-ops/SKILL.md) | 6 | 6 | `Antigravity:6` | `gemini-user` | Diagnose, start, autostart, and wire local LLM gateways on a Windows workstation (<DEV_DRIVE>\llama-win, qw... |
| 16 | [grok-cloud-via-terminal](16-grok-cloud-via-terminal/SKILL.md) | 6 | 6 | `Hermes:6` | `hermes-user` | Ask the Grok cloud via grok -p when a problem is too hard. |
| 17 | [gcloud-adc](17-gcloud-adc/SKILL.md) | 6 | 3 | `Hermes:6` | `hermes-user` | Use when ADC warnings fire. A later Vertex 429 is not ADC. |
| 18 | [gdrive](18-gdrive/SKILL.md) | 5 | 5 | `Antigravity:5` | `gemini-plugins` | Browse, search, and manage Google Drive files and folders. Use when the user shares a drive.google.com URL,... |
| 19 | [asus-aura-recovery](19-asus-aura-recovery/SKILL.md) | 5 | 4 | `Codex:5` | `codex-user` | 排查和修复 ASUS Armoury Crate/Aura Sync 无可用设备、主板设备页加载失败，以及 LightingService 初始化卡住。复用 ASUS ROG CROSSHAIR X870E APE... |
| 20 | [imagegen](20-imagegen/SKILL.md) | 4 | 4 | `Codex:4` | `codex-user` | Generate or edit raster images when the task benefits from AI-created bitmap visuals such as photos, illust... |
| 21 | [obsidian-second-brain](21-obsidian-second-brain/SKILL.md) | 4 | 4 | `Codex:4` | `codex-user` | 查询本地 Obsidian 第二大脑（<PRIVATE_REPO>）里的既有笔记、偏好和项目决定，给出原文、行号及 Obsidian 链接。也可按用户明确要求保存或检索与 DSH 共享的本机待导入草稿。 |
| 22 | [dsh-desktop-host](22-dsh-desktop-host/SKILL.md) | 4 | 4 | `Hermes:4` | `hermes-user` | Use when patching DSH desktop shell or swapping app.asar. |
| 23 | [email-inbox-triage](23-email-inbox-triage/SKILL.md) | 4 | 4 | `Hermes:4` | `hermes-user` | Triage an inbox: prioritize threads, draft replies safely. |
| 24 | [himalaya](24-himalaya/SKILL.md) | 4 | 4 | `Hermes:4` | `hermes-user` | Himalaya CLI: IMAP/SMTP email from terminal. |
| 25 | [agy-customizations](25-agy-customizations/SKILL.md) | 4 | 4 | `Antigravity:4` | `gemini-builtin` | Comprehensive guide and reference for the Antigravity Customization System. Use to explain how customizatio... |
| 26 | [skill-creator](26-skill-creator/SKILL.md) | 4 | 3 | `Codex:4` | `codex-user` | Create or update a Codex skill with appropriately scoped instructions and any needed supporting resources. |
| 27 | [github](27-github/SKILL.md) | 4 | 2 | `Hermes:4` | `hermes-user` | GitHub via gh CLI: PRs, issues, reviews, repos, auth. |
| 28 | [inspecting-hermes-desktop-dom](28-inspecting-hermes-desktop-dom/SKILL.md) | 3 | 3 | `Hermes:3` | `hermes-user` | Read the live Hermes desktop DOM/CSS over CDP. |
| 29 | [chrome-devtools](29-chrome-devtools/SKILL.md) | 3 | 3 | `Antigravity:3` | `gemini-plugins` | Uses Chrome DevTools via MCP for efficient debugging, troubleshooting and browser automation. Use when debu... |
| 30 | [hyperframes](30-hyperframes/SKILL.md) | 3 | 3 | `Codex:3` | `codex-plugins` | Create video compositions, animations, title cards, overlays, captions, voiceovers, audio-reactive visuals,... |
| 31 | [antigravity-guide](31-antigravity-guide/SKILL.md) | 3 | 3 | `Antigravity:3` | `gemini-builtin` | Guide and live docs workflow for Google Antigravity (AGY, `agy` CLI, App, IDE, extensions, Python SDK). Act... |
| 32 | [repo-search](32-repo-search/SKILL.md) | 3 | 2 | `Codex:3` | `gemini-user` | Search Windows codebases locally. Use for multi-symbol lookups, locating definitions and references, tracin... |
| 33 | [requesting-code-review](33-requesting-code-review/SKILL.md) | 3 | 2 | `Hermes:3` | `hermes-user` | Pre-commit review: security scan, quality gates, auto-fix. |
| 34 | [windows-desktop-admin](34-windows-desktop-admin/SKILL.md) | 3 | 2 | `Hermes:3` | `hermes-user` | Use when tuning Windows display/WoL/RustDesk. Audit/set. |
| 35 | [codebase-inspection](35-codebase-inspection/SKILL.md) | 2 | 2 | `Hermes:2` | `hermes-user` | Inspect codebases w/ pygount: LOC, languages, ratios. |
| 36 | [hermes-agent-skill-authoring](36-hermes-agent-skill-authoring/SKILL.md) | 2 | 2 | `Hermes:2` | `hermes-user` | Author in-repo SKILL.md files: frontmatter and structure. |
| 37 | [maps](37-maps/SKILL.md) | 2 | 2 | `Hermes:2` | `hermes-user` | Geocode, POIs, routes, timezones via OpenStreetMap/OSRM. |
| 38 | [obsidian](38-obsidian/SKILL.md) | 2 | 2 | `Hermes:2` | `hermes-user` | Read, search, create, and edit notes in the Obsidian vault. |
| 39 | [pdf](39-pdf/SKILL.md) | 2 | 2 | `Codex:2` | `hermes-user` | PDF files: create, read, merge, fill, OCR, edit text. |
| 40 | [xurl](40-xurl/SKILL.md) | 2 | 2 | `Hermes:2` | `hermes-user` | X/Twitter via xurl CLI: raw post search, posting, DM, media. |
| 41 | [hyperframes-cli](41-hyperframes-cli/SKILL.md) | 2 | 2 | `Codex:2` | `codex-plugins` | HyperFrames CLI tool — hyperframes init, lint, inspect, preview, render, transcribe, tts, doctor, browser,... |
| 42 | [write-page](42-write-page/SKILL.md) | 2 | 2 | `Codex:2` | `codex-plugins` | Create or edit Pages. Save separate notes users ask to keep here, including when they accept an offer and w... |
| 43 | [aura-cli](43-aura-cli/SKILL.md) | 2 | 1 | `Codex:2` | `agents-user` | 本机 ASUS Aura Sync 与 Armoury Crate 灯光控制。用户要求查询灯效、关灯、代码专注、赛车温感、Apple Music 原生律动、同步辨色或恢复自动联动时使用。 |
| 44 | [claude-design](44-claude-design/SKILL.md) | 2 | 1 | `Hermes:2` | `hermes-user` | Design one-off HTML artifacts (landing, deck, prototype). |
| 45 | [grounded-citations](45-grounded-citations/SKILL.md) | 2 | 1 | `Hermes:2` | `hermes-user` | Ground answers and documents in cited, verifiable sources. |
| 46 | [organize-space](46-organize-space/SKILL.md) | 2 | 1 | `Codex:2` | `codex-plugins` | Organize existing ChatGPT Pages and Space structure when the user requests changes to that structure. Do no... |
| 47 | [blocked-page-recovery](47-blocked-page-recovery/SKILL.md) | 1 | 1 | `Hermes:1` | `hermes-user` | Use when a fetch fails: 403/429, paywall, WAF, bot wall. |
| 48 | [local-model-reasoning-effort-500](48-local-model-reasoning-effort-500/SKILL.md) | 1 | 1 | `Hermes:1` | `hermes-user` | Local GGUF model 500s on unexpected reasoning effort. |
| 49 | [spike](49-spike/SKILL.md) | 1 | 1 | `Hermes:1` | `hermes-user` | Throwaway experiments to validate an idea before build. |
| 50 | [gcloud](50-gcloud/SKILL.md) | 1 | 1 | `Antigravity:1` | `gemini-plugins` | Provides safety-critical validation, guardrails, and data reduction for gcloud CLI operations across Google... |
