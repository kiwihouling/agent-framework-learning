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
