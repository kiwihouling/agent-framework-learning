---
title: 五层架构与组件清单
layer: C1, C2, C3, C4, C5
components: [全部]
status: draft
updated: 2026-07-15
---

# 五层架构与组件清单

> 一句话定义：把编码 agent 中模型之外的部分（harness）按职责分为五层、共 30 个组件，作为本仓库所有知识点互相引用的统一坐标。

## 定义与定位

**Agent = 模型 + Harness**。模型只负责“输入文字、输出文字”；读文件、跑命令、决定喂给模型什么上下文、什么时候停、出错怎么办、什么操作需要人确认，全部由 harness 负责。同一个模型放进不同的 harness，表现可能相差很大。

“Core”有两种常见含义：

| 语境 | Core | Harness |
|---|---|---|
| 模型 vs 外壳 | 模型本身 | 模型之外的一切 |
| Harness 内部分层 | 最小运行时：主循环、模型调用、工具调度、消息历史 | Core 之上的上下文、扩展、控制、交互 |

本仓库采用第二种：**Core 指 C1 运行核心层**。

本文是全局视角的总纲。组件编号（如 `C2.4`）在各知识点文档中通用。

## 核心内容

### 五层总览

| 层 | 名称 | 回答的问题 |
|---|---|---|
| C5 | 交互与会话 | 人怎么参与 |
| C4 | 控制与安全 | 什么能做、什么不能做 |
| C3 | 能力扩展 | 模型能做什么 |
| C2 | 上下文工程 | 模型能看到什么 |
| C1 | 运行核心 Core | 怎么跑起来 |

```mermaid
flowchart TB
    U([用户]) <--> C5
    subgraph H[Harness]
        C5[C5 交互与会话<br/>界面 · 会话 · 中断 · 状态]
        C4[C4 控制与安全<br/>权限 · 审批 · 沙箱 · Hooks · Plan mode · 信任]
        C3[C3 能力扩展<br/>内置工具 · MCP · 子 agent · 扩展]
        C2[C2 上下文工程<br/>系统提示 · 上下文文件 · Skills · 记忆 · 压缩 · 缓存]
        C1[C1 运行核心<br/>主循环 · 模型调用 · 工具调度 · 历史 · 流式 · 错误恢复]
        C5 --- C4 --- C3 --- C2 --- C1
    end
    C1 <-->|请求 / 流式响应| M[(模型 API)]
    C3 <-->|读写 / 执行| E[(文件系统 · 命令 · 外部服务)]
```

### 组件清单

### C1 运行核心 Core：怎么跑起来

| 编号 | 组件 | 作用 | pi 中的实现 |
|---|---|---|---|
| C1.1 | 主循环 | 调用模型 → 有工具调用就执行并回传 → 再调用，直到模型不再调用工具。是 harness 的心脏。 | 一次模型响应加其工具执行算一个 turn；工具结果或排队消息需要继续时，自动开始下一个 turn，否则本次运行结束。 |
| C1.2 | 模型调用 | 组装请求、流式接收响应；失败重试、限流退避；对接多个厂商和模型。 | 通过所选 provider 发送请求；`models.json` 可配置兼容端点；可随时切换模型。 |
| C1.3 | 工具调度 | 解析模型的工具调用、校验参数、执行、把结果包装成 tool_result 写回历史。 | 内置 read、bash、edit、write 等工具；扩展可通过 `registerTool` 注册新工具。 |
| C1.4 | 消息历史 | 保存用户消息、模型回复、工具调用与结果，是模型唯一的“工作记忆”。 | 会话以树形结构存储，当前分支提供下一次请求的历史；分支切换不会删除其他分支。 |
| C1.5 | 流式输出 | 边生成边显示，降低等待感，也让用户能及早发现方向不对。 | 交互模式把会话和 agent 事件实时渲染到终端。 |
| C1.6 | 错误恢复 | API 失败重试、回复被截断时续写、工具出错时把错误回传给模型而不是崩溃。 | 工具错误作为结果回传，模型可自行调整；provider 层负责请求重试。 |

