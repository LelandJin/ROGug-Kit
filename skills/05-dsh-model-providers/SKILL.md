---
name: dsh-model-providers
description: Use when adding or debugging a DSH model provider.
version: 1.1.0
author: hermes-agent
license: MIT
metadata:
  hermes:
    tags: [dsh, deepseek-harness, providers, antigravity, acp]
    related_skills: [hermes-model-routing, hermes-provider-auth, gcloud-adc]
---

# DSH model providers

## When to Use

- The user wants a model provider added to DeepSeek Harness (DSH), or a DSH turn fails with an ACP / provider error.
- A Google Antigravity account should drive DSH without an API key.

DSH runs on the Windows side. Drive its CLI with `cmd.exe /c`, never by executing the `.cmd` launcher from bash.

## Add a local OpenAI-compatible model alongside the default

1. Use an English `displayName` and model `name`; give a new endpoint its own lowercase English provider slug. Keep `models[].id` identical to the ID the gate serves. Leave the old provider, `agent-default-model` and tool approval settings alone unless a switch was requested.
2. In the active desktop profile's `cordis.patch.yml`, add one sibling under the existing `llm-pi-ai → config → providers`. Set `api: openai-completions`, `baseURL` to the gate's loopback `/v1`, and `contextWindow`, `maxTokens` and `input` to the served capabilities. For an intentionally keyless local gate, use a dedicated non-secret placeholder if pi-ai requires authentication; never copy a cloud credential or share the worker's private key.
3. Test the edit on a temporary profile first. Reapplying the identical entry must leave the bytes unchanged; a different entry at the same slug is a conflict. Back up the original, verify it has not changed before replacing it, then parse the written file and read back the new entry and the existing default. Roll back only if the current bytes still match what was installed.
4. Verify the desktop-bundled pi-ai `openai-completions` transport against the audited live model with a fresh text challenge and no tools. A fixture pass establishes transport behavior, not model generation; a successful transport request is not evidence that the running desktop picker has reloaded. Check that separately. For weight screening and gate acceptance, use `hermes-model-routing`.
5. For a local gate that rejects OpenAI's optional `store` field, set the model's `compat.supportsStore: false`. Otherwise pi-ai can still send `store: false`, and the gate will return HTTP 400 even though the same prompt succeeds through the Python client. Make the fixture reject unsupported fields too. Diagnose with the HTTP status and request key names, not credentials or transcript contents.

## Antigravity via the official ACP server

1. Install into the profile actually in use (`desktop` for the desktop app, not `web`):
   `dsh plugin --profile desktop add git+https://github.com/dannndouglas/dsh-antigravity-acp.git`
   Fully quit and reopen DSH afterwards — an open host keeps the previous plugin module even when the installed version already changed.
