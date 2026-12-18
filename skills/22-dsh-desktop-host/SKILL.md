---
name: dsh-desktop-host
description: Use when patching DSH desktop shell or swapping app.asar.
version: 1.0.0
author: hermes-agent
license: MIT
metadata:
  hermes:
    tags: [dsh, desktop, asar, tray, patch]
    related_skills: [dsh-model-providers]
---

# DSH desktop host

## When to Use

- The live tray or shell is missing a patch that already exists in the unpacked tree.
- A <PRIVATE_REPO> reapply reported success but the running window did not change.

Model-provider wiring is `dsh-model-providers`. This skill is only the host binary the desktop app actually loads.

## Procedure

1. If the user already pasted the procedure, follow that text. Do not OCR attached screenshots first.
2. Pin the install before any reapply. Write a single line `<DEV_DRIVE>\deepseek-harness` to `$DSH_HOME/<PRIVATE_REPO>/desktop-install.txt`, and set `DSH_DESKTOP_INSTALL` on the reapply process. Without the pin, the patch tool may resolve a second tree under Documents and patch the copy that is not running.
3. Confirm the marker in the unpacked tree before touching `app.asar`. For the tray restart entry, `resources/app/lib/main.js` must contain `[<PRIVATE_REPO>] tray restart item`. The running app loads `resources/app.asar`, not `resources/app`. A marker only in the unpacked tree does not change the tray.
4. Swap with the existing activate script that stops DeepSeek Harness, renames `app.asar` to `app.asar.bak`, and relaunches. That stops the live app. If the approval wait times out, do not retry and do not rephrase the same kill-and-rename.

## Pitfalls

- Do not treat a reapply `ok` as the tray being live. The asar the process mapped stays unchanged until the rename succeeds.
- Do not add the restart item by editing the asar in place. The desktop patch (`TRAY_RESTART_ITEM`, `app.relaunch` plus `app.exit(0)`) belongs in the unpacked tree; the activate script is what makes it the running host.