### C2 上下文工程：模型能看到什么

| 编号 | 组件 | 作用 | pi 中的实现 |
|---|---|---|---|
| C2.1 | System prompt | 定义角色、行为规范、工具使用原则、输出风格。 | 内置基础指令；`SYSTEM.md` 可整体替换，`APPEND_SYSTEM.md` 追加；扩展也能注入指令。 |
| C2.2 | 环境信息 | 当前工作目录、操作系统、日期等运行环境描述。 | 系统提示词中包含当前工作目录等信息；会话固定记录创建时的工作目录。 |
| C2.3 | 上下文文件 | AGENTS.md、CLAUDE.md 等，写项目约定、常用命令，每次请求全文带上。 | 从 agent 目录、工作目录及其各级父目录加载；`AGENTS.override.md` 可在同目录覆盖；加载不依赖项目信任。 |
| C2.4 | Skills 技能 | 可复用的操作手册。平时只放索引，需要时再加载全文，节省上下文。 | 启动时扫描技能目录，把每个技能的 name、description、路径写入系统提示词；任务匹配时模型读取 `SKILL.md`；也可用 `/skill:名字` 强制加载。 |
| C2.5 | 记忆 | 跨会话记住用户偏好、项目事实、踩过的坑。分短期、静态长期、动态长期三层（见下方说明）。 | pi 本体不内置跨会话记忆；本机由 pi-hermes-memory 扩展提供 `memory_search`、`memory_add`、`session_search`，策略是按需检索，只有常驻规则直接注入系统提示词。 |
| C2.6 | 上下文组装与裁剪 | 每轮决定放进什么：历史如何取舍、工具输出太长时如何裁剪。 | 扩展可通过 `context` 事件在发送前改写消息；MCP 文本结果超过 20 KB 时截掉中间部分；本机 context-mode 扩展把大输出存入索引，只返回要点。 |
| C2.7 | Compaction 压缩 | 上下文快满时，把旧对话压缩成摘要，让长任务能持续下去。 | 上下文超过“窗口 − 预留量（默认 16384 token）”时自动触发，也可手动 `/compact`；保留最近约 20k token 原文；摘要条目替换旧消息，原条目仍留在会话树中。 |
| C2.8 | Prompt caching | 缓存请求中不变的前缀，降低成本和延迟。要求固定内容靠前、追加内容靠后。 | 常规请求利用缓存；生成压缩摘要这类一次性请求不写缓存。 |
| C2.9 | 提示词模板 | 把常用指令做成斜杠命令，输入时展开成完整提示词。 | `prompts/` 目录下的模板作为斜杠命令出现，在成为用户消息前展开。 |

### C3 能力扩展：模型能做什么

| 编号 | 组件 | 作用 | pi 中的实现 |
|---|---|---|---|
| C3.1 | 内置工具 | 读、写、编辑、搜索、执行命令等基础能力。 | read、bash、edit、write，以及 grep、find、ls 等。 |
| C3.2 | MCP 外部工具 | 通过标准协议接入第三方工具和数据源。 | 支持 stdio 和 HTTP 两种连接；`pi mcp add` 添加；`mcp.json` 分全局和项目两级；本机通过 mcp 网关调用 chrome-devtools。 |
| C3.3 | Subagents 子 agent | 把子任务交给拥有独立上下文的 agent，只把结果带回主对话。 | 本机由 pi-subagents 扩展提供：单个委派、并行、脚本化工作流，支持异步运行。 |
| C3.4 | 扩展与插件包 | 在不改核心的情况下，增加工具、命令、事件处理和界面。 | extensions 可注册工具和命令、监听事件、弹出交互界面；packages 在 `settings.json` 中声明。 |

### C4 控制与安全：什么能做、什么不能做