2. A turn that dies with `Official ACP server returned JSON-RPC error -32000` is an unauthenticated server, not a broken install. Confirm before assuming a plugin bug: `%USERPROFILE%\.gemini\antigravity-acp\settings.json` missing, and the server log line `settings: ... status=missing`, means no login has ever completed. The plugin only opens the browser when the -32000 text matches auth/login/sign-in, so a bare -32000 is reported as a generic RPC failure and the login never starts.
3. Log in by driving the official server directly over stdio, not through the plugin CLI (its `dist/cli.js` imports host-provided packages and fails with `ERR_MODULE_NOT_FOUND` outside DSH). The server binary is cached at `$DSH_HOME/cache/antigravity-acp/<version>-win32-x64/agy_acp_server.exe`. Copy the driver script onto a Windows drive (for example `<DEV_DRIVE>\.dsh\`) and run `cmd.exe /c "cd /d <DEV_DRIVE>\ && node <DEV_DRIVE>\.dsh\<script>.mjs"`. Send `initialize`, then `authenticate` with `methodId: oauth-personal`. The server prints a Google sign-in URL and listens on `127.0.0.1` for the callback. Leave that process running until the browser flow finishes — killing it invalidates the link.
4. The server's own "Launching browser login flow" does not bring a window forward when the process was spawned from WSL. Open the printed URL yourself with `powershell.exe -NoProfile -Command "Start-Process '<url>'"` while the stdio process is still waiting. The callback port is the one in `redirect_uri`, not a fixed port. If a login process is already waiting, reopen that same URL — starting a second `authenticate` invalidates the first state and port.
5. `oauth-personal` and ADC are different logins. A location rejection (`IneligibleUserError: not currently available in your location`) shows a success page, then the server deletes `acp_token.json`. Do not retry that login.
6. Hydrogen is not an ACP catalog model. Hermes sends `google/gemini-4-hydrogen` only because its Vertex adapter speaks the OpenAI-compat endpoint. DSH's `google-vertex` route speaks native `generateContent` and must use the bare id `gemini-4-hydrogen`; the `google/` prefix 404s there. Keep the catalog `baseURL` template `https://{location}-aiplatform.googleapis.com`. pi-ai leaves a URL that still contains `{location}` alone (`resolveCustomBaseUrl` returns undefined) so `@google/genai` builds the host: `global` becomes `https://aiplatform.googleapis.com/`, a region becomes `https://{location}-aiplatform.googleapis.com/`. Replacing the template with the bare host puts the SDK in `ResourceScope.COLLECTION`, drops `projects/{project}/locations/{location}` from the path, and Vertex returns 400 `RESOURCE_PROJECT_INVALID`. Store ADC as `llm-pi-ai/google-vertex` env (`GOOGLE_APPLICATION_CREDENTIALS`, `GOOGLE_CLOUD_PROJECT`, `GOOGLE_CLOUD_LOCATION: global`). Do not set `api:`; `google-vertex` is not in the hand-declared protocol table, and omitting `api` keeps the catalog provider. Hydrogen thinking includes `xhigh`; do not copy that level onto carbon or argon.

## OpenAI Subscription (ChatGPT Plus/Pro via Codex OAuth)

1. Extract credentials from `%USERPROFILE%\.codex\auth.json` when the user has already logged into Codex CLI. Grab `tokens.access_token`, `tokens.refresh_token`, and `tokens.account_id`. Parse the JWT `exp` timestamp from `access_token` and convert to milliseconds (`exp * 1000`).
2. Write credentials to `$DSH_HOME/.credentials.yaml` under `records['llm-pi-ai/openai-codex']`:
   ```yaml
   llm-pi-ai/openai-codex:
     kind: grant
     payload:
       type: oauth
       access: <access_token>
       refresh: <refresh_token>
       expires: <exp_ms>
       accountId: <account_id>
   ```
   Do not store as `kind: api-key`. `openai-codex` is an OAuth-only provider in pi-ai; pi-ai's `modify()` automatically refreshes expired tokens via `https://auth.openai.com/oauth/token` using `refresh_token`.
3. Configure the provider in `$DSH_HOME/profiles/<profile>/cordis.patch.yml` under `llm-pi-ai.config.providers`:
   - Bare configuration `openai-codex: {}` inherits the default catalog models (`gpt-5.3-codex-spark` up through `gpt-6.1-sol`).
   - To expose newer generation models (e.g. `gpt-6.2-sol`, `gpt-6.2-astra`), explicitly declare them in `models:` using `api: openai-codex-responses`, specifying `contextWindow: 500000`, `maxTokens: 128000`, and `reasoningEfforts` (`low`, `medium`, `high`, `xhigh`).
4. Communication target is `https://chatgpt.com/backend-api`. Direct requests and HTTP proxies (such as `http://127.0.0.1:10808`) both work; DSH watches `.credentials.yaml` and hot-reloads without restart.

## Pitfalls

- Never run a script fetched with `iex (irm <url>)` to "set up ADC", whatever bucket it comes from. `storage.googleapis.com/cloud-samples-data/` is a public sample bucket anyone can write to, and remote script execution hands over the machine. The only legitimate ADC refresh is `gcloud auth application-default login`.
- Do not launch `dsh.cmd`, `node`, or `powershell.exe` from a WSL working directory without `cd /d <drive>:\...` first. cmd.exe rejects the UNC cwd, falls back to `C:\Windows`, and then resolves every relative path from there. After that `cd`, a `\\wsl.localhost\...` argument is not a UNC path — cmd joins it onto the new drive (`<DEV_DRIVE>\wsl.localhost\...`). Pass a `<DEV_DRIVE>\...` path.
- If the DSH UI already shows the generic `JSON-RPC error -32000` sentence, do not retry the chat expecting a browser. That sentence is emitted only when the plugin's auth regex missed, so the login branch will not start on a repeat. Drive `authenticate` yourself.
- If a Google account completes the oauth-personal callback and then fails `onboarding_failed` (not eligible for Antigravity because it is unavailable in that location), the server deletes `%USERPROFILE%\.gemini\antigravity-acp\` afterwards. Do not retry oauth-personal, and do not copy gcloud ADC in as a substitute.
- `llm-pi-ai` is the built-in Harness plugin `@deepseek-ai/dsh-llm-pi-ai`, which vendors `@earendil-works/pi-ai`. Both live under the install's `resources/app/dsh/node_modules`. The desktop profile patches that plugin via `id: llm-pi-ai` in `cordis.patch.yml`. There is no separate `pi` CLI to install or find.
- A 429 on `gemini-4-hydrogen`, carbon, or argon while a Gemini 3.x id on the same `google-vertex` route returns 200 is model quota, not a bad `baseURL` or auth method. Do not flip the template or the ADC record to chase it. Diagnosis is `gcloud-adc`.
- A Hermes `xai-oauth` login is not a DSH API key. Do not write that access token as `kind: api-key`. The two clients share `<XAI_OAUTH_CLIENT_ID>`, so refresh Hermes's pool refresh token at `https://auth.x.ai/oauth2/token` and store the result as `records.llm-pi-ai/xai` with `kind: grant` and payload `{type: oauth, access, refresh, expires}` (`expires` is epoch ms minus 5 minutes). xAI rotates the refresh token; write the new one back into Hermes's pool or the next Hermes refresh fails. Probe `POST https://api.x.ai/v1/responses` with `grok-4.7`, not chat completions. `$DSH_HOME/.credentials.yaml` is watched, so an open DSH reloads it. WSL `node` fetch ignores `HTTP_PROXY`; use `curl` for those calls.
- Never configure `openai-codex` with `apiKeyEnv` or write its token as `kind: api-key`. `openai-codex` is an OAuth-only route; pi-ai checks `provider.auth.apiKey` before honoring overrides and refuses explicit keys with `Provider is not configured`.
- The `openai-codex` grant payload requires `expires` in epoch milliseconds (not seconds) and an explicit `accountId` (from the JWT's `chatgpt_account_id`). Omitting `accountId` causes pi-ai to fail with `Failed to extract accountId from token`, and backend requests fail without the `chatgpt-account-id` header.
