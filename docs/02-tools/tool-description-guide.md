---
title: 工具描述写法指南
layer: C3
components: [C1.3, C3.1, C3.2, C2.1, C2.6, C1.6]
status: draft
updated: 2026-07-15
---

# 工具描述写法指南

> 一句话定义：工具描述是模型了解一个工具的唯一依据，由工具名、描述文本和参数 Schema 组成，决定模型会不会用、什么时候用、能不能用对。

## 定义与定位

**是什么**：每次请求都会把工具定义随请求一起发给模型，见 [五层架构](../07-architecture/five-layers.md) 中的 C1.3 工具调度、C3.1 内置工具、C3.2 MCP 外部工具。模型看不到工具的源码，也不了解你的业务，只能根据描述决定怎么调用。

**解决什么问题**：同一个模型，工具描述写得好坏，直接决定它是一次调用成功，还是反复传错参数、选错工具、读不懂返回结果。

一个坏例子：

```json
{
  "name": "do_thing",
  "description": "处理数据",
  "parameters": { "x": "string", "y": "any" }
}
```

模型完全不知道：处理什么数据？x 是路径还是 ID？y 可以传什么？

**信息分布在五个位置**，描述只是其中之一：

| 位置 | 适合放什么 | 可靠程度 |
|---|---|---|
| 工具名 | 动作和对象，如 `search_orders` | 模型最先看到 |
| Schema | 类型、必填、枚举、范围、默认值 | 程序校验，最可靠 |
| 描述 | 用途、边界、返回、限制、易错点 | 靠模型理解 |
| 系统提示词（C2.1） | 跨工具的使用原则，如“读文件用 Read，不要用 cat” | 靠模型理解 |
| 程序与报错（C1.6） | 前置条件检查、参数校验、指导下一步的错误信息 | 程序强制 |

## 核心内容

### 1. 核心原则

> **只写模型推断不出来、或者容易用错的内容；能交给 Schema 和程序的，就不要写进描述。**

描述每次请求都要带上，每一句都有 token 成本，也会分散模型的注意力。

### 2. 通用工具与业务工具

| | 通用工具 | 业务工具 |
|---|---|---|
| 例子 | bash、read、edit、grep、web 搜索 | 查订单、建工单、审批、调内部接口 |
| 模型熟悉度 | 训练时见过大量用法 | 完全陌生 |
| 描述重点 | 本产品**特有**的规则和限制 | 领域概念、参数含义、业务约束 |
| 典型长度 | 2–5 句 | 一段说明，加上每个参数的详细说明 |
| 主要风险 | 与其他工具职责重叠、输出撑爆上下文 | 参数传错、误操作带来真实业务后果 |

### 3. 通用工具怎么写

要写：

1. **一句话定位**：做什么、在哪执行。
2. **本产品的特殊规则**：按常识会做错的地方。
3. **输出限制**：截断规则，以及截断后怎么拿到完整内容。
4. **与其他工具的边界**：什么事不该用它做，改用哪个工具。
5. **常见报错与应对**：一两种即可。

不用写：shell 命令怎么写、正则语法、路径是什么。模型都知道。

### 4. 业务工具怎么写

把模型当成**第一天入职、完全不懂业务的新同事**。

描述部分：

1. **做什么、有无副作用**：只读，还是会改数据、发通知、花钱。有副作用的写在**第一句**。
2. **适用与不适用**：典型场景，以及和相似工具的区别。
3. **领域概念**：业务术语的含义。
4. **返回结构**：字段、排序、分页、最多返回多少条。
5. **业务约束**：时间范围上限、权限、频率限制，以及超出时怎么办。

参数部分：

1. **含义 + 格式 + 示例**，如“客户 ID，格式为 C 加 8 位数字，例如 C00012345，不是客户姓名”。
2. **能用枚举就用枚举**，范围用 `minimum` / `maximum`。
3. **写清默认值**，以及不传时会怎样。
4. **容易混淆的参数写清区别**，如 `start_date` 是否包含当天。

程序部分：

- 危险操作接入**人工审批**（C4.2），不能只在描述里写“请谨慎”。
- 报错信息要能指导下一步，如“时间范围超过 90 天，请拆成多次查询”，而不是只返回 `invalid input`。
- 返回结果只保留模型需要的字段（C2.6）。