| 编号 | 组件 | 作用 | pi 中的实现 |
|---|---|---|---|
| C4.1 | 权限规则 | 规定哪些工具自动放行、哪些需要确认、哪些禁止。 | 默认不对每次工具调用做审批，官方建议靠运行环境隔离保证安全；需要时由扩展在 `tool_call` 事件中拦截。 |
| C4.2 | 人工审批 | 危险操作执行前弹窗，展示将要执行的命令或修改，由人决定。 | 扩展可调用 `ctx.ui.confirm` 弹出确认，拒绝时返回 `block` 和原因。 |
| C4.3 | 沙箱与隔离 | 限制文件、网络、进程的访问范围，是真正的安全边界。 | 推荐整体运行在容器、虚拟机或沙箱中；工作目录本身不构成访问限制。 |
| C4.4 | Hooks 钩子 | 在流程的固定节点运行自定义逻辑，可拦截、改写或补充。 | 以扩展事件形式提供，如 `session_start`、`input`、`before_agent_start`、`context`、`tool_call`、`tool_result`、`session_before_compact`、`session_shutdown`。 |
| C4.5 | Plan mode 计划模式 | 只读模式：先调研、提问、出方案，人批准后再动手修改。 | 本机通过扩展提供 /plan 模式，配有专用的提问和提交方案工具。 |
| C4.6 | 项目信任 | 首次进入一个项目时，决定是否加载该项目自带的配置和扩展。 | 默认询问；决定保存在 `trust.json`，可用 `/trust` 修改；未信任时不加载项目 `.pi` 下的受保护资源。 |

### C5 交互与会话：人怎么参与

| 编号 | 组件 | 作用 | pi 中的实现 |
|---|---|---|---|
| C5.1 | 入口界面 | 终端 TUI、IDE 插件、网页、非交互的命令行或 API 调用。 | 交互模式（TUI）、print 模式（`-p`）、JSON 模式、RPC 模式，以及 TypeScript SDK。 |
| C5.2 | 会话管理 | 新建、恢复、分叉、回退会话，以及命名和查看用量。 | 自动保存为 JSONL；`--continue` 继续最近会话，`--resume` / `/resume` 选择会话，`/new` 新建，`/tree` 分支内跳转，`/fork` 复制为新会话。 |
| C5.3 | 中断与转向 | 执行中途插话调整方向，或直接中止。 | 转向消息在当前模型回复结束后插入；后续消息在全部工作完成后进入；中止会停止当前运行，并把排队消息退回输入框。 |
| C5.4 | 结果展示 | 展示文件修改 diff、命令输出、工具调用过程。 | 终端中逐条渲染工具调用与结果；扩展可自定义工具的显示方式。 |
| C5.5 | 状态与用量 | 显示当前模型、token 用量、费用、后台任务等状态。 | `/session` 查看会话文件、消息数、token 用量与费用；扩展可在底栏显示状态。 |

### 记忆的三个层次（C2.5 补充）

| 层次 | 载体 | 谁来写 | 生命周期 |
|---|---|---|---|
| 短期记忆 | 上下文窗口内的对话历史（C1.4），由压缩（C2.7）管理 | 自动产生 | 当前会话 |
| 静态长期记忆 | 上下文文件（C2.3）、技能（C2.4） | 主要由人编写维护 | 长期，每次或按需加载 |
| 动态长期记忆 | 记忆库、历史会话检索（C2.5） | agent 在工作中提炼保存 | 长期，按需检索 |

### 上下文的来源：记忆、外部知识与环境观察（C2 补充）

RAG、grep、记忆库都在往上下文里放东西，容易被统称为"记忆"。本仓库按**内容由谁写、是什么**区分为三类来源，只有 agent 自己积累的那一类才归入 C2.5 记忆。

```text
上下文工程 C2（决定每一轮让模型看到什么）
├─ 指令          系统提示词（C2.1）、工具描述
├─ 记忆          agent 自己积累的（C2.5，三层见上一节）
│   ├─ 短期      当前会话历史、压缩摘要
│   ├─ 静态长期  CLAUDE.md / AGENTS.md、技能
│   └─ 动态长期  记忆库、历史会话检索
├─ 外部知识      知识库 RAG、网页搜索（只读）
└─ 环境观察      grep、读文件、跑命令（实时）

    共同手段：检索（grep、BM25、向量索引、重排序）
    对接方式：推送（harness 预先放入）/ 拉取（模型用工具按需取用）
```

