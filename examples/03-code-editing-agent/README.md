# 03-code-editing-agent：能改代码的最小 agent

本目录是 [如何构建一个 Agent](../../notes/how-to-build-an-agent.md) 第九节完整代码的**可运行副本**。讲解、分步代码和原文演示都在导读里，建议先读导读。

```powershell
pip install -r requirements.txt
$env:ANTHROPIC_API_KEY = "sk-ant-..."
python mini_agent.py
```

> [!WARNING]
> 没有任何权限控制，模型能读写当前目录下的所有文件。请在空的测试目录里运行。

修改代码时，请同步更新导读中的完整代码，保持两处一致。
