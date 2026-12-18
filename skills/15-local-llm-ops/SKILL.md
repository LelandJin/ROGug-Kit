---
name: local-llm-ops
description: >-
  Diagnose, start, autostart, and wire local LLM gateways on a Windows workstation
  (<DEV_DRIVE>\llama-win, qwen4-unsloth on 18190, llama-local gate.py on 8080, Hermes,
  and DeepSeek Harness / DSH). Use when the user reports a local model will not
  start, hits connection or VRAM/game-mode errors, or asks to add/update a local
  LLM provider in DSH or Windows Startup.
---

# Local LLM Operations (<WORKSTATION> / `<DEV_DRIVE>\llama-win`)

## Gateway Topology

| Slug | Listen -> Upstream | Model ID | Context | Key / Auth | Launcher & Startup |
|---|---|---|---|---|---|
| `qwen4-unsloth` (primary) | `127.0.0.1:18190` -> `18191` | `qwen4-35b-a3b-ud-q4kxl` (text + image) | `98304` | `<DEV_DRIVE>\llama-win\qwen4-unsloth\access.key` (`Bearer`) | `<DEV_DRIVE>\llama-win\qwen4-unsloth\start-gateway.ps1` (WMI) / `stop-gateway.ps1`; Startup: `%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\qwen4-unsloth-gate.vbs` |
| `llama-local` (legacy) | `127.0.0.1:8080` -> `8081` | `qwen3.8-27b-uncensored` (text + image) | `262144` | None (loopback) | `<DEV_DRIVE>\llama-win\gate.py` -> `backend_control.py`; Startup: `llama-gate.vbs` |
| `qwen4-spellbreaker` | `127.0.0.1:18184` | `qwen4-35b-a3b-spellbreaker-q4km` | `131072` | `local-placeholder` | Auto-started on demand by DSH plugin `dsh-desktop-performance/gateway.js` |
| `qwen4-obliterated-mtp` | `127.0.0.1:18188` | `qwen4-obliterated-nvfp4` | `98304` | `<DEV_DRIVE>\llama-win\qwen4-obliterated-sglang\access.key` | Manual SGLang gateway |

- **Clients**:
  - Hermes default & `local` profiles: `%USERPROFILE%\AppData\Local\hermes\config.yaml` (symlinked/mirrored with `<DEV_DRIVE>\dev\hermes`), currently targeting `qwen4-unsloth` (`http://127.0.0.1:18190/v1`).
  - DeepSeek Harness (DSH): `%USERPROFILE%\.dsh` is a Junction to `<DEV_DRIVE>\.dsh`.

## Fast Triage Procedure ("本地大模型起不来")

1. **Check gateway health & listeners**:
   - `Invoke-RestMethod http://127.0.0.1:18190/health` and `http://127.0.0.1:8080/health`.
   - If connection is refused, check whether the machine recently rebooted (`(Get-CimInstance Win32_OperatingSystem).LastBootUpTime`) and inspect `%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup`.
2. **Check GPU & Game Mode gates** (common silent blockers on RTX 5090):
   - Run `nvidia-smi --id=0 --query-gpu=memory.free,utilization.gpu --format=csv,noheader,nounits`.
   - `qwen4-unsloth` refuses cold start if `free < 26624 MiB`, `util > 25%`, another GPU `llama-server.exe` is running, or a process in `<DEV_DRIVE>\llama-win\game-mode.json` is active.
   - `llama-local` (`8080`) requires `free >= 24576 MiB` and respects `<DEV_DRIVE>\llama-win\game-choice.json`.
3. **Inspect logs**:
   - `qwen4-unsloth`: `<DEV_DRIVE>\llama-win\qwen4-unsloth\logs\last-load.log`
   - `llama-local`: `<DEV_DRIVE>\llama-win\logs\gate.log` and `llama-server.err.log`
   - Hermes: `%USERPROFILE%\AppData\Local\hermes\logs\{agent,gateway,desktop,errors}.log`
   - DSH session errors: decompress recent `<DEV_DRIVE>\.dsh\sessions\*\*\session.v4.jsonl.zstd` via `wsl.exe -d <WSL_DISTRO> -- python3 -` (using `zstd -dc`) instead of nested PowerShell/bash quotes.
