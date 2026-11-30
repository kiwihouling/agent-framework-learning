# 资料索引

本仓库引用过的全部外部资料汇总。各文档末尾的“关联与参考”保持不变，这里只做集中索引。没有被引用、但值得一读的资料见文末[延伸阅读](#延伸阅读)。

## 文章

| 标题 | 作者 | 日期 | 一句话说明 | 引用位置 |
|---|---|---|---|---|
| [How to Build an Agent](https://ampcode.com/notes/how-to-build-an-agent) | Thorsten Ball | 2025-04-15 | 用不到 400 行 Go 代码实现一个能读写文件的编码 agent，说明 agent 的核心就是“模型 + 循环 + 工具” | [导读](notes/how-to-build-an-agent.md) |
| [Effective context engineering for AI agents](https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents) | Anthropic | 2025-09 | 从提示词工程到上下文工程：注意力预算、即时检索与混合策略、压缩、结构化笔记、子 agent | [RAG](docs/03-context/rag.md) |
| [Seeing like an agent: how we design tools in Claude Code](https://claude.dev/blog/seeing-like-an-agent/) | Thariq Shihipar | 2026-04-10 | Claude Code 的工具设计复盘：从 RAG 改为 grep、渐进式披露、从 Todo 到 Task | [RAG](docs/03-context/rag.md) |
| [Harness Engineering 101 第 15 章：RAG Was a Harness Pattern All Along](https://github.com/IsuruMaduranga/harness-engineering-101/blob/main/src/15-rag.md) | Isuru Maduranga | 2026-09（持续更新） | 把 RAG 还原为“决定往上下文里放什么”：push（harness 预先猜）与 pull（模型边推理边取），各种变体只是检索方式的调优 | [RAG](docs/03-context/rag.md) |
| [Introducing Contextual Retrieval](https://www.anthropic.com/news/contextual-retrieval) | Anthropic | 2024-09 | 建索引前给每个分块补一句背景说明，配合 BM25 和重排序，检索失败率降低 67% | [RAG](docs/03-context/rag.md) |

## 论文

| 标题 | 作者 | 日期 | 一句话说明 | 引用位置 |
|---|---|---|---|---|
| [Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks](https://arxiv.org/abs/2005.11401) | Lewis et al. | 2020-05 | RAG 这个名称的出处：检索器与生成模型（BART）联合训练，用于知识密集型任务 | [RAG](docs/03-context/rag.md) |
| [Cognitive Architectures for Language Agents（CoALA）](https://arxiv.org/abs/2309.02427) | Sumers et al. | 2023-09 | 用认知科学整理 agent 的模块：模块化记忆（工作记忆 + 情景 / 语义 / 程序长期记忆）、结构化动作空间 | [五层架构](docs/07-architecture/five-layers.md) |
| [MemGPT: Towards LLMs as Operating Systems](https://arxiv.org/abs/2310.08560) | Packer et al. | 2023-10 | 借用操作系统分层内存的思路管理上下文，超出窗口的内容放到外部存储（archival memory）按需调入 | [五层架构](docs/07-architecture/five-layers.md) |
| [Efficient and robust approximate nearest neighbor search using Hierarchical Navigable Small World graphs](https://arxiv.org/abs/1603.09320) | Malkov & Yashunin | 2016-03 | HNSW 原论文：分层图、贪心搜索、启发式选邻居 | [向量库](docs/03-context/vector-db.md) |
| [Lost in the Middle: How Language Models Use Long Contexts](https://arxiv.org/abs/2307.03172) | Liu et al. | 2023-07 | 关键信息放在长上下文中间时，模型利用效果最差；放在开头或结尾最好 | [RAG](docs/03-context/rag.md) |
| [Self-RAG: Learning to Retrieve, Generate, and Critique through Self-Reflection](https://arxiv.org/abs/2310.11511) | Asai et al. | 2023-10 | 让模型自己判断是否需要检索、检索结果是否可靠、回答是否有依据 | [RAG](docs/03-context/rag.md) |
| [Corrective Retrieval Augmented Generation（CRAG）](https://arxiv.org/abs/2401.15884) | Yan et al. | 2024-01 | 先评估检索质量，质量差时改写查询或转向网页搜索 | [RAG](docs/03-context/rag.md) |

## 官方文档

| 标题 | 一句话说明 | 引用位置 |
|---|---|---|
| [Anthropic：Tool use 概述](https://docs.anthropic.com/en/docs/build-with-claude/tool-use/overview) | 工具定义格式、tool_use / tool_result 的请求与返回流程 | [工具描述写法指南](docs/02-tools/tool-description-guide.md)、[how-to-build-an-agent 导读](notes/how-to-build-an-agent.md) |
| [Model Context Protocol](https://modelcontextprotocol.io) | 接入外部工具和数据源的开放协议 | [五层架构](docs/07-architecture/five-layers.md)（C3.2） |
| [Agent Skills 规范](https://agentskills.io/specification) | Skill 的目录结构与 `SKILL.md` 格式 | [五层架构](docs/07-architecture/five-layers.md)（C2.4） |

## 开源产品

| 名称 | 许可证 | 一句话说明 | 引用位置 |
|---|---|---|---|
| [pi](https://github.com/earendil-works/pi) | MIT | 终端编码 agent，本仓库的主要对照对象 | [五层架构](docs/07-architecture/five-layers.md)、[案例](case-studies/pi/README.md) |
| [OpenCode](https://github.com/anomalyco/opencode) | MIT | 开源终端编码 agent | [工具描述写法指南](docs/02-tools/tool-description-guide.md)、[案例](case-studies/opencode/README.md) |
| [pi-hermes-memory](https://github.com/chandra447/pi-hermes-memory) | MIT | pi 的跨会话记忆扩展，用 SQLite FTS5 + BM25 检索，不用向量 | [RAG](docs/03-context/rag.md) |
| [context-mode](https://github.com/mksglu/context-mode) | Elastic-2.0 | 把工具大输出存进本地索引按需检索，两路关键词检索 + RRF 融合 | [RAG](docs/03-context/rag.md) |
| [hnswlib](https://github.com/nmslib/hnswlib) | Apache-2.0 | HNSW 的参考实现（C++ / Python） | [向量库](docs/03-context/vector-db.md) |
| [pgvector](https://github.com/pgvector/pgvector) | PostgreSQL License | PostgreSQL 的向量扩展，支持 HNSW 和 IVFFlat | [向量库](docs/03-context/vector-db.md) |
| [FAISS](https://github.com/facebookresearch/faiss) | MIT | Meta 的向量索引库，实现了几乎所有索引类型 | [向量库](docs/03-context/vector-db.md) |
| [ann-benchmarks](https://ann-benchmarks.com) | — | 向量索引算法的公开基准：召回率与 QPS 曲线 | [向量库](docs/03-context/vector-db.md) |
| [VectorDBBench](https://github.com/zilliztech/VectorDBBench) | MIT | 向量数据库产品的公开基准 | [向量库](docs/03-context/vector-db.md) |
| [NirDiamant/RAG_Techniques](https://github.com/NirDiamant/RAG_Techniques) | 见仓库 | 各类 RAG 技巧的 Notebook 合集，适合入门 | [RAG](docs/03-context/rag.md) |
| [Ragas](https://github.com/explodinggradients/ragas) | Apache-2.0 | RAG 效果评估工具：忠实度、相关性、上下文精确率与召回率 | [RAG](docs/03-context/rag.md) |

## 延伸阅读

没有被本仓库文档引用、但值得一读的资料，按领域分类。

### 软件架构

| 标题 | 作者 | 一句话说明 | 推荐理由 |
|---|---|---|---|
| [The Architecture of Open Source Applications](https://aosabook.org/en/) | Amy Brown、Greg Wilson 主编 | 几十个开源项目（Bash、LLVM、Mercurial、HDFS 等）的作者亲自讲软件的结构和设计取舍。含 AOSA 两卷、*The Performance of Open Source Applications*、*500 Lines or Less*，可免费在线阅读（CC BY 3.0） | 像建筑师看名作一样读好程序；出自原作者之手，讲的是为什么这样设计，而不只是怎么用 |

### UI 设计

（待补充）

### 操作系统

（待补充）
