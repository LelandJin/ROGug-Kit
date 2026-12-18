---
name: asus-aura-recovery
description: 排查和修复 ASUS Armoury Crate/Aura Sync 无可用设备、主板设备页加载失败，以及 LightingService 初始化卡住。复用 ASUS ROG CROSSHAIR X870E APEX 主板的已验证恢复案例；不用于泛化硬件故障或自动刷写固件。
---

# ASUS AURA 排障经验

参考恢复案例（脱敏自真实 ASUS 主板排障记录）。这是可参考的证据和恢复顺序，不是所有 ASUS 故障的固定处方。记住经验不构成未来自动卸载软件、重启电脑或刷固件的授权。

## 参考已验证案例

- 主板：ASUSTeK COMPUTER INC. ROG CROSSHAIR X870E APEX。
- 当时组件：Armoury Crate 6.5.14.0、LightingService/AURA Service 3.10.12、ASUS AURA Motherboard HAL 1.6.1.9；Windows build 26300。
- BIOS 从 2402 更新至 2503 后，原故障依然存在。不能把 BIOS 更新说成本次解决办法。
- 主板型号、AURA LED Controller、固件 `AULA3-AR32-0309`、ARGB 接口均有识别/读取成功记录。
- 服务管理器显示 LightingService 正在运行，但内部长期 `Not inited / CS busy`。初始化日志最后停在 `RestoreAll → AuraRequireToken token=(1)`。
- 奥创设备缓存 DeviceCount=0；设备查询约一分钟失败。MBLedSDK 查询曾耗时 202.947 秒，返回 `0x80004004`、`ls_status=0`。
- 主板页面请求排队超时 F-1030/HTTP 502，框架终止 deviceService，随后 `WEBSOCKET_TARGET_NOT_FOUND → H-2004`。另有 F-1061 截图，但未单独证实这个错误码的具体定义，不要把它硬映射成同一原因。
- `Aac3572MbHal_x86.exe` 1.6.1.9 曾反复在 combase.dll 内以 `0xc0000005` 崩溃。不能仅凭崩溃模块名断言 Windows DLL 损坏。

## 真正恢复成功的顺序

1. 备份主板 HAL 文件、相关 32/64 位 COM 注册项、服务原运行状态和诊断日志。
2. 核对主板 HAL 当前安装版本、ProductCode、官方 MSI 来源及 ASUS 有效数字签名。不要沿用历史缓存文件名或 GUID 作为当前事实。
3. 在获准修复范围内停止相关奥创/灯效客户端与服务，释放旧主板 HAL 进程。不要波及风扇控制服务等无关组件。停止请求可能超时；若必须结束无响应进程，重新核对服务 PID 和进程身份，不能使用旧 PID。
4. **对 ASUS AURA Motherboard HAL 做完整的卸载，再用已验证安装包重新安装。** 本案例卸载和安装的 MSI 退出码均为 0。安装前应在持久位置保留有效安装源，避免卸载后失去恢复来源；禁止自动重启，遇到 3010 则明确安排重启后验证。
5. **确认安装完成后，再重新启动 LightingService。** 本案例服务在重装完成前被自动拉起过；那一轮进程不能作为重新加载新组件的可靠验证。安装结束后的独立服务重启才得到恢复结果。
6. 恢复原先运行的服务及启动类型，核对下面的验收指标。

本案例证明上述组合操作后恢复，尚未隔离出“注册信息损坏”“文件问题”或“旧进程状态”中哪一个是唯一根因。不得把推测写成已证实结论。

## 验收必须看实际结果

