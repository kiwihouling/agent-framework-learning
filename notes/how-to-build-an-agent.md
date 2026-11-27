---
title: How to Build an Agent 导读
source: https://ampcode.com/notes/how-to-build-an-agent
author: Thorsten Ball
date: 2025-04-15
layer: C1
components: [C1.1, C1.3, C1.4, C3.1]
status: draft
updated: 2026-07-15
---

# How to Build an Agent 导读

> 一句话概括：用一个循环加三个工具（列目录、读文件、改文件），几百行代码就能做出一个能改代码的 agent；agent 本身没有什么秘密。

本文是导读，用自己的话转述原文的思路和推进过程，**不是翻译**。原文用 Go 编写；本仓库按同样步骤独立编写了 Python 版，完整代码见 [examples/03-code-editing-agent](../examples/03-code-editing-agent/)。建议对照 [原文](https://ampcode.com/notes/how-to-build-an-agent) 阅读。

## 定义与定位

**原文的核心观点**：agent 就是“一个大模型、一个循环、足够的 token”。产品让人觉得好用，靠的是大量工程打磨，而不是什么独门技术。

**作者对 agent 的定义**：一个能使用工具的大模型，工具让它能改动上下文窗口之外的东西。

**在架构中的位置**：原文实现的正好是 [五层架构](../docs/07-architecture/five-layers.md) 中最小的 C1 运行核心，加上三个 C3.1 内置工具。读完这篇，就有了理解其余各层的基础。

## 核心内容

原文从零开始，分六步推进，每一步都能单独运行。

### 第一步：实现终端对话循环

先做一个只会聊天的程序：读用户输入 → 加入对话历史 → 调用模型 → 把回复也加入历史 → 打印 → 回到开头。作者称这个循环为程序的“心跳”。

演示中，作者先自我介绍，下一句再让模型拿他的名字开玩笑，模型记得名字。原因是每轮都把**完整历史**发了过去，服务端是无状态的，维护历史是客户端的责任（C1.4）。

### 第二步：理解工具调用的原理

不改任何代码，在对话里和模型约定：问天气时你就回复 `get_weather(地名)`。模型照做之后，作者手动把天气结果告诉它，模型据此给出完整回答。

由此总结出工具调用只有两件事：

1. 告诉模型有哪些工具可用；
2. 模型想用工具时会告诉你，你去执行，再把结果发回去。

各大模型 API 都内置了“随请求发送工具定义”的机制，不需要自己在提示词里写约定。

### 第三步：定义工具结构与 read_file

每个工具由四部分组成：**名字、说明、输入 Schema、执行函数**。说明要写清做什么、什么时候用、什么时候别用。工具定义随请求发给模型，底层仍然是一段文字。

加上 `read_file` 后问模型某个文件里有什么，模型表示要去读，然后就没下文了。因为程序还没处理模型的工具调用请求：模型在“眨眼”，程序没在听。

### 第四步：在主循环中执行工具调用

改造主循环：模型回复中出现 `tool_use` 时，按名字找到工具、执行、把结果作为 `tool_result` 发回，**不等用户输入**，立即再次请求模型；直到回复中不再有工具调用。

```python
read_user_input = True
while True:
    if read_user_input:
        user_input = self.get_user_message()
        if user_input is None:
            break
        conversation.append({"role": "user", "content": user_input})

    message = self.run_inference(conversation)          # 带上历史和工具定义
    conversation.append({"role": "assistant", "content": message.content})

    tool_results = [self.execute_tool(b.id, b.name, b.input)
                    for b in message.content if b.type == "tool_use"]
    if not tool_results:          # 模型说完了，回去等用户
        read_user_input = True
        continue
    read_user_input = False       # 把工具结果发回去，立刻再问模型
    conversation.append({"role": "user", "content": tool_results})
```

演示中，让模型解开某个文件里的谜语，它**自己决定**调用 `read_file` 读文件，再给出答案。程序里从没告诉它“用户提到文件时就去读”，它是根据工具说明自己想到的。

### 第五步：实现 list_files

返回目录下的文件列表，目录名以 `/` 结尾。作者指出返回格式没有标准答案，选哪种取决于模型最容易理解哪种、占多少 token，只能靠实验。

演示中，模型学会了**组合工具**：问“项目里的 Go 文件都是做什么的”，它先列目录，再逐个读文件；问 Go 版本，它先列目录，判断版本写在 `go.mod` 里，再去读。

### 第六步：实现 edit_file

用**字符串替换**改文件：把 `old_str` 换成 `new_str`；文件不存在且 `old_str` 为空时新建文件。作者提到，所用模型很擅长这种方式，这也是靠实验得出的。

三个演示：

1. **新建文件**：让模型写一个可以用 Node 运行的 FizzBuzz 脚本，它先确认文件不存在，再一次性写入，运行结果正确。
2. **修改文件**：让它改成只打印到 15，它先读文件，修改调用参数，又**主动**同步修改了顶部注释。
3. **生成脚本**：让它写一个解码 ROT13 字符串的脚本，一次写成，运行后输出了祝贺语。

### 结论

作者认为，读者一直在等的“实际上要难得多”的转折并不存在。接入编辑器、调教系统提示词、更好的界面、多 agent 等，都需要大量工程投入，但不需要天才的灵感。

## 开源实例

原文本身就是一个最小实例。把它和生产产品对照，能看出生产产品在同一个循环外面加了什么：

| 原文实现 | pi 中的对应 | 差异 |
|---|---|---|
| 两层循环 + `read_user_input` 开关 | 一次模型回复加工具执行算一个 turn，需要时自动开始下一个 turn | pi 还支持转向消息、追加消息和中止（C5.3） |
| 对话历史是内存中的列表 | 会话树，保存为 JSONL 文件 | 可以恢复、分叉、回退（C5.2） |
| 三个工具 | read、bash、edit、write、grep、find、ls 等，可通过扩展增加 | 工具输出有截断规则（C2.6） |
| `edit_file` 单处替换 | `edit` 支持一次提交多处替换，每处按原文件匹配 | 规则在描述中反复强调，见 [工具描述指南](../docs/02-tools/tool-description-guide.md) |
| 没有系统提示词 | 基础指令 + 上下文文件 + 技能索引 | C2 上下文工程 |
| 没有权限控制 | 默认也不逐个审批，靠环境隔离；可用扩展拦截 | C4 控制与安全 |

## 要点与坑

1. **agent 的本质是循环**：外层等人，内层等工具，循环何时结束由模型决定。
2. **工具说明就是提示词**：程序里没有任何“先列目录再读文件”的流程，模型根据说明自己组合工具。
3. **API 无状态**：所谓对话，就是客户端维护的消息列表，每次全量发送。
4. **很多设计靠实验**：返回格式、编辑方式，都要看模型实际用得好不好。
5. **最小实现没有安全措施**：模型能读写当前目录下的所有文件，请在空的测试目录里运行。

## 关联与参考

相关知识点：

- 代码：[examples/03-code-editing-agent](../examples/03-code-editing-agent/)
- 全局架构：[五层架构与组件清单](../docs/07-architecture/five-layers.md)
- 工具设计：[工具描述写法指南](../docs/02-tools/tool-description-guide.md)

参考资料：

- 原文：Thorsten Ball，[How to Build an Agent](https://ampcode.com/notes/how-to-build-an-agent)，2025-04-15
- Anthropic：[Tool use 概述](https://docs.anthropic.com/en/docs/build-with-claude/tool-use/overview)