4. **Restart & verify survival**:
   - Always start `qwen4-unsloth` via `powershell.exe -NoProfile -ExecutionPolicy Bypass -File "<DEV_DRIVE>\llama-win\qwen4-unsloth\start-gateway.ps1"` (uses `Win32_Process.Create` so it escapes the command runner's Job Object).
   - **Never** leave a test-launched `wscript.exe` / `Start-Process` child as the live service. Always verify `/health` in a **second, separate** command after launch.

## Wiring a Local Model into DeepSeek Harness (DSH)

Always back up each file (`.bak-<tag>-<timestamp>`) before editing, and **never print API keys or `access.key` contents**.

Update all 4 coordinated files under `<DEV_DRIVE>\.dsh`:

1. **Credentials (`<DEV_DRIVE>\.dsh\.credentials.yaml`)**:
   - Add `refs.<LOCAL_KEY_ENV>` reading directly from `access.key` using DSH's `yaml` module (`<DEV_DRIVE>/deepseek-harness/resources/app/dsh/node_modules/yaml`) in a script so the secret is never echoed.
2. **Desktop Profile (`<DEV_DRIVE>\.dsh\profiles\desktop\cordis.patch.yml`)**:
   - Under `llm-pi-ai` -> `config.providers`, add the provider with `api: openai-completions`, `baseURL`, `apiKeyEnv`, `reasoning: low`, `streamIdleTimeoutMs: 1800000`, `timeoutMs: 2100000`, `models` (`id`, `name`, `contextWindow`, `maxTokens`, `input`, `reasoningEfforts`, `compat: { supportsReasoningEffort: true, supportsDeveloperRole: false, supportsStore: false, maxTokensField: max_tokens }`).
   - Under `compaction-basic` -> `config.modelPolicies`, add a local summarization policy (`summarizationProvider` & `summarizationModel` pointing to the same local model, `thresholdRatio: 0.75`, `headroomTokens: 8192`, `maxTokens: 8192`, `retainTokens: 8192`).
3. **Default Redteam Preset (`<DEV_DRIVE>\.dsh\.agent-presets\redteam\agent.cordis.yml`)**:
   - Mirror the `modelPolicies` entry (including `summarizationProvider` and `summarizationModel`) under `compaction-basic` to prevent `MODEL_SWITCH_COMPACTION_FAILED` (DSH sets `selectedDefault: redteam`).
4. **Local Compaction Plugin (`<DEV_DRIVE>\.dsh\local-plugins\dsh-desktop-performance\index.js`)**:
   - Add the provider/model predicate to `local(r)` and adjust the single-pass token threshold (`78000` for 98K context models, `108000` for 131K models).

### Verification Checklist

1. Parse all 3 YAML files with `<DEV_DRIVE>/deepseek-harness/resources/app/dsh/node_modules/yaml` (`doc.errors.length === 0`; `!!js` tag warnings are expected).
2. Run `node --check <DEV_DRIVE>\.dsh\local-plugins\dsh-desktop-performance\index.js`.
3. Call `GET http://127.0.0.1:<port>/v1/models` using the key read back from `<DEV_DRIVE>\.dsh\.credentials.yaml` and confirm `HTTP 200` + expected model ID.
4. If `DeepSeek Harness.exe` is running, remind the user to restart DSH to pick up the new provider.

## Hermes App / `pm repair` Recovery
- **First-run setup stall (`Waiting for first-run setup choice`)**: If `Hermes.exe` fails to detect the local runtime or `hermes --version` reports `no dependency environment is committed for this install`, run `hermes pm repair` and verify `hermes --version`, `hermes status`, and `hermes gateway status`.
- **PATH conflict**: `AppData\Local\hermes\bin` ships Linux ELF `uv`/`uvx` binaries; keep it behind `%USERPROFILE%\.local\bin` (`uv.exe`) in `User PATH`.
- **GUI window persistence**: Do not expect `Hermes.exe` started inside `run_command` to stay open after command exit (Job Object termination). Once the local backend/Gateway is healthy, instruct the user to double-click `%USERPROFILE%\Desktop\Hermes.lnk`.
- **DM pairing**: Check pending codes via `hermes pairing list` and approve with `hermes pairing approve <platform> <code>`.
