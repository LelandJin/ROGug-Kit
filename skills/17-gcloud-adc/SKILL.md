---
name: gcloud-adc
description: Use when ADC warnings fire. A later Vertex 429 is not ADC.
version: 1.1.0
author: hermes-agent
license: MIT
metadata:
  hermes:
    tags: [gcloud, adc, vertex, google-auth]
    related_skills: [hermes-agent, hermes-provider-auth, dsh-model-providers]
---

# Google Cloud ADC quota and project warnings

## When to Use

- stderr from `google.auth` says end-user credentials have no quota project, or that no project ID could be determined.
- `gcloud auth application-default set-quota-project` fails because no account is selected, but an ADC file already exists.
- Vertex (or any Cloud SDK client) is billing the wrong project, or the warning survives a successful `print-access-token`.
- Vertex `generateContent` returns HTTP 429 after those warnings are already gone. That is model capacity, not a missing `quota_project_id`.

Two warnings from `google.auth` look related and are not. Fix the one that printed; if both have been seen, fix both. `hermes auth` does not touch these files — Vertex and other Cloud SDK clients read Application Default Credentials.

## Which warning

| stderr | Missing | Fix |
|---|---|---|
| end user credentials from Google Cloud SDK without a quota project | `quota_project_id` in the ADC JSON | set-quota-project or write the field |
| No project ID could be determined | gcloud `core/project` and `GOOGLE_CLOUD_PROJECT` | `gcloud config set project` |

Writing `quota_project_id` does not silence the project-id warning. `google.auth.default()` returns that project from gcloud config / env, not from the quota field.

## Procedure

1. Resolve the ADC file. `~/.config/gcloud/application_default_credentials.json` may be a symlink — on WSL hosts it may point at the Windows gcloud config (`AppData/Roaming/gcloud`). Edit the target; both sides share it. Copy a `.bak` before writing. Never print `refresh_token`, `client_secret`, or access tokens.

2. Pick the project the caller actually bills, not the first row of `projects.list`. For Hermes Vertex read `vertex.project_id` in `~/.hermes/config.yaml` (and `vertex.region`). If several projects are plausible and none is configured, ask.

3. Prefer the gcloud commands when an account is selected (`gcloud auth list`):
   - `gcloud auth application-default set-quota-project PROJECT_ID`
   - `gcloud config set project PROJECT_ID`

4. If `gcloud auth list` says no credentialed accounts but `credentials.db` in that same gcloud config dir has an `account_id`, and the ADC file is `type: authorized_user` with a refresh token: `gcloud config set account ACCOUNT` (no new login), then run the commands in step 3. Do not start `gcloud auth login` when a refresh token already exists. `set-quota-project` fails with "no active account" until `core/account` is set — that error does not mean the ADC file is missing.

   If set-quota-project still cannot run, write `"quota_project_id": "PROJECT_ID"` into the ADC JSON yourself, and still `gcloud config set project`. The JSON edit alone does not set the project id `google.auth.default()` returns.

5. Verify in the interpreter that printed the warning (the venv on the traceback, not a random python):
   `python -W default -c "import google.auth; c,p = google.auth.default(); print(p, getattr(c,'quota_project_id',None))"`
   Both values must be the chosen project and stderr must be clean. `gcloud auth application-default print-access-token` only proves the refresh token works.

## Vertex 429 after ADC is clean

A `RESOURCE_EXHAUSTED` / HTTP 429 from `generateContent` after step 5 is clean is not an ADC problem. Do not rewrite the credential file or change `quota_project_id` again.

1. Confirm the failing request already names the configured project (the `base_url` contains `projects/PROJECT/locations/REGION`). Confirm `aiplatform.googleapis.com` is `ENABLED` on that project via Service Usage. A sibling project that returns `SERVICE_DISABLED` is not a fallback until that API is enabled.
2. Probe a different publisher model on the same project, location, and `:generateContent` endpoint with a tiny `maxOutputTokens`. If another model returns 200, the project and quota project are fine — switch the caller to a model that serves. Gemini 4 publisher ids can 429 while Gemini 3.x on the same global endpoint returns 200.
3. Do not GET the publisher model resource to test existence. That path returns an HTML 404 even for models that accept `generateContent`.
4. Per-model consumer quota is `serviceusage.googleapis.com/v1beta1/projects/PROJECT/services/aiplatform.googleapis.com/consumerQuotaMetrics/METRIC`. Read `global_generate_content_input_tokens_per_minute_per_base_model` and `global_generate_content_requests_per_minute_per_project_per_base_model`. Bucket `base_model` values are suffixed and do not equal the publisher model id. `effectiveLimit` of `-1` means no usable quota for that bucket. A positive limit does not prove the model will serve — the generateContent probe does. A quota increase is requested in Cloud Console (IAM & Admin > Quotas), not by editing ADC.

## Pitfalls

- A later 403 `SERVICE_DISABLED` after a clean `google.auth.default()` means that project has not enabled the API, or the caller lacks `serviceusage.services.use`. It is not a reason to rewrite the credential file. A 429 is a different failure — follow "Vertex 429 after ADC is clean".
- Free-trial billing credits do not allocate per-model quota. A project can show unused trial credit and still 429 on Gemini 4 because that base_model bucket has no quota. Spend the credit by calling a model that already returns 200. A quota increase for the 429 model is a Cloud Console request, not a billing toggle and not an ADC edit.
- Example diagnostic pattern: a primary billing project (`<GCP_PROJECT_ID>`, account `<GCP_ACCOUNT_EMAIL>`) can have `global_generate_content_input_tokens_per_minute_per_base_model` buckets at `-1` for every `gemini-4` `base_model` while `gemini-3.x` returns `200`, and a secondary project (`<SECONDARY_GCP_PROJECT_ID>`) with `aiplatform` disabled is not a fallback.
- Hermes Google Workspace tokens live at `~/.hermes/google_token.json`. That file is not ADC; do not add `quota_project_id` there to silence this warning.
- `hermes-provider-auth` covers `hermes auth` (xai, nous, codex). It does not set Vertex ADC.