示例：把 `do_thing` 改写为查询订单。

```json
{
  "name": "search_orders",
  "description": "按条件查询订单列表，只读操作，不会修改任何数据。\n\n适用：查找符合条件的订单，例如某客户最近的订单、某段时间的退款单。\n不适用：已知订单号时查看详情请用 get_order；修改订单状态请用 update_order_status。\n\n返回：JSON 数组，按下单时间倒序，每项含 order_id、customer_id、status、amount、created_at。最多返回 limit 条；结果被截断时末尾附 next_cursor，传入 cursor 继续翻页。\n\n注意：时间范围最长 90 天，超出会报错，请拆成多次查询。",
  "input_schema": {
    "type": "object",
    "properties": {
      "customer_id": { "type": "string", "description": "客户 ID，格式为 C 加 8 位数字，例如 C00012345。不是客户姓名或手机号。" },
      "status": { "type": "string", "enum": ["pending", "paid", "shipped", "refunded", "cancelled"], "description": "订单状态。不传则返回所有状态。" },
      "start_date": { "type": "string", "description": "开始日期（含当天），格式 YYYY-MM-DD，例如 2025-01-01。" },
      "end_date": { "type": "string", "description": "结束日期（含当天），格式 YYYY-MM-DD。不传默认为今天。" },
      "limit": { "type": "integer", "minimum": 1, "maximum": 100, "default": 20, "description": "最多返回的条数。" },
      "cursor": { "type": "string", "description": "翻页游标，取上次结果中的 next_cursor。首次查询不要传。" }
    },
    "required": ["start_date"]
  }
}
```

### 5. 迭代方法

1. **先写最小版本**：一句定位 + Schema。
2. **跑真实任务**：观察模型在哪用错、哪里犹豫、哪里选错工具。
3. **针对错误补规则**：每次补一条具体的规则，而不是笼统地写“请仔细使用”。
4. **定期精简**：换更强的模型后，删掉已经不需要的规则。

真实产品里那些很具体的句子，基本都是这样迭代出来的，见下方开源实例。

## 开源实例

### pi：bash 工具

- 来源：pi 1.6.1（MIT），`@earendil-works/pi-coding-agent/dist/core/tools/bash.js`

```js
const bashSchema = Type.Object({
    command: Type.String({ description: "Shell command to execute" }),
    timeout: Type.Optional(Type.Number({ description: "Timeout in seconds (optional, no default timeout)" })),
});

description: `Execute a ${config.shellName} command in the current working directory. Returns stdout and stderr. Output is truncated to last ${DEFAULT_MAX_LINES} lines or ${DEFAULT_MAX_BYTES / 1024}KB (whichever is hit first). If truncated, full output is saved to a temp file. Optionally provide a timeout in seconds.`

// 写进系统提示词的部分
snippet: "Execute bash commands (ls, grep, find, etc.)",
guidelines: ["You can inspect PI_* environment variables for current model and session details."],
```

解读：极简。只交代执行位置、返回内容、截断规则（默认最后 2000 行或 50KB）、完整输出的去向、超时。没有任何“怎么写命令”的指导，因为模型本来就会。其余信息由程序承担：退出码非 0 时作为错误结果回传，超时上限由代码校验。

### pi：edit 工具

- 来源：同上，`dist/core/tools/edit.js`

```js
const replaceEditSchema = Type.Object({
    oldText: Type.String({
        description: "Exact text for one targeted replacement. It must be unique in the original file and must not overlap with any other edits[].oldText in the same call.",
    }),
    newText: Type.String({ description: "Replacement text for this targeted edit." }),
});
const editSchema = Type.Object({
    path: Type.String({ description: "Path to the file to edit (relative or absolute)" }),
    edits: Type.Array(replaceEditSchema, {
        description: "One or more targeted replacements. Each edit is matched against the original file, not incrementally. Do not include overlapping or nested edits. If two changes touch the same block or nearby lines, merge them into one edit instead.",
    }),
});

description: "Edit a single file using exact text replacement. Every edits[].oldText must match a unique, non-overlapping region of the original file. If two changes affect the same block or nearby lines, merge them into one edit instead of emitting overlapping edits. Do not include large unchanged regions just to connect distant changes.",

guidelines: [
    "Use edit for targeted changes. Batch changes to one file in a single call.",
    "Each edits[].oldText must exactly and uniquely match the original file. Keep matches short and non-overlapping; merge nearby changes without including large unchanged regions.",
],
```

