---
name: grok-cloud-via-terminal
description: "Ask the Grok cloud via grok -p when a problem is too hard."
version: 0.1.0
author: community, Hermes Agent
license: MIT
platforms: [linux, macos]
metadata:
  hermes:
    tags: [grok, cloud-consult, terminal, escalation, local-model]
    related_skills: [hermes-agent, hermes-model-routing]
---

# Grok Cloud via Terminal

Consult the Grok cloud through the `grok` CLI from the `terminal` tool. Use when you are a local model and the problem is beyond your confidence, or the user explicitly asks you to ask Grok. You stay the orchestrator: Grok's reply is input to your final answer, not your answer.

## When to Use
- A hard problem you cannot resolve confidently with your own tools (architecture judgment, subtle debugging, unfamiliar domain).
- The user says to ask Grok / use the cloud / "问问云".
- A second opinion is worth more than its cost.

Do NOT use for: simple arithmetic, file reads, `git status`, or anything a local tool answers directly.

## Prerequisites
- `grok` CLI on PATH (e.g. `~/.local/bin/grok`) with valid auth (`~/.grok/auth.json`).
- `timeout` on PATH. Work from a scratch directory, not a git repo.

## How to Run
1. Write the question to a file in the scratch dir with `write_file`, e.g. `grok-q.txt`. The question must be self-contained: state the goal, the constraints, the exact output format you need. Never paste a local model file path or `~/.hermes` internals into the question unless the question is actually about them.
2. Call the `terminal` tool with exactly (grok 1.0.60 has NO `--prompt-file`; `-p` takes the prompt inline — feed the file via command substitution):
   `timeout 240 grok -p "$(cat <qfile>)" --max-turns 1 --no-subagents --disable-web-search --no-plan --permission-mode dontAsk --output-format plain --no-alt-screen`
3. Read the output. Integrate it into your final answer and say which part came from Grok.

## Pitfalls
- Never run bare `grok` — it opens an interactive TUI and the call hangs. Always `grok -p`.
- Always wrap in `timeout`; a hung CLI otherwise eats the whole run.
- `--disable-web-search` keeps the consult pure model reasoning. Drop it only when the question genuinely needs a live lookup (then expect a longer answer).
- `exit_code 124` = timeout: retry once with a longer `timeout`, or split the question.
- Login/credential error in the output: tell the user to run `grok login`; do not retry blindly.

## Verification
- `exit_code 0` and the stdout contains a substantive answer (not a banner, not a usage line).
- Your final reply distinguishes your own judgment from Grok's reply.
