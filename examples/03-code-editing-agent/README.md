# 03-code-editing-agent：能改代码的最小 agent

一个文件、三个工具（`read_file`、`list_files`、`edit_file`）的最小编码 agent。思路来自 [How to Build an Agent 导读](../../notes/how-to-build-an-agent.md)，代码为独立编写的 Python 版。

## 运行

```powershell
pip install -r requirements.txt

$env:ANTHROPIC_API_KEY = "sk-ant-..."
# 可选：$env:AGENT_MODEL = "claude-sonnet-4-5"
# 可选：$env:ANTHROPIC_BASE_URL = "https://..."     # 使用兼容端点时
# 可选：$env:HTTPS_PROXY = "http://proxy:port"      # 需要代理时

python mini_agent.py
```

> 安全提醒：没有任何权限控制，模型能读写当前目录下的所有文件。请在空的测试目录里运行。

## 可以试试

| 指令 | 预期行为 |
|---|---|
| 这个目录里有哪些文件？ | 调用 `list_files` |
| mini_agent.py 是做什么的？简短点 | 调用 `read_file` 后总结 |
| 写一个 fizzbuzz.py，打印 1 到 100 的 FizzBuzz | `old_str` 为空调用 `edit_file`，新建文件 |
| 把 fizzbuzz.py 改成只打印到 15 | 先 `read_file`，再 `edit_file` 替换 |

## 代码结构

| 部分 | 对应组件（见 [五层架构](../../docs/07-architecture/five-layers.md)） |
|---|---|
| `Agent.run()` 主循环 | C1.1 |
| `Agent.run_inference()` | C1.2 |
| `Agent.execute_tool()` | C1.3、C1.6 |
| `conversation` 列表 | C1.4 |
| `Tool` 与三个工具 | C3.1 |

## 与原文 Go 版的差异

- 参数 Schema 直接手写字典，不用反射生成。
- `edit_file` 要求 `old_str` 恰好匹配一处，匹配多处时报错。
- `list_files` 跳过 `.git`、`node_modules`、`__pycache__`、`.venv`。

## 验证状态

已用模拟的模型响应跑通：列目录、新建文件（含自动建目录）、替换、读取不存在的文件、调用未知工具。尚未连接真实 API 测试。