解读：

- 一次调用支持多处修改，并特意说明“**按原文件匹配，不是逐个累加**”，防止模型以为第二处修改要基于第一处修改后的内容。
- 同一条规则（唯一匹配、不重叠、相邻合并）在**参数说明、工具描述、系统提示词**三处重复。说明这是模型的高频错误，值得多花 token 反复强调。

### OpenCode：edit 工具

- 来源：OpenCode（MIT），commit `27ff789`，`packages/opencode/src/tool/edit.ts`、`edit.txt`

参数：

```ts
filePath:   "The absolute path to the file to modify"
oldString:  "The text to replace"
newString:  "The text to replace it with (must be different from oldString)"
replaceAll: "Replace all occurrences of oldString (default false)"   // 可选
```

描述（`edit.txt` 摘录）：

```text
Performs exact string replacements in files.

Usage:
- You must use your `Read` tool at least once in the conversation before editing. This tool will error if you attempt an edit without reading the file.
- When editing text from Read tool output, ensure you preserve the exact indentation (tabs/spaces) as it appears AFTER the line number prefix. The line number prefix format is: line number + colon + space (e.g., `1: `). Everything after that space is the actual file content to match. Never include any part of the line number prefix in the oldString or newString.
- ALWAYS prefer editing existing files in the codebase. NEVER write new files unless explicitly required.
- Only use emojis if the user explicitly requests it. Avoid adding emojis to files unless asked.
- The edit will FAIL if `oldString` is not found in the file with an error "oldString not found in content".
- The edit will FAIL if `oldString` is found multiple times in the file with an error "Found multiple matches for oldString. Provide more surrounding lines in oldString to identify the correct match." Either provide a larger string with more surrounding context to make it unique or use `replaceAll` to change every instance of `oldString`.
- Use `replaceAll` for replacing and renaming strings across the file. This parameter is useful if you want to rename a variable for instance.
```

解读：

- **前置条件 + 程序强制**：编辑前必须先读文件，否则报错。描述告知规则，程序兜底。
- **预防具体的坑**：Read 输出带 `1: ` 行号前缀，模型容易把它复制进 `oldString`，描述专门讲清前缀格式。
- **把报错原文写进描述**：模型提前知道会遇到哪些错误，以及该怎么处理。
- **夹带行为规范**：优先改现有文件、不乱加 emoji。这些不是工具说明，而是借工具描述约束写作风格。

### OpenCode：bash 工具

- 来源：同上，`packages/opencode/src/tool/shell/prompt.ts`、`shell.txt`

参数比 pi 多一个 `workdir`：

```ts
command: "The command to execute"
timeout: "Optional timeout in milliseconds"
workdir: "The working directory to run the command in. Defaults to the current directory. Use this instead of 'cd' commands."
```

描述是按运行环境**动态生成的长模板**：`prompt.ts` 会根据 bash、PowerShell 5.1、PowerShell 7、cmd 生成不同版本。主要内容：

| 部分 | 内容 |
|---|---|
| 环境声明 | 填入操作系统、shell 类型、可用的临时目录 |
| 定位 | 只用于 git、npm、docker 等终端操作，文件读写搜索请用专门工具 |
| 执行前步骤 | 新建文件或目录前先确认父目录存在；含空格的路径必须加引号，附正误示例 |
| 输出截断 | 超限时完整输出存为文件，之后用 Read 分段读或 Grep 搜索；不要自己用 head/tail 截断 |
| 工具替代表 | 找文件用 Glob、搜内容用 Grep、读用 Read、改用 Edit、写用 Write，不要用 find、grep、cat、sed、echo |
| 多条命令 | 无依赖就并行调用；有依赖用 `&&`（PowerShell 5.1 不支持，改用 `cmd1; if ($?) { cmd2 }`） |
| 不要 cd | 用 `workdir` 参数代替 `cd xxx && 命令`，附 good / bad 示例 |
| Git 规范 | 用户明确要求才 commit / push / 建 PR；提交前看 status、diff、log；不改 git 配置、不跳过 hook、不 force push |

### 对比

