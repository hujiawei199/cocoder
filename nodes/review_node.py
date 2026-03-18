"""
review_node — 多步审查管道

流程:
  1. 从用户消息中提取代码块
  2. 如有代码 → Sandbox 执行 → LLM 生成 pytest → 执行 pytest
  3. 把 sandbox / pytest 结果 + 原代码 一起喂给 LLM
  4. 流式输出审查结果
"""

import re

from agent_state import AgentState
from langchain_core.messages import SystemMessage, AIMessage, HumanMessage
from utils.llm_client import get_llm
from tools.sandbox_tool import run_code_in_sandbox
from tools.pytest_tool import generate_pytest, run_pytest


# ────────────────────── 辅助：提取代码块 ────────────────────── #

_CODE_BLOCK_RE = re.compile(r"```(?:python)?\s*\n(.*?)```", re.DOTALL)


def extract_code(text: str) -> str | None:
    """从用户消息中提取第一个 Python 代码块，没有则返回 None。"""
    m = _CODE_BLOCK_RE.search(text)
    if m:
        return m.group(1).strip()
    return None


# ────────────────────── 构建增强系统提示词 ────────────────────── #

def _build_system_prompt(config: dict) -> str:
    language = config.get("language", "自动检测")
    focus_areas = config.get("focus_areas", ["全面审查"])
    detail_level = config.get("detail_level", 3)

    return f"""\
你是资深软件工程师，负责代码审查。
目标语言: {language}
重点关注: {','.join(focus_areas)}
详细程度: {detail_level}
请用清晰、专业、接近 ChatGPT 的风格回答，使用 Markdown 输出。

如果用户没有进行代码审查，而是问了其他问题，你也要如实回答。""".strip()


def _build_tool_context(sandbox_result: dict | None,
                        pytest_result: dict | None) -> str:
    """把工具结果拼成一段上下文，用于插入到用户消息后面。"""
    parts: list[str] = []

    if sandbox_result:
        parts.append("═══ Sandbox 运行结果 ═══")
        if sandbox_result.get("timed_out"):
            parts.append("⏰ 运行超时")
        else:
            parts.append(f"退出码: {sandbox_result.get('exit_code', '?')}")
            stdout = sandbox_result.get("stdout", "").strip()
            stderr = sandbox_result.get("stderr", "").strip()
            if stdout:
                parts.append(f"stdout:\n{stdout}")
            if stderr:
                parts.append(f"stderr:\n{stderr}")

    if pytest_result:
        parts.append("\n═══ Pytest 测试结果 ═══")
        parts.append(f"生成的测试代码:\n```python\n{pytest_result.get('test_code', '')}\n```")
        if pytest_result.get("timed_out"):
            parts.append("⏰ 测试超时")
        else:
            parts.append(f"退出码: {pytest_result.get('exit_code', '?')}")
            stdout = pytest_result.get("stdout", "").strip()
            stderr = pytest_result.get("stderr", "").strip()
            if stdout:
                parts.append(f"pytest 输出:\n{stdout}")
            if stderr:
                parts.append(f"pytest 错误:\n{stderr}")

    if parts:
        return (
            "\n\n---\n以下是自动化工具的执行结果，请结合这些信息进行代码审查：\n"
            + "\n".join(parts)
        )
    return ""


# ────────────────────── 主入口（生成器） ────────────────────── #

def stream_review_node(state: AgentState):
    """
    生成器 — yield 的内容包含两种类型:
      • {"type": "status", "text": "..."} — 工具执行中的状态提示
      • {"type": "token",  "text": "..."} — LLM 的流式 token
    """
    messages = state.get("messages", [])
    config = state.get("config", {})

    # 取出最后一条用户消息
    last_user_msg = ""
    for msg in reversed(messages):
        if isinstance(msg, dict) and msg.get("role") == "user":
            last_user_msg = msg.get("content", "")
            break
        elif isinstance(msg, HumanMessage):
            last_user_msg = msg.content
            break

    # 尝试提取代码
    user_code = extract_code(last_user_msg)

    sandbox_result = None
    pytest_result = None

    if user_code:
        # ── Step 1: Sandbox ──
        yield {"type": "status", "text": "⏳ 正在沙箱中运行代码..."}
        sandbox_result = run_code_in_sandbox(user_code)
        if sandbox_result.get("exit_code") == 0:
            yield {"type": "status", "text": "✅ 沙箱运行完成"}
        else:
            yield {"type": "status", "text": "⚠️ 沙箱运行完成（存在错误）"}

        # ── Step 2: 生成 pytest ──
        yield {"type": "status", "text": "🧪 正在让 LLM 生成 pytest 测试..."}
        try:
            test_code = generate_pytest(user_code, config)
            yield {"type": "status", "text": "✅ pytest 测试代码已生成"}
        except Exception as e:
            test_code = ""
            yield {"type": "status", "text": f"⚠️ pytest 生成失败: {e}"}

        # ── Step 3: 执行 pytest ──
        if test_code:
            yield {"type": "status", "text": "🔬 正在执行 pytest 测试..."}
            pytest_result = run_pytest(user_code, test_code)
            if pytest_result.get("exit_code") == 0:
                yield {"type": "status", "text": "✅ pytest 测试全部通过"}
            else:
                yield {"type": "status", "text": "⚠️ pytest 测试完成（部分失败）"}

    # ── Step 4: 构建增强 prompt，流式输出审查 ──
    yield {"type": "status", "text": "💬 正在生成审查意见..."}

    tool_context = _build_tool_context(sandbox_result, pytest_result)

    # 构建 LangChain 消息列表
    lc_messages = [SystemMessage(content=_build_system_prompt(config))]

    for msg in messages:
        if isinstance(msg, dict):
            role = msg.get("role", "")
            content = msg.get("content", "")
            if role == "user":
                lc_messages.append(HumanMessage(content=content))
            elif role == "assistant":
                lc_messages.append(AIMessage(content=content))
        else:
            lc_messages.append(msg)

    # 在最后一条 HumanMessage 后面追加工具上下文
    if tool_context and lc_messages:
        for i in range(len(lc_messages) - 1, -1, -1):
            if isinstance(lc_messages[i], HumanMessage):
                lc_messages[i] = HumanMessage(
                    content=lc_messages[i].content + tool_context
                )
                break

    llm = get_llm(config)

    for chunk in llm.stream(lc_messages):
        text = getattr(chunk, "content", "")
        if not text:
            continue
        yield {"type": "token", "text": text}