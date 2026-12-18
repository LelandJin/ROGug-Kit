---
name: aura-cli
description: 本机 ASUS Aura Sync 与 Armoury Crate 灯光控制。用户要求查询灯效、关灯、代码专注、赛车温感、Apple Music 原生律动、同步辨色或恢复自动联动时使用。
---

在本机 Windows 当前登录用户的交互会话用 PowerShell 调用 `aura.exe status --json`，找不到命令时使用 `& "$env:USERPROFILE\.local\bin\aura.exe" status --json`。只在用户要求时更改灯效。按运行环境的权限流程访问用户会话。拒绝访问时不要修改 ACL 或以 SYSTEM 执行。

- `off` 关灯，`focus` 低亮恒亮，`race` 智能温感，`music` 原生音乐彩色循环，`sync` 同步辨色，`breathe` 呼吸，`auto` 恢复前台联动。
- 临时测试用 `aura.exe music --for 5 --json`。数值为分钟。无期限的手动请求持续至下次切换或监听程序重启。不要猜测用户想覆盖多久。
- 调用超时建议 150 秒。短任务用 `--wait 0` 提交，再查 `status --json`。读取 $LASTEXITCODE、phase、policy、request、actual、applied 和 servicePid。仅在 applied 为 true 且 actual 符合预期时宣称已切换。退出 5 表示关灯规则优先，命令仍保留。退出 6 表示请求已被替换。不要重复发送覆盖其他 Agent。
- 保留熄屏和工作优先级。不要直接写 LightingService 的 XML 或调用旧模式 19。不要为测试播放音乐、更改音量或清除原有配置。
- 详细手册在 %LOCALAPPDATA%\AuraDisplaySync\README.md。
