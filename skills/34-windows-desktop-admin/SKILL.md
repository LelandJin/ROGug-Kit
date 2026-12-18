---
name: windows-desktop-admin
description: Use when tuning Windows display/WoL/RustDesk. Audit/set.
version: 1.0.0
author: hermes-agent
license: MIT
metadata:
  hermes:
    tags: [windows, display, oled, power, wol, rustdesk]
---

# Windows Desktop & Host Administration

## When to Use

- Configuring Windows OLED burn-in protection (display sleep timeout, pure-black screensaver, vendor OLED Care checks).
- Checking live monitor power state, brightness, or idle status on a Windows host.
- Auditing or setting up Wake-on-LAN (WoL) across Windows power plans, NIC drivers, BIOS, and LAN/router topology.
- Inspecting or advising on RustDesk service setup, WoL boundaries, and Privacy Mode (Mode 1 vs Mode 2) on Windows.

Configure and audit Windows display/OLED burn-in protection, power timeouts, Wake-on-LAN (WoL), and RustDesk remote-host behavior. See [Win32, DDC/CI & WoL reference](references/win32-display-and-wol.md) for exact registry paths, bitmasks, and VCP codes.

## Execution Pattern

- Prefer Python stdlib (`winreg`, `ctypes` with `user32`/`dxva2`, `urllib`) inside `execute_code` combined with direct native CLIs (`powercfg`, `reg`, `ipconfig`, `sc`, `arp`) over multi-line `powershell.exe -Command` scripts — direct CLIs and stdlib calls execute faster and avoid stalling on script-execution approval prompts.
- Always audit live state before changing settings, and read back the live runtime state (not just registry values) after applying changes.

## Display & OLED Burn-In Protection

1. **Inspect live display state** before answering or modifying:
   - Read EDID / attached monitor models via `HKLM\SYSTEM\CurrentControlSet\Enum\DISPLAY` or `EnumDisplayDevicesW`.
   - Query real-time power mode and brightness over DDC/CI (`dxva2.dll` `GetVCPFeatureAndVCPFeatureReply` VCP `0xD6` power mode, `0x10` brightness) together with `SPI_GETSCREENSAVERRUNNING` (`0x0072`) and `GetLastInputInfo` idle seconds. Never guess whether a monitor is on or off.
   - Flag high static brightness (e.g., 100/100 on an OLED desktop) as an aging risk.
2. **Display sleep timeout**:
   - Apply via `powercfg /change monitor-timeout-ac <min>` and `powercfg /change monitor-timeout-dc <min>`.
   - Verify with `powercfg /query SCHEME_CURRENT SUB_VIDEO VIDEOIDLE`.
3. **Pure-black screensaver (`scrnsave.scr`)**:
   - Confirm `C:\Windows\System32\scrnsave.scr` exists.
   - Set `SCRNSAVE.EXE`, `ScreenSaveActive=1`, and `ScreenSaveTimeOut=<seconds>` under `HKCU\Control Panel\Desktop`. Preserve existing `ScreenSaverIsSecure` (or set `"0"` if unset so resume does not unexpectedly force a lock screen).
   - **Notify the live desktop immediately** via `user32.SystemParametersInfoW` (`SPI_SETSCREENSAVEACTIVE=0x0011`, `SPI_SETSCREENSAVETIMEOUT=0x000F`, flags `SPIF_UPDATEINIFILE | SPIF_SENDCHANGE = 0x03`) — registry writes alone do not activate until re-login. Read back with `SPI_GETSCREENSAVEACTIVE` (`0x0010`) and `SPI_GETSCREENSAVETIMEOUT` (`0x000E`).
4. **Vendor OLED Care**:
   - Check installed vendor monitor utilities (e.g., `ASUS DisplayWidget Center`) and list hardware-side protections the user should confirm in software/OSD: proximity sensor, pixel cleaning (requires keeping AC standby power connected after shutdown), screen move, logo/taskbar/boundary dimming, and firmware updates.

## Wake-on-LAN (WoL) Full-Stack Audit

Audit all four layers before giving instructions so the user only changes what is actually missing:

1. **Sleep & Fast Startup**: Run `powercfg /a`. If Hibernate is disabled, Windows Fast Startup is inactive even when `HiberbootEnabled=1` in the registry.
2. **NIC wake capability & driver settings**:
   - Check `powercfg /devicequery wake_armed` and `powercfg /devicequery wake_programmable`.
   - Inspect the active wired NIC subkey under `HKLM\SYSTEM\CurrentControlSet\Control\Class\{4d36e972-e325-11ce-bfc1-08002be10318}\<idx>` for `S5WakeOnLan`, `*WakeOnMagicPacket`, `WolShutdownLinkSpeed`, `EnableGreenEthernet`, and `PnPCapabilities` (`0x100` = magic-packet-only wake). Decode driver enum labels from `Ndi\params\<key>\enum`.
   - Pitfall: if S3 sleep wakes reliably but S5 shutdown fails after BIOS is configured, disable NIC `EnableGreenEthernet` (环保节能).
3. **Motherboard BIOS**: Read `BaseBoardManufacturer` and `BaseBoardProduct` from `HKLM\HARDWARE\DESCRIPTION\System\BIOS` to provide exact firmware menu names (e.g., ASUS ROG: `Advanced → APM Configuration → ErP Ready = Disabled`, `Power On By PCI-E = Enabled`).
4. **LAN & Gateway Topology**: Check `ipconfig /all`, `arp -a`, and gateway HTTP headers/MAC OUI to identify the router brand and subnet, then recommend static DHCP binding + router WoL for off-LAN wake.

## RustDesk WoL & Privacy Mode

1. **Locate real install & service**: Query `HKLM\SYSTEM\CurrentControlSet\Services\RustDesk` (`ImagePath`, `ObjectName`, `Start`) and `sc query RustDesk` — never assume `C:\Program Files\RustDesk`. Read `%APPDATA%\RustDesk\config\RustDesk2.toml` while redacting keys, passwords, salts, and tokens.
2. **WoL boundary**: RustDesk's built-in WoL sends LAN broadcasts only and cannot traverse NAT/public internet through `hbbs`/`hbbr`. Same-LAN wake requires `enable-lan-discovery=Y` and prior Discovery scan to cache the MAC; off-LAN wake should use router WoL (or an always-on LAN relay) while the RustDesk Windows service auto-reconnects after boot.
3. **Privacy Mode during remote control**:
   - **Protocol constraint**: Privacy Mode is owned per `conn_id` by the **controlling client** — the controlled host only stores permission (`enable-privacy-mode`, default `Y`) and cannot activate Privacy Mode on behalf of an active incoming session. Verify host readiness (`WindowInjection.dll`, `RuntimeBroker_rustdesk.exe`, service running, `enable-privacy-mode` not `'N'`), then direct the user to toggle Mode 1/2 from the controlling client toolbar.
   - **Mode 1** (`privacy_mode_impl_exclude_from_capture` on Win 10/11, default) blanks the physical OLED with a pure-black `WDA_EXCLUDEFROMCAPTURE` overlay without a virtual display driver or DisplayPort HPD disconnect.
   - **Mode 2** (`privacy_mode_impl_virtual_display`) attaches a virtual display and disables physical monitors.
   - Pitfall: do not advise physically powering off a DisplayPort monitor during remote control (DP HPD disconnect can freeze or black out capture unless a dummy plug or virtual display is active), and do not rely on Windows display sleep while actively remoting (remote input wakes the screen).