| | 谁写的 | 内容 | 会不会变 | 例子 | 组件 |
|---|---|---|---|---|---|
| 记忆 | agent 自己，或人为 agent 编写 | 经历与结论：偏好、踩过的坑、做过的决定 | 不断新增、修正、遗忘 | 会话历史、CLAUDE.md、`memory_add` | C2.3、C2.4、C2.5、C2.7 |
| 外部知识 | 人或外部系统 | 已有的知识：制度、手册、网页 | 由外部维护，agent 只读 | 知识库 RAG、`web_search` | C2.6、C3.1、C3.2 |
| 环境观察 | 无人专门为 agent 编写 | 工作对象的当前状态 | 随时在变 | grep 代码库、读文件、看命令输出 | C2.6、C3.1 |

这样分的理由：

- **记忆有自己独有的问题**：记什么、新旧冲突怎么更新、过时内容怎么遗忘、零散经历怎么提炼成结论、什么不该记。只读的知识库和实时的环境基本没有这些问题。把 RAG 和 grep 也算作记忆，这些问题会被冲淡。
- **检索技术不属于哪一类**：同一个向量库既可以存记忆，也可以存知识库。grep 本质上是关键词匹配的 Flat 暴力检索，见 [向量库与向量索引](../03-context/vector-db.md)。
- **推送与拉取对三类来源都适用**：CLAUDE.md 是推送的记忆，`memory_search` 是拉取的记忆；RAG 流水线是推送的外部知识，`web_search` 是拉取的外部知识；grep 是拉取的环境观察。详见 [RAG](../03-context/rag.md) 第四节。
- **其他框架的叫法不同**：CoALA 框架（Sumers et al., 2023）把 agent 的长期记忆分为情景记忆、语义记忆、程序记忆，知识库检索相当于读取语义记忆；MemGPT（Packer et al., 2023）把超出上下文的外部存储称为 archival memory；Claude Code 官方文档把 CLAUDE.md 称作 memory。对照这些资料时，按上表"谁写的"一列归类即可。

### 运行时主循环

所有组件最终都挂在主循环上。示意代码（不对应具体产品），注释标出组件编号：

```python
# 生产环境中一次用户输入的处理流程（示意，不对应具体产品）
def handle_user_input(session, user_input):
    user_input = expand_templates(user_input)            # C2.9 展开模板、@文件引用
    if hooks.run("input", user_input).blocked:           # C4.4 输入钩子，可拦截或改写
        return
    session.append_user(user_input)

    while True:                                          # C1.1 主循环
        context = build_context(session)                 # C2.1~C2.6 组装系统提示词、上下文文件、技能索引、历史
        if context.tokens > session.window - RESERVE:
            session.compact()                            # C2.7 快满了：压缩旧对话
            context = build_context(session)

        tools = registry.visible(session.mode)           # C4.5 计划模式下只暴露只读工具
        response = call_model(context, tools)            # C1.2 带重试的模型调用
        ui.stream(response)                              # C1.5 流式显示
        session.append_assistant(response)               # C1.4 写入历史

        if not response.tool_calls:                      # 没有工具调用：本次运行结束
            break

        results = []
        for call in response.tool_calls:
            if hooks.run("tool_call", call).blocked:     # C4.4 / C4.1 钩子与权限规则
                results.append(denied(call))
                continue
            if needs_approval(call) and not ui.confirm(call):  # C4.2 人工审批
                results.append(denied(call))
                continue
            result = execute(call)                       # C1.3 执行；C3.2 MCP、C3.3 子 agent 也走这里
            result = trim_output(result)                 # C2.6 输出过长时裁剪
            results.append(result)
        session.append_tool_results(results)             # C1.4 结果写回历史

        if ui.has_steering_message():                    # C5.3 用户中途插话
            session.append_user(ui.pop_steering_message())
```

