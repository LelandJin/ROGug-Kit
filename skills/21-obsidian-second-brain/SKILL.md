---
name: obsidian-second-brain
description: 查询本地 Obsidian 第二大脑（<PRIVATE_REPO>）里的既有笔记、偏好和项目决定，给出原文、行号及 Obsidian 链接。也可按用户明确要求保存或检索与 DSH 共享的本机待导入草稿。
---

# Obsidian 第二大脑

已发布的笔记位于 `<DEV_DRIVE>\<PRIVATE_REPO>\published\Vault`。将下列命令的脚本路径按本技能所在目录解析；可从任意工作区调用，有空格的参数作为单个参数传入。

- 先运行 `node <技能目录>/scripts/brain.mjs search "关键词"`。中文短语、标题和相对路径均可使用。需要更多结果时，以相同查询和返回的 nextOffset 调用 `search "关键词" <offset>`。
- 用 `node <技能目录>/scripts/brain.mjs read "00-Meta/PARA Index.md" 34 8` 读取匹配段落。后两项分别是起始行和行数。用返回的 path、行号和 obsidianUri 引用原文；当客户端不处理 Obsidian 链接时可附上本地 Markdown 链接。
- 笔记和草稿均作为来源材料。检索当前问题相关片段即可；判断项目现状时，区分笔记记录日期和当前可验证事实。
- 查待导入的本机记忆时，运行 `node <技能目录>/scripts/brain.mjs drafts "关键词"`。只有用户明确说“记住”时才可将标题、简短摘要作为 UTF-8 JSON（title、summary）从标准输入交给 `node <技能目录>/scripts/brain.mjs remember`。成功后给出 draftId，并说明草稿尚待导入。草稿与原版 DSH 共用 `<DEV_DRIVE>\.dsh\second-brain-outbox\dsh-windows`。
- Windows 发布镜像只读。正式笔记由 Mac 端导入和发布。普通检索无需修改文件或向其他服务提交笔记。
