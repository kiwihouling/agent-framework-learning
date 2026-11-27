---
title: 如何构建一个 Agent：导读与 Python 实现
source: https://ampcode.com/notes/how-to-build-an-agent
author: Thorsten Ball
date: 2025-04-15
layer: C1
components:
  - C1.1
  - C1.2
  - C1.4
  - C3.1
status: draft
updated: 2026-07-15
---

# 如何构建一个 Agent

> Thorsten Ball《How to Build an Agent》中文导读与 Python 实现

> [!TIP]
> **说明**：本文按原文的推进顺序，用中文转述作者的讲解和演示过程，省略了部分寒暄和玩笑；演示部分概括了每次对话中模型做了什么、得到了什么结果。原文代码为 Go，本文代码为按同样步骤独立编写的 Python 版。
>
> **原文**：[https://ampcode.com/notes/how-to-build-an-agent](https://ampcode.com/notes/how-to-build-an-agent)（Thorsten Ball，2025-04-15）

## 目录

- [一、背景：Agent 的基本构成](#一背景agent-的基本构成)
- [二、第一步：实现终端对话循环](#二第一步实现终端对话循环)
- [三、第二步：工具调用的原理](#三第二步工具调用的原理)
- [四、第三步：定义工具结构与 read_file](#四第三步定义工具结构与-read_file)
- [五、第四步：在主循环中执行工具调用](#五第四步在主循环中执行工具调用)
- [六、第五步：实现 list_files 工具](#六第五步实现-list_files-工具)
- [七、第六步：实现 edit_file 工具](#七第六步实现-edit_file-工具)
- [八、架构：从 Demo 到生产环境](#八架构从-demo-到生产环境)
- [九、完整代码与运行](#九完整代码与运行)
- [十、与 Go 原版的对应关系](#十与-go-原版的对应关系)
- [原文结论](#原文结论)

## 一、背景：Agent 的基本构成

作者开门见山：做一个能完整改代码的 agent，**并不难**。

看 agent 读文件、跑命令、遇到报错自己绕过去、换个策略重试，很容易以为背后有什么独门秘诀。作者说没有：

> It's an LLM, a loop, and enough tokens.

一个大模型、一个循环、足够的 token，就是全部。Amp 这类产品让人上瘾的那部分体验，靠的是大量踏实的工程打磨（原文叫 elbow grease），而不是什么天才设计。

作者要带读者从零开始，用**不到 400 行代码**（其中大部分还是样板代码）做出一个让人惊呼的 agent。他特别强调要**亲手敲一遍**：只有自己在终端里跑起来，才能真切感受到代码量少得多么离谱。

原文用 Go，需要准备 Go 环境和一个 Anthropic API Key。本文改用 Python，准备工作如下：

**准备工作**

```powershell
# 新建项目目录
mkdir code-editing-agent
cd code-editing-agent

# 安装官方 SDK
pip install anthropic

# 设置密钥（PowerShell 写法；Git Bash 用 export ANTHROPIC_API_KEY=...）
$env:ANTHROPIC_API_KEY = "sk-ant-..."

```

## 二、第一步：实现终端对话循环

先不管工具，做一个最基础的终端聊天程序。结构很简单：一个 `Agent`，手里有模型客户端和一个"读用户输入"的函数。

**mini_agent.py（第一步完整代码）**

```python
"""
mini_agent.py —— 第一步：只会聊天的骨架
"""
import os
import sys

import anthropic

sys.stdout.reconfigure(encoding="utf-8")  # Windows 控制台默认 GBK，改成 UTF-8 防止中文报错

MODEL = os.environ.get("AGENT_MODEL", "claude-sonnet-4-5")  # 模型名，可用环境变量覆盖
MAX_TOKENS = 1024                                           # 单次回复最多生成的 token 数

# 终端颜色（ANSI 转义码）：让“你 / Claude / 工具”三类输出一眼可分
BLUE, YELLOW, GREEN, RESET = "\033[94m", "\033[93m", "\033[92m", "\033[0m"


class Agent:
    def __init__(self, client, get_user_message):
        self.client = client                      # Anthropic 客户端，默认读取环境变量 ANTHROPIC_API_KEY
        self.get_user_message = get_user_message  # 获取用户输入的函数，返回 None 表示结束

    def run(self):
        """心跳循环：读输入 → 存历史 → 问模型 → 存回复 → 打印 → 再来一轮"""
        conversation = []  # 对话历史全在本地，服务端不记任何东西
        print("和 Claude 对话（Ctrl+C 退出）")

        while True:
            user_input = self.get_user_message()
            if user_input is None:  # 用户按了 Ctrl+C / Ctrl+Z，退出循环
                break
            conversation.append({"role": "user", "content": user_input})

            message = self.run_inference(conversation)                        # 把整段历史发给模型
            conversation.append({"role": "assistant", "content": message.content})  # 模型回复也要存进历史

            for block in message.content:  # 回复由多个内容块组成，这一步只处理文字块
                if block.type == "text":
                    print(f"{YELLOW}Claude{RESET}: {block.text}")

    def run_inference(self, conversation):
        """调用一次模型。每次都发送完整历史，模型才“记得”之前聊过什么"""
        return self.client.messages.create(
            model=MODEL,
            max_tokens=MAX_TOKENS,
            messages=conversation,
        )


def get_user_message():
    """从终端读一行输入；遇到 Ctrl+C 或输入结束时返回 None"""
    try:
        return input(f"{BLUE}你{RESET}: ")
    except (EOFError, KeyboardInterrupt):
        print()
        return None


def main():
    client = anthropic.Anthropic()
    Agent(client, get_user_message).run()


if __name__ == "__main__":
    main()
```

整个程序最重要的就是 `run()` 里的循环，作者称它为程序的**心跳**：打印提示 → 读用户输入 → 加进对话历史 → 发给模型 → 把回复也加进历史 → 打印回复 → 回到开头。你用过的所有 AI 聊天应用，本质上都是这个循环，只不过这次在终端里。

**运行**

```powershell
python mini_agent.py
```

> [!NOTE]
> **原文演示**
>
> 1. 作者先做了自我介绍，模型礼貌地打招呼回应。
> 2. 接着请它围绕作者的名字 Thorsten 起几个和马有关的调侃外号，模型给出了十来个文字游戏式的外号。
> 3. 关键在于：第二个问题里并没有重复名字，模型却知道要拿 Thorsten 做文章。

**为什么它记得**？因为每一轮都把完整的 `conversation` 发了过去，历史越聊越长。Anthropic 的服务端是**无状态**的，只能看到这次请求里带的内容，维护历史是客户端的责任。

不过这还只是聊天机器人，不是 agent。作者给 agent 下的定义是：

> 一个**能使用工具**的大模型，工具让它能改动上下文窗口**之外**的东西。

## 三、第二步：工具调用的原理

工具的基本思路是：在提示词里和模型约定，"想用某个工具时，就按某种格式回复我"；收到这种回复后，由我们去执行，再把结果告诉它。仅此而已，后面看到的一切都是在这上面做的封装。

作者打了个比方：就像跟朋友说"接下来聊天时，你想让我举手，就眨眨眼"。说法有点怪，但概念一听就懂。

这个想法用第一步的代码就能验证，**一行都不用改**：

> [!NOTE]
> **原文演示**
>
> 1. 作者对模型说：你是天气专家，我问某地天气时，你就回复 `get_weather(地名)`，然后我会告诉你结果。模型表示明白。
> 2. 作者问慕尼黑天气如何，模型果然只回了一句 `get_weather(Munich)`，这就是“眨眼”。
> 3. 作者手动“举手”，回复“又热又潮，28 摄氏度”。模型据此给出了完整回答：换算成华氏度、提醒补水、穿轻薄衣物、高温时段尽量待在室内。

第一次就成功了。如今的模型都经过专门训练，很乐意使用工具，某种程度上"知道"自己不是什么都懂，可以借助工具获取信息。

总结一下，工具调用就两件事：

1. **告诉模型有哪些工具可用**；
2. **模型想用工具时会告诉你，你去执行，再把结果发回去**。

为了让第 1 件事更方便，各大模型厂商的 API 都内置了"随请求发送工具定义"的功能，不用自己在提示词里写约定。

## 四、第三步：定义工具结构与 read_file

用 SDK 定义工具看起来正式一些，但要记住：底层最终都是发给模型的字符串，本质上还是"想让我用 read_file 就眨眨眼"。每个工具需要四样东西：

- **名字**；
- **说明**：告诉模型这个工具做什么、什么时候用、什么时候别用、返回什么；
- **输入格式**：用 JSON Schema 描述需要什么参数；
- **执行函数**：拿着模型给的参数真正去执行，并返回结果。

**① 工具的数据结构**

```python
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Callable


@dataclass
class Tool:
    """一个工具 = 名字 + 说明 + 参数格式 + 本地执行函数"""
    name: str                    # 工具名，模型调用时靠它指明要用哪个工具
    description: str             # 用途说明：做什么、何时用、何时别用、返回什么。模型全靠这段话判断
    input_schema: dict           # JSON Schema：参数叫什么、什么类型、哪些必填
    func: Callable[[dict], str]  # 真正干活的函数：收参数字典，返回字符串结果；出错直接抛异常

    def to_api(self) -> dict:
        """转成 API 要求的格式。func 只留在本地，不发给模型"""
        return {
            "name": self.name,
            "description": self.description,
            "input_schema": self.input_schema,
        }
```

然后让 `Agent` 持有工具列表，并在每次请求时把工具定义一起发给模型：

**② Agent 增加 tools，并随请求发送**

```python
class Agent:
    def __init__(self, client, get_user_message, tools):  # 新增 tools 参数
        self.client = client
        self.get_user_message = get_user_message
        self.tools = {t.name: t for t in tools}  # 按名字建索引，执行时直接查表

    def run_inference(self, conversation):
        return self.client.messages.create(
            model=MODEL,
            max_tokens=MAX_TOKENS,
            messages=conversation,
            tools=[t.to_api() for t in self.tools.values()],  # 新增：每次请求都带上工具定义
        )
```

工具定义发上去之后，Anthropic 服务端会把它们包进一段不长的系统提示词，模型想用工具时就会按特定格式回复。最后定义 `read_file` 本身：

**③ read_file 工具并注册**

```python
def read_file(args: dict) -> str:
    """读取文本文件并原样返回内容"""
    return Path(args["path"]).read_text(encoding="utf-8")  # 路径不存在会抛异常，交给 Agent 统一处理


READ_FILE = Tool(
    name="read_file",
    description=(
        "读取指定相对路径的文件内容。想查看某个文件里写了什么时使用。"
        "不要用它读取目录。"
    ),
    input_schema={
        "type": "object",
        "properties": {
            "path": {"type": "string", "description": "工作目录下文件的相对路径"},
        },
        "required": ["path"],
    },
    func=read_file,
)


def main():
    client = anthropic.Anthropic()
    tools = [READ_FILE]  # 注册工具：此时只有一个
    Agent(client, get_user_message, tools).run()
```

> [!TIP]
> **与 Go 版的区别**：原文要借助 jsonschema 库，通过反射从 Go 结构体自动生成参数 Schema。Python 里直接手写一个字典即可，省掉了这部分样板代码。

工具里模型能看到的说明只有两段：工具本身的 `description` 和参数 `path` 的说明。试一下：

> [!NOTE]
> **原文演示**
>
> 1. 作者问 main.go 里有什么。
> 2. 模型回答“我来帮你读一下这个文件”……然后就没有下文了，又轮到用户输入。

模型显然知道自己能读文件，问题是**我们没在听**。它在眨眼，我们却视而不见，程序根本没处理工具调用请求。

## 五、第四步：在主循环中执行工具调用

改造 `run()`，并新增 `execute_tool()`：

**run() 改造 + execute_tool()**

```python
class Agent:
    # ……__init__ 和 run_inference 同上……

    def run(self):
        conversation = []
        print("和 Claude 对话（Ctrl+C 退出）")

        read_user_input = True  # 开关：上一轮模型调用了工具时，这一轮不等用户输入，直接回传结果
        while True:
            if read_user_input:
                user_input = self.get_user_message()
                if user_input is None:
                    break
                conversation.append({"role": "user", "content": user_input})

            message = self.run_inference(conversation)
            conversation.append({"role": "assistant", "content": message.content})

            tool_results = []
            for block in message.content:
                if block.type == "text":
                    print(f"{YELLOW}Claude{RESET}: {block.text}")
                elif block.type == "tool_use":  # 关键：模型在“眨眼”，请求我们执行工具
                    tool_results.append(self.execute_tool(block.id, block.name, block.input))

            if not tool_results:     # 没有工具调用：模型已经说完，下一轮等用户输入
                read_user_input = True
                continue
            read_user_input = False  # 有工具调用：把结果作为 user 消息发回去，马上再问模型
            conversation.append({"role": "user", "content": tool_results})

    def execute_tool(self, tool_id, name, tool_input) -> dict:
        """按名字找到工具并执行，把结果包装成 tool_result 内容块"""
        tool = self.tools.get(name)
        if tool is None:  # 模型编了个不存在的工具名
            return {"type": "tool_result", "tool_use_id": tool_id,
                    "content": "tool not found", "is_error": True}

        print(f"{GREEN}tool{RESET}: {name}({json.dumps(tool_input, ensure_ascii=False)})")
        try:
            result, is_error = tool.func(tool_input), False
        except Exception as e:  # 出错不让程序崩溃，而是把错误告诉模型，让它自己想办法
            result, is_error = f"{type(e).__name__}: {e}", True

        return {
            "type": "tool_result",
            "tool_use_id": tool_id,  # 必须和模型那次 tool_use 的 id 一致，模型才对得上号
            "content": result,
            "is_error": is_error,
        }
```

这段代码九成是样板，真正要紧的只有一点：拿到模型回复后，检查里面有没有 `tool_use` 块；有的话交给 `execute_tool`，按名字在本地工具表里找到工具、执行、返回结果，出错就把 `is_error` 置为真。然后把结果发回给模型，再要一次回复。作者说，真的就这么多。

> [!TIP]
> **关于循环里套循环**：作者自己也承认这里相当于"循环里还有一个循环"，但不重要。`read_user_input` 这个开关决定下一轮是等用户输入，还是直接把工具结果交给模型。

先准备一个藏着谜语的文件：

**准备测试文件**

```powershell
# 准备一个藏着谜语的文件（PowerShell）
Set-Content secret-file.txt "what animal is the most disagreeable because it always says neigh?" -Encoding utf8
```

> [!NOTE]
> **原文演示**
>
> 1. 作者请模型帮忙解开 secret-file.txt 里的谜语。
> 2. 模型说先读一下文件，接着终端出现 `tool: read_file({"path":"secret-file.txt"})`，这是它自己发起的工具调用。
> 3. 读到内容后，模型给出答案：**马**。马叫声 neigh 和表示反对的 nay 同音，所以马“总在唱反调”。

这一步的意义在于：我们从没告诉模型"用户问到文件时就去读"，也没教它"看起来像文件名就想办法读出来"。只说了"帮我解开这个文件里的谜题"，它就自己意识到读文件能解决问题，然后就去做了。

> [!NOTE]
> **原文演示**
>
> 1. 再问一句：main.go 里在干什么？简短点。
> 2. 模型调用 `read_file` 读了 main.go，然后准确地概括出：这是一个用 SDK 和模型对话的命令行程序，带一个读文件工具，能处理工具调用请求，并循环维持对话。

完全正确。会用工具之后，接下来多加几个。

## 六、第五步：实现 list_files 工具

作者说，登录一台新电脑，他做的第一件事通常是 `ls` 看看有什么，给模型同样的能力：

**list_files 工具**

```python
SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv"}  # 跳过噪音目录，省 token（原文没有这一步）


def list_files(args: dict) -> str:
    """递归列出目录下的文件和子目录，返回 JSON 字符串数组"""
    root = Path(args.get("path") or ".")  # 没传 path 就从当前目录开始
    files = []
    for p in sorted(root.rglob("*")):     # rglob("*") 递归遍历所有层级
        rel = p.relative_to(root)
        if any(part in SKIP_DIRS for part in rel.parts):  # 路径中任一层是噪音目录就跳过
            continue
        files.append(rel.as_posix() + ("/" if p.is_dir() else ""))  # 目录末尾加 /，方便模型区分
    return json.dumps(files, ensure_ascii=False)


LIST_FILES = Tool(
    name="list_files",
    description="列出指定路径下的文件和目录。不传 path 时列出当前目录。目录名以 / 结尾。",
    input_schema={
        "type": "object",
        "properties": {
            "path": {"type": "string", "description": "可选，要列出的相对路径，默认为当前目录"},
        },
    },
    func=list_files,
)

# main() 中注册：
#     tools = [READ_FILE, LIST_FILES]
```

这里没什么花样：返回当前目录下的文件和目录列表。如果是认真做产品，可以有一千种优化，但这里只为揭开魔术师的帽子。

> [!TIP]
> **返回格式没有标准答案**：用字符串数组、目录以 / 结尾，只是作者随手定的。也可以给目录加 "directory: " 前缀，或者返回一份分"目录""文件"两节的 Markdown。选哪种，取决于模型最容易理解哪种、占多少 token、生成和读取有多快，只能靠**实验**决定。这里选最简单的。

> [!NOTE]
> **原文演示**
>
> 1. 问：这个目录里能看到什么？模型调用 `list_files({})`，然后把结果分门别类讲了一遍：Git 相关文件、Go 项目文件（main.go、go.mod、go.sum）、一篇 Markdown 博客草稿、一个环境配置文件，最后问要不要看看哪个文件。
> 2. 问：介绍一下这里所有的 Go 文件，简短点。模型先 `list_files`，再连续两次 `read_file` 读了 main.go 和 go.mod，分别总结了两个文件的作用、依赖和 Go 版本。
> 3. 问：项目用的是哪个 Go 版本？模型先列目录，判断版本信息通常写在 go.mod 里，于是读了 go.mod，给出答案 1.24.1。

模型**自己学会了组合工具**，和人的做法一模一样：先看有哪些文件，再挑相关的读。这时代码才 190 行左右。

> [!TIP]
> **换成 Python 版**：可以问"这里有哪些 Python 文件""项目依赖写在哪"，效果类似。

## 七、第六步：实现 edit_file 工具

读者可能以为，真正的魔术要在这里揭晓了。其实没有。

`edit_file` 的思路是**字符串替换**：把文件里的一段旧文本换成新文本。听起来简陋，但作者说 Claude 3.7 就是喜欢用字符串替换来改文件。模型喜欢什么、不喜欢什么，同样只能靠实验发现。

**edit_file 工具**

```python
def edit_file(args: dict) -> str:
    """把文件中的 old_str 替换为 new_str；文件不存在且 old_str 为空时，新建文件"""
    path_str, old, new = args.get("path", ""), args.get("old_str", ""), args.get("new_str", "")
    if not path_str or old == new:  # 参数校验：路径不能空，新旧文本不能相同
        raise ValueError("invalid input parameters")
    path = Path(path_str)

    if not path.exists():
        if old:  # 文件不存在却要替换旧文本，说明模型搞错了
            raise FileNotFoundError(f"{path} 不存在")
        return create_new_file(path, new)

    content = path.read_text(encoding="utf-8")
    count = content.count(old) if old else 0
    if count == 0:
        raise ValueError("old_str not found in file")
    if count > 1:  # 比原文更严格：匹配多处时拒绝，避免改错地方
        raise ValueError(f"old_str 匹配到 {count} 处，请提供更长、唯一的上下文")
    path.write_text(content.replace(old, new, 1), encoding="utf-8")  # 只替换这一处
    return "OK"


def create_new_file(path: Path, content: str) -> str:
    """新建文件，上级目录不存在就一并创建（Python 里一行就够）"""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return f"Successfully created file {path}"


EDIT_FILE = Tool(
    name="edit_file",
    description=(
        "编辑文本文件。\n\n"
        "把文件中的 old_str 替换为 new_str。old_str 和 new_str 必须不同。\n\n"
        "如果 path 指定的文件不存在，就新建它（此时 old_str 传空字符串）。"
    ),
    input_schema={
        "type": "object",
        "properties": {
            "path": {"type": "string", "description": "文件路径"},
            "old_str": {"type": "string",
                        "description": "要查找的文本，必须完全一致，且在文件中只出现一次"},
            "new_str": {"type": "string", "description": "用来替换 old_str 的新文本"},
        },
        "required": ["path", "old_str", "new_str"],
    },
    func=edit_file,
)

# main() 中注册：
#     tools = [READ_FILE, LIST_FILES, EDIT_FILE]
```

逻辑很直白：校验参数 → 读文件（不存在且 `old_str` 为空就新建） → 替换 → 写回 → 返回 "OK"。原文吐槽 Go 版的 `createNewFile` 辅助函数"要不是用 Go 能短 70%"，Python 里确实只要两行。

> [!WARNING]
> **与原文的差异**：原文用"全部替换"，并在找不到时报错；本文额外要求 `old_str` 只能匹配一处，这和工具说明里"只能有一处匹配"的要求保持一致，也更安全。

### 演示一：新建 FizzBuzz 脚本

> [!NOTE]
> **原文演示**
>
> 1. 请模型创建一个能用 Node.js 运行、并会执行 FizzBuzz 的 fizzbuzz.js。
> 2. 模型先 `list_files` 确认文件不存在，再说明要写经典的 FizzBuzz：1 到 100，3 的倍数打 Fizz，5 的倍数打 Buzz，两者都是打 FizzBuzz。
> 3. 接着调用 `edit_file`，`old_str` 为空，`new_str` 是一整份带注释的 JS 代码，相当于新建文件。
> 4. 最后解释了代码逻辑，并告诉用户用 `node fizzbuzz.js` 运行。
> 5. 实际运行：从 1 开始依次输出 1、2、Fizz、4、Buzz……15 处是 FizzBuzz，**结果正确**。

### 演示二：修改已有文件

> [!NOTE]
> **原文演示**
>
> 1. 请模型把 fizzbuzz.js 改成只打印到 15。
> 2. 模型先 `read_file` 看当前内容，发现调用的是 fizzBuzz(100)。
> 3. 第一次 `edit_file`：把末尾的调用和注释从 100 改成 15。
> 4. 然后它说“顶部注释也要同步更新”，又调用一次 `edit_file`，把文件头说明里的 1 到 100 改成 1 到 15。**这一步没人要求它做**。
> 5. 再次运行，输出正好停在 15 的 FizzBuzz。

### 演示三：生成 ROT13 解码脚本

> [!NOTE]
> **原文演示**
>
> 1. 要求：创建 congrats.js，对一串 ROT13 编码的字符串解码并打印。
> 2. 模型先简单介绍 ROT13（每个字母替换为字母表中往后数第 13 个），然后一次 `edit_file` 写出完整脚本：分别处理大小写字母，非字母原样保留。
> 3. 运行后打印出：`Congratulations on building a code-editing agent!`，也就是“恭喜你做出了一个能改代码的 agent”。

## 八、架构：从 Demo 到生产环境

本章分两部分：先回看前面六步做出的 Demo 由哪些部分组成、如何协作；再看 Claude Code、Codex、pi 这类生产环境的编码 agent，在同一个内核外面加了哪些东西。

### 8.1 Demo 的基础架构

#### 架构总览

```mermaid
flowchart TB
    U["用户<br/>终端输入 / 输出"]
    subgraph A["Agent（本地程序）"]
        direction TB
        R["主循环 run()<br/>决定下一步：等用户，还是回传工具结果"]
        H["对话历史 conversation<br/>完整记录，每次全量发送"]
        I["run_inference()<br/>发送“历史 + 工具定义”，取回一次回复"]
        X["execute_tool()<br/>按名字查工具表、执行、包装成 tool_result"]
        T["工具表 tools<br/>read_file · list_files · edit_file"]
        R --- H
        R --> I
        R --> X
        X --> T
    end
    M[("模型 API<br/>无状态，只负责“想”和“决定调用什么工具”")]
    F[("本地文件系统<br/>工具真正操作的对象")]
    U <-->|"get_user_message() / print()"| R
    I <-->|"HTTPS：messages + tools ⇄ text / tool_use"| M
    T <-->|读 / 写| F
```

可以看出明确的**分工**：模型只负责推理和做决定**，真正的动作全部在本地执行**。模型碰不到文件系统，它能做的只是"请求"；是否执行、怎么执行，完全由我们的程序控制。这也是以后加权限控制的切入点。

#### 组成部分

| 组件 | 职责 | 对应代码 |
|---|---|---|
| **输入层** | 从终端读取用户输入，返回 None 表示退出 | `get_user_message()` |
| **对话历史** | 按顺序保存用户消息、模型回复、工具结果；是模型唯一的“记忆” | `conversation` 列表 |
| **模型调用** | 把历史和工具定义发给 API，拿回一次回复 | `run_inference()` |
| **工具定义** | 名字、说明、参数 Schema，告诉模型“能做什么” | `Tool`、`to_api()` |
| **工具实现** | 真正读文件、列目录、改文件的 Python 函数 | `read_file` 等函数 |
| **工具调度** | 按名字查找工具、执行、捕获异常、包装结果 | `execute_tool()` |
| **主循环** | 串起以上所有部分，决定何时等用户、何时继续问模型 | `run()` |

#### 一次任务的完整流程

以“把 fizzbuzz.py 改成只打印到 15”为例：

1. 用户输入被追加到 `conversation`，作为一条 `user` 消息。
2. `run_inference()` 把完整历史和三个工具的定义发给模型。
3. 模型判断需要先看文件，回复里带一个 `tool_use`：调用 `read_file`。
4. 回复原样存入历史；`execute_tool()` 读取文件，生成 `tool_result`。
5. 工具结果作为新的 `user` 消息追加；`read_user_input` 置为 False，**不等用户**，立刻再次请求模型。
6. 模型看到文件内容，发起 `edit_file`；程序执行替换，返回 "OK"，再请求模型。
7. 模型确认完成，只回复文字、不再调用工具；程序打印回答，回到等待用户输入。

对话历史在这个过程中的变化如下（示意，内容块用 SDK 的类名表示）：

**conversation 的结构演变**

```python
# 用户说“把 fizzbuzz.py 改成只打印到 15”之后，conversation 会依次变成这样：
conversation = [
    # ① 用户输入：纯文本
    {"role": "user", "content": "把 fizzbuzz.py 改成只打印到 15"},

    # ② 模型回复：一段文字 + 一个工具调用请求（SDK 返回的内容块对象，原样存回历史）
    {"role": "assistant", "content": [
        TextBlock(type="text", text="我先看一下文件内容。"),
        ToolUseBlock(type="tool_use", id="toolu_01", name="read_file",
                     input={"path": "fizzbuzz.py"}),
    ]},

    # ③ 工具结果：以 user 角色发回，tool_use_id 与 ② 中的 id 对应
    {"role": "user", "content": [
        {"type": "tool_result", "tool_use_id": "toolu_01",
         "content": "for i in range(1, 101): ...", "is_error": False},
    ]},

    # ④ 模型继续：发起修改请求
    {"role": "assistant", "content": [
        ToolUseBlock(type="tool_use", id="toolu_02", name="edit_file",
                     input={"path": "fizzbuzz.py", "old_str": "101", "new_str": "16"}),
    ]},

    # ⑤ 修改结果
    {"role": "user", "content": [
        {"type": "tool_result", "tool_use_id": "toolu_02", "content": "OK", "is_error": False},
    ]},

    # ⑥ 模型给出最终文字回答，没有 tool_use → 程序回到等待用户输入
    {"role": "assistant", "content": [
        TextBlock(type="text", text="已改为只打印到 15。"),
    ]},
]
```

#### 关键设计要点

- **状态全在客户端**：API 不保存会话，每次请求都带完整历史。好处是简单透明，代价是历史越长，请求越慢、越贵。
- **工具说明就是提示词**：程序里没有任何“先列目录再读文件”的流程逻辑，模型完全根据工具说明自己规划步骤。说明写得好坏，直接决定工具用得好坏。
- **停止由模型决定**：内层循环何时结束，取决于模型这次回复里还有没有工具调用。程序不需要知道任务做到了哪一步。
- **错误也是信息**：工具出错时不让程序崩溃，而是把错误内容回传，模型通常会换个参数或换个工具重试。
- **id 一一对应**：每个 `tool_result` 必须带上对应 `tool_use` 的 id；一次回复里有多个工具调用时，所有结果要放进**同一条** user 消息。
- **扩展成本极低**：新增能力 = 写一个函数 + 一个 `Tool` 定义 + 注册进列表，主循环一行不用改。

### 8.2 生产环境的产品架构

生产环境的编码 agent，内核仍然是前面那个"调模型 → 执行工具 → 回传结果"的循环。区别在于，循环外面包了大量工程，用来解决上下文、安全、扩展、交互等实际问题。**模型之外的这一整套东西，统称 harness**。

#### Harness 与 Core

> Agent = 模型 + Harness

模型只负责"输入文字、输出文字"。读文件、跑命令、决定喂什么上下文、何时停止、出错怎么办，全部由 harness 负责。同一个模型放进不同的 harness，表现可能差别很大，所以 harness 设计被认为是编码 agent 最重要的问题之一。

"Core"在不同语境下有两种含义：

| 语境 | Core 指什么 | Harness 指什么 |
|---|---|---|
| **模型 vs 外壳** | 模型本身，即推理能力 | 模型之外的一切 |
| **Harness 内部分层** | 最小 agent 运行时：主循环、模型调用、工具调度、消息历史 | Core 之上的扩展：提示词、配置、技能、钩子、子 agent、界面等 |

工程上第二种分法更常用，许多产品也按此拆分代码：底层是只管循环的 agent core，上层是面向编码场景的完整产品。本章的 Demo，大致就相当于一个 core。

#### 五层架构

按职责，可以把 harness 分为五层，每一层回答一个问题：

| 层 | 回答的问题 | 包含 |
|---|---|---|
| ⑤ 交互与会话 | 人怎么参与 | 终端 / IDE / Web 界面、审批与确认、diff 展示、中断与转向、会话保存 / 恢复 / 分叉 |
| ④ 控制与安全 | 什么能做、什么不能做 | 权限规则、沙箱、Hooks 钩子、Plan mode 计划模式 |
| ③ 能力扩展 | 模型能做什么 | 内置工具、MCP 外部工具、Subagents 子 agent |
| ② 上下文工程 | 模型能看到什么 | System prompt、AGENTS.md 等配置文件、Skills 技能、记忆、上下文组装、Compaction 压缩、Prompt caching |
| ① 运行核心 Core | 怎么跑起来 | 主循环、模型调用与重试、工具调度、消息历史、流式输出、错误恢复 |

每一层的组件清单（共 30 个，编号 C1.1–C5.5，附 pi 中的实现）、记忆的三个层次、生产环境主循环的示意代码，见 [五层架构与组件清单](../docs/07-architecture/five-layers.md)。这里只记住一点：生产环境的主循环和 Demo 是**同一个骨架**，多出来的部分插在四个位置：

- **调用前**：组装上下文、按需压缩、按模式筛选可用工具。
- **执行前**：钩子拦截、权限判断、人工审批。
- **执行后**：裁剪过长输出、运行后置钩子。
- **结束后**：提炼记忆、保存会话。

#### 从 Demo 到生产：还要补什么

把 Demo 和生产环境逐项对照，差距主要在这些方面：

| 方面 | 当前状况 | 改进方向 |
|---|---|---|
| **能力范围** | 只能读、列、改文件 | 增加执行命令（跑测试、装依赖）、按内容搜索（类似 grep）、按模式找文件等工具 |
| **安全** | 无任何限制，可读写任意路径 | 限定在工作目录内；写文件、执行命令前请用户确认；危险命令设黑名单 |
| **系统提示词** | 没有 | 通过 `system` 参数说明角色、工作目录、代码风格、操作规范 |
| **上下文管理** | 历史无限增长，大文件整份读入 | 超长时截断或摘要旧消息；大文件按行分段读取；工具输出过长时裁剪 |
| **成本与速度** | 每轮重复发送全部历史 | 开启 prompt caching 缓存不变的前缀；改用流式输出，边生成边显示 |
| **健壮性** | API 报错直接退出；回复被 `max_tokens` 截断时没有处理 | 网络错误重试、限流退避；检查 `stop_reason`，被截断时提示或续写 |
| **编辑可靠性** | 纯字符串替换，无备份 | 修改前备份或依托 git；改完展示 diff；自动运行测试验证 |
| **交互体验** | 纯文本终端 | 接入编辑器、可视化 diff、可中断、多会话管理 |

### 总结

- **一个公式**：Agent = 模型 + Harness。Demo 证明，最小的 harness 只需要一个循环加几个工具。
- **三个工具**：`list_files` 让它看到环境，`read_file` 让它理解内容，`edit_file` 让它改变环境。有了"看、读、改"，就能完成真实的编码任务。
- **内核不变，外层变厚**：生产环境的主循环和 Demo 是同一个骨架，增加的是五层 harness：上下文工程决定模型看到什么，能力扩展决定它能做什么，控制与安全决定它被允许做什么，交互与会话决定人怎么参与。
- **真正的难点在工程**：原理只要几百行代码；可用、好用、安全、便宜，才是产品要投入的地方。

## 九、完整代码与运行

把前面各步拼起来，就是下面这个可以直接运行的文件。删掉注释和空行，核心逻辑不到 200 行。

**mini_agent.py（完整版）**

```python
"""
mini_agent.py —— 一个最小可用的代码编辑 agent（Python 版）
依赖：pip install anthropic
运行：设置环境变量 ANTHROPIC_API_KEY 后执行 python mini_agent.py
"""
import json
import os
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

import anthropic

sys.stdout.reconfigure(encoding="utf-8")  # Windows 控制台默认 GBK，改成 UTF-8 防止中文报错

MODEL = os.environ.get("AGENT_MODEL", "claude-sonnet-4-5")  # 模型名，可用环境变量覆盖
MAX_TOKENS = 4096  # 写文件时模型要输出整段代码，比聊天时给大一些

BLUE, YELLOW, GREEN, RESET = "\033[94m", "\033[93m", "\033[92m", "\033[0m"  # 终端颜色


# ============================== 工具框架 ==============================
@dataclass
class Tool:
    """一个工具 = 名字 + 说明 + 参数格式 + 本地执行函数"""
    name: str                    # 工具名，模型调用时靠它指明要用哪个工具
    description: str             # 用途说明，模型全靠这段话判断何时、如何使用
    input_schema: dict           # JSON Schema：参数名、类型、必填项
    func: Callable[[dict], str]  # 执行函数：收参数字典，返回字符串；出错直接抛异常

    def to_api(self) -> dict:
        """转成 API 要求的格式，func 只留在本地"""
        return {"name": self.name, "description": self.description,
                "input_schema": self.input_schema}


# ============================== 工具 1：read_file ==============================
def read_file(args: dict) -> str:
    """读取文本文件并原样返回"""
    return Path(args["path"]).read_text(encoding="utf-8")


READ_FILE = Tool(
    name="read_file",
    description="读取指定相对路径的文件内容。想查看某个文件里写了什么时使用。不要用它读取目录。",
    input_schema={
        "type": "object",
        "properties": {"path": {"type": "string", "description": "工作目录下文件的相对路径"}},
        "required": ["path"],
    },
    func=read_file,
)


# ============================== 工具 2：list_files ==============================
SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv"}  # 跳过噪音目录，省 token


def list_files(args: dict) -> str:
    """递归列出目录内容，返回 JSON 字符串数组，目录以 / 结尾"""
    root = Path(args.get("path") or ".")
    files = []
    for p in sorted(root.rglob("*")):
        rel = p.relative_to(root)
        if any(part in SKIP_DIRS for part in rel.parts):
            continue
        files.append(rel.as_posix() + ("/" if p.is_dir() else ""))
    return json.dumps(files, ensure_ascii=False)


LIST_FILES = Tool(
    name="list_files",
    description="列出指定路径下的文件和目录。不传 path 时列出当前目录。目录名以 / 结尾。",
    input_schema={
        "type": "object",
        "properties": {"path": {"type": "string", "description": "可选，要列出的相对路径，默认为当前目录"}},
    },
    func=list_files,
)


# ============================== 工具 3：edit_file ==============================
def edit_file(args: dict) -> str:
    """把 old_str 替换为 new_str；文件不存在且 old_str 为空时新建文件"""
    path_str, old, new = args.get("path", ""), args.get("old_str", ""), args.get("new_str", "")
    if not path_str or old == new:  # 路径不能空，新旧文本不能相同
        raise ValueError("invalid input parameters")
    path = Path(path_str)

    if not path.exists():
        if old:
            raise FileNotFoundError(f"{path} 不存在")
        return create_new_file(path, new)

    content = path.read_text(encoding="utf-8")
    count = content.count(old) if old else 0
    if count == 0:
        raise ValueError("old_str not found in file")
    if count > 1:  # 匹配多处时拒绝，避免改错地方
        raise ValueError(f"old_str 匹配到 {count} 处，请提供更长、唯一的上下文")
    path.write_text(content.replace(old, new, 1), encoding="utf-8")
    return "OK"


def create_new_file(path: Path, content: str) -> str:
    """新建文件，必要时创建上级目录"""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return f"Successfully created file {path}"


EDIT_FILE = Tool(
    name="edit_file",
    description=(
        "编辑文本文件。\n\n"
        "把文件中的 old_str 替换为 new_str。old_str 和 new_str 必须不同。\n\n"
        "如果 path 指定的文件不存在，就新建它（此时 old_str 传空字符串）。"
    ),
    input_schema={
        "type": "object",
        "properties": {
            "path": {"type": "string", "description": "文件路径"},
            "old_str": {"type": "string", "description": "要查找的文本，必须完全一致，且在文件中只出现一次"},
            "new_str": {"type": "string", "description": "用来替换 old_str 的新文本"},
        },
        "required": ["path", "old_str", "new_str"],
    },
    func=edit_file,
)


# ============================== Agent ==============================
class Agent:
    def __init__(self, client, get_user_message, tools):
        self.client = client                      # Anthropic 客户端
        self.get_user_message = get_user_message  # 读取用户输入的函数，返回 None 表示结束
        self.tools = {t.name: t for t in tools}   # 按名字索引的工具表

    def run(self):
        """外层等用户，内层（read_user_input=False 时）连续处理工具调用"""
        conversation = []  # 完整对话历史，由客户端维护
        print("和 Claude 对话（Ctrl+C 退出）")

        read_user_input = True
        while True:
            if read_user_input:
                user_input = self.get_user_message()
                if user_input is None:
                    break
                conversation.append({"role": "user", "content": user_input})

            message = self.run_inference(conversation)
            conversation.append({"role": "assistant", "content": message.content})

            tool_results = []
            for block in message.content:
                if block.type == "text":
                    print(f"{YELLOW}Claude{RESET}: {block.text}")
                elif block.type == "tool_use":  # 模型请求调用工具
                    tool_results.append(self.execute_tool(block.id, block.name, block.input))

            if not tool_results:     # 模型说完了，回去等用户
                read_user_input = True
                continue
            read_user_input = False  # 把工具结果发回去，立刻再问模型
            conversation.append({"role": "user", "content": tool_results})

    def run_inference(self, conversation):
        """带上完整历史和工具定义，调用一次模型"""
        return self.client.messages.create(
            model=MODEL,
            max_tokens=MAX_TOKENS,
            messages=conversation,
            tools=[t.to_api() for t in self.tools.values()],
        )

    def execute_tool(self, tool_id, name, tool_input) -> dict:
        """执行一次工具调用，返回 tool_result 内容块"""
        tool = self.tools.get(name)
        if tool is None:
            return {"type": "tool_result", "tool_use_id": tool_id,
                    "content": "tool not found", "is_error": True}

        print(f"{GREEN}tool{RESET}: {name}({json.dumps(tool_input, ensure_ascii=False)})")
        try:
            result, is_error = tool.func(tool_input), False
        except Exception as e:  # 错误也回传给模型，让它自己调整
            result, is_error = f"{type(e).__name__}: {e}", True
        return {"type": "tool_result", "tool_use_id": tool_id,
                "content": result, "is_error": is_error}


# ============================== 入口 ==============================
def get_user_message() -> Optional[str]:
    """读一行输入；Ctrl+C 或输入结束时返回 None"""
    try:
        return input(f"{BLUE}你{RESET}: ")
    except (EOFError, KeyboardInterrupt):
        print()
        return None


def main():
    client = anthropic.Anthropic()  # 读取 ANTHROPIC_API_KEY；设置了 ANTHROPIC_BASE_URL 时走对应地址
    agent = Agent(client, get_user_message, [READ_FILE, LIST_FILES, EDIT_FILE])
    try:
        agent.run()
    except KeyboardInterrupt:  # 模型思考期间按 Ctrl+C 也能安静退出
        print("\n再见")


if __name__ == "__main__":
    main()
```

可以拿原文的几个演示来试：

- **读文件**：帮我解开 secret-file.txt 里的谜语
- **组合工具**：这个目录里有哪些 Python 文件？分别做什么？简短点
- **新建文件**：写一个 fizzbuzz.py，打印 1 到 100 的 FizzBuzz 并直接执行
- **修改文件**：把 fizzbuzz.py 改成只打印到 15
- **一句话出脚本**：创建 congrats.py，把 'Pbatenghyngvbaf ba ohvyqvat n pbqr-rqvgvat ntrag!' 做 ROT13 解码后打印

> [!WARNING]
> **安全提醒**：这个最小版本没有任何权限控制，模型能读写当前目录下的所有文件。请在一个空的测试目录里运行。

## 十、与 Go 原版的对应关系

| 概念 | Go 原版 | Python 版 |
|---|---|---|
| **SDK** | anthropic-sdk-go | anthropic（官方 Python SDK） |
| **读取输入** | bufio.Scanner 包成 getUserMessage | input() 包成 get_user_message，返回 None 表示结束 |
| **工具结构** | ToolDefinition 结构体 | Tool dataclass |
| **参数 Schema** | jsonschema 库从结构体反射生成 | 直接手写字典 |
| **参数解析** | json.Unmarshal 到输入结构体 | SDK 已解析为 dict，直接取值 |
| **主循环** | readUserInput 开关 + for 循环 | read_user_input 开关 + while 循环 |
| **错误处理** | 函数返回 error，转成错误结果 | 函数抛异常，捕获后设 is_error |
| **edit_file 替换** | 全部替换，找不到则报错 | 只允许恰好一处匹配 |
| **list_files** | filepath.Walk 遍历全部 | Path.rglob，额外跳过 .git 等目录 |

## 原文结论

作者的结论是：读者等着的那个"其实真正做起来难得多"的转折**并不存在**，代码编辑 agent 的内层循环就是前面这些。

产品里还有很多要做的事，比如接入编辑器、调系统提示词、及时给模型反馈、做界面、完善工具、支持多 agent。但在作者看来，这些靠的都是务实的工程投入，不需要什么天才灵感。

他鼓励读者别停在读完这一步，而是自己动手往下扩展。只用三个工具和几百行代码就能做到这种程度，这正是他认为"一切都在改变"的原因。

---

## 关联与参考

- 可直接运行的代码副本：[examples/03-code-editing-agent/mini_agent.py](../examples/03-code-editing-agent/mini_agent.py)（与第九节完整版相同）
- 全局架构：[五层架构与组件清单](../docs/07-architecture/five-layers.md)
- 工具设计：[工具描述写法指南](../docs/02-tools/tool-description-guide.md)
- 原文：Thorsten Ball，[How to Build an Agent](https://ampcode.com/notes/how-to-build-an-agent)，2025-04-15
- Anthropic：[Tool use 概述](https://docs.anthropic.com/en/docs/build-with-claude/tool-use/overview)