| | pi | OpenCode |
|---|---|---|
| 长度 | bash 约 300 字符，edit 约 400 字符 | edit 约 1.4KB；bash 为动态长模板 |
| 内容 | 能力、返回、限制，加最关键的一两条规则 | 另加使用流程、反例、报错原文、替代工具、行为规范 |
| 规则位置 | 分散到参数说明、描述、系统提示词 | 主要集中在描述 |
| 环境适配 | 只替换 shell 名称 | 按 OS 和 shell 生成不同说明 |
| 思路 | 少写，相信模型 | 把坑提前写清楚 |

两种风格都是生产级做法。生产中的通用工具描述看起来简单，原因是：模型对这类工具很熟悉；大量信息由 Schema、系统提示词和程序承担；而且有产品刻意选择极简路线。

## 模板与清单

### 通用工具描述模板

```text
名称：<动词_对象>
描述：<一句话定位：做什么、在哪执行>。
      <本产品特有的规则，一到两条>。
      <输出限制：截断规则，截断后如何获取完整内容>。
      <边界：什么情况请改用哪个工具>。（可选）
      <常见报错及应对>。（可选）
参数：
  <name>  <只对有特殊规则的参数写说明>
```

### 业务工具描述模板

```text
名称：<动词_对象>
描述：<做什么>，<只读 / 会修改什么 / 会通知谁 / 会产生费用>。

      适用：<典型场景，一到两个>。
      不适用：<相似场景及应改用的工具>。

      返回：<结构、字段、排序、分页、最大条数>。

      注意：<业务约束，以及超出时怎么办>。
参数：
  <name>  <含义>，<格式>，例如 <示例>。<不是什么>。<默认值 / 不传时的行为>。
Schema：能用 enum / minimum / maximum / default / required 表达的，一律用 Schema 表达。
程序：危险操作接审批；报错信息写明下一步怎么做；返回结果只留必要字段。
```

### 检查清单

| 问题 | 通用工具 | 业务工具 |
|---|---|---|
| 名字能看出动作和对象吗？ | ✓ | ✓ |
| 写了模型容易犯的错吗？ | ✓ 重点 | ✓ |
| 和相似工具划清边界了吗？ | ✓ 重点 | ✓ |
| 输出太长时会怎样？ | ✓ 重点 | ✓ |
| 每个参数都有格式和示例吗？ | 只写特殊的 | ✓ 重点 |
| 领域术语解释了吗？ | — | ✓ 重点 |
| 副作用写在显眼位置了吗？ | 有就写 | ✓ 重点 |
| 能用 Schema 约束的都约束了吗？ | ✓ | ✓ |
| 报错信息能指导下一步吗？ | ✓ | ✓ |

## 要点与常见误区

1. **描述是踩坑记录**：真实产品里最具体的规则，都来自观察模型犯错后的补充。
2. **写明报错与应对**：比只写“参数必须唯一”有效得多。
3. **划清工具边界**：工具一多，模型最容易在功能相近的工具之间选错。
4. **约束要和程序配合**：描述告知规则，程序负责兜底。
5. **长短是取舍**：模型越强，越可以往极简方向走。

常见反模式：

| 反模式 | 问题 |
|---|---|
| 描述只有一个词或一句话（业务工具） | 模型只能靠名字猜 |
| 参数类型用 `any` 或不写说明 | 模型乱传，错误到执行时才暴露 |
| 一个工具做太多事，靠 `mode` 参数切换 | 描述难写，也容易用错，不如拆开 |
| 描述写成长篇文档 | 每次请求都带上，浪费 token，重点被淹没 |
| 描述和实际行为不一致 | 比看不懂更糟，模型会很有把握地用错 |

最后一个检验方法：把描述交给一个不了解你系统的同事，他只看描述，能不能一次就正确调用？

## 关联与参考

相关知识点：

- 前置：[how-to-build-an-agent 导读](../../notes/how-to-build-an-agent.md)（工具调用的基本原理）
- 架构位置：[五层架构与组件清单](../07-architecture/five-layers.md)
- 后续：参数 Schema 设计、返回结果与报错设计（计划中，见 [02-tools](README.md)）

参考资料：

- Anthropic：[Tool use 概述](https://docs.anthropic.com/en/docs/build-with-claude/tool-use/overview)
- pi 源码：https://github.com/earendil-works/pi
- OpenCode 源码：https://github.com/anomalyco/opencode
