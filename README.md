# Agent 框架学习

系统梳理编码 agent（coding agent）的原理、架构与工程实践，并对照 [pi](https://github.com/earendil-works/pi)、[OpenCode](https://github.com/anomalyco/opencode) 等开源产品的真实实现。

核心视角：

> **Agent = 模型 + Harness**
>
> 模型负责推理与决策；harness 负责其余一切：主循环、工具、上下文、权限、交互。

## 目录

| 目录                               | 内容                                                        |
| -------------------------------- | --------------------------------------------------------- |
| [`docs/`](docs/)                 | 知识点文档，按架构层编号，写法见 [`docs/_template.md`](docs/_template.md) |
| [`case-studies/`](case-studies/) | 开源产品源码拆解                                                  |
| [`examples/`](examples/)         | 可运行示例，由浅到深                                                |
| [`notes/`](notes/)               | 文章、论文、视频的阅读导读                                             |
| [`side-notes/`](side-notes/)     | 其他日常思考及相关文档                                                 |
| [`site/`](site/)                 | 生成的网页产物                                                   |
| [`GLOSSARY.md`](GLOSSARY.md)     | 术语表                                                       |
| [`references.md`](references.md) | 资料索引                                                      |
| [`WRITING.md`](WRITING.md)       | 写作规范：禁止项、表达标准、标题与结构、术语处理、文体约定、改稿规则 |

## 学习路线

| 顺序 | 章节 | 对应架构层 | 已完成 |
|---|---|---|---|
| 0 | [docs/00-overview](docs/00-overview/) 总览 | — | |
| 1 | [docs/01-agent-loop](docs/01-agent-loop/) 主循环 | C1 运行核心 | 导读：[how-to-build-an-agent](notes/how-to-build-an-agent.md) |
| 2 | [docs/02-tools](docs/02-tools/) 工具设计 | C3 基础 | [工具描述写法指南](docs/02-tools/tool-description-guide.md) |
| 3 | [docs/03-context](docs/03-context/) 上下文工程 | C2 | [RAG 检索增强生成](docs/03-context/rag.md)、[向量库与向量索引](docs/03-context/vector-db.md)、[记忆](docs/03-context/memory.md) |
| 4 | [docs/04-control](docs/04-control/) 控制与安全 | C4 | |
| 5 | [docs/05-extension](docs/05-extension/) 能力扩展 | C3 | |
| 6 | [docs/06-interaction](docs/06-interaction/) 交互与会话 | C5 | |
| 7 | [docs/07-architecture](docs/07-architecture/) 全局架构 | 全部 | [五层架构与组件清单](docs/07-architecture/five-layers.md) |

入门建议：先读导读并跑通 [examples/03-code-editing-agent](examples/03-code-editing-agent/)，再看五层架构建立全局图，之后按章节深入。

## 写作约定

- 知识点文档统一使用 [`docs/_template.md`](docs/_template.md)：必选段落保证基本信息完整，可选段落按主题取用。
- 所有文档（包括 notes/ 导读）的“关联与参考”都放在全文最后。
- 组件编号（如 `C2.4`）以 [five-layers.md](docs/07-architecture/five-layers.md) 为准，各文档用编号互相引用。
- 引用开源代码注明仓库、文件路径、版本和许可证；引用文章只写转述和短引用，附原文链接。

## 许可证

| 内容 | 许可证 | 文件 |
|---|---|---|
| 文档：`docs/`、`notes/`、`case-studies/` 等除代码外的全部内容 | [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/deed.zh-hans)：可自由分享和改编，须署名，不得用于商业目的 | [LICENSE](LICENSE) |
| 代码：`examples/` 下的全部内容，以及文档中的代码片段 | MIT | [examples/LICENSE](examples/LICENSE) |

Copyright (c) 2026 kiwihouling。

文中摘录的第三方内容（pi、OpenCode 源码片段，How to Build an Agent 原文的短引用）版权归原作者所有，按各自许可证使用，不适用上述许可。
