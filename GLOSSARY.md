# 术语表

| 术语 | 含义 | 详见 |
|---|---|---|
| Agent | 能调用工具、在循环中自主完成任务的大模型应用 | [五层架构](docs/07-architecture/five-layers.md) |
| Harness | 模型之外、把模型变成 agent 的全部工程：循环、工具、上下文、权限、交互 | 同上 |
| Core | 狭义指 harness 中最小的运行时（C1）；广义有时指模型本身 | 同上 |
| Agent loop / 主循环 | 调模型 → 执行工具 → 回传结果 → 再调模型，直到不再调用工具 | C1.1 |
| Turn | 一次模型回复及其工具执行 | C1.1 |
| tool_use / tool_result | 模型发起的工具调用请求 / 程序回传的执行结果，二者通过 id 对应 | C1.3 |
| System prompt | 每次请求都带的系统级指令 | C2.1 |
| 上下文文件 | AGENTS.md、CLAUDE.md 等项目说明，每次请求全文加载 | C2.3 |
| Skill | 按需加载的操作手册：平时只放索引，用到时读全文 | C2.4 |
| RAG | 检索增强生成：先检索相关资料放进上下文，再让模型依据资料回答 | [rag.md](docs/03-context/rag.md) |
| Agentic RAG | 拉取式检索：把检索做成工具，由 agent 在推理中自己决定查什么、查几轮；也叫 agentic search | 同上 |
| 记忆 | agent 自己积累、跨会话保留的信息，分短期、静态长期、动态长期三层 | [memory.md](docs/03-context/memory.md) |
| 向量库 | 存储向量并按相似度查找最近的 K 条的数据库 | [vector-db.md](docs/03-context/vector-db.md) |
| ANN | 近似最近邻搜索：牺牲少量准确率换取大幅提速，IVF、HNSW 都属于此类 | 同上 |
| HNSW | 分层可导航小世界图，目前最常用的向量索引 | 同上 |
| Compaction | 上下文快满时把旧对话压缩成摘要 | C2.7 |
| Prompt caching | 厂商缓存请求中不变的前缀，降低成本和延迟 | C2.8 |
| MCP | Model Context Protocol，接入外部工具和数据源的标准协议 | C3.2 |
| Subagent | 拥有独立上下文的子 agent，只把结果带回主对话 | C3.3 |
| Hook | 在流程固定节点运行的自定义逻辑，可拦截或改写 | C4.4 |
| Plan mode | 只读模式：先出方案，人批准后再动手 | C4.5 |
| Steering | 执行中途插入消息调整方向 | C5.3 |
