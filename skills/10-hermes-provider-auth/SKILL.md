---
name: hermes-provider-auth
description: Use when logging into Hermes model-provider credentials.
version: 1.0.0
author: hermes-agent
license: MIT
metadata:
  hermes:
    tags: [hermes, auth, oauth, providers, model]
    related_skills: [hermes-agent, hermes-model-routing, gcloud-adc]
---

# Hermes model-provider authentication

## When to Use

- The user asks to "enable/login" a model provider (grok/xai, openai-codex, openrouter, ...).
- `hermes auth status <id>` says `logged out` and a credential needs adding, refreshing, or removing.
- Driving an interactive OAuth device-code login from a headless/WSL CLI.

Handles `hermes auth` flows for model providers (xai/grok, openai-codex, openrouter, etc.): login (API key or OAuth), status, refresh, logout, and post-login model switching. The `hermes-agent` skill covers model *configuration*; this one covers the *credential* lifecycle.

## Procedure

1. Check current state first: `hermes auth status <provider-id>`.
   - Provider arg is REQUIRED — bare `hermes auth status` exits 2 with a usage error.
   - Aliases: `grok` → `xai` (API key); `grok-oauth` → `xai-oauth` (SuperGrok / Premium+ OAuth). Check `hermes auth add --help` when unsure which id the user means; ask only if ambiguous.
2. API-key providers: `hermes auth add <id> --type api-key` (prompts securely) or the documented env var (e.g. `XAI_API_KEY`).
3. OAuth providers (device-code flow): the command BLOCKS polling for minutes while the user approves. From a headless CLI, run it as a background PTY process:
   - `terminal(command="hermes auth add <id> --type oauth", background=true, pty=true, timeout=600)`
   - `process_manage(action="poll", session_id=...)` — extract the verification URL and user code from the output.
   - Present BOTH the full URL (often `?user_code=...` already embedded) and the bare code to the user; they approve from any device, phone included.
   - Wait for exit 0 (see pitfall below on wait clamping), then verify: `hermes auth status <id>` → `logged in`.
4. If the user wants the new provider for inference, switch it: `hermes model` (interactive) or update config. Verify with `hermes config get model`. Login does not set auxiliary slots or fallback — that routing is `hermes-model-routing`.

## Google web subscription (not Vertex)

- For Google **web subscription / OAuth**, use the `google-ai-ultra` provider in the official `google` plugin. `gemini` is a Gemini API key and `vertex` is separately billed Google Cloud, even when authenticated via OAuth. A successful Vertex request does not validate the subscription. Check [Google eligibility and release models](https://aistudio.google.com/docs/google-ai-plan-in-other-apps): the pilot includes Neon for personal Ultra subscribers and paying family managers, not Pro/Plus or family-shared members.
- Check `hermes auth status google-ai-ultra` first (including before any retry so a late approval never spawns a duplicate flow). If logged out, launch `hermes auth add google-ai-ultra --timeout 900` in a background terminal (outer `timeout=1000`) so the loopback callback window does not expire prematurely while the user picks an account. This opens Google's PKCE consent page and waits for a **same-computer loopback callback**, not a device code. Ask the user to choose their eligible account and verify the consent screen says Hermes Agent; never request the callback URL, password, or tokens in chat. Do not purchase an upgrade, reuse Antigravity credentials, or substitute a paid Cloud route.
- After the user consents, recheck status and use a minimal Hermes chat pinned to `google-ai-ultra` / `gemini-4-neon` (no `google/` prefix). Check the actual responding route, not just an `OK` that a fallback could have returned. Keep the previous default until the subscription works. When the user excludes pay-as-you-go usage, inspect explicit fallback and auxiliary routes for unintended Vertex calls.

## Pitfalls

- Login does NOT change the active model — after a successful provider login, the default model in config is untouched. Always tell the user and offer to switch, or switch explicitly.
- Under WSL/headless the auto-open-browser step prints `gio: <url>: Operation not supported`. Benign — the device-code path still works; just hand the user the URL manually.
- Never run `find /` to locate provider plugin code (times out, exit 124); search inside the install dir, e.g. `~/.hermes/hermes-agent/plugins/model-providers/<id>/`.
- The `process_manage` wait action is clamped to a configured max (~180s); for device-code approvals that can take several minutes, poll in a loop instead of relying on a single long wait, and re-present the code near expiry if the user hasn't approved yet.
- `hermes auth status vertex` can say `logged out` while Vertex inference works: it is not an ADC health check. Before initiating a login, test the configured Google project with a tiny `:generateContent` request. Then verify the Hermes route with `hermes chat --safe-mode --oneshot -Q --provider vertex -m google/<model> --reasoning low --max-turns 1 --source tool -q 'Reply only OK'` and check the responding provider/model. Omit `--run-budget` on the gateway-backed CLI; bound the test with the outer process timeout instead. For quota/project warnings see `gcloud-adc`; `hermes auth` does not write `application_default_credentials.json`.