骨架只有三步：**调用模型 → 有工具调用就执行并回传 → 没有就结束**。其余组件插在这三步前后：调用前组装与压缩上下文，执行前过钩子、权限与审批，执行后裁剪输出，结束后保存会话、沉淀记忆。

## 开源实例

### pi

- 来源：pi 1.6.1 官方文档 `docs/how-pi-works.md`、`docs/sessions.md`、`docs/compaction.md`、`docs/configuration.md`、`docs/security.md`（随 npm 包安装）
- 要点（转述）：
  - **主循环**：提交的消息加入当前分支；用系统提示词、当前分支历史、可用工具和模型设置构造请求；流式接收回复后执行工具、记录结果，构成一个 turn；工具结果或排队消息需要继续时开始下一个 turn。
  - **上下文**：系统提示词由基础指令加上发现的上下文文件构成；请求同时携带工具定义和技能描述；技能全文按需加载；扩展可以注入指令或改写上下文。
  - **会话**：JSONL 文件，条目组成树，当前分支提供历史；压缩插入摘要条目，原始条目仍保留。
  - **安全**：默认不对每次工具调用做审批，安全边界依靠运行环境隔离。
- 组件对照：上表“pi 中的实现”一列。其中记忆（C2.5）、子 agent（C3.3）、计划模式（C4.5）在作者本机由扩展提供，并非 pi 内置。

### OpenCode

- 来源：OpenCode（MIT），commit `27ff789`
- 观察：仓库中同时存在 `packages/core/src/tool/` 和 `packages/opencode/src/tool/` 两套工具目录，后者还包含 `plan.ts`、`task.ts`（子任务）、`skill.ts`、`lsp.ts`、`truncate.ts` 等，与 C4.5、C3.3、C2.4、C2.6 等组件对应。
- 待补充：包之间的职责划分与依赖关系，放到 [case-studies/opencode](../../case-studies/opencode/) 中详细拆解。

## 要点与坑

1. **内核很小，外层很厚**：主循环只有三步，生产产品的复杂度几乎全在 C2–C5。
2. **上下文是最稀缺的资源**：上下文文件全文加载、技能按需加载、记忆按需检索、工具输出裁剪、子 agent 隔离、压缩，都在解决同一个问题。
3. **无状态决定了很多设计**：每次请求都要重发固定部分和全部历史，所以才需要缓存、压缩、会话树。
4. **安全分三档**：提示词约束靠模型自觉，钩子和权限靠程序，沙箱靠操作系统，可靠性依次增强。
5. **分层是视角而不是边界**：同一组件可能跨层，如压缩既属于上下文工程，也影响会话管理。编号用于定位和引用，不必纠结归属。
6. **不是所有放进上下文的东西都是记忆**：只有 agent 自己积累、会更新和遗忘的才是记忆（C2.5）；知识库 RAG 是外部知识，grep 代码库是环境观察。

## 关联与参考

相关知识点：

- 入门：[how-to-build-an-agent 导读](../../notes/how-to-build-an-agent.md)（一个最小 harness）
- 工具设计：[工具描述写法指南](../02-tools/tool-description-guide.md)
- 上下文来源与检索：[RAG 检索增强生成](../03-context/rag.md)、[向量库与向量索引](../03-context/vector-db.md)
- 后续：用户旅程（计划中）、各层章节 [01](../01-agent-loop/) – [06](../06-interaction/)

参考资料：

- pi：https://github.com/earendil-works/pi
- OpenCode：https://github.com/anomalyco/opencode
- Sumers et al.，[*Cognitive Architectures for Language Agents*（CoALA）](https://arxiv.org/abs/2309.02427)（2023）：把 agent 分成模块化记忆、结构化动作空间与决策过程；长期记忆分为情景、语义、程序三类
- Packer et al.，[*MemGPT: Towards LLMs as Operating Systems*](https://arxiv.org/abs/2310.08560)（2023）：借用操作系统的分层内存管理，把超出上下文的内容放到外部存储，按需调入