- 新服务进程在安装结束后启动，并出现 `m_isInitialized ==> 1`；仅看 Running 不够。
- 已发现的 COM ProgID：`AsRogAuraService.ServiceMediator`。只读方法 `get_QueryAllDevice()` 和 `get_QueryAllDeviceStatus()` 能及时返回；调用应有独立进程/时间上限，避免阻塞会话。
- 本次成功：设备列表 27 ms 返回（底层 8 个条目，含主板、RTX 5090、3 个 ARGB 接口等）；状态查询 49 ms 返回。
- 奥创缓存 `GetDeviceStatusNew.xml` 的 DeviceCount 从 0 恢复到 6，主板 `ACControllable=1`。底层条目数与奥创聚合设备数口径不同，不要求相等。
- 重新打开 Aura Sync 和主板页面验收界面。若只验证了服务端，就明确说服务端恢复、界面待确认，不能声称已亲眼验证页面正常。

## 避免重复走弯路

- 本案例“游乐场”已安装，不能只看到早期 `Playground Didn't Existed` 就再次建议补装；需看最新启动记录。
- 单独重启服务、隔离奥创和 ASUS Aura Wallpaper 客户端、覆盖修复 AURA Service/SDK/32及64位灯效附加组件，均未解除当时阻塞。
- 主板 HAL 的覆盖修复日志显示 `RegisterAac / RegisterAac64` 因条件为假而跳过。覆盖修复成功不等于完整重建注册。
- 手动 `/regserver` 曾返回 100，含义未验证；不要当作成功，也不要仅据此确定注册已损坏。最终依据是官方完整重装与重启后的实测结果。
- 当时没有 LastProfile.xml；“缺失或损坏”的日志不能证明文件损坏，不要盲删缓存。
- Wallpaper Engine 的 iCUE & Chroma 插件截图为“未加载”；随后进程检查未发现 Wallpaper Engine/iCUE 等在运行。没有证据把它们定为本案例根因。ASUS Aura Wallpaper Service 是另一组件。
- 不照第三方文章大范围删除 ASUS 注册表、AsIO3.sys、证书服务或计划任务，不把灯控接口有响应解释成完全排除了硬件/固件问题。
- ASM4242 更新工具属于 USB4 控制器固件，不是主板 BIOS 更新工具。

## 日志与安装操作要点

- 可读诊断根目录：`C:\ProgramData\ASUS\ARMOURY CRATE Diagnosis`。优先检查 `LightingService`、`AacMbHal`、`MBLedSDK`、`AppLog` 和 `Framework` 的当前日期/进程日志。日志会轮转；保存带原时间、PID/TID和来源的摘录。
- `.logE` 是加密导出文件，不能假装已按普通文本解码；本次证据来自本机可读日志。
- 使用注册表/安装日志发现安装包，不使用会触发隐式修复的 `Win32_Product`。
- 本次灯效附加组件直接使用 Windows Installer 随机缓存文件名修复时报 1706（原临时安装源已清理）。确认 MSI 签名、PackageCode、CAB 实际内容完整后，以原始文件名复制到持久目录，并用 `REINSTALLMODE=vamus` 重新缓存，才修复成功。这是安装源问题，不是已证明的 AURA 根因。
- 常规 shell 提权参数不一定给 Windows 管理员令牌。确需管理员时通过正常 UAC 运行可审查脚本并记录结果；不要绕过 UAC。隐藏辅助窗口，并等待进程完成。
- 不把旧排障脚本直接当通用修复工具执行：它们含当时的 MSI 缓存路径、版本、PID和环境假设。先审查并按当前机器重新发现。

## 诊断证据归档建议

建议在本地诊断目录（例如 `<DEV_DRIVE>\diagnostics\aura-<YYYYMMDD>`）归档以下证据：

- `repair-success-evidence.txt`、`aura-query-after-mbhal-reinstall.xml`、`aura-status-after-mbhal-reinstall.xml`、`Armoury-devices-after-repair.xml`：服务端恢复证据。
- `mbhal-repair-<YYYYMMDD-HHMMSS>\transcript.txt` 及 MSI 日志：完整卸载重装成功记录。
- `restart-after-hal.txt`：安装结束后服务重启记录。
- `aura-evidence.txt`、`h2004-evidence.txt`、`hal-ec-evidence.txt`：修复前诊断。

以上路径为归档参考，实际排障时应现场重新采集，不能把历史状态当当前状态。
